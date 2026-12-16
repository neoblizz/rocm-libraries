#!/usr/bin/env python3
"""Usage: codex_review_offline3.py [--self-test] [HTML] — static offline audit, never load resources or print URLs."""

import argparse
from collections import Counter
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import unquote


ABSOLUTE = re.compile(r'(?i)\b(?:https?|ftps?|wss?|file|mailto|tel|javascript)\s*:')
AUTHORITY = re.compile(r'''(?:^|[=\s'"`(,:])[/\\]{2}(?=[\w\[])''')
ESCAPE = re.compile(r'\\(?:u\{([0-9a-fA-F]{1,6})\}|u([0-9a-fA-F]{4})|x([0-9a-fA-F]{2})|([0-9a-fA-F]{1,6})\s?)')
NETWORK = re.compile(r'''(?i)\b(?:fetch|sendBeacon|WebSocket|EventSource|WebTransport|XMLHttpRequest|'''
                     r'''importScripts|SharedWorker|Worker|import)\b(?:['"]\s*\])?\s*\(''')
NAVIGATE = re.compile(r'(?i)\b(?:window\s*\.\s*open|location\s*\.\s*(?:assign|replace)|serviceWorker\s*\.\s*register)\s*\(')
ATTRIBUTES = {'href', 'xlink:href', 'src', 'srcset', 'imagesrcset', 'ping', 'poster', 'action', 'formaction',
              'background', 'manifest', 'codebase', 'archive', 'longdesc', 'profile', 'cite'}


def decode(text):
    def character(match):
        point = int(next(item for item in match.groups() if item), 16)
        return chr(point) if point <= 0x10FFFF else '\ufffd'
    for _ in range(4):
        original = text
        text = unquote(unescape(text)).replace('\\/', '/')
        text = ESCAPE.sub(character, text)
        text = re.sub(r'''['"`]\s*\+\s*['"`]''', '', text)
        if original == text:
            break
    return text


def local(target):
    return target.startswith('#') or re.fullmatch(
        r'data:(?:image/(?:png|gif|webp|jpeg)|font/woff2?);base64,[A-Za-z0-9+/]+=*', target, re.I)


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.issues = Counter()
        self.context = ''
        self.inline = []

    def css(self, text):
        value = re.sub(r'/\*.*?\*/', '', decode(text), flags=re.S)
        for argument in re.findall(r'(?i)\burl\s*\(([^)]*)\)', value):
            if not local(argument.strip().strip('"\'')):
                self.issues['CSS resource'] += 1
        if re.search(r'(?i)@import\b|\b(?:-webkit-)?image-set\s*\(', value):
            self.issues['CSS import or image set'] += 1

    def script(self, text):
        value = decode(text)
        if NETWORK.search(value) or NAVIGATE.search(value) or re.search(
                r'''\bimport\s+(?:[^;\n]+\s+from\s*)?['"]|\blocation(?:\.href)?\s*=(?!=)''', value):
            self.issues['script loader or navigation'] += 1

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            self.context = 'data' if (dict(attrs).get('type') or '').lower() == 'application/json' else 'script'
        elif tag == 'style':
            self.context = 'style'
        if tag in ('base', 'iframe', 'embed', 'object', 'applet'):
            self.issues['embedded or rebased document'] += 1
        for name, value in attrs:
            if name in ATTRIBUTES and not local(decode(value or '').strip()):
                self.issues['resource or navigation attribute'] += 1
            if name == 'style':
                self.css(value or '')
            if name.startswith('on'):
                self.script(value or '')
            if name == 'http-equiv' and (value or '').strip().lower() == 'refresh':
                self.issues['redirect'] += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.context = ''

    def handle_data(self, data):
        if self.context == 'style':
            self.css(data)
        elif self.context == 'script':
            self.script(data)
            self.inline.append(data)


def inspect(document):
    parser = Document()
    parser.feed(document)
    parser.close()
    for name, expression in [('absolute URL', ABSOLUTE), ('network path', AUTHORITY)]:
        if expression.search(document) or expression.search(decode(document)):
            parser.issues[name] += 1
    if parser.context:
        parser.issues['unterminated script or style'] += 1
    return parser


def self_test():
    suffix = '/' * 2 + 'invalid'
    absolute = 'https:' + suffix
    good = ['<a href="#node">jump</a>', '<style>path{marker-end:url(#arrow)}</style>',
            '<script type="application/json">{"node":"a // b"}</script>', '<script>const ratio=12/3;</script>',
            '<img src="data:image/png;base64,AAAA">', '<svg><use xlink:href="#symbol"/></svg>']
    bad = [f'<script src="{absolute}"></script>', f'<img src="{suffix}">', '<img src="assets/legend.png">',
           f'<div>HTTPS&#58;{suffix}</div>', '<base href="./">', '<iframe srcdoc="hello"></iframe>',
           '<form action="submit">', '<style>@import "a.css";</style>', '<style>body{background:url(font)}</style>',
           '<div style="background:url(../sprite)">', '<meta http-equiv="refresh" content="0;url=next">',
           '<img srcset="a 1x, b 2x">', '<script>fetch(resource)</script>', '<script>new WebSocket(endpoint)</script>',
           '<script>navigator.sendBeacon(value)</script>', '<script>window.open(target)</script>',
           '<script>import("./module.js")</script>', '<script>import {code} from "mod"</script>',
           '<script>window["fe"+"tch"](resource)</script>', '<button onclick="location.href=target">',
           '<script type="application/json">{"link":"' + absolute.replace('/', '\\/') + '"}</script>',
           r'<script>const value="h\x74tps\u003a\u002f\u002finvalid"</script>',
           '<script>const data="ht" + "tps:" + "' + suffix + '"</script>', '<p>https%253A%252F%252Finvalid</p>',
           r'<style>div{background:u\72l(rel)}</style>', '<script>const broken=true']
    for index, text in enumerate(good + bad):
        if bool(inspect(text).issues) != (index >= len(good)):
            raise ValueError(('offline control failed', index))
    print('accepted inline controls', len(good), 'refused negative controls', len(bad))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path, nargs='?')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if not args.self_test and not args.html:
        parser.error('provide HTML and/or --self-test')
    if args.self_test:
        self_test()
    if args.html:
        data = args.html.read_bytes()
        review = inspect(data.decode('utf-8', errors='strict'))
        print('sha256', sha256(data).hexdigest(), 'inline scripts', len(review.inline), 'flags', dict(review.issues))
        if review.issues:
            raise SystemExit(1)

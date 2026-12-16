#!/usr/bin/env python3
"""Usage: codex_review_browser3.py --self-test | REVIEWED_HTML --sha256 HASH (Playwright and Chromium, CPU only)."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from codex_review_offline3 import inspect, local
from codex_review_queue import require


def exercise(browser, document, interact):
    scan = inspect(document.decode('utf-8', errors='strict'))
    require(not scan.issues and scan.inline, ('static check', dict(scan.issues)))
    findings = Counter()
    scratch = Path.home() / 'pt-data' / 'codex-review-3'
    with TemporaryDirectory(dir=scratch if scratch.is_dir() else None) as directory:
        path = Path(directory) / 'review.html'
        path.write_bytes(document)
        entry = path.as_uri()
        context = browser.new_context(offline=True, service_workers='block', viewport={'width': 1400, 'height': 980})
        try:
            page = context.new_page()
            page.set_default_timeout(10000)

            def mark(name):
                findings[name] += 1

            def route(request_route):
                request = request_route.request
                if request.url == entry and request.is_navigation_request() and request.frame == page.main_frame:
                    request_route.continue_()
                else:
                    mark('blocked')
                    request_route.abort()

            def request_seen(request):
                if request.url != entry and not local(request.url):
                    mark('request')

            def navigation(frame):
                if frame != page.main_frame or frame.url.partition('#')[0] != entry:
                    mark('navigation')

            context.route('**/*', route)
            context.on('request', request_seen)
            context.on('page', lambda _: mark('popup'))
            page.on('framenavigated', navigation)
            page.on('pageerror', lambda _: mark('script error'))
            page.on('console', lambda item: mark('console error') if item.type == 'error' else None)
            page.on('download', lambda _: mark('download'))
            page.on('websocket', lambda _: mark('socket'))
            page.on('worker', lambda _: mark('worker'))
            page.goto(entry, wait_until='load')
            require(page.url.partition('#')[0] == entry and not page.evaluate('navigator.onLine'), 'not local/offline')
            interact(page)
            page.evaluate('() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))')
            require(page.evaluate('performance.getEntriesByType("navigation").length') == 1, 'navigation state')
            for resource in page.evaluate('performance.getEntriesByType("resource").map(item => item.name)'):
                if not local(resource):
                    mark('resource')
            require(page.url.partition('#')[0] == entry, 'left document')
        finally:
            context.close()
    return findings


def launch(engine):
    executable = which('chromium')
    require(executable, 'install a local chromium executable')
    return engine.chromium.launch(executable_path=executable, headless=True, args=[
        '--disable-gpu', '--disable-extensions', '--disable-background-networking', '--disable-component-update',
        '--disable-sync', '--no-first-run', '--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND'])


def self_test(browser):
    def run(code):
        document = ('<!doctype html><title>Local</title><button>edit</button><script>'
                    'document.querySelector("button").onclick=()=>{document.title="clicked";' + code + '}</script>')

        def click(page):
            require(page.title() == 'Local', 'initial title')
            page.get_by_role('button', name='edit').click()
            require(page.title() == 'clicked', 'inline interaction failed')

        return exercise(browser, document.encode(), click)

    require(not run(''), 'inline positive control')
    resource = run('const image = new Image(); image.src = "missing-local.png"; document.body.append(image);')
    require(resource['request'] and resource['blocked'], ('runtime resource escaped', dict(resource)))
    failure = run('throw new Error("synthetic");')
    require(failure == {'script error': 1}, ('missed script error', dict(failure)))
    print('local inline interaction passed; blocked missing relative resource; detected script error')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('html', type=Path, nargs='?')
    parser.add_argument('--sha256')
    args = parser.parse_args()
    if not args.self_test and not args.html:
        parser.error('provide a reviewed input and digest, or --self-test')
    with sync_playwright() as engine:
        browser = launch(engine)
        try:
            if args.self_test:
                self_test(browser)
            if args.html:
                data = args.html.read_bytes()
                require(sha256(data).hexdigest() == args.sha256, 'not the reviewed document')
                issues = exercise(browser, data, lambda page: require(page.title(), 'no title'))
                require(not issues, dict(issues))
                print('offline load passed', args.sha256)
        finally:
            browser.close()

#!/usr/bin/env python3
"""Usage: git fetch origin && python3 tools/handoff_series.py [--staged]

Check the original product-only ranges, the rebased trees and the fork tips.
The publication merge adds ancestry only: review its first parent, or take
the standalone product range on its second parent. No checkout needed.
"""

import argparse
import hashlib
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]
BASE = '9adc6cf7502'
RANGES = {
    'column-mode': (BASE, '750d09174d6', '0aabd58851b',
                    '8fb709b51c7804fb4008890f2c93316732ddcfb011cb0fdb44679fc8c8d19823'),
    'preference-reset': ('0aabd58851b', '054fadc91aa', '3d1da8200b1',
                         '103c270a29ec5a1d30d1e250f101609b88c052419f47ce47d62192417e8c4d60'),
    'uso2-start-count': ('3d1da8200b1', '3deb1b496cd', '5ecc792883c',
                         '9ed94b39c2e9eaa589d6263a5c95eb1f6956341b4778d7f1e9b19ef4ff37433a'),
    'col-band-cap': ('3d1da8200b1', '559a01d9c0f', '9640a3857e1',
                     '86c1a03df5367ab436104e891b67318ff7ea6da4256ee3f73499da724224b03d'),
    'col-transpose': ('5ecc792883c', '4eff4d457b9', 'f64e8be3839',
                      '6cdde34383e6b2b514e345afe7efb15861f53cc96000575a974ca84f6ab5c832'),
    'cell38-dtv-swizzle': (BASE, 'f0345c9ecef', 'ee0657f88a4',
                           '07e4869803f72e7f4d2948c70ba87e0a6503c99332a708bcc3a2bb3c144f0b8b'),
}
REFRESH_BASE = '17645748406'
COMMON = 'e3ab90abffa'
REFRESH = {
    'uso2-start-count': ('0d3c8c71efb', REFRESH_BASE),
    'cell38-dtv-swizzle': ('c4e2103314c', REFRESH_BASE),
    'col-transpose': ('38c733e0bd5', 'b1e6210b811'),
    'col-band-cap': ('08f18c7ec5e', '772a25d16a3'),
}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def resolve(pin):
    return git('rev-parse', '--verify', pin + '^{commit}').strip()


def check_pair(base, code, tests, expected):
    for parent, child in [(base, code), (code, tests)]:
        if git('show', '-s', '--format=%P', child).strip() != resolve(parent):
            raise ValueError(f'wrong parent or merge at {child}')
        paths = git('diff', '--no-renames', '--name-only', parent, child).splitlines()
        if not paths or not all(path.startswith(b'projects/hipblaslt/') for path in paths):
            raise ValueError(f'empty or non-product commit {child}')
        git('diff', '--check', parent, child)
    delta = git('diff-tree', '--raw', '-r', '--no-abbrev', '--no-renames', base, tests)
    if hashlib.sha256(delta).hexdigest() != expected:
        raise ValueError(f'{tests}: product delta changed')


def check_refresh(name, tip):
    expected_tip, review = REFRESH[name]
    original = RANGES[name][2]
    parents = git('show', '-s', '--format=%P', tip).split()
    if resolve(tip) != resolve(expected_tip) or parents != [resolve(review), resolve(original)]:
        raise ValueError(f'{name}: wrong publication tip or parents')
    git('diff', '--exit-code', '--quiet', review, tip)
    if name == 'col-band-cap':
        if git('show', '-s', '--format=%P', COMMON).strip() != resolve(REFRESH_BASE):
            raise ValueError('unexpected band fork point')
        reverse = git('diff-tree', '--raw', '-r', '--no-abbrev', '--no-renames', COMMON, REFRESH_BASE)
        if hashlib.sha256(reverse).hexdigest() != RANGES['uso2-start-count'][3]:
            raise ValueError('band fork must undo exactly the alternative E1g pair')
        check_pair(COMMON, review + '^', review, RANGES[name][3])
    elif name == 'col-transpose':
        check_pair(REFRESH_BASE, review + '^', review, RANGES[name][3])
    generator = 'projects/hipblaslt/tensilelite/tensilelite'
    git('diff', '--exit-code', '--quiet', RANGES['cell38-dtv-swizzle'][2], tip, '--', generator)
    host = RANGES['uso2-start-count'][2] if name == 'cell38-dtv-swizzle' else original
    git('diff', '--exit-code', '--quiet', host, tip, '--', 'projects/hipblaslt', ':!' + generator)
    git('diff', '--exit-code', '--quiet', REFRESH_BASE, tip, '--', ':!projects/hipblaslt')


def check(name, staged=False):
    check_pair(*RANGES[name])
    if name not in REFRESH:
        return RANGES[name][2]
    tip = REFRESH[name][0]
    check_refresh(name, tip if staged else 'refs/remotes/origin/pt/handoff-' + name)
    return tip


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staged', action='store_true', help='local objects only, before publication')
    options = parser.parse_args()
    for name in RANGES:
        print(name, check(name, options.staged))

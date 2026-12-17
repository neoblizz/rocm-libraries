#!/usr/bin/env python3
"""Usage: git fetch origin && python3 tools/handoff_series.py [--staged] [--against REV]

Check the product ranges without checking out a different branch. Each digest
is over the old product-only diff-tree, including paths, modes and full before
and after blob IDs. No dependency on now-unadvertised research branch tips.
"""

import argparse
import hashlib
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]
BASE = '9adc6cf7502'
HINT_FIX = '61f681ea6d0'
HINT_DIFF = 'edac14685d2c2aa9e12ba9d6a0e0b78de0db45a9855331966b6b2576c520e5ea'
GROUPED_TEST = 'projects/hipblaslt/clients/tests/src/grouped_matmul_gtest.cpp'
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
RANGES.update({
    'uso2-start-count-r9': (HINT_FIX, '79ce955c9b5', '156bbf1b7e8', RANGES['uso2-start-count'][3]),
    'col-band-cap-r9': (HINT_FIX, '1d3db2aef72', 'd981f1121de', RANGES['col-band-cap'][3]),
    'col-transpose-r9': ('156bbf1b7e8', '080b8934a5a', '7a02125b068', RANGES['col-transpose'][3]),
})


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def resolve(pin):
    return git('rev-parse', '--verify', pin + '^{commit}').strip()


def delta(base, tip):
    return git('diff-tree', '--raw', '-r', '--no-abbrev', '--no-renames', base, tip)


def check_hint_fix(name):
    prefix = RANGES['preference-reset'][2]
    if git('show', '-s', '--format=%P', HINT_FIX).strip() != resolve(prefix):
        raise ValueError('reference fix must be on the shared reset')
    git('diff', '--check', prefix, HINT_FIX)
    patch = delta(prefix, HINT_FIX)
    if (hashlib.sha256(patch).hexdigest() != HINT_DIFF or
            git('diff', '--numstat', prefix, HINT_FIX).decode() != f'7\t0\t{GROUPED_TEST}\n'):
        raise ValueError('expected only the grouped reference test fix')
    previous = RANGES[name.removesuffix('-r9')]
    current = RANGES[name]
    for old, new in zip(previous[:3], current[:3], strict=True):
        if delta(old, new) != patch:
            raise ValueError(f'{name}: unexpected change besides the shared test at {new}')


def check(name, staged=False):
    base, code, tests, expected = RANGES[name]
    if name.endswith('-r9'):
        check_hint_fix(name)
    if not staged and name not in ('column-mode', 'preference-reset'):
        if resolve('refs/remotes/origin/pt/handoff-' + name) != resolve(tests):
            raise ValueError(f'{name}: unexpected fork tip')
    for parent, child in [(base, code), (code, tests)]:
        if git('show', '-s', '--format=%P', child).strip() != resolve(parent):
            raise ValueError(f'{name}: wrong parent or merge at {child}')
        paths = git('diff', '--no-renames', '--name-only', parent, child).splitlines()
        if not paths or not all(path.startswith(b'projects/hipblaslt/') for path in paths):
            raise ValueError(f'{name}: empty or non-product commit {child}')
        git('diff', '--check', parent, child)
    if hashlib.sha256(delta(base, tests)).hexdigest() != expected:
        raise ValueError(f'{name}: product delta changed')
    return tests


def check_product_paths(revision):
    """The research tree integrates the E1g host and the independent swizzle generator.

    The band and short-phase pairs remain alternatives with their own checked
    parents, not missing changes to import into the integrated implementation.
    """
    snapshot = resolve(revision)
    for name in ('uso2-start-count', 'col-band-cap', 'col-transpose', 'cell38-dtv-swizzle'):
        tip = RANGES[name][2]
        if git('merge-base', snapshot, tip).strip() != resolve(BASE):
            raise ValueError(f'{name}: unexpected product base')
        git('diff', '--exit-code', '--quiet', BASE, tip, '--', ':!projects/hipblaslt')
    generator = 'projects/hipblaslt/tensilelite/tensilelite'
    git('diff', '--exit-code', '--quiet', RANGES['cell38-dtv-swizzle'][2], snapshot, '--', generator)
    git('diff', '--exit-code', '--quiet', RANGES['uso2-start-count'][2], snapshot,
        '--', 'projects/hipblaslt', ':!' + generator)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staged', action='store_true', help='local objects only, before publication')
    parser.add_argument('--against', help='audit product-path coverage against this research revision')
    options = parser.parse_args()
    for name in RANGES:
        print(name, check(name, options.staged))
    if options.against:
        check_product_paths(options.against)
        print('No unaccounted hipBLASLt changes at', resolve(options.against).decode())

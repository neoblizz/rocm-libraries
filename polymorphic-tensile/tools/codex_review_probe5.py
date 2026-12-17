#!/usr/bin/env python3
"""Usage: codex_review_probe5.py MAIN_REV [--witness] — mutate a synthetic F gate, never launch."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from codex_review_freeze5 import parse
from codex_review_pub4 import published
from codex_review_queue import require


INITIAL = '507ed8efe73'


def check(snapshot, root, witness):
    package = root / 'tools/graph_origami'
    package.mkdir(parents=True)
    for name in ('device', 'fresh', 'panel', 'evidence'):
        (package / (name + '.py')).write_text(snapshot.text(f'tools/graph_origami/{name}.py'))
    sys.path.insert(0, str(root / 'tools'))
    from graph_origami import device

    require(Path(device.__file__).parent == package, 'wrong verifier')
    frame = parse(snapshot.text('graph/origami/fresh.json'))
    planned = device.plan(frame)
    build = parse(snapshot.text('graph/origami/' + device.BUILD.name))
    require(planned == build['plan'], 'plan drift')
    packed, mapping = (208, 65544) if witness else (152, 0x08010008)
    spec = next(iter(planned.values()))
    rows, cols, depth, _, index, uid, symbol, groups, word, _ = spec
    require((rows, cols, groups) == (768, 77, 60), 'wrong control')
    lines = ['DEVICE gfx1201 32 70226015 70226015 2520000', f'PICK {index} {uid} {symbol}']
    for pattern in ('exact', 'rows', 'cols', 'general'):
        checksum = device.exact_digest(rows, cols, depth) if pattern == 'exact' else 'a' * 64
        for arm in (0, 1):
            if pattern == 'exact':
                lines.append(f'BIND {arm} {packed} {1 if arm else word} {mapping} {groups} {groups * 128} 1 1 128 1 1')
            lines.append(f'GATE {pattern} {arm} 0 {rows * cols} {checksum}')
    lines.append('END')
    require(device.verify(lines, spec, False) == ([], []), 'positive control')
    mutations = {
        'odd size': (f' {packed} ', ' 105 '),
        'overflow': (f' {mapping} ', ' 4294967304 '),
        'missing XCC': (f' {mapping} ', ' 8 '),
        'non-ASCII': (f' {mapping} ', f' ０{mapping} '),
        'wrong grid': (' 7680 1 1 128 1 1', ' 1 7680 1 128 1 1'),
        'row count': ('rows 1 0 59136 ', 'rows 1 0 1 '),
        'reference column': ('cols 0 0 59136 ', 'cols 0 59136 59136 '),
    }
    admitted = []
    for label, (old, new) in mutations.items():
        altered = [line.replace(old, new) for line in lines]
        require(sum(left != right for left, right in zip(lines, altered)) == (2 if old.startswith(' ') else 1),
                'inactive mutation')
        try:
            device.verify(altered, spec, False)
        except ValueError:
            continue
        admitted.append(label)
    print('accepted malformed gate records', len(admitted), '/', len(mutations), admitted)
    if witness:
        require(snapshot.rev.startswith(INITIAL) and len(admitted) == len(mutations), 'R97 witness')
    else:
        require(not admitted, 'invalid evidence admitted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--witness', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        check(published('codex-origami', args.revision), Path(tmp), args.witness)

#!/usr/bin/env python3
"""Usage: codex_review_receipts5.py [HANDOFF_REV] [--witness] — CPU only, including synthetic parser faults."""

import argparse
import csv
from hashlib import sha256
from importlib import import_module
from io import StringIO
from itertools import islice
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from codex_review_e1raw import PANEL, pin_of, planned
from codex_review_graphrows import ROOT, Snapshot
from codex_review_library import encoded
from codex_review_menu5 import document
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require
from codex_review_series5 import BASE


PROTOCOL = 'fc95dd42e7c'
FIRST = '9f63c601e59'
RECORD = 'graph/edits/codex-handoff-qualification.json'
RECEIPTS = 'data/codex_handoff_columns_gfx1201.csv'
TITLE = 'cell repeat index uid word0 word1 groups unequal_columns nonfinite d_hash kernel_sha256'.split()
TILES = {1514: (64, 64), 7886: (64, 64), 9468: (64, 64), 10132: (128, 128),
         10475: (64, 128), 10555: (128, 256), 10614: (64, 256)}


def inspect(snapshot):
    base = Snapshot(BASE)
    freeze = published('codex-handoff', PROTOCOL)
    first = published('codex-handoff', FIRST)
    require(ancestor(BASE, 'origin/polymorphic-tensile') and ancestor(BASE, freeze.rev)
            and ancestor(freeze.rev, first.rev) and ancestor(first.rev, snapshot.rev), 'qualification chronology')
    require(not git('ls-tree', freeze.rev, '--', PREFIX + RECEIPTS), 'early receipts')
    plan = document(freeze, RECORD)
    require(plan['measured_delta'] is None, 'early outcome')
    raw = first.text(RECEIPTS)
    for stage in (first, snapshot):
        record = document(stage, RECORD)
        require(all(record[key] == plan[key] for key in ('edit_ops', 'nodes', 'edges', 'regime', 'predicted_delta')),
                'qualification changed')
        require(record['protocol_commit'] == PROTOCOL and raw == stage.text(RECEIPTS)
                and sha256(raw.encode()).hexdigest() == record['measured_delta']['sha256'], 'receipt change')
    title, *rows = csv.reader(StringIO(raw), strict=True)
    require(title == TITLE and len(rows) == 30, 'schema or missing repetitions')
    gates = {row['cell']: row for row in base.csv('data/uso_col_parity_ab_summary_gfx1201.csv').values()}
    cells = base.csv('bench/gfx1201/results/uso_col_parity_cells_gfx1201.csv')
    prior = planned()
    require(len(cells) == len(prior) == len(gates) == 10 and set(gates) == prior.keys(), 'unexpected panel')
    seen = {}
    for position, row in enumerate(rows):
        cell = cells[2 + position // 3]
        name = cell['name']
        pin = pin_of(prior[name])
        height, width = TILES[pin]
        groups = ((int(cell['N_out']) + height - 1) // height) * ((int(cell['tokens']) + width - 1) // width)
        gate = gates[name]
        number, symbol = row[3], row[-1]
        require(number == str(int(number)) and encoded(int(number)) == PANEL[pin][2]
                and symbol.startswith(PANEL[pin][3]) and gate['gate_e1'] == '1/1', 'historical binding')
        require(seen.setdefault(pin, (number, symbol)) == (number, symbol), 'inconsistent identity')
        require(row == [name, str(position % 3 + 1), str(pin), number, gate['word_e1'], '0x08010008',
                        str(groups), '0', '0', gate['digest_e1'], symbol], 'receipt vs immutable launch plan')
    require(seen.keys() == PANEL.keys(), 'missing pin')
    print(snapshot.rev[:11], 'ten cells × three repeats, seven prior UIDs and symbol prefixes, AB digests and words')
    return rows


def fixture(rows):
    transcript = document(Snapshot(BASE), 'data/codex_col_transpose_gfx1201.json')
    lines = transcript['cells']['ff512']['gate']['probes']['E']['lines']
    loads = [line for line in lines if line.startswith('loaded code object ')]
    packet = [line for line in lines[4:-2] if line not in loads]
    symbol, = [line[7:].strip() for line in packet if line.startswith('Kernel ')]
    require(sha256(symbol.encode()).hexdigest() == rows[0][-1] and len(loads) == 2, 'packet control')
    output = loads.copy()
    for row in rows[:3]:
        name, repeat, index, number = row[:4]
        output.extend(packet)
        output.extend([f'COLUMNS index={index} uid={number} repeat={repeat} unequal=0', f'NONFINITE {index} 0',
                       f'ALGO {index} 1 of 512 first_diff=-1 hash={row[-2]} name={symbol}'])
    output.append('SUMMARY mode=col dtype=f8/f8/f32 layout=TN uso=2 fill=wide M=1024 K=4096 N=512 '
                  'ran=1 uniform=1 nonuniform=0 refused=0 alpha=0.0009765625')
    return name, '\n'.join(output) + '\n'


def corruptions(text):
    changes = {
        'truncated-tail': ('[200..207] batchOffsetB: 00 00 00 00 00 00 00 00 (0)', '[200..200] batchOffsetB: 00 (0)'),
        'shifted-header': ('[0..3] gemm_count: 01 00 00 00 (1)\n[4..7] internalArgs: 01 00 08 01 ',
                           '[0..2] gemm_count: 01 00 00 (1)\n[3..7] internalArgs: 01 00 08 01 00 '),
        'missing-uid': (' uid=497459868911618024 ', ' '), 'uid': ('uid=497459868911618024', 'uid=12'),
        'index': ('index=9468', 'index=1514'), 'validation': ('unequal=0', 'unequal=1'),
        'nonfinite': ('NONFINITE 9468 0', 'NONFINITE 9468 1'), 'repeat': ('repeat=3', 'repeat=2'),
        'path': ('gfx1201/Kernels.so', 'other/Kernels.so'), 'mode': ('uso=2', 'uso=1'),
        'length-vs-bytes': ('[200..207] batchOffsetB: 00 00', '[200..207] batchOffsetB: 00'),
        'grid': ('x g(128, 1, 1)', 'x g(64, 1, 1)'), 'partial': ('COLUMNS index=9468', 'TRUNCATED'),
    }
    for label, (before, after) in changes.items():
        require(before in text, 'fault not applied: ' + label)
        yield label, text.replace(before, after, 1)


def faults(snapshot, rows):
    name, text = fixture(rows)
    accepted = []
    with TemporaryDirectory(dir=ROOT / 'polymorphic-tensile') as directory:
        root = Path(directory)
        tools = root / 'tools'
        tools.mkdir()
        modules = ('handoff_columns', 'uso_col_parity', 'staggeru_effective')
        for module in modules:
            (tools / (module + '.py')).write_text(snapshot.text('tools/' + module + '.py'))
        require(not set(modules) & sys.modules.keys(), 'run this test standalone')
        sys.path.insert(0, str(tools))
        columns = import_module('handoff_columns')
        path = root / name
        path.with_suffix('.err').write_text('')

        def consume(value):
            path.write_text(value)
            actual = list(islice(columns.log_rows(root, Path('$BUILD/base/library/gfx1201')), 3))
            columns.verify(actual + rows[3:])

        columns.verify(rows)
        consume(text)
        cases = list(corruptions(text))
        for label, changed in cases:
            try:
                consume(changed)
            except ValueError:
                continue
            accepted.append(label)
    print('synthetic ff512 raw control + 27 committed rows, accepted faults', accepted, 'of', len(cases))
    return accepted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?')
    parser.add_argument('--witness', action='store_true', help='reproduce R79 on 9f63c601e59 only')
    args = parser.parse_args()
    snapshot = published('codex-handoff', args.revision)
    result = faults(snapshot, inspect(snapshot))
    if args.witness:
        require(snapshot.rev == Snapshot(FIRST).rev and result == ['truncated-tail', 'shifted-header'], 'R79 changed')
    else:
        require(not result, 'malformed packet accepted')


if __name__ == '__main__':
    main()

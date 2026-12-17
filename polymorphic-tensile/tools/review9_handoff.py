#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_handoff.py 8dc6b9c51b2 (workstation CPU replay)."""

from collections import Counter
import csv
import json
from pathlib import Path
import re
import struct
import sys

from review9_clock import blob, git, require, sha


ROOT = Path.home() / 'pt-data/codex-handoff9/product'


def packet(text, record):
    rows = re.findall(r'^\[(\d+)\.\.(\d+)\] (\w+): ([0-9a-f ]+) \(', text, re.M)
    quarter = len(rows) // 4
    require(quarter in (36, 41) and rows == rows[:quarter] * 4, 'four identical launches')
    data = bytearray()
    for start, end, field, raw in rows[:quarter]:
        value = bytes.fromhex(raw)
        require(len(data) == int(start) and len(value) == int(end) - int(start) + 1, field)
        if field in {'a', 'b', 'c', 'd', 'Flags', 'ws', 'ws_d', 'dstD', 'Synchronizer'}:
            require(len(value) == 8 and any(value), field)
            value = bytes(8)
        data.extend(value)
    require(sha(data) == record['normalized_packet_sha256'], 'packet')
    depth = int(record['K'])
    parts = 1 + (depth == 65536)
    controls = 0xc000 + (parts if record['index'] == '0' else 0)
    require(struct.unpack_from('<8I', data) == (1, controls, 0x4c080006, parts * 116, 16, 7424, 1, depth), 'args')


def swizzle(commit, measured):
    folder = ROOT / 'swizzle'
    raw = blob(commit, 'data/codex_handoff9_cell38_gfx942.csv')
    require(sha(raw) == measured['receipt_sha256'], 'csv')
    expected = {(str(depth), str(index)) for depth in (256, 512, 1024, 65536) for index in range(4)}
    for record in csv.DictReader(raw.decode().splitlines()):
        expected.remove((record['K'], record['index']))
        for axis in ('strict', 'row', 'column'):
            stem = folder / axis / f"{record['K']}-{record['index']}"
            text = stem.with_suffix('.out').read_text()
            require(stem.with_suffix('.rc').read_text().strip() == '0' and record['uid'] in text, axis)
            packet(text, record)
            table = text.split('[0]:transA,')[1].splitlines()
            row = dict(zip(('transA,' + table[0]).split(','), table[1].strip().split(','), strict=True))
            require(0 <= float(row['norm_error']) < .1 and row['k'] == record['K'], axis)
            if axis != 'strict':
                prefix, other = ('row', 'col') if axis == 'row' else ('col', 'row')
                require(row[prefix + '_uniform'] == 'pass' and row[prefix + '_uniform_bad_' + other + 's'] == '0'
                        and row[prefix + '_uniform_first_' + prefix] == '-1', axis)
    require(not expected and '53 passed' in (folder / 'pytest-src.log').read_text()
            and '5 failed, 48 passed' in (folder / 'pytest-pre.log').read_text(), 'swizzle suite')
    print('swizzle: 48 client calls x 4 launches, 32 duplicate-axis checks')


def main(commit):
    measured = json.loads(blob(commit, 'graph/edits/codex-handoff9-refresh.json'))['measured_delta']
    products = [('uso2-start-count', 'e1g', 'e1', 25), ('col-band-cap', 'cap', 'cap', 23),
                ('col-transpose', 'transpose', 'transpose', 25), ('cell38-dtv-swizzle', 'swizzle', None, 53)]
    for name, item, directory, passes in products:
        receipt = measured[item + ('_gfx1201' if directory else '_gfx942')]
        tip = git('rev-parse', receipt['tip']).decode().strip()
        git('merge-base', '--is-ancestor', '9adc6cf7502', tip)
        git('merge-base', '--is-ancestor', tip, 'origin/pt/handoff-' + name)
        if not directory:
            swizzle(commit, receipt)
            continue
        root = ROOT / directory
        require((root / 'commit').read_text().strip() == tip and
                sha((root / 'build/tensilelite/libtensilelite-host.so').read_bytes()) == receipt['host_sha256'], name)
        logs = {'client': passes, 'store-private-locale': 43}
        if directory != 'e1':
            logs.update(coverage=31, negative=30)
        for test, count in logs.items():
            require(f'[  PASSED  ] {count} tests.' in (root / (test + '.log')).read_text(), test)
        print(name, tip[:11], logs)
    reference = json.loads(blob(commit, 'graph/detaxis/column-raw.json'))['attempts']
    actual = [path.read_text() for path in (ROOT / 'e1/results').glob('*.out')]
    require(len(actual) == 16 and Counter(actual) == Counter(item['stdout'] for item in reference), 'E1g transcripts')
    raw = (ROOT / 'e1g.csv').read_bytes()
    require(sha(raw) == measured['e1g_gfx1201']['receipt_sha256'], 'local E1g')
    rows = list(csv.DictReader(raw.decode().splitlines()))
    require(len(rows) == 30 and all(row['unequal_columns'] == row['nonfinite'] == '0' for row in rows), 'columns')
    cap = measured['cap_gfx1201']
    for cell in cap['qualified'] + cap['control']:
        data = json.loads((ROOT / 'probes/cap' / (cell + '.json')).read_bytes())
        require(data['info']['host'] == cap['host_sha256'] and len(data['traces']) == 3, cell)
        columns = data['traces'][2]
        require(re.search(r'^VALID C columns 0 \d+ \d+ 0 -1 ', columns, re.M), cell)
        if cell in cap['qualified']:
            require('internalArgs: 01 00 02 02 ' in columns, cell)
    gates = blob(commit, 'data/codex_col_transpose_gates.csv')
    require(sha(gates) == measured['transpose_gfx1201']['receipt_reference_sha256'], 'transpose reference')
    count = 0
    for row in csv.DictReader(gates.decode().splitlines()):
        path = ROOT / 'probes/transpose/raw' / row['cell'] / 'gate.json'
        lines = json.loads(path.read_bytes())['data']['verify']['lines']
        for fill in ('exact', 'columns', 'general'):
            matches = [line.split() for line in lines if line.startswith(f"VALID {row['arm']} {fill} ")]
            require([values[3] for values in matches] == ['0', '1', '2'] and
                    all(values[-2] == row[fill + '_D_sha256'] for values in matches), (row['cell'], row['arm'], fill))
        count += 1
    require(count == 26, 'transpose coverage')
    print('E1g 16 exact transcripts and 30 local outputs; cap 6 columns, transpose 234 hashes')


if __name__ == '__main__':
    main(*sys.argv[1:])

#!/usr/bin/env python3
"""Usage: [COL_PANEL=square] codex_review_colreader.py EXPORTED_TOOLS_COL_RING RAW (trusted CPU readers)."""

import argparse
from copy import deepcopy
from pathlib import Path
import re
import sys

from codex_review_queue import require


def portable(record):
    def change(selector, effect):
        copy = deepcopy(record)
        lines = selector(copy['cells']['bb512'])
        effect(lines)
        return copy

    def verify(cell):
        return cell['verify']

    def chunk(cell):
        return cell['chunks'][0]

    def replace(lines, prefix, field, value):
        for index, line in enumerate(lines):
            if line.startswith(prefix):
                words = line.split(' ')
                words[field] = value
                lines[index] = ' '.join(words)

    for field, value in [(2, '1'), (3, 'N'), (4, '2'), (5, '52'), (6, '0'), (7, 'a' * 64), (8, 'a' * 64),
                         (9, 'a' * 64), (10, '1'), (11, '127'), (12, '256'), (13, '1'), (14, '0.000000000'),
                         (15, 'nan'), (16, ''), (17, '-1.000000000')]:
        yield f'wrong-slot-field-{field}', change(chunk, lambda lines: replace(lines, 'SLOT 0 0 ', field, value))
    yield 'failed-column', change(verify, lambda lines: replace(lines, 'VALID R columns ', 6, '1'))
    yield 'missing-repeat', change(verify, lambda lines: lines.pop(8))
    yield 'missing-slot', change(chunk, lambda lines: lines.pop(17))
    yield 'invalid-byte-count', change(verify, lambda lines: replace(lines, 'VALID C columns ', 4, '1'))
    yield 'duplicate-slot', change(chunk, lambda lines: lines.insert(-1, lines[-2]))
    yield 'unrepresentable-event', change(chunk, lambda lines: replace(lines, 'SLOT 0 0 ', 14, '34.123456789'))
    yield 'wrong-integer-D', change(verify, lambda lines: [replace(lines, f'VALID {arm} exact ', 8, '0' * 64)
                                                            for arm in 'ACNR'])
    def conflict(lines):
        safe = next(line for line in lines if line.startswith('VALID C columns ')).split()
        base = next(line for line in lines if line.startswith('VALID A columns ')).split()
        require(safe[8] != base[8] and safe[9] != base[9] and base[6] != '0', 'not a failing on control')
        for arm in 'AN':
            replace(lines, f'VALID {arm} columns ', 8, safe[8])

    yield 'same-D-different-column-and-mismatches', change(verify, conflict)
    copy = deepcopy(record)
    copy['build'] = '0' * 64
    yield 'different-build', copy
    copy = deepcopy(record)
    copy['manifest']['1514']['resources'] = [[1, 1, 1], [1, 1, 1]]
    yield 'wrong-all-resources', copy


def probes(text):
    for old, new in [(' g(128,', ' g(127,'), ('OBS R 2 13 ', 'OBS R 2 14 '), ('Kernel Cijk', 'Kernel other'),
                     ('internalArgs: 01', 'internalArgs: 02'), ('VALID R ', 'FAILED R ')]:
        require(old in text, 'missing marker')
        yield old, text.replace(old, new, 1)
    pointer, = re.findall(r'\[32\.\.39\] a: .*\((0x[0-9a-f]+)\)', text)
    address = int(pointer, 16) + 8192
    replacement = f'[40..47] b: {address.to_bytes(8, "little").hex(" ")} ({hex(address)})'
    yield 'B-inside-A', re.sub(r'(?m)^\[40\.\.47\] b: .*$', replacement, text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path)
    parser.add_argument('raw', type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.export))
    from report import read_record, validate
    from evidence import Trace
    from layout import EDIT

    record = read_record()
    require(validate(record), 'positive panel')
    text = (args.raw / 'bb512/R.log').read_text()

    def probe(raw):
        return Trace(raw, 'bb512', record['manifest']['1514'], 'probe', record['device']).probe('R')

    require(probe(text) == record['cells']['bb512']['probes']['R'], 'probe mismatch')
    count, accepted = 0, []
    for function, data, tests in [(validate, record, portable(record)), (probe, text, probes(text))]:
        for label, altered in tests:
            require(altered != data, (label, 'ineffective test'))
            count += 1
            try:
                function(altered)
            except ValueError:
                continue
            accepted.append(label)
    print(EDIT, 'positive panel and probe; adverse accepts', len(accepted), '/', count, accepted)
    return int(bool(accepted))


if __name__ == '__main__':
    raise SystemExit(main())

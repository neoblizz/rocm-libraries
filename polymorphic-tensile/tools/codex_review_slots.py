#!/usr/bin/env python3
"""Usage: codex_review_slots.py TRUSTED_REV (synthetic column-mode AB timing blocks, CPU only)."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_repeats import extract, run


def fixtures():
    times = {'base': 100, 'col': 95, 'uso1': 120, 'nA': 100, 'nB': 101}
    slots = ['base', 'col', 'uso1', 'uso1', 'col', 'base', 'nA', 'nB']
    rows = [dict(shape='llama3-8b-q', K=4096, N_out=4096, tokens=128, solution_index=-1,
                 dtype='f16_r', rep=1, slot=slot, arm='base' if slot in ('nA', 'nB') else slot,
                 mean_us=times[slot], min_us=times[slot] - 1, cv=.01, status='converged') for slot in slots]
    yield 'valid', rows
    yield 'single-col', rows[:4] + rows[5:]
    yield 'extra-col', rows[:5] + rows[4:]
    yield 'swapped', rows[:3] + [rows[4], rows[3]] + rows[5:]
    for field, value in [('status', 'noisy'), ('cv', .21), ('cv', -.01), ('min_us', 200), ('min_us', -1),
                         ('arm', 'base'), ('K', 2048)]:
        yield f'{field}={value}', rows[:4] + [dict(rows[4], **{field: value})] + rows[5:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        script = extract(root, args.revision, 'bench/gfx1201/uso_col_report.py')
        bad = []
        for case, rows in fixtures():
            source = root / 'mock.csv'
            output = root / f'{case}.csv'
            with source.open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=rows[0])
                writer.writeheader()
                writer.writerows(rows)
            result = run(script, 'ab', source, '--out', output)
            if 'Traceback' in result.stderr:
                raise ValueError(f'{case}: crash instead of a verdict')
            strict = []
            if output.exists():
                with output.open(newline='') as stream:
                    strict = [row for row in csv.DictReader(stream) if row['strict'] == '1']
            if case == 'valid':
                if result.returncode or len(strict) != 1 or float(strict[0]['col_mean_pct']) != -5:
                    raise ValueError('valid control missing')
            elif strict:
                bad.append(case)
            print(f'{case}: rc={result.returncode} strict={len(strict)}')
    print(f'{len(bad)} malformed or ineligible blocks classified strict: {bad}')
    return int(bool(bad))


if __name__ == '__main__':
    raise SystemExit(main())

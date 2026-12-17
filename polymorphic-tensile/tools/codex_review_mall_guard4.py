#!/usr/bin/env python3
"""Usage: codex_review_mall_guard4.py MAG_REV [--published] [--diagnose] [--camp] — copied files only."""

import argparse
from contextlib import redirect_stdout
import csv
from inspect import signature
from io import StringIO
import json
from types import SimpleNamespace

from codex_review_holdout4 import SOURCES, SPLIT, replaced
from codex_review_mag_guard import TOOLS, reader
from codex_review_mall4 import CELLS, FROZEN, PLAN, PROBE
from codex_review_pub4 import published
from codex_review_queue import require


MODULES = (*TOOLS, 'graph_mag2_split', 'graph_mag2_id')


def fixture(driver):
    plan, probes = driver.m1_set(), driver.load_probe()
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=driver.gm.CELL_COLS, lineterminator='\n')
    writer.writeheader()
    for index, (key, cell) in enumerate(plan.items(), 1):
        entry = {name: cell[name] for name in driver.gm.CELL_COLS[:8]}
        writer.writerow(dict(entry, retained=1, why='', pin=probes[key]['pin'], delta_pct=index,
                             d0_pct=index, d1_pct=index, floor_pct=1, nul_med_pct=1, nul0_pct=1,
                             nul1_pct=1, pol0_pct=0, pol1_pct=0, off_us=100, host_ratio=.1,
                             rounds0=7, rounds1=7, prov=probes[key]['prov']))
    return output.getvalue().encode()


def edits(raw):
    lines = raw.decode('ascii').splitlines(keepends=True)
    cols = lines[0].strip().split(',')
    require(len(lines) == 23, 'wrong cell frame')
    index = next(number for number, line in enumerate(lines[1:], 1) if line.split(',')[cols.index('retained')] == '1')
    yield 'missing-cell', ''.join(lines[:index] + lines[index + 1:]).encode()
    yield 'duplicate-cell', ''.join(lines + [lines[index]]).encode()
    for field, value in [('pin', ''), ('pin', '10424'), ('M', '1'), ('K', '0'), ('dtype', 'wrong'),
                         ('delta_pct', 'nan'), ('delta_pct', '81.2345'), ('floor_pct', '-1'),
                         ('prov', 'wrong'), ('retained', 'bad'), ('rounds0', '0'), ('d1_pct', ''),
                         ('why', 'failed validation'), ('nul0_pct', '100')]:
        parts = lines[index].rstrip('\n').split(',')
        parts[cols.index(field)] = value
        yield field + '=' + value, ''.join(lines[:index] + [','.join(parts) + '\n'] + lines[index + 1:]).encode()


def forecast_edits(raw):
    for label in ('price', 'pin', 'duplicate', 'input-hash'):
        record = json.loads(raw)
        first = record['cells'][0]
        if label == 'price':
            first['pred_pct']['tier'] += 10
        elif label == 'pin':
            first['pin'] = 10424
        elif label == 'duplicate':
            record['cells'].append(first)
        else:
            record['inputs']['graph_core']['sha256'] = 'b' * 64
        yield label, (json.dumps(record, indent=1) + '\n').encode()


def score(driver, root):
    output = root / 'test-score.json'
    output.unlink(missing_ok=True)
    with redirect_stdout(StringIO()):
        status = driver.cmd_score(SimpleNamespace(out=str(output)))
    require(status == 0 and output.is_file(), 'reader returned nonzero')
    return json.loads(output.read_text())


def check(snapshot, real, diagnose):
    files = (PLAN, PROBE, FROZEN, SPLIT, *SOURCES, 'data/graph_mag_id_cells_gfx1201.csv')
    if real:
        files += (CELLS,)
    with reader(snapshot, MODULES, files) as (driver, root):
        if not real:
            (root / CELLS).write_bytes(fixture(driver))
        original = score(driver, root)
        require(len(original['rows']) > 1, 'positive score control failed')
        for path, mutations in [(CELLS, edits), (FROZEN, forecast_edits)]:
            target = root / path
            raw = target.read_bytes()
            survived, total = [], 0
            for label, damaged in mutations(raw):
                total += 1
                require(damaged != raw, 'empty mutation')
                with replaced(target, damaged):
                    try:
                        score(driver, root)
                    except (driver.Refused, driver.gm.Refused, ValueError):
                        continue
                    survived.append(label)
            print(path, 'accepted', len(survived), 'of', total, survived)
            require(diagnose or not survived, 'corrupt run scored')


def camp(snapshot, diagnose):
    with reader(snapshot, (*TOOLS, 'graph_mag2_camp'), ()) as (driver, root):
        file = root / 'trial.out'
        tag = 'id-f16-8960x16x1536'
        result = (f'RES {tag} on_us=100.000 off_us=125.000 on_gbs=10.0 off_gbs=8.0 bytes=1000000 '
                  'on_min=99.000 on_max=101.000 off_min=124.000 off_max=126.000\n')
        expected = ([tag],) if 'expected' in signature(driver.parse).parameters else ()
        header = 'DEVICE gfx1201 test\n' if expected else ''
        file.write_text(header + result + 'DONE\n')
        require(driver.parse(file, *expected)[tag]['on_us'] == 100., 'missing positive replay control')
        accepted = []
        for key, raw in [('duplicate', result * 2 + 'DONE\n'), ('after-end', 'DONE\n' + result),
                         ('partial', f'RES {tag} on_us=100 off_us=125\nDONE\n'),
                         ('nonfinite', result.replace('100.000', 'nan') + 'DONE\n'),
                         ('missing-done', result)]:
            file.write_text(header + raw)
            try:
                driver.parse(file, *expected)
            except (SystemExit, ValueError):
                continue
            accepted.append(key)
        print('memory-only parse accepted', len(accepted), 'of 5', accepted)
        require(diagnose or not accepted, 'damaged replay admitted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--diagnose', action='store_true', help='print historical admissions rather than requiring closure')
    parser.add_argument('--published', action='store_true', help='start with committed cells instead of a fixture')
    parser.add_argument('--camp', action='store_true', help='also check the separate exploratory parser')
    args = parser.parse_args()
    trusted = published('graph-mag-2', args.revision)
    if args.camp:
        camp(trusted, args.diagnose)
    check(trusted, args.published, args.diagnose)

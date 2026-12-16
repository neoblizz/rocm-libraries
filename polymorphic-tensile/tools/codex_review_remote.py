#!/usr/bin/env python3
"""Usage: codex_review_remote.py [--run ~/pt-data/codex-review/r15/run950]

Reconcile the first MI355X guard report with the frozen set. With --run,
recompute every paired statistic, check the launch/validation logs and
show how the complex scalar parsing error changes the apparent speedup.
"""

import argparse
from collections import Counter
import math
from pathlib import Path
import re
from statistics import geometric_mean, mean, median, pstdev

from codex_review_column import read
from codex_review_evidence import ROOT, groups, table
from codex_review_fp8 import require


REVISION = 'ec435c32c34cfdd71a0c32c9a2ad4a576c8f19bf'
LOGIC = ROOT / 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full'


def keyed(rows, *fields):
    result = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        require(key not in result, ('duplicate', key))
        result[key] = row
    return result


def bench_row(section):
    (header, raw), = re.findall(r'^\[0\]:(.*)\n    (.*)$', section, re.M)
    names = header.split(',')
    naive = raw.split(',')[names.index('us')]
    values = re.sub(r'\(([^(),]+),([^(),]+)\)', r'(\1;\2)', raw).split(',')
    result = dict(zip(names, values, strict=True))
    require(len(result) == len(names) and float(result['us']) > 0, 'empty or invalid row')
    return result, naive


def verify_log(path, source, meta, edits):
    logs = path.read_text().split('## ')[1:]
    sections = dict(item.split('\n', 1) for item in logs)
    arms = ['inc'] + list(edits)
    expected = {f'{action} {arm} rc=0' for arm in arms for action in ('summary', 'validate')}
    require(len(logs) == len(sections) and set(sections) == expected | {'discover rc=0'}, path.name)
    logic = LOGIC / source['arch'] / source['group'] / source['file']
    marker = rf"^(?:- |  )SolutionIndex: {source['solution']}$"
    text = logic.read_text()
    start, = re.finditer(marker, text, re.M)
    state = text[start.end():].split('\n- ', 1)[0]
    uid, = re.findall(r'^  SolutionUID: (\w+)$', state, re.M)
    discovery = sections['discover rc=0']
    hits = re.findall(r'--Solution index:\s*(\d+)\s+--Solution UID:\s*(\w+)\s+--Solution name:\s*(\w+)', discovery)
    clean = lambda name: re.sub(r'_K\d_', '_', name)
    actual = {(index, token) for index, token, name in hits if clean(name) == clean(meta['inc_kernel'])}
    require((meta['inc_index'], uid) in actual and len(actual) == int(meta['inc_listings']), path.name)
    dims = [source[key] for key in ('M', 'N', 'B', 'K')]
    for arm in arms:
        probe = sections[f'summary {arm} rc=0']
        check = sections[f'validate {arm} rc=0']
        for section in (probe, check):
            result, naive = bench_row(section)
            shape = [result[key] for key in ('m', 'n', 'batch_count', 'k')]
            require(shape == dims and result['use_gpu_timer'] == '0', path.name)
            for side in ('A', 'B'):
                trans = 'N' if source['pt_Transpose' + side] == 'False' else (
                    'C' if source['pt_ComplexConjugate' + side] == 'True' else 'T')
                require(result['trans' + side] == trans, (path.name, side))
            if result['a_type'].endswith('_c'):
                rate = float(result['hipblaslt-Gflops'])
                require(naive == result['hipblaslt-Gflops'] and
                        math.isclose(rate * float(result['us']), 4.096, rel_tol=1e-5), path.name)
                print('complex', arm, 'naive', naive, 'true us', result['us'])
            else:
                require(naive == result['us'], path.name)
        require(meta[arm + '_valid'] == 'pass' and math.isfinite(float(result['norm_error'])), path.name)
        if arm == 'inc':
            continue
        fields = dict(re.findall(r'^    (\w+) += (.+)$', probe, re.M))
        expect = 'Hybrid' if arm == 'sk5_ws' else 'StaticGrid'
        require(f'WorkAssignment={expect} EffectiveWorkAssignment=StaticGrid' in probe and
                'NA (work-queues not used)' in probe and fields['isDynamic'] == 'no', path.name)
        for key in ('tiles', 'selected', 'final', 'skTiles', 'partials', 'dpOnly', 'changedBy', 'given', 'required'):
            require(fields[key] == edits[arm]['edit_' + key] == meta[arm + '_' + key], (path.name, arm, key))
        require(fields['reduction'].split('(')[0] == source['reduction'], path.name)
        require(fields['tiles'] == source['tiles'] and fields['final'] == source['sk_grid'], path.name)
        require(fields['workspaceDPFallback'] == fields['treeBoundsFallback'] == fields['dpOnly'] == 'no', path.name)
        workspace = 0 if fields['tiles'] == fields['final'] else math.prod(
            int(source[key]) for key in ('mt0', 'mt1', 'ws_bpe', 'sk_grid'))
        require(workspace == int(fields['required'].split()[0]) and fields['allocated'] ==
                ('yes' if workspace else 'no'), path.name)


def ordered_times(rows, arms, repeats, iters):
    times = {arm: [] for arm in arms}
    expected = []
    for block in range(repeats):
        forward = arms if block % 2 == 0 else arms[1:] + arms[:1]
        expected.extend((str(block), str(pos), arm) for pos, arm in enumerate(forward + forward[::-1]))
    require([(row['block'], row['pos'], row['arm']) for row in rows] == expected, 'incomplete or reordered')
    for row in rows:
        value = float(row['us'])
        require(0 < value < math.inf and row['iters'] == iters, row['cell'])
        times[row['arm']].append(value)
    return times


def paired(inc, edit):
    ratios = [sum(edit[idx:idx + 2]) / sum(inc[idx:idx + 2]) - 1 for idx in range(0, len(inc), 2)]
    floor = max(abs(second / first - 1) for first, second in zip(inc[::2], inc[1::2]))
    values = dict(inc_mean_us=mean(inc), inc_min_us=min(inc), edit_mean_us=mean(edit), edit_min_us=min(edit),
                  meas_delta_mean=mean(edit) / mean(inc) - 1, meas_delta_min=min(edit) / min(inc) - 1,
                  aa_noise_maxabs=floor, floor_used=max(.01, floor), block_ratio_sd=pstdev(ratios))
    return values, ratios


def rate_check(report):
    data = read(ROOT / 'polymorphic-tensile/data/codex_review_rates_gfx950.csv')
    raw = [dict(row, us=row['gflop_s']) for row in data]
    require(all(row['cell'] == '6' for row in data), 'unexpected rate witness')
    rates = ordered_times(raw, ['inc', 'sk3', 'sk5_ws'], 6, '2000')
    for arm in ('sk3', 'sk5_ws'):
        original, = [row for row in report if row['arm'] == arm and row['cell'] == '6']
        wrong, _ = paired(rates['inc'], rates[arm])
        for field in ('meas_delta_mean', 'meas_delta_min', 'floor_used'):
            require(round(wrong[field], 4) == float(original[field]), field)
        corrected, blocks = paired(*([4.096 / rate for rate in rates[name]] for name in ('inc', arm)))
        print('6', arm, 'estimated time deltas (mean, min, floor); slower blocks',
              *(round(100 * corrected[field], 3) for field in ('meas_delta_mean', 'meas_delta_min', 'floor_used')),
              sum(value > 0 for value in blocks))
    return rates


def raw_check(root, frozen, measured):
    meta = keyed(read(root / 'meta.csv'), 'cell')
    rows = groups(read(root / 'timing.csv'), 'cell')
    require(set(meta) == set(frozen) and set(rows) == {(entry['cell'],) for entry in measured}, 'population')
    require(set(rows) == {key for key, record in meta.items() if record['status'] == 'measured'}, 'status')
    count = Counter()
    for key, entries in groups(measured, 'cell').items():
        cell, = key
        source, record = frozen[key], meta[key]
        edits = {row['arm']: row for row in entries}
        arms = record['arms'].split()
        require(set(arms) == {'inc', *edits} and record['repeats'] == '6', key)
        require(len(rows[key]) == int(record['n_timings']) == int(record['n_timings_expected']), key)
        times = ordered_times(rows[key], arms, 6, record['iters'])
        verify_log(root / 'logs' / f'cell{cell}.log', source, record, edits)
        for arm, row in edits.items():
            require(row['inc_kernel'] == record['inc_kernel'] and row['edit_kernel'] == record[arm + '_kernel'], key)
            values, ratios = paired(times['inc'], times[arm])
            values['pred_error_mid'] = values['meas_delta_mean'] - float(row['predicted_delta'])
            for field, value in values.items():
                require(round(value, 3 if field.endswith('_us') else 4) == float(row[field]), (key, arm, field))
            if source['pt_DataType'] == '2':
                values, ratios = paired(*([4.096 / rate for rate in times[name]] for name in ('inc', arm)))
                print(cell, arm, 'approximate corrected times', values)
            delta = values['meas_delta_mean']
            floor = values['floor_used']
            win = max(delta, values['meas_delta_min']) < -floor and source['decision'] == 'candidate'
            require(win == (row['guard'] == 'enable'), (cell, arm, 'guard'))
            count[arm, 'all block signs agree'] += all(value * delta > 0 for value in ratios)
            if win or source['stratum'].startswith('S0'):
                print(cell, arm, 'block % min/med/max, floor',
                      *(round(100 * value, 3) for value in (min(ratios), median(ratios), max(ratios), floor)))
    print('raw slots', sum(map(len, rows.values())), count)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path)
    args = parser.parse_args()
    frozen = keyed(table(REVISION, 'data/feature_enable_p2_frozen_gfx950.csv'), 'cell')
    gate = keyed(table(REVISION, 'data/feature_enable_p2_gate_gfx950.csv'), 'cell')
    report = table(REVISION, 'data/feature_enable_p2_measured_gfx950.csv')
    require(set(frozen) == set(gate) == set(groups(report, 'cell')), 'missing frozen rows')
    keyed(report, 'cell', 'arm')
    measured = [row for row in report if row['blocks']]
    require(len(measured) == 25, 'expected 25 arm comparisons')
    for row in report:
        key = row['cell'],
        for field in row.keys() & frozen[key].keys():
            require(row[field] == frozen[key][field], (key, field))
        require(bool(row['blocks']) == (gate[key]['bench'] == 'run'), key)
        if not row['blocks']:
            continue
        require(row['inc_valid'] == row['edit_valid'] == 'pass' and row['n_edit'] == row['n_inc'] == '12', key)
        require(row['edit_effective'] == 'StaticGrid' and row['edit_dpOnly'] == 'no', key)
        require(row['edit_final'] == row['sk_grid'] and row['edit_tiles'] == row['tiles'], key)
    print('measurements', Counter(row['arm'] for row in measured))
    rate_check(measured)
    print('timing only, excluding complex: stratum, arm, n, GM %, median %, sign matches (mean/min)')
    clean = [dict(row, kind=row['stratum'].split()[0]) for row in measured if row['cell'] != '6']
    for key, cells in sorted(groups(clean, 'kind', 'arm').items()):
        deltas = [float(row['meas_delta_mean']) for row in cells]
        print(key, len(cells), round(100 * (geometric_mean(1 + delta for delta in deltas) - 1), 3),
              round(100 * median(deltas), 3), sum(delta * float(row['meas_delta_min']) > 0
                                                for row, delta in zip(cells, deltas)))
    if args.run:
        raw_check(args.run, frozen, measured)


if __name__ == '__main__':
    main()

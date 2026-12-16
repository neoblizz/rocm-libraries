#!/usr/bin/env python3
"""Usage: codex_review_mi300.py [--runs ~/pt-data/codex-review/r20]

Audit the original MI300X frozen/gate/measured publication. Independent
of its analyzer. --runs checks run942, run942b, run942c and val942 logs,
joins by cell and verifies the exact selection of repeat blocks.
"""

import argparse
from collections import Counter
import math
from pathlib import Path
import re
from statistics import geometric_mean, median

from codex_review_codegen import REPORT
from codex_review_remote import (ROOT, bench_row, groups, keyed, ordered_times, paired, read,
                                 require, source_uid, table)


ARMS = ['inc', 'sk3']
DTYPES = {'0': 'f32_r', '3': 'f64_c', '4': 'f16_r', '7': 'bf16_r', '11': 'f8_fnuz_r', '12': 'bf8_fnuz_r'}
RATES = ROOT / 'polymorphic-tensile/data/codex_review_rates_gfx942.csv'


def product(source):
    return math.prod(int(source[key]) for key in ('M', 'N', 'B', 'K'))


def check_problem(text, source):
    result, naive = bench_row(text)
    height, width, batch, depth = (int(source[key]) for key in ('M', 'N', 'B', 'K'))
    complex_type = source['pt_DataType'] == '3'
    expected = dict(m=height, n=width, batch_count=batch, k=depth, grouped_gemm=0,
                    stride_a=height * depth, stride_b=depth * width, stride_c=height * width,
                    stride_d=height * width, ldc=height, ldd=height, alpha='(1;0)' if complex_type else 1,
                    beta='(0;0)' if complex_type else 0, activation_type='none', bias_vector=0,
                    scaleA=0, scaleB=0, scaleC=0, scaleD=0, use_gpu_timer=0, rotating_buffer=512,
                    c_type=DTYPES[source['pt_DestDataType']], d_type=DTYPES[source['pt_DestDataType']],
                    compute_type='xf32_r' if source['pt_F32XdlMathOp'] == '10' else
                    ('f64_r' if complex_type else 'f32_r'))
    for side, normal, transposed in [('A', height, depth), ('B', depth, width)]:
        trans = source['pt_Transpose' + side] == 'True'
        conj = source['pt_ComplexConjugate' + side] == 'True'
        expected['trans' + side] = ('C' if conj else 'T') if trans else 'N'
        expected['ld' + side.lower()] = transposed if trans else normal
        expected['swizzle_' + side.lower()] = int(source['pt_SwizzleTensor' + side] == 'True')
        dtype = source['pt_DataType' + side] or source['pt_DataType']
        if dtype in ('13', '14'):
            dtype = '11' if (dtype == '13') == (side == 'A') else '12'
        expected[side.lower() + '_type'] = DTYPES[dtype]
    for key, value in expected.items():
        require(result[key] == str(value), (source['cell'], key, result[key], value))
    require(naive == result['hipblaslt-Gflops' if complex_type else 'us'], source['cell'])
    if complex_type:
        require(math.isclose(float(naive) * float(result['us']), 8 * product(source) / 1000,
                             rel_tol=2e-5), (source['cell'], 'units'))
    return result


def probe(folder, source, meta, uid, counts):
    cell = source['cell']
    path = folder / 'logs' / f'cell{cell}.log'
    logs = path.read_text().split('## ')[1:]
    sections = dict(item.split('\n', 1) for item in logs)
    expected = ['discover rc=0', 'summary inc rc=0', 'summary sk3 rc=0']
    discovery = sections['discover rc=0']
    hits = re.findall(r'--Solution index:\s*(\d+)\s+--Solution UID:\s*(\w+)\s+--Solution name:\s*(\w+)', discovery)
    actual = {(index, token) for index, token, name in hits if
              name.replace('_K1_', '_') == meta['inc_kernel'].replace('_K1_', '_')}
    require((meta['inc_index'], uid) in actual, (cell, 'incumbent UID'))
    require(int(meta['sk3_index']) == int(meta['inc_index']) + 1, (cell, 'edit index'))
    for arm in ARMS:
        check_problem(sections[f'summary {arm} rc=0'], source)
        counts['summaries'] += 1
        if product(source) > 3e11:
            require(meta.get(arm + '_valid', 'skipped(size)') == 'skipped(size)', cell)
            continue
        first = folder.name == 'run942'
        status = 255 if first else {'pass': 0, 'FAIL': 2}[meta[arm + '_valid']]
        action = f'validate {arm} rc={status}'
        expected.append(action)
        counts[f'validate rc={status}'] += 1
        if first:
            continue
        result = check_problem(sections[action], source)
        if status == 2:
            require(f"library index {meta[arm + '_index']}, kernel " in sections[action], cell)
        else:
            require(math.isfinite(float(result['norm_error'])), cell)
    require(len(logs) == len(sections) and list(sections) == expected, (path.name, list(sections), expected))
    summary = sections['summary sk3 rc=0']
    fields = dict(re.findall(r'^    (\w+) += (.+)$', summary, re.M))
    require('WorkAssignment=StaticGrid EffectiveWorkAssignment=StaticGrid' in summary and
            'NA (work-queues not used)' in summary and fields['isDynamic'] == 'no', cell)
    require(fields['reduction'].split('(')[0] == source['reduction'], cell)
    for field in ('final', 'tiles', 'skTiles', 'skSplit', 'selected', 'changedBy', 'dpOnly',
                  'given', 'required', 'source', 'partials'):
        require(fields[field] == meta['sk3_' + field], (cell, field))
    require(fields['workspaceDPFallback'] == fields['treeBoundsFallback'] == fields['dpOnly'] == 'no', cell)
    require(fields['tiles'] == source['tiles'] and fields['selected'] == fields['final'], cell)
    final = int(fields['final'])
    size = final * math.prod(int(source[key]) for key in ('mt0', 'mt1', 'ws_bpe'))
    required = size if int(fields['tiles']) % final else 0
    require(int(fields['required'].split()[0]) == required and fields['given'] == fields['required'] and
            fields['allocated'] == ('yes' if required else 'no'), (cell, 'workspace'))


def verify_times(source, result, rows, iterations):
    times = ordered_times(rows, ARMS, 6, iterations)
    values, ratios = paired(times['inc'], times['sk3'])
    values['pred_error_mid'] = values['meas_delta_mean'] - float(source['predicted_delta'])
    for key, value in values.items():
        require(round(value, 3 if key.endswith('_us') else 4) == float(result[key]), (source['cell'], key))
    if source['pt_DataType'] == '3':
        factor = 8 * product(source) / 1000
        values, ratios = paired(*([factor / rate for rate in times[arm]] for arm in ARMS))
        print('inverted rates', source['cell'], 'mean us, mean/min/floor %, faster blocks',
              *(round(values[key], 2) for key in ('inc_mean_us', 'edit_mean_us')),
              *(round(100 * values[key], 3) for key in ('meas_delta_mean', 'meas_delta_min', 'floor_used')),
              sum(delta < 0 for delta in ratios))
    return values, ratios


def raw_check(root, frozen, measured, rates):
    validated = keyed(read(root / 'val942/meta.csv'), 'cell')
    require(set(validated) == set(frozen) and not read(root / 'val942/timing.csv'), 'validation inventory')
    counts = Counter()
    selected = {}
    uids = {key: source_uid(frozen[key]) for key in measured}
    for name, expected in [('run942', 28), ('run942b', 4), ('run942c', 3)]:
        folder = root / name
        slots = groups(read(folder / 'timing.csv'), 'cell')
        meta = keyed(read(folder / 'meta.csv'), 'cell')
        require(len(slots) == expected and set(slots) == {key for key in meta if meta[key]['status'] == 'measured'}, name)
        for key, rows in slots.items():
            probe(folder, frozen[key], meta[key], uids[key], counts)
            ordered_times(rows, ARMS, 6, meta[key]['iters'])
            if key in selected:
                require(key == ('20',) and name == 'run942c', 'unexpected overlap')
            selected[key] = meta[key], rows
    require(set(selected) == set(measured) == {key for key in validated if validated[key]['status'] == 'validated'},
            'run selection')
    for key, (record, rows) in selected.items():
        result, valid = measured[key], validated[key]
        probe(root / 'val942', frozen[key], valid, uids[key], counts)
        shifts = {int(valid[arm + '_index']) - int(record[arm + '_index']) for arm in ARMS}
        require(len(shifts) == 1 and shifts <= {0, 2}, key)
        counts['index shift ' + str(shifts.pop())] += 1
        for arm, prefix in [('inc', 'inc'), ('sk3', 'edit')]:
            require(valid[arm + '_kernel'] == record[arm + '_kernel'] == result[prefix + '_kernel'], key)
            require(valid[arm + '_valid'] == result[prefix + '_valid'], key)
        for field in ('final', 'selected', 'tiles', 'skTiles', 'dpOnly', 'changedBy', 'effective',
                      'partials', 'required', 'given'):
            require(valid['sk3_' + field] == record['sk3_' + field] == result['edit_' + field], (key, field))
        if key in rates:
            require(rows == rates[key], (key, 'archived rates'))
            continue
        values, ratios = verify_times(frozen[key], result, rows, record['iters'])
        counts['noncomplex unanimous blocks'] += all(delta * values['meas_delta_mean'] > 0 for delta in ratios)
        if result['guard'] == 'enable':
            require(all(delta < -values['floor_used'] for delta in ratios), (key, 'not uniform win'))
            print('winner', key[0], 'block range %', *(round(100 * value, 3) for value in (min(ratios), max(ratios))))
    print('retained slots', sum(len(rows) for _, rows in selected.values()), dict(counts))


def summarize(label, rows):
    errors, coverage = [], Counter()
    for row in rows:
        delta, prediction, low, high, floor = (float(row[key]) for key in
                                               ('meas_delta_mean', 'predicted_delta', 'delta_best', 'delta_worst', 'floor_used'))
        errors.append(100 * abs(delta - prediction))
        coverage['below' if delta < low - floor else 'above' if delta > high + floor else 'inside'] += 1
        coverage['same sign'] += delta * prediction > 0
        coverage['predict zero'] += prediction == 0
        coverage['same negative indicator'] += (delta < 0) == (prediction < 0)
        coverage['same positive indicator'] += (delta > 0) == (prediction > 0)
        coverage['mean/min agree'] += delta * float(row['meas_delta_min']) > 0
    print(label, len(rows), 'median absolute error pp', round(median(errors), 3), dict(coverage))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=Path)
    args = parser.parse_args()
    frozen, gate, report = [keyed(table(REPORT, f'data/feature_enable_p2_{kind}_gfx942.csv'), 'cell')
                            for kind in ('frozen', 'gate', 'measured')]
    measured = {key: row for key, row in report.items() if row['blocks']}
    require(len(frozen) == 45 and set(frozen) == set(gate) == set(report), 'frozen cells')
    require(len(measured) == 34 and set(measured) == {key for key, row in gate.items() if row['bench'] == 'run'},
            'gate selection')
    rates = groups([{('us' if key == 'gflop_s' else key): value for key, value in row.items()}
                    for row in read(RATES)], 'cell')
    require(set(rates) == {key for key in measured if frozen[key]['pt_DataType'] == '3'}, 'complex rows')
    for key, result in report.items():
        source = frozen[key]
        require(all(result[field] == source[field] for field in source.keys() & result.keys()), key)
        if key not in measured:
            continue
        require(result['arm'] == 'sk3' and result['blocks'] == '6' and result['n_inc'] == result['n_edit'] == '12', key)
        require(result['edit_effective'] == 'StaticGrid' and result['edit_dpOnly'] == 'no', key)
        if key in rates:
            verify_times(source, result, rates[key], rates[key][0]['iters'])
        faster = max(float(result[name]) for name in ('meas_delta_mean', 'meas_delta_min')) < -float(result['floor_used'])
        valid = result['inc_valid'] == result['edit_valid'] == 'pass'
        require((result['guard'] == 'enable') == (valid and faster and source['decision'] == 'candidate'), key)
    print('validation', Counter((row['inc_valid'], row['edit_valid']) for row in measured.values()))
    clean = [row for key, row in measured.items() if key not in rates and row['inc_valid'] == row['edit_valid'] == 'pass']
    noncontrol = [row for row in measured.values() if not row['stratum'].startswith('S0')]
    summarize('published non-S0 (includes bad units)', noncontrol)
    summarize('valid noncomplex non-S0', [row for row in clean if row in noncontrol])
    summarize('valid noncomplex nonzero predictions', [row for row in clean if float(row['predicted_delta'])])
    auto = [row for row in clean if row['stratum'].startswith('S4') and frozen[row['cell'],]['gsu_auto'] == 'True']
    for cohort in (auto, [row for row in auto if row['cell'] != '44']):
        print('valid auto S4', [row['cell'] for row in cohort], 'median %',
              round(100 * median(float(row['meas_delta_mean']) for row in cohort), 3))
    winners = [row for row in clean if row['guard'] == 'enable']
    require([row['cell'] for row in winners] == ['11', '12', '15'], 'winner set')
    factors = [1 + float(row['meas_delta_mean']) for row in winners]
    for size in (len(winners), len(clean), len(measured), len(frozen)):
        print('guarded GM, others assumed unchanged, n', size,
              round(100 * (geometric_mean(factors + [1] * (size - len(winners))) - 1), 3))
    if args.runs:
        raw_check(args.runs, frozen, measured, rates)


if __name__ == '__main__':
    main()

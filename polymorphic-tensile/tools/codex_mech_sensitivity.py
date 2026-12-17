#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_sensitivity.py [--check]  # R10, fixed forecasts only."""

import argparse
from collections import defaultdict
import json
from statistics import median

from codex_mech import require
from codex_mech_graph import OUT, publish
from codex_mech_replay import STREAM, TRANSFER, digest, index, pinned, table
from codex_mech_score import FREEZE, MODELS, loss, summarize


SCORE = '289cdc640bdc0c22f701f64c81c89bf057c5ca99'
DIRECT = 'e08f162e7fe426744a21a475e3db8a99953160ed9470948c6c6b860dc2c0a687'


def scored():
    pinned('tools/codex_mech_score.py', SCORE)
    report = json.loads(pinned('graph/edits/codex-mech-heldout.json', SCORE))
    require(report['forecast_commit'] == FREEZE and report['forecast_sha256'] ==
            digest(pinned('graph/edits/codex-mech-frozen.json', FREEZE)), 'stale forecasts')
    rows = [row for group in report['edits'] for row in group['predictions']]
    require(len(rows) == 43 and all(row['admitted'] is True for row in rows), 'wrong admission')
    return index(rows, 'key')


def direct(rows):
    raw = (OUT / 'direct.json').read_bytes()
    require(digest(raw) == DIRECT, 'changed direct archive')
    data = json.loads(raw)
    require(data['forecast_commit'] == FREEZE and set(data['contrasts']) == {row['key'] for row in rows},
            'unmatched direct contrasts')
    result = []
    for row in rows:
        pair = data['pairs'][row['cell']]
        require(pair['identity'] == row['identity'] and len(pair['blocks']) == 4, 'pairing drift')
        values = []
        for rep, block in enumerate(pair['blocks']):
            require(block['source'] == f'time_{row["cell"]}_rep{rep}.txt', 'order mismatch')
            values.append(100 * (block[row['arm']] / block['uso1'] - 1))
        expected = median(values)
        require(data['contrasts'][row['key']] == dict(pct=values, median_pct=expected), 'direct recovery')
        result.append(dict(row, measured_pct=expected,
                           losses={name: loss(0.0 if name == 'zero' else row[name], expected) for name in MODELS}))
    return result


def point(rows):
    errors = defaultdict(list)
    for row in rows:
        errors[row['problem']].append(row['losses'])
    estimates = [median(median(entry[model] for entry in group) for group in errors.values())
                 for model in ('pred_pct', 'zero')]
    return dict(problems=len(errors), graph=estimates[0], zero=estimates[1], gap=estimates[0] - estimates[1])


def sensitivity(rows):
    result = summarize(rows, ['pred_pct', 'zero'], ['zero'])
    kernels = sorted({row['kernel'] for row in rows})
    if len(kernels) > 1:
        result['without_kernel'] = {kernel: point([row for row in rows if row['kernel'] != kernel])
                                    for kernel in kernels}
        gaps = [item['gap'] for item in result['without_kernel'].values()]
        result['gap_range'] = [min(gaps), max(gaps)]
    return result


def diagnose():
    rows = scored()
    original = json.loads(pinned('graph/codex-mech/scores.json', SCORE))['panels']
    stream = index(table(STREAM.format('cells')), 'cell')
    p3 = index([row for row in table(TRANSFER.format(3, 'measured')) if row['arm'] == 'sk3'], 'cell')
    nulls = {}
    for key, row in rows.items():
        if row['cohort'] == 'split':
            continue
        if row['cohort'] == 'stream':
            cell = stream[row['cell']]
            values = [float(cell[field]) for field in ('aa_null_pct', 'sk_null_pct')]
        else:
            cell = p3[row['cell']]
            values = [100 * float(cell[field]) for field in ('aa_noise_maxabs', 'edit_null_maxabs')]
        require(cell['citation'] in row['evidence'] and all(0 <= value < float('inf') for value in values),
                'unbound arm null')
        nulls[key] = dict(inc_pct=values[0], edit_pct=values[1], both_le_5=max(values) <= 5, source=cell['citation'])
    all_direct = direct([row for row in rows.values() if row['cohort'] == 'split'])
    result = {}
    for name in ('split', 'split-under', 'split-full', 'SP', 'S', 'P', 'WC', 'transfer-p3'):
        group = [rows[key] for key in original[name]['keys']]
        result[name] = sensitivity(group)
        if name.startswith('split'):
            result[name + '-direct'] = sensitivity([row for row in all_direct if row['key'] in original[name]['keys']])
        else:
            result[name + '-both'] = sensitivity([row for row in group if nulls[row['key']]['both_le_5']])
    return dict(status='post hoc sensitivity, no change to declared primary endpoints', forecast_commit=FREEZE,
                score_commit=SCORE, direct_sha256=DIRECT, nulls=nulls, panels=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    report = diagnose()
    publish(OUT / 'sensitivity.json', report, parser.parse_args().check)
    for name, stats in report['panels'].items():
        values = stats['against']['zero']['pred_pct']
        print(f'{name:21s} {stats["problems"]:2}', *(f'{value:+.5f}' for value in
              [*stats['scores'].values(), values['delta'], *values['ci95'], *stats.get('gap_range', [])]))

#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/diagnostics.py [--write] — post-score bounds, not new prices."""

import argparse
from math import log1p
from statistics import median

import device
import model
import score
from panel import EDITS, HERE, digest, encode, load, publish, require


SCORED = 'e0cc1a380f9f774da875325c9b40399b267bfd98'
BOUNDS = EDITS / 'codex-struct-limits.json'


def verified():
    for name in ('score.py', 'stats.py'):
        device.committed(HERE / name, SCORED)
    trials, scores = score.score()
    for path, document in ((score.HELD, trials), (score.SCORE, scores)):
        require(encode(document) == device.committed(path, SCORED), 'not the registered result')
    return load(device.committed(device.FROZEN, score.FREEZE)), trials, scores['primary']


def envelope(forecast, observed, slack):
    before, after = [arm['units_us'] for arm in forecast['arms']]
    if forecast['family'] == 'cap':
        require(before[model.COHORT] == after[model.COHORT] > 0 and
                before[model.DIVERGENCE] >= after[model.DIVERGENCE] >= 0, 'not a monotone reuse contrast')
        return dict(upper_pct=0., outside_by_pp=max(0., observed), beyond_null=observed > slack)
    hot, excess = before[model.HOT], before[model.ESCAPE]
    idle_ref, idle_edit = before[model.IDLE], after[model.IDLE]
    require(hot == after[model.HOT] > 0 and excess == after[model.ESCAPE] >= 0 and
            idle_ref >= idle_edit >= 0 and before[model.PASS] == 0 < after[model.PASS],
            'not a common-floor split')
    common = hot + excess
    lower = 100 * ((common + idle_edit) / (common + idle_ref) - 1)
    allowed = 1 + (observed + slack) / 100
    maximum = ((allowed * (hot + idle_ref) - hot - idle_edit) / (hot * (1 - allowed))
               if allowed < 1 else None)
    return dict(lower_pct=lower, outside_by_pp=max(0., lower - observed), beyond_null=lower > observed + slack,
                excess_over_hot=excess / hot, max_compatible_excess_over_hot_with_null=maximum)


def diagnose(row, forecast):
    observed, price = row['measured_delta'], row['prices']['model']
    predicted_log, measured_log = log1p(price / 100), log1p(observed / 100)
    improves = predicted_log * (2 * measured_log - predicted_log) > 0
    blocks = row['ratios']
    abba, baab, early, late = [100 * (median(part) - 1) for part in
                               (blocks[::2], blocks[1::2], blocks[:3], blocks[-3:])]
    slack = max(row['null_pct'])
    return dict(index=row['index'], family=row['family'], prediction_pct=price, measured_delta=observed,
                evidence=row['evidence'], larger_null_pct=slack, beyond_null=abs(observed) > slack,
                correct_sign=price * observed > 0, beats_zero=improves,
                abba_pct=abba, baab_pct=baab, order_reversal=abba * baab < 0,
                first_three_pct=early, last_three_pct=late, time_reversal=early * late < 0,
                envelope=envelope(forecast, observed, slack))


def document():
    frozen, trials, primary = verified()
    rows = {key: diagnose(row, frozen['predictions'][key]) for key, row in trials['edits'].items()}
    panels = {}
    for label, support in primary['panels'].items():
        selected = {key: rows[key] for key in support['cases']}
        fields = ('beats_zero', 'correct_sign', 'beyond_null', 'order_reversal', 'time_reversal')
        panels[label] = dict(count=len(selected), **{field: sum(item[field] for item in selected.values())
                                                      for field in fields},
                             outside_with_null=[key for key, item in selected.items() if item['envelope']['beyond_null']])
    return dict(schema='codex-struct/limits/1', session='codex-struct', scores=SCORED,
                status='post hoc necessary conditions only; no new predictions, decisions or fits',
                input_sha256=digest(encode(trials)), graph_paths='graph/edits/codex-struct-frozen.json:predictions',
                bounds=dict(cap='common C, nonnegative reuse charge, D_edit <= D_ref: ratio <= 1',
                            split='common A=H+E, 0<=idle<=1, post>=0: ratio >= (A+I_edit)/(A+I_ref)',
                            slack='larger median arm null, pp; NOT an uncertainty interval'),
                panels=panels, edits=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = document()
    publish(BOUNDS, result, args.write)
    for name, panel in result['panels'].items():
        print(name, panel)

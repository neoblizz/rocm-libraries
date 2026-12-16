#!/usr/bin/env python3
"""Usage: codex_review_serial.py MAG_REV — exact anchored stream envelope; no optimization or fitting."""

import argparse
import ast
from collections import Counter
import math

from codex_review_corefolds import cell_of, load
from codex_review_graphrows import Snapshot
from codex_review_mag_score import freeze, replay
from codex_review_queue import require


def bounds(evaluator):
    program = ast.parse(evaluator.text('tools/graph_core_eval.py'))
    value, = [node.value for node in program.body if isinstance(node, ast.Assign) and
              any(isinstance(target, ast.Name) and target.id == 'BOUNDS' for target in node.targets)]
    limits = ast.literal_eval(value)
    expected = dict(t_fixed_us=(0., 9.), sk_fixed_us=(-2., 10.), sk_tile_us=(-1., 5.), ws_probe_us=(-5., 20.))
    require({key: limits[key] for key in expected} == expected, 'unexpected service domain')
    return expected


def interval(path, duration, steal, limits, signed):
    if path['degraded']:
        return 0., 0.
    ratio = (path['sk_path'] + path['fix']) / path['dp_path']
    floor = path['traffic_sk'] / path['bw_tier_Bpus']
    lower = max(.05 * duration, duration - limits['t_fixed_us'][1])
    upper = duration - limits['t_fixed_us'][0]
    require(0 < lower <= upper and ratio == path['path_ratio'] and floor > 0, 'invalid bounds')
    if path['whole'] and path['sk_path'] == path['dp_path']:
        low = high = 0.
    else:
        def residual(work):
            return max((ratio - 1) * work, floor - work)
        ends = [residual(lower), residual(upper)]
        high = max(ends)
        low = min(*ends, residual(min(upper, max(lower, floor / ratio))))
    if signed:
        def offset(side):
            return (limits['sk_fixed_us'][side] + path['segs'] * limits['sk_tile_us'][side] +
                    int(steal) * limits['ws_probe_us'][side])
        low += offset(0)
        high += offset(1)
    return tuple(max(-99., 100 * delta / duration) for delta in (low, high))


def audit(snapshot):
    rows, _ = replay(snapshot)
    evaluator, _, _ = freeze(snapshot)
    limits = bounds(evaluator)
    counts, missed = Counter(), Counter()
    with load(evaluator) as graph:
        priors = graph.load_constants(None)
        require(all(priors[key] == 0 for key in limits), 'nonzero service prior')
        for mid, row in rows.items():
            if row['family'] != 'streamk+ws':
                continue
            if row['base_edit']:
                require(row['edit_id'] == 'ws_SQ', mid)
                counts['excluded S/Q'] += 1
                continue
            cell, _, refused = graph.apply_edit(cell_of(row, False), graph.parse_edit(row['edit']))
            require(not refused and cell['TPS'] == 'SK' and row['floor'], mid)
            plan = graph.streamk_structure(cell)
            duration, guard = float(row['base_us']), float(row['noise_pct'])
            require(0 < duration < math.inf and 0 <= guard < math.inf and plan['gsu_eff'] == int(row['GSU_inc']), mid)
            steal = bool(cell.get('WQS'))
            prediction = 100 * max(-.99, graph.streamk_from_structure(plan, priors, steal, duration))
            require(abs(prediction - row['id_anchored']) <= .0000005001, mid)
            label = row['arch'], 'g>1' if plan['gsu_eff'] > 1 else 'g=1'
            counts[label] += 1
            previous = (prediction, prediction)
            for scope, signed in (('fixed-only', False), ('full', True)):
                low, high = interval(plan, duration, steal, limits, signed)
                require(low - 1e-9 <= previous[0] <= previous[1] <= high + 1e-9, (mid, scope))
                previous = low, high
                gap = max(0., low - row['observed'], row['observed'] - high)
                if gap > guard:
                    missed[label, scope] += 1
                if mid in ('m46b2966ba5', 'mff6e741a69') or (signed and gap > guard):
                    print(mid, scope, 'base us, DP steps, SK steps, fix, segs', duration, plan['dp_path'],
                          plan['sk_path'], plan['fix'], plan['segs'], 'prior %, limits, measured, guard, miss beyond guard',
                          *(round(value, 6) for value in (prediction, low, high, row['observed'], guard, max(0., gap-guard))))
    require(sum(counts.values()) == 61 and counts.pop('excluded S/Q') == 4, 'wrong support')
    print('arch / regime / direct rows / impossible fixed-only / impossible full')
    for key in sorted(counts):
        print(*key, counts[key], missed[key, 'fixed-only'], missed[key, 'full'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    audit(Snapshot(parser.parse_args().revision))

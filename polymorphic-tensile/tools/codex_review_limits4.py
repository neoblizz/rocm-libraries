#!/usr/bin/env python3
"""Usage: codex_review_limits4.py MECH_REV — symbolic service paths, interval inversion and P3 sensitivity."""

import argparse
from collections import Counter

from codex_review_cross4 import REPORT as CROSS, RESULTS, read
from codex_review_id4 import near, timeline
from codex_review_mech4 import EDITS, REPORT
from codex_review_phase3 import keyed
from codex_review_pub4 import published
from codex_review_queue import ceildiv, require
from codex_review_schedule4 import partition
from codex_review_score4 import Contrast, bootstrap, show
from codex_review_sktime3 import CELLS
from codex_review_support4 import archive


PIN = '729b8a9d9a1'
BOUNDS = 'graph/codex-mech/bounds.json'
SENSITIVITY = 'graph/codex-mech/sensitivity.json'
GUARD = 'graph/edits/codex-mech-guard.json'
P3 = 'data/feature_enable_p3_measured_gfx942.csv'


def inverse(values, weights, target, margin):
    """Rational interpolation of the two endpoint prices weighted by baseline service."""
    first, last = values
    begin, end = weights
    require(min(weights) > 0 and margin > 0, 'nonpositive scale')
    low, high = max(target - margin, min(values)), min(target + margin, max(values))
    if low > high:
        return None
    if first == last:
        return [0., 1.]

    def solve(value):
        left = (value - first) * begin
        return left / (left + (last - value) * end)
    return sorted(map(solve, (low, high)))


def envelope(row):
    """Propagate symbolic (ordinary iterations, partial operations) through actual joins."""
    tile, rule = row['tile'], row['regime']
    grid, packed = rule['grid'], rule['packed']
    steps = ceildiv(tile['depth'], tile['step'])
    tiles = ceildiv(tile['rows'], tile['height']) * ceildiv(tile['cols'], tile['width'])
    if rule['reduction'] == 'parallel(DP)':
        require(grid == tiles * packed and packed == rule['factor'], 'conversion packing')
        return [(ceildiv(steps, packed), 1 + packed)]
    require(rule['reduction'] == 'tree', 'schedule type')
    boundaries = partition(tiles, steps, grid, packed, False)
    shift = (tiles - packed) // grid * steps
    finish = [{(shift, 0)} for _ in range(grid)]
    worker = 0
    for tile_id in range(packed):
        left, end = tile_id * steps, (tile_id + 1) * steps
        owner = worker
        while left < end:
            stop = min(end, boundaries[worker+1])
            require(stop > left, 'invalid partition')
            finish[worker] = {(loops + stop - left, count + int(worker != owner)) for loops, count in finish[worker]}
            if owner != worker:
                finish[owner] = {(loops, count + 1) for loops, count in finish[worker] | finish[owner]}
            worker += int(stop == boundaries[worker+1])
            left = stop
    require(worker == grid, 'worker coverage')
    candidates = set.union(*finish)
    return sorted(line for line in candidates if not any(other != line and other[0] >= line[0] and other[1] >= line[1]
                                                        for other in candidates))


def caps(row, margin, params):
    state, tile = row['details'], row['tile']
    clock, launch = row['regime']['anchor_us'], params['dispatch_us']
    service = clock - launch
    panel = tile['step'] * (tile['height'] * tile['left'] + tile['width'] * tile['right'])
    unit = 4 * tile['height'] * tile['width'] / panel
    lines = envelope(row)
    span = max(loops + unit * count for loops, count in lines)
    near(state, dict(longest=span, raw=max(loops for loops, _ in lines)))
    overhead = params['setup_us'] + launch * state['parallel'] + params['peer_us'] * state['rounds']
    weights = (state['avg_dp'], state['longest_dp'])
    post = (state['avg_sk'], span)
    relaxed = [100 * service / clock * (after / before - 1) for before, after in zip(weights, post, strict=True)]
    endpoints = [value + 100 * overhead / clock for value in relaxed]
    impossible = min(relaxed) > row['measured_pct'] + margin
    bound = None
    if impossible and state['transfers']:
        limit = (row['measured_pct'] + margin) * clock / (100 * service) + 1
        ranges = [[(weights[0], state['fix_bytes'] / (304 * panel))],
                  [(loops, count * unit) for loops, count in lines]]
        feasible = []
        for weight, candidates in zip(weights, ranges, strict=True):
            if all(offset <= weight * limit for offset, _ in candidates):
                feasible.append(min((weight * limit - offset) / slope for offset, slope in candidates if slope))
        require(feasible and 0 <= max(feasible) < 1, 'positive service bound not established')
        bound = max(feasible)
    return dict(paths=lines, endpoints_pct=endpoints, min_pct_without_sk_charges=min(relaxed),
                unreachable_with_nonnegative_sk_cost=impossible, necessary_partial_ratio_cap=bound,
                exposure_interval=inverse(endpoints, weights, row['measured_pct'], margin))


def split(row, margin):
    before, after = (row['details'][arm] for arm in ('base', 'edit'))
    weights = [before['serial'], before['serial'] + before['idle']]
    endpoints = [100 * ((after['serial'] + mode * after['idle']) / size - 1) for mode, size in enumerate(weights)]
    return dict(endpoints_pct=endpoints, edge_active=bool(before['idle'] or after['idle']),
                exposure_interval=inverse(endpoints, weights, row['measured_pct'], margin))


def audit(target):
    timeline(target, ((PIN, (BOUNDS, SENSITIVITY, GUARD)), (RESULTS, (CROSS,))), start=REPORT)
    report, saved, sensitivity, guard = (read(target, path) for path in (EDITS, BOUNDS, SENSITIVITY, GUARD))
    source = archive()
    tables = dict(stream=keyed(source.csv(CELLS).values(), 'cell'),
                  p3=keyed([row for row in source.csv(P3).values() if row['arm'] == 'sk3'], 'cell'))
    rows = [row for group in report['edits'] for row in group['predictions']]
    require(len(rows) == 43 and [row['key'] for row in rows] == list(saved['cases']), 'bounds roster')
    counts, kept, partial, controls = Counter(), [], {}, []
    for row in rows:
        key, family = row['key'], row['cohort']
        margin = row['noise_pct']
        if family == 'split':
            result = split(row, margin)
        else:
            measured = tables[family][row['cell'],]
            if family == 'stream':
                nulls = [float(measured[name]) for name in ('aa_null_pct', 'sk_null_pct')]
            else:
                nulls = [100 * float(measured[name]) for name in ('aa_noise_maxabs', 'edit_null_maxabs')]
            near(sensitivity['nulls'][key], dict(inc_pct=nulls[0], edit_pct=nulls[1], both_le_5=max(nulls) <= 5))
            margin = max(margin, *nulls)
            result = caps(row, margin, report['constants'])
            if family == 'p3' and margin <= 5:
                kept.append(Contrast(key, row['problem'], row['pred_pct'], row['measured_pct']))
            if result['unreachable_with_nonnegative_sk_cost']:
                if row['details']['transfers']:
                    partial[key] = result['necessary_partial_ratio_cap']
                else:
                    controls.append(key)
        near(saved['cases'][key], dict(**result, kernel=row['kernel'], observed_pct=row['measured_pct'], margin_pp=margin))
        counts[family, result['exposure_interval'] is not None] += 1
    require(list(partial) == [row['key'] for row in guard['predictions']] and
            controls == [row['key'] for row in guard['zero_cut_controls']], 'guard evidence')
    print('family, interval exists', dict(counts), 'relaxed kappa maxima', partial, 'zero-transfer controls', controls)
    print('P3 both-arm margin <=5%', [item.label for item in kept])
    show('P3 sensitivity', bootstrap(kept))
    recent = read(target, CROSS)
    for row in recent['edits'][0]['predictions']:
        near(row['consistency'], caps(row, row['check_margin_pp'], report['constants']))
    print('M3 margins and consistency intervals checked')
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    audit(published('codex-mech', parser.parse_args().revision))

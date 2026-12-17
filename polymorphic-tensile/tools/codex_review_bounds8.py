#!/usr/bin/env python3
"""Usage: PYTHONPATH=$F2/tools:$EXT/py python3 -PBO tools/codex_review_bounds8.py [--phase6|--plateau] [--keys]."""

import argparse
from math import ceil, isclose, log
from statistics import mean, median

from graph_origami.evidence import encode, git, parse, require, sha, unique, verified
from underfill import model
from underfill.design import roofs, series


REGISTRATION = 'ba0e51b3f138cc642c39656fae5872a5964f22c6'


def checked_graph():
    git('merge-base', '--is-ancestor', model.BASE, 'origin/polymorphic-tensile')
    git('merge-base', '--is-ancestor', REGISTRATION, 'origin/pt/codex-underfill')
    for name in ('model.py', 'design.py', 'roof.cpp'):
        verified('tools/underfill/' + name, REGISTRATION)
    return parse(verified(model.GRAPH, model.BASE))


def pairs():
    design = model.plan()
    graph = checked_graph()
    diagnostic = parse(verified(model.OUT / 'roofs.json', REGISTRATION))
    bounds = {arch: {} for arch in model.ARCHES}
    for row in design['rows']:
        if row['role'] != 'panel':
            continue
        baseline, peak = [], []
        frozen = diagnostic['rows'][row['id']]
        for (item, roof), expected in zip(model.endpoints(design, row, graph), frozen, strict=True):
            cycles, post = item.pop('cycles'), item.pop('native_post')
            require(encode(item) == encode(expected) and (post > 0) == (item['parts'] > 1), 'endpoint drift')
            base = cycles['ext+cost']
            fastest = roof.price(base, item['terms']['peak_l2'])
            require(0 < fastest <= base == roof.price(base, item['share']), 'non-monotone endpoints')
            baseline.append(base)
            peak.append(fastest)
        require(len(baseline) == 2, 'missing arm')
        nominal = baseline[1] / baseline[0]
        low, high = peak[1] / baseline[0], baseline[1] / peak[0]
        bounds[row['arch']][row['id']] = dict(nominal=nominal, limits=[low, high],
            movement=max(log(high / nominal), log(nominal / low)), flippable=low <= 1 <= high)
    require(len(bounds['gfx942']) == 36 and len(bounds['gfx1201']) == 18, 'partial design')
    return bounds


def phase6():
    """Can the F2 cap explain the old C16 discrepancy? Retrospective, no parameter fits."""
    graph = checked_graph()

    def load(name):
        return parse(verified('graph/splitcost/' + name + '.json', model.BASE))

    plan, prices, capture, report = map(load, ('plan', 'test-freeze', 'test', 'scores'))
    require(sha(encode(plan)) == prices['plan_sha256'] == capture['plan_sha256'] == report['plan_sha256']
            and report['freeze_sha256'] == sha(encode(prices)) and report['test_sha256'] == sha(encode(capture))
            and prices['constants_sha256'] == model.RATES == report['constants_sha256'], 'wrong C16 data')
    groups = {name: {} for name in ('long4', 'bridge2', 'near2')}
    scores = unique((case['id'], case) for case in report['rows'])
    for row in plan['rows']:
        if row['arch'] != 'gfx942' or row['role'] != 'test' or row['stratum'] not in groups:
            continue
        case, uid = row['id'], row['uid']
        score = scores.pop(case)
        if 'observed' not in score:
            require(case in prices['refused'] or case in capture['refused'], 'unexplained missing timing')
            continue
        price, raw = prices['forecasts'][case], capture['passed'][case]
        require(all(row[key] == price[key] == score[key] for key in ('uid', 'index', 'body', 'symbol'))
                and all(row[key] == score[key] for key in ('stratum', 'parts', 'arch', 'problem', 'tiles', 'slots'))
                and raw['attempt_sha256'] == score['attempt_sha256'] and price['delta_pct'] == score['prices']
                and row['cell']['dtype'] == 'bf16' and uid not in groups[row['stratum']], 'bad historical join')
        blocks = raw['blocks']
        require(len(blocks) == 8 and len(raw['host_slots']) == 32 and all(len(block) == 2 and all(
            len(pair) == 2 and all(isinstance(value, float) and 0 < value < 1e6 for value in pair)
            for pair in block) for block in blocks), 'invalid historical blocks')
        times = [median(mean(block[arm]) for block in blocks) for arm in (0, 1)]
        require(times == score['median_us'], 'arm timing drift')
        grids = (row['tiles'], row['tiles'] * row['parts'])
        activity = [dict(grid=grid, slots=row['slots'], cus=304, active=min(grid, 304), steps=ceil(grid / 304))
                    for grid in grids]
        endpoints = model.endpoints(plan, dict(row, activity=activity), graph)
        baseline, peak = [], []
        for (item, roof), arm in zip(endpoints, ('before', 'after'), strict=True):
            frozen = price[arm]
            base = frozen['cycles']['ext+cost']
            require(item['input_sha256'] == frozen['input_sha256'] and item['launch'] == frozen['launch']
                    and item['cycles']['ext'] == frozen['cycles']['ext'] and item['native_post'] == frozen['native_post']
                    and isclose(base, item['cycles']['ext+cost'], rel_tol=1e-14), 'C14 price mismatch')
            lower = roof.price(base, item['terms']['peak_l2'])
            require(0 < lower <= base == roof.price(base, item['share']), 'non-monotone cap')
            baseline.append(base)
            peak.append(lower)
        original = (baseline[0] / times[0]) / (baseline[1] / times[1])
        low, high = original * peak[0] / baseline[0], original * baseline[1] / peak[1]
        groups[row['stratum']][uid] = dict(id=case, original=original, low=low, high=high,
            max_log_change=max(log(baseline[arm] / peak[arm]) for arm in (0, 1)))
    require(all(group.keys() == groups['long4'].keys() and len(group) == 25 for group in groups.values()),
            'not the C16 transfer support')
    return groups


def historical_summary(series):
    medians = {name: median(item[name] for item in series.values()) for name in ('original', 'low', 'high')}
    return dict(n=len(series), medians=medians, maximum_log_change=max(item['max_log_change'] for item in series.values()),
                reachable_unity=sum(item['low'] <= 1 <= item['high'] for item in series.values()))


def plateau():
    """Synthetic F2 stress: no measured outcomes, no tuned or installed price."""
    design, graph, frozen = model.plan(), checked_graph(), roofs()
    arch = 'gfx1201'
    controls = []
    limits = set()
    for rows in series(design, arch).values():
        reference, = frozen['rows'][rows[-1]['id']]
        require(reference['cycles']['ext+cost'] == reference['peak_bound_cycles'], 'moving reference')
        for row in rows[:-1]:
            (item, roof), = model.endpoints(design, row, graph)
            control, = frozen['rows'][row['id']]
            base = item['cycles']['ext+cost']
            share, peak = item['share'], item['terms']['peak_l2']
            limits.add((share, peak))
            floor = roof.price(base, peak)
            active = row['activity'][0]['active']
            require(encode(dict(item, peak_bound_cycles=floor, sensitive=True)) == encode(control)
                    and log(base / floor) >= .02 and active >= 2, 'probe drift')
            lower, upper = share, peak
            for _ in range(60):
                midpoint = (lower + upper) / 2
                if roof.price(base, midpoint) > floor * (1 + 1e-12):
                    lower = midpoint
                else:
                    upper = midpoint
            require(share < upper <= peak / active * (1 + 1e-10), 'unexpected saturation')
            controls.append((row, roof, base, floor, upper))
    require(len(controls) == 72 and len({row['body'] for row, *_ in controls}) == 6, 'incomplete probe')
    (share, peak), = limits
    stress = {}
    for row, roof, base, floor, inverse in controls:
        train = [limit for other, _, _, _, limit in controls if other['body'] != row['body']]
        require(len(train) == 60, 'fold leak')
        fit = median(train)
        fake = .9 * floor
        stress[row['id']] = dict(inverse=inverse, held_out=fit, fair=share, peak=peak,
                                 loss_before=log(base / fake), loss_after=log(roof.price(base, fit) / fake))
    return {arch: stress}


def censored_summary(points):
    anchors = {(point['fair'], point['peak']) for point in points.values()}
    (share, peak), = anchors
    estimates = [point['held_out'] for point in points.values()]
    return dict(rows=len(points), fair=share, peak=peak, fold_range=[min(estimates), max(estimates)],
                median_interval=[median(item['inverse'] for item in points.values()), peak],
                stock_loss=median(item['loss_before'] for item in points.values()),
                held_out_loss=median(item['loss_after'] for item in points.values()))


def support(series):
    shifts = [item['movement'] for item in series.values()]
    return dict(rows=len(series), maximum_abs_log_shift=max(shifts), median_bound=median(shifts),
                at_least_floor=sum(value >= .02 for value in shifts),
                could_change_sign=sum(item['flippable'] for item in series.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--keys', action='store_true')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--phase6', action='store_true')
    mode.add_argument('--plateau', action='store_true')
    args = parser.parse_args()
    generate, summarize = ((phase6, historical_summary) if args.phase6 else (plateau, censored_summary)
                           if args.plateau else (pairs, support))
    report = generate()
    summary = {group: summarize(values) for group, values in report.items()}
    print(encode(report if args.keys else dict(summary, sha256=sha(encode(report)))).decode(), end='')

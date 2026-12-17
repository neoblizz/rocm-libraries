#!/usr/bin/env python3
"""Usage: PYTHONPATH=$ARCHIVE/tools:$EXT/py python3 -PBO tools/codex_review_bounds8.py [--phase6|--plateau|--freeze] [--keys]."""

import argparse
from math import ceil, isclose, log
from statistics import mean, median

from graph_origami.evidence import encode, git, parse, require, sha, unique, verified
from underfill import model
from underfill.design import roofs, series


REGISTRATION = 'ba0e51b3f138cc642c39656fae5872a5964f22c6'
F3 = 'fb82822d48b6891a309772a83accf9f5cc748b2d'


def checked_graph():
    git('merge-base', '--is-ancestor', model.BASE, 'origin/polymorphic-tensile')
    git('merge-base', '--is-ancestor', REGISTRATION, 'origin/pt/codex-underfill')
    for name in ('model.py', 'design.py', 'roof.cpp'):
        verified('tools/underfill/' + name, REGISTRATION)
    return parse(verified(model.GRAPH, model.BASE))


def forecasts():
    """Audit the F2 probe priors and F3 arm projections, without using the peer scorer or service fitter."""
    git('merge-base', '--is-ancestor', F3, 'origin/pt/codex-underfill')
    frame, graph = model.plan(), checked_graph()
    probe = parse(verified('graph/edits/codex-underfill-probe-freeze.json', REGISTRATION))
    frozen = parse(verified('graph/edits/codex-underfill-arms-freeze.json', F3))
    for name, digest in frozen['evidence'].items():
        require(sha(verified(name, F3)) == digest, 'missing forecast input')
    require(frozen['extension'] == model.extensions.NATIVE and frozen['stock'] == model.STOCK
            and frozen['reference_cycles_per_us'] == 2100 and frozen['registration'] == REGISTRATION,
            'wrong model or units')
    prior, primary = [unique((item['id'], item) for item in entry['rows']) for entry in (probe, frozen)]
    roster = unique((row['id'], row) for row in frame['rows'])
    controls = unique((row['series'], row['id']) for row in roster.values() if row.get('reference'))
    model.DATA = model.build().parent
    stock = model.stock_control()
    rates = parse(verified('graph/splitcost/constants.json', model.BASE))['arches']['gfx942']['rates']
    traces, limits = {}, {}
    for key, row in roster.items():
        if row['arch'] != 'gfx942' and row['role'] != 'probe':
            continue
        traces[key] = []
        for (item, roof), original in zip(model.endpoints(frame, row, graph), stock[key], strict=True):
            count = item['parts']
            post = item['native_post']
            require(roof is not None and original['input_sha256'] == item['input_sha256']
                    and original['effective_su'] == 0 and original['gsu'] == count
                    and original['cycles'] == item['cycles']['stock'] and (post > 0) == (count > 1), 'stock identity')
            cycles = item['cycles']['ext']
            if count > 1:
                output = 2 * row['cell']['M'] * row['cell']['N']
                partial = row['workspace']
                require(row['role'] == 'panel' and count in (2, 4) and partial == 2 * count * output, 'split shape')
                cycles = cycles - post + rates['F'] + rates['R'] * (partial + output) + rates['W'] * (partial - output)
            require(cycles == item['cycles']['ext+cost'], 'C11 or helper counted incorrectly')
            values = {'stock': original['cycles'], 'ext+cost': cycles}
            traces[key].append(dict(input_sha256=item['input_sha256'], native_post=post, cycles=values, parts=count,
                                    reference_us={method: value / 2100 for method, value in values.items()}))
            if row['role'] == 'probe':
                limits[key] = roof.price(cycles, item['terms']['peak_l2'])
    result = {'gfx942': {}, 'gfx1201': {}}
    for key, endpoints in traces.items():
        row = roster[key]
        testing = row['role'] == 'probe'
        reference = controls[row['series']] if testing else key
        before, after = traces[reference][0], endpoints[-1]
        require(len(endpoints) == (1 if testing else 2) and row['body'] == roster[reference]['body']
                and row['uid'] == roster[reference]['uid'] and row['cell']['K'] == roster[reference]['cell']['K'],
                'not a same-body contrast')
        identity = {field: row[field] for field in ('id', 'arch', 'role', 'uid', 'index', 'body', 'symbol', 'source',
                    'problem', 'stratum', 'workspace', 'padded', 'parts', 'activity')}
        identity.update(reference=reference, level=row.get('level'), measured_delta_pct=None)
        change = {name: 100 * (after['cycles'][name] / value - 1) for name, value in before['cycles'].items()}
        if testing:
            bound = 100 * (limits[key] / before['cycles']['ext+cost'] - 1)
            expected = dict(identity, predicted_delta_pct=change, series=row['series'], peak_service_bound_pct=bound)
            require(encode(expected) == encode(prior.pop(key)), 'F2 probe forecast')
        if row['arch'] == 'gfx942':
            expected = dict(identity, before=before, after=after, predicted_delta_pct=dict(change, zero=0))
            require(encode(expected) == encode(primary.pop(key)), 'F3 forecast')
        result[row['arch']][key] = dict(change, stratum=row['stratum'])
    require(not prior and not primary and len(controls) == 24 and len(traces) == 204, 'incomplete coverage')
    return result


def changes(series):
    summary = {}
    for stratum in sorted({item['stratum'] for item in series.values()}):
        rows = [item for item in series.values() if item['stratum'] == stratum]
        summary[stratum] = dict(rows=len(rows), **{method: median(item[method] for item in rows)
                                                for method in ('stock', 'ext+cost')})
    return summary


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
    mode.add_argument('--freeze', action='store_true')
    args = parser.parse_args()
    generate, summarize = ((phase6, historical_summary) if args.phase6 else (plateau, censored_summary)
                           if args.plateau else (forecasts, changes) if args.freeze else (pairs, support))
    report = generate()
    summary = {group: summarize(values) for group, values in report.items()}
    print(encode(report if args.keys else dict(summary, sha256=sha(encode(report)))).decode(), end='')

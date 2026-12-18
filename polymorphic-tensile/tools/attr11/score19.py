#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.score19 [--group L8A [--requests]] [--write]."""

import argparse
from collections import Counter, defaultdict
from math import isclose

import numpy as np

from attr11 import atlas, mechanisms, released, report, scorecard, traffic
from attr11 import diagnostics as stats
from attr11.suite19 import FROZEN, OUT, PANELS
from eval10.score import audit_method, correlations
from graph_origami.evidence import parse, require, sha, verified
from graph_origami.score import spearman
from perfwave9.score import log_ratio


NAMES = ('total_F0', 'main_read_F0', 'total_F2+GA3', 'total_minus_main', 'F0_minus_F2+GA3')


def contrasts(values):
    total = correlations(values[..., :3])
    base, alternative = total[..., 0], total[..., 1]
    main = correlations(values[..., [1, 3]])[..., 0]
    return np.stack([base, main, alternative, base - main, base - alternative], axis=-1)


def paired(rows):
    """The same body indices in every arm. Recompute tied ranks within each draw."""
    valid = [row for row in rows if 'ea_total' in row]
    require(all(('ea_total' in row) == ('ea_main_read' in row) for row in rows), 'different request support')
    values = np.array([[row['ea_total'], row['residual']['F0'], row['residual']['F2+GA3'], row['ea_main_read']]
                       for row in valid], dtype=float)
    if len(valid) >= 2:
        require(np.isfinite(values).all(), 'nonfinite contrast')
        estimates = contrasts(values)
        samples = np.concatenate([contrasts(values[indices]) for indices in stats.draws(valid)])
    else:
        estimates, samples = np.full(len(NAMES), np.nan), np.empty((0, len(NAMES)))
    measures = {}
    for index, name in enumerate(NAMES):
        point = float(estimates[index]) if np.isfinite(estimates[index]) else None
        interval = stats.interval(samples[:, index])
        bounds = interval['interval95']
        measures[name] = dict(estimate=point, **interval, undefined=stats.DRAWS - interval['draws'],
                              positive=bounds[0] > 0 if bounds is not None else None)
    return dict(bodies=len(rows), n=len(valid), cases_sha256=stats.support(valid), draws=stats.DRAWS,
                seed=stats.SEED, measures=measures)


def price_steps(panel, plan, forecast, labels, rows):
    """Context only: read the pre-existing launch ladder; F2+GA3 vs F0 is not a refill-only test."""
    evidence = plan['evidence']
    prefix = 'graph/eval11/' + panel.lower() + '-'
    raw = released.read_at(evidence['reveal'], prefix + 'release.json')
    require(sha(raw) == evidence['hashes']['release.json'], 'changed release')
    historical = parse(raw)['rows']
    require(all(all(historical[case][key] == value for key, value in price['delta_pct'].items())
                for case, price in forecast.items()), 'price ladder drift')
    original = parse(released.read_at(evidence['reveal'], prefix + 'score.json'))['summaries']['GA2']['methods']
    audit = [dict(label, predicted_pct=historical[case]) for case, label in labels.items()]
    methods = ['F0', 'Fp', 'F2', 'F2+GA3']
    valid = [row for row in rows if 'ea_total' in row]
    result = {}
    for method in methods:
        score = audit_method(audit, method, False)
        require(score['median_abs_log_error'] == original[method]['median_abs_log_error'], 'prior error drift')
        residual = [row['observed'] - log_ratio(historical[row['case']][method]) for row in valid]
        result[method] = dict(median_error=score['median_abs_log_error'],
                              rho_total_ea=spearman([row['ea_total'] for row in valid], residual))
    changed = {f'{left}->{right}': sum(historical[case][left] != historical[case][right] for case in labels)
               for left, right in [*zip(methods, methods[1:]), ('F0', 'F2+GA3')]}
    return dict(scope='Historical context only; F2 intermediate not a T19 primary.', changed=changed, methods=result)


def primary(key, plan, forecast, labels, rows, write):
    panel, mode, size = PANELS[key]
    require(mode == 2 and len(rows) == size and all(row['cell'] == 'GA2/add' for row in rows), 'not GA2 additions')
    summary = paired(rows)
    steps = price_steps(panel, plan, forecast, labels, rows)
    for method in ('F0', 'F2+GA3'):
        original = steps['methods'][method]['rho_total_ea']
        estimate = summary['measures']['total_' + method]['estimate']
        require(original == estimate or isclose(original, estimate, abs_tol=1e-12), 'replicated rank mismatch')
    cells = []
    for group, members in stats.groups(rows):
        requests = {field: stats.movement(members, field) for field in [*released.PAIR, 'post_reads', 'post_writes']}
        cells.append(dict(**group, requests=requests, price=stats.prices(members)))
    result = dict(schema='attr11/t19/ranks/1', panel=panel, primary=summary, prior=steps, cells=cells)
    atlas.save(key.lower() + '-ranks.json', result, write, OUT)
    print(key, summary['n'], 'of', size, 'primary', {name: entry['estimate'] for name, entry in
                                                   summary['measures'].items()}, flush=True)


def evaluate(key, plan, args):
    panel, mode, _ = PANELS[key]
    forecast, labels = released.followup(key)
    rows = stats.bind(panel, forecast, labels)
    requests = released.counters(key, 'R', forecast)
    for row in rows:
        traffic.read(row, requests[row['case']])
    if mode == 2:
        primary(key, plan, forecast, labels, rows, args.write)
    if args.requests:
        return labels, None
    writes = released.counters(key, 'W', forecast)
    for row in rows:
        traffic.write(row, writes[row['case']])
    mechanisms.bind(key, rows, forecast)
    groups = list(stats.groups(rows))
    fabric, clocks, profiles = [], [], []
    directions = {}
    method = 'F2+GA3' if mode == 2 else ('Fp8' if panel == 'L11' else 'Fp')
    for group, members in groups:
        fabric.append(dict(**group, traffic=traffic.summary(members), price=stats.prices(members)))
        clocks.append(dict(**group, clock=mechanisms.clocks(members)))
        profiles.append(dict(**group, **mechanisms.summary(members)))
        if group['dtype'] == 'all':
            directions[panel + '/' + group['cell']] = scorecard.counts(members, method)
    summary = report.partition_cells(panel, plan, directions, groups, fabric, clocks, profiles, [None] * len(groups))
    for suffix, table in [('traffic', fabric), ('clocks', clocks), ('mechanisms', profiles)]:
        atlas.save(f'{key.lower()}-{suffix}.jsonl', table, args.write, OUT)
    return labels, dict(panel=panel, method=method, scorecard=directions, **summary)


def build(args):
    require(not args.requests or (args.group and PANELS[args.group][1] == 2), 'R-only requires one GA2 stratum')
    raw = verified(FROZEN, released.T19_PIN)
    frozen = parse(raw)
    result, total, cases = {}, Counter(), []
    signs = defaultdict(lambda: defaultdict(Counter))
    for key in [args.group] if args.group else PANELS:
        labels, result[key] = evaluate(key, frozen['predicted_delta'][key], args)
        if args.requests:
            return
        cases.extend(labels.values())
        total.update(result[key]['counts'])
        for cell, record in result[key]['cells'].items():
            for category, entry in record['signs'].items():
                signs[cell][category].update(entry['counts'])
    if args.group:
        return
    require(len(cases) == len({row['body'] for row in cases}) == len({row['case'] for row in cases})
            == frozen['contract']['bodies'] == total['bodies'] == 4716, 'T19 census drift')
    prior = [row for panel in released.PASSES for row in released.prices(panel)[1].values()]
    for field in ('case', 'body'):
        require(len({row[field] for row in [*cases, *prior]}) == 12919, 'T1 / T19 collision')
    atlas.save('atlas.json', dict(schema='attr11/t19/atlas/1', forecast=sha(raw), strata=result, counts=total,
                                 sign_counts=signs, scope='Revealed only. Non-overlap with T1 checked by body and ID.',
                                 lines='1-based in aligned traffic, clocks and mechanisms JSONL'), args.write, OUT)
    print('T19 total', dict(total))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--group', choices=list(PANELS))
    parser.add_argument('--requests', action='store_true', help='publish the primary from a complete R pass')
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args())

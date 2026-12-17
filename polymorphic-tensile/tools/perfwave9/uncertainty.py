#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.uncertainty dp|sk|c|d [--write]  # diagnostic only"""

import argparse
import math

import numpy as np

from graph_origami.evidence import encode, parse, require, sha
from perfwave9.inventory import OUT
from perfwave9.panel import compact, save
from perfwave9.protocol import plan
from perfwave9.score import contrasts
from perfwave9.worker import BLIND_LANES


SEED = 9420918
SAMPLES = 10000


def weighted_median(values, weights):
    order = np.argsort(values)
    cumulative = np.cumsum(weights[:, order], axis=1)
    totals = cumulative[:, -1:]
    lower = np.argmax(cumulative > (totals - 1) // 2, axis=1)
    upper = np.argmax(cumulative > totals // 2, axis=1)
    return (values[order[lower]] + values[order[upper]]) / 2


def bootstrap(rows, macro, reference):
    require(len({item['uid'] for item in rows}) == len(rows) == reference['n'], 'not one primary per UID')
    if not rows:
        return None
    clusters = sorted({macro[item['case']] for item in rows})
    count = len(clusters)
    indices = {key: index for index, key in enumerate(clusters)}
    membership = np.array([indices[macro[item['case']]] for item in rows])
    values = np.array([item['observed'] for item in rows])
    prices = np.array([item['prices'] for item in rows])
    errors = abs(np.log1p(values[:, None] / 100) - np.log1p(prices / 100))
    resolved = abs(values) > np.array([item['floor'] for item in rows])
    advantage = ((values * prices[:, 1] > 0).astype(int) - (values > 0).astype(int)) * resolved
    require(sum(resolved) == reference['resolved'] and sum(advantage) ==
            reference['ext']['hits'] - reference['actual_losses'], 'sign estimand drift')
    for index, method in enumerate(('stock', 'ext', 'zero')):
        require(math.isclose(np.median(errors[:, index]), reference[method]['error'], abs_tol=1.e-12), 'loss drift')
    generator = np.random.default_rng(SEED)
    draws = []
    for offset in range(0, SAMPLES, 256):
        weights = generator.multinomial(count, np.full(count, 1. / count), min(256, SAMPLES - offset))[:, membership]
        medians = [weighted_median(series, weights) for series in errors.T]
        total = weights @ resolved
        sign = np.divide(100. * (weights @ advantage), total, where=total > 0, out=np.full(len(total), np.nan))
        draws.append(np.column_stack((medians[1] - medians[2], medians[1] - medians[0], sign)))
    values = np.concatenate(draws)
    metrics = {}
    baseline = reference['ext']['error']
    for index, (name, point) in enumerate((('minus_zero_log', baseline - reference['zero']['error']),
                                           ('minus_stock_log', baseline - reference['stock']['error']),
                                           ('minus_slower_pp', 100. * sum(advantage) / sum(resolved)))):
        column = values[np.isfinite(values[:, index]), index]
        metrics[name] = dict(point=point, valid_draws=len(column), interval95=np.quantile(column, [.025, .975]).tolist())
    return dict(kernels=len(rows), typed_macros=count, **metrics)


def assess(lane):
    mode = lane.upper() if lane in BLIND_LANES else 'both'
    _, pairs, traces = contrasts(lane, mode)
    raw = (OUT / f'{lane}-{mode}-score.json').read_bytes()
    report = parse(raw)
    require(report['traces'] == traces and report['measured_pairs'] == len(pairs), 'different timing sample')
    macro = {row['id']: row['macro'] for row in plan(mode if lane in BLIND_LANES else 'AB')['rows']}
    result = {}
    for edit, reference in report['edits'].items():
        selected = [item for item in pairs if edit + '.edit' in item['labels']]
        groups = {'all': selected, 'new': [item for item in selected if item['novel_macro']]}
        result[edit] = {cut: bootstrap(rows, macro, reference[cut]['primary']) for cut, rows in groups.items()}
    return dict(schema='perfwave9/cluster-audit/1', lane=lane, seed=SEED, draws=SAMPLES, score_sha256=sha(raw),
                pairs_sha256=sha(b''.join(map(compact, pairs))), edits=result,
                method='Draw typed macro clusters uniformly with replacement within each cut and edit. '
                       'Keep all cases together and methods paired. Percentile intervals for differences in '
                       'median absolute log error and resolved sign accuracy. No adjustment of the underlying labels.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lane', choices=('dp', 'sk', 'c', 'd'))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = assess(args.lane)
    save(OUT / f'{args.lane}-uncertainty.json', encode(result), args.write)
    for edit, groups in result['edits'].items():
        for cut, metrics in groups.items():
            if metrics is None:
                print(edit, cut, 'no support')
                continue
            print(edit, cut, metrics['typed_macros'], *(np.round([metrics[name]['point'],
                  *metrics[name]['interval95']], 6).tolist() for name in ('minus_zero_log', 'minus_stock_log',
                                                                         'minus_slower_pp')))

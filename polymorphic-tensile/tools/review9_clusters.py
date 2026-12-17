#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_clusters.py 41563821c43 dp sk (or C_RESULT c / D_RESULT d)."""

import json
import sys

import numpy as np

from review9_clock import blob, require


def check(rows, families, expected):
    require(len(rows) == len({row['uid'] for row in rows}) == expected['kernels'], 'UID coverage')
    groups = [families[row['case']] for row in rows]
    labels = sorted(set(groups))
    count = len(labels)
    require(count == expected['typed_macros'], 'typed macros')
    indices = np.array([labels.index(item) for item in groups])
    observed = np.array([row['observed'] for row in rows])
    resolved = abs(observed) > np.array([row['floor'] for row in rows])
    prices = np.array([row['prices'] for row in rows])
    errors = abs(np.log((100 + prices) / (100 + observed[:, None])))
    difference = np.sign(observed * prices[:, 1]).clip(min=0) - (observed > 0)
    sequence = np.arange(len(rows))

    def metrics(chosen):
        stock, ext, zero = np.median(errors[chosen], axis=0)
        sample = chosen[resolved[chosen]]
        return ext-zero, ext-stock, 100 * difference[sample].mean() if len(sample) else np.nan

    generator = np.random.default_rng(9420918)
    draws = generator.multinomial(count, np.full(count, 1/count), size=10000)
    distribution = np.array([metrics(np.repeat(sequence, weights[indices])) for weights in draws])
    for column, name, point in zip(distribution.T, ('minus_zero_log', 'minus_stock_log', 'minus_slower_pp'),
                                   metrics(sequence), strict=True):
        reference = expected[name]
        require(np.isfinite(column).sum() == reference['valid_draws'] and abs(point-reference['point']) < 1e-10
                and np.allclose(np.nanpercentile(column, [2.5, 97.5]), reference['interval95'], atol=1e-10, rtol=0), name)


def main(commit, *lanes):
    for lane in lanes:
        report = json.loads(blob(commit, f'graph/perfwave9/{lane}-uncertainty.json'))
        frame = f'{lane}-plan' if lane in ('c', 'd') else 'plan'
        groups = lane.upper() if lane in ('c', 'd') else 'AB'
        families = {row['id']: row['macro'] for row in json.loads(blob(commit, f'graph/perfwave9/{frame}.json'))['rows']}
        records = [json.loads(line) for group in groups for line in
                   blob(commit, f'graph/perfwave9/{lane}-{group}-pairs.jsonl').splitlines()]
        for edit, subsets in report['edits'].items():
            for cut, expected in subsets.items():
                sample = [row for row in records if edit + '.edit' in row['labels'] and
                          (cut == 'all' or row['novel_macro'])]
                if not sample:
                    require(cut == 'new' and expected is None, 'unsupported cluster cut')
                    continue
                check(sample, families, expected)
            print(lane, edit, 'matched', sum(item is not None for item in subsets.values()), 'supported cuts')


if __name__ == '__main__':
    main(*sys.argv[1:])

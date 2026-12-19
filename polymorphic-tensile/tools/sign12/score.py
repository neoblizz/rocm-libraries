"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.score PLAN RELEASE LABELS (only after SG2 reveal)."""

import argparse
from collections import defaultdict
from math import isfinite, log1p
from pathlib import Path
from statistics import median
import sys

import numpy as np

from eval10 import score as magnitude
from eval12 import score
from graph_origami.evidence import ROOT, encode, parse, require, sha
from perfwave9.panel import compact


SEED = 12006
EDGE = 'P1+S'
CONTROL = 'P1'
METHODS = (EDGE, CONTROL)


def paired_net(rows):
    """Raw hit difference, not sign_test(..., against=...)['calls']['net']."""
    effects = score.contributions(rows, EDGE) - score.contributions(rows, CONTROL)
    generator = np.random.default_rng(SEED)
    draws = np.concatenate([effects[generator.integers(len(rows), size=(250, len(rows)))].sum(axis=1)
                            for _ in range(40)])
    interval = np.quantile(draws, [.025, .975])
    net = int(effects.sum())
    require(net == score.signs(rows, EDGE)['net'] - score.signs(rows, CONTROL)['net'], 'non-paired hits')
    return dict(contrast='P1+S minus P1', net=net, interval95_hits=interval.tolist(),
                difference=net / len(rows), interval95=(interval / len(rows)).tolist())


def describe(rows):
    return dict(n=len(rows), **{method: score.signs(rows, method) for method in METHODS})


def historical(counts):
    wins, calls, gains = (counts[key] for key in ('wins', 'calls', 'resolved_gains'))
    return dict(precision=dict(wins=wins, denominator=calls, reference=[73, 144],
                               above=(wins * 144 > calls * 73) if calls else None),
                recall=dict(wins=wins, denominator=gains, reference=[73, 448],
                            above=(wins * 448 > gains * 73) if gains else None))


def summarize(rows):
    primary = score.sign_test(rows, EDGE, SEED, prior_gates=True)
    direct = paired_net(rows)
    result = magnitude.paired(rows, METHODS, SEED, [METHODS])['P1+S minus P1']
    errors = {method: median(abs(log1p(row['observed'] / 100) - log1p(row['predicted_pct'][method] / 100))
                             for row in rows) for method in METHODS}
    strata = {}
    for key in ('natural', 'logic_file'):
        groups = defaultdict(list)
        for row in rows:
            groups[str(row[key])].append(row)
        strata[key] = {name: describe(group) for name, group in groups.items()}
    counts = describe(rows)
    return dict(schema='sign12/sg2-score/1', seed=SEED, draws=10000, primary=primary, paired=direct,
                magnitude=dict(**result, medians=errors, contrast='P1+S minus P1'),
                all=counts, historical={method: historical(counts[method]) for method in METHODS}, descriptive=strata)


def join(plan, release, labels):
    expected = parse((ROOT / 'graph/eval12/sg2-reserve.json').read_bytes())
    ordered = [row['id'] for row in plan['rows']]
    require(len(set(ordered)) == len(ordered) == expected['n'] == 1000
            and sha(compact(ordered)) == expected['ordered_ids'] and set(ordered) == release['rows'].keys()
            and ordered == [row['case'] for row in labels], 'not the exact SG2 order')
    result = []
    for row, label in zip(plan['rows'], labels, strict=True):
        forecast = release['rows'][row['id']]
        require(all(row[key] == label[key] for key in ('uid', 'natural', 'parts', 'ga', 'problem', 'body', 'symbol', 'logic_file'))
                and row['ga'] == 3 and row['parts'] == 1 and row['natural'] in (2, 4, 8)
                and isinstance(label['resolved'], bool) and label['observed'] == label['first']['observed']
                and not (label['resolved'] and label['observed'] == 0)
                and all(isfinite(value) and value > -100 for value in
                        (label['observed'], forecast[CONTROL], forecast[EDGE])), 'bad first pass or forecast')
        result.append(dict(label, predicted_pct=forecast))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('plan', 'release', 'labels'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    plan, release, labels = (path.read_bytes() for path in (args.plan, args.release, args.labels))
    require(sha(plan) == parse(release)['plan_sha256'], 'different plan')
    rows = join(parse(plan), parse(release), list(map(parse, labels.splitlines())))
    result = summarize(rows)
    result['inputs'] = dict(plan=sha(plan), release=sha(release), labels=sha(labels))
    sys.stdout.buffer.write(encode(result))


if __name__ == '__main__':
    main()

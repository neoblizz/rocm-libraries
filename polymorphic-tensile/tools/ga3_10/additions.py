#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.additions [--write]. Exposed E/G/L, no pricing."""

import argparse
from statistics import median

import numpy as np
from scipy.stats import rankdata

from ga3_10.frame import OUT
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from graph_origami.score import spearman


EXPOSED = '9226e39de215721941f4821c6358ebed8fdad55d'
EDIT = ROOT / 'graph/edits/codex-ga3-10-additions.json'
SEED = 10036
DRAWS = 10000
TEST = dict(population='All L2 first-pass 1 -> 2 additions, plan order, both GA modes; no resolved-only filter',
            variables='T minus S arm median us; T minus S allocated workspace bytes; base S median us',
            statistic='Spearman with average tied ranks, re-ranked within each paired body resample',
            seed=SEED, draws=DRAWS, rule='percentile 2.5% for rho(added us, workspace increase) strictly above .5',
            diagnostic='rho(added us, base us); not a graph or enablement test')


def variables(rows):
    additions = [row for row in rows if (row['natural'], row['parts']) == (1, 2)]
    require(len({item['body'] for item in additions}) == len(additions) > 1, 'need disjoint additions')
    first, second = np.array([item['median_us'] for item in additions]).T
    before, after = np.array([item['workspace_bytes'] for item in additions]).T
    require(np.all(before == 0) and np.all(after > 0) and np.all(first > 0) and np.all(second > 0), 'not a split addition')
    return second - first, after - before, first, np.array([item['observed'] for item in additions])


def describe(rows):
    added, workspace, base, percent = variables(rows)
    return dict(n=len(added), median_base_us=float(median(base)), median_added_us=float(median(added)),
                median_pct=float(median(percent)), rho_added_workspace=spearman(added, workspace),
                rho_added_base=spearman(added, base), rho_percent_base=spearman(percent, base))


def rerank(values):
    ranks = rankdata(values, method='average', axis=1)
    ranks -= ranks.mean(axis=1, keepdims=True)
    norm = np.linalg.norm(ranks, axis=1, keepdims=True)
    require(np.all(norm > 0), 'undefined rank correlation in bootstrap')
    return ranks / norm


def replicate(rows):
    added, workspace, base, _ = variables(rows)
    random = np.random.default_rng(SEED)
    draws = {'workspace': [], 'base': []}
    for start in range(0, DRAWS, 100):
        indices = random.integers(len(added), size=(min(100, DRAWS - start), len(added)))
        target = rerank(added[indices])
        for name, values in [('workspace', workspace), ('base', base)]:
            draws[name].extend(np.sum(target * rerank(values[indices]), axis=1))
    intervals = {name: np.quantile(samples, [.025, .975]).tolist() for name, samples in draws.items()}
    return dict(**describe(rows), interval95=intervals, lower_above_half=intervals['workspace'][0] > .5)


def hypothesis():
    measurements, hashes = {}, {}
    for group in ('E', 'G', 'L'):
        path = OUT / (group.lower() + '-observed.jsonl')
        raw = verified(path, EXPOSED)
        hashes[path.relative_to(ROOT).as_posix()] = sha(raw)
        rows = list(map(parse, raw.splitlines()))
        measurements[group] = describe(rows)
        if group == 'L':
            measurements['L_GA3'] = describe([row for row in rows if row['ga'] == 3])
    return dict(schema='ga3-10/additions-hypothesis/1', regime='gfx942 750 W, protected static 1 -> 2',
                status='Phase 11 hypothesis only; no fit, new price, dispatch or deployment',
                nodes=['GSU', 'workspace', 'reduction', 'TIME'], structural_changes=[],
                ops=['investigate whether existing reduction service omits partial-buffer traffic'],
                edges=['GSU -> workspace -> reduction -> TIME'], predicted_delta=None,
                measured_delta=measurements, future_descriptive_check=TEST,
                evidence=dict(revision=EXPOSED, exposed_sha256=hashes, method='tools/ga3_10/additions.py:describe'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = hypothesis()
    publish(EDIT, encode(result), args.write)
    print(result['measured_delta'])

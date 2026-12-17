#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.sensitivity [--write]. Post-hoc checks, no model calls."""

import argparse
from collections import Counter, defaultdict
from statistics import median
import subprocess

import numpy as np

from busyrate9.meter import OUT
from busyrate9.score import EDITS, metrics
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique
from graph_origami.score import bounds
from split8.score import errors


REPORT = EDITS / 'codex-busyrate9-measured.json'
CHECKS = OUT / 'sensitivity.json'


def cluster(rows, panel, seed=9304, draws=10000):
    groups = defaultdict(list)
    for index, row in enumerate(rows):
        groups[panel[row['case']]['macro']].append(index)
    blocks = [groups[key] for key in sorted(groups)]
    inputs = np.array([row['observed'] for row in rows])
    losses = np.stack([errors(np.array([row['prices'][method] for row in rows]), inputs) for method in ('ext', 'rate')])
    indices = np.random.default_rng(seed).integers(len(blocks), size=(draws, len(blocks)))
    gaps = []
    for draw in indices:
        keep = [index for group in draw for index in blocks[group]]
        ext, rate = np.median(losses[:, keep], axis=1)
        gaps.append(rate - ext)
    return dict(seed=seed, draws=draws, macros=len(groups), histogram=Counter(map(len, blocks)),
                unit='typed macro (all registered bodies per sampled macro); paired difference of medians',
                gap_ci95=bounds(gaps))


def recovery(edits, cases, jobs):
    proposed = [case for case in cases if jobs[case]['action'][edits] == 'propose']
    active = [cases[case] for case in proposed if {'edit', 'repaired'} <= cases[case].keys()]
    losers = [rows for rows in active if rows['edit']['observed'] > rows['edit']['floor']]
    require(len(active) == len(proposed), 'missing recovery check')
    return dict(proposals=len(proposed), losses=len(losers),
                rescues=sum(row['repaired']['observed'] <= row['repaired']['floor'] for row in losers),
                one_floor_parity=sum(abs(row['repaired']['observed']) <= row['repaired']['floor'] for row in active))


def evaluate():
    price = parse((OUT / 'held.json').read_bytes())
    report = parse(REPORT.read_bytes())
    raw = (OUT / 'pairs.jsonl').read_bytes()
    require(sha(raw) == report['pairs_sha256'], 'pair drift')

    def frozen(key):
        data = subprocess.check_output(['git', 'show', f"{price['peer']}:polymorphic-tensile/graph/perfwave9/{key}.json"],
                                       cwd=ROOT)
        require(sha(data) == price['peer_sha256'][key], 'peer drift')
        return parse(data)

    panel = unique((row['id'], row) for row in frozen('plan')['rows'] if row['id'] in price['rows'])
    jobs = frozen('jobs')['jobs']
    contrasts = defaultdict(lambda: defaultdict(dict))
    for row in map(parse, raw.splitlines()):
        for label in row['labels']:
            edit, comparison = label.split('.')
            require(comparison not in contrasts[edit][row['case']], 'duplicate comparison')
            contrasts[edit][row['case']][comparison] = row
    primary = [contrasts['gsu_strict'][case]['edit'] for case in panel]
    require(len(primary) == 193 and metrics(primary)['n'] == report['metrics']['gsu_strict.edit']['n'], 'wrong primary')
    altered = [row for row in primary if price['rows'][row['case']]['clock_ghz']['S'] !=
               price['rows'][row['case']]['clock_ghz']['T']]
    same = [row for row in primary if row not in altered]
    summary = dict(schema='busyrate9/sensitivity/1', status='descriptive only, after labels; no re-pricing',
                   measured_sha256=sha(REPORT.read_bytes()), cluster=cluster(primary, panel),
                   recovery={name: recovery(name, rows, jobs) for name, rows in contrasts.items()},
                   workspace_max=max(max(row['workspace_bytes']) for row in primary))
    for key, rows in [('clock_changes', altered), ('constant_clock', same),
                      ('host_below_event', [row for row in primary if not row['host_at_least_event']])]:
        if rows:
            outcome = metrics(rows)
            summary[key] = dict(n=len(rows), improvers=outcome['rate_improves'],
                                median_abs_log={name: outcome['methods'][name]['median_abs_log'] for name in ('ext', 'rate')},
                                median_movement_pp=median(abs(row['prices']['rate'] - row['prices']['ext']) for row in rows))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = evaluate()
    publish(CHECKS, encode(result), args.write)
    print(result)

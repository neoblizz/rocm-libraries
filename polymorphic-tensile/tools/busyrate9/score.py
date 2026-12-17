#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.score [--write]. Replay exposed calibration, not a test."""

import argparse
from collections import defaultdict
import math
from statistics import median

import numpy as np

from busyrate9.meter import CLOCK, OUT, archive, dispatch, ladder, stamp
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha
from graph_origami.score import bounds, spearman
from split8.protocol import OUT as SPLIT
from split8.score import errors, resolution


METHODS = ('zero', 'stock', 'ext', 'rate')
EDITS = ROOT / 'graph/edits'
PATH = ['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME']
NODES = ['GlobalSplitU', 'SummationSplit', 'StaggerU', 'USO', 'GRID_FILL', 'TIME']
EDGE = dict(op='rewire performance weight only', source='GRID_FILL', target='TIME',
            mechanism='main compute clock in GHz at clamped resolved grid / 304',
            formula='price_tile(compute * reference / interpolated clock, memory) then existing reduction',
            structural_changes=[], costs='four independent probe inputs; no device, packing or workspace change')


def metrics(rows, inference=None):
    require(rows and len(rows) == len({row['body'] for row in rows}), 'one pair per body required')
    for row in rows:
        require(0 <= row['floor'] < math.inf and 0 <= row['sd_pp'] < math.inf
                and set(row['prices']) == set(METHODS) and row['prices']['zero'] == 0.
                and all(math.isfinite(value) and value > -100 for value in (row['observed'], *row['prices'].values())),
                'invalid pair')
    observed = np.array([row['observed'] for row in rows])
    floor = np.array([row['floor'] for row in rows])
    sd = np.array([row['sd_pp'] for row in rows])
    prices = {method: np.array([row['prices'][method] for row in rows]) for method in METHODS}
    losses = {method: errors(prediction, observed) for method, prediction in prices.items()}
    methods = {}
    for method, prediction in prices.items():
        methods[method] = dict(median_abs_log=float(np.median(losses[method])),
                               spearman=spearman(prediction, observed),
                               sign_hits=int((prediction * observed > 0).sum()), ties=int((prediction == 0).sum()),
                               median_signed_pp=float(np.median(prediction - observed)),
                               below_floor=int((prediction < observed - floor).sum()),
                               above_floor=int((prediction > observed + floor).sum()))
    result = dict(n=len(rows), methods=methods, mirror=resolution(observed, floor, prices),
                  conservative=resolution(observed, np.maximum(floor, sd), prices),
                  median_sd_pp=float(np.median(sd)), median_floor_pp=float(np.median(floor)),
                  rate_improves=int((losses['rate'] < losses['ext']).sum()),
                  rate_worsens=int((losses['rate'] > losses['ext']).sum()),
                  at_least_one_sd=int((abs(observed) >= sd).sum()))
    if inference:
        draws = np.random.default_rng(inference['seed']).integers(len(rows), size=(inference['draws'], len(rows)))
        medians = {method: np.median(loss[draws], axis=1) for method, loss in losses.items()}
        result['rate_minus'] = {method: dict(
            gap=methods['rate']['median_abs_log'] - methods[method]['median_abs_log'],
            ci95=bounds(medians['rate'] - medians[method])) for method in METHODS if method != 'rate'}
    return result


def device_medians():
    _, captures, _ = archive('clock', CLOCK)
    result = {}
    for capture in captures:
        data = defaultdict(list)
        lines = capture['stdout']
        for seq, (count, reference) in enumerate(zip(lines[5:-1:2], lines[6:-1:2], strict=True)):
            item = dispatch(count, seq)
            stamp(reference, item, 100000)
            if item['arm'] == 1024:
                data[item['groups']].append(item['direct_ghz'])
        result[capture['gpu']] = [median(values) for _, values in sorted(data.items())]
    return result


def calibration():
    profile = ladder()
    prices = parse((OUT / 'calibration.json').read_bytes())
    require(prices['clocks_sha256'] == sha(encode(profile)) and profile['compute_clocks_ghz'] == prices['compute_clocks_ghz'],
            'profile mismatch')
    prior = parse((SPLIT / 'scores.json').read_bytes())
    rows = []
    for row in prior['rows']:
        if row['refusal']:
            continue
        case = prices['rows'][row['id']]
        amounts = case['deltas']['strict']['pct']
        require(case['uid'] == row['uid'] and case['body'] == row['body']
                and all(amounts[key] == row['prices'][key] for key in ('stock', 'ext', 'zero')), 'baseline drift')
        rows.append(dict(id=row['id'], body=row['body'], uid=row['uid'], edit=case['edit'],
                         prices=amounts, observed=row['observed'], floor=row['floor'], sd_pp=row['sd_pp']))
    require(len(rows) == len(prices['rows']) == 43, 'missing exposed pair')
    return dict(schema='busyrate9/calibration/1', status='historical replay; not held out; no enablement',
                ops=[EDGE, 'add_node(USO,mode=1)', 'set(GlobalSplitU=2 or 4)'], nodes=NODES, edges=PATH,
                regime='gfx942, 304 CUs, 750 W; NT/TT; FP16/BF16; GSU1 vs split including PostGSU',
                device_medians_ghz=device_medians(), clocks_ghz=profile['compute_clocks_ghz'],
                nominal_fill=[.25, .5, .75, 1.], path=prices['path'], units=prices['units'],
                fields=dict(predicted_delta='rows[].prices.rate', measured_delta='rows[].observed'),
                metrics=metrics(rows), rows=rows, evidence={path.relative_to(ROOT).as_posix(): sha(path.read_bytes())
                    for path in (OUT / 'clocks.json', OUT / 'calibration.json', SPLIT / 'scores.json',
                                 ROOT / 'orchestration/ledger/busyrate9-clock.jsonl')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = calibration()
    publish(EDITS / 'codex-busyrate9-calibration.json', encode(result), args.write)
    print(result['metrics']['methods']['rate'])

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.factorial [--write] (exposed C/D only)."""

import argparse
from collections import defaultdict
import math
from statistics import median

import numpy as np

from busyrate9 import score_c, score_d
from ga3_10.frame import OUT
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified
from perfwave9.panel import compact
from perfwave9.protocol import plan


NAMES = ('F0', 'Fp', 'F1', 'F2')
CONTRASTS = (('Fp', 'F0'), ('F2', 'F1'), ('F1', 'F0'), ('F2', 'Fp'), ('F2', 'F0'))
EDIT = ROOT / 'graph/edits/codex-ga3-10-pressure.json'
PAIRS = OUT / 'pressure.jsonl'
SEED = 10021


def factorial(values, bill, *, inline=False):
    """Native/replaced post crossed with fill/pressure clock, at a single launch."""
    fill, pressure = bill['f1'], bill['f2']
    cells = dict(F0=fill['original'], Fp=pressure['original'], F1=fill['total'], F2=pressure['total'])
    require(values[2:] == [cells[name] for name in ('F0', 'F1', 'F2')]
            and all(math.isfinite(value) and value > 0 for value in cells.values()), 'changed C/D ladder')
    for term in (fill, pressure):
        expected = term['original'] - term.get('old', 0) + term.get('new', 0) + term.get('store_floor', 0)
        require(math.isclose(expected, term['total'], rel_tol=1e-12), 'unaccounted reduction service')
    invariant = ('new', 'sync', 'reads', 'adds', 'final_store') if inline else ('new', 'old')
    if inline:
        for arm in (fill, pressure):
            require(0 < arm['old'] < arm['epilogue'] and arm['store_floor'] == 0 and arm['new'] ==
                    arm['sync'] + max(arm['reads'], arm['adds']) + arm['final_store'], 'invalid inline credit')
    require(all(fill.get(key) == pressure.get(key) for key in invariant)
            and (bill['pressure'] is not None or fill == pressure), 'not a clock-only change')
    return cells


def deltas(before, after):
    return {name: 100 * (after[name] - value) / value for name, value in before.items()}


def resolve(row, replica, drift):
    def above(item):
        value = item['observed']
        return abs(value) > max(item['floor'], (100 + value) * drift)

    value = row['observed']
    return above(row) and (abs(value) >= 3 or (replica is not None and replica['observed'] * value > 0 and above(replica)))


def observations(group, contract):
    sources = {}

    def read(filename, pin):
        raw = verified(ROOT / 'graph/busyrate9' / filename, pin)
        sources[filename] = sha(raw)
        return raw

    lane = group.lower()
    model = parse(read(f'held-{lane}.json', contract.pin))
    data = read(f'{lane}-components.jsonl', contract.pin)
    require(sha(data) == model['components_sha256'], 'unbound components')
    bills = unique((item['case'], item['arms']) for item in map(parse, data.splitlines()))
    raw = read(f'{lane}-pairs.jsonl', '117f0c31d76')
    repeats = read(f'{lane}-replicas.jsonl', '117f0c31d76')
    first = unique(((item['case'], item['pair']), item) for item in map(parse, raw.splitlines()))
    second = unique(((item['case'], item['pair']), item) for item in map(parse, repeats.splitlines()))
    differences = defaultdict(list)
    for key, item in second.items():
        if item['pair'] in ('AG', 'ST'):
            require(first[key]['gpu'] == item['gpu'], 'replica on wrong GPU')
            change = math.log1p(item['observed'] / 100) - math.log1p(first[key]['observed'] / 100)
            differences[item['case']].append(abs(change))
    require(len(differences) == contract.repeat_bodies, 'missing repeated GSU bodies')
    rows = []
    for row in plan(group)['rows']:
        if row['ga'] != 2:
            continue
        case = row['id']
        frozen = model['rows'][case]
        key = case, frozen['comparisons']['gsu_strict']['edit']
        pair = first[key]
        require('gsu_strict.edit' in pair['labels'] and all(frozen[field] == row[field] == pair[field]
                for field in ('body', 'uid', 'ga', 'natural', 'parts')), 'changed physical pair')
        endpoints = {arm: factorial(frozen['cycles'][arm], bills[case][arm]) for arm in 'ST'}
        predictions = deltas(endpoints['S'], endpoints['T'])
        require(all(predictions[name] == pair['prices'][name] for name in ('F0', 'F1', 'F2')), 'changed delta')
        drift = math.expm1(median(median(values) for other, values in differences.items() if other != case))
        rows.append(dict(group=group, case=case, body=row['body'], uid=row['uid'], pair=pair['pair'],
                         natural=row['natural'], parts=row['parts'], cycles=endpoints, delta_pct=predictions,
                         observed=pair['observed'], resolved=resolve(pair, second.get(key), drift),
                         between_pp=(100 + pair['observed']) * drift))
    require(len(rows) == {'C': 256, 'D': 186}[group], 'missing GA2 body')
    return rows, sources


def metrics(rows):
    actual = np.array([row['observed'] for row in rows])
    resolved = np.array([row['resolved'] for row in rows])
    losses, results = {}, {}
    for name in NAMES:
        predicted = np.array([row['delta_pct'][name] for row in rows])
        losses[name] = abs(np.log1p(predicted / 100) - np.log1p(actual / 100))
        calls = predicted < 0
        wins = int(np.count_nonzero(calls & resolved & (actual < 0)))
        count = int(np.count_nonzero(calls))
        results[name] = dict(median_abs_log=float(np.median(losses[name])),
                             sign_hits=int(np.count_nonzero(resolved & (predicted * actual > 0))),
                             gain_calls=count, gain_hits=wins, precision=wins / count if count else None,
                             enable=False)
    sampled = np.random.default_rng(SEED).integers(len(rows), size=(10000, len(rows)))
    draws = {key: np.median(errors[sampled], axis=1) for key, errors in losses.items()}
    contrasts = {new + '-' + old: dict(point=results[new]['median_abs_log'] - results[old]['median_abs_log'],
                                      ci95=np.quantile(draws[new] - draws[old], [.025, .975]).tolist())
                 for new, old in CONTRASTS}
    return dict(n=len(rows), resolved=int(resolved.sum()), methods=results, paired=contrasts)


def replay(write):
    sources, results, pairs = {}, {}, []
    for group, contract in (('C', score_c.PANEL), ('D', score_d.PANEL)):
        rows, sources[group] = observations(group, contract)
        pairs.extend(rows)
        results[group] = metrics(rows)
        for addition, label in ((True, 'add'), (False, 'remove')):
            results[group + '_' + label] = metrics([row for row in rows if (row['natural'] == 1) == addition])
    require(len({row['body'] for row in pairs}) == 442, 'duplicate GA2 bodies')
    raw = b''.join(map(compact, pairs))
    record = dict(schema='ga3-10/factorial/1', regime='exposed phase 9 GA2 C and D; strict ST, 750 W gfx942',
                  status='post hoc decomposition, not a new test or an enablement rule', structural_changes=[],
                  nodes=['GlobalSplitU', 'GlobalAccumulation', 'GRID_FILL', 'L2_MISS_BYTES', 'POSTGSU', 'TIME'],
                  edges=['perf:L2_MISS_BYTES->TIME', 'perf:GRID_FILL->TIME', 'perf:POSTGSU->TIME'],
                  ops=['cross native vs replaced GA2 reduction with fill vs pressure clock; no kernel change'],
                  paths=dict(F0='fill -> compute -> overlap + native post', Fp='pressure -> compute -> overlap + native post',
                             F1='fill -> compute -> overlap + service', F2='pressure -> compute -> overlap + service'),
                  predicted_delta='pressure.jsonl:delta_pct; 100*(Origami(T)-Origami(S))/Origami(S)',
                  measured_delta='pressure.jsonl:observed; positive is slower', results=results,
                  method='Difference of median |log ratio error|, 10000 paired draws. Exploratory only.', seed=SEED,
                  resolution='Other-UID median GSU drift and mirror; <3 pp requires signed repeat. Unresolved calls miss.',
                  evidence=dict(pairs=sha(raw), sources=sources))
    publish(PAIRS, raw, write)
    publish(EDIT, encode(record), write)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    for name, result in replay(parser.parse_args().write).items():
        print(name, result['n'], *(round(item['median_abs_log'], 5) for item in result['methods'].values()))

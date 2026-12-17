#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_9.record [--write] after the full score."""

import argparse
from collections import Counter, defaultdict
from statistics import median

from gfx1201_9.panel import OUT, SESSION, json_lines, read_lines
from gfx1201_9.score import PRIMARY, SEALED, results
from gfx1201_9.worker import FROZEN, PROTOCOL, RECEIPTS, RULE, forecast
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique


TARGET = RULE.with_name(SESSION + '-measured.json')


def witness(path):
    return dict(path=str(path.relative_to(ROOT)), sha256=sha(path.read_bytes()))


def gates(items, valid):
    checks, packed = defaultdict(Counter), []
    for receipt in valid:
        case, price, proof = items[receipt['id']]
        for tag, endpoint in price['ends'].items():
            observed = receipt['gates']
            counts = checks[tag]
            counts['arms'] += 1
            counts['replay_pairs'] += len(observed)
            for axis in ('rows', 'cols'):
                different = observed[axis][tag][0] > 0
                if axis in endpoint['axes']:
                    require(not different, 'protected arm')
                    counts['protected'] += 1
                else:
                    counts['at_risk'] += 1
                    counts['at_risk_broken'] += int(different)
            counts['mixed_equal_strict'] += int(observed['mixed'][tag][2] == observed['mixed']['strict'][2])
            if tag in ('panel', 'strip'):
                height, _, _ = case['mt']
                added = len(proof['panel']['added']) + (len(proof['strip']['added']) if tag == 'strip' else 0)
                packed.append(dict(id=case['id'], arm=tag, gap_bytes=256 * (case['M'] // height - 1),
                                   added_instructions=added,
                                   linked_extent_delta=proof[tag]['code_bytes'] - proof['dense']['code_bytes']))
    return checks, packed


def attribution(rows, items):
    terms = unique((entry['id'], entry) for entry in read_lines(OUT / 'terms.jsonl'))
    require(list(terms) == list(items), 'observer panel mismatch')
    counts = defaultdict(Counter)
    for row in rows:
        if row['cohort'] == 'control':
            continue
        price = items[row['id']][1]
        changed = (price['ends']['on']['traffic']['concentration'] !=
                   price['ends']['strict']['traffic']['concentration'])
        delta = row['deltas'][PRIMARY]
        target = counts[terms[row['id']]['flat'][PRIMARY]]
        target['n'] += 1
        target['changed_concentration'] += int(changed)
        target['resolved'] += int(delta['resolved'])
        target['slower'] += int(delta['log_ratio'] > delta['floor'])
    return counts


def measured_record():
    rows, summary = results(None)
    measurements, scores = OUT / 'measurements.jsonl', OUT / 'scores.json'
    require(measurements.read_bytes() == json_lines(rows) and scores.read_bytes() == encode(summary), 'score drift')
    items = forecast()
    valid = [receipt for receipt in read_lines(RECEIPTS) if receipt['status'] == 'ok']
    checks, packed = gates(items, valid)
    record = parse(RULE.read_bytes())
    record['evidence'].update(freeze_commit=FROZEN, protocol_commit=SEALED, freeze=witness(RULE),
                              protocol=witness(PROTOCOL), receipts=witness(RECEIPTS), chunks=witness(OUT / 'chunks.jsonl'),
                              scores=witness(scores), observer=witness(OUT / 'terms.jsonl'),
                              score_code='tools/gfx1201_9/score.py:results,measure,metrics,recover')
    for pattern in record['recovery_patterns']:
        proposal = pattern['proposal']
        pattern['outcome'] = summary['recovery'][proposal]
        pattern['cost'] = 'same loaded function, argument rewire only'
        if proposal == 'strip':
            pattern['cost'] = 'different code for same incumbent; offline prepack, gap storage, no pack time in delta'
            pattern['panel_ablation'] = summary['recovery']['panel_ablation']
        if proposal.startswith('cap'):
            pattern['uncapped_trigger'] = summary['recovery'][proposal + '_vs_col']
            pattern['guard'] = 'transfer only, not the qualified product UID'
    pairs = {}
    for pair, group in summary['active'].items():
        primary = group['methods']['traffic']
        pairs[pair] = dict(n=group['n'], resolved=group['resolved'], slower=group['slower'], faster=group['faster'],
                           median_log=group['median_log'], median_floor=group['median_floor'],
                           traffic_sign_hits=primary['sign_hits'], traffic_rho=primary['spearman'],
                           traffic_error=primary['median_abs_log_error'], zero_error=group['methods']['zero']['median_abs_log_error'])
    record['measured_delta'] = dict(
        units='paired log(after/before) HIP event latency, positive slower; controls scored separately',
        rows=witness(measurements), field='deltas[pair]', primary=summary['active'][PRIMARY], active=pairs,
        statuses=summary['statuses'], device=summary['device'], protected_and_at_risk=checks,
        prepacked_costs=packed, linked_extent='bytes ignoring terminal zero padding; not total library size',
        recovery=summary['recovery']['all'], strict_traffic_ties=attribution(rows, items),
        gate='Each arm: exact, duplicate rows, duplicate columns, mixed, two poisons, and slot output replay. '
             'One-axis recoveries do not meet a two-axis requirement.',
        verdict='No improvement over zero on median absolute log error. No automatic enablement.')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record = measured_record()
    publish(TARGET, encode(record), args.write)
    measured = record['measured_delta']
    print(measured['strict_traffic_ties'])
    gaps = [entry['gap_bytes'] for entry in measured['prepacked_costs']]
    print('additional A bytes (min, median, max):', min(gaps), median(gaps), max(gaps))

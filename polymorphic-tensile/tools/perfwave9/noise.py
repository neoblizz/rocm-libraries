#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.noise [--cohort C|D] [--write]  # diagnostic only"""

import argparse
from collections import defaultdict
import math
from statistics import median

import numpy as np

from graph_origami.evidence import encode, parse, require, sha, verified
from perfwave9.freeze import check_c_amendment
from perfwave9.inventory import OUT
from perfwave9.panel import compact, save
from perfwave9.protocol import plan
from perfwave9.repeat import comparison, retention
from perfwave9.score import contrasts, log_ratio
from perfwave9.trace import trace_path
from perfwave9.worker import COHORTS, filenames


def family(pair):
    if pair in ('AG', 'ST'):
        return 'gsu'
    if pair in ('AS', 'AC'):
        return 'su_uso'
    require(pair in ('AH', 'GH', 'AR', 'SR', 'AD', 'CD', 'SU', 'TU'), 'unknown comparison')
    return 'wgm'


def uid_drifts(replicas):
    per_uid = defaultdict(list)
    for row in replicas:
        per_uid[row['case']].append(abs(log_ratio(row['repeat_pct']) - log_ratio(row['dp_pct'])))
    return {case: median(values) for case, values in per_uid.items()}


def estimate(replicas):
    if not replicas:
        return None
    units = list(uid_drifts(replicas).values())
    require(units, 'no replicated UIDs')
    gap = median(units)
    p90 = float(np.quantile(units, 0.9))
    return dict(absolute_log_median=gap, absolute_log_p90=p90, relative_median_pct=100 * math.expm1(gap),
                relative_p90_pct=100 * math.expm1(p90), paired=retention(replicas))


def diagnose(row, replica, drifts):
    others = [gap for case, gap in drifts.items() if case != row['case']]
    require(others, 'cannot use this UID to set its own uncertainty')
    relative = math.expm1(median(others))
    cost = row['observed']
    original = abs(cost) > row['floor']
    floor = max(row['floor'], (100. + cost) * relative)
    resolved = abs(cost) > floor
    small = abs(cost) < 3.
    confirm = False
    if replica is not None:
        require((row['case'], row['pair'], cost, row['floor']) ==
                (replica['case'], replica['pair'], replica['dp_pct'], replica['dp_floor']), 'wrong primary')
        second = replica['repeat_pct']
        confirm = second * cost > 0 and abs(second) > max(replica['repeat_floor'], (100. + second) * relative)
    return dict(case=row['case'], pair=row['pair'], labels=row['labels'], novel_macro=row['novel_macro'],
                physical_family=family(row['pair']), repeat=replica is not None, floor=floor, mirror=original,
                drift_resolved=resolved, small=small, corroborated=confirm and resolved,
                sensitivity=resolved and (not small or confirm), hit=row['prices'][1] * cost > 0)


def summary(rows):
    return dict(pairs=len(rows), uids=len({row['case'] for row in rows}),
                mirror=sum(row['mirror'] for row in rows), drift=sum(row['drift_resolved'] for row in rows),
                small=sum(row['small'] for row in rows), small_mirror=sum(row['small'] and row['mirror'] for row in rows),
                small_repeated=sum(row['small'] and row['repeat'] for row in rows),
                small_confirmed=sum(row['small'] and row['corroborated'] for row in rows),
                sensitivity=sum(row['sensitivity'] for row in rows),
                sensitivity_sign_hits=sum(row['sensitivity'] and row['hit'] for row in rows))


def report(group='C'):
    lane = group.lower()
    commitment = verified(OUT / f'{lane}-commitment.json', {'C': '7280c1d7e95', 'D': 'b2bc00a049a'}[group])
    raw = trace_path(lane, group).read_bytes()
    evidence = parse(raw)
    freeze = verified(filenames(lane)[2], evidence['start']['commit'])
    contract = check_c_amendment(parse(freeze)) if group == 'C' else parse(freeze)
    require(evidence['start']['freeze'] == sha(freeze) and evidence['start']['commitment_sha256'] == sha(commitment)
            and set(contract['replicate']) == evidence['replicates'].keys(), 'wrong replication')
    panel = {row['id']: row for row in plan(group)['rows']}
    require(len({row['uid'] for row in panel.values()}) == len(panel), 'case must identify one distinct UID')
    replicas = {}
    families = defaultdict(list)
    for case, repeat in evidence['replicates'].items():
        original = evidence['rows'][case]
        require(original['gpu'] == repeat['gpu'] and not repeat['failed'] and original['pairs'].keys()
                == repeat['pairs'].keys() and original['gates'].keys() == repeat['gates'].keys(), 'incomplete repeat')
        for pair in repeat['pairs']:
            value = comparison(case, pair, original, repeat, panel[case]['novel_macro'])
            families[family(pair)].append(value)
            replicas[case, pair] = value
    require(len(replicas) == contract['replica_pairs'], 'missing replicate')
    drift = {name: uid_drifts(rows) for name, rows in families.items()}
    _, primary, _ = contrasts(lane, group)
    require(len(primary) == contract['physical_pairs'][group] and
            b''.join(map(compact, primary)) == (OUT / f'{lane}-{group}-pairs.jsonl').read_bytes(), 'primary score drift')
    groups = defaultdict(list)
    diagnostics = []
    for row in primary:
        label = family(row['pair'])
        value = diagnose(row, replicas.get((row['case'], row['pair'])), drift[label])
        diagnostics.append(value)
        groups['physical:' + label].append(value)
        for key in row['labels']:
            if key.endswith('.edit'):
                groups[key].append(value)
    checks = {name: {cut: summary([row for row in rows if cut == 'all' or row['novel_macro']])
                     for cut in ('all', 'new')} for name, rows in groups.items()}
    measured = {'all': list(replicas.values()), **families}
    rates = {name: {cut: estimate([row for row in rows if cut == 'all' or row['novel_macro']])
                    for cut in ('all', 'new')} for name, rows in measured.items()}
    return dict(schema='perfwave9/replica-sensitivity/1', trace_sha256=sha(raw), freeze_sha256=sha(freeze),
                method=parse(commitment)['sensitivity'], rates=rates, checks=checks,
                pairs=list(replicas.values()), diagnostics_sha256=sha(compact(diagnostics)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cohort', choices=COHORTS, default='C')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = report(args.cohort)
    save(OUT / f'{args.cohort.lower()}-noise.json', encode(result), args.write)
    for name, cuts in result['rates'].items():
        for cut, data in cuts.items():
            if data is None:
                print(name, cut, 'no support')
                continue
            print(name, cut, data['paired']['n'], data['paired']['kernels'], data['paired']['outside_sum'],
                  *(round(data[key], 4) for key in ('relative_median_pct', 'relative_p90_pct')))

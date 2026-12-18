#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12s.score [S01] [--write]."""

import argparse
from collections import defaultdict
from datetime import datetime
import json
import subprocess

from eval10 import score
from eval12 import coverage, fabric, history, plan
from eval12.score import describe
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save, uid_number
from sweep12s.register import OUT, OWN, path
from sweep12s.replay import read
from sweep12s.transport import PTQ


def revealed():
    return sorted((file.name.split('-')[0].upper() for file in OUT.glob('s*-labels.jsonl')),
                  key=lambda group: int(group[1:]))


def d19_long(row, price):
    return (row['wire'] == 'x1' and row['scale_ab'] == 'Scalar' and
            {row['cell']['dtype'], row['cell']['dtypeB']} <= {'fp8', 'bf8'} and
            (row['ga'], row['natural'], row['parts']) == (3, 1, 2) and price['cycles']['S']['F0'] >= 262144)


D28_PUSH = datetime.fromisoformat('2026-12-18T08:51:38-08:00')
D28B_PUSH = datetime.fromisoformat('2026-12-18T08:54:09-08:00')


def registration(group):
    file = path(group, 'plan.json')
    revision = git('log', '-1', '--diff-filter=A', '--format=%H', OWN, '--', str(file.relative_to(ROOT.parent)))
    verified(file, revision)
    events = git('reflog', 'show', '--date=iso-strict', '--format=%H %gD %gs', OWN).splitlines()
    pushed, = [event.split('@{')[1].split('}')[0] for event in events
               if event.startswith(revision + ' ') and event.endswith(' update by push')]
    return dict(revision=revision, pushed=pushed)


def d28_eligible(row, history, pushed):
    return (pushed > D28_PUSH and row['wire'] == 'x1' and history.get('allocation') != 'X1-F'
            and not row['stratum'].startswith('X1-F/') and row['scale_ab'] == 'Scalar'
            and {row['cell']['dtype'], row['cell']['dtypeB']} <= {'fp8', 'bf8'}
            and (row['ga'], row['natural'], row['parts']) == (2, 1, 2))


def d28(rows, decisive=False):
    methods = ['F2+GA3', 'P1']
    subset = [row for row in rows if row['d28']]
    require(all(set(methods) <= row['predicted_pct'].keys() for row in subset), 'missing D28 arm')
    result = dict(n=len(subset), seed=12298, gains={method: score.gains(
        [row for row in subset if row['predicted_pct'][method] < 0]) for method in methods})
    return contrast(subset, methods, result, decisive)


def d28b(rows, decisive=False):
    subset = [row for row in rows if row['d28b']]
    if not subset:
        return dict(n=0, seed=12296, status='not run')
    return contrast(subset, [fabric.ARM, fabric.PARENT], dict(n=len(subset), seed=12296), decisive)


def contrast(subset, methods, result, decisive):
    require(all(set(methods) <= row['predicted_pct'].keys() for row in subset), 'missing contrast arm')
    if len(subset) < 10:
        return dict(result, status='insufficient' if subset else 'untested')
    result.update(score.paired(subset, methods, result['seed'], [tuple(methods)]))
    if decisive and len(subset) >= 32:
        return dict(result, status='decisive', passed=result[' minus '.join(methods)]['interval95'][1] < 0)
    return dict(result, status='descriptive')


def joined(group):
    frame = read(group, 'plan')
    pushed = datetime.fromisoformat(registration(group)['pushed']) if int(group[1:]) >= 6 else D28_PUSH
    prices = read(group, 'prices')
    extension = prices['calls'].get('D28b')
    if extension:
        require(pushed > D28B_PUSH and frame['extensions'] == ['x3f'] and
                frame['history']['optional_fabric'] == extension['witness']['revision'] == plan.FABRIC and
                fabric.provenance(extension['witness']) == extension['builder'], 'wrong D28b release')
        jobs = read(group, 'jobs')['jobs']
    raw = path(group, 'labels.jsonl').read_bytes()
    trace = parse(path(group, 'trace.json').read_bytes())
    seal = read(group, 'commitment')
    require(seal['labels_sha256'] == sha(raw) and seal['forecast_sha256'] == sha(compact(prices)) and
            trace['receipt_sha256'] == seal['receipt_sha256'] and trace['binding'] == read(group, 'gate')['binding'],
            'uncommitted labels, price drift or mixed machine')
    rows = []
    for row, label in zip(frame['rows'], map(parse, raw.splitlines()), strict=True):
        require(row['id'] == label['case'] and all(row[key] == label[key] for key in
                ('uid', 'body', 'symbol', 'logic_file', 'problem', 'ga', 'natural', 'parts')), 'first pass mismatch')
        price = prices['rows'][row['id']]
        if extension:
            fabric.project(row, price, jobs[row['id']])
        rows.append(dict(label, stratum=row['stratum'], long=d19_long(row, price),
                         d28=d28_eligible(row, frame['history'], pushed),
                         d28b=bool(extension),
                         predicted_pct=dict(price['delta_pct'], P1=price['predicted_delta'])))
    return frame, rows, trace


def secondary(rows, seed, decisive=False):
    methods = ['F2+GA3', 'Fp8']
    eligible = [row for row in rows if row['long']]
    subset = [row for row in eligible if set(methods) <= row['predicted_pct'].keys()]
    result = dict(n=len(subset), seed=seed, not_computed=len(eligible) - len(subset))
    if len(subset) < 10:
        return dict(result, status='not computed' if eligible and not subset else 'insufficient')
    result.update(score.paired(subset, methods, seed, [tuple(methods)]))
    if decisive and len(subset) >= 32:
        return dict(result, status='decisive', passed=result['F2+GA3 minus Fp8']['interval95'][1] < 0)
    return dict(result, status='descriptive')


def evaluate(group):
    frame, rows, trace = joined(group)
    seed = frame['primary']['seed']
    require(seed == 12200 + int(group[1:]) and frame['primary']['draws'] == 10000, 'wrong primary')
    methods = ['P1', 'F0', 'zero']
    data = [dict(row, predicted_pct={key: row['predicted_pct'][key] for key in methods}) for row in rows]
    stats = score.paired(data, methods, seed, [('P1', 'zero'), ('F0', 'zero')])
    result = dict(panel=group, seed=seed, binding=trace['binding'], utilization=trace['utilization'],
                  magnitude=stats, passed=stats['P1 minus zero']['interval95'][1] < 0,
                  all=describe(data), D19=secondary(rows, seed))
    if int(group[1:]) >= 6:
        result['D28'] = dict(d28(rows), registration=registration(group))
    if int(group[1:]) >= 7:
        result['D28b'] = d28b(rows)
    for field in ('logic_file', 'stratum'):
        cells = defaultdict(list)
        for row in data:
            cells[row[field]].append(row)
        result[field] = {key: describe(values) for key, values in cells.items()}
    return result


def ledger():
    prior = verified(coverage.INDEX, 'HEAD')
    base = parse(prior)
    seen = []
    files = set(base['files'])
    panels = {}
    for group in revealed():
        frame, rows, trace = joined(group)
        current = [dict(case=row['case'], uid=str(uid_number(row['uid'])), body=row['body'], symbol=row['symbol'],
                        problem=row['problem'], file=row['logic_file']) for row in rows]
        require(frame['history']['coverage'] == sha(prior) and not any(read(group, 'screen')['joint']['hits'].values()),
                'overlap with prior exposure')
        panels[group] = dict(**coverage.counts(current), node_sha256=trace['binding']['node_sha256'],
                             labels_sha256=sha(path(group, 'labels.jsonl').read_bytes()), utilization=trace['utilization'])
        seen.extend(current)
        files.update(row['file'] for row in current)
    universe = parse(verified(ROOT / 'graph/eval10/l-census.json', history.BASE))['files']
    require(files <= universe.keys() and len(universe) == base['denominator'] == 859, 'wrong denominator')
    return dict(schema='sweep12s/coverage/1', prior_sha256=sha(prior), prior=base['cumulative'],
                sweep=coverage.counts(seen), cumulative=dict(n=base['cumulative']['n'] + len(seen), files=len(files)),
                denominator=len(universe), files=sorted(files), panels=panels,
                scope='Eval12 + revealed Slurm first passes only. No repeats, gates, reservations or pooled effects.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', nargs='?')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.group:
        result = evaluate(args.group)
        raw = compact(result)
        save(path(args.group, 'score.json'), raw, args.write)
        print(args.group, result['magnitude'], result['D19'])
        if args.write:
            event = dict(kind='sweep12s_score', panel=args.group, sha256=sha(raw),
                         node_sha256=result['binding']['node_sha256'], passed=result['passed'])
            subprocess.run([PTQ, 'ledger-add', json.dumps(event)], check=True)
    document = ledger()
    target = OUT / 'coverage.json'
    if args.write:
        target.write_bytes(compact(document))
    require(target.read_bytes() == compact(document), 'coverage drift')
    print(document['cumulative'])

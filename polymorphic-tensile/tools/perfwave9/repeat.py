#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.repeat prepare|score|audit|prepare2|audit2 [--write]"""

import argparse
from collections import Counter, defaultdict
from statistics import median

import numpy as np

from graph_origami.evidence import encode, parse, require, sha, verified
from perfwave9.inventory import OUT
from perfwave9.panel import compact, save
from perfwave9.protocol import PANEL_DIGEST, plan
from perfwave9.score import fraction, measure
from perfwave9.stage import staged_hashes
from perfwave9.trace import decode, trace_path
from perfwave9.worker import digest, filenames


SOURCE = '00776d4e9d5'
RULE = '0169a6b6bc8'
COUNT = 378
JOBS, PRICES, FREEZE = filenames('repeat')


def sample(same_device=False):
    control_path, _, freeze_path = filenames('dp')
    config = parse(verified(control_path, SOURCE))
    original = parse(verified(trace_path('dp', 'A'), SOURCE))
    require(original['jobs_sha256'] == digest(control_path) and original['start']['freeze'] == digest(freeze_path)
            and config['price_sha256'] == digest(PRICES), 'wrong A run')
    selected = defaultdict(set)
    ranks = []
    for row in plan()['rows']:
        case = row['id']
        if case not in original['rows']:
            continue
        task = config['jobs'][case]
        _, _, pairs = decode(task['command'])
        require(task['tranche'] == 'A' and set(pairs) == original['rows'][case]['pairs'].keys(), 'not A')
        for pair in pairs:
            key = 'pw9-replicate:' + row['uid'] + ':' + pair
            ranks.append((sha(key.encode('ascii')), case, pair))
    require(len(ranks) == len(set(ranks)) == 3777, 'changed population')
    for _, case, pair in sorted(ranks)[:COUNT]:
        selected[case].add(pair)
    jobs = {}
    for case, retained in selected.items():
        source = config['jobs'][case]
        _, _, pairs = decode(source['command'])
        words = source['command'].split()
        gpu = original['rows'][case]['gpu']
        require(gpu in range(7) and words[-len(pairs):] == pairs and retained <= set(pairs), 'unknown launch')
        command = ' '.join(words[:-len(pairs)] + [pair for pair in pairs if pair in retained])
        labels = {edit: {name: pair for name, pair in links.items() if pair in retained}
                  for edit, links in source['pairs'].items() if retained.intersection(links.values())}
        jobs[case] = dict(source, command=command, pairs=labels, tranche='R2' if same_device else 'R',
                          forced_gpu=gpu if same_device else (gpu + 1) % 7)
    require(sum(len(decode(job['command'])[2]) for job in jobs.values()) == COUNT, 'missing replay')
    return dict(config, jobs=jobs, source_sha256=digest(trace_path('dp', 'A')), rule=RULE)


def prepare(write):
    config = sample()
    save(JOBS, compact(config), write)
    freeze = dict(schema='perfwave9/freeze/1', lane='repeat', plan_sha256=PANEL_DIGEST, price_sha256=digest(PRICES),
                  staged=staged_hashes('repeat', historical=not write),
                  source_sha256=config['source_sha256'], rule_commit=RULE, physical_pairs={'R': COUNT},
                  admit={'R': sorted(config['jobs'])},
                  schedule='First 378 by sha256(pw9-replicate:<UID>:<pair>) on A, gpu=(gpu+1)%7; all arm gates',
                  metrics='abs(delta1-delta2) in pp vs max and sum of mirror floors; secondary relative drift',
                  use='noise audit only; never pooled into any primary')
    save(FREEZE, encode(freeze), write)
    print(digest(FREEZE), len(config['jobs']), Counter(job['forced_gpu'] for job in config['jobs'].values()))


def prepare2(write):
    jobs, prices, freeze = filenames('repeat2')
    config = sample(same_device=True)
    expected = parse(verified(JOBS, '39a5f0cd534'))
    for task in expected['jobs'].values():
        task.update(tranche='R2', forced_gpu=(task['forced_gpu'] - 1) % 7)
    require(config == expected and PRICES == prices, 'R2 is not R on original GPUs')
    save(jobs, compact(config), write)
    record = dict(schema='perfwave9/freeze/1', lane='repeat2', plan_sha256=PANEL_DIGEST, price_sha256=digest(PRICES),
                  staged=staged_hashes('repeat2', historical=not write), source_sha256=config['source_sha256'],
                  rule_commit=RULE, repeat_sha256=sha(verified(trace_path('repeat', 'R'), '70c4d42df2e')),
                  admit={'R2': sorted(config['jobs'])}, physical_pairs={'R2': COUNT},
                  schedule='Exact 378 A pairs and commands of R, original A GPUs 0-6; all gates, same ABBA protocol',
                  metrics='A/R2, A/R, R/R2: abs difference of measured percent deltas in pp, p50 and p90; '
                          'outside per-pair max and sum of mirror floors, direction kept given first resolved, '
                          'flips given both resolved. All, new typed macro, GSU, SU/USO and WGM separately.',
                  use='Noise audit only. No prices, eligibility, primary outcomes or floor rules change.')
    save(freeze, encode(record), write)
    print(digest(freeze), len(config['jobs']), Counter(job['forced_gpu'] for job in config['jobs'].values()))


def metrics(rows):
    gaps = [item['gap_pp'] for item in rows]
    resolved = [item for item in rows if abs(item['dp_pct']) > item['dp_floor']]
    both = [item for item in resolved if abs(item['repeat_pct']) > item['repeat_floor']]
    return dict(n=len(rows), kernels=len({item['case'] for item in rows}), gap_pp=median(gaps),
                p90_gap_pp=float(np.quantile(gaps, 0.9)), floor_dp=median(item['dp_floor'] for item in rows),
                floor_repeat=median(item['repeat_floor'] for item in rows),
                max_floor=median(item['max_floor'] for item in rows),
                within_max=sum(item['gap_pp'] <= item['max_floor'] for item in rows),
                within_sum=sum(item['gap_pp'] <= item['dp_floor'] + item['repeat_floor'] for item in rows),
                relative_gap_pct=median(item['relative_gap_pct'] for item in rows),
                relative_within_max=sum(item['relative_gap_pct'] <= item['max_floor'] for item in rows),
                dp_resolved=len(resolved), both_resolved=len(both),
                same_sign_both=sum(item['dp_pct'] * item['repeat_pct'] > 0 for item in both),
                sign_retention=fraction(sum(item['dp_pct'] * item['repeat_pct'] > 0 for item in both), len(resolved)))


def comparison(case, pair, first_run, second_run, novel):
    first = measure(first_run['pairs'][pair])
    second = measure(second_run['pairs'][pair])
    gap = abs(first['observed'] - second['observed'])
    return dict(case=case, pair=pair, gpu=[first_run['gpu'], second_run['gpu']], novel_macro=novel,
                dp_pct=first['observed'], repeat_pct=second['observed'], dp_floor=first['floor'],
                repeat_floor=second['floor'], gap_pp=gap, max_floor=max(first['floor'], second['floor']),
                relative_gap_pct=100. * gap / (100. + first['observed']))


def score(write):
    original = parse(verified(trace_path('dp', 'A'), SOURCE))['rows']
    trace = trace_path('repeat', 'R')
    evidence = parse(trace.read_bytes())
    config = sample()
    require(compact(config) == JOBS.read_bytes() and evidence['jobs_sha256'] == digest(JOBS)
            and evidence['start']['freeze'] == digest(FREEZE) and evidence['rows'].keys() == config['jobs'].keys(),
            'different replication')
    groups = defaultdict(list)
    for case, data in evidence['rows'].items():
        source = original[case]
        task = config['jobs'][case]
        require((source['gpu'] + 1) % 7 == data['gpu'] == task['forced_gpu'] and not data['failed']
                and set(decode(task['command'])[2]) == data['pairs'].keys(), 'missing replication')
        for pair in data['pairs']:
            row = comparison(case, pair, source, data, task['novel_macro'])
            groups['all'].append(row)
            groups['new' if task['novel_macro'] else 'seen'].append(row)
            groups['physical:' + pair].append(row)
            groups['gpu:' + str(data['gpu'])].append(row)
            if any(value.get('edit') == pair for value in task['pairs'].values()):
                groups['primary'].append(row)
                groups['gsu' if pair in ('AG', 'ST') else 'su_uso'].append(row)
            else:
                groups['wgm'].append(row)
    require(len(groups['all']) == COUNT, 'incomplete remeasurement')
    result = dict(schema='perfwave9/replication/1', source_sha256=config['source_sha256'], trace_sha256=digest(trace),
                  metrics={name: metrics(rows) for name, rows in groups.items()}, rows=groups['all'])
    save(OUT / 'repeat-score.json', encode(result), write)
    print(result['metrics']['all'])


def retention(rows):
    dp = [row for row in rows if abs(row['dp_pct']) > row['dp_floor']]
    both = [row for row in dp if abs(row['repeat_pct']) > row['repeat_floor']]
    same = sum(row['dp_pct'] * row['repeat_pct'] > 0 for row in dp)
    flipped = sum(row['dp_pct'] * row['repeat_pct'] < 0 for row in both)
    outside = sum(row['gap_pp'] > row['dp_floor'] + row['repeat_floor'] for row in rows)
    return dict(**metrics(rows), same_sign_given_dp=same, same_sign_rate=fraction(same, len(dp)),
                flips_both=flipped, flip_rate=fraction(flipped, len(both)), outside_sum=outside,
                outside_sum_rate=fraction(outside, len(rows)))


def cuts(rows):
    groups = defaultdict(list)
    for row in rows:
        groups['all'].append(row)
        if row['novel_macro']:
            groups['new'].append(row)
        if row['pair'] in ('AG', 'ST'):
            groups['gsu'].append(row)
        elif row['pair'] in ('AS', 'AC'):
            groups['su_uso'].append(row)
        else:
            groups['wgm'].append(row)
    return groups


def audit(write):
    raw = verified(OUT / 'repeat-score.json', '70c4d42df2e')
    scores = parse(raw)
    groups = cuts(scores['rows'])
    require(all(metrics(rows) == scores['metrics'][group] for group, rows in groups.items()), 'audit groups changed')
    result = dict(source_sha256=sha(raw), metrics={group: retention(rows) for group, rows in groups.items()})
    save(OUT / 'repeat-retention.json', encode(result), write)
    for key, data in result['metrics'].items():
        print(key, 'same/all DP-resolved, flip/both, outside sum/all:', data['same_sign_given_dp'],
              data['dp_resolved'], data['flips_both'], data['both_resolved'], data['outside_sum'], data['n'])


def audit2(write):
    jobs, _, freeze = filenames('repeat2')
    config = sample(same_device=True)
    require(compact(config) == verified(jobs, 'f13a1753f0a'), 'R2 job drift')
    traces = {'A': verified(trace_path('dp', 'A'), SOURCE), 'R': verified(trace_path('repeat', 'R'), '70c4d42df2e'),
              'R2': trace_path('repeat2', 'R2').read_bytes()}
    runs = {name: parse(raw) for name, raw in traces.items()}
    target = runs['R2']
    require(target['start']['freeze'] == sha(verified(freeze, 'f13a1753f0a')) and target['jobs_sha256'] == digest(jobs)
            and target['rows'].keys() == config['jobs'].keys() == runs['R']['rows'].keys(), 'R2 trace drift')
    comparisons = {name: [] for name in ('A/R2', 'A/R', 'R/R2')}
    for case, task in sorted(config['jobs'].items()):
        group = {name: data['rows'][case] for name, data in runs.items()}
        _, arms, pairs = decode(task['command'])
        require(group['A']['gpu'] == group['R2']['gpu'] == task['forced_gpu']
                and (task['forced_gpu'] + 1) % 7 == group['R']['gpu']
                and set(pairs) == group['R']['pairs'].keys() == group['R2']['pairs'].keys()
                and all(not item['failed'] and item['gates'].keys() == arms.keys() for item in group.values()),
                'unmatched gates or devices')
        for contrast, values in comparisons.items():
            left, right = contrast.split('/')
            for pair in pairs:
                values.append(comparison(case, pair, group[left], group[right], task['novel_macro']))
    summary = {contrast: {cut: retention(group) for cut, group in cuts(rows).items()}
               for contrast, rows in comparisons.items()}
    require(summary['A/R'] == parse(verified(OUT / 'repeat-retention.json', 'd7abff73fca'))['metrics']
            and all(group['all']['n'] == COUNT for group in summary.values()), 'different noise population')
    result = dict(schema='perfwave9/noise/1', sha256={name: sha(raw) for name, raw in traces.items()},
                  dispatch={name: data['windows']['dispatch'] for name, data in runs.items()},
                  definition='Labels dp and repeat refer to left and right runs in each contrast, respectively.',
                  metrics=summary, rows=comparisons)
    save(OUT / 'repeat2-score.json', encode(result), write)
    for contrast, by_cut in summary.items():
        for name, data in by_cut.items():
            print(contrast, name, data['n'], *(round(data[key], 3) for key in (
                'gap_pp', 'p90_gap_pp', 'within_max', 'within_sum', 'outside_sum', 'same_sign_given_dp',
                'dp_resolved', 'flips_both', 'both_resolved', 'relative_gap_pct')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = {'prepare': prepare, 'score': score, 'audit': audit, 'prepare2': prepare2, 'audit2': audit2}
    parser.add_argument('action', choices=actions)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    actions[args.action](args.write)

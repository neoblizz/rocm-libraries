#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.panel inputs|jobs [--write]"""

import argparse
from collections import Counter, defaultdict
from math import ceil, prod

from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.panel_e import PATH, exact_cell
from perfwave9.protocol import BLOCKS, HOT, WARM, bind, endpoint, inputs
from perfwave9.schedule import command, comparisons, receipt


OUT = ROOT / 'graph/eval10'
PIN = '2301a8476b96fe88d551786bb8d5f4279d09affd'
PLAN = 'c70dd922bd589a06d4fa94303a17cffb2283715837ce602fe11ebce1cbe15cdc'
PACKETS = OUT / 'e-packets.tsv'
JOBS = OUT / 'e-jobs.json'


def plan():
    raw = verified(PATH, PIN)
    require(sha(raw) == PLAN, 'changed E registration')
    return parse(raw)


def strict(row, kernel):
    arms = {arm: endpoint(row, kernel, arm) for arm in 'ST'}
    require(arms['S']['gsu'] == row['natural'] and arms['T']['gsu'] == row['parts'] != row['natural']
            and all(item['mode'] == 1 and not item['wgm'] and item['mask'] == 3 for item in arms.values()),
            'not the registered strict split edit')
    return arms


def pack_input(frame):
    return ('\n'.join(inputs(frame, resolve=strict)) + '\n').encode()


def replicas(rows):
    groups = defaultdict(list)
    for row in rows:
        rank = sha(('pw10-E-replicate:' + row['uid']).encode('ascii'))
        groups[exact_cell(row)].append((rank, row['id']))
    return sorted(case for group in groups.values() for _, case in sorted(group)[:ceil(len(group) / 10)])


def jobs(frame, text):
    require(sha(compact(frame)) == PLAN, 'wrong registration')
    packets = bind(frame, text, resolve=strict)
    images = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    build = receipt('', text, images)
    build['input_sha256'] = sha(pack_input(frame))
    tasks = {}
    for row in frame['rows']:
        case, cell = row['id'], row['cell']
        arms = packets[case]
        _, pairs = comparisons(arms, {'gsu_strict': 'STU'})
        require(pairs == ['ST'] and row['ga'] == 3 and cell['batch'] == 1
                and all(len(arm['launches']) == 1 for arm in arms.values()), 'wrong physical contrast')
        tasks[case] = dict(release=row['release'], weight=prod(cell[field] for field in 'MNK'),
                           command=command(row, arms, pairs))
    selected = replicas(frame['rows'])
    require(len(tasks) == 506 and len(set(selected)) == len(selected) == 52, 'incomplete holdout')
    return dict(schema='eval10/strict-jobs/1', registration=PIN, plan_sha256=PLAN, build=build,
                blocks=BLOCKS, warm=WARM, hot=HOT, jobs=tasks, replicate=selected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['inputs', 'jobs'])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame = plan()
    if args.step == 'inputs':
        print(pack_input(frame).decode(), end='')
    else:
        schedule = jobs(frame, PACKETS.read_text())
        raw = compact(schedule)
        save(JOBS, raw, args.write)
        print(sha(raw), len(schedule['jobs']), Counter(exact_cell(row) for row in frame['rows']
                                                      if row['id'] in schedule['replicate']))

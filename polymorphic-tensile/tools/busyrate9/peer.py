#!/usr/bin/env python3
"""Usage: PYTHONPATH=FROZEN_PEER_TOOLS:tools python3 -B -m busyrate9.peer [--write] [--packets PACKED_TSV]."""

import argparse
from functools import lru_cache
from pathlib import Path
import subprocess

from busyrate9.acquire import OUT
from detaxis.packet import uid_number
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha
from perfwave9 import forecast, inventory, panel, protocol, schedule
from split8.protocol import plan as exposed


PEER = 'ca39d019f5b3c53297c1f0fa0cd43145e2bc18fb'
EXT = '371a329f7b60774e6f71a7dd1459b8ef8b9a6f05'
HISTORY = OUT / 'disjoint.json'
PACKETS = OUT / 'packets.tsv'
IDENTITY = ('uid', 'symbol', 'body', 'problem')


@lru_cache(maxsize=None)
def blob(path):
    return subprocess.check_output(['git', 'show', f'{PEER}:polymorphic-tensile/{path}'], cwd=ROOT)


def roster():
    for module in (forecast, inventory, panel, protocol, schedule):
        path = Path(module.__file__)
        require(path.read_bytes() == blob('tools/perfwave9/' + path.name), 'use frozen peer scripts')
    raw = {name: blob(f'graph/perfwave9/{name}.json') for name in ('plan', 'prices', 'jobs', 'tranches')}
    frame, prices, jobs, tranches = map(parse, raw.values())
    require(protocol.PANEL_DIGEST == sha(raw['plan']) == prices['plan_sha256'] == jobs['plan_sha256']
            and sha(raw['prices']) == jobs['price_sha256'] and prices['native']['revision'] == EXT
            and prices['ordered_methods'] == ['stock', 'ext', 'zero'] and jobs['edits'] == prices['arms'] == protocol.EDITS
            and prices['packets_sha256'] == jobs['build']['packets_sha256'], 'unbound comparison')
    require(len(frame['rows']) == 778 and all(len({row[key] for row in frame['rows']}) == 778 for key in (*IDENTITY, 'id'))
            and len({uid_number(row['uid']) for row in frame['rows']}) == 778, 'non-independent roster')
    require(schedule.tranches(frame) == tranches and len(tranches['B']) == 193, 'tranche mismatch')
    selected = set(tranches['B'])
    frame['rows'] = [row for row in frame['rows'] if row['id'] in selected]
    frame['kernels'] = {row['uid']: frame['kernels'][row['uid']] for row in frame['rows']}
    require(sum(row['novel_macro'] for row in frame['rows']) == 68, 'macro mismatch')
    for key in IDENTITY:
        require({row[key] for row in frame['rows']}.isdisjoint(row[key] for row in exposed()['rows']),
                'split8 overlap: ' + key)
    for source, key in ((prices, 'rows'), (jobs, 'jobs')):
        source[key] = {case: source[key][case] for case in tranches['B']}
    require(all(job['tranche'] == 'B' for job in jobs['jobs'].values()), 'exposed tranche')
    return frame, prices, jobs, {key: sha(value) for key, value in raw.items()}


def audit(frame, hashes):
    kernels = {}
    for job in inventory.tables({**inventory.RELEASES, **inventory.HISTORY}):
        release, _, prefix = job
        header, items, choices = inventory.load(job)
        del choices
        require(header == frame['releases'][release]['tables'][prefix], 'logic or code object drift')
        for index, item in items.items():
            require((release, index) not in kernels, 'duplicate kernel')
            kernels[release, index] = item
    blocked, proof = panel.history(kernels)
    require(proof == frame['history'], 'prior panel or closure drift')
    for row in frame['rows']:
        item = kernels[row['release'], row['index']]
        require({key: value for key, value in item.items() if key != 'aliases'} == frame['kernels'][row['uid']],
                'recipe crosswalk')
        require(all((str(uid_number(row[key])) if key == 'uid' else row[key]) not in blocked[key] for key in IDENTITY)
                and row['novel_macro'] == (row['macro'] not in blocked['macro']), 'prior exposure')
    return dict(schema='busyrate9/holdout/1', peer=PEER, tranche='B', sources=hashes, history=proof,
                catalog=len(kernels), unique={key: len({row[key] for row in frame['rows']}) for key in IDENTITY},
                intersections={key: 0 for key in IDENTITY}, novel_macro=sum(row['novel_macro'] for row in frame['rows']))


def bind(frame, prices, jobs, packet_bytes):
    images = protocol.bind(frame, packet_bytes.decode('ascii'))
    for row in frame['rows']:
        case = row['id']
        job = schedule.task(row, images[case], prices['rows'][case]['delta_pct'], protocol.EDITS)
        require(job == jobs['jobs'][case], 'packet, workspace, pair, or gate drift: ' + case)
    return images


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--packets', type=Path)
    args = parser.parse_args()
    frame, prices, jobs, hashes = roster()
    if args.packets:
        raw = args.packets.read_bytes()
        require(sha(raw) == prices['packets_sha256'], 'different pack transcript')
        selected = {row['id'].encode() for row in frame['rows']}
        packets = b''.join(line for line in raw.splitlines(keepends=True) if line.split(maxsplit=1)[0] in selected)
    else:
        packets = PACKETS.read_bytes()
    bind(frame, prices, jobs, packets)
    record = dict(audit(frame, hashes), packet_sha256=sha(packets))
    publish(PACKETS, packets, args.write)
    publish(HISTORY, encode(record), args.write)
    print(record['unique'], record['history']['closed'])

#!/usr/bin/env python3
"""Usage: PYTHONPATH=C_PEER_TOOLS:tools python3 -B -m busyrate9.cohort [--write]. No timing inputs."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import yaml

from busyrate9 import evaluate, peer
from busyrate9.acquire import OUT
from detaxis.packet import uid_number
from graph_origami.evidence import encode, parse, publish, require, sha, unique
from perfwave9 import cohort_c, forecast, inventory, panel, panel_c, protocol, schedule, worker


SNAPSHOT = '50ee0fae9f22945810d0d6809034762d2c353559'
PLAN = 'c278defccdddda082080da289430cd49895e1aaf'
DIGEST = '5119dbe89424cbffa8deda20cef269835009e123b81b55f58ab5ca63bd70b0f6'
PROOF = OUT / 'c-proof.json'
PACKETS = OUT / 'c-packets.tsv'


def roster():
    for module in (cohort_c, forecast, inventory, panel, panel_c, protocol, schedule, worker):
        path = Path(module.__file__)
        require(path.read_bytes() == evaluate.blob(SNAPSHOT, 'tools/perfwave9/' + path.name), 'peer version')
    raw = {key: evaluate.blob(SNAPSHOT, 'graph/perfwave9/c-' + key + '.json')
           for key in ('plan', 'prices', 'jobs', 'commitment')}
    frame, prices, jobs, commitment = map(parse, raw.values())
    hashes = {key: sha(value) for key, value in raw.items()}
    require(hashes['plan'] == prices['plan_sha256'] == jobs['plan_sha256'] == commitment['plan_sha256'] == DIGEST
            == sha(evaluate.blob(PLAN, 'graph/perfwave9/c-plan.json')) == protocol.C_DIGEST
            and hashes['prices'] == jobs['price_sha256'] == commitment['price_sha256']
            and hashes['jobs'] == commitment['jobs_sha256'] and commitment['registration'] == PLAN
            and prices['ordered_methods'] == ['stock', 'ext', 'zero'] and prices['native']['revision'] == peer.EXT
            and jobs['edits'] == prices['arms'] == protocol.EDITS and commitment['submitted'] == 512
            and set(prices['rows']) == set(jobs['jobs']) == {row['id'] for row in frame['rows']}, 'C provenance')
    require(Counter((row['ga'], row['natural'] == 1) for row in frame['rows'])
            == {(ga, add): 128 for ga in (2, 3) for add in (True, False)}
            and sum(row['novel_macro'] for row in frame['rows']) == commitment['new_macro'] == 96,
            'C strata or support')
    return frame, prices, jobs, hashes


def bind(frame, prices, jobs, raw):
    require(sha(raw) == prices['packets_sha256'] == jobs['build']['packets_sha256'], 'C pack transcript')
    images = protocol.bind(frame, raw.decode('ascii'))
    for row in frame['rows']:
        case = row['id']
        job = schedule.task(row, images[case], prices['rows'][case]['delta_pct'], protocol.EDITS)
        require(dict(job, tranche='C') == jobs['jobs'][case], 'C packet or pair drift')
    return images


def verify_logic(group):
    (filename, digest), records = group
    raw = (inventory.FAMILY / 'GridBased' / filename).read_bytes()
    require(sha(raw) == digest, 'different logic')
    header = yaml.load(raw.split(b'\nExactLogic:\n', 1)[0], Loader=yaml.CSafeLoader)
    entries = unique((item['SolutionIndex'], item) for item in header['Solutions'])
    modes = []
    for case, index, uid, ga in records:
        state = header['DefaultSolution'] | entries[index]
        require(state['SolutionUID'] == uid and state['GlobalSplitUAlgorithm'] ==
                ('MultipleBufferSingleKernel' if ga == 3 else 'MultipleBuffer'), 'unexpected GSU path')
        if ga == 3:
            require(state['MbskPrefetchMethod'] == 0, 'different MBSK schedule')
            modes.append((case, state['MbskPrefetchMethod']))
    return modes


def audit(frame, hashes):
    kernels = {}
    for job in inventory.tables({**inventory.RELEASES, **inventory.HISTORY}):
        release, _, prefix = job
        header, items, choices = inventory.load(job)
        del choices
        require(header == frame['releases'][release]['tables'][prefix], 'changed source or code object')
        for index, item in items.items():
            require((release, index) not in kernels, 'duplicate catalog entry')
            kernels[release, index] = item
    prior = parse(peer.blob('graph/perfwave9/plan.json'))
    with TemporaryDirectory() as tmp:
        registry = Path(tmp) / 'sk-registry.json'
        registry.write_bytes(evaluate.blob(SNAPSHOT, 'graph/perfwave9/sk-registry.json'))
        with patch.object(panel_c, 'REGISTRY', registry):
            blocked, proof = panel_c.exclusion(kernels, prior)
    require(proof == frame['history'], 'different exposure closure')
    identity = {}
    for key in (*peer.IDENTITY, 'id'):
        values = {str(uid_number(row[key])) if key == 'uid' else row[key] for row in frame['rows']}
        overlap = values & (blocked[key] if key != 'id' else {row['id'] for row in prior['rows']})
        require(len(values) == 512 and not overlap, 'panel overlap: ' + key)
        identity[key] = dict(unique=len(values), overlap=len(overlap))
    groups = defaultdict(list)
    for row in frame['rows']:
        item = kernels[row['release'], row['index']]
        require(frame['kernels'][row['uid']] == {key: value for key, value in item.items() if key != 'aliases'}
                and row['novel_macro'] == (row['macro'] not in blocked['macro']), 'wrong incumbent or novelty')
        digest = frame['releases'][row['release']]['tables'][item['table']]['source']
        groups[item['filename'], digest].append((row['id'], item['logic_index'], row['uid'], row['ga']))
    with ProcessPoolExecutor(max_workers=3) as pool:
        modes = unique(pair for records in pool.map(verify_logic, groups.items()) for pair in records)
    require(len(modes) == 256, 'missing GA3 algorithm')
    return dict(schema='busyrate9/cohort-proof/1', snapshot=SNAPSHOT, plan=PLAN, sources=hashes, history=proof,
                identity=identity, novel=96, kernels=len(kernels), logic_files=len(groups), mbsk=modes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame, prices, jobs, hashes = roster()
    packets = (forecast.DATA / 'c-packed.tsv').read_bytes() if args.write else PACKETS.read_bytes()
    bind(frame, prices, jobs, packets)
    proof = dict(audit(frame, hashes), packets_sha256=sha(packets))
    publish(PACKETS, packets, args.write)
    publish(PROOF, encode(proof), args.write)
    print(proof['identity'], proof['logic_files'], proof['history']['including_queue'])

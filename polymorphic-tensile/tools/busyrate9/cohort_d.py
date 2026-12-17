#!/usr/bin/env python3
"""Usage: PYTHONPATH=D_DRAW_TOOLS:tools python3 -B -m busyrate9.cohort_d [--write]. CPU; no timing inputs."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from busyrate9 import cohort, evaluate, peer
from busyrate9.predict import compact
from busyrate9.score import OUT
from detaxis.packet import uid_number
from graph_origami.evidence import encode, git, parse, publish, require, sha


PLAN = 'a7115e3d81813f36d588fc97e8221e7b51290cf9'
DIGEST = '2b0b16f56577dfeacc035d75bde8c049da6f62a7d488a4849e7757a2211207c4'
PEER = 'b2bc00a049a2f543eee590cb5d5109b65e2d0cde'
PROOF = OUT / 'd-proof.json'
PACKETS = OUT / 'd-packets.tsv'
CELLS = {'add': 105, 'remove': 81}


def plan():
    raw = evaluate.blob(PLAN, 'graph/perfwave9/d-plan.json')
    frame = parse(raw)
    require(sha(raw) == DIGEST and frame['cohort'] == 'D' and frame['seed'] == 9420917
            and all(row['ga'] == 2 and not row['novel_macro'] for row in frame['rows'])
            and Counter('add' if row['natural'] == 1 else 'remove' for row in frame['rows']) == CELLS,
            'D plan or population drift')
    return frame


def disjoint(rows, prior):
    identity = {}
    for key in (*peer.IDENTITY, 'id'):
        def names(records):
            return {uid_number(row[key]) if key == 'uid' else row[key] for row in records}
        values = names(rows)
        shared = values.intersection(names(prior))
        require(len(values) == len(rows) and not shared, 'duplicate or exposed ' + key)
        identity[key] = dict(unique=len(values), overlap=len(shared))
    return identity


def registered():
    from perfwave9 import protocol

    git('merge-base', '--is-ancestor', PLAN, PEER)
    raw = {key: evaluate.blob(PEER, f'graph/perfwave9/d-{key}.json')
           for key in ('plan', 'prices', 'jobs', 'commitment')}
    hashes = {key: sha(value) for key, value in raw.items()}
    registry = parse(evaluate.blob(PEER, 'orchestration/ledger/frozen.json'))
    frame = plan()
    prices, jobs, contract = (parse(raw[key]) for key in ('prices', 'jobs', 'commitment'))
    require(hashes['commitment'] == registry['polymorphic-tensile/graph/perfwave9/d-commitment.json']['sha256']
            and contract['registration'] == PLAN and contract['lane'] == 'd'
            and hashes['plan'] == contract['plan_sha256'] == prices['plan_sha256'] == jobs['plan_sha256'] == DIGEST
            and hashes['prices'] == contract['price_sha256'] == jobs['price_sha256']
            and hashes['jobs'] == contract['jobs_sha256'] and contract['submitted'] == len(frame['rows'])
            and contract['primary_pairs'] == 1428 and contract['replica_pairs'] == 144
            and len(set(contract['replicate'])) == 20 and prices['ordered_methods'] == ['stock', 'ext', 'zero']
            and prices['arms'] == jobs['edits'] == protocol.EDITS and prices['native']['revision'] == peer.EXT
            and prices['rows'].keys() == jobs['jobs'].keys() == {row['id'] for row in frame['rows']},
            'D peer registration drift')
    return frame, prices, jobs, hashes


def bind(frame, prices, jobs, raw):
    from perfwave9 import protocol, schedule

    require(sha(raw) == prices['packets_sha256'] == jobs['build']['packets_sha256'], 'D packet source')
    images = protocol.bind(frame, raw.decode('ascii'))
    for row in frame['rows']:
        case = row['id']
        item = schedule.task(row, images[case], prices['rows'][case]['delta_pct'], protocol.EDITS)
        require(dict(item, tranche='D') == jobs['jobs'][case] and item['pairs']['gsu_strict']['edit'] == 'ST',
                'D schedule or packet drift')
    return images


def replay():
    from perfwave9 import inventory, panel, panel_c, panel_d, protocol

    frame = plan()
    git('merge-base', '--is-ancestor', cohort.SNAPSHOT, PLAN)
    for module in (inventory, panel, panel_c, panel_d, protocol):
        path = Path(module.__file__)
        require(path.read_bytes() == evaluate.blob(PLAN, 'tools/perfwave9/' + path.name), 'different draw code')
    sources = {}
    with TemporaryDirectory() as scratch:
        for name in ('plan.json', 'c-plan.json', 'sk-registry.json'):
            raw = evaluate.blob(PLAN, 'graph/perfwave9/' + name)
            sources[name] = sha(raw)
            (Path(scratch) / name).write_bytes(raw)
        with patch.object(protocol, 'PLAN', Path(scratch) / 'plan.json'), \
                patch.object(panel_c, 'REGISTRY', Path(scratch) / 'sk-registry.json'):
            prior = protocol.plan()['rows'] + protocol.plan('C')['rows']
            require(len(prior) == 1290 and sha(compact(panel_d.draw())) == DIGEST, 'D draw mismatch')
    identity = disjoint(frame['rows'], prior)
    groups = defaultdict(list)
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        digest = frame['releases'][row['release']]['tables'][kernel['table']]['source']
        groups[kernel['filename'], digest].append((row['id'], kernel['logic_index'], row['uid'], row['ga']))
    with ProcessPoolExecutor(max_workers=3) as pool:
        checked = list(pool.map(cohort.verify_logic, groups.items()))
    require(len(checked) == len(groups) and not any(checked), 'unexpected inline algorithm')
    return dict(schema='busyrate9/disjoint-d/1', plan=PLAN, sha256=DIGEST, history=frame['history'],
                sources=sources, stratum=CELLS, prior_rows=len(prior), identity=identity, novel=0,
                algorithm='MultipleBuffer', logic_files=len(groups), supply=frame['supply'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    from perfwave9 import forecast

    frame, prices, jobs, hashes = registered()
    packets = (forecast.DATA / 'd-packed.tsv' if args.write else PACKETS).read_bytes()
    bind(frame, prices, jobs, packets)
    result = dict(replay(), peer=PEER, peer_sha256=hashes, packets_sha256=sha(packets))
    publish(PACKETS, packets, args.write)
    publish(PROOF, encode(result), args.write)
    print(result['identity'], result['logic_files'], result['history']['including_c'])

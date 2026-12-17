#!/usr/bin/env python3
"""Usage: python3 -B -m kstart.gates {--write,GATE_RAW_SHA} (T11, no GPU or price)."""

import sys

from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from guard import read, stamp
from kstart import acquire, dispatch, transport
from kstart.worker import IDENTITY, STORE, bound


PANEL = 'a2e253e85ea02c9543be480745e585ba735ebb71'
BARE_GATE = '36782c86d42d9538317fb65972c056e75b4d1221'
T32 = '3d4113527cdf605cc776a52b91e4da3b3cfc3aae'
PROOF = '3398f7ca6c253f4943516f13cd3bf1cbfebf3e1f77ce6b386ba7e3e7249f5832'
LOST = 'not_acquired:transport_lost_before_first_exchange'
RAW = STORE / 'gate-raw.json'
SOURCES = ('tools/kstart/transport.py', 'tools/kstart/gates.py')


def stopped(proof, bare_ids):
    before, cancel, after = (proof[key] for key in ('before', 'cancel', 'after'))
    job = cancel['job']
    transport.require_original(job)
    require(cancel['action'] == 'scancel' and cancel['status'] == cancel['stdout_bytes'] == 0, 'cancel failed')
    previous = int(git('log', '-1', '--format=%ct', T32))
    for sample in (before['workstation'], before['scheduled'], cancel, after['workstation'], after['scheduled']):
        left, right = stamp(sample['left']), stamp(sample['right'])
        require(previous < left < right, 'invalid workstation brackets')
        previous = right
    for snapshot in (before, after):
        local, remote = snapshot['workstation'], snapshot['scheduled']
        require(snapshot['job'] == job and local['matches'] == dict(dispatch=[], transport=[])
                and local['entries'] == sorted(bare_ids) and remote['entries'] == [] and remote['directory'] is False,
                'client, capture or different job')
    prefix = job + '|' + transport.SUBMIT + '|'
    queued, = before['scheduled']['squeue']
    require(queued.startswith(prefix) and '|PENDING|' in queued and not after['scheduled']['squeue']
            and before['scheduled']['sacct'] == prefix + 'Unknown|Unknown|PENDING|0:0|5|0|0'
            and after['scheduled']['sacct'] == prefix + 'None|2026-12-17T09:10:15|CANCELLED|0:0|5|0|0',
            'not the pending-to-cancelled request')
    require(sha(encode(proof)) == PROOF, 'changed T11 receipts')
    return previous


def combine(plan, proof):
    original = parse(verified(STORE / 'gate-bare-raw.json', BARE_GATE))
    bare = [row['id'] for row in plan['rows'] if row['lane'] == 'bare']
    stopped(proof, bare)
    missing = [dict(key={name: row[name] for name in IDENTITY}, status='not_acquired',
                    reason=LOST.split(':')[1], proof_sha256=PROOF)
               for row in plan['rows'] if row['lane'] == 'scheduled']
    require(original['registration'] == PANEL and original['lane'] == 'bare'
            and len(bare) == len(original['attempts']) == 10 and len(missing) == 9, 'wrong panel')
    return dict(registration=PANEL, attempts=original['attempts'], not_acquired=missing,
                transport=dict(steering=T32, proof=proof, squeue_format=transport.QUERY,
                               sacct_format=transport.ACCOUNT, process_filters=transport.FILTERS,
                               sources={name: sha((ROOT / name).read_bytes()) for name in SOURCES}))


def replay(raw, plan, sources, cases):
    require(encode(raw) == encode(combine(plan, raw['transport']['proof'])), 'altered evidence or exclusions')
    records = iter(raw['attempts'])
    previous = acquire.revision_time(PANEL)
    gates = {}
    for key, (row, prior) in cases.items():
        if row['lane'] == 'scheduled':
            gates[key] = dict(refusal=LOST)
            continue
        item = next(records)
        pins = bound('gate', PANEL, plan, None, row, prior, item['begin']['pins']['approval'], sources)
        previous, data = acquire.validate(item, pins, previous)
        require(not data['refusal'] and data['packets'] == row['packets'], 'invalid K6a gate')
        gates[key] = data
    require(next(records, None) is None and len(gates) == 19 and previous < acquire.revision_time(BARE_GATE) + 1,
            'extra or late receipt')
    return gates


def checked(panel, publication):
    require(panel == PANEL, 'wrong registration')
    dispatch.verify('gate', panel)
    plan, _, sources, cases = acquire.setup('gate', panel)
    if publication:
        git('merge-base', '--is-ancestor', BARE_GATE, publication)
        for name in SOURCES:
            verified(name, publication)
        raw = parse(verified(RAW, publication))
        require(stopped(raw['transport']['proof'], [key for key, (row, _) in cases.items() if row['lane'] == 'bare'])
                < acquire.revision_time(publication) + 1, 'post-publication evidence')
    else:
        raw = combine(plan, {key: read(transport.DATA / f'transport-{key}.json') for key in ('before', 'cancel', 'after')})
    gates = replay(raw, plan, sources, cases)
    publish(RAW, encode(raw), not publication)
    return gates


if __name__ == '__main__':
    require(len(sys.argv) == 2, __doc__)
    checked(PANEL, None if sys.argv[1] == '--write' else sys.argv[1])

#!/usr/bin/env python3
"""Usage: tools/codex_review_kpanel6.py [--gate GATE_COMMIT]. CPU replay of held-out K-start receipts."""

import argparse
from collections import Counter

from codex_review_kprobe6 import IDENTITY, commit_time, permits, receipt, stamp
from codex_review_kstart6 import CONSTANTS, DIRECTORY, PANEL, blob, encode, git, parse, require, sha


BARE = '36782c86d42d9538317fb65972c056e75b4d1221'
GATE = 'cd0366ab542d33573b263f988def83dcf38516eb'
STOP = '3d4113527cdf605cc776a52b91e4da3b3cfc3aae'
PROOF = '3398f7ca6c253f4943516f13cd3bf1cbfebf3e1f77ce6b386ba7e3e7249f5832'
REASON = 'transport_lost_before_first_exchange'
APPROVALS = [('constants', CONSTANTS, '2026-12-17T08:26:40Z'), ('panel', PANEL, '2026-12-17T08:34:01Z')]


def bare():
    git('merge-base', '--is-ancestor', PANEL, BARE)
    git('merge-base', '--is-ancestor', BARE, 'origin/pt/codex-kstart')
    raw = blob(BARE, DIRECTORY + 'gate-bare-raw.json')
    data = parse(raw)
    require(sha(raw) == '27c3920e05f1cdf8e0d5eb5dc8ef5fce844ef06e6c2907625ca20a1180ba64de'
            and data['lane'] == 'bare' and data['registration'] == PANEL and len(data['attempts']) == 10,
            'bare tranche changed')
    return data['attempts']


def stopped(data, plan):
    evidence = data['transport']
    sources = {name: sha(blob(GATE, name)) for name in ('tools/kstart/transport.py', 'tools/kstart/gates.py')}
    proof = evidence['proof']
    require(evidence['steering'] == STOP and evidence['sources'] == sources and sha(encode(proof)) == PROOF,
            'changed stop authority or source')
    missing = [dict(key={name: row[name] for name in IDENTITY}, reason=REASON, status='not_acquired', proof_sha256=PROOF)
               for row in plan['rows'] if row['lane'] == 'scheduled']
    require(len(missing) == 9 and encode(data['not_acquired']) == encode(missing), 'wrong scheduled status')
    before, cancel, after = (proof[key] for key in ('before', 'cancel', 'after'))
    previous = commit_time(STOP)
    for event in (before['workstation'], before['scheduled'], cancel, after['workstation'], after['scheduled']):
        require(previous < stamp(event['left']) < stamp(event['right']) < commit_time(GATE) + 1, 'clock order')
        previous = stamp(event['right'])
    require(cancel['action'] == 'scancel' and encode([cancel['status'], cancel['stdout_bytes']]) == encode([0, 0]),
            'cancellation failed')
    ids = sorted(row['id'] for row in plan['rows'] if row['lane'] == 'bare')
    for snapshot in (before, after):
        local, remote = snapshot['workstation'], snapshot['scheduled']
        require(snapshot['job'] == cancel['job'] and local['matches'] == dict(dispatch=[], transport=[])
                and local['entries'] == ids and remote['directory'] is False and remote['entries'] == [],
                'changed allocation, evidence of dispatch, or unaccounted attempt')
        job, submission, start, end, state, code, limit, elapsed, nodes = remote['sacct'].split('|')
        require(job == cancel['job'] and submission == '2026-12-17T08:34:31' and code == '0:0'
                and limit == '5' and elapsed == nodes == '0', 'wrong or used allocation')
        if snapshot is before:
            queued, = remote['squeue']
            require(start == end == 'Unknown' and state == 'PENDING' and queued.split('|')[:2] == [job, submission]
                    and queued.split('|')[4] == state, 'not pending')
        else:
            require(start == 'None' and end == '2026-12-17T09:10:15' and state == 'CANCELLED'
                    and remote['squeue'] == [], 'cancellation not terminal')


def gates(pin=None):
    plan = parse(blob(PANEL, DIRECTORY + 'panel.json'))
    require(sha(encode(plan)) == 'f90742a14758d356319768a6a35d03e628cba6472eb7ffbaa2785f8ff394b747', 'wrong K5')
    signatures, issued = permits(APPROVALS)
    previous = dict.fromkeys(('bare', 'scheduled'), issued)
    rows = [row for row in plan['rows'] if row['lane'] == 'bare']
    attempts = bare()
    if pin:
        require(git('rev-parse', pin) == GATE, 'wrong combined gate')
        git('merge-base', '--is-ancestor', BARE, pin)
        git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-kstart')
        data = parse(blob(pin, DIRECTORY + 'gate-raw.json'))
        require(len(data) == 4 and data['registration'] == PANEL and encode(data['attempts']) == encode(attempts),
                'unbound gate or changed bare receipts')
        stopped(data, plan)
    results = {}
    deadline = commit_time(BARE) + 1
    for row, item in zip(rows, attempts, strict=True):
        lane = row['lane']
        require(stamp(item['begin']['opening']['device']) > issued, 'early dispatch')
        previous[lane], frame = receipt(item, row, 'gate', PANEL, plan, signatures, previous[lane], deadline)
        require(not frame['blocks'] and not frame['host'] and row['id'] not in results, 'timed or duplicate gate')
        outputs = frame['outputs']
        require(all(choices[:2] == choices[2:] for choices in outputs.values()), 'not the original S or matched C')
        off, on, control = [{pattern: outputs[pattern][arm][0] for pattern in ('rows', 'cols')} for arm in (0, 1, 3)]
        validation = dict(off=off, on=on, control=control, control_matches_on=True, spread_matches_off=True,
                          general_changed=outputs['general'][0][2] != outputs['general'][1][2])
        results[row['id']] = dict(validation=validation, identity=frame['identity'], axis=row['axis'], lane=lane)
    return results


def bitwise(results):
    values = [item['validation'] for item in results.values()]
    return dict(complete=len(values), lanes=dict(Counter(item['lane'] for item in results.values())),
                off_rows=sum(bool(item['off']['rows']) for item in values),
                off_cols=sum(bool(item['off']['cols']) for item in values),
                uso_clean=sum(not any(item['on'].values()) for item in values),
                general_changed=sum(item['general_changed'] for item in values))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gate')
    args = parser.parse_args()
    print(encode(bitwise(gates(args.gate))).decode(), end='')

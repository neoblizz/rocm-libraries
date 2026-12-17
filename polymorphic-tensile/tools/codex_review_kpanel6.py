#!/usr/bin/env python3
"""Usage: tools/codex_review_kpanel6.py [--gate GATE_COMMIT]. CPU replay of held-out K-start receipts."""

import argparse
from collections import Counter

from codex_review_kprobe6 import commit_time, permits, receipt, stamp
from codex_review_kstart6 import CONSTANTS, DIRECTORY, PANEL, blob, encode, git, parse, require, sha


BARE = '36782c86d42d9538317fb65972c056e75b4d1221'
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


def gates(pin=None):
    plan = parse(blob(PANEL, DIRECTORY + 'panel.json'))
    require(sha(encode(plan)) == 'f90742a14758d356319768a6a35d03e628cba6472eb7ffbaa2785f8ff394b747', 'wrong K5')
    signatures, issued = permits(APPROVALS)
    previous = dict.fromkeys(('bare', 'scheduled'), issued)
    rows = [row for row in plan['rows'] if row['lane'] == 'bare']
    attempts = bare()
    if pin:
        git('merge-base', '--is-ancestor', BARE, pin)
        git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-kstart')
        data = parse(blob(pin, DIRECTORY + 'gate-raw.json'))
        tranche = [item for item in data['attempts'] if item['begin']['pins']['key']['lane'] == 'bare']
        require(len(data) == 2 and data['registration'] == PANEL and encode(tranche) == encode(attempts),
                'unbound gate or changed bare receipts')
        rows, attempts = plan['rows'], data['attempts']
    results = {}
    deadline = commit_time(pin or BARE) + 1
    for row, item in zip(rows, attempts, strict=True):
        lane = row['lane']
        require(stamp(item['begin']['opening']['device']) > issued, 'early dispatch')
        limit = commit_time(BARE) + 1 if lane == 'bare' else deadline
        previous[lane], frame = receipt(item, row, 'gate', PANEL, plan, signatures, previous[lane], limit)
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

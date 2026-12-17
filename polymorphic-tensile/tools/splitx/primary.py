#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.primary {measure [--at PIN],score --measure PIN} [--write].

CPU-only B15 overlay. The unbracketed receipt can only be refused. No
repair, new device path, alternative prices, or new statistics.
"""

import argparse
from collections import Counter, defaultdict
import time

from graph_origami.evidence import encode, git, publish, require, sha, verified
from splitx import score
from splitx.audit import assemble, folder, idle, inputs, published, timing_cases
from splitx.collect import records
from splitx.forecast import cross_check, graph_edit
from splitx.protocol import (DATA, PLAN, approval_time, binding, canonical, command, plan, read,
                             timestamp, validate_clock, validate_pair)
from splitx.register import BASE, EDITS
from splitx.trace import verify


ROOT = folder('P')
FREEZE = '83247f9094f731d62d6a3e2ec4dc44195244d88a'
ISSUED = '2026-12-17T07:56:26Z'
PERMIT = '1a50d07e3d6473c757c329028a5a2541c32cd4fa'
LOSS = '6fe2a9973a111534937bca4168501288d1df24fa'
CASE = 'gfx942-809892f51f2e'
DIGEST = '4c22540fd8aede80527235208a0cdaa1cbd60f264d04b988cbfa08cf609fb174'
REASON = 'transport-missing-clock-brackets'
SOURCE = 'tools/splitx/primary.py'


def contract():
    frame = plan()
    permit = canonical(verified(ROOT / 'permit.json', PERMIT))
    freeze = canonical(verified(ROOT / 'freeze.json', FREEZE))
    gate = assemble('gate', freeze['gate_pin'], track='P')
    stamp = permit['authorization']
    build, expected = inputs(FREEZE, freeze, gate, stamp)
    require(encode(expected) == encode(permit) and stamp['issued_utc'] == ISSUED
            and stamp['lines_sha256'] == sha(f'APPROVED freeze {FREEZE}\nissued {ISSUED}'.encode())
            and published(FREEZE, freeze['gate_pin']) <= approval_time(ISSUED)
            < timestamp(stamp['created_utc']) < published(PERMIT, FREEZE) + 1, 'wrong P permit')
    for name, digest in freeze['drivers'].items():
        require(sha(verified(f'tools/splitx/{name}.py', FREEZE)) == digest, 'changed frozen driver')
    require(verified(EDITS / 'codex-splitx-primary.json', FREEZE) == encode(graph_edit(frame, freeze))
            and freeze['admission']['demand'] == cross_check(frame), 'changed graph or peer')
    allowed = timing_cases(frame, gate, freeze, 'P')
    bound = {row['id']: binding(permit, build, build['lanes'][row['id']], row,
                                command(frame, row, gate['passed'][row['id']]['packets']))
             for row in frame['rows'] if row['id'] in allowed}
    require(len(allowed) == 21 and bound.keys() == allowed and next(iter(bound)) == CASE, 'wrong B11 frame')
    return frame, gate, freeze, permit, bound


def quarantine(entries, bound):
    require(len(entries) == 1 and sha(encode(entries[0])) == DIGEST, 'changed or repeated B15 receipt')
    head, end = entries[0]['begin'], entries[0]['end']
    for key, value in [('begin', head), ('end', end)]:
        require(encode(value) == verified(ROOT / 'interrupted' / f'{CASE}.0000.{key}.json', LOSS), 'B15 archive')
    require(bound['id'] == CASE and bound['lane'] == 'bare' and not entries[0]['stderr']
            and encode(head) == encode(bound | dict(attempt=0, started_utc=head['started_utc']))
            and end['begin_sha256'] == sha(encode(head)) and end['stderr_sha256'] == sha(b'')
            and end['stdout_sha256'] == sha(('\n'.join(end['stdout']) + '\n').encode())
            and end['state'] == 'complete' and end['rc'] == 0 and 'clock_brackets' not in end,
            'B15 binding or interruption differs')
    require(published(PERMIT, FREEZE) < timestamp(head['started_utc']) < timestamp(end['launched_utc'])
            < timestamp(end['ended_utc']) < published(LOSS, PERMIT) + 1, 'B15 compute chronology')
    return REASON


def acquired(bound):
    attempts = []
    for lane in ('bare', 'scheduled'):
        directory = DATA / 'runs/measure' / lane
        require(directory.is_dir() and not directory.is_symlink(), 'missing lane')
        files = set()
        for case, identity in bound.items():
            if identity['lane'] != lane:
                continue
            if case == CASE:
                pair = {key: directory / f'{CASE}.0000.{key}.json' for key in ('begin', 'end')}
                files.update(pair.values())
                attempts.append({key: read(path) for key, path in pair.items()} | dict(stderr=''))
            else:
                files.update(directory.glob(f'{case}.*'))
                attempts.extend(records(directory, identity))
        require(files == set(directory.iterdir()), 'unexpected lane file or B15 retry')
    return sorted(attempts, key=lambda item: (item['begin']['id'], item['begin']['attempt']))


def validate(entries, bound, previous, wall, until):
    for ordinal, entry in enumerate(entries):
        end = entry['end']
        require('clock_brackets' in end and not entry['stderr'], 'unbracketed or diagnostic-bearing P attempt')
        previous = validate_pair(entry, bound, ordinal, previous)
        wall = validate_clock(end['clock_brackets'], entry['begin'], previous, wall, until)
        require(previous < until and (end['state'] == 'busy') == (ordinal + 1 < len(entries)),
                'late receipt, repeat or unfinished busy')
    return previous, wall


def decisions(frame, gate, bound, attempts, until):
    grouped = defaultdict(list)
    for entry in attempts:
        grouped[entry['begin']['id']].append(entry)
    require(grouped.keys() == bound.keys(), 'missing or extra timing case')
    refused = {CASE: quarantine(grouped[CASE], bound[CASE])}
    passed = {}
    start = published(PERMIT, FREEZE)
    last = dict(bare=timestamp(grouped[CASE][0]['end']['ended_utc']), scheduled=start)
    wall = dict(bare=published(LOSS, PERMIT), scheduled=start)
    for row in frame['rows']:
        case = row['id']
        if case == CASE or case not in bound:
            continue
        lane = bound[case]['lane']
        last[lane], wall[lane] = validate(grouped[case], bound[case], last[lane], wall[lane], until)
        final = grouped[case][-1]
        end = final['end']
        if end['state'] in ('interrupted', 'interfered', 'preflight-failed'):
            refused[case] = end['state']
            continue
        idle(lane, end['before'])
        idle(lane, end['after'])
        require(end['before']['model'] == end['after']['model'], 'device changed')
        result = verify(frame, row, end, gate['passed'][case])
        require('reason' not in result, 'unexpected timed launch refusal')
        passed[case] = result | dict(lane=lane, receipt_sha256=sha(encode(final)), warning=False)
    require(passed.keys().isdisjoint(refused) and passed.keys() | refused.keys() == bound.keys(), 'lost decision')
    return passed, refused


def measurement(at=None, write=False):
    frame, gate, freeze, permit, bound = contract()
    path = ROOT / 'measure.json'
    old = canonical(verified(path, at)) if at else None
    if write:
        pin = git('log', '-1', '--format=%H', '--', 'polymorphic-tensile/' + SOURCE)
    else:
        pin = (old if at else read(path))['overlay']['pin']
    published(pin, LOSS)
    until = published(at, pin) + 1 if at else time.time()
    attempts = old['attempts'] if at else acquired(bound)
    passed, refused = decisions(frame, gate, bound, attempts, until)
    result = dict(schema='polymorphic-tensile/splitx-acquisition/1', track='P', stage='measure',
                  permit_pin=PERMIT, permit=permit, attempts=attempts, passed=passed, refused=refused,
                  overlay=dict(pin=pin, sha256=sha(verified(SOURCE, pin)), case=CASE, reason=REASON,
                               receipt_sha256=DIGEST, archive=LOSS))
    if at:
        require(encode(result) == encode(old), 'changed primary evidence')
    else:
        publish(path, encode(result), write)
    print('P', Counter(item['lane'] for item in passed.values()), Counter(refused.values()))
    return frame, gate, freeze, result


def document(measure_pin, score_pin):
    published(score_pin, measure_pin)
    frame, gate, freeze, measured = measurement(measure_pin)
    require(sha(verified(SOURCE, score_pin)) == measured['overlay']['sha256'], 'changed overlay')
    rows = score.join(frame, gate, freeze, measured)
    lost, = [row for row in rows if row['id'] == CASE]
    require(lost['prices'] == freeze['forecasts'][CASE]['delta_pct'] and lost['observed'] is None
            and lost['floor'] is None and lost['refusal'] == 'measure:' + REASON, 'unscorable B15 case')
    tables = score.panels(rows)
    units = tables['gfx942']['overall']['units']
    gap = units['uid']['models']['all']['vs_zero'] if units else None
    evidence = dict(panel_sha256=PLAN, gate_pin=freeze['gate_pin'], freeze_pin=FREEZE, permit_pin=PERMIT,
                    measure_pin=measure_pin, score_pin=score_pin, scorer_sha256=freeze['drivers']['score'],
                    gate_sha256=sha(encode(gate)), freeze_sha256=sha(encode(freeze)),
                    measure_sha256=sha(encode(measured)), permit_sha256=sha(encode(measured['permit'])))
    return dict(schema='polymorphic-tensile/splitx-scores/1', track='P', evidence=evidence, rows=rows, panels=tables,
                primary=dict(contrast='gfx942 overall UID all minus zero', gap=gap, descriptive=False,
                             confirmed=gap['ci'][1] < 0 if gap else None),
                acquisition=dict(baseline_commit=BASE, candidate_commit=BASE, contrast='runtime GSU on identical code',
                                 repeat_count=frame['blocks'], warm=frame['warm'], hot=frame['hot'],
                                 clocks='observed, not pinned; raw SMI in receipts where available',
                                 pattern_check='skipped: database unavailable'),
                seed=score.SEED, draws=score.DRAWS, numpy=score.np.__version__)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('measure', 'score'))
    parser.add_argument('--measure')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--at')
    args = parser.parse_args()
    if args.stage == 'measure':
        require(not args.measure, 'unexpected measure pin')
        measurement(args.at, args.write)
    else:
        require(args.measure and not args.at, 'use --measure for scores')
        path = ROOT / 'scores.json'
        pin = git('rev-parse', 'HEAD') if args.write else read(path)['evidence']['score_pin']
        data = document(args.measure, pin)
        publish(path, encode(data), args.write)
        edit = score.measured_edit(data)
        publish(EDITS / (edit['id'] + '.json'), encode(edit), args.write)
        print(data['primary'])

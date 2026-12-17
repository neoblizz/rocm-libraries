#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.audit gate|measure [--track L|P] [--permit PIN] [--write|--at PIN]."""

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import re
import time

from graph_origami.evidence import encode, git, publish, require, sha, verified
from splitx.collect import records
from splitx.protocol import (AMENDMENT, ARCH, DATA, FIRST, INITIAL, OUT, PANEL, PLAN, SOURCE, WARNING,
                             approval_time, binding, canonical, command, envelope, placement, plan, remaining,
                             timestamp, validate_clock, validate_pair)
from splitx.register import blob
from splitx.trace import verify


ADJUSTED = 'a8dad317c11d02f6d0adc9318b8a3a861aed396e'
TARGET = {'L': 'gfx1201', 'P': 'gfx942'}
DEADLINE = '2026-12-17T09:30:00.000000+00:00'
EARLY = 'acd50b1745f39d1b26e82e1145716086a405effe07d86067546b4a92d162567f'


def folder(track):
    require(track in TARGET, 'unknown freeze tranche')
    return OUT if track == 'L' else OUT / 'primary'


def pending(frame):
    lanes = placement(frame)
    deferred = {case for case in remaining(frame) if lanes[case] == 'scheduled'}
    require(len(deferred) == 4, 'wrong deferred case set')
    return deferred


def timing_cases(frame, gate, freeze, track):
    require(track in TARGET and freeze['timing_arch'] == TARGET[track]
            and freeze['track'] == gate['track'] == track, 'wrong timing track')
    deferred = pending(frame) if track == 'L' else set()
    accepted, refused = gate['passed'].keys(), gate['refused'].keys()
    assignments = placement(frame)
    require(gate['pending'] == freeze['pending'] == sorted(deferred)
            and accepted.isdisjoint(refused) and deferred.isdisjoint(accepted | refused)
            and accepted | refused | deferred == assignments.keys()
            and freeze['forecasts'].keys() == accepted and freeze['refused'] == gate['refused'],
            'incomplete frame or multiple decisions')
    require(all(gate['passed'][case]['lane'] == assignments[case] for case in accepted), 'wrong timing lane')
    return {case for case in accepted if ARCH[assignments[case]] == TARGET[track]}


@lru_cache(maxsize=None)
def published(pin, predecessor):
    require(isinstance(pin, str) and re.fullmatch('[0-9a-f]{40}', pin) and git('merge-base', pin, predecessor) == predecessor
            and git('merge-base', pin, 'HEAD') == pin and git('merge-base', pin, 'origin/pt/codex-splitx') == pin,
            'unpublished, unordered or unrelated evidence')
    return int(git('show', '-s', '--format=%ct', pin))


def inputs(pin, freeze=None, gate=None, stamp=None):
    stage = 'measure' if freeze else 'gate'
    build_file = 'devices-staged.json' if freeze else 'devices.json' if pin == FIRST else 'devices-v2.json'
    build = canonical(verified(OUT / build_file, pin))
    require(build['sources'] == {name: sha(blob(pin, name)) for name in SOURCE}
            and build['plan_sha256'] == PLAN and build['lanes'] == placement(plan()), 'unbound device source')
    for arch, panel in plan()['panels'].items():
        expected = {'libraries': panel['libraries'], 'images': panel['images']}
        require(sha(encode(expected)) == build['artifacts'][arch], 'compiled image mismatch')
    if freeze:
        previous = canonical(verified(OUT / 'devices-v2.json', ADJUSTED))
        require(encode(build | dict(sources=previous['sources'])) == encode(previous)
                and build['sources']['tools/splitx/probe.cpp'] == previous['sources']['tools/splitx/probe.cpp'],
                'different gate and timed images')
    return build, envelope(stage, build, pin, freeze, gate, stamp)


def idle(lane, sample):
    if lane == 'local':
        require(encode(sample) == encode(dict(check='smi+dxg+workloads', fallback=True, smi_rc=0)), 'local idle')
    else:
        require(set(sample) == {'model', 'sclk', 'mclk', 'check'} and sample['check'] == 'smi+kfd'
                and sample['model'] in ('0x74a9', '0x74a1') and all(
                    re.fullmatch(r'[1-9]\d*Mhz', sample[key], re.ASCII) for key in ('sclk', 'mclk')),
                'remote idle or clocks')


def attempt_list(frame, bound, folder):
    attempts = []
    for lane in set(ARCH).intersection(item['lane'] for item in bound.values()):
        directory = DATA / 'runs' / folder / lane
        require(directory.is_dir() and not directory.is_symlink(), 'missing acquisition directory')
        files = set()
        for row in frame['rows']:
            case = row['id']
            if case in bound and bound[case]['lane'] == lane:
                attempts.extend(records(directory, bound[case]))
                files.update(directory.glob(f'{case}.*'))
        require(files == set(directory.iterdir()), 'unexpected case file')
    return sorted(attempts, key=lambda item: (item['begin']['id'], item['begin']['attempt']))


def process(frame, stage_pin, until, attempted=None, freeze=None, gate=None, authority=None, authorized_at=0,
            track='L', unavailable=False):
    initial = stage_pin == FIRST
    build, permit = inputs(stage_pin, freeze, gate, authority['authorization'] if authority else None)
    if gate:
        require(encode(permit) == encode(authority), 'unpublished permit')
    if initial:
        allowed = {row['id'] for row in frame['rows'] if row['arch'] == 'gfx942'} | {'gfx1201-144220c58593'}
    elif gate:
        allowed = timing_cases(frame, gate, freeze, track)
    else:
        allowed = remaining(frame) - pending(frame) if track == 'L' else pending(frame)
        if unavailable:
            require(track == 'P' and until > timestamp(DEADLINE), 'premature scheduler fallback')
            allowed = set()
    start = published(stage_pin, ADJUSTED if gate else PANEL if initial else AMENDMENT)
    bound = {}
    for row in frame['rows']:
        case = row['id']
        if case not in allowed:
            continue
        lane = build['lanes'][case]
        captures = gate['passed'][case]['packets'] if gate else None
        args = command(frame, row, captures, initial=initial)
        bound[case] = binding(permit, build, lane, row, args)
    require(set(bound) == allowed, 'case list')
    if attempted is None:
        attempted = attempt_list(frame, bound, 'measure' if gate else 'adjusted')
    if not initial and not gate and track == 'L':
        require(sha(encode(sorted(sha(encode(item)) for item in attempted))) == EARLY, 'changed L gate receipts')
    if not gate and track == 'P' and not unavailable:
        require(attempted and min(timestamp(item['begin']['started_utc']) for item in attempted) <= timestamp(DEADLINE),
                'late tranche must not enter the primary')
    grouped = defaultdict(list)
    for entry in attempted:
        grouped[entry['begin']['id']].append(entry)
    require(grouped.keys() == allowed, 'missing or unregistered attempt')
    passed, refused, last, wall = {}, {}, {}, {}
    for row in frame['rows']:
        case = row['id']
        if case not in bound:
            continue
        lane = bound[case]['lane']
        entries = grouped[case]
        for number, entry in enumerate(entries):
            previous = last.get(lane, start)
            last[lane] = validate_pair(entry, bound[case], number, previous)
            if gate:
                wall[lane] = validate_clock(entry['end']['clock_brackets'], entry['begin'], last[lane],
                                            wall.get(lane, authorized_at), until)
            require(last[lane] < until, 'attempt beyond publication')
            end = entry['end']
            require((end['state'] == 'busy') == (number + 1 < len(entries)), 'unexpected retry or unfinished case')
        require(entry['stderr'] in (('', WARNING) if lane == 'local' else ('',)), 'unexpected stderr')
        if end['state'] in ('interrupted', 'interfered', 'preflight-failed'):
            refused[case] = end['state']
            continue
        idle(lane, end['before'])
        idle(lane, end['after'])
        require(end['before'].get('model') == end['after'].get('model'), 'device changed')
        result = verify(frame, row, end, gate['passed'][case] if gate else None)
        if 'reason' in result:
            refused[case] = result['reason']
        else:
            passed[case] = result | dict(lane=lane, receipt_sha256=sha(encode(entry)), warning=bool(entry['stderr']))
    return dict(permit=permit, attempts=attempted, passed=passed, refused=refused)


def initial_gate(frame):
    raw = verified(OUT / 'initial.json', AMENDMENT)
    require(sha(raw) == INITIAL and sha(verified(OUT / 'plan.json', PANEL)) == PLAN, 'initial gate changed')
    return process(frame, FIRST, published(AMENDMENT, FIRST) + 1, canonical(raw)['attempts'])


def assemble(stage, at=None, permit_pin=None, write=False, *, track='L', prior=None, unavailable=False):
    frame = plan()
    path = folder(track)
    target = path / (stage + '.json')
    attempted = None
    if at:
        require(not write, 'immutable evidence')
        document = canonical(verified(target, at))
        attempted = document['attempts']
        prior = document.get('prior')
        unavailable = document.get('unavailable', False)
    require(not (prior or unavailable) or (track == 'P' and stage == 'gate'), 'wrong tranche')
    pin, freeze, gate = ADJUSTED, None, None
    authority, authorized_at = None, 0
    if stage == 'measure':
        require(permit_pin, 'need permit pin')
        authority = canonical(verified(path / 'permit.json', permit_pin))
        pin = authority['code_pin']
        freeze = canonical(verified(path / 'freeze.json', pin))
        gate = assemble('gate', freeze['gate_pin'], track=track)
        require(freeze['gate_sha256'] == sha(encode(gate)) and freeze['plan_sha256'] == PLAN,
                'freeze not bound to capture')
        stamp = authority['authorization']
        authorized_at = published(permit_pin, pin)
        require(published(pin, freeze['gate_pin']) <= approval_time(stamp['issued_utc'])
                < timestamp(stamp['created_utc']) < authorized_at + 1, 'approval chronology')
    else:
        require(stage == 'gate' and not permit_pin, 'unexpected stage or permit')
    until = published(at, permit_pin or prior or pin) + 1 if at else time.time()
    result = process(frame, pin, until, attempted, freeze, gate, authority, authorized_at, track, unavailable)
    if stage == 'measure':
        result['permit_pin'] = permit_pin
    if stage == 'gate':
        if track == 'L':
            original = initial_gate(frame)
            result['pending'] = sorted(pending(frame))
        else:
            published(prior, ADJUSTED)
            previous = canonical(verified(OUT / 'freeze.json', prior))
            original = assemble('gate', previous['gate_pin'])
            require(previous['track'] == 'L' and sha(encode(original)) == previous['gate_sha256']
                    and previous['deadline_utc'] == DEADLINE and previous['pending'] == sorted(pending(frame)),
                    'unbound first tranche')
            result.update(prior=prior, pending=[], unavailable=unavailable)
            if unavailable:
                result['refused'].update(dict.fromkeys(pending(frame), 'not-acquired-scheduler-resources'))
        result['initial_sha256'] = INITIAL
        result['workspace_approval'] = dict(request=AMENDMENT, approved=ADJUSTED)
        require(original['passed'].keys().isdisjoint(result['passed']), 'second successful gate')
        result['passed'].update(original['passed'])
        for case, reason in original['refused'].items():
            if reason != 'pre-dispatch-workspace':
                result['refused'][case] = reason
        final = result['passed'].keys() | result['refused'].keys()
        require(result['passed'].keys().isdisjoint(result['refused']) and final.isdisjoint(result['pending']) and
                final | set(result['pending']) == {row['id'] for row in frame['rows']},
                'missing registered row')
    result.update(schema='polymorphic-tensile/splitx-acquisition/1', track=track, stage=stage)
    if not at:
        path.mkdir(exist_ok=True)
        publish(target, encode(result), write)
    else:
        require(verified(target, at) == encode(result), 'changed decisions or evidence')
    print(stage, Counter(item['lane'] for item in result['passed'].values()), Counter(result['refused'].values()))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('gate', 'measure'))
    parser.add_argument('--track', choices=TARGET, default='L')
    parser.add_argument('--prior', help='published L freeze for P gate only')
    parser.add_argument('--unavailable', action='store_true', help='only if the queued step has not started by deadline')
    parser.add_argument('--permit')
    parser.add_argument('--at')
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    assemble(options.stage, options.at, options.permit, options.write, track=options.track, prior=options.prior,
             unavailable=options.unavailable)

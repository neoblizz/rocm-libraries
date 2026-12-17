#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.audit gate|measure [--freeze PIN] [--write|--at PIN]."""

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import re
import time

from graph_origami.evidence import encode, git, publish, require, sha, verified
from splitx.collect import records
from splitx.protocol import (AMENDMENT, ARCH, DATA, FIRST, INITIAL, OUT, PANEL, PLAN, SOURCE, WARNING,
                             binding, canonical, command, envelope, placement, plan, remaining, validate_pair)
from splitx.register import blob
from splitx.trace import verify


ADJUSTED = 'a8dad317c11d02f6d0adc9318b8a3a861aed396e'


@lru_cache(maxsize=None)
def published(pin, predecessor):
    require(isinstance(pin, str) and re.fullmatch('[0-9a-f]{40}', pin) and git('merge-base', pin, predecessor) == predecessor
            and git('merge-base', pin, 'HEAD') == pin and git('merge-base', pin, 'origin/pt/codex-splitx') == pin,
            'unpublished, unordered or unrelated evidence')
    return int(git('show', '-s', '--format=%ct', pin))


def inputs(pin, freeze=None, gate=None):
    stage = 'measure' if freeze else 'gate'
    build_file = 'devices.json' if pin == FIRST else 'devices-v2.json'
    build = canonical(verified(OUT / build_file, FIRST if pin == FIRST else ADJUSTED))
    require(build['sources'] == {name: sha(blob(pin, name)) for name in SOURCE}
            and build['plan_sha256'] == PLAN and build['lanes'] == placement(plan()), 'unbound device source')
    for arch, panel in plan()['panels'].items():
        expected = {'libraries': panel['libraries'], 'images': panel['images']}
        require(sha(encode(expected)) == build['artifacts'][arch], 'compiled image mismatch')
    return build, envelope(stage, build, pin, freeze, gate)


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


def process(frame, stage_pin, until, attempted=None, freeze=None, gate=None):
    initial = stage_pin == FIRST
    build, permit = inputs(stage_pin, freeze, gate)
    stage = permit['stage']
    if initial:
        allowed = {row['id'] for row in frame['rows'] if row['arch'] == 'gfx942'} | {'gfx1201-144220c58593'}
    elif gate:
        allowed = set(freeze['forecasts'])
        require(allowed == set(gate['passed']), 'partial or substituted forecast set')
    else:
        allowed = remaining(frame)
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
    grouped = defaultdict(list)
    for entry in attempted:
        grouped[entry['begin']['id']].append(entry)
    require(grouped.keys() == allowed, 'missing or unregistered attempt')
    passed, refused, last = {}, {}, {}
    for row in frame['rows']:
        case = row['id']
        if case not in bound:
            continue
        lane = bound[case]['lane']
        entries = grouped[case]
        for number, entry in enumerate(entries):
            previous = last.get(lane, start)
            last[lane] = validate_pair(entry, bound[case], number, previous)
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


def assemble(stage, at=None, freeze_pin=None, write=False):
    frame = plan()
    pin, freeze, gate = ADJUSTED, None, None
    if stage == 'measure':
        require(freeze_pin, 'need freeze pin')
        pin = freeze_pin
        freeze = canonical(verified(OUT / 'freeze.json', pin))
        gate = assemble('gate', freeze['gate_pin'])
        require(freeze['gate_sha256'] == sha(encode(gate)) and freeze['plan_sha256'] == PLAN,
                'freeze not bound to capture')
        published(pin, freeze['gate_pin'])
    target = OUT / (stage + '.json')
    attempted = None
    if at:
        require(not write, 'immutable evidence')
        attempted = canonical(verified(target, at))['attempts']
    until = published(at, pin) + 1 if at else time.time()
    result = process(frame, pin, until, attempted, freeze, gate)
    if stage == 'gate':
        original = initial_gate(frame)
        result['initial_sha256'] = INITIAL
        result['workspace_approval'] = dict(request=AMENDMENT, approved=ADJUSTED)
        require(original['passed'].keys().isdisjoint(result['passed']), 'second successful gate')
        result['passed'].update(original['passed'])
        for case, reason in original['refused'].items():
            if reason != 'pre-dispatch-workspace':
                result['refused'][case] = reason
        require(result['passed'].keys().isdisjoint(result['refused']) and
                set(result['passed']) | set(result['refused']) == {row['id'] for row in frame['rows']},
                'missing registered row')
    result.update(schema='polymorphic-tensile/splitx-acquisition/1', stage=stage)
    if not at:
        publish(target, encode(result), write)
    else:
        require(verified(target, at) == encode(result), 'changed decisions or evidence')
    print(stage, Counter(item['lane'] for item in result['passed'].values()), Counter(result['refused'].values()))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('gate', 'measure'))
    parser.add_argument('--freeze')
    parser.add_argument('--at')
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    assemble(options.stage, options.at, options.freeze, options.write)

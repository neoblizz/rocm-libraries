#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m underfill.audit {seal,decode} STAGE ARCH [--write]. CPU only."""

import argparse
from collections import Counter
import math

from graph_origami.evidence import ROOT, encode, git, publish, require, sha, verified
from splitcost.collect import receipts
from splitcost.protocol import validate_pair
from splitx.protocol import read, timestamp
from underfill.prepare import approval_order, blob, published
from underfill.protocol import (ARCH, DATA, GATES, PLAN, REGISTRATION, STAGES, bound, locked_plan, path, selection,
                                validate_permit)
from underfill.trace import verify


def introduction(file, after=REGISTRATION):
    name = file.relative_to(ROOT).as_posix()
    pin, = git('log', '--format=%H', '--diff-filter=A', f'{after}..HEAD', '--', 'polymorphic-tensile/' + name).split()
    stamp = published(pin, after)
    verified(file, pin)
    return pin, stamp


def authorization(stage, arch):
    file = path(stage, arch)
    permit = read(file)
    validate_permit(permit, stage, arch, archive=True)
    approval_order(permit)
    pin, after = introduction(file, permit['code_pin'])
    require(timestamp(permit['created_utc']) < after + 1, 'permit after publication')
    for name, digest in permit['sources'].items():
        require(sha(blob(permit['code_pin'], name)) == digest, 'unbound source: ' + name)
    for name, digest in permit['inputs'].items():
        require(sha(verified(name, permit['code_pin'])) == digest, 'unbound input: ' + name)
    return permit, pin, after


def batches(frame, permit, attempts, after, until):
    stage, arch = permit['stage'], permit['arch']
    position, previous = 0, None
    for case, rows, args, gates in selection(frame, stage, arch):
        expected = bound(permit, case, args)
        ordinal = 0
        while True:
            require(position < len(attempts), 'missing batch ' + case)
            entry = attempts[position]
            previous = validate_pair(entry, expected, ordinal, previous, until)
            opening = entry['end']['clock_brackets'][0]['workstation_start']
            require(timestamp(opening) > after, 'launch before published permit')
            position += 1
            ordinal += 1
            if entry['end']['state'] != 'busy':
                break
        yield case, rows, gates, entry
    require(position == len(attempts), 'unexpected extra attempt')


def seal(stage, arch, write):
    frame = locked_plan()
    permit, pin, after = authorization(stage, arch)
    lane, = (key for key, value in ARCH.items() if value == arch)
    folder = DATA / 'runs' / stage / lane
    require(folder.is_dir() and not folder.is_symlink(), 'wrong lane directory')
    roster = list(selection(frame, stage, arch))
    require({file.name.split('.')[0] for file in folder.iterdir()} == {item[0] for item in roster},
            'foreign or incomplete attempt set')
    attempts = []
    for case, _, args, _ in roster:
        attempts.extend(receipts(folder, bound(permit, case, args)))
    require(len(list(batches(frame, permit, attempts, after, math.inf))) == len(roster), 'incomplete run')
    document = dict(stage=stage, arch=arch, permit_pin=pin, permit_sha256=sha(encode(permit)), attempts=attempts)
    publish(path(stage, arch, 'raw'), encode(document), write)
    print(Counter(item['end']['state'] for item in attempts))


def replay(frame, permit, raw, after, until):
    stage, arch = permit['stage'], permit['arch']
    passed, refused = {}, {}
    for case, rows, gates, entry in batches(frame, permit, raw['attempts'], after, until):
        end = entry['end']
        if end['state'] == 'interfered':
            refused[case] = 'post-dispatch-interference'
            continue
        result = verify(frame, rows, end, gates)
        if stage not in GATES:
            elapsed = timestamp(end['ended_utc']) - timestamp(end['launched_utc'])
            event = math.fsum(value for block in result['blocks'] for pair in block for value in pair)
            require(elapsed >= max(event, math.fsum(result['host_slots'])) * result['hot'] * 1.e-6,
                    'durations exceed attempt')
        passed[case] = result
    require(passed and passed.keys().isdisjoint(refused), 'no valid exposure')
    return dict(stage=stage, arch=arch, plan_sha256=PLAN, passed=passed, refused=refused,
                permit_pin=raw['permit_pin'], raw_sha256=sha(encode(raw)))


def decode(stage, arch, write=False):
    permit, pin, after = authorization(stage, arch)
    file = path(stage, arch, 'raw')
    raw_pin, until = introduction(file, pin)
    raw = read(file)
    require(type(raw['attempts']) is list and raw == dict(stage=stage, arch=arch, permit_pin=pin,
            permit_sha256=sha(encode(permit)), attempts=raw['attempts']), 'wrong raw header')
    summary = replay(locked_plan(), permit, raw, after, until + 1) | dict(raw_pin=raw_pin)
    publish(path(stage, arch, 'summary'), encode(summary), write)
    print(stage, arch, len(summary['passed']), 'passed batches;', len(summary['refused']), 'refused')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('seal', 'decode'))
    parser.add_argument('stage', choices=STAGES)
    parser.add_argument('arch', choices=ARCH.values())
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    (seal if args.action == 'seal' else decode)(args.stage, args.arch, args.write)

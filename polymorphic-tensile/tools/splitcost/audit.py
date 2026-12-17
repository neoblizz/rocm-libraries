#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.audit STAGE PERMIT_COMMIT [--write | --at RAW_COMMIT]."""

import argparse
from collections import Counter
import math

from graph_origami.evidence import encode, git, publish, require, sha, verified
from splitcost.collect import receipts
from splitcost.prepare import published
from splitcost.protocol import (ARCH, ARCHIVED, DATA, OUT, PLAN, STAGES, approval_time, bound, gates, permit_path,
                                read, selection, stage_frame, timestamp, validate_pair, validate_permit)
from splitcost.screen import blob
from splitcost.trace import verify


def archive(frame, stage, permits):
    root = DATA / 'runs' / stage
    lanes = {lane for lane in ARCH if list(selection(frame, stage, lane))}
    folders = {path.name for path in root.iterdir()}
    if stage == 'test-gate':
        require(not list((root / 'scheduled').iterdir()), 'unexpected scheduled attempt')
        folders.remove('scheduled')
    require(folders == lanes, 'extra/missing lane')
    result = []
    for lane in ARCH:
        if lane not in lanes:
            continue
        batch = list(selection(frame, stage, lane))
        folder = root / lane
        ids = {row['id'] for row, _ in batch}
        require({item.name.split('.')[0] for item in folder.iterdir()} == ids, 'wrong or incomplete run directory')
        for row, args in batch:
            result.extend(receipts(folder, bound(permits[ARCH[lane]], frame, row, args)))
    return result


def replay(frame, stage, permits, attempts, after, until):
    role = {'s1-gate': 'probe', 'moved-gate': 'test'}.get(stage, stage.split('-')[0])
    prior = gates(role) if stage == role else None
    passed, refused = {}, {}
    position = 0
    for lane in ARCH:
        previous = None
        for row, args in selection(frame, stage, lane):
            case = row['id']
            ordinal = 0
            expected = bound(permits[ARCH[lane]], frame, row, args)
            while True:
                require(position < len(attempts), 'missing attempt ' + case)
                item = attempts[position]
                previous = validate_pair(item, expected, ordinal, previous, until)
                end = item['end']
                require(timestamp(end['clock_brackets'][0]['workstation_start']) > after[ARCH[lane]],
                        'attempt not after permit commit')
                position += 1
                ordinal += 1
                if end['state'] != 'busy':
                    break
            if end['state'] == 'interfered':
                refused[case] = 'post-dispatch-interference'
                continue
            record = verify(frame, row, end, prior['passed'][case] if prior else None)
            if 'refused' in record:
                require(prior is None, 'support changed after admission')
                refused[case] = record
                continue
            if prior:
                elapsed = timestamp(end['ended_utc']) - timestamp(end['launched_utc'])
                event = math.fsum(value for block in record['blocks'] for pair in block for value in pair)
                require(elapsed >= max(event, math.fsum(record['host_slots'])) * frame['hot'] * 1.e-6,
                        'durations exceed recorded attempt')
            passed[case] = record | dict(attempt_sha256=sha(encode(item)))
    require(position == len(attempts) and passed, 'extra attempts or no complete cases')
    return dict(role=role, stage=stage, plan_sha256=PLAN,
                permit_sha256={arch: sha(encode(value)) for arch, value in permits.items()},
                attempts_sha256=sha(encode(attempts)), passed=passed, refused=refused)


def authorization(stage, arch, permit_pin):
    permit_file = permit_path(stage, arch)
    permit = read(permit_file)
    validate_permit(permit, stage, arch)
    after = published(permit_pin, permit['code_pin'])
    require(timestamp(permit['created_utc']) < after + 1, 'late permit')
    verified(permit_file, permit_pin)
    for item in permit['approvals']:
        require(published(item['pin']) <= approval_time(item['issued_utc']) and
                git('merge-base', item['pin'], permit['code_pin']) == item['pin'], 'unpublished decision')
    for name, digest in permit['sources'].items():
        source = blob(permit['code_pin'], name) if stage in ARCHIVED else verified(name, permit['code_pin'])
        require(sha(source) == digest, 'source drift')
    for name, digest in permit['inputs'].items():
        require(sha(verified(OUT / name, permit['code_pin'])) == digest, 'input drift')
    return permit, after


def audit(stage, permit_pin, write=False, at=None):
    require(not (write and at), 'choose replay or new archive')
    frame = stage_frame(stage)
    pins = permit_pin.split(',')
    require(1 <= len(pins) <= 2, 'one common permit commit or one per arch (local first)')
    permits, after = {}, {}
    for arch, pin in zip(('gfx1201', 'gfx942'), (pins[0], pins[-1]), strict=True):
        if stage == 'moved-gate' and arch == 'gfx1201':
            require(len(pins) == 1, 'only one fallback permit')
            continue
        permits[arch], after[arch] = authorization(stage, arch, pin)
    document = OUT / (stage + '.json')
    raw = OUT / (stage + '-raw.json')
    if at:
        until = published(at, pins[-1]) + 1
        verified(document, at)
        verified(raw, at)
        attempts = read(raw)
    else:
        until = float('inf')
        attempts = archive(frame, stage, permits)
    summary = replay(frame, stage, permits, attempts, after, until) | dict(permit_pin=permit_pin)
    publish(raw, encode(attempts), write)
    publish(document, encode(summary), write)
    print(stage, len(summary['passed']), 'passed,', len(summary['refused']), 'refused;',
          Counter(item['end']['state'] for item in attempts))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=STAGES)
    parser.add_argument('permit_pin')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--at')
    args = parser.parse_args()
    audit(args.stage, args.permit_pin, args.write, args.at)

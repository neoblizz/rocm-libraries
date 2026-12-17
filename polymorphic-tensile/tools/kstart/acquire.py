#!/usr/bin/env python3
"""Usage: python3 -B -m kstart.acquire STAGE PIN run LANE HOST [N] | publish | check RAW_SHA."""

from functools import lru_cache
import json
import re
import subprocess
import sys

from graph_origami.evidence import git, verified
from guard import check, encode, read, sha, stamp, utc, write
from kstart.frame import parse_frame
from kstart.registry import BASE, DATA
from kstart.worker import (ACCESS, DESIGN, DRIVER, LANES, ROOT, STORE, authorize, bound, compact,
                           issued, permits, schedule)


STEERING = ROOT / 'sessions/codex-kstart/ORCHESTRATOR.md'


@lru_cache(maxsize=None)
def revision_time(pin):
    check(re.fullmatch('[0-9a-f]{40}', pin) and git('rev-parse', pin + '^{commit}') == pin, 'full SHA required')
    git('merge-base', '--is-ancestor', BASE, pin)
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-kstart')
    return int(git('log', '-1', '--format=%ct', pin))


def setup(stage, pin):
    check(stage in ACCESS, 'stage')
    revision_time(pin)
    path = STORE / ('probe.json' if stage == 'probe' else 'panel.json')
    plan = read(path)
    verified(path, pin)
    if stage == 'probe':
        verified(path, DESIGN)
    for name, digest in plan['sources'].items():
        check(sha(verified(name, pin)) == digest, 'source drift ' + name)
    sources = {name: sha(verified(name, pin)) for name in DRIVER}
    freeze = None
    if stage == 'measure':
        freeze = read(STORE / 'forecast.json')
        verified(STORE / 'forecast.json', pin)
        verified(path, freeze['panel'])
        check(sha(verified(STORE / 'gate-raw.json', pin)) == freeze['gate_sha256'], 'unbound gate')
    previous = BASE
    for revision in permits(stage, pin, plan, freeze).values():
        revision_time(revision)
        git('merge-base', '--is-ancestor', previous, revision)
        previous = revision
    return plan, freeze, sources, schedule(stage, plan, freeze)


def clock(sample):
    check(set(sample) == {'left', 'device', 'right'}, 'clock fields')
    left, device, right = (stamp(sample[field]) for field in ('left', 'device', 'right'))
    check(0 < right - left < 15 and abs(device - left) < 300, 'clock window')
    return left, device, right


def validate(record, expected, previous):
    check(set(record) == {'begin', 'end', 'closing', 'stdout'}, 'receipt fields')
    begin, end = record['begin'], record['end']
    check(set(begin) == {'opening', 'started', 'pins'} and encode(begin['pins']) == encode(expected)
          and sha(encode(begin)) == end['begin_sha256'], 'invalid start receipt')
    check(set(end) == {'ended', 'launched', 'status', 'outcome', 'before', 'after', 'stdout_sha256',
                       'stderr_sha256', 'begin_sha256'}, 'invalid end receipt')
    left, first, sent = clock(begin['opening'])
    received, last, right = clock(record['closing'])
    start, finish = stamp(begin['started']), stamp(end['ended'])
    approval = expected['approval']
    check(previous < stamp(approval['checked']) < left < sent < received < right and first < start < finish < last,
          'nonmonotonic clocks')
    for permit in approval['permits'].values():
        check(revision_time(permit['line'].split()[-1]) <= issued(permit['issued']) < first,
              'permit outside acquisition window')
    raw = record['stdout']
    check(sha(raw.encode('ascii')) == end['stdout_sha256'] and re.fullmatch('[0-9a-f]{64}', end['stderr_sha256']),
          'invalid output hashes')
    if end['outcome'] == 'busy':
        check(all(end[key] is None for key in ('status', 'launched', 'before', 'after'))
              and raw == '' and end['stderr_sha256'] == sha(b''), 'invalid busy refusal')
        return right, dict(refusal='prelaunch_busy')
    check(start < stamp(end['launched']) < finish and isinstance(end['status'], int)
          and not isinstance(end['status'], bool), 'not a launch')
    for key in ('before', 'after'):
        sample = end[key]
        check(set(sample) == {'model', 'sclk', 'mclk'} and sample['model'] in ('0x74a1', '0x74a9')
              and sample['model'] == end['before']['model'] and all(re.fullmatch(r'\([0-9]+Mhz\)', sample[name])
                  for name in ('sclk', 'mclk')), 'device or clock evidence')
    if end['outcome'] == 'rejected':
        check(end['status'] == 1 and 'SLOT' not in raw and re.search(r'(?m)^REJECT [^\n]+\n\Z', raw),
              'unrecognized launch failure')
        return right, dict(refusal=raw.splitlines()[-1])
    check(end['outcome'] == 'complete' and end['status'] == 0 and end['stderr_sha256'] == sha(b''),
          'interrupted or invalid execution')
    data = parse_frame(raw, expected['command'][1:-1], expected['stage'], expected['prior'])
    return right, dict(refusal=None, **data)


def send(process, line):
    process.stdin.write(line)
    process.stdin.flush()


def exchange(process, target, request):
    target.mkdir()
    write(target / 'request.json', request)
    send(process, compact(request))
    samples = []
    for side in ('opening', 'closing'):
        check(process.stdout.readline() == 'CLOCK\n', 'missing clock handshake')
        left = utc()
        send(process, left + '\n')
        reply = process.stdout.readline().strip().split()
        right = utc()
        check(len(reply) == 2 and reply[0] == 'SAMPLE', 'unexpected clock response')
        sample = dict(left=left, device=reply[1], right=right)
        clock(sample)
        write(target / (side + '.json'), sample)
        send(process, right + '\n')
        samples.append(sample)
    raw = process.stdout.readline()
    record = json.loads(raw)
    write(target / 'record.json', record)
    check(compact(record) == raw and [record['begin']['opening'], record['closing']] == samples,
          'clock transcript mismatch')
    return record


def transport(host, lane, stage):
    check(lane in LANES and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', host), 'lane/transport')
    scheduler = '' if lane == 'bare' else 'srun -p mi300x --gres=gpu:1 -c 2 -t 00:05:00 -N 1 -n 1 '
    command = ('cd ~/pt-data/codex-kstart && export PYTHONPATH=tools:tools/demand && ' + scheduler +
               'bash orchestration/gpu-lock.sh -w 30 python3 -u -B -m kstart.worker ' + stage + ' ' + lane)
    return ['ssh', '-o', 'BatchMode=yes', host, command]


def run(stage, pin, lane, host, limit='999'):
    plan, freeze, sources, cases = setup(stage, pin)
    folder = DATA / stage
    folder.mkdir(exist_ok=True)
    pending = [key for key, (row, _) in cases.items() if row['lane'] == lane and not (folder / key).exists()]
    check(pending and int(limit) > 0, 'empty or repeated run')
    lines = STEERING.read_text().splitlines()
    approvals = authorize(permits(stage, pin, plan, freeze), lines, utc())
    for approval in approvals['permits'].values():
        check(revision_time(approval['line'].split()[-1]) <= issued(approval['issued']), 'premature approval')
    previous = revision_time(pin)
    with subprocess.Popen(transport(host, lane, stage), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, bufsize=1) as process:
        ready = process.stdout.readline().strip().split()
        check(len(ready) == 2 and ready[0] == 'READY'
              and stamp(ready[1]) > issued(approvals['permits'][ACCESS[stage]]['issued']),
              'no locked worker after approval UTC')
        for key in pending[:int(limit)]:
            row, prior = cases[key]
            approval = authorize(permits(stage, pin, plan, freeze), STEERING.read_text().splitlines(), utc())
            check(approval['permits'] == approvals['permits'], 'permit changed')
            expected = bound(stage, pin, plan, freeze, row, prior, approval, sources)
            record = exchange(process, folder / key, expected)
            previous, data = validate(record, expected, previous)
            check(data['refusal'] or data['packets'] == row['packets'], 'noncanonical packet')
            print(stage, key, data['refusal'] or 'complete', flush=True)
            if data['refusal']:
                break
        process.stdin.close()
        check(not process.stdout.read() and process.wait() == 0, 'unaccounted remote response')


def capture(stage, pin):
    folder = DATA / stage
    *_, cases = setup(stage, pin)
    check({path.name for path in folder.iterdir()} == cases.keys(), 'missing or extra attempts')
    records = []
    for key in cases:
        path = folder / key
        check(path.is_dir() and not path.is_symlink() and all(
            item.is_file() and not item.is_symlink() and item.stat().st_nlink == 1 for item in path.iterdir())
            and {item.name for item in path.iterdir()} == {'request.json', 'opening.json', 'closing.json', 'record.json'},
            'incomplete or linked capture')
        item = read(path / 'record.json')
        check(encode(item['begin']['pins']) == encode(read(path / 'request.json'))
              and item['begin']['opening'] == read(path / 'opening.json')
              and item['closing'] == read(path / 'closing.json'), 'unbound clock or approval')
        records.append(item)
    write(STORE / (stage + '-raw.json'), dict(registration=pin, attempts=records))


def checked(stage, pin, publication):
    plan, freeze, sources, cases = setup(stage, pin)
    path = STORE / (stage + '-raw.json')
    records = read(path)
    check(set(records) == {'registration', 'attempts'} and records['registration'] == pin, 'wrong acquisition')
    if publication:
        verified(path, publication)
        git('merge-base', '--is-ancestor', pin, publication)
    previous = dict.fromkeys(LANES, revision_time(pin))
    result, permits_seen = {}, set()
    for (key, (row, prior)), item in zip(cases.items(), records['attempts'], strict=True):
        approval = item['begin']['pins']['approval']
        permits_seen.add(sha(encode(approval['permits'])))
        expected = bound(stage, pin, plan, freeze, row, prior, approval, sources)
        lane = row['lane']
        previous[lane], data = validate(item, expected, previous[lane])
        check(data['refusal'] or data['packets'] == row['packets'], 'unregistered packet')
        result[key] = data
    check(len(permits_seen) == 1 and (not publication or max(previous.values()) < revision_time(publication) + 1),
          'mismatched permits or publication time')
    return result


if __name__ == '__main__':
    stage, pin, action, *args = sys.argv[1:]
    if action == 'run':
        run(stage, pin, *args)
    else:
        check((action == 'publish' and not args) or (action == 'check' and len(args) == 1), __doc__)
        if action == 'publish':
            capture(stage, pin)
        frames = checked(stage, pin, args[0] if args else None)
        print(sum(not row['refusal'] for row in frames.values()), 'complete of', len(frames))

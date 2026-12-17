#!/usr/bin/env python3
"""Usage: detaxis.acquire STEP DRIVER stage HOST | run HOST N (detached); publish | check RAW_SHA."""

from functools import lru_cache
import os
import re
import subprocess
import sys
import tarfile

from detaxis import worker
from detaxis.cpu import check_packets, report
from detaxis.frame import decode, match_gate
from detaxis.registry import BASE, DATA, OUT, blob, library
from graph_origami.evidence import ROOT, git, verified
from guard import check, digest, encode, read, sha, stamp, utc, write
from kstart.acquire import clock, exchange
from kstart.worker import authorize, issued


STEERING = ROOT / 'sessions/codex-detaxis/ORCHESTRATOR.md'
BRANCH = 'origin/pt/codex-detaxis'


@lru_cache(maxsize=None)
def revision(pin):
    check(re.fullmatch('[0-9a-f]{40}', pin) and git('rev-parse', pin + '^{commit}') == pin, 'full SHA required')
    git('merge-base', '--is-ancestor', BASE, pin)
    git('merge-base', '--is-ancestor', pin, BRANCH)
    return int(git('log', '-1', '--format=%ct', pin))


def setup(stage, pin, *, replay=False):
    revision(pin)
    plan, target, permits, cases = worker.inputs(stage)
    for grant in permits.values():
        revision(grant)
        git('merge-base', '--is-ancestor', grant, pin)
    for path in worker.design(stage):
        verified(path, permits['panel'])
    prior = None
    if stage == 'time':
        from detaxis.forecast import approved_gates
        prior = approved_gates(plan, permits)
    check_packets(plan)
    check(encode(report(plan, False)) == (OUT / f"cpu-{plan['cohort']}.json").read_bytes(), 'wrong target')
    archived = {'tools/detaxis/acquire.py', 'tools/detaxis/frame.py'} if replay and stage != 'time' else set()
    sources = {name: sha(blob(pin, name) if name in archived else verified(name, pin)) for name in worker.files(stage)}
    return plan, target, permits, cases, sources, prior


def permit(permits):
    check(not STEERING.with_name('STOP').exists(), 'steering stopped')
    receipt = authorize(permits, STEERING.read_text().splitlines(), utc())
    for label, pin in permits.items():
        check(revision(pin) <= issued(receipt['permits'][label]['issued']), 'premature approval')
    return receipt


def ssh(host, command):
    check(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]*', host) and os.environ.get('PT_DETACHED') == '1'
          and not any(os.isatty(fd) for fd in (0, 1, 2)), 'use detached transport')
    return ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, command]


def stage_files(stage, pin, host):
    plan, target, permits, cases, sources, _ = setup(stage, pin)
    archive = DATA / f'{stage}-{pin}.tar'
    if not archive.exists():
        with tarfile.open(archive, 'x') as output:
            for name in sources:
                output.add(ROOT / name, arcname=name)
            for kind, release in plan['release'].items():
                for name, expected in release['images'].items():
                    path = library(kind) / name
                    check(digest(path) == expected, 'device image drift')
                    output.add(path, arcname=f'inputs/{kind}/{name}')
    command = (f'set -eu; date -u +%FT%T.%NZ; cd ~/pt-data/codex-detaxis; mkdir -p work; mkdir work/{stage}; '
               f'cd work/{stage}; tar -xmf -; cp ../../host/frame ../../host/frame.cpp .; '
               f'PYTHONPATH=tools:tools/demand python3 -B -m detaxis.worker {stage} verify; date -u +%FT%T.%NZ')
    with archive.open('rb') as stream:
        subprocess.run(ssh(host, command), stdin=stream, check=True)


def envelope(record, expected, previous):
    check(set(record) == {'begin', 'end', 'closing', 'stdout', 'pmc'} and record['pmc'] is None, 'receipt fields')
    begin, end = record['begin'], record['end']
    check(set(begin) == {'opening', 'started', 'pins'} and encode(begin['pins']) == encode(expected)
          and sha(encode(begin)) == end['begin_sha256'], 'invalid request receipt')
    check(set(end) == {'ended', 'launched', 'status', 'outcome', 'before', 'after', 'stdout_sha256',
                       'stderr_sha256', 'begin_sha256', 'pmc_sha256'} and end['pmc_sha256'] is None, 'end receipt')
    left, first, sent = clock(begin['opening'])
    received, last, right = clock(record['closing'])
    start, finish = stamp(begin['started']), stamp(end['ended'])
    approval = expected['approval']
    checked = stamp(approval['checked'])
    check(previous < checked < left < sent < received < right and first < start < finish < last,
          'nonmonotonic clocks')
    for grant in approval['permits'].values():
        check(revision(grant['line'].split()[-1]) <= issued(grant['issued']) < checked, 'approval order')
    raw = record['stdout']
    check(sha(raw.encode('ascii')) == end['stdout_sha256'] and end['stderr_sha256'] == sha(b''), 'output hashes')
    if end['outcome'] == 'busy':
        check(not raw and all(end[key] is None for key in ('launched', 'status', 'before', 'after')), 'busy receipt')
        return right, 'prelaunch_busy'
    check(start < stamp(end['launched']) < finish and type(end['status']) is int, 'not launched')
    for side in ('before', 'after'):
        sample = end[side]
        check(set(sample) == {'model', 'check', 'sclk', 'mclk'} and sample['check'] == 'smi+kfd'
              and sample['model'] == end['before']['model'] and sample['model'] in ('0x74a1', '0x74a9')
              and all(re.fullmatch('[1-9][0-9]*Mhz', sample[key]) for key in ('sclk', 'mclk')), 'device evidence')
    if end['outcome'] == 'rejected':
        check(end['status'] == 1 and 'SLOT' not in raw and re.search(r'(?m)^REJECT [A-Za-z0-9 ._-]+\n\Z', raw),
              'unrecognized refusal')
        return right, raw.splitlines()[-1]
    check(end['outcome'] == 'complete' and end['status'] == 0 and raw.endswith('END\n'), 'incomplete receipt')
    return right, None


def run(stage, pin, host, count):
    plan, target, permits, cases, sources, _ = setup(stage, pin)
    check(0 < int(count) <= 6, 'window size')
    directory = DATA / 'capture' / stage
    directory.mkdir(exist_ok=True, parents=True)
    pending = [key for key in cases if not (directory / key).exists()]
    check(pending, 'no pending cases')
    accepted = permit(permits)['permits']
    previous = revision(pin)
    command = (f'cd ~/pt-data/codex-detaxis/work/{stage} && export PYTHONPATH=tools:tools/demand && '
               f'bash orchestration/gpu-lock.sh -w 0 python3 -u -B -m detaxis.worker {stage} bare')
    with subprocess.Popen(ssh(host, command), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          start_new_session=True, text=True, bufsize=1) as process:
        ready = process.stdout.readline().split()
        check(len(ready) == 2 and ready[0] == 'READY' and stamp(ready[1]) > 0, 'worker not ready')
        for key in pending[:int(count)]:
            approval = permit(permits)
            check(approval['permits'] == accepted, 'approvals changed')
            expected = worker.bound(stage, pin, plan, target, permits, cases[key], approval, sources)
            record = exchange(process, directory / key, expected)
            previous, refusal = envelope(record, expected, previous)
            print(key, refusal or 'complete', flush=True)
            if refusal:
                break
        process.stdin.close()
        check(not process.stdout.read() and process.wait() == 0, 'unaccounted worker output')


def captured(stage, cases):
    directory = DATA / 'capture' / stage
    check(not directory.is_symlink() and {path.name for path in directory.iterdir()} == cases.keys(), 'attempt set')
    records = []
    for key in cases:
        path = directory / key
        check(path.is_dir() and not path.is_symlink() and all(
            item.is_file() and not item.is_symlink() and item.stat().st_nlink == 1 for item in path.iterdir())
            and {item.name for item in path.iterdir()} == {'request.json', 'opening.json', 'closing.json', 'record.json'},
            'incomplete or linked capture')
        record = read(path / 'record.json')
        check(encode(record['begin']['pins']) == encode(read(path / 'request.json'))
              and record['begin']['opening'] == read(path / 'opening.json')
              and record['closing'] == read(path / 'closing.json'), 'unbound clock or approval')
        records.append(record)
    return records


def checked(stage, pin, publication=None):
    plan, target, permits, cases, sources, prior = setup(stage, pin, replay=bool(publication))
    path = OUT / f'{stage}-raw.json'
    if publication:
        git('merge-base', '--is-ancestor', pin, publication)
        verified(path, publication)
        document = read(path)
    else:
        document = dict(driver=pin, attempts=captured(stage, cases))
    check(set(document) == {'driver', 'attempts'} and document['driver'] == pin, 'driver mismatch')
    approvals, results = set(), {}
    previous = revision(pin)
    for (key, case), record in zip(cases.items(), document['attempts'], strict=True):
        approval = record['begin']['pins']['approval']
        approvals.add(sha(encode(approval['permits'])))
        expected = worker.bound(stage, pin, plan, target, permits, case, approval, sources)
        previous, refusal = envelope(record, expected, previous)
        if publication:
            parsed = None if refusal else decode(record['stdout'], stage, *case)
            if parsed and stage == 'time':
                match_gate(parsed, prior[key]['validation'])
            results[key] = dict(refusal=refusal, validation=parsed, receipt_sha256=sha(encode(record)))
    check(len(approvals) == 1, 'changed approval')
    if publication:
        check(previous < revision(publication) + 1, 'publication order')
    else:
        write(path, document)
    print(stage, len(cases), 'receipts', digest(path))
    return plan, results


def main(stage, pin, action, *args):
    if action == 'stage':
        stage_files(stage, pin, *args)
    elif action == 'run':
        run(stage, pin, *args)
    elif action == 'publish' and not args:
        checked(stage, pin)
    else:
        check(action == 'check' and len(args) == 1, 'unknown action')
        checked(stage, pin, *args)


if __name__ == '__main__':
    main(*sys.argv[1:])

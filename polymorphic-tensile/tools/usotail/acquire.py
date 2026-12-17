#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.acquire STEP SHA stage | run LANE N [HOST] | publish | check RAW_SHA."""

from functools import lru_cache
import os
import re
import shutil
import subprocess
import sys
import tarfile

from graph_origami.evidence import git, verified
from guard import check, digest, encode, read, sha, stamp, utc, write
from kstart.acquire import clock, exchange
from kstart.worker import authorize, issued
from splitx.protocol import WARNING
from usotail import exposure, worker
from usotail.frame import parse_frame
from usotail.registry import DATA, LIBRARY, RESULTS, ROOT


STEERING = ROOT / 'sessions/codex-usotail/ORCHESTRATOR.md'
PERMITS = {'panel': worker.DESIGN}


@lru_cache(maxsize=None)
def revision(pin):
    check(re.fullmatch('[0-9a-f]{40}', pin) and git('rev-parse', pin + '^{commit}') == pin, 'full commit required')
    git('merge-base', '--is-ancestor', worker.DESIGN, pin)
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-usotail')
    return int(git('log', '-1', '--format=%ct', pin))


def setup(step, pin):
    revision(pin)
    plan, cases = worker.inputs(step)
    check(verified(RESULTS / f"{plan['name']}.json", worker.DESIGN) == encode(plan), 'not approved design')
    check(encode(exposure.document()) == verified(RESULTS / 'ledger6.json', pin), 'not re-admitted')
    sources = {name: sha(verified(name, pin)) for name in worker.files(step)}
    return plan, cases, sources


def stage(step, plan, sources, binary=None, compiled=None):
    target = DATA / 'staging' / step
    local = plan['arch'] == 'gfx1201'
    if local:
        target = DATA / 'work' / step
    target.mkdir(parents=True)
    for name, expected in sources.items():
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
        check(digest(dest) == expected, 'staged source')
    binary = binary or DATA / ('local2/frame' if local else 'getframe/out')
    compiled = compiled or DATA / 'local2/frame.cpp'
    for name, path, expected in [('frame', binary, plan['binary']), ('frame.cpp', compiled, plan['compiled'])]:
        shutil.copyfile(path, target / name)
        check(digest(target / name) == expected, 'staged frame')
    (target / 'frame').chmod(0o700)
    (target / 'inputs').mkdir()
    for name, expected in plan['release']['images'].items():
        dest = target / 'inputs' / name
        shutil.copyfile(LIBRARY[plan['arch']] / name, dest)
        check(digest(dest) == expected, 'staged device input')
    if local:
        subprocess.run([sys.executable, '-B', '-m', 'usotail.worker', step, 'verify'], cwd=target,
                       env=dict(os.environ, PYTHONPATH='tools:tools/demand'), check=True)
    else:
        with tarfile.open(DATA / (step + '.tar'), 'x') as archive:
            for path in target.rglob('*'):
                if path.is_file():
                    archive.add(path, arcname=path.relative_to(target))


def device(info, lane):
    if lane == 'local':
        check(set(info) == {'check', 'fallback', 'smi_rc'} and info['check'] == 'smi+dxg+workloads'
              and type(info['fallback']) is bool and type(info['smi_rc']) is int
              and (info['fallback'] or info['smi_rc'] == 0), 'local device checks')
    else:
        check(set(info) == {'check', 'model', 'sclk', 'mclk'} and info['check'] == 'smi+kfd'
              and info['model'] in ('0x74a1', '0x74a9') and all(re.fullmatch('[0-9]+Mhz', info[name])
                                                              for name in ('sclk', 'mclk')), 'MI300X checks')


def envelope(record, expected, previous):
    check(set(record) == {'begin', 'end', 'closing', 'stdout', 'pmc'}, 'receipt fields')
    begin, end = record['begin'], record['end']
    check(set(begin) == {'opening', 'started', 'pins'} and encode(begin['pins']) == encode(expected)
          and sha(encode(begin)) == end['begin_sha256'], 'invalid start receipt')
    check(set(end) == {'ended', 'launched', 'status', 'outcome', 'before', 'after', 'stdout_sha256',
                       'stderr_sha256', 'begin_sha256', 'pmc_sha256'}, 'invalid end receipt')
    left, first, sent = clock(begin['opening'])
    received, last, right = clock(record['closing'])
    start, finish = stamp(begin['started']), stamp(end['ended'])
    approval = expected['approval']
    checked = stamp(approval['checked'])
    check(previous < checked < left < sent < received < right and first < start < finish < last,
          'nonmonotonic clocks')
    for permit in approval['permits'].values():
        check(revision(permit['line'].split()[-1]) <= issued(permit['issued']) < checked, 'approval order')
    lane = expected['key']['lane']
    raw = record['stdout']
    check(sha(raw.encode('ascii')) == end['stdout_sha256'] and re.fullmatch('[0-9a-f]{64}', end['stderr_sha256'])
          and end['pmc_sha256'] == (None if record['pmc'] is None else sha(encode(record['pmc']))), 'record hashes')
    if end['outcome'] == 'busy':
        check(all(end[key] is None for key in ('status', 'launched', 'before', 'after')) and not raw
              and end['stderr_sha256'] == sha(b'') and record['pmc'] is None, 'bad prelaunch refusal')
        return right
    check(start < stamp(end['launched']) < finish and type(end['status']) is int, 'launch absent')
    for side in ('before', 'after'):
        device(end[side], lane)
    check(end['before'].get('model') == end['after'].get('model'), 'changed device')
    return right


def validate(record, expected, previous):
    right = envelope(record, expected, previous)
    end, raw = record['end'], record['stdout']
    check(record['pmc'] is None and expected['step'] in worker.STEPS and expected['command'][0] == 'gate',
          'untimed gates only')
    local = expected['key']['lane'] == 'local'
    check(end['stderr_sha256'] == sha(b'') or (local and end['stderr_sha256'] == sha(WARNING.encode())),
          'unexpected diagnostic')
    if end['outcome'] == 'busy':
        return right, dict(refusal='prelaunch_busy')
    if end['outcome'] == 'rejected':
        check(end['status'] == 1 and 'SLOT' not in raw and 'COUNTER' not in raw
              and re.search(r'(?m)^REJECT [A-Za-z0-9 ._-]+\n\Z', raw), 'unrecognized failure')
        return right, dict(refusal=raw.splitlines()[-1])
    check(end['outcome'] == 'complete' and end['status'] == 0, 'interrupted execution')
    return right, dict(refusal=None, validation=parse_frame(raw, 'gate', expected['command'][1:-1]))


def transport(step, lane, host, module='usotail.worker'):
    check(re.fullmatch('[a-z0-9-]+', step) and lane in ('bare', 'scheduled', 'local'), 'unsafe command')
    command = ['bash', 'orchestration/gpu-lock.sh', '-w', '30', 'python3', '-u', '-B', '-m', module, step, lane]
    if lane == 'local':
        check(host is None, 'local transport')
        return command, DATA / 'work' / step
    check(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', host), 'invalid endpoint')
    scheduler = '' if lane == 'bare' else 'srun -p mi300x --gres=gpu:1 -c 2 -t 00:05:00 -N 1 -n 1 '
    remote = ('cd ~/pt-data/codex-usotail/work/' + step + ' && export PYTHONPATH=tools:tools/demand && '
              + scheduler + ' '.join(command))
    return ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, remote], ROOT


def permit(revisions):
    check(not STEERING.with_name('STOP').exists(), 'stopped by steering')
    receipt = authorize(revisions, STEERING.read_text().splitlines(), utc())
    for approval in receipt['permits'].values():
        check(revision(approval['line'].split()[-1]) <= issued(approval['issued']), 'premature approval')
    return receipt


def session(step, lane, host, pending, revisions, bindings, validator, previous, module='usotail.worker'):
    check(pending and (lane != 'local' or len(pending) == 1), 'empty or long local window')
    folder = DATA / 'capture' / step
    folder.mkdir(exist_ok=True, parents=True)
    expected_permits = permit(revisions)['permits']
    command, cwd = transport(step, lane, host, module)
    env = dict(os.environ, PYTHONPATH='tools:tools/demand')
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          start_new_session=True, text=True, bufsize=1) as process:
        ready = process.stdout.readline().strip().split()
        check(len(ready) == 2 and ready[0] == 'READY' and stamp(ready[1]) > 0, 'no locked worker')
        for key in pending:
            approval = permit(revisions)
            check(approval['permits'] == expected_permits, 'approval changed')
            expected = bindings(key, approval)
            check(expected['key']['lane'] == lane, 'wrong lane')
            record = exchange(process, folder / key, expected)
            previous, data = validator(record, expected, previous)
            print(step, key, data['refusal'] or 'complete', flush=True)
            if data['refusal']:
                break
        process.stdin.close()
        check(not process.stdout.read() and process.wait() == 0, 'unaccounted response')


def run(step, pin, lane, count, host=None):
    plan, cases, sources = setup(step, pin)
    check(lane in worker.LANES[plan['name']] and 0 < int(count) <= (1 if lane == 'local' else 16), 'window size')
    pending = [key for key, (identity, _) in cases.items() if identity['lane'] == lane
               and not (DATA / 'capture' / step / key).exists()]
    session(step, lane, host, pending[:int(count)], PERMITS,
            lambda key, approval: worker.bound(step, pin, plan, cases[key], approval, sources), validate, revision(pin))


def capture(step, pin, cases):
    folder = DATA / 'capture' / step
    check(not folder.is_symlink() and {path.name for path in folder.iterdir()} == cases.keys(), 'attempt set')
    records = []
    for key in cases:
        path = folder / key
        check(path.is_dir() and not path.is_symlink() and all(
            item.is_file() and not item.is_symlink() and item.stat().st_nlink == 1 for item in path.iterdir())
            and {item.name for item in path.iterdir()} == {'request.json', 'opening.json', 'closing.json', 'record.json'},
            'incomplete or linked capture')
        record = read(path / 'record.json')
        check(encode(record['begin']['pins']) == encode(read(path / 'request.json'))
              and record['begin']['opening'] == read(path / 'opening.json')
              and record['closing'] == read(path / 'closing.json'), 'unbound clock or approval')
        records.append(record)
    return dict(registration=pin, attempts=records)


def checked(step, pin, publication=None):
    plan, cases, sources = setup(step, pin)
    path = RESULTS / (step + '-raw.json')
    if publication:
        revision(publication)
        verified(path, publication)
        git('merge-base', '--is-ancestor', pin, publication)
        records = read(path)
    else:
        records = capture(step, pin, cases)
    check(set(records) == {'registration', 'attempts'} and records['registration'] == pin, 'wrong acquisition')
    previous = dict.fromkeys(worker.LANES[plan['name']], revision(pin))
    result, permits_seen = [], set()
    for case, item in zip(cases.values(), records['attempts'], strict=True):
        approval = item['begin']['pins']['approval']
        permits_seen.add(sha(encode(approval['permits'])))
        expected = worker.bound(step, pin, plan, case, approval, sources)
        lane = case[0]['lane']
        previous[lane], data = validate(item, expected, previous[lane])
        result.append(dict(key=case[0], **data))
    check(len(permits_seen) == 1 and (not publication or max(previous.values()) < revision(publication) + 1),
          'mismatched permits or publication time')
    if not publication:
        write(path, records)
    return dict(cohort=plan['name'], design_sha256=sha(encode(plan)), registration=pin,
                evidence_sha256=sha(encode(records)), rows=result)


if __name__ == '__main__':
    step, pin, action, *args = sys.argv[1:]
    if action == 'run':
        run(step, pin, *args)
    elif action == 'stage':
        plan, _, sources = setup(step, pin)
        stage(step, plan, sources)
    else:
        check((action == 'publish' and not args) or (action == 'check' and len(args) == 1), __doc__)
        result = checked(step, pin, *args)
        print(sum(not row['refusal'] for row in result['rows']), 'complete of', len(result['rows']))

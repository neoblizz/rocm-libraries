"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m cpu11.pilot run gate|first|repeat STEERING_SHA.

Only the four exposed W1 jobs. One gpu-lock.sh acquisition per command. No counter mode.
"""

import argparse
import fcntl
from pathlib import Path
import shutil
import subprocess
import sys
import time

from cpu11 import forecast, support, w2, wire
from gfx1201_9.panel import json_lines
from gfx1201_9.worker import device_check
from gfx1201_10.audit import snapshot
from gfx1201_10.worker import checked
from gfx1201_axis.worker import ENV, LOCK, PTQ
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact


BRANCH = 'pt/codex-cpu11'
STEERING = ROOT / 'sessions/codex-cpu11/ORCHESTRATOR.md'
STOP = Path.home() / 'pt-local/no-local-gpu'
LOCAL = support.DATA / 'local'
PHASES = ('gate', *wire.EVENTS)
KIND = 'cpu11_w_pilot_chunk'


def storage():
    return min(shutil.disk_usage(path).free for path in (support.DATA, Path('/tmp'), ROOT))


def permit(expected):
    require(not STOP.exists() and sha(STEERING.read_bytes()) == expected, 'local use revoked or steering changed')
    require(storage() >= 2 << 30, 'insufficient disk headroom for W')


def verify():
    for path in (forecast.PILOT, forecast.PRICES, forecast.EDIT_PATH):
        checked(path)
        verified(path, w2.FREEZE)
    for name, digest in parse(forecast.EDIT_PATH.read_bytes())['evidence'].items():
        require(sha(verified(name, w2.FREEZE)) == digest, 'forecast input drift')
    plan, cases, proofs = w2.inputs()
    require(plan['local'] == forecast.seal(), 'host, release, probe, source or loader changed')
    for job in plan['jobs']:
        path = support.MODULES / (job['image'] + '.hsaco')
        require(sha(path.read_bytes()) == job['image'], 'pilot image mismatch')
    return plan, cases, proofs


def wait(proc, payload, deadline):
    while True:
        try:
            return proc.communicate(payload, timeout=.1)
        except subprocess.TimeoutExpired:
            payload = None
            if STOP.exists() or time.monotonic() > deadline or storage() < 512 << 20:
                proc.terminate()
                try:
                    return proc.communicate(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    return proc.communicate()


def launch(directory, job, phase, deadline, expected):
    name = job['id']
    environment = dict(ENV, PT_AXIS_LOCKED='1')
    if phase in wire.EVENTS:
        environment['PT9_EVENTS'] = '1'
    command = [forecast.PROBE / 'pt9events', *job['argv']]
    permit(expected)
    start = time.time_ns()
    with subprocess.Popen(command, env=environment, cwd=support.MODULES, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        stdout, stderr = wait(proc, job['stdin'][phase].encode(), deadline)
    finish = time.time_ns()
    for extension, data in [('stdout', stdout), ('stderr', stderr)]:
        with (directory / f'{name}.{extension}').open('xb') as output:
            output.write(data)
    permit(expected)
    require(proc.returncode == 0 and time.monotonic() <= deadline, 'pilot stopped; inspect private attempt, no retry')
    return stdout, stderr, dict(start_ns=start, end_ns=finish, rc=proc.returncode, command_sha256=sha(encode(job)))


def validate(plan, entries, cases, proofs, phases):
    require([row['phase'] for row in entries] == list(phases), 'not a complete phase prefix')
    previous = int(git('show', '-s', '--format=%ct', w2.FREEZE)) * 10**9
    gate = {}
    for item in entries:
        phase = item['phase']
        meta, records = item['meta'], item['records']
        require(meta['phase'] == phase and meta['forecast_commit'] == w2.FREEZE and
                0 < meta['lock_s'] < 300 and meta['sha256'] == sha(json_lines(records)) and
                [row['id'] for row in records] == list(cases), 'unsealed chunk')
        snapshot(meta['before_gap'])
        snapshot(meta['initial'])
        snapshot(meta['final'])
        git('merge-base', '--is-ancestor', w2.FREEZE, meta['revision'])
        git('merge-base', '--is-ancestor', meta['revision'], 'HEAD')
        for job, row in zip(plan['jobs'], records, strict=True):
            name = row['id']
            require(row['phase'] == phase and row['rc'] == 0 and row['command_sha256'] == sha(encode(job)) and
                    previous < row['start_ns'] < row['end_ns'], 'chronology or command')
            previous = row['end_ns']
            wire.replay(cases[name], proofs[name], row)
            if phase == 'gate':
                gate[name] = row
            require(row['header'] == gate[name]['header'], 'new binding or output')
    require(not gate or len({tuple(row[key] for key in w2.DEVICE) for row in gate.values()}) == 1, 'device change')
    return gate


def history(plan, cases, proofs, phases):
    entries = [parse((LOCAL / phase / 'receipt.json').read_bytes()) for phase in phases]
    gate = validate(plan, entries, cases, proofs, phases)
    ledger = ROOT / 'orchestration/ledger/ledger.jsonl'
    logs = [parse(line) for line in ledger.read_bytes().splitlines() if KIND.encode() in line]
    require(len(logs) == len(entries) and all(all(log[key] == value for key, value in entry['meta'].items())
            for log, entry in zip(logs, entries, strict=True)), 'unlogged attempt')
    return entries, gate


def locked(phase, expected, revision):
    started = time.monotonic()
    descriptors = [int(path.name) for path in Path('/proc/self/fd').iterdir()
                   if path.resolve() == Path.home() / 'pt-locks/gpu-local.lock']
    require(len(descriptors) == 1 and revision == git('rev-parse', 'HEAD'), 'inherited lock or revision missing')
    fcntl.flock(descriptors[0], fcntl.LOCK_EX | fcntl.LOCK_NB)
    permit(expected)
    plan, cases, proofs = verify()
    earlier, gate = history(plan, cases, proofs, PHASES[:PHASES.index(phase)])
    directory = LOCAL / phase
    require(not directory.exists(), 'no repeated attempts')
    label = f'{phase}-{time.time_ns()}'
    before = device_check(label + '-gap', support.DATA)
    snapshot(before)
    time.sleep(2)
    permit(expected)
    initial = device_check(label + '-start', support.DATA)
    snapshot(initial)
    directory.mkdir(parents=True, mode=0o700)
    records = []
    for job in plan['jobs']:
        key = job['id']
        deadline = min(started + 260, time.monotonic() + 60)
        require(time.monotonic() < deadline, 'lock budget')
        stdout, stderr, stamp = launch(directory, job, phase, deadline, expected)
        result = wire.receive(cases[key], proofs[key], phase, stdout, stderr)
        require(not gate or gate[key]['header'] == result['header'], 'not the gated packet or result')
        records.append(dict(**stamp, **result))
    time.sleep(1)
    permit(expected)
    final = device_check(label + '-end', support.DATA)
    snapshot(final)
    meta = dict(session='codex-cpu11', kind=KIND, phase=phase, revision=revision, forecast_commit=w2.FREEZE,
                lock_s=round(time.monotonic() - started, 3), steering=expected, sha256=sha(json_lines(records)),
                before_gap=before, initial=initial, final=final, power_cap_w=None, measured_clocks=None,
                summary='W pilot ' + phase + ', four exposed processes',
                **{field: records[0][field] for field in w2.DEVICE})
    entry = dict(phase=phase, records=records, meta=meta)
    validate(plan, [*earlier, entry], cases, proofs, PHASES[:len(earlier) + 1])
    with (directory / 'receipt.json').open('xb') as stream:
        stream.write(compact(entry))
    subprocess.run([PTQ, 'ledger-add', compact(meta)], check=True)
    print(phase, meta['sha256'], meta['lock_s'])


def run(phase, expected):
    permit(expected)
    revision = git('rev-parse', 'HEAD')
    require(git('branch', '--show-current') == BRANCH and revision ==
            git('ls-remote', '--heads', 'origin', BRANCH).split()[0], 'push the release before acquisition')
    git('merge-base', '--is-ancestor', w2.FREEZE, revision)
    git('diff', '--exit-code', 'HEAD', '--', 'polymorphic-tensile/tools', 'polymorphic-tensile/orchestration/bin')
    subprocess.run([LOCK, '-w', '90', sys.executable, '-B', '-m', 'cpu11.pilot', '_locked', phase, expected,
                    revision], cwd=ROOT, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', '_locked', 'audit'))
    parser.add_argument('phase', choices=PHASES)
    parser.add_argument('expected', nargs='?')
    parser.add_argument('revision', nargs='?')
    args = parser.parse_args()
    if args.action == 'audit':
        batch, controls = history(*w2.inputs(), PHASES[:PHASES.index(args.phase) + 1])
        print([entry['meta']['sha256'] for entry in batch])
    elif args.action == '_locked':
        locked(args.phase, args.expected, args.revision)
    else:
        run(args.phase, args.expected)

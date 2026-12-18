"""Usage: tools/ga2r12/pool.sh stage|run. One time-limited ptq chunk on the primary pool."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, PTQ, digest, output


DATA = Path.home() / 'pt-data/codex-ga2r12'
FREEZE = ROOT / 'graph/edits/codex-ga2r12-probe.json'
POOL = ROOT / 'orchestration/bin/ptpool'
LABEL = 'ga2r12-post'
LANES = ('2', '3')
METRICS = ['SQ_WAVES_sum']
STAGED = ['tools/ga2r12/' + name for name in ('post.cpp', 'control.py', 'pool.sh', 'probe.py', 'capture.py')]
STAGED += ['tools/graph_origami/evidence.py', 'tools/perfwave9/worker.py', 'orchestration/ptpool.sh',
           'orchestration/bin/ptpool', 'orchestration/bin/ptq']
PROGRAM = ROOT.parent / 'post'


def schedule(shapes):
    return ''.join('{id} {out} {M} {N} {workspace}\n'.format(**shape) for shape in shapes).encode('ascii')


def binding(program):
    pin = git('rev-parse', 'HEAD')
    output(PTQ, 'check-frozen', FREEZE)
    plan = parse(verified(FREEZE, pin))
    require(plan['staged'] == {name: sha(verified(name, pin)) for name in STAGED}
            and digest(program) == plan['build']['binary_sha256'] and plan['capture']['lanes'] == list(LANES)
            and plan['capture']['counters'] == METRICS, 'staging drift')
    payload = schedule(plan['predicted_delta']['shapes'])
    require(sha(payload) == plan['capture']['schedule_sha256'], 'different synthetic schedule')
    return pin, payload


def stage(destination):
    from perfwave9.stage import snapshot

    pin, _ = binding(DATA / 'post')
    snapshot(destination, pin, [FREEZE, LEDGER.with_name('frozen.json'), *(ROOT / name for name in STAGED)])
    shutil.copy2(DATA / 'post', destination / 'post')
    print('ready', pin, digest(FREEZE))


def admit():
    require(not (Path.home() / 'pt-locks/pool/HOLD').exists(), 'pool held')
    require(min(shutil.disk_usage(path).free for path in (ROOT, '/tmp')) >= (4 << 30) + (64 << 20), 'disk floor')


def acquire():
    pin, payload = binding(PROGRAM)
    lane = os.environ['PT_GPU']
    require(lane in LANES and lane == os.environ['HIP_VISIBLE_DEVICES'], 'wrong pin')
    start, = [row for row in map(parse, LEDGER.read_bytes().splitlines()) if row['kind'] == 'timed-start']
    require(start['commit'] == pin and start['gpu'] == lane and start['tranche'] == LABEL
            and start['sha256'] == digest(FREEZE) and start['meta']['sku'] == 'M3000100', 'wrong ptq start')
    target = ROOT.parent / 'result'
    target.mkdir()
    capture = dict(kind='ga2r12-capture', commit=pin, gpu=lane, tranche=LABEL, schedule_sha256=sha(payload))
    env = dict(os.environ, PT_POST_BUS=worker.buses()[int(lane)])
    files = []
    for mode in ('events', 'trace', 'counters'):
        time.sleep(1)
        admit()
        worker.empty(int(lane))
        command = [PROGRAM, mode]
        if mode != 'events':
            options = ['--pmc', *METRICS] if mode == 'counters' else ['--kernel-trace']
            command = ['/opt/rocm/bin/rocprofv3', *options, '--mangled-kernels', '-f', 'csv',
                       '-d', target, '-o', mode, '--', *command]
        run = subprocess.run(command, env=env, cwd=target, input=payload, capture_output=True, timeout=60)
        (target / mode).write_bytes(run.stdout)
        (target / (mode + '.err')).write_bytes(run.stderr)
        require(run.returncode == 0 and run.stdout.splitlines()[-1:] == [b'END'], mode + ' failed')
        files.append(mode)
        if mode != 'events':
            csv = 'trace_kernel_trace.csv' if mode == 'trace' else 'counters_counter_collection.csv'
            files.append(csv)
    admit()
    capture.update(hashes={name: digest(target / name) for name in files}, after=parse(output(POOL, 'meta')))
    output(PTQ, 'ledger-add', json.dumps(capture))


def run():
    admit()
    binding(PROGRAM)
    require(not LEDGER.exists(), 'no repeated acquisition')
    free = set(output(POOL, 'gpus').split())
    lane = next((candidate for candidate in LANES if candidate in free), None)
    require(lane is not None, 'no idle builder lane')
    output(PTQ, 'pool-sample', LABEL)
    admit()
    job = subprocess.Popen([PTQ, 'timed', FREEZE, 'pool', lane, '--', sys.executable, '-B', '-m', 'ga2r12.control',
                            'locked'], env=dict(os.environ, PT_TRANCHE=LABEL))
    while job.poll() is None:
        time.sleep(1)
        output(PTQ, 'pool-sample', LABEL)
    output(PTQ, 'pool-sample', LABEL)
    require(job.wait() == 0, 'preserve failed acquisition')
    print(LABEL, 'finished on lane', lane)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'stage':
        stage(Path(sys.argv[2]))
    else:
        action, = sys.argv[1:]
        {'run': run, 'locked': acquire}[action]()

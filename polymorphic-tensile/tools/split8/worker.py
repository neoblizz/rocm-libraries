#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m split8.worker POOL_JOB_DIR {check,run,locked}; run only in a fresh stage."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from split8.protocol import FREEZE, GPUS, OUT, PLAN, command, packets, plan
from split8.trace import verify
from splitx.protocol import utc


PTQ = ROOT / 'orchestration/bin/ptq'
POOL = ROOT / 'orchestration/ptpool.sh'
LEDGER = ROOT / 'orchestration/ledger/ledger.jsonl'


def ledger(kind, **fields):
    payload = json.dumps(dict(kind='split8-' + kind, **fields), allow_nan=False)
    subprocess.run([PTQ, 'ledger-add', payload], check=True, stdout=subprocess.DEVNULL)


def output(*args):
    return subprocess.check_output(args, text=True, timeout=30)


def digest(path):
    return sha(path.read_bytes())


def check(root):
    commit = git('rev-parse', 'HEAD')
    output(PTQ, 'check-frozen', FREEZE)
    frozen = parse(verified(FREEZE, commit))
    require(frozen['plan_sha256'] == PLAN and frozen['guards']['ptq'] == digest(PTQ)
            and frozen['guards']['ptpool'] == digest(POOL), 'guard or registration changed')
    for name, expected in frozen['staged'].items():
        require(sha(verified(name, commit)) == expected, 'staged source changed: ' + name)
    frame = plan()
    cpu = parse((OUT / 'cpu.json').read_bytes())['build']
    require(digest(root / 'probe') == cpu['probe'] and digest(root / 'probe.cpp') == cpu['probe.cpp'],
            'probe drift')
    build = root.parent / 'codex-detaxis/host/build-gfx942'
    env = dict(PATH='/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{build}/library:{build}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    links = subprocess.check_output(['ldd', '-r', root / 'probe'], env=env, stderr=subprocess.STDOUT, text=True)
    require(not re.search(r'not found|undefined symbol', links), 'link error')
    paths = [Path(item).resolve() for item in re.findall(r' => (\S+) \(0x', links)]
    for name, expected in {**frame['libraries'], '/opt/rocm/lib/libamdhip64.so': cpu['hip']}.items():
        path = build / name
        require(paths.count(path.resolve()) == 1 and digest(path) == expected, 'different host/runtime')
    for kind, item in frame['releases'].items():
        folder = root / 'inputs' / kind
        require({path.name: digest(path) for path in folder.iterdir()} == item['images'], 'different device release')
    return frame, frozen, env


def use():
    readings = re.findall(r'GPU\[(\d+)\]\s*:\s*GPU use \(%\):\s*(\d+)', output('rocm-smi', '--showuse'))
    require([int(index) for index, _ in readings] == list(GPUS), 'missing GPU utilization')
    return [int(value) for _, value in readings]


def idle(gpu):
    processes = output('rocm-smi', '--showpidgpus')
    if 'No KFD PIDs currently running' not in processes:
        owners = re.findall(r'PID \d+ is using (\d+) DRM device\(s\):\s*([0-9 \t]+)', processes)
        require(owners and len(owners) == processes.count('DRM device(s)') and 'Unable' not in processes,
                'unknown process ownership')
        for number, indices in owners:
            require(len(indices.split()) == int(number) and str(gpu) not in indices.split(), 'GPU in use')
    return use()[gpu]


def locked(root):
    gpu = int(os.environ['PT_GPU'])
    require(gpu in GPUS and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu), 'GPU pin')
    frame, frozen, env = check(root)
    prior = [item for item in map(parse, LEDGER.read_bytes().splitlines())
             if item['kind'] == 'timed-start' and item['gpu'] == str(gpu)]
    require(len(prior) == 1 and prior[0]['commit'] == git('rev-parse', 'HEAD')
            and prior[0]['sha256'] == digest(FREEZE), 'need one locked ptq start')
    buses = re.findall(rf'GPU\[{gpu}\]\s*:\s*PCI Bus:\s*([0-9a-fA-F:.]+)', output('rocm-smi', '--showbus'))
    require(len(buses) == 1 and idle(gpu) == 0, 'GPU load or bus mapping')
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_SPLIT8_BUS=buses[0])
    rows = {row['id']: row for row in frame['rows']}
    cases = frozen['shards'][str(gpu)]
    for case in cases:
        row = rows[case]
        args = command(frame, row, 'measure')
        forecast = frozen['forecasts'][case]
        require(sha(encode(args)) == forecast['argv_sha256'] and packets(frame, row) == forecast['packets'],
                'forecast launch mismatch')
        time.sleep(0.1)
        started = utc()
        run = subprocess.run([root / 'probe', *args], capture_output=True, timeout=180,
                             env=dict(env, HIPBLASLT_TENSILE_LIBPATH=str(root / 'inputs' / row['release'])))
        record = dict(id=case, gpu=gpu, started=started, ended=utc(), rc=run.returncode,
                      argv_sha256=forecast['argv_sha256'], stdout=run.stdout.decode('ascii').splitlines(),
                      stdout_sha256=sha(run.stdout), stderr_sha256=sha(run.stderr))
        ledger('case', **record)
        result = verify(frame, row, record)
        if result['refusal']:
            print(case, result['refusal'], flush=True)
    time.sleep(1)
    ledger('shard', gpu=gpu, cases=cases, after_use=idle(gpu), after_meta=parse(output(POOL, 'meta')),
           rocm=Path('/opt/rocm/.info/version').read_text().strip(), probe=digest(root / 'probe'))


def run(root):
    require(not LEDGER.exists(), 'fresh staging directory required')
    check(root)
    status = output(POOL, 'status')
    require('locked:' not in status and output(POOL, 'gpus').split() == list(map(str, GPUS)), 'pool not idle')
    before = use()
    require(not any(before), 'pool busy')
    ledger('pool', started=utc(), before=before, sha256=digest(FREEZE), commit=git('rev-parse', 'HEAD'))
    jobs = [subprocess.Popen([PTQ, 'timed', FREEZE, 'pool', str(gpu), '--', sys.executable,
                              '-B', '-m', 'split8.worker', root, 'locked']) for gpu in GPUS]
    samples = []
    while any(job.poll() is None for job in jobs):
        samples.append([utc(), use()])
        time.sleep(0.5)
    codes = [job.wait() for job in jobs]
    ended = utc()
    time.sleep(1)
    ledger('pool-end', ended=ended, samples=samples, after=use(), codes=codes,
           free=output(POOL, 'gpus').split())
    require(not any(codes), 'worker failure; preserve the entire ledger')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('action', choices=['check', 'run', 'locked'])
    args = parser.parse_args()
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    {'check': check, 'run': run, 'locked': locked}[args.action](args.root.resolve())

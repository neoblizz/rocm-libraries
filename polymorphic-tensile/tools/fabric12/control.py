"""Usage: tools/fabric12/pool.sh stage | run 24|22 (one ptq job per chunk)."""

import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from graph_origami.evidence import ROOT, git, parse, require, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, PTQ, digest, output


DATA = Path.home() / 'pt-data/codex-fabric12'
FROZEN = ROOT / 'graph/edits/codex-fabric12-probe.json'
POOL = ROOT / 'orchestration/bin/ptpool'
HOLD = Path.home() / 'pt-locks/pool/HOLD'
PROGRAM = ROOT.parent / 'chain'
METRICS = ['SQ_WAVES_sum', 'TCC_EA0_RDREQ_sum', 'TCC_EA0_WRREQ_sum']
STAGED = ['tools/fabric12/' + name for name in ('chain.cpp', 'control.py', 'pool.sh', 'edge.py',
                                                'probe.py', 'calibrate.py')]
STAGED += ['tools/graph_origami/evidence.py', 'tools/perfwave9/worker.py',
           'orchestration/ptpool.sh', 'orchestration/bin/ptpool', 'orchestration/bin/ptq']


def binding(binary):
    pin = git('rev-parse', 'HEAD')
    output(PTQ, 'check-frozen', FROZEN)
    record = parse(verified(FROZEN, pin))
    require(record['staged'] == {name: digest(ROOT / name) for name in STAGED}
            and record['binary_sha256'] == digest(binary), 'staged source or binary changed')
    for name in STAGED:
        worker.committed(ROOT / name)
    return pin


def stage(target):
    from perfwave9.stage import snapshot

    pin = binding(DATA / 'chain')
    require(git('ls-remote', '--heads', 'origin', 'pt/codex-fabric12').split() ==
            [pin, 'refs/heads/pt/codex-fabric12'], 'probe has not been pushed')
    snapshot(target, pin, [FROZEN, LEDGER.with_name('frozen.json'), *(ROOT / name for name in STAGED)])
    shutil.copy2(DATA / 'chain', target / 'chain')
    print('ready', pin, digest(FROZEN))


def admit():
    require(not HOLD.exists(), 'pool held')
    require(min(shutil.disk_usage(path).free for path in (ROOT, '/tmp')) >= 4 * 1024**3, 'pool disk floor')


def locked(exponent):
    pin = binding(PROGRAM)
    lane = os.environ['PT_GPU']
    require(lane in ('2', '3') and lane == os.environ['HIP_VISIBLE_DEVICES'], 'wrong builder lane')
    starts = [row for row in map(parse, LEDGER.read_bytes().splitlines())
              if row['kind'] == 'timed-start' and row['tranche'] == 'fabric12-' + exponent]
    require(len(starts) == 1 and starts[0]['commit'] == pin and starts[0]['gpu'] == lane
            and starts[0]['sha256'] == digest(FROZEN) and starts[0]['meta']['sku'] == 'M3000100', 'wrong ptq start')
    environment = dict(os.environ, PT_FABRIC_BUS=worker.buses()[int(lane)])
    target = ROOT.parent / 'result' / exponent
    target.mkdir(parents=True)
    for mode in ('gate', 'events', 'counters'):
        time.sleep(1)
        admit()
        worker.empty(int(lane))
        command = [PROGRAM, mode, exponent]
        if mode == 'counters':
            command = ['/opt/rocm/bin/rocprofv3', '--pmc', *METRICS, '--mangled-kernels', '-f', 'csv',
                       '-d', target, '-o', 'run', '--', *command]
        result = subprocess.run(command, cwd=target, capture_output=True, timeout=90, env=environment)
        (target / mode).write_bytes(result.stdout)
        (target / (mode + '.err')).write_bytes(result.stderr)
        require(not result.returncode and result.stdout.splitlines()[-1:] == [b'END'], mode + ' failed')
        if mode == 'gate':
            require(f'EXACT {4 << int(exponent)}' in result.stdout.decode().splitlines(), 'wrong gate')
    table = target / 'run_counter_collection.csv'
    (target / 'pmc.gz').write_bytes(gzip.compress(table.read_bytes(), mtime=0))
    proof = {name: digest(target / name) for name in ('gate', 'events', 'counters', 'pmc.gz')}
    receipt = dict(kind='fabric12-capture', commit=pin, gpu=lane, tranche='fabric12-' + exponent,
                   hashes=proof, after=parse(output(POOL, 'meta')), summary='synthetic 2^' + exponent)
    output(PTQ, 'ledger-add', json.dumps(receipt))


def run(exponent):
    admit()
    binding(PROGRAM)
    available = set(output(POOL, 'gpus').split())
    if exponent == '24':
        require(not LEDGER.exists(), 'not a fresh snapshot')
        candidates = ['2', '3']
    else:
        prior = [row for row in map(parse, LEDGER.read_bytes().splitlines()) if row['kind'] == 'timed-exit']
        require(len(prior) == 1 and prior[0]['tranche'] == 'fabric12-24' and not prior[0]['returncode'],
                'missing primary receipt')
        candidates = [prior[0]['gpu']]
    lane = next((gpu for gpu in candidates if gpu in available), None)
    require(lane is not None, 'builder lane busy')
    label = 'fabric12-' + exponent
    output(PTQ, 'pool-sample', label)
    admit()
    job = subprocess.Popen([PTQ, 'timed', FROZEN, 'pool', lane, '--', sys.executable, '-B', '-m',
                            'fabric12.control', 'locked', exponent], env=dict(os.environ, PT_TRANCHE=label))
    while job.poll() is None:
        time.sleep(1)
        output(PTQ, 'pool-sample', label)
    output(PTQ, 'pool-sample', label)
    require(job.wait() == 0, 'preserve unsuccessful receipt')
    print(label, 'finished on GPU', lane)


if __name__ == '__main__':
    action, argument = sys.argv[1:]
    if action == 'stage':
        stage(Path(argument))
    else:
        require(argument in ('24', '22') and action in ('run', 'locked'), 'unexpected probe request')
        (run if action == 'run' else locked)(argument)

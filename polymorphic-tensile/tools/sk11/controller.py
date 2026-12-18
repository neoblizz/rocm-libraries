#!/usr/bin/env python3
"""Usage: via tools/sk11/pool.sh gate | stage-timed | timed. Only the exposed reservation."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

from perfwave9 import worker
from perfwave9.worker import ROOT, PTQ, committed, digest, output, require


POOL = ROOT / 'orchestration/bin/ptpool'
DATA = Path.home() / 'pt-data/codex-sk11'
JOBS = ROOT / 'graph/sk11/jobs.json'
EXPOSED = ROOT / 'graph/sk11/exposed.json'
FREEZE = ROOT / 'graph/sk11/freeze.json'
GATE = ROOT / 'graph/sk11/gate.json'
FROZEN = ROOT / 'orchestration/ledger/frozen.json'
HOLD = Path.home() / 'pt-locks/pool/HOLD'
BASE = [Path(__file__).resolve(), Path(worker.__file__).resolve(), POOL, PTQ,
        ROOT / 'orchestration/ptpool.sh', JOBS, EXPOSED]


def pins():
    return {str(path.relative_to(ROOT)): digest(path) for path in BASE}


def validate(timed):
    for path in BASE:
        committed(path)
    data = json.loads(JOBS.read_bytes())
    require(data['plan_sha256'] == digest(EXPOSED) == 'c33ea380b27dbbebc4d67f0da1c1e31b0ee0fb9f6aa4d3d0c12e3f24ca6b1b45'
            and len(data['jobs']) == 64, 'not K3')
    if timed:
        output(PTQ, 'check-frozen', FREEZE)
        seal = json.loads(FREEZE.read_bytes())
        committed(GATE)
        gate = json.loads(GATE.read_bytes())
        require(seal['staged'] == pins() and seal['gate_sha256'] == digest(GATE) and gate['passed']
                and gate['jobs_sha256'] == digest(JOBS) and gate['staged'] == pins() and
                data['jobs'].keys() == gate['cases'].keys() == seal['predictions'].keys(), 'no complete live gate')
    return data


def stage(mode, target):
    from perfwave9.stage import snapshot

    timed = mode == 'timed'
    validate(timed)
    pin = output('git', 'rev-parse', 'HEAD')
    require(output('git', 'rev-parse', 'origin/pt/codex-sk11') == pin, 'not published')
    snapshot(target, pin, BASE + ([GATE, FREEZE, FROZEN] if timed else []))
    print('staged', mode, pin, digest(JOBS))


def execute(mode, locked):
    worker.POOL = POOL
    timed = mode == 'timed'
    args = SimpleNamespace(mode=mode, lane='sk11', folder=ROOT.parent / 'result', gpus=list(range(8)), timed=timed)
    data = validate(timed)
    env, binary = worker.runtime(data['build'], DATA / 'probe')
    require(not HOLD.exists(), 'HOLD')
    if locked:
        worker.work(args, data, env, binary, freeze=FREEZE, repeat=False)
        return
    checks = []
    limit = time.monotonic() + 135
    while True:
        require(not HOLD.exists() and time.monotonic() < limit, 'drain or no idle window')
        try:
            free = sorted(map(int, output(POOL, 'gpus').split()))
        except subprocess.CalledProcessError:
            free = None
        checks.append(dict(at=worker.utc(), free=free))
        if len(checks) >= 3 and all(sample['free'] == args.gpus for sample in checks[-3:]):
            break
        time.sleep(0.4 if free == args.gpus else 3)
    require(not HOLD.exists(), 'HOLD')
    worker.pool(args, data, FREEZE, ['-m', 'sk11.controller', mode, 'locked'],
                dict(jobs_sha256=digest(JOBS), staged=pins(), checks=checks), 'sk11-' + mode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('gate', 'timed'))
    parser.add_argument('step', choices=('stage', 'run', 'locked'))
    parser.add_argument('target', type=Path, nargs='?')
    args = parser.parse_args()
    if args.step == 'stage':
        return stage(args.mode, args.target)
    require(sys.argv[0].endswith('/sk11/controller.py') and ROOT.parent.parent == DATA, 'run only from pool snapshot')
    execute(args.mode, args.step == 'locked')


if __name__ == '__main__':
    main()

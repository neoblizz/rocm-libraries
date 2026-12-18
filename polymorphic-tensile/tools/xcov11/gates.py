#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.gates stage|audit TAG NAME ABI. Pool: run|locked."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

from eval10 import gate
from perfwave9.worker import POOL, ROOT, committed, digest, output, require, write


GPUS = [6, 7]
DATA = Path.home() / 'pt-data/codex-xcov11'
HOLD = Path.home() / 'pt-locks/pool/HOLD'


def stage(tag, name):
    from perfwave9.stage import snapshot
    from xcov11 import proof

    pin = output('git', 'rev-parse', 'HEAD')
    output('git', 'merge-base', '--is-ancestor', pin, 'origin/pt/codex-xcov11')
    proof.check_open(tag)
    proof.recheck(tag)
    snapshot(DATA / (name + '-stage'), pin, [*gate.files(tag), Path(__file__).resolve()])
    print('exposed proof', tag, pin)


def run(tag, name, abi):
    committed(Path(__file__).resolve())
    gate.admitted(tag)
    require(not HOLD.exists() and set(GPUS) <= set(map(int, output(POOL, 'gpus').split())), 'HOLD or busy')
    folder = DATA / name
    folder.mkdir()
    start = dict(commit=output('git', 'rev-parse', 'HEAD'), jobs_sha256=gate.PANELS[tag][0], before=gate.metadata())
    require(not HOLD.exists(), 'timing HOLD')
    tasks = [subprocess.Popen([POOL, 'run', str(gpu), sys.executable, '-B', '-m', 'xcov11.gates',
                               'locked', tag, name, abi], cwd=ROOT, env=dict(os.environ, PYTHONPATH='tools'))
             for gpu in GPUS]
    codes = [task.wait() for task in tasks]
    write(folder / 'run.json', dict(**start, codes=codes, after=gate.metadata()))
    require(not any(codes), 'proof failed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['stage', 'run', 'locked', 'audit'])
    for field in ('tag', 'name', 'abi'):
        parser.add_argument(field)
    args = parser.parse_args()
    tag, name, abi = args.tag, args.name, args.abi
    require(re.fullmatch('x3[fs][a-z]', tag) and re.fullmatch('[a-z][a-z0-9]+', name)
            and abi == 'abi' + tag[1:3], 'invalid proof name or ABI')
    gate.OUT = ROOT / 'graph/xcov11'
    gate.PANELS[tag] = digest(gate.files(tag)[0]), GPUS, DATA / abi
    folder = DATA / name
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'stage':
        stage(tag, name)
    elif args.step == 'run':
        run(tag, name, abi)
    elif args.step == 'locked':
        require(not HOLD.exists(), 'timing HOLD')
        gate.locked(folder, tag)
    else:
        from perfwave9.panel import compact, save

        result = gate.audit(folder, tag)
        dest = gate.OUT / (tag + '-gate.json')
        save(dest, compact(result), not dest.exists())
        print(digest(dest), len(result['rows']), 'exposed cases;', result['device'])


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.gates stage|audit TAG NAME ABI GPU. Pool: run|locked."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

from eval10 import gate
from perfwave9.worker import POOL, ROOT, committed, digest, output, require, write


DATA = Path.home() / 'pt-data/codex-tcov11'
HOLD = Path.home() / 'pt-locks/pool/HOLD'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['stage', 'run', 'locked', 'audit'])
    for field in ('tag', 'name', 'abi', 'gpu'):
        parser.add_argument(field)
    args = parser.parse_args()
    tag, name, abi, gpu = args.tag, args.name, args.abi, args.gpu
    require(all(re.fullmatch('[a-z][a-z0-9]+', value) for value in (tag, name, abi))
            and re.fullmatch('[0-7]', gpu), 'invalid proof name or GPU')
    gate.OUT = ROOT / 'graph/codex-tcov11'
    gate.PANELS[tag] = digest(gate.files(tag)[0]), [int(gpu)], DATA / abi
    folder = DATA / name
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'stage':
        from perfwave9.stage import snapshot

        pin = output('git', 'rev-parse', 'HEAD')
        output('git', 'merge-base', '--is-ancestor', pin, 'origin/pt/codex-tcov11')
        snapshot(DATA / (name + '-stage'), pin, [*gate.files(tag), Path(__file__).resolve()])
        print('exposed proof', tag, pin)
    elif args.step == 'run':
        committed(Path(__file__).resolve())
        gate.admitted(tag)
        require(gpu in output(POOL, 'gpus').split() and not HOLD.exists(), 'lane busy or timed HOLD')
        folder.mkdir()
        start = dict(commit=output('git', 'rev-parse', 'HEAD'), jobs_sha256=gate.PANELS[tag][0], before=gate.metadata())
        require(not HOLD.exists(), 'timing HOLD')
        task = subprocess.run([POOL, 'run', gpu, sys.executable, '-B', '-m', 'tcov11.gates',
                               'locked', tag, name, abi, gpu], cwd=ROOT, env=dict(os.environ, PYTHONPATH='tools'))
        write(folder / 'run.json', dict(**start, codes=[task.returncode], after=gate.metadata()))
        task.check_returncode()
    elif args.step == 'locked':
        require(not HOLD.exists(), 'timing HOLD')
        gate.locked(folder, tag)
    else:
        from perfwave9.panel import compact, save

        result = gate.audit(folder, tag)
        dest = gate.OUT / (tag + '-gate.json')
        save(dest, compact(result), not dest.exists())
        print(digest(dest), len(result['rows']), 'exposed bodies;', result['device'])


if __name__ == '__main__':
    main()

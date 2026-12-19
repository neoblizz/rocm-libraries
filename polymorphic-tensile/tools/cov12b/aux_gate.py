#!/usr/bin/env python3
"""Usage: via tools/cov12b/aux-live.sh stage|run|fetch GPU only. No timing mode."""

import argparse
import os
from pathlib import Path
import shutil

from eval10 import gate
from perfwave9.worker import ROOT, committed, digest, output, require


DATA = Path.home() / 'pt-data/codex-cov12b'
HOLD = Path.home() / 'pt-locks/pool/HOLD'
TAG = 'B6E'


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step', choices=['stage', 'run', 'locked', 'audit'])
    cli.add_argument('gpu', type=int, choices=range(8))
    args = cli.parse_args()
    folder = DATA / f'b6gate{args.gpu}'
    gate.OUT = ROOT / 'graph/codex-cov12b'
    files = gate.files(TAG)
    pin = digest(files[0])
    gate.PANELS[TAG] = pin, [args.gpu], DATA / 'abi4aux'
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'stage':
        from perfwave9.stage import snapshot

        commit = output('git', 'rev-parse', 'HEAD')
        output('git', 'merge-base', '--is-ancestor', commit, 'origin/pt/codex-cov12b')
        snapshot(DATA / (folder.name + '-stage'), commit, [*files, Path(__file__).resolve()])
    elif args.step == 'audit':
        from cov12b import aux_control as control
        from cover11.coverage import check_gate
        from perfwave9.panel import compact, save

        result = gate.audit(folder, TAG)
        save(control.GATE, compact(result), not control.GATE.exists())
        check_gate(gate.read(control.PLAN)['rows'], result, gate.read(control.JOBS))
        print(digest(control.GATE), result['device'], len(result['rows']))
    else:
        committed(Path(__file__).resolve())
        require(not HOLD.exists() and shutil.disk_usage(DATA).free >= 4 << 30, 'HOLD or disk floor')
        if args.step == 'run':
            gate.admitted(TAG)
            require(not HOLD.exists(), 'sweep priority')
            gate.run_blind(folder, pin, [args.gpu], ['-m', 'cov12b.aux_gate', 'locked', str(args.gpu)])
        else:
            gate.locked(folder, TAG)


if __name__ == '__main__':
    main()

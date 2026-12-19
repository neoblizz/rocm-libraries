#!/usr/bin/env python3
"""Usage: via tools/cov12b/oracle.sh stage|run|fetch GPU. Only the B7 correctness cohort."""

import argparse
import os
from pathlib import Path
import shutil

from eval10 import gate
from perfwave9.worker import ROOT, committed, digest, output, require


DATA = Path.home() / 'pt-data/codex-cov12b'
TAG = 'B7E'


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step', choices=['stage', 'run', 'locked', 'audit'])
    cli.add_argument('gpu', type=int, choices=range(8))
    args = cli.parse_args()
    folder = DATA / f'b7gate{args.gpu}'
    gate.OUT = ROOT / 'graph/codex-cov12b'
    files = gate.files(TAG)
    pin = digest(files[0])
    gate.PANELS[TAG] = pin, [args.gpu], DATA / 'b7/abi4aux'
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'stage':
        from perfwave9.stage import snapshot

        commit = output('git', 'rev-parse', 'HEAD')
        output('git', 'merge-base', '--is-ancestor', commit, 'origin/pt/codex-cov12b')
        snapshot(DATA / (folder.name + '-stage'), commit, [*files, Path(__file__).resolve()])
    elif args.step == 'audit':
        from cov12b import aux_control, aux_veto, oracle
        from graph_origami.evidence import parse, verified
        from perfwave9.panel import compact, save

        result = gate.audit(folder, TAG)
        oracle.verify_checks(result, parse(verified(aux_veto.OUT, oracle.VETO)))
        evidence = parse((DATA / (folder.name + '-d18.json')).read_bytes())
        require(compact(aux_control.recheck(evidence['tips'])) == compact(evidence), 'different D18')
        result.update(closure=evidence, clocks=aux_veto.clocks('b7'))
        save(oracle.GATE, compact(result), not oracle.GATE.exists())
        print(digest(oracle.GATE), result['device'], len(result['rows']))
    else:
        committed(Path(__file__).resolve())
        require(not (Path.home() / 'pt-locks/pool/HOLD').exists() and shutil.disk_usage(DATA).free >= 4 << 30,
                'HOLD or disk floor')
        if args.step == 'run':
            gate.admitted(TAG)
            gate.run_blind(folder, pin, [args.gpu], ['-m', 'cov12b.oracle_gate', 'locked', str(args.gpu)])
        else:
            gate.locked(folder, TAG)


if __name__ == '__main__':
    main()

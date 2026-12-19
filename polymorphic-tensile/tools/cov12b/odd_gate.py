"""Usage: tools/cov12b/odd-live.sh stage|run|fetch GPU. One registered public B9G control; untimed only."""

import argparse
import os
from pathlib import Path
import shutil

from eval10 import gate
from perfwave9.worker import ROOT, committed, digest, output, require


DATA = Path.home() / 'pt-data/codex-cov12b'
TAG = 'B9G'


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step', choices=['stage', 'run', 'locked', 'audit'])
    cli.add_argument('gpu', type=int, choices=range(8))
    args = cli.parse_args()
    folder = DATA / f'b9gate{args.gpu}'
    gate.OUT = ROOT / 'graph/codex-cov12b'
    files = gate.files(TAG)
    pin = digest(files[0])
    gate.PANELS[TAG] = pin, [args.gpu], DATA / 'abi9grad'
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'stage':
        from perfwave9.stage import snapshot

        commit = output('git', 'rev-parse', 'HEAD')
        output('git', 'merge-base', '--is-ancestor', commit, 'origin/pt/codex-cov12b')
        snapshot(DATA / (folder.name + '-stage'), commit, [*files, Path(__file__).resolve()])
    elif args.step == 'audit':
        from cover11.coverage import check_gate
        from cov12b import aux_veto, odd_control as control
        from graph_origami.evidence import parse
        from perfwave9.panel import compact, save

        result = gate.audit(folder, TAG)
        check_gate(gate.read(control.PLAN)['rows'], result, gate.read(control.JOBS))
        evidence = parse((DATA / (folder.name + '-d18.json')).read_bytes())
        require(compact(control.recheck(evidence['tips'])) == compact(evidence), 'different D18')
        result.update(closure=evidence, clocks=aux_veto.clocks('b9'))
        save(control.GATE, compact(result), not control.GATE.exists())
        print(digest(control.GATE), result['device'], len(result['rows']))
    else:
        committed(Path(__file__).resolve())
        require(not (Path.home() / 'pt-locks/pool/HOLD').exists() and shutil.disk_usage(DATA).free >= 4 << 30,
                'HOLD or disk floor')
        if args.step == 'run':
            jobs, _, _ = gate.admitted(TAG)
            require(set(jobs) == {'cov12b-97bd4a8561144462'}, 'only the TN public control')
            gate.run_blind(folder, pin, [args.gpu], ['-m', 'cov12b.odd_gate', 'locked', str(args.gpu)])
        else:
            gate.locked(folder, TAG)


if __name__ == '__main__':
    main()

"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.f1 plan [--write]; tools/sign12/pool.sh stage|run|fetch."""

import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

from perfwave9 import worker
from perfwave9.worker import ROOT, digest, output, require, write


PIN = '73c5df7cbdaeeafffbcc05d03e96f03529a4d0d9'
SOURCES = {
    'eval12/pool.py': '7af694eac8eb1d14e8dcff84db66b8afc1f79caa9623ae7edbfb892ea0bf9205',
    'sweep12p/filler.py': '2b2c28c12867b008d75c1856c46170ad1d1f7e6d41d8386f2931524d0a5d5506',
    'sweep12p/counters.py': 'a716a368c09d26e7ff286ac60107230f29f9cdefc982730266c3609d93873b89',
    'sweep12p/dispatch.py': '525760ec85b3e6f12c0b4174cbc9ba56680d4f4e19a005bf913bea93d902f541',
}
HERE = Path.home() / 'pt-data/codex-sign12'
STAGE = HERE / 'f1-stage'
FREEZE = ROOT / 'graph/edits/codex-sign12-counters.json'
JOBS = ROOT / 'graph/eval12/sg-jobs.json'
GATE = ROOT / 'graph/eval12/sg-gate.json'
BRANCH = 'origin/pt/codex-sign12'
OFFSETS = (0, 32, 64)
GROUPS = ('C', 'R')


def check_sources(folder, *, export=False):
    for name, checksum in SOURCES.items():
        target = folder / name
        if export:
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = subprocess.check_output(['git', 'show', f'{PIN}:polymorphic-tensile/tools/{name}'], cwd=ROOT)
            with target.open('xb') as dest:
                dest.write(raw)
        require(digest(target) == checksum, 'changed F1 source: ' + name)


def instrument(folder):
    """Load the exact F1 and R66 sources without merging unrelated evaluator history."""
    check_sources(folder)
    sys.path.insert(0, str(folder))
    from sweep12p import filler

    for module in (filler, filler.pool):
        require(Path(module.__file__).resolve().is_relative_to(folder.resolve()), 'not the pinned F1 package')
    filler.FREEZE = FREEZE
    return filler


def proposal():
    from attr11.common import METRICS
    from graph_origami.evidence import parse, sha, verified
    from model12 import pricing
    from sign12 import exposed

    frame, text, _, released, hashes = exposed.read('SG', None)
    packets = pricing.bind(frame, text)
    jobs = parse(verified(JOBS, exposed.BASE))
    gate = parse(verified(GATE, exposed.BASE))
    predicted = {}
    for row in frame['rows']:
        case, cell = row['id'], row['cell']
        kernel = frame['kernels'][row['uid']]
        size = kernel['recipe']['size']
        split = packets[case]['S']['gsu']
        if not (row['ga'] == 3 and split in (2, 4) and cell['K'] == 4 * split * cell['DU']
                and size['LocalSplitU'] == 4):
            continue
        pair = packets[case]
        require(pair['T']['gsu'] == 1 and row['scale_ab'] == 'Scalar' and row['natural'] == split
                and kernel['mbsk'] == 0 and size['matrixInstruction'] == [16, 16, 32, 1]
                and size['WavefrontSize'] == 64 and kernel['threads'] == 256
                and all(len(arm['launches']) == 1 for arm in pair.values()) and case in gate['rows']
                and jobs['jobs'][case]['wire'] == 'x1', 'wrong SG ticket contract')
        waves = {arm: pair[arm]['launches'][0]['groups'] * 4 for arm in 'ST'}
        work = row['tiles'] * cell['MT0'] * cell['MT1'] * cell['K'] // (16 * 16 * 32)
        predicted[case] = dict(split=split, waves=waves, scheduled_mfma_each=work, P1_pct=released[case]['P1'],
                               packet=jobs['jobs'][case]['packets_sha256'])
    require(Counter(item['split'] for item in predicted.values()) == {2: 42, 4: 42}, 'changed SG selection')
    expressions = dict(PT_DUTY='SQ_BUSY_CU_CYCLES', PT_SMEM='SQ_INSTS_SMEM', PT_MFMA='SQ_INSTS_MFMA')
    definitions = 'rocprofiler-sdk:\n  counters-schema-version: 1\n  counters:\n' + ''.join(
        f'  - name: {key}\n    description: {key}\n    properties: []\n    definitions:\n'
        f'    - architectures: [gfx942]\n      expression: reduce({counter},sum)\n'
        for key, counter in expressions.items())
    return dict(schema='sign12/sg-counters/1', edit_ops=['rewire GlobalSplitU g -> 1, strict USO, same kernel'],
                nodes=['GlobalSplitU', 'GRID_FILL', 'LOCAL_SPLIT_U', 'TICKET', 'BUSY_CU_CYCLES', 'TIME'],
                edges=['split -> groups -> waves', 'split -> fixed consumer or election -> scalar memory work',
                       'split -> tile work and native reduction -> Origami Fp8 -> T/S'],
                regime='Exposed SG, static GA3, g=2 or 4, four K trips per split, LSU4, gfx942 304 CU 750 W',
                panels=dict(SG=dict(cases=list(predicted), jobs=sha(verified(JOBS, exposed.BASE)),
                                    gate=sha(verified(GATE, exposed.BASE)), labels=hashes['labels.jsonl'])),
                groups=list(GROUPS), metrics=dict(C=['SQ_WAVES_sum', *expressions], R=METRICS['R']),
                definitions=definitions, offsets=list(OFFSETS), lanes=list(range(8)), timeout_seconds=120,
                predicted_delta=dict(rows=predicted, units='100*(Fp8 T/Fp8 S-1); negative is faster',
                                     fixed2='Higher median excess SMEM per wave than g4 and than zero',
                                     both='MFMA T=S; on fixed2 wins median log(Q_T/Q_S)<0',
                                     traffic='On fixed2 wins median EA read requests T-S<0 if saves external traffic'),
                measured_delta=None, evidence=dict(pin=exposed.BASE, SG=hashes, instrument=PIN, sources=SOURCES,
                                                   decision='notes/codex-sign12.md:G1a'))


def stage():
    from eval10 import gate
    from eval10.release import origin_push
    from perfwave9.stage import snapshot

    pin = output('git', 'rev-parse', 'HEAD')
    witness = origin_push(BRANCH, pin)
    output(worker.PTQ, 'check-frozen', FREEZE)
    files = [FREEZE, JOBS, worker.PTQ, worker.POOL, worker.LEDGER.with_name('frozen.json'),
             Path(__file__).resolve(), Path(worker.__file__).resolve(), Path(gate.__file__).resolve()]
    snapshot(STAGE, pin, files)
    check_sources(STAGE / 'pinned', export=True)
    write(STAGE / 'published.json', witness)
    print(pin, witness['pushed'], digest(FREEZE))


def run(group, offset, locked):
    filler = instrument(STAGE / 'pinned')
    spec = filler.pool.gate.read(FREEZE)
    manifest = spec['panels']['SG']
    require(not filler.pool.HOLD.exists() and shutil.disk_usage(HERE).free >= 5 * 2**30
            and spec['evidence']['sources'] == SOURCES and digest(JOBS) == manifest['jobs']
            and group in GROUPS and offset in OFFSETS, 'HOLD, disk, binding or range')
    name = f'F1-SG-{group}-{offset:04d}'
    folder = HERE / f'f1-SG-{group}-{offset}'
    if locked:
        return filler.run('SG', group, offset, folder, True)
    config = filler.pool.gate.read(JOBS)
    publication = filler.pool.gate.read(STAGE / 'published.json')
    require(output('git', 'rev-parse', 'HEAD') == publication['revision']
            and datetime.now().astimezone() > datetime.fromisoformat(publication['pushed']), 'unpublished stage')
    cases = manifest['cases'][offset:offset + 32]
    args = SimpleNamespace(folder=folder, gpus=spec['lanes'], lane='F1', mode=name, timed=True)
    command = ['-m', 'sign12.f1', 'locked', group, str(offset)]
    identity = dict(pci=filler.pool.pci(), exposed=True, publication=publication)
    worker.pool(args, dict(config, jobs={case: config['jobs'][case] for case in cases}), FREEZE, command, identity, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'stage', 'run', 'locked'))
    parser.add_argument('group', choices=GROUPS, nargs='?')
    parser.add_argument('offset', type=int, choices=OFFSETS, nargs='?')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.action == 'plan':
        from graph_origami.evidence import encode, publish

        publish(FREEZE, encode(proposal()), args.write)
    elif args.action == 'stage':
        stage()
    else:
        run(args.group, args.offset, args.action == 'locked')


if __name__ == '__main__':
    main()

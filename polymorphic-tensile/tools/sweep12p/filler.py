#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.filler plan; use f1.sh for pool only."""

import argparse
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import time
from types import SimpleNamespace

from eval12 import pool
from perfwave9 import worker
from perfwave9.worker import ROOT, digest, require, write


FREEZE = ROOT / 'graph/codex-sweep12p/f1.json'
POOL = Path.home() / 'pt-data/codex-cover11/abi1'
LANES = list(range(8))


def plan():
    from attr11.common import METRICS
    from ga3_10.clock_run import SCHEMA
    from graph_origami.evidence import parse, sha, verified
    from perfwave9.panel import compact, save

    panels = {}
    for panel in ('P01', 'P02', 'P03', 'P04'):
        raw = verified(pool.path(panel, 'plan.json'), 'HEAD')
        rows = parse(raw)['rows']
        labels = verified(pool.path(panel, 'labels.jsonl'), 'HEAD')
        cases = [row['id'] for row in rows]
        require([parse(line)['case'] for line in labels.splitlines()] == cases and
                sha(labels) == parse(verified(pool.path(panel, 'commitment.json'), 'HEAD'))['labels_sha256'],
                'only previously disclosed first passes')
        panels[panel] = dict(cases=cases, labels=sha(labels), plan=sha(raw),
                             jobs=sha(verified(pool.path(panel, 'jobs.json'), 'HEAD')),
                             gate=sha(verified(pool.path(panel, 'gate.json'), 'HEAD')))
    record = dict(schema='sweep12p/exposed-counters/1', panels=panels, metrics=METRICS, definitions=SCHEMA,
                  groups=['R', 'W', 'C'], per_lane=4, seconds=60, command='rocprofv3 --pmc GROUP -- probe gate',
                  scope='P01-P04 in plan order, S and T on one GPU. Exposed only; not a label, forecast or coverage.')
    save(FREEZE, compact(record), True)


def stage(folder):
    from eval10.release import origin_push
    from perfwave9.stage import snapshot

    pin = worker.output('git', 'rev-parse', 'HEAD')
    worker.output('git', 'merge-base', '--is-ancestor', pin, pool.branch('P01'))
    witness = origin_push(pool.branch('P01'), worker.output('git', 'log', '--diff-filter=A', '--format=%H', '--', FREEZE))
    files = [FREEZE, worker.PTQ, worker.POOL, worker.LEDGER.with_name('frozen.json'), Path(__file__).resolve(),
             Path(worker.__file__).resolve(), Path(pool.__file__).resolve(), Path(pool.gate.__file__).resolve()]
    files += [pool.path(panel, 'jobs.json') for panel in pool.gate.read(FREEZE)['panels']]
    snapshot(folder, pin, files)
    write(folder / 'published.json', witness)


def run(panel, group, offset, folder, locked):
    spec = pool.gate.read(FREEZE)
    manifest = spec['panels'][panel]
    require(group in spec['groups'] and 0 <= offset < len(manifest['cases']) and offset % 32 == 0, 'F1 range')
    file = pool.path(panel, 'jobs.json')
    require(digest(file) == manifest['jobs'] and not pool.HOLD.exists() and
            shutil.disk_usage(folder.parent).free >= 5 * 2**30, 'HOLD, space, or F1 jobs')
    config = pool.gate.read(file)
    cases = manifest['cases'][offset:offset + 32]
    name = f'F1-{panel}-{group}-{offset:04d}'
    if not locked:
        args = SimpleNamespace(folder=folder, gpus=LANES, lane='F1', mode=name, timed=True)
        command = ['-m', 'sweep12p.filler', 'locked', panel, group, str(offset), folder]
        worker.pool(args, dict(config, jobs={case: config['jobs'][case] for case in cases}), FREEZE,
                    command, dict(pci=pool.pci(), exposed=True), name)
        return
    gpu = int(os.environ['PT_GPU'])
    require(str(gpu) == os.environ['HIP_VISIBLE_DEVICES'], 'unlocked')
    env, probe = worker.runtime(config['builds']['x1'], POOL)
    env.update(HIP_VISIBLE_DEVICES=str(gpu), PT_GPU=str(gpu), PT_PERFWAVE_BUS=worker.buses()[gpu])
    worker.empty(gpu)
    write(folder / f'ready{gpu}.json', dict(time=worker.utc()))
    until = time.monotonic() + 15
    while not (folder / 'release.json').exists():
        require(time.monotonic() < until, 'F1 readiness timeout')
        time.sleep(.1)
    for case in cases[gpu::8]:
        job = config['jobs'][case]
        target = folder / case
        target.mkdir()
        env['HIPBLASLT_TENSILE_LIBPATH'] = str(Path(env['PT_PERFWAVE_INPUTS']) / job['release'])
        flags = []
        if group == 'C':
            (target / 'pmc.yaml').write_text(spec['definitions'])
            flags = ['-E', target / 'pmc.yaml']
        command = ['/opt/rocm/bin/rocprofv3', *flags, '--pmc', *spec['metrics'][group], '--mangled-kernels',
                   '-f', 'csv', '-d', target, '-o', 'run', '--', probe, 'gate']
        result = subprocess.run(command, input=(job['command'] + '\n').encode(), env=env, cwd=target,
                                capture_output=True, timeout=25)
        (target / 'stdout').write_bytes(result.stdout)
        (target / 'stderr').write_bytes(result.stderr)
        require(not result.returncode and result.stdout.splitlines()[-1] == ('END ' + case).encode(), 'F1 probe')
        csv = target / 'run_counter_collection.csv'
        with csv.open('rb') as source, gzip.open(target / 'pmc.gz', 'wb', compresslevel=1) as output:
            shutil.copyfileobj(source, output)
        csv.unlink()
        write(target / 'receipt.json', dict(case=case, gpu=gpu, group=group, packet=job['packets_sha256'],
                                             pmc=digest(target / 'pmc.gz'), stdout=digest(target / 'stdout')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=('plan', 'stage', 'run', 'locked'))
    parser.add_argument('args', nargs='*')
    args = parser.parse_args()
    if args.step == 'plan':
        plan()
    elif args.step == 'stage':
        stage(Path(args.args[0]))
    else:
        panel, group, offset, folder = args.args
        run(panel, group, int(offset), Path(folder).resolve(), args.step == 'locked')

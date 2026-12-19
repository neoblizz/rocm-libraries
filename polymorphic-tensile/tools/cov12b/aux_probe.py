#!/usr/bin/env python3
"""Usage: tools/cov12b/auxpool.sh build|freeze|stage|run|fetch. No GEMM or panel execution."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from busyrate9 import acquire
from cov12b import charge
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, unique, verified


DATA = Path.home() / 'pt-data/codex-cov12b'
EDIT = ROOT / 'graph/edits/codex-cov12b-ewriter.json'
BRANCH = 'origin/pt/codex-cov12b'
TOOLS = ('tools/cov12b/aux_probe.cpp', 'tools/cov12b/aux_probe.py', 'tools/cov12b/charge.py',
         'tools/cov12b/auxpool.sh', 'tools/model12/pool.sh')
DEVICES = ('7',)


def commands():
    return [dict(id=f'write-{width}-{threads}', argv=[str(width), str(threads)]) for width, threads in charge.WRITERS]


def isa(code, notes):
    sections = re.split(r'(?m)^[0-9a-f]+ <([^>]+)>:\s*$', code)
    checks = {}
    for symbol, text in zip(sections[1::2], sections[2::2], strict=True):
        match = re.fullmatch(r'_Z6writerILj([12])ELb([01])EEvPvPDF16_j', symbol)
        if not match:
            continue
        width, dual = map(int, match.groups())
        entry, = [part for part in notes.split('  - .agpr_count:') if
                  re.search(rf'(?m)^\s*\.name:\s+{symbol}\s*$', part)]
        fields = dict(re.findall(r'(?m)^\s*\.(\w+):\s+(\d+)\s*$', entry))
        ops = re.findall(r'(?m)^\s*([a-z][a-z0-9_]+)\s', text)
        require(not any(op.startswith(('scratch_', 'global_load')) for op in ops)
                and all(fields[key] == '0' for key in ('vgpr_spill_count', 'sgpr_spill_count', 'private_segment_fixed_size'))
                and ops.count('global_store_short') == ops.count('v_cvt_f16_f32_e32') == (width == 2) + dual
                and ops.count('global_store_byte') == ops.count('v_cvt_pk_fp8_f32') == int(width == 1)
                and ops.count('v_max_f32_e32') == dual
                and sum(op.startswith('global_store') for op in ops) == 1 + dual, 'unexpected synthetic writer ISA')
        key = f'{width}-{dual}'
        require(key not in checks, 'duplicate program')
        checks[key] = dict(vgprs=int(fields['vgpr_count']), spills=0, short_stores=ops.count('global_store_short'),
                           byte_stores=ops.count('global_store_byte'), relu=dual)
    require(len(checks) == 4, 'missing program')
    return checks


def design(folder):
    files = unique((name, value) for value, name in (line.split() for line in (folder / 'manifest').read_text().splitlines()))
    require(files.keys() == {'probe.cpp', 'probe', 'kernel.hsaco', 'code.s', 'meta.txt', acquire.HIP}
            and files[acquire.HIP] == '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d'
            and files['probe.cpp'] == acquire.digest(ROOT / TOOLS[0])
            and all(files[name] == acquire.digest(folder / name) for name in ('code.s', 'meta.txt')), 'build drift')
    writer = isa((folder / 'code.s').read_text(), (folder / 'meta.txt').read_text())
    inputs = {name: acquire.digest(ROOT / name) for name in (*acquire.STAGED, *TOOLS)}
    policy = dict(program='probe', gpu='MI300X gfx942 304 CU 750 W', isa=writer, grid=list(charge.GRID),
                  elements_per_group=charge.ELEMENTS, visits=charge.VISITS, warm=8, hot=32,
                  order='rotate group counts by visit; alternate ABBA and BAAB', A='register accumulator -> D',
                  B='same -> preactivation Half E, ReLU -> D; no GEMM inputs',
                  validation='All elements vs independent bit patterns, before and after. E untouched at A.',
                  gate='Each used rate: at least 12/15 paired increments positive, median >0, MAD <= median/2.',
                  rate='groups*32768 / median(B_us - A_us) after mirror means, by D bytes and threads. '
                       'Linear interpolation of elements/us at min(final writer groups,304). Invalid neighbour vetoes.',
                  charge='2100 * (64 * ceil(M*N / 64)) / rate cycles, additive only at main S or PostGSU T. '
                         'Keep independent F0 and zero; no claim of exact overlap or vectorization.')
    return dict(schema='cov12b/calibration/1', id=EDIT.stem, design=policy, staged=inputs, files=files,
                mode='auxiliary-writer', shards={gpu: commands() for gpu in DEVICES}, structural_changes=[],
                nodes=['EPILOGUE', 'POSTGSU', 'TIME'], edges=['perf:EPILOGUE->TIME'],
                ops=['insert Half E preactivation store and ReLU before D conversion'],
                regime='Independent, fixed MI300X writer traffic only. No evaluation data, GEMMs or dispatch choices.',
                predicted_delta=dict(traffic_only_pct={'fp8': 200, 'f16': 100},
                                     path='increase D bytes by two per element at fixed service rate; no acceptance gate'),
                measured_delta=None, evidence=['tools/cov12b/aux_probe.cpp:writer', 'tools/cov12b/charge.py:summarize'])


def freeze(folder):
    publish(EDIT, encode(design(folder)), True)
    subprocess.run([acquire.PTQ, 'freeze', EDIT], check=True)


def stage(folder):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    require(git('rev-parse', BRANCH) == pin, 'unpublished stage')
    record = parse(verified(EDIT, pin))
    require(record == design(DATA / ('aux-' + record['files']['probe.cpp'][:12])), 'probe changed')
    subprocess.run([acquire.PTQ, 'check-frozen', EDIT], check=True)
    snapshot(folder, pin, [EDIT, acquire.REGISTRY, *(ROOT / name for name in record['staged'])])


def priority(folder):
    require(folder.is_dir(), 'stage missing')
    branch = 'origin/pt/codex-sweep12p'
    names = git('ls-tree', '-r', '--name-only', branch, '--', 'polymorphic-tensile/graph/codex-sweep12p')
    stages = {Path(path).name for path in names.splitlines()}
    pending = [name for name in stages if name.endswith('-prices.json') and
               name.replace('-prices.json', '-commitment.json') not in stages]
    require('p16-commitment.json' in stages and not pending, 'yield to frozen pool sweep')
    print('pool sweep cut', git('rev-parse', branch), 'no pending price batches')


def guard():
    require(not (Path.home() / 'pt-locks/pool/HOLD').exists() and shutil.disk_usage(ROOT).free >= 4 * 2**30,
            'HOLD or low disk; yield')


def run(folder):
    guard()
    require(not acquire.LEDGER.exists() and tuple(acquire.check(folder, EDIT)['shards']) == DEVICES, 'dirty stage')
    free, before, checks = acquire.admission(DEVICES)
    acquire.ledger('pool', before=before, free=free, checks=checks, started=acquire.utc(), sha256=acquire.digest(EDIT),
                   commit=git('rev-parse', 'HEAD'))
    sample = [acquire.PTQ, 'pool-sample', os.environ['PT_TRANCHE']]
    subprocess.run(sample, check=True)
    guard()
    worker = subprocess.Popen([acquire.PTQ, 'timed', EDIT, 'pool', DEVICES[0], '--', sys.executable, '-B', '-m',
                               'cov12b.aux_probe', 'locked', folder])
    while worker.poll() is None:
        subprocess.run(sample, check=False)
        time.sleep(.5)
    ended = acquire.utc()
    subprocess.run(sample, check=True)
    free, after, checks = acquire.admission(DEVICES)
    acquire.ledger('pool-end', ended=ended, after=after, free=free, checks=checks, codes=[worker.returncode])
    subprocess.run([acquire.PTQ, 'scoreboard'], check=True)
    require(worker.returncode == 0, 'capture failed; retain complete ledger')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=['freeze', 'stage', 'priority', 'run', 'locked'])
    cli.add_argument('folder', type=Path)
    args = cli.parse_args()
    if args.action == 'locked':
        guard()
        acquire.locked(args.folder.resolve(), EDIT)
    else:
        {'freeze': freeze, 'stage': stage, 'run': run, 'priority': priority}[args.action](args.folder.resolve())

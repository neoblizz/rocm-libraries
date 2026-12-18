"""Usage: tools/model12/pool.sh freeze | run TAG 0,1; build and fetch are separate steps."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from busyrate9 import acquire
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


OUT = ROOT / 'graph/model12'
PLAN = OUT / 'probe.json'
PROOF = ROOT / 'graph/edits/codex-model12-probe.json'
DEVICES = ('0', '1')
MODES = ('matrix', 'stage', 'helper')
THREADS = (64, 128, 256)
GRIDS = (1, 8, 32, 76)
GROUPS = (1, 8, 38, 152, 304, 1216, 4864)
PLANES = (4, 16, 76)
REPS = 15
HOT = 8
REF = 2100
FILES = ('tools/model12/probe.cpp', 'tools/model12/pool.sh', 'tools/model12/probe.py', 'tools/model12/calibration.py')
BUILD = Path.home() / 'pt-data/codex-model12' / ('build-' + sha((ROOT / FILES[0]).read_bytes())[:12])


def disassembly(code, meta):
    blocks = re.split(r'(?m)^[0-9a-f]+ <([^>]+)>:\s*$', code)
    programs = unique(zip(blocks[1::2], blocks[2::2], strict=True))
    result = {}
    for name in ('matrix', 'stage', 'reduce1', 'reduce2'):
        section, = [part for part in meta.split('  - .agpr_count:')
                    if re.search(rf'(?m)^\s*\.name:\s+{name}\s*$', part)]
        fields = dict(re.findall(r'(?m)^\s*\.(\w+):\s+(\d+)\s*$', section))
        ops = re.findall(r'(?m)^\s*([a-z][a-z0-9_]+)\s', programs[name])
        require(not any(op.startswith('scratch_') for op in ops) and all(fields[key] == '0' for key in
                ('vgpr_spill_count', 'sgpr_spill_count', 'private_segment_fixed_size')), 'register spill in ' + name)
        loads = [op for op in ops if op.startswith('global_load')]
        stores = [op for op in ops if op.startswith('global_store')]
        matrix = [op for op in ops if op.startswith('v_mfma')]
        require(matrix == ['v_mfma_f64_16x16x4_f64'] * (16 if name == 'matrix' else 0), 'wrong matrix work')
        if name == 'stage':
            require(ops.count('ds_write_b128') == ops.count('ds_read_b128') == 8 and ops.count('s_barrier') == 2
                    and loads == ['global_load_dwordx4'] * 8, 'staging width or synchronization changed')
        if name.startswith('reduce'):
            width = int(name[-1])
            require(loads == ['global_load_ushort', f'global_load_dwordx{2 * width}']
                    and stores == [f'global_store_dwordx{2 * width}'] and ops.count('v_add_f64') == width,
                    'wrong reduction packet width')
        result[name] = dict(mfma=len(matrix), loads=loads, stores=stores, barriers=ops.count('s_barrier'),
                            vgprs=int(fields['vgpr_count']), spills=0)
    return result


def design(folder):
    files = unique((path, value) for value, path in (line.split() for line in
                   (folder / 'manifest').read_text().splitlines()))
    require(set(files) == {'probe.cpp', 'probe', 'kernel.hsaco', 'code.s', 'meta.txt', acquire.HIP}
            and files[acquire.HIP] == '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d'
            and all(re.fullmatch('[a-f0-9]{64}', digest) for digest in files.values()), 'unrecognized pool build')
    for name in ('probe.cpp', 'code.s', 'meta.txt'):
        require(files[name] == acquire.digest(folder / name), 'changed build: ' + name)
    require(files['probe.cpp'] == acquire.digest(ROOT / FILES[0]), 'source mismatch')
    isa = disassembly((folder / 'code.s').read_text(), (folder / 'meta.txt').read_text())
    spec = dict(program='probe', arch='gfx942', sku='M3000100', power_cap_w=750, cus=304, reference_cycles_us=REF,
                warm=8, hot=HOT, visits=REPS, isa=isa, threads=list(THREADS), grids=list(GRIDS), loops=[64, 256],
                groups=list(GROUPS), helper_threads=256, parts=list(PLANES), vw=[1, 2],
                estimator='Mean of eight event us per visit. Multiply by 2100. Per lane and cell take the median over '
                          '15 visits of (256-64) paired difference / 192 / (matrix 16 or stage 128*threads); '
                          'for helper use the visit duration including exactly one dispatch. Median of two lane medians.',
                interpolation='linear in grid at fixed threads, bilinear in groups and planes at fixed VW; no extrapolation',
                gate='Full roster in order, exact integer sentinel before and after every visit, every interval finite '
                     'and positive, positive median rates per lane, no exclusions. Abort, do not substitute.')
    return dict(schema='model12/probe/1', mode='ga4', files=files, design=spec,
                shards={gpu: [dict(id=mode, argv=[mode]) for mode in MODES] for gpu in DEVICES},
                staged={name: acquire.digest(ROOT / name) for name in (*acquire.STAGED, *FILES)},
                nodes=['GRID_FILL', 'K_LOOP', 'MFMA', 'PANEL_STAGE', 'REDUCTION_TRAFFIC', 'POSTGSU', 'TIME'],
                edges=['perf:GRID_FILL->TIME', 'perf:REDUCTION_TRAFFIC->TIME'], structural_changes=[],
                ops=['extend independent K loop 64 to 256', 'extend FP64 plane stream 4 to 16 or 76'],
                regime='Synthetic only, no GEMM. Model target: zero-hint parallel Double SK3 removal on one incumbent.',
                predicted_delta=dict(matrix_pct=300, stage_pct=300, helper_pct={'16': 240, '76': 1440},
                                     path='fixed grid: loops -> issued work -> steady service; (planes+1) -> stream '
                                          'bytes -> streaming service. Limiting references omit fixed cost.'),
                measured_delta=None, evidence=['notes/codex-model12.md:M3,M4', 'tools/model12/probe.cpp:main'],
                deployment=False)


def freeze(folder):
    OUT.mkdir(exist_ok=True)
    frame = design(folder)
    publish(PLAN, encode(frame), True)
    proof = {key: value for key, value in frame.items() if key not in ('design', 'shards', 'staged', 'files')}
    proof.update(plan=PLAN.relative_to(ROOT).as_posix(), plan_sha256=acquire.digest(PLAN))
    publish(PROOF, encode(proof), True)


def stage(folder):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-model12')
    record = parse(verified(PLAN, pin))
    require(record == design(BUILD), 'calibration changed since freeze')
    subprocess.run([acquire.PTQ, 'check-frozen', PLAN], check=True)
    snapshot(folder, pin, [PLAN, acquire.REGISTRY, *(ROOT / name for name in record['staged'])])
    print('published', pin, flush=True)


def guard():
    require(not (Path.home() / 'pt-locks/pool/HOLD').exists() and shutil.disk_usage(ROOT).free >= 4 * 2**30,
            'pool HOLD or low disk; yield')


def run(folder):
    guard()
    require(not acquire.LEDGER.exists() and tuple(acquire.check(folder, PLAN)['shards']) == DEVICES, 'dirty stage')
    free, before, checks = acquire.admission(DEVICES)
    acquire.ledger('pool', before=before, free=free, checks=checks, started=acquire.utc(), sha256=acquire.digest(PLAN),
                   commit=git('rev-parse', 'HEAD'))
    sample = [acquire.PTQ, 'pool-sample', os.environ['PT_TRANCHE']]
    subprocess.run(sample, check=True)
    guard()
    workers = [subprocess.Popen([acquire.PTQ, 'timed', PLAN, 'pool', gpu, '--', sys.executable, '-B', '-m',
                                 'model12.probe', 'locked', folder]) for gpu in DEVICES]
    while any(job.poll() is None for job in workers):
        subprocess.run(sample, check=False)
        time.sleep(.5)
    codes = [job.wait() for job in workers]
    ended = acquire.utc()
    subprocess.run(sample, check=True)
    free, after, checks = acquire.admission(DEVICES)
    acquire.ledger('pool-end', ended=ended, after=after, free=free, checks=checks, codes=codes)
    subprocess.run([acquire.PTQ, 'scoreboard'], check=True)
    require(codes == [0, 0], 'calibration failed; retain complete ledger')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['freeze', 'stage', 'run', 'locked'])
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.action == 'locked':
        guard()
        acquire.locked(folder, PLAN)
    else:
        {'freeze': freeze, 'stage': stage, 'run': run}[args.action](folder)


if __name__ == '__main__':
    main()

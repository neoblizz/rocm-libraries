"""Usage: tools/model12/workpool.sh freeze | run work1 0,1. Independent per-wave calibration only."""

import argparse
from itertools import product
from pathlib import Path
import re
import subprocess
import sys
import time

from busyrate9 import acquire
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from model12 import probe


PLAN = probe.OUT / 'work-probe.json'
PROOF = ROOT / 'graph/edits/codex-model12-work-probe.json'
SPLITS = (2, 4, 8)
THREADS = (128, 256)
BYTES = (1, 2, 4)
WORDS = (1, 4, 16, 64, 256, 512)
VISITS = 15
TOOLS = ('tools/model12/work_probe.cpp', 'tools/model12/workpool.sh', 'tools/model12/work_probe.py',
         'tools/model12/work_rates.py', 'tools/model12/pool.sh', 'tools/model12/probe.py', 'tools/model12/probe.cpp')
BUILD = Path.home() / 'pt-data/codex-model12' / ('work-' + acquire.digest(ROOT / TOOLS[0])[:12])


def counts(parts):
    require(parts in SPLITS, 'unsupported split count')
    return 1, 8, 304 // parts


def commands():
    return [dict(id=f'work-{parts}-{threads}-{width}', argv=[str(parts), str(threads), str(width)])
            for parts, threads, width in product(SPLITS, THREADS, BYTES)]


def isa(code, notes):
    sections = re.split(r'(?m)^[0-9a-f]+ <([^>]+)>:\s*$', code)
    result = {}
    for symbol, text in zip(sections[1::2], sections[2::2], strict=True):
        match = re.fullmatch(r'_Z4workILj([248])E([htf])Ev4Datajjjj', symbol)
        if not match:
            continue
        parts, width = int(match[1]), dict(h=1, t=2, f=4)[match[2]]
        entry, = [part for part in notes.split('  - .agpr_count:')
                  if re.search(rf'(?m)^\s*\.name:\s+{symbol}\s*$', part)]
        fields = dict(re.findall(r'(?m)^\s*\.(\w+):\s+(\d+)\s*$', entry))
        ops = re.findall(r'(?m)^\s*([a-z][a-z0-9_]+)\s', text)
        require(not any(op.startswith('scratch_') for op in ops) and all(fields[key] == '0' for key in
                ('vgpr_spill_count', 'sgpr_spill_count', 'private_segment_fixed_size')), 'spilled synthetic')
        store = {1: 'global_store_byte', 2: 'global_store_short', 4: 'global_store_dword'}[width]
        require(ops.count('s_memtime') == 2 and ops.count('v_readfirstlane_b32') >= 1
                and ops.count('global_atomic_sub') == 1 and ops.count('v_add_f32_e32') == parts - 1
                and ops.count('global_load_dword') == (9 if parts == 2 else parts)
                and ops.count(store) == (1 + (width == 4) * (1 + (parts == 2)))
                and 'buffer_wbl2' in ops and 'buffer_inv' in ops, 'unexpected ticket, width or plane schedule')
        key = f'{parts}-{width}'
        require(key not in result, 'duplicate program')
        result[key] = dict(vgprs=int(fields['vgpr_count']), spills=0, atomic_sub=1, stamps=2, fp32_adds=parts - 1,
                           output_store=store, dword_load_sites=ops.count('global_load_dword'))
    require(len(result) == len(SPLITS) * len(BYTES), 'incomplete ISA')
    return result


def design(folder):
    files = unique((name, value) for value, name in (line.split() for line in
                   (folder / 'manifest').read_text().splitlines()))
    require(set(files) == {'probe.cpp', 'probe', 'kernel.hsaco', 'code.s', 'meta.txt', acquire.HIP}
            and files[acquire.HIP] == '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d'
            and all(re.fullmatch('[a-f0-9]{64}', value) for value in files.values())
            and files['probe.cpp'] == acquire.digest(ROOT / TOOLS[0]), 'wrong pool build')
    for name in ('probe.cpp', 'code.s', 'meta.txt'):
        require(files[name] == acquire.digest(folder / name), 'changed build: ' + name)
    kernels = isa((folder / 'code.s').read_text(), (folder / 'meta.txt').read_text())
    limits = {f'{parts}-{width}': 100 * ((8 * (1 if parts == 2 else parts) + width) / (4 * parts) - 1)
              for parts, width in product(SPLITS, BYTES)}
    design = dict(program='probe', arch='gfx942', sku='M3000100', power_cap_w=750, cus=304,
                  isa=kernels, parts=list(SPLITS), threads=list(THREADS), output_bytes=list(BYTES),
                  words_per_lane=list(WORDS), tiles={str(parts): list(counts(parts)) for parts in SPLITS},
                  warm_each=8, visits=VISITS, mirrored=['ABBA', 'BAAB'],
                  A='all g FP32 plane stores', B='fixed-last (2) or elect (4,8), one winner per tile and wave index',
                  service='B mean wave span by role minus A mean wave span, divided by waves per group. '
                          'Mean over mirrors; median over visits, then over lanes. Keep signed differences.',
                  gate='Complete ordered grid, exact integer partials and D poison checks, wave-local monotone clocks, '
                       'correct tickets, poll < 32768, positive event intervals, 750 W, abort on any failure.',
                  scope='Only synthetic signed increments are used for W; event times are descriptive.')
    return dict(schema='model12/work-probe/1', mode='wave-work', files=files, design=design,
                staged={name: acquire.digest(ROOT / name) for name in (*acquire.STAGED, *TOOLS)},
                shards={gpu: commands() for gpu in probe.DEVICES}, deployment=False, structural_changes=[],
                nodes=['GlobalSplitU', 'GlobalAccumulation', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'WAVE_WORK', 'TIME'],
                edges=['perf:REDUCTION_TRAFFIC->WAVE_WORK', 'perf:WAVE_WORK->TIME'],
                ops=['Replace all-plane stores by wave-indexed MBSK handoff and terminal read/add/D for fixed g'],
                regime='Independent method-0 analogue, 1 sparse round. No GEMM objects or evaluation clocks.',
                predicted_delta=dict(streaming_limit_pct_by_g_and_D=limits,
                                     path='A→B: ticket plus terminal reduction; streaming reference '
                                          '100*((8*h+D)/(4*g)-1), h=1 if fixed else g. Not an admission gate.'),
                measured_delta=None, evidence=['notes/codex-model12.md:M9,M10', 'tools/model12/work_probe.cpp:work'])


def freeze(folder):
    frame = design(folder)
    publish(PLAN, encode(frame), True)
    record = {key: value for key, value in frame.items() if key not in ('design', 'shards', 'staged', 'files')}
    record.update(plan=PLAN.relative_to(ROOT).as_posix(), plan_sha256=acquire.digest(PLAN))
    publish(PROOF, encode(record), True)


def stage(folder):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    require(git('rev-parse', 'origin/pt/codex-model12') == pin, 'unpublished stage')
    frame = parse(verified(PLAN, pin))
    require(frame == design(BUILD), 'plan or binary changed')
    subprocess.run([acquire.PTQ, 'check-frozen', PLAN], check=True)
    snapshot(folder, pin, [PLAN, acquire.REGISTRY, *(ROOT / name for name in frame['staged'])])
    print('published', pin, flush=True)


def run(folder):
    probe.guard()
    require(not acquire.LEDGER.exists() and tuple(acquire.check(folder, PLAN)['shards']) == probe.DEVICES,
            'dirty or incorrect stage')
    free, before, checks = acquire.admission(probe.DEVICES)
    acquire.ledger('pool', before=before, free=free, checks=checks, started=acquire.utc(), sha256=acquire.digest(PLAN),
                   commit=git('rev-parse', 'HEAD'))
    sample = [acquire.PTQ, 'pool-sample', 'work1']
    subprocess.run(sample, check=True)
    probe.guard()
    jobs = [subprocess.Popen([acquire.PTQ, 'timed', PLAN, 'pool', gpu, '--', sys.executable, '-B', '-m',
                              'model12.work_probe', 'locked', folder]) for gpu in probe.DEVICES]
    while any(job.poll() is None for job in jobs):
        subprocess.run(sample, check=False)
        time.sleep(.5)
    codes = [job.wait() for job in jobs]
    ended = acquire.utc()
    subprocess.run(sample, check=True)
    free, after, checks = acquire.admission(probe.DEVICES)
    acquire.ledger('pool-end', ended=ended, after=after, free=free, checks=checks, codes=codes)
    subprocess.run([acquire.PTQ, 'scoreboard'], check=True)
    require(codes == [0, 0], 'work capture failed; retain complete ledger')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['freeze', 'stage', 'run', 'locked'])
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    if args.action == 'locked':
        probe.guard()
        acquire.locked(args.folder.resolve(), PLAN)
    else:
        {'freeze': freeze, 'stage': stage, 'run': run}[args.action](args.folder.resolve())

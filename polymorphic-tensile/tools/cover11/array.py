#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.array design [--write] | replay FREEZE_PIN [--write]."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
import time

from busyrate9 import acquire
from graph_origami.evidence import ROOT, git, parse, require, sha, unique, verified


OUT = ROOT / 'graph/cover11'
PLAN = OUT / 'fp8-array.json'
RATES = OUT / 'fp8-array-rates.json'
PRIOR = ROOT / 'graph/busyrate9/array-rates.json'
PROOF = ROOT / 'graph/edits/codex-cover11-fp8-array.json'
GPS = ('6', '7')
MOVES = (4, 8, 1, 0)
PRESSURE = {0: 0., 8: .5, 4: 1., 1: 4.}
TOOLS = ('tools/cover11/array.py', 'tools/cover11/array.patch', 'tools/cover11/array.sh', 'tools/busyrate9/traffic.cpp')
HOLD = Path.home() / 'pt-locks/pool/HOLD'


def disassembly(code, notes):
    kernels = {}
    blocks = re.split(r'(?m)^[0-9a-f]+ <([^>]+)>:\s*$', code)
    for symbol, program in zip(blocks[1::2], blocks[2::2], strict=True):
        match = re.match(r'_Z5mixedILj(\d+)E', symbol)
        if not match:
            continue
        steps = int(match[1])
        instructions = re.findall(r'(?m)^\s*([a-z][a-z0-9_]+)\s', program)
        matrix = [op for op in instructions if op.startswith('v_mfma')]
        loads = [op for op in instructions if op.startswith('global_load')]
        require(steps in MOVES and steps not in kernels
                and matrix == ['v_mfma_f32_32x32x16_fp8_fp8'] * (8 * (steps or 4))
                and loads == ['global_load_dwordx2'] * (16 if steps else 8)
                and not any(op.startswith('scratch_') for op in instructions)
                and instructions.count('s_memtime') == instructions.count('s_memrealtime') == 2,
                'unexpected ISA, register spill or loop: ' + symbol)
        entry, = [section for section in notes.split('  - .agpr_count:') if re.search(
            rf'(?m)^\s*\.name:\s+{re.escape(symbol)}\s*$', section)]
        fields = dict(re.findall(r'(?m)^\s*\.(\w+):\s+(\d+)\s*$', entry))
        require(all(fields[key] == '0' for key in ('private_segment_fixed_size', 'vgpr_spill_count',
                                                    'sgpr_spill_count')), 'spilled kernel')
        kernels[steps] = dict(mfma=len(matrix), loads_x2=len(loads), vgprs=int(fields['vgpr_count']),
                              spills=0, pressure=PRESSURE[steps])
    require(set(kernels) == set(MOVES), 'missing pressure kernels')
    return {str(key): value for key, value in kernels.items()}


def design():
    from busyrate9 import meter, neighbors
    from cover11 import census

    folder = census.DATA / 'array-build'
    manifest = unique((file, digest) for digest, file in (line.split() for line in
                      (folder / 'manifest').read_text().splitlines()))
    require(set(manifest) == {'traffic.cpp', 'probe', 'kernel.hsaco', 'code.s', 'meta.txt', acquire.HIP}
            and manifest[acquire.HIP] == '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d'
            and all(re.fullmatch('[0-9a-f]{64}', value) for value in manifest.values()), 'wrong pool build')
    for name in ('traffic.cpp', 'code.s', 'meta.txt'):
        require(manifest[name] == sha((folder / name).read_bytes()), 'unbound probe: ' + name)
    source = subprocess.check_output(['patch', '--batch', '--fuzz=0', '--silent', '-o', '-',
                                      ROOT / 'tools/busyrate9/traffic.cpp'], input=(ROOT / TOOLS[1]).read_bytes())
    require(sha(source) == manifest['traffic.cpp'], 'probe does not reconstruct')
    instructions = disassembly((folder / 'code.s').read_text(), (folder / 'meta.txt').read_text())
    prior = parse(verified(PRIOR, '8d626dcf891'))
    predicted = []
    for level in sorted(PRESSURE.values()):
        rates = neighbors.rates(prior['profiles'], level)
        predicted.append(dict(pressure=level, ghz=rates, fixed_work_pct=[100 * (rates[0] / rate - 1) for rate in rates]))
    plan = dict(program='probe', groups=list(meter.GROUPS), moves=list(MOVES), repeats=15, warm=32, hot=1, tail=32,
                predicted=predicted, solo=7, neighbor_delta_pct=0., pressure='4 / steps; 0 uses register reuse',
                prior_sha256=sha(PRIOR.read_bytes()), instruction_check=instructions,
                estimator='median over 6 and 7 of block medians of .1 * sum(cycles) / sum(ticks) in GHz',
                gate='Matched slot omitted on any bad group rate outside (0,2.2) GHz or nonpositive containment. '
                     'At least seven complete slots per fill; no conditioning on latency. Require exact MFMA sentinel, '
                     'bitwise replay, one resident block, synchronized peer phases, 750 W and checked binary.',
                scope='Exposed FP8 clock calibration only. No GEMM outcome, no ranking, not an array-wide neighbor claim.')
    staged = {name: sha((ROOT / name).read_bytes()) for name in (*acquire.STAGED, *TOOLS)}
    return dict(schema='cover11/fp8-array/1', mode='cohort', design=plan, staged=staged, files=manifest,
                shards={gpu: [dict(id='fp8array', argv=['array'])] for gpu in GPS},
                nodes=['GRID_FILL', 'TIME', 'L2_MISS_BYTES', 'SummationSplit'],
                edges=['perf:GRID_FILL->TIME', 'perf:SummationSplit->GRID_FILL', 'perf:L2_MISS_BYTES->TIME'],
                ops=['bind FNUZ rate at four calibrated fill and traffic knots; do not change selection or closure'],
                graph_path='GRID_FILL and L2_MISS_BYTES / padded FLOPs -> compute clock -> compute -> overlap -> TIME')


def stage(folder):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-cover11')
    registration = parse(verified(PLAN, pin))
    require(registration == design(), 'changed calibration plan')
    files = [PLAN, acquire.REGISTRY, *(ROOT / name for name in registration['staged'])]
    snapshot(folder, pin, files)
    subprocess.run([acquire.PTQ, 'check-frozen', PLAN], check=True)


def run(root):
    require(not HOLD.exists() and not acquire.LEDGER.exists(), 'HOLD or not a fresh calibration stage')
    frozen = acquire.check(root, PLAN)
    require(tuple(sorted(frozen['shards'])) == GPS, 'wrong devices')
    free, before, checks = acquire.admission(GPS)
    acquire.ledger('pool', before=before, free=free, checks=checks, started=acquire.utc(), sha256=acquire.digest(PLAN),
                   commit=git('rev-parse', 'HEAD'))
    require(not HOLD.exists(), 'HOLD before lock')
    jobs = [subprocess.Popen([acquire.PTQ, 'timed', PLAN, 'pool', gpu, '--', sys.executable, '-B', '-m',
                              'cover11.array', 'locked', root]) for gpu in GPS]
    samples = []
    while any(job.poll() is None for job in jobs):
        samples.append([acquire.utc(), acquire.use()])
        time.sleep(.5)
    codes = [job.wait() for job in jobs]
    ended = acquire.utc()
    time.sleep(1)
    free, after, checks = acquire.admission(GPS)
    acquire.ledger('pool-end', ended=ended, samples=samples, after=after, checks=checks, codes=codes, free=free)
    require(not any(codes), 'worker failure; retain entire ledger')


def containment(pair):
    require(len(pair) == 2, 'missing peer window')
    before = min(item['hot_lower'] for item in pair) - max(item['start_upper'] for item in pair)
    after = min(item['end_lower'] for item in pair) - max(item['hot_upper'] for item in pair)
    return min(before, after)


def measure(runs):
    from collections import defaultdict
    from statistics import median
    from busyrate9 import meter, neighbors, traffic

    require(sorted(run['gpu'] for run in runs) == list(GPS), 'exact pair required')
    count = neighbors.COUNT
    raw, windows = defaultdict(dict), defaultdict(list)
    invalid = {steps: [0] * count for steps in MOVES}
    solo = []
    for capture in runs:
        gpu, lines = capture['gpu'], iter(capture['stdout'])
        require(next(lines) == meter.DEVICE + ' 100000 1', 'wrong device or residency')
        for phase, steps in ([(0, 4)] if gpu == '7' else []) + [(1, steps) for steps in MOVES]:
            blocks = []
            for position in range(count):
                timing, record = next(lines), next(lines)
                prefix, rejected = timing.rsplit(' ', 1)
                require(0 <= int(rejected) <= int(record.split()[2]), 'invalid group count')
                invalid[steps][position] += int(rejected)
                window = neighbors.window(prefix, record, phase, steps)
                (windows[steps, position] if phase else solo).append(window)
                blocks.append(record)
            raw[steps][gpu if phase else 'solo'] = blocks
        require(next(lines) == 'END' and next(lines, None) is None, 'extra or incomplete data')
    require(len(solo) == count and max(item['finished'] for item in solo) < min(item['issued']
            for pair in windows.values() for item in pair), 'solo overlaps the pair')
    readings, excluded, margins, profiles = {}, {}, {}, []
    for steps in sorted(MOVES, key=PRESSURE.get):
        key = str(steps)
        margins[key] = [containment(windows[steps, position]) for position in range(count)]
        excluded[key] = [position for position, margin in enumerate(margins[key])
                         if not margin > 0 or invalid[steps][position]]
        readings[key] = {gpu: traffic.mixed(records, excluded[key]) for gpu, records in raw[steps].items()}
        rates = [median(readings[key][gpu][index]['ghz']['median'] for gpu in GPS) for index in range(len(meter.GROUPS))]
        profiles.append(dict(pressure=PRESSURE[steps], ghz=rates))
    return dict(profiles=profiles, readings=readings, rejected=excluded, margin_us=margins,
                invalid_groups={str(key): value for key, value in invalid.items()})


def certificate(data, ledger):
    from busyrate9 import meter, neighbors

    starts = {row['gpu']: row['meta'] for row in ledger if row['kind'] == 'timed-start'}
    ends = {row['gpu']: row['after_meta'] for row in ledger if row['kind'] == 'busyrate9-shard'}
    require(starts.keys() == ends.keys() == set(GPS), 'missing calibration telemetry')
    knots = sorted(PRESSURE.values())
    require([row['pressure'] for row in data['profiles']] == knots
            and all(len(row['ghz']) == len(meter.GROUPS) for row in data['profiles']), 'missing rate knot or fill')
    coverage = []
    for steps in sorted(MOVES, key=PRESSURE.get):
        counts = [0] * len(meter.GROUPS)
        for position in range(neighbors.COUNT):
            if position not in data['rejected'][str(steps)]:
                block, step = divmod(position, len(meter.GROUPS))
                counts[(block + step) % len(meter.GROUPS)] += 1
        require(min(counts) >= 7, 'insufficient complete slots')
        coverage.append(dict(pressure=PRESSURE[steps], steps=steps, valid_per_fill=counts, attempted_per_fill=15))
    clocks = {gpu: dict(before=starts[gpu]['clocks'], after=ends[gpu]['clocks']) for gpu in GPS}
    return dict(fills=list(meter.GROUPS), pressure_knots=knots, coverage=coverage, power_cap_w=750,
                sku='M3000100', clocks=clocks, gpus=list(GPS), arch='gfx942', units='GHz in fills order')


def replay(pin):
    from busyrate9 import meter

    original = meter.OUT
    try:
        meter.OUT = OUT
        frozen, runs, receipt = meter.archive('fp8-array', pin)
    finally:
        meter.OUT = original
    require(frozen == design() and receipt['seconds'] < 560 and receipt['post'] == {'6': 0, '7': 0}, 'calibration drift')
    data = measure(runs)
    records = (ROOT / 'orchestration/ledger/busyrate9-fp8-array.jsonl').read_bytes()
    require(sha(records) == receipt['sha256'], 'ledger changed during replay')
    return dict(schema='cover11/fp8-array-rates/1', receipt=receipt, receipt_sha256=sha(records),
                **certificate(data, list(map(parse, records.splitlines()))), **data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('design', 'stage', 'run', 'locked', 'replay'))
    parser.add_argument('path', nargs='?')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.action in ('stage', 'run', 'locked'):
        path = Path(args.path).resolve()
        if args.action == 'locked':
            require(not HOLD.exists(), 'HOLD after lock')
            acquire.locked(path, PLAN)
        elif args.action == 'run':
            run(path)
        else:
            stage(path)
        return
    from perfwave9.panel import save, compact

    if args.action == 'design':
        registration = design()
        save(PLAN, compact(registration), args.write)
        print(sha(PLAN.read_bytes()), registration['design']['instruction_check'])
    else:
        plan = parse(PLAN.read_bytes())
        data = replay(args.path)
        save(RATES, compact(data), args.write)
        measured = [dict(pressure=row['pressure'],
                         fixed_work_pct=[100 * (row['ghz'][0] / value - 1.) for value in row['ghz']])
                    for row in data['profiles']]
        record = {key: plan[key] for key in ('nodes', 'edges', 'ops', 'graph_path')}
        record.update(schema='busyrate9/array-edit/1', regime='FP8 synthetic gfx942, 750 W, synchronized pair',
                      predicted_delta=plan['design']['predicted'], measured_delta=measured,
                      evidence=dict(receipt=data['receipt'], profile_sha256=sha(RATES.read_bytes())))
        save(PROOF, compact(record), args.write)
        print(sha(RATES.read_bytes()), data['receipt'], data['profiles'], data['rejected'])


if __name__ == '__main__':
    main()

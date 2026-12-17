#!/usr/bin/env python3
"""Usage: python3 -B exposure.py [--register | --check-build | --publish SLOTS]"""

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from statistics import mean, median, stdev
import subprocess

from phase import parse_time

ROOT = Path(__file__).resolve().parents[2]
DIRECTORY = Path.home() / 'pt-data/codex-origami-ext/exposure'
PLAN = ROOT / 'graph/origami/exposure-plan.json'
EDIT = ROOT / 'graph/edits/codex-origami-ext-exposure.json'
SLOTS = ROOT / 'graph/origami/exposure.txt'
SOURCES = ('tools/origami_ext/exposure.cpp', 'tools/origami_ext/exposure.sh', 'tools/origami_ext/exposure.py',
           'tools/origami_ext/phase.py', 'orchestration/gpu-lock.sh', 'bench/gfx1201/gpu_busy_check.sh')
MIB = (4, 32, 256)
PITCH = (4096, 8192)
MATH = (0, 16, 128)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode('ascii')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT.parent)


def design():
    return dict(source_sha256={name: sha(ROOT / name) for name in SOURCES},
                executable_sha256=sha(DIRECTORY / 'exposure'), assembly_sha256=sha(DIRECTORY / 'isa.txt'),
                levels_mib=MIB, useful_pitch_bytes=PITCH, pad_bytes=[0, 128], extra_flops_per_byte=MATH,
                groups=32, threads=128, rows=16, row_bytes=128, blocks=7, warm=2, launches=[16, 4, 1],
                arms=['spread', 'aligned', 'arithmetic only'],
                order='For block b rotate the intensity order by b; at position j rotate the 3 arms by b+j and mirror.',
                eligibility='Binding if arithmetic-only > max of both no-math readers in at least 6/7 matched blocks at BOTH pitches. Include every such positive intensity, no choosing.',
                signal='At least 6/7 positive aligned minus spread gaps. Median relative gap must exceed both its sample SD and the median absolute same-arm spread repeat ratio minus one (in absolute value). Absolute gap minus absolute matched pad gap must have median above its sample SD.',
                admission='At each size require signal at zero and all eligible intensities at both pitches. Each eligible median time gap must be strictly between zero and its zero-intensity gap. At least one eligible intensity required. Use median ratio of median gaps from all eligible pitch/intensity pairs, otherwise exclude (null). No fitted GEMM coefficients.',
                limitation='Size labels are proxies. Fixed FMA overlap and private loads do not identify GEMM issue timing. New coefficients require a fresh prospective panel.')


def registration():
    return dict(schema='origami-ext-exposure/1', nodes=['StaggerU', 'K_START_SPREAD', 'CacheReuse',
                'MemoryService', 'ComputeService', 'ExposedService'],
                edit_ops=['cut(StaggerU -> K_START_SPREAD)', 'test_rewire(MemoryService -> ExposedService)'],
                edges=['K_START_SPREAD -> phase concentration -> per-level service',
                       'MemoryService,ComputeService -> exposed maximum -> paired delta'],
                regime='gfx1201 private reader; disjoint from all GEMMs. 4/32/256 MiB × 4/8 KiB pitches × 0/16/128 added FLOP/B; +128 B padded negative control.',
                predicted_delta=dict(plan_sha256=sha(PLAN), model='371a329f7b6',
                                     path='Power-of-two pitch: row-start C 0 to 1. Warm 4 MiB hits L2 (no premium); larger service-only fractional priors from the independent private probe. A strict max hides all of the isolated phase gap when arithmetic already exceeds both reader times. Padded C remains 0.',
                                     zero_math_service_pct={'4': 0, '32': 28.77755321448765, '256': 13.424778809263435},
                                     compute_dominant_pct=0, pad_pct=0, exposed_fraction=0,
                                     hypothesis='128 FLOP/B arithmetic dominates. 16 FLOP/B is a transition control; test the same zero only if it too dominates. Numerical service priors are not kernel speedups.'),
                measured_delta=None, evidence=['graph/origami/exposure-plan.json:admission',
                                               'tools/origami_ext/exposure.cpp:exposure,experiment',
                                               'tools/origami_ext/exposure.py:level,contrast'])


def contrast(series, pad):
    gaps, ratios, null, residual = [], [], [], []
    for samples, control in zip(series, pad, strict=True):
        spread, aligned = map(mean, samples[:2])
        gap = aligned - spread
        gaps.append(gap)
        ratios.append(gap / spread)
        null.append(abs(samples[0][1] / samples[0][0] - 1))
        residual.append(gap - abs(mean(control[1]) - mean(control[0])))
    signal = (sum(gap > 0 for gap in gaps) >= 6 and median(ratios) > max(stdev(ratios), median(null))
              and median(residual) > stdev(residual))
    times = [median(mean(item[mode]) for item in series) for mode in range(3)]
    return dict(delta=median(ratios), sd=stdev(ratios), null=median(null), gap_us=median(gaps),
                pad_delta=median(mean(item[1]) / mean(item[0]) - 1 for item in pad),
                spread_us=times[0], aligned_us=times[1], arithmetic_only_us=times[2], signal=signal)


def level(cells):
    table = {}
    for pitch in PITCH:
        results = {}
        baseline = cells[pitch, 0, 0]
        for intensity in MATH:
            series = cells[pitch, 0, intensity]
            row = contrast(series, cells[pitch, 128, intensity])
            row['dominant_blocks'] = sum(mean(item[2]) > max(mean(empty[0]), mean(empty[1]))
                                         for item, empty in zip(series, baseline, strict=True))
            results[intensity] = row
        table[pitch] = results
    eligible = [intensity for intensity in MATH[1:]
                if all(rows[intensity]['dominant_blocks'] >= 6 for rows in table.values())]
    passed = bool(eligible)
    ratios = []
    for rows in table.values():
        passed &= rows[0]['signal']
        for intensity in eligible:
            passed &= rows[intensity]['signal'] and 0 < rows[intensity]['gap_us'] < rows[0]['gap_us']
            if rows[0]['gap_us'] > 0:
                ratios.append(rows[intensity]['gap_us'] / rows[0]['gap_us'])
    return dict(cells=table, eligible=eligible, exposure=median(ratios) if passed else None)


def reduce_slots(path):
    plan = json.loads(PLAN.read_bytes())
    require(plan['source_sha256'] == {name: sha(ROOT / name) for name in SOURCES}, 'source changed')
    lines = iter(path.read_bytes().decode('ascii').splitlines())

    def expect(text):
        require(next(lines, None) == text, 'expected ' + text)

    start = next(lines, '').split(' ')
    require(len(start) == 4 and start[0] == 'start' and start[3] == sha(PLAN) and
            re.fullmatch('[a-f0-9]{40}', start[2]), 'unbound start')
    revision = start[2]
    for source in (EDIT, PLAN):
        require(git('show', f'{revision}:{source.relative_to(ROOT.parent)}') ==
                (encode(registration()) if source == EDIT else PLAN.read_bytes()), 'not registered')
    require(git('merge-base', '--is-ancestor', revision, 'HEAD') == b'', 'wrong history')
    expect('device gfx1201 32 70226015 70226015 2520000 1259000 8388608')
    results = {}
    for mib in MIB:
        cells = {}
        for pitch in PITCH:
            for pad in (0, 128):
                for intensity in MATH:
                    for arm in range(3):
                        expect(f'verified {mib} {pitch} {pad} {intensity} {arm}')
                for block in range(7):
                    for position in range(3):
                        intensity = MATH[(block + position) % 3]
                        samples = [[], [], []]
                        for slot in range(6):
                            arm = (min(slot, 5 - slot) + block + position) % 3
                            label, time = next(lines, '').rsplit(' ', 1)
                            require(label == f'slot {mib} {pitch} {pad} {block} {intensity} {slot} {arm}',
                                    'malformed slot')
                            samples[arm].append(parse_time(time))
                        cells.setdefault((pitch, pad, intensity), []).append(samples)
        results[mib] = level(cells)
    expect('complete')
    end = next(lines, '').split(' ')
    require(len(end) == 4 and end[:2] == ['idle', 'rc=0'] and end[3] == sha(PLAN) and
            next(lines, None) is None, 'incomplete or excess slots')
    for value in (start[1], end[2]):
        require(re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}\.[0-9]{6}\+00:00', value), 'UTC format')
    committed = int(git('show', '-s', '--format=%ct', revision))
    require(committed < datetime.fromisoformat(start[1]).timestamp() < datetime.fromisoformat(end[2]).timestamp(),
            'chronology')
    return dict(start=start[1], end=end[2], revision=revision, slots_sha256=sha(path), levels=results)


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument('--register', action='store_true')
    choice.add_argument('--check-build', action='store_true')
    choice.add_argument('--publish', type=Path)
    args = parser.parse_args()
    if args.register:
        require(not PLAN.exists() and not EDIT.exists(), 'already registered')
        PLAN.write_bytes(encode(design()))
        EDIT.write_bytes(encode(registration()))
    elif args.check_build:
        require(PLAN.read_bytes() == encode(design()) and EDIT.read_bytes() == encode(registration()),
                'unbound source, image, registration or prior result')
    else:
        record = registration()
        if args.publish:
            require(not SLOTS.exists() and EDIT.read_bytes() == encode(record), 'publication exists')
            record['measured_delta'] = reduce_slots(args.publish)
            SLOTS.write_bytes(args.publish.read_bytes())
            EDIT.write_bytes(encode(record))
        else:
            revision = git('log', '-1', '--diff-filter=A', '--format=%H', '--',
                           str(SLOTS.relative_to(ROOT.parent))).decode().strip()
            require(re.fullmatch('[a-f0-9]{40}', revision) and
                    git('show', f'{revision}:{SLOTS.relative_to(ROOT.parent)}') == SLOTS.read_bytes(),
                    'unbound publication')
            record['measured_delta'] = reduce_slots(SLOTS)
            require(EDIT.read_bytes() == encode(record), 'reduction differs')
        for mib, data in record['measured_delta']['levels'].items():
            print(mib, data['eligible'], data['exposure'])
            for pitch, rows in data['cells'].items():
                for intensity, row in rows.items():
                    print(pitch, intensity, *(round(row[key] * 100, 2) for key in ('delta', 'sd', 'null', 'pad_delta')),
                          row['signal'], round(row['gap_us'], 3), row['dominant_blocks'])


if __name__ == '__main__':
    main()

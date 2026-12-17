#!/usr/bin/env python3
"""Usage: python3 -B replication.py [--register | --check-build | --publish]"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
from unittest.mock import patch

import exposure
from exposure import MATH, ROOT, encode, git, require, sha
from phase import parse_time
import strided

DIRECTORY = Path.home() / 'pt-data/codex-origami-ext/replication'
PLAN = ROOT / 'graph/origami/replication-plan.json'
EDIT = ROOT / 'graph/edits/codex-origami-ext-replication.json'
SLOTS = ROOT / 'graph/origami/replication.txt'
CONSTANTS = ROOT / 'graph/origami/constants-ext.json'
SOURCES = ('tools/origami_ext/replication.cpp', 'tools/origami_ext/replication.sh',
           'tools/origami_ext/replication.py', 'tools/origami_ext/strided.cpp',
           'tools/origami_ext/strided.py', 'tools/origami_ext/exposure.py', 'tools/origami_ext/phase.py',
           'graph/origami/exposure-plan.json', 'graph/origami/constants-ext.json',
           'graph/edits/codex-origami-ext-strided.json', 'orchestration/gpu-lock.sh',
           'bench/gfx1201/gpu_busy_check.sh')


def design():
    original = json.loads(strided.RECORD.read_bytes())['design']
    previous = json.loads(exposure.PLAN.read_bytes())
    columns = ('private_mib', 'useful_pitch_bytes', 'rows', 'groups', 'chunk_bytes')
    cases = [dict(zip(columns, fields, strict=True))
             for fields in zip(*(original[name] for name in columns), strict=True)]
    for case in cases:
        case['vectors_per_step_per_lane'], remainder = divmod(case['rows'] * case['chunk_bytes'], 256 * 16)
        require(not remainder and case['rows'] * case['groups'] * case['useful_pitch_bytes'] ==
                case['private_mib'] << 20, 'inconsistent geometry')
    return dict(source_sha256={name: sha(ROOT / name) for name in SOURCES},
                executable_sha256=sha(DIRECTORY / 'replication'), assembly_sha256=sha(DIRECTORY / 'isa.txt'),
                cases=cases, threads=256, pad_bytes=[0, 128], blocks=7, warm=2, launches=4,
                arms=previous['arms'], masks=[31, 0, 0], extra_flops_per_byte=MATH,
                rounds_per_16byte_vector=[2 * intensity for intensity in MATH], order=previous['order'],
                signal='g=mean(aligned)-mean(spread) per block. Require 6/7 positive gaps, '
                       'median(g/mean(spread)) above both its sample SD and median(abs(spread2/spread1-1)), '
                       'and median(g-abs(g_pad)) above the sample SD of that residual.',
                eligibility=previous['eligibility'].replace('BOTH', 'ALL THREE'),
                admission=previous['admission'].replace('both pitches', 'all three pitches'),
                scope='One exploratory private acquisition after S4. All six zero-math signals required '
                      'for a qualitative private replication. No shared panel, no coefficient replication, '
                      'no refit, repeat, pitch selection, GEMM extrapolation or rescoring.')


def registration():
    published = strided.published()
    excess = json.loads(CONSTANTS.read_bytes())['address_phase']
    source = json.loads(strided.RECORD.read_bytes())['predicted_delta']
    rows = []
    cases = json.loads(PLAN.read_bytes())['cases']
    for case, start, target in zip(cases, source['unpad_C_spread_times31'],
                                   source['unpad_C_aligned_times31'], strict=True):
        size = case['private_mib']
        price = excess['mall_excess' if size == 32 else 'dram_excess']
        require(price == published['levels'][size]['admitted'], 'unbound phase excess')
        rows.append(dict(pitch=case['useful_pitch_bytes'], size_mib=size, spread_C_x31=start,
                         aligned_C_x31=target, zero_math_service_pct=100 * price * (target - start) /
                         (31 + start * price)))
    return dict(schema='origami-ext-private-check/1',
                edit_ops=['cut(StaggerU -> K_START_SPREAD)', 'test_rewire(MemoryService -> ExposedService)'],
                nodes=['StaggerU', 'K_START_SPREAD', 'MemoryService', 'ComputeService', 'ExposedService'],
                edges=['K_START_SPREAD -> miss start concentration -> memory service',
                       'max(MemoryService,ComputeService) -> ExposedService'],
                regime='Exploratory gfx1201 private reader only, S3 geometries and S4 gates. '
                       'New ISA and order after a null. High-demand prices applied irrespective of demand.',
                predicted_delta=dict(plan_sha256=sha(PLAN), model='371a329f7b6', cases=rows,
                                     path='aligned/spread=(1+excess*C_aligned)/(1+excess*C_spread) '
                                          'before overlap; strict max hides the gap if arithmetic dominates.',
                                     hypothesis='128 FLOP/B dominates. Test the same zero at 16 FLOP/B '
                                                'only if eligible at all three pitches of that size.',
                                     pad_pct=0, compute_dominant_pct=0, exposed_fraction=0),
                measured_delta=None, evidence=['graph/origami/replication-plan.json:cases,admission',
                    'tools/origami_ext/replication.cpp:private_reader,experiment',
                    'tools/origami_ext/exposure.py:contrast,level', 'tools/origami_ext/replication.py:reduce_slots'])


def check_registration(revision):
    for path, expected in ((PLAN, PLAN.read_bytes()), (EDIT, encode(registration()))):
        require(git('show', f'{revision}:{path.relative_to(ROOT.parent)}') == expected, 'not registered')
    require(git('merge-base', '--is-ancestor', revision, 'HEAD') == b'', 'wrong branch')
    require(json.loads(PLAN.read_bytes())['source_sha256'] == {name: sha(ROOT / name) for name in SOURCES},
            'source changed')


def level(cells):
    pitches = sorted({pitch for pitch, pad, intensity in cells})
    require(len(pitches) == 3, 'incomplete level')
    with patch.object(exposure, 'PITCH', pitches):
        result = exposure.level(cells)
    result['private_controls'] = sum(int(rows[0]['signal']) for rows in result['cells'].values())
    return result


def reduce_slots(path):
    lines = iter(path.read_bytes().decode('ascii').splitlines())

    def expect(text):
        require(next(lines, None) == text, 'expected ' + text)

    start = next(lines, '').split(' ')
    require(len(start) == 4 and start[0] == 'start' and start[3] == sha(PLAN) and
            re.fullmatch('[a-f0-9]{40}', start[2]), 'unbound start')
    revision = start[2]
    check_registration(revision)
    expect('device gfx1201 32 70226015 70226015 2520000 1259000 8388608')
    groups = {}
    for case in json.loads(PLAN.read_bytes())['cases']:
        pitch = case['useful_pitch_bytes']
        cells = groups.setdefault(case['private_mib'], {})
        geometry = f"{pitch} {case['rows']} {case['groups']} {case['chunk_bytes']}"
        for pad in (0, 128):
            for intensity in MATH:
                for arm in range(3):
                    expect(f'verified {geometry} {pad} {intensity} {arm}')
            for block in range(7):
                for position in range(3):
                    intensity = MATH[(position + block) % 3]
                    samples = [[], [], []]
                    for slot in range(6):
                        arm = (min(slot, 5 - slot) + block + position) % 3
                        label, time = next(lines, '').rsplit(' ', 1)
                        require(label == f'slot {pitch} {pad} {block} {intensity} {slot} {arm}',
                                'malformed slot')
                        samples[arm].append(parse_time(time))
                    cells.setdefault((pitch, pad, intensity), []).append(samples)
    expect('complete')
    end = next(lines, '').split(' ')
    require(len(end) == 4 and end[:2] == ['idle', 'rc=0'] and end[3] == sha(PLAN) and
            next(lines, None) is None, 'incomplete or excess slots')
    for value in (start[1], end[2]):
        require(re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}\.[0-9]{6}\+00:00', value), 'UTC format')
    committed = int(git('show', '-s', '--format=%ct', revision))
    require(committed < datetime.fromisoformat(start[1]).timestamp() < datetime.fromisoformat(end[2]).timestamp(),
            'chronology')
    results = {size: level(cells) for size, cells in groups.items()}
    require(set(results) == {32, 256}, 'wrong sizes')
    return dict(start=start[1], end=end[2], revision=revision, slots_sha256=sha(path), levels=results,
                all_private_controls=all(item['private_controls'] == 3 for item in results.values()))


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument('--register', action='store_true')
    choice.add_argument('--check-build', action='store_true')
    choice.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    raw = DIRECTORY / 'slots.txt'
    if args.register:
        require(not any(path.exists() for path in (PLAN, EDIT, SLOTS, raw)), 'already registered')
        PLAN.write_bytes(encode(design()))
        EDIT.write_bytes(encode(registration()))
        return
    record = registration()
    if args.check_build or args.publish:
        require(not SLOTS.exists() and PLAN.read_bytes() == encode(design()) and
                EDIT.read_bytes() == encode(record), 'unbound inputs or prior publication')
        if args.check_build:
            require(not raw.exists(), 'acquisition already attempted')
            check_registration('HEAD')
            return
        record['measured_delta'] = reduce_slots(raw)
        SLOTS.write_bytes(raw.read_bytes())
        EDIT.write_bytes(encode(record))
    else:
        name = str(SLOTS.relative_to(ROOT.parent))
        published = git('log', '-1', '--diff-filter=A', '--format=%H', '--', name).decode().strip()
        require(re.fullmatch('[a-f0-9]{40}', published) and git('show', f'{published}:{name}') == SLOTS.read_bytes(),
                'unbound publication')
        record['measured_delta'] = reduce_slots(SLOTS)
        require(EDIT.read_bytes() == encode(record), 'reduction differs')
    for size, data in record['measured_delta']['levels'].items():
        print(size, 'private controls', data['private_controls'], 'eligible', data['eligible'],
              'exposure', data['exposure'])
        for pitch, rows in data['cells'].items():
            for intensity, row in rows.items():
                print(pitch, intensity, *(round(row[key] * 100, 2) for key in ('delta', 'sd', 'null', 'pad_delta')),
                      row['signal'], round(row['gap_us'], 3), row['dominant_blocks'])


if __name__ == '__main__':
    main()

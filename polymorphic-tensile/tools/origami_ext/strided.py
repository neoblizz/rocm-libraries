#!/usr/bin/env python3
"""Usage: python3 polymorphic-tensile/tools/origami_ext/strided.py [--new RAW]"""

import argparse
import hashlib
import json
import statistics as stats
from pathlib import Path

from phase import parse_time

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / 'graph/edits/codex-origami-ext-strided.json'
RAW = ROOT / 'graph/origami/strided.txt'
RECORD_SHA = 'a7f8af0157dcd9d024d63d1f52484ea5d97a04d5a3a57e14fd8de29747474593'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(path, record):
    design, forecast = record['design'], record['predicted_delta']
    if digest(Path(__file__).with_suffix('.cpp')) != design['source_sha256']:
        raise ValueError('probe source differs')
    stream = iter(path.read_bytes().decode('ascii').splitlines())

    def expect(label):
        if next(stream, None) != label:
            raise ValueError('missing or malformed: ' + label)

    expect('device gfx1201 32 70226015 70226015 2520000 1259000 8388608')
    cells, levels = {}, {}
    for index, pitch in enumerate(design['useful_pitch_bytes']):
        rows, groups, chunk, size = (design[key][index] for key in
                                      ('rows', 'groups', 'chunk_bytes', 'private_mib'))
        cell = cells[pitch] = {}
        for pad in design['pad_bytes']:
            for shared in design['shared_second_panel']:
                for mask in (0, 31):
                    expect(f'verified {pitch} {rows} {groups} {chunk} {pad} {shared} {mask}')
                ratios, null, means = [], [], {0: [], 31: []}
                for block in range(7):
                    readings = {0: [], 31: []}
                    for slot in range(4):
                        mask = 0 if (slot in (1, 2)) != bool(block % 2) else 31
                        label, value = next(stream, '').rsplit(' ', 1)
                        if label != f'slot {pitch} {pad} {shared} {block} {slot} {mask}':
                            raise ValueError('malformed block')
                        readings[mask].append(parse_time(value))
                    for mask in (0, 31):
                        means[mask].append(stats.mean(readings[mask]))
                    ratios.append(means[0][-1] / means[31][-1])
                    null.append(abs(readings[31][1] / readings[31][0] - 1))
                cell[pad, shared] = dict(ratio=stats.median(ratios), sd=stats.stdev(ratios),
                                         null=stats.median(null), aligned_us=stats.median(means[0]),
                                         spread_us=stats.median(means[31]))
        level = levels.setdefault(size, {'private': 0, 'shared': 0, 'excess': []})
        for shared, name in enumerate(('private', 'shared')):
            trial = cell[0, shared]
            ratio = trial['ratio']
            trial['control'] = cell[128, shared]['ratio'] - 1
            trial['pass'] = ratio - 1 > max(trial['sd'], trial['null'], abs(trial['control']))
            level[name] += int(trial['pass'])
            if not shared:
                denom = (forecast['unpad_C_aligned_times31'][index] -
                         ratio * forecast['unpad_C_spread_times31'][index]) / 31
                if denom > 0:
                    level['excess'].append((ratio - 1) / denom)
        cells[pitch] = {f'{pad}:{shared}': summary for (pad, shared), summary in cell.items()}
    expect('complete')
    expect('idle')
    if next(stream, None) is not None:
        raise ValueError('extra data')
    for level in levels.values():
        passed = level['private'] == 3 and level['shared'] >= 2 and len(level['excess']) == 3
        level['admitted'] = stats.median(level['excess']) if passed else 0.0
    return dict(levels=levels, cells=cells, slots_sha256=digest(path))


def published():
    if digest(RECORD) != RECORD_SHA:
        raise ValueError('unbound strided publication')
    record = json.loads(RECORD.read_bytes())
    if not record['measured_delta'] or digest(RAW) != record['measured_delta']['slots_sha256']:
        raise ValueError('unbound strided acquisition')
    result = summarize(RAW, record)
    for size, key in ((32, 'mall_excess'), (256, 'dram_excess')):
        if result['levels'][size]['admitted'] != record['measured_delta'][key]:
            raise ValueError('inconsistent published price')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--new', type=Path, help='unpublished acquisition only')
    args = parser.parse_args()
    reduced = summarize(args.new, json.loads(RECORD.read_bytes())) if args.new else published()
    print(json.dumps(reduced, indent=2, allow_nan=False))

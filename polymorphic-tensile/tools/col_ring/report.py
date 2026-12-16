#!/usr/bin/env python3
"""Usage: report.py [--archive] [--detail]. No GPU. --archive requires complete local raw logs."""

import argparse
import json
import math
import re
from statistics import fmean, median, stdev

from evidence import HASH, Trace, binding, check_manifest, load
from layout import CELLS, RECORD, SQUARE
from panel import digest, ensure


PARTS = {RECORD: tuple(CELLS)[:5], RECORD.with_stem(RECORD.stem + '_controls'): tuple(CELLS)[5:]}
PUBLISHED = {
    'ring': ('11bddd4db00eef757135c176273ad2b8b7c7aeff04cb8e5c96b9f406260ffa7f',
             '0185303df9f5d3a79c0db309931e505e9292b0b7eab7f0a513e52fa300e3c1e7'),
    'square': ('c788853b7e94dff5846936725946686a375d0707ec352c37e9f4586515f66e82',
               'b0feb22090f184a0031f049912202e1beea0583a4fa3ddc52ebe5199959de0b7'),
}


def save_record(record):
    validate(record)
    for path, names in PARTS.items():
        part = dict(record, cells={name: record['cells'][name] for name in names})
        path.write_text(json.dumps(part, indent=1, sort_keys=True) + '\n')


def read_record():
    cells = {}
    envelope = None
    for path, names in PARTS.items():
        part = load(path.read_text())
        ensure(part['cells'].keys() == set(names), 'missing or moved cells')
        cells.update(part.pop('cells'))
        ensure(envelope is None or part == envelope, 'mismatched panel provenance')
        envelope = part
    return dict(envelope, cells=cells)


def collect():
    from run import RAW, fingerprint, read_gate

    manifest, build = fingerprint()
    cells = {}
    ensure(set(path.name for path in RAW.iterdir()) == CELLS.keys(), 'raw cell inventory')
    for name, case in CELLS.items():
        folder = RAW / name
        gate = read_gate(name, manifest[str(case.index)], build)
        chunks = []
        files = {'A.log', 'C.log', 'R.log', 'verify.log', 'gate.json'}
        for chunk in range(case.locks):
            path = folder / f'chunk{chunk}.log'
            commitment = path.with_suffix('.sha256')
            files.update([path.name, commitment.name])
            raw = path.read_text()
            ensure(commitment.read_text() == digest((build + raw).encode()) + '\n', 'chunk commitment')
            chunks.append(raw.splitlines())
        ensure(files == set(path.name for path in folder.iterdir()), 'missing or unexpected raw log')
        cells[name] = dict(probes=gate['probes'], verify=gate['verify'].splitlines(), chunks=chunks)
    return dict(manifest=manifest, build=build, device=gate['device'], cells=cells)


def validate(record):
    ensure(set(record) == {'build', 'device', 'manifest', 'cells'}, 'envelope')
    ensure(re.fullmatch(HASH, record['build']) and isinstance(record['device'], str), 'environment')
    check_manifest(record['manifest'])
    expected = PUBLISHED['square' if SQUARE else 'ring']
    ensure((record['build'], digest(json.dumps(record['manifest'], sort_keys=True).encode())) == expected,
           'unrecognized published build or manifest')
    ensure(record['device'] == 'DEVICE gfx1201 32 70226015 70226015 2520000', 'unrecognized published device')
    ensure(record['cells'].keys() == CELLS.keys(), 'incomplete problem panel')
    validated = {}
    for name, case in CELLS.items():
        cell = record['cells'][name]
        ensure(set(cell) == {'probes', 'verify', 'chunks'} and len(cell['chunks']) == case.locks, 'incomplete cell')
        item = record['manifest'][str(case.index)]
        probes = cell['probes']
        ensure(set(probes) == set('ACR'), 'missing probe')
        for arm, probe in probes.items():
            ensure(set(probe) == {'binding', 'packet', 'validation'} and probe['binding'] == binding(case, item, arm)
                   and probe['packet'] == case.packet(arm).hex(), 'probe path')

        def transcript(lines, stage):
            ensure(isinstance(lines, list) and all(isinstance(line, str) and '\n' not in line for line in lines),
                   'record framing')
            return Trace('\n'.join(lines) + '\n', name, item, stage, record['device'])

        gates, _ = transcript(cell['verify'], 'verify').replay(None, probes)
        samples = []
        for chunk, lines in enumerate(cell['chunks']):
            _, rows = transcript(lines, 'bench').replay(chunk, probes)
            samples.extend(rows)
        validated[name] = gates, samples
    return validated


def interval(ratios):
    ordered = sorted(ratios)
    count = len(ordered)
    rank, tail = 0, 0
    while 40 * (tail + math.comb(count, rank)) <= 2**count:
        tail += math.comb(count, rank)
        rank += 1
    ensure(rank, 'too few blocks')
    return ordered[rank-1], ordered[count-rank]


def ratio(test, reference):
    return 100 * (test / reference - 1)


def contrast(samples, test, reference):
    pairs, means, positions = [], [], []
    by_position = {(arm, slot): [] for arm in (test, reference) for slot in range(8)}
    for offset in range(0, len(samples), 8):
        block = samples[offset:offset+8]
        slots = {arm: [slot for _, slot, current, _ in block if arm == current] for arm in (test, reference)}
        def center(arm, function):
            return fmean(function(block[position][3]) for position in slots[arm])
        pairs.append(ratio(center(test, median), center(reference, median)))
        means.append(ratio(center(test, fmean), center(reference, fmean)))
        positions.append(slots[test][0] < slots[reference][0])
        for _, slot, arm, times in block:
            if arm in slots:
                by_position[arm, slot].append(median(times))
    matched = [ratio(median(by_position[test, slot]), median(by_position[reference, slot])) for slot in range(8)]
    locks = [median(pairs[offset:offset + 8]) for offset in range(0, len(pairs), 8)]
    return dict(value=median(pairs), limits=interval(pairs), sd=stdev(pairs), absolute=median(map(abs, pairs)),
                mean=fmean(pairs), positive=sum(value > 0 for value in pairs), event=median(means),
                matched=median(matched), locks=locks,
                order=[median(value for value, first in zip(pairs, positions, strict=True) if first == state)
                       for state in (True, False)])


def verdict(result, null):
    floor = null['sd']
    lower, upper = result['limits']
    sign = 'loss' if lower > 0 else 'gain' if upper < 0 else 'unresolved'
    if floor > 1 or abs(null['value']) > floor:
        return 'noisy'
    if -floor <= lower and upper <= floor:
        return 'tie' if sign == 'unresolved' else 'inside/' + sign
    return sign


def summarize(record, detail):
    panel = validate(record)
    print(record['device'], 'build', record['build'])
    if SQUARE:
        print('Square panel: C=F (band cap), R=T (band cap and tile transpose)')
    print('name blocks A_us N/A_med N/A_abs N/A_sd C/A R/C R/A [95%] verdict A_bad_elts')
    for name, (gates, samples) in panel.items():
        blocks = len(samples) // 8
        stats = {pair: contrast(samples, *pair) for pair in ('NA', 'CA', 'RC', 'RA')}
        latency = median(median(times) for _, _, arm, times in samples if arm == 'A')
        null, test = stats['NA'], stats['RA']
        lower, upper = test['limits']
        print(f"{name} {blocks} {latency:.2f} {null['value']:+.3f} {null['absolute']:.3f} {null['sd']:.3f} "
              f"{stats['CA']['value']:+.3f} {stats['RC']['value']:+.3f} {test['value']:+.3f} "
              f"[{lower:+.3f},{upper:+.3f}] {verdict(test, null)} {gates['columns']['A'][0]}")
        if detail:
            for pair, info in stats.items():
                print(pair, 'interval,mean,sd,slower,eventmean,position,order,locks:',
                      ' '.join(f'{value:+.3f}' for value in [*info['limits'], info['mean'], info['sd'],
                               info['positive'], info['event'], info['matched'], *info['order'], *info['locks']]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', action='store_true')
    parser.add_argument('--detail', action='store_true')
    args = parser.parse_args()
    if args.archive:
        save_record(collect())
    summarize(read_record(), args.detail)

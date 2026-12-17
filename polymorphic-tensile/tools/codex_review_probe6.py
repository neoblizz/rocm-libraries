#!/usr/bin/env python3
"""Usage: tools/codex_review_probe6.py ACQUISITION CONSTANTS. CPU replay of the registered MI300X probe."""

import argparse
from math import hypot, isclose
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from codex_review_history6 import ROOT, blob, encode, git, parse, require, sha


ORIGINAL = '59a2510d33042dc1050509354b05b1d2b773279f'
REGISTER = 'a493078a3d0904b51a1d0ef449d35902101f4957'
PLAN = 'ab0ee44143b5f1fc4db0b46a4bd50286298fa49da1db515da691cd8576ed4368'
FOLDER = 'graph/origami/demand/'
PITCHES = (4096, 8192, 16384)
SIZES = (19, 152, 1216)


def direction(series, threshold):
    require(series.shape == (9,) and np.isfinite(series).all() and 0 <= threshold < np.inf, 'invalid contrast')
    if abs(np.median(series)) <= threshold:
        return 0
    return int(np.count_nonzero(series > 0) >= 8) - int(np.count_nonzero(series < 0) >= 8)


def point(blocks, size, burst, intensity):
    """Reduce the two mirrors only after grouping by block, intensity and arm."""
    arms = [[block['slots'][burst, intensity, arm] for arm in range(5)] for block in blocks]
    samples = np.array([[[item['us'] for item in pair] for pair in block] for block in arms])
    require(samples.shape == (9, 5, 2) and np.isfinite(samples).all() and samples.min() > 0, 'probe support')
    spread, aligned, padded, control, hot = samples.mean(axis=2).T
    mirror = np.ptp(samples, axis=2) / 2
    pad = control - padded
    gap = aligned - spread - pad
    pad_floor = max(pad.std(ddof=1), np.median(padded) / 100, np.median(mirror[:, 2:4].max(axis=1)))
    floor = max(gap.std(ddof=1), np.median(spread) / 100, abs(np.median(pad)), np.median(mirror[:, :4].max(axis=1)))
    veto = direction(pad, pad_floor)
    clocks = np.array([sum(item['mhz'] for item in block[4]) / 2 for block in arms])
    hardware = [item for block in arms for pair in block for item in pair]
    return dict(relative=gap / spread, gap=gap, floor=floor, pad=veto,
                sign=0 if veto else direction(gap, floor), spread=spread, aligned=aligned, hot=hot,
                lower=min(item['lo'] for item in hardware), upper=max(item['hi'] for item in hardware),
                physical=2 * (size << 20) * intensity / (77824 * clocks), clocks=clocks)


def evaluate(blocks, size):
    low, high = (point(blocks, size, burst, 0) for burst in (1, 4))
    loaded = point(blocks, size, 4, 384)
    differences = high['relative'] - low['relative']
    threshold = max(differences.std(ddof=1),
                    hypot(*(item['floor'] / np.median(item['spread']) for item in (low, high))))
    separated = low['upper'] <= 2 * high['lower']
    physical = loaded['physical']
    extra = loaded['hot'] - high['hot']
    issue = np.array([block['issue_mhz'] for block in blocks])
    dominated = ((np.abs(extra / physical - 1) <= .25) & (np.abs(issue / loaded['clocks'] - 1) <= .25)
                 & (np.maximum(high['aligned'], high['spread']) < np.minimum(extra, physical))
                 & (extra <= np.minimum(loaded['spread'], loaded['aligned'])))
    ratio = None
    if loaded['sign'] == high['sign'] == 1 and dominated.sum() >= 8:
        value = np.median(loaded['gap']) / np.median(high['gap'])
        if 0 < value <= 1:
            ratio = float(value)
    return dict(low=low['sign'], high=high['sign'], pressure=direction(differences, threshold) if separated else 0,
                separation=separated, clean=not (low['pad'] or high['pad']), xcd_max=high['upper'],
                first=np.median(low['relative']), last=np.median(high['relative']), ratio=ratio,
                dominant=int(dominated.sum()))


def qualify(cells, name):
    signs = [cell[name] for cell in cells]
    return signs.count(1) >= 2 and -1 not in signs


def endpoints(cells):
    if not (all(cell['clean'] and cell['separation'] for cell in cells)
            and qualify(cells, 'high') and qualify(cells, 'pressure')):
        return None
    spread = (32 * np.sum(np.bincount(np.arange(304) % 32) ** 2) / 304**2 - 1) / 31
    low = qualify(cells, 'low')
    first = float(np.median([cell['first'] for cell in cells]) / (1 - spread)) if low else 0.0
    last = float(np.median([cell['last'] for cell in cells]) / (1 - spread))
    return dict(b1=first, b4=last, low_admitted=low) if last >= first >= 0 else None


def replay(blocks):
    require(set(blocks) == {(size, pitch) for size in SIZES for pitch in PITCHES}, 'window support')
    levels = {size: [evaluate(blocks[size, pitch], size) for pitch in PITCHES] for size in SIZES}
    small = levels[19]
    probe = [point(blocks[19, pitch], 19, 4, 0) for pitch in PITCHES]
    diagnostic = qualify(small, 'high') and all(not item['pad'] and item['upper'] < 64 for item in probe)
    mall, hbm = endpoints(levels[152]), endpoints(levels[1216])
    ratios = [cell['ratio'] for size in SIZES[1:] for cell in levels[size]]
    exposure = float(np.median(ratios)) if mall and hbm and None not in ratios else None
    return levels, dict(mall=mall, hbm=hbm, exposure=exposure), diagnostic


def compare(expected, actual):
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and expected.keys() == actual.keys(), 'constant names')
        for name, value in expected.items():
            compare(value, actual[name])
    elif isinstance(expected, float):
        require(isinstance(actual, float) and isclose(expected, actual, rel_tol=1e-12, abs_tol=1e-15), 'constant drift')
    else:
        require(expected is actual, 'admission drift')


def compatibility():
    git('merge-base', '--is-ancestor', ORIGINAL, REGISTER)
    old = parse(blob(ORIGINAL, FOLDER + 'probe-plan.json'))
    new = parse(blob(REGISTER, FOLDER + 'probe-plan.json'))
    refusal = parse(blob(REGISTER, FOLDER + 'refused.json'))
    receipt = refusal['receipt']
    require(receipt['pins']['registration'] == ORIGINAL and receipt['pins']['index'] == 0
            and receipt['pins']['plan_sha256'] == sha(encode(old)) and receipt['rc'] == 1
            and receipt['outcome'] == 'failed' and receipt['stdout_sha256'] == sha(b'')
            and refusal['classification'] == 'loader_refusal_before_main', 'original attempt')
    first, second = refusal['original'], refusal['replacement']
    require(first['requires_c23'] and not second['requires_c23'] and first['sections'] == second['sections']
            and first['isa'] == second['isa'] == old['isa'] and first['image'] == old['image']
            and first['reader'] == old['reader'] and sha(encode(new)) == PLAN
            and encode(new) == encode(old | dict(image=second['image'], reader=second['reader'])),
            'unregistered change beyond loader fix')


def verify(data, constants):
    compatibility()
    data, constants = (git('rev-parse', '--verify', revision + '^{commit}') for revision in (data, constants))
    for earlier, later in ((REGISTER, data), (data, constants), (constants, 'origin/pt/codex-demand')):
        git('merge-base', '--is-ancestor', earlier, later)
    require(REGISTER != data and data != constants, 'expected separate receipt and constant commits')
    plan = blob(REGISTER, FOLDER + 'probe-plan.json')
    raw = blob(data, FOLDER + 'reader.json')
    document = parse(raw)
    require(sha(plan) == PLAN and raw == blob(constants, FOLDER + 'reader.json'), 'plan or acquisition drift')
    with TemporaryDirectory() as directory:
        for filename in ('guard.py', 'probe.py'):
            code = blob(REGISTER, 'tools/demand/' + filename)
            require(sha(code) == parse(plan)['source'][filename], 'unregistered parser')
            (Path(directory) / filename).write_bytes(code)
        sys.path.insert(0, directory)
        try:
            import probe
            probe.ROOT = ROOT
            _, blocks, profiles = probe.verified(document, REGISTER, parse(plan))
            require(probe.guard.stamp(document[-1]['receipt']['ended']) < probe.revision_time(data) + 1,
                    'acquisition after publication')
        finally:
            sys.path.pop(0)
    reported = parse(blob(constants, FOLDER + 'constants.json'))
    require(reported['registration'] == REGISTER and reported['acquisition'] == data
            and reported['receipt_sha256'] == sha(raw), 'wrong evidence')
    levels, admitted, diagnostic = replay(blocks)
    compare(admitted, reported['admitted'])
    require(diagnostic is reported['l2_candidate'], 'L2 decision')
    for size, cells in levels.items():
        for pitch, cell in zip(PITCHES, cells, strict=True):
            record = reported['cells'][f'{size}:{pitch}']
            require((cell['low'], cell['high'], cell['pressure'], cell['dominant']) ==
                    tuple(record[name]['direction'] for name in ('1:0', '4:0', 'pressure'))
                    + (record['4:384']['dominant_blocks'],), 'support or sign drift')
    return dict(windows=len(document), dual_pmc_windows=len(profiles), admitted=admitted, l2_candidate=diagnostic,
                started=document[0]['receipt']['started'], ended=document[-1]['receipt']['ended'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('acquisition')
    parser.add_argument('constants')
    args = parser.parse_args()
    print(encode(verify(args.acquisition, args.constants)).decode(), end='')

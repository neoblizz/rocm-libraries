#!/usr/bin/env python3
"""Usage: codex_review_colgraph.py R51 R57/square [--rev dd2e39bda05] (offline edit and provenance checks)."""

import argparse
from functools import lru_cache
import json
from math import log2
from pathlib import Path
import re
import subprocess

from codex_review_evidence import ROOT
from codex_review_library import unique
from codex_review_queue import require
from codex_review_ring import CASES, contrast, panel, replay


@lru_cache(maxsize=None)
def text(revision, filename):
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{filename}'], cwd=ROOT, text=True)


def square_map(across, bands, width, phases):
    require(width in (2, 8) and width <= phases and across % width == bands % width == 0, 'incomplete square')
    visited, shifts = set(), {}
    for source in range(across * bands):
        band, local = divmod(source, across * width)
        old_row, lane = divmod(local, width)
        old_column = width * band + lane
        mask = (old_row ^ old_column) & (width - 1)
        row, column = old_row ^ mask, old_column ^ mask
        expected = ((old_row // width) * width + lane, band * width + old_row % width)
        require((row, column) == expected and row < across and column < bands, 'tile image')
        require((row ^ column) & (width - 1) == mask, 'not an involution')
        require(row % width == source % width, 'not column safe')
        visited.add((row, column))
        shift = (old_column % phases - row % width) % phases
        require(shifts.setdefault(source // width**2, shift) == shift, 'nonuniform phase change')
    require(len(visited) == across * bands, 'collision')
    return len(visited)


def estimates(row, stats, null):
    lower, upper = stats[2:4]
    floor = null[5]
    label = 'loss' if lower > 0 else 'gain' if upper < 0 else 'unresolved'
    if max(abs(lower), abs(upper)) <= floor:
        label = 'tie' if label == 'unresolved' else 'inside/' + label
    if floor > 1 or abs(null[0]) > floor:
        label = 'noisy'
    require(row['verdict'] == label and abs(row['measured_delta_pct'] - stats[0]) < 5.01e-9, 'measured delta')
    require(abs(row['paired_sd_pp'] - stats[5]) < 5.01e-7 and
            all(abs(actual - expected) < 5.01e-7 for actual, expected in
                zip(row['ci95_pct'], (lower, upper), strict=True)), 'interval or SD')


def check(root, revision, square, priors):
    items, cells = panel(root, revision, square)
    edits = ('band', 'square') if square else ('ring',)
    freeze = '69643e459ce' if square else '7bbfe913e27'
    rows = {}
    for edit in edits:
        record = json.loads(text(revision, f'graph/edits/codex-col-parity-{edit}.json'), object_pairs_hook=unique)
        require(record['prediction']['commit'] == freeze, 'wrong prediction')
        require([row['cell'] for row in record['measurements']] == list(cells), 'wrong cell frame')
        rows[edit] = {row['cell']: row for row in record['measurements']}
    count = 0
    for name, cell in cells.items():
        pin, dtype, height, width, depth, _ = CASES[name]
        item = items[pin]
        bad, blocks = replay(root, name, item, cell, square)
        null, baseline, incremental, overall = [contrast(blocks, pair) for pair in ('NA', 'CA', 'RC', 'RA')]
        tile_m, tile_n, _ = item['shape']
        across, bands = height // tile_m, width // tile_n
        period = depth * (2 if dtype == 'hh' else 1)
        effective = min(32, period // 256)
        phases, cap = min(across, effective), min(8, bands)
        if square:
            count += square_map(across, bands, cap, effective)
            prior = priors[name]
            ratio = (1 + prior / 100) ** (log2(cap) / log2(phases))
            forecast = {'band': 100 * (ratio - 1), 'square': 100 * (1 / ratio - 1)}
            combined = 0
        else:
            priors[name] = baseline[0]
            control, = [line for line in text(freeze, 'notes/codex-col-parity.md').splitlines()
                        if re.match(rf'^\|{name}[^|]*\|{height},{width},{depth}\|{pin}\|', line)]
            prior = float(control.split('|')[4].split()[0].replace('−', '-'))
            step = 32 if pin in (10132, 10555) else 64 if pin == 10475 else 128
            forecast = {'ring': -1400 * (1 - (1 if pin == 10555 else 2) * step / depth) / item['loop'][0][0]}
            combined = (100 + prior) * (1 + forecast['ring'] / 100) - 100
        for edit in edits:
            row = rows[edit][name]
            geometry = dict(M=height, N=width, K=depth, index=pin, uid=str(item['uid']), MT=[tile_m, tile_n],
                            X=across, Y=bands, U_before_cap=effective, D=phases, b=cap, blocks=len(blocks),
                            incumbent_mapping=int(pin != 10475), incumbent_column_errors=bad, edited_column_errors=0)
            require(all(row[key] == value for key, value in geometry.items()), 'regime or gate count')
            estimates(row, baseline if edit == 'band' else incremental, null)
            require(abs(row['prior_C_over_A_pct'] - prior) < 5.01e-8 and
                    abs(row['predicted_delta_pct'] - forecast[edit]) < 5.1e-7, (name, 'forecast'))
            if edit == 'ring':
                estimates(row['control_C_vs_A'], baseline, null)
            if edit != 'band':
                estimates(row['vs_SU_on'], overall, null)
                require(abs(row['vs_SU_on']['predicted_delta_pct'] - combined) < 5.1e-7, 'combined')
            require(abs(row['noise_floor_pp'] - null[5]) < 5.01e-7 and abs(row['null_pct'] - null[0]) < 5.01e-7,
                    'noise or duplicate control')
            filename, interval = row['evidence'].split(':')
            first, last = map(int, interval.split('-'))
            fragment = '\n'.join(text(revision, filename).splitlines()[first - 1:last]).removesuffix(',')
            require(json.loads('{' + fragment + '}', object_pairs_hook=unique) == {name: cell}, 'misattribution')
    print(edits, 'verified edit rows', len(edits) * len(cells), 'distinct acquired cells', len(cells),
          'mapped tiles', count)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ring', type=Path)
    parser.add_argument('square', type=Path)
    parser.add_argument('--rev', default='dd2e39bda05')
    args = parser.parse_args()
    priors = {}
    check(args.ring, args.rev, False, priors)
    check(args.square, args.rev, True, priors)

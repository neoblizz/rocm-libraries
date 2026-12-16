#!/usr/bin/env python3
"""Usage: codex_review_tiershape.py MAG_REV — E0 necessary conditions on recorded split jumps; no fit."""

import argparse
from math import sqrt
from statistics import median

from codex_review_archive2 import keyed
from codex_review_corefolds import load
from codex_review_graphrows import Snapshot
from codex_review_mag_id import close
from codex_review_queue import require
from codex_review_tier3 import ARMS, price, problem
from codex_review_tierfit import MODES, SPLIT, UPPER, freeze_at
from codex_review_tierraw import RAW, RELEASE, probes_checked, timings
from codex_review_tierrecovery import ratios
from codex_review_tierscore import CELLS, check_ledger, fold_vectors, ledger


def interval(clock, arm, row, control, bound):
    split_noise = row['floor_pct'] / 100
    clamp_noise = control['floor_pct'] / 100
    central, low, high = [], [], []
    for split, clamp, baseline in zip(clock[arm], clock['uso1'], clock['base'], strict=True):
        require(split > split_noise * baseline and clamp > clamp_noise * baseline > 0, 'invalid uncertainty interval')
        central.append(split / clamp)
        low.append((split - split_noise * baseline) / (clamp + clamp_noise * baseline))
        high.append((split + split_noise * baseline) / (clamp - clamp_noise * baseline))
    require(len(central) == 4 and 0 < min(low) <= median(central) <= max(high), 'matched contrast coverage')
    return tuple(value / bound for value in (median(central), min(low), max(high)))


def curvature(values, wide):
    low, high = (1, 2) if wide else (0, 0)
    linear = 3 * values[4][low] - 2 * values[2][high] - values[8][high]
    root = 2 * sqrt(values[2][low]) + sqrt(values[8][low]) - 3 * sqrt(values[4][high])
    return linear, root


def check_pin(model, cell, mode, vector, clock, rows, key):
    control = rows[key, 'uso1']
    anchor = control['t_base_us'] if mode == 'anchored' else None
    trigger, estimate, _ = price(model, cell, 1, vector, anchor)
    duration = anchor or estimate
    launch = 1 / duration
    traffic = 8 * cell['M'] * cell['N'] / (640000 * duration)
    observed, computed = {}, {}
    for arm, split in ARMS.items():
        if split == 1:
            continue
        terms, base_time, _ = price(model, cell, split, vector, anchor)
        close(base_time, estimate, 'fixed background')
        bound, point = ratios(terms['E0'], trigger['E0'])
        factors = ((1 + (split - 1) * vector['split_wg_cost']) * (1 + launch * vector['launch_us'])
                   * (1 + split * traffic * vector['reduce_eff']))
        close(point / bound, factors, key)
        computed[split] = (factors,)
        observed[split] = interval(clock, arm, rows[key, arm], control, bound)
    require(max(curvature(computed, False)) < 1e-12, 'published curve violates derivation')
    gaps = [curvature(observed, wide) for wide in (False, True)]
    print(mode, key, 'P2/P4/P8', *(round(item[0], 6) for item in observed.values()), 'convex/root gaps central,widened',
          *(round(value, 6) for pair in gaps for value in pair))
    return observed[2], launch, traffic


def compare(mode, records):
    target = ('sp-f16-6144x64x10752', 10514)
    first, inverse_time, traffic = records[target]
    maximum = (1 + UPPER[0]) * (1 + inverse_time * UPPER[1]) * (1 + 2 * traffic * UPPER[2])
    print(mode, '10514 P2 central/low/high; single-point attainable interval', first, (1, maximum))
    for identity, (other, time_factor, byte_factor) in records.items():
        if identity == target:
            continue
        lower = min(1., inverse_time / time_factor) * min(1., traffic / byte_factor)
        upper = max(1., inverse_time / time_factor) * max(1., traffic / byte_factor)
        observed = first[0] / other[0]
        low, high = first[1] / other[2], first[2] / other[1]
        print(mode, '10514 /', identity, 'P2 model low/high, central, widened low/high',
              *(round(value, 6) for value in (lower, upper, observed, low, high)),
              'incompatible' if low > upper or high < lower else 'not excluded')


def audit(snapshot):
    original, source, plan, probes, fit, _ = freeze_at(snapshot)
    _, devices = probes_checked(original, plan, probes, RAW, RELEASE)
    complete = timings(original, plan, probes, RAW, devices, s2=True)
    rows, times = ledger(plan, complete, 'mean_us', False)
    check_ledger(plan, rows, keyed(source.csv(CELLS).values(), 'cell_id', 'arm'))
    with load(original) as model:
        backgrounds = fold_vectors(original, model)
        for mode in MODES:
            vector = backgrounds[mode] | fit['arms'][mode]['constants']
            require(min(vector[key] for key in SPLIT) >= 0, 'signed split vector')
            records = {}
            for key, clock in times.items():
                if not rows[key, 'uso1']['retained']:
                    continue
                pin = int(probes[key]['pin'])
                cell = problem(plan[key], probes[key])
                require(cell['batch'] == 1 and model.arch_of(cell)['dram_gbs'] == 640, 'traffic conversion')
                records[key, pin] = check_pin(model, cell, mode, vector, clock, rows, key)
            require(len(records) == 5, 'R60 frame')
            compare(mode, records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    audit(Snapshot(parser.parse_args().mag))

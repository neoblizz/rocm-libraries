#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.frontier [--write] (P20 stage calibration only)."""

import argparse
import math
from statistics import median

from ga3_10 import attribution, events
from ga3_10.contract import JOBS, PRICES
from ga3_10.frame import OUT, PARTS
from graph_origami.evidence import encode, parse, publish, require, sha, unique, verified
from perfwave9.protocol import plan


CAPTURE = '2bb7b2968c437c3c94692c156550ae8ae3dcb892'
PROFILE = OUT / 'refill.json'
CU = 304
CYCLES_PER_US = 2100
LAUNCH_CYCLES = 9900


def positive_integer(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def cohorts(groups, occupancy):
    require(positive_integer(groups) and positive_integer(occupancy), 'invalid resident grid')
    capacity = CU * occupancy
    return (groups + capacity - 1) // capacity


def price(cycles, tiles, occupancy, groups, parts, refill_us):
    """Add only the incremental refills on the resolved static MI300X incumbent."""
    require(positive_integer(parts) and parts in PARTS and groups == tiles * parts, 'unbound split grid')
    require(math.isfinite(cycles) and cycles > 0 and math.isfinite(refill_us) and refill_us >= 0, 'invalid cost')
    extra = cohorts(groups, occupancy) - cohorts(tiles, occupancy)
    increment = extra * refill_us * CYCLES_PER_US
    require(math.isfinite(cycles + increment), 'invalid total')
    return dict(total=cycles + increment, extra=extra, cycles=increment, occupancy=occupancy, groups=groups)


def intercept(tiles, last_entry_us, paid_us):
    """Within one single-resident elected body, no end-to-end timing inputs."""
    def terms(parts):
        rounds = cohorts(tiles * parts, 1)
        require(rounds > 1 and last_entry_us[parts] > 0 and paid_us[parts] > LAUNCH_CYCLES / CYCLES_PER_US,
                'need a preceding cohort and positive stage times')
        interval = last_entry_us[parts] / (rounds - 1)
        paid = (paid_us[parts] - LAUNCH_CYCLES / CYCLES_PER_US) / rounds
        return interval, paid

    early, late = terms(4), terms(8)
    observed, modeled = (2 * right - left for left, right in zip(early, late, strict=True))
    require(math.isfinite(observed - modeled), 'invalid stage intercept')
    return dict(interval=observed, paid=modeled, excess=observed - modeled)


def inputs():
    for path in (JOBS, PRICES, events.STAGES, events.REPEATS):
        verified(path, CAPTURE)
    jobs = parse(JOBS.read_bytes())['jobs']
    roster = unique((row['id'], (row, panel['kernels'][row['uid']])) for panel in (plan('AB'), plan('C'))
                    for row in panel['rows'] if row['id'] in jobs)
    require(roster.keys() == jobs.keys() and len(jobs) == 528, 'missing exposed launches')
    for case, (row, kernel) in roster.items():
        require(row['ga'] == 3 and row['arch'] == 'gfx942' and kernel['threads'] == jobs[case]['width']
                and all(row[key] == jobs[case][key] for key in ('uid', 'tiles', 'natural')), 'wrong calibration grid')
    return roster


def calibration(roster, stages, prices):
    sample = {}
    for case, measured in stages.items():
        row, kernel = roster[case]
        tiles = row['tiles']
        require(row['body'] == measured['body'] == prices[case]['body'], 'changed calibration body')
        if kernel['recipe']['size']['CUOccupancy'] != 1 or cohorts(4 * tiles, 1) == 1:
            continue
        entry = {parts: measured['arms'][str(parts)]['tail']['last_entry'] for parts in (4, 8)}
        main = {parts: prices[case]['arms'][str(parts)]['pre_service_us'] for parts in (4, 8)}
        sample[case] = intercept(tiles, entry, main)
    medians = {key: median(item[key] for item in sample.values()) for key in ('interval', 'paid', 'excess')}
    return dict(bodies=len(sample), positive=sum(item['excess'] > 0 for item in sample.values()),
                median_us=medians, sample_sha256=sha(encode(sample)))


def profile(write):
    roster = inputs()
    first, replicas, prices = map(attribution.index, (events.STAGES, events.REPEATS, PRICES))
    require(first.keys() == prices.keys() == roster.keys() and len(replicas) == 54, 'stage coverage')
    primary = calibration(roster, first, prices)
    repeated = calibration(roster, replicas, prices)
    require(primary['bodies'] == 223 and repeated['bodies'] == 21, 'unexpected intercept support')
    result = dict(schema='ga3-10/refill/1', capture=CAPTURE, derivation='notes/codex-ga3-10.md §5',
                  device='gfx942 MI300X 750W', cus=CU, cycles_per_us=CYCLES_PER_US, launch_cycles=LAUNCH_CYCLES,
                  calibration='P20, occupancy one, 4*tiles>304; 2*(I8-Q8)-(I4-Q4) per body; signed median',
                  primary=primary, replica_diagnostic=repeated, refill_us=primary['median_us']['excess'])
    publish(PROFILE, encode(result), write)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    print(profile(parser.parse_args().write)['primary'])

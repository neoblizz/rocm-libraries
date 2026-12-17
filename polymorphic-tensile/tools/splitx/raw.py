#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.raw (--write FINAL_ACCOUNTING | --at RAW_PIN [--measure MEASURE_PIN]).

Seal a completed P acquisition before applying any disposition or scoring.
Only the normal two-allocation path is automatic. Preserve other files for review.
"""

import argparse
from datetime import datetime, timedelta
from pathlib import Path
import time

from graph_origami.evidence import encode, publish, require, sha, verified
from splitx import scheduler
from splitx.audit import published
from splitx.primary import PERMIT, ROOT, acquired, contract
from splitx.protocol import approval_time, canonical, read, validate_clock, validate_pair


REALLOCATION = '45eb9e4e1f315c679d759a9b5379b1ab1078dd08'
BARE_SHA = '088696d706101812325deba8e5259982b30cf2ff6ce8020a123f7083ef9e1a4f'
RAW = ROOT / 'raw.json'
SCHEDULER_TICK = timedelta(seconds=1)
WORKSTATION_TICK = timedelta(microseconds=1)
DRIFT_BUDGET = SCHEDULER_TICK
TOLERANCE = SCHEDULER_TICK + WORKSTATION_TICK + DRIFT_BUDGET


def history(request, final):
    scheduler.vacant(request['vacant'])
    prior = request['submitted']
    first, queued = prior['jobs']
    _, last = final['jobs']
    start, end, check = last['started_utc'], last['ended_utc'], final['checked_utc']
    for value in (start, end, check):
        require(isinstance(value, str) and scheduler.stamp(value.removesuffix('Z')) == value, 'scheduler UTC')
    completed = queued | dict(state='COMPLETED', started_utc=start, ended_utc=end, exit_code='0:0')
    expected = prior | dict(active=0, entries=2 * len(request['scheduled_order']), directory='present',
                            checked_utc=check, jobs=[first, completed])
    require(prior['checked_utc'] <= start <= end <= check and encode(expected) == encode(final),
            'not the completed second allocation with every file; stop for review')
    return datetime.fromisoformat(end[:-1]) - datetime.fromisoformat(start[:-1])


def receipts(request, final, attempts, bound, until):
    duration = history(request, final)
    require([entry['begin']['id'] for entry in attempts] == sorted(bound), 'missing, extra or duplicate attempt')
    entries = {entry['begin']['id']: entry for entry in attempts}
    bare = [sha(encode(entries[case])) for case, item in bound.items() if item['lane'] == 'bare']
    require(sha(encode(sorted(bare))) == BARE_SHA, 'bare attempts changed since B18')
    order = [case for case, item in bound.items() if item['lane'] == 'scheduled']
    require(order == request['scheduled_order'] and len(order) == 9, 'different scheduled lane')
    device, wall = 0, approval_time(request['issued_utc'])
    for case in order:
        entry = entries[case]
        require(not entry['stderr'], 'review unrecognized diagnostic before publication')
        device = validate_pair(entry, bound[case], 0, device)
        wall = validate_clock(entry['end']['clock_brackets'], entry['begin'], device, wall, until)
    opening = entries[order[0]]['end']['clock_brackets'][0]
    closing = entries[order[-1]]['end']['clock_brackets'][1]
    lower = datetime.fromisoformat(closing['workstation_start']) - datetime.fromisoformat(opening['workstation_end'])
    require(timedelta(0) < lower <= duration + TOLERANCE, 'scheduled brackets exceed allocation duration')
    return dict(scheduler=duration // WORKSTATION_TICK, workstation_lower=lower // WORKSTATION_TICK,
                tolerance=TOLERANCE // WORKSTATION_TICK)


def archive(accounting=None, at=None, measure=None):
    require(bool(at) != bool(accounting) and (not measure or at), 'select either capture or replay')
    request = canonical(verified(ROOT / 'reallocation.json', REALLOCATION))
    published(REALLOCATION, PERMIT)
    *_, bound = contract()
    if at:
        until = published(at, REALLOCATION) + 1
        old = canonical(verified(RAW, at))
        final, attempts = old['accounting'], old['attempts']
    else:
        require(not (ROOT / 'measure.json').exists(), 'raw must precede the overlay')
        final, attempts = read(accounting), acquired(bound)
        until = time.time()
    elapsed_us = receipts(request, final, attempts, bound, until)
    data = dict(schema='polymorphic-tensile/splitx-raw/1', reallocation_pin=REALLOCATION,
                reallocation_sha256=sha(encode(request)), accounting=final, attempts=attempts, elapsed_us=elapsed_us)
    publish(RAW, encode(data), not at)
    if measure:
        require(measure != at, 'publish raw attempts separately')
        published(measure, at)
        measured = canonical(verified(ROOT / 'measure.json', measure))
        require(encode(measured['attempts']) == encode(attempts), 'overlay changed the raw attempts')
        print('P: all 21 attempts preserved through the overlay')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', type=Path, metavar='FINAL_ACCOUNTING')
    mode.add_argument('--at')
    parser.add_argument('--measure')
    args = parser.parse_args()
    archive(args.write, args.at, args.measure)

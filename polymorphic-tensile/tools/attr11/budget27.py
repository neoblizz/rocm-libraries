#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.budget27 [--write]. T27 pre-acquisition runner seal."""

import argparse
from datetime import datetime, timedelta

from attr11.suite27 import FROZEN, OUT
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


SEAL = OUT / 'budget.json'
RUNNER = 'tools/attr11/run27.py'
CHECK = 'tools/attr11/budget27.py'
FORECAST_PIN = '6f68f2f94d0d11cddc2cf2c28568f91727136c6e'


def spent(intervals, before=None):
    """Check elapsed time without rounding; before is the prospective dispatch time, absent on final read."""
    spans = sorted((datetime.fromisoformat(start), datetime.fromisoformat(end)) for start, end in intervals)
    last, total = None, timedelta()
    for start, end in spans:
        require(start.tzinfo and end.tzinfo and timedelta() < end - start < timedelta(seconds=300), 'T27 interval')
        require(last is None or start >= last, 'T27 overlap')
        last, total = end, total + (end - start)
    if before is not None:
        require(last is None or before >= last, 'T27 overlap with new chunk')
        require(total <= timedelta(seconds=300), 'T27 insufficient reserve')
    require(total <= timedelta(seconds=600), 'T27 cumulative limit')
    return total.total_seconds()


def amendment(plan):
    return dict(schema='attr11/t27/budget/1', pin=FORECAST_PIN, forecast=sha(FROZEN.read_bytes()),
                prior=plan['staged'][RUNNER], replacement={key: sha((ROOT / key).read_bytes()) for key in (RUNNER, CHECK)},
                rule='0 < elapsed < 300, no overlap, prior sum <= 300 before dispatch, final sum <= 600 s')


def sources(plan):
    record = parse(SEAL.read_bytes())
    require(record == amendment(plan), 'T27 budget seal drift')
    return {**plan['staged'], **record['replacement']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(SEAL, encode(amendment(parse(verified(FROZEN, FORECAST_PIN)))), args.write)

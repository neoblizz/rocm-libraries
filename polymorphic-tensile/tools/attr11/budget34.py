#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.budget34 [--write]. Independent L15 tree budget."""

import argparse
from datetime import datetime

from attr11 import budget27, suite27
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


GROUP = 'L15T'
DATA = suite27.DATA.with_name('t34')
OUT = suite27.OUT.with_name('t34')
SEAL = OUT / 'budget.json'
TAG = 'attr11t34'
CONTRACT = '12d1d27b3306e951750c92110fc9ea98e9720c30'
MODES = [f'{GROUP}-{kind}-0000-0088' for kind in suite27.PASSES]
CUTOFF = datetime.fromisoformat('2026-12-18T04:33:00-08:00')
STOP = datetime.fromisoformat('2026-12-18T04:39:00-08:00')
EXTRA = ('tools/attr11/budget34.py', 'tools/attr11/run34.py')


def subset(data, mode):
    require(mode in MODES, 'not a complete T34 tree pass')
    return suite27.subset(data, mode)


def reserve(mode, prior, intervals, now):
    require(now < CUTOFF and mode in MODES, 'T34 cutoff or wrong pass')
    completed = [name for _, name in sorted(prior, key=lambda entry: datetime.fromisoformat(entry[0]))]
    require(completed + [mode] == MODES[:len(completed) + 1], 'T34 out-of-order or repeated pass')
    return budget27.spent(intervals, now)


def amendment(plan):
    table = plan['predicted_delta'][GROUP]
    require(table['kind'] == 'tree' and table['bodies'] == 88 and table['passes'] == 'CRW', 'wrong tree forecast')
    return dict(schema='attr11/t34/budget/1', experiment=TAG, contract=CONTRACT, section='notes/codex-attr11.md:T34',
                forecast_pin=budget27.FORECAST_PIN, forecast=sha(suite27.FROZEN.read_bytes()), table=table,
                secondary=plan['contract']['secondary'], schedule=MODES, jobs=264, gpus=list(range(8)),
                prior_seal=sha(budget27.SEAL.read_bytes()), extra={name: sha((ROOT / name).read_bytes()) for name in EXTRA},
                rule='Independent tree budget; 0 < elapsed < 300, no overlap, prior <= 300, final <= 600 seconds',
                last_start_exclusive=CUTOFF.isoformat(), stop=STOP.isoformat())


def sources(plan):
    seal = parse(SEAL.read_bytes())
    require(seal == amendment(plan), 'T34 budget seal drift')
    return {**budget27.sources(plan), **seal['extra']}


def build(write):
    plan = parse(verified(suite27.FROZEN, budget27.FORECAST_PIN))
    budget27.sources(plan)
    seal = amendment(plan)
    table = seal['table']
    require(sha(verified(table['path'], budget27.FORECAST_PIN)) == table['sha256'], 'tree prediction drift')
    jobs = f'{GROUP}-jobs.json'
    raw = (suite27.DATA / jobs).read_bytes()
    require(sha(raw) == table['jobs_sha256'], 'tree jobs drift')
    subset(parse(raw), MODES[0])
    if write:
        DATA.mkdir(exist_ok=True)
        OUT.mkdir(exist_ok=True)
        if not (DATA / 'v1').exists():
            (DATA / 'v1').symlink_to(suite27.PROGRAM, target_is_directory=True)
        if not (DATA / jobs).exists():
            with (DATA / jobs).open('xb') as stream:
                stream.write(raw)
    require((DATA / jobs).read_bytes() == raw and (DATA / 'v1').samefile(suite27.PROGRAM), 'tree input drift')
    publish(SEAL, encode(seal), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)

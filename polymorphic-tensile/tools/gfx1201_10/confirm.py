#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.confirm audit | run. S8 full repeat only."""

from pathlib import Path

from gfx1201_9.score import replay
from gfx1201_9.worker import run_case
from gfx1201_10.acquire import Batch, execute, revision
from gfx1201_10.audit import prefix
from gfx1201_10.panel import DATA, OUT
from gfx1201_10.release import JOBS, RELEASE, check, packets
from gfx1201_10.score import MEASUREMENTS, SCORES
from gfx1201_10.worker import CHUNKS, FROZEN, PROTOCOL, RECEIPTS, forecast, order
from graph_origami.evidence import git, parse, require, sha, verified


PLAN = OUT / 'confirm-plan.json'
FOLDER = OUT / 'confirm'


def prepare(live):
    seal = revision(PLAN, live)
    verified(Path(__file__), seal)
    contract = parse(PLAN.read_bytes())
    original = contract['original']
    git('merge-base', '--is-ancestor', original, seal)
    for path in (RELEASE, JOBS, SCORES, PROTOCOL):
        require(sha(verified(path, original)) == contract[path.stem], 'different release')
    for path in (RECEIPTS, CHUNKS, MEASUREMENTS, Path(__file__).with_name('score.py')):
        verified(path, original)
    items = forecast()
    admissions = check(items, live=live)
    prior = prefix(items, admissions)
    require(FROZEN == contract['forecasts'] and len(items) == 264 and len(prior) == len(order(items)) == 356,
            'not the complete released panel')

    def launch(directory, key):
        return run_case(directory, items[key], True, DATA)

    def validate(row):
        key = row['id']
        replay(row, *items[key])
        require(packets(items[key], row) == packets(items[key], admissions[key]), 'different packet or output')
        require(all(row[field] == prior[0][field] for field in ('gpu', 'arch', 'wgp', 'runtime', 'driver', 'clock_khz')),
                'device drift')

    return Batch(FOLDER, DATA, seal, FROZEN, contract['protocol'], [('confirm', key) for key in items], launch, validate)


if __name__ == '__main__':
    execute('gfx1201_10.confirm', prepare)

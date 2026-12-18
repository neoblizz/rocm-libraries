#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.gates [--batch 12]. Untimed only."""

import argparse
import subprocess
import sys
import time

from gfx1201_axis.worker import LOCK
from gfx1201_9.panel import json_lines, read_lines
from gfx1201_10.worker import DATA, forecast, steering
from graph_origami.evidence import parse, require, sha, unique


def completed():
    rows = []
    for path in sorted(DATA.glob('pilot-*/gates.jsonl')):
        batch = read_lines(path)
        info = parse(path.with_name('meta.json').read_bytes())
        require(info['receipts_sha256'] == sha(json_lines(batch)), 'untimed batch hash')
        for row in batch:
            require(row['run'] == 'pilot' and row['chunk'] == info['chunk'] and row['status'] == 'ok'
                    and row['event_us'] == row['enqueue_us'] == [], 'review untimed refusal')
            rows.append((row['id'], row))
    return unique(rows)


def gates(batch):
    items = forecast()
    expected = steering()
    prior = completed()
    require(prior.keys() <= items.keys(), 'extraneous pilots')
    keys = [key for key in items if key not in prior]
    for begin in range(0, len(keys), batch):
        require(steering() == expected, 'steering changed; review before proceeding')
        subprocess.run([LOCK, '-w', '120', sys.executable, '-B', '-m', 'gfx1201_10.worker', '_locked',
                        'pilot', expected, *keys[begin:begin + batch]], check=True)
        time.sleep(3)
    require(completed().keys() == items.keys(), 'missing untimed packet')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=int, default=12, choices=range(1, 25))
    gates(parser.parse_args().batch)

#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_f.py [revision] (CPU-only F historical closure)."""

from collections import Counter
import json
from math import ceil
import sys

from review9_clock import blob, require
from review9_panel import inspect_plan


def main(commit='26faa6a8a63'):
    raw = blob(commit, 'graph/eval10/f-plan.json')
    plan = json.loads(raw)
    rows = plan['rows']
    require(plan['cohort'] == 'F' and len(rows) == 132, 'F population')
    strata = Counter()
    for row in rows:
        cell = row['cell']
        width, height, depth, batch = (cell[key] for key in ('M', 'N', 'K', 'batch'))
        stratum = 'batch' if batch > 1 else 'large'
        require(row['stratum'] == stratum and (batch > 1 or max(width, height) > 65536), row['id'])
        tiles = ceil(width/cell['MT0']) * ceil(height/cell['MT1']) * batch
        parts = max(row['natural'], row['parts'])
        require(row['ga'] == 2 and tiles == row['tiles'] and depth % 2 == 0 and 2*cell['DU'] <= depth <= 65536
                and row['parts'] == (2 if row['natural'] == 1 else 1) and 2 <= parts <= 8
                and 4 * width * height * batch * parts <= 128 << 20
                and 4 * tiles * cell['MT0'] * cell['MT1'] * parts <= 256 << 20
                and batch * max(width, height) * depth <= 2**32 - 256, row['id'])
        strata[stratum, row['natural'] == 1] += 1
    print('F cells (stratum, add)', strata, 'singleton', sum(min(row['cell']['M'], row['cell']['N']) == 1 for row in rows))
    blocked = inspect_plan(raw, 'f')
    uids = sum(str(key).startswith('0u') for key in blocked)
    problems = Counter(key.split('|')[0] for key in blocked if isinstance(key, str) and key.count('|') == 4)
    history = plan['history']['including_e']
    require(uids == history['uid'] == 13275 and sum(problems.values()) == history['problem'] == 7034
            and problems == {'gfx942': 5696, 'gfx1201': 1303, 'gfx950': 35}, 'historical closure')
    print('blocked UIDs', uids, 'problem signatures', problems)


if __name__ == '__main__':
    main(*sys.argv[1:])

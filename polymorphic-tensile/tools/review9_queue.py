#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_queue.py 0169a6b6bc8 (local packed launches)."""

from collections import Counter, defaultdict
import json
from math import isclose
import struct
import sys

from review9_dp import DATA, blob, load, packets, require, sha


def inspect(commit):
    plan, prices, jobs = load('ca39d019f5b')
    rows = {row['id']: row for row in plan['rows']}
    dp = packets(DATA / 'packed.tsv', prices, jobs)
    registry, forecast, schedule = [blob(commit, f'graph/perfwave9/sk-{stem}.json')
                                    for stem in ('registry', 'prices', 'jobs')]
    table, costs, work = map(json.loads, (registry, forecast, schedule))
    require(sha(registry) == costs['registry_sha256'] and sha(forecast) == work['price_sha256']
            and costs['plan_sha256'] == table['plan_sha256'] == prices['plan_sha256'], 'queue manifest')
    keys = set(table['rows'])
    require(work['jobs'].keys() == costs['rows'].keys() == keys and set(rows) - keys == table['refused'].keys()
            and len(keys) + len(table['refused']) == len(rows), 'selection')
    decompositions = (DATA / 'sk-info2.tsv').read_bytes()
    require(sha(decompositions) == costs['decomposition_sha256'], 'decomposition hash')
    queue = packets(DATA / 'sk-packed2.tsv', costs, work)
    details = defaultdict(dict)
    for line in decompositions.decode().splitlines():
        key, arm, *fields = line.split()
        require(arm not in details[key], key)
        details[key][arm] = tuple(map(int, fields))
    counts = Counter()
    for key in keys:
        entry, price, row = table['rows'][key], costs['rows'][key], rows[key]
        arms, cell = entry['arms'], row['cell']
        require(work['jobs'][key]['tranche'] == jobs['jobs'][key]['tranche'], key)
        require(arms['A']['uid'] == row['uid'] and arms['A']['symbol'] == row['symbol']
                and queue[key, 'A', 0] == dp[key, 'A', 0], key)
        if (key, 'A', 1) in dp:
            require(queue[key, 'A', 1] == dp[key, 'A', 1], key)
        require(arms['Q']['body'] != arms['W']['body'] and details[key]['W'] == details[key]['Q'], key)
        items, split_tiles, wire, work_iters, grid, slots, workspace = details[key]['Q']
        parts, remainder = divmod(grid, row['tiles'])
        require(not remainder and items == grid and slots == split_tiles * wire
                and (split_tiles, parts) in ((0, 1), (row['tiles'], wire))
                and workspace == slots * 4 * cell['MT0'] * cell['MT1'], key)
        counts[parts] += 1
        for arm in ('Q', 'W'):
            packet = queue[key, arm, 0]
            image = packet[-1]
            require(packet[:6] == (0, 0, workspace, grid, queue[key, 'A', 0][4], arms[arm]['symbol'])
                    and image[16:64] == queue[key, 'A', 0][-1][16:64]
                    and struct.unpack_from('<5I', image, 76) == (items, split_tiles, wire, work_iters, grid)
                    and price['split'][arm] == parts, key)
        for name, triple in costs['arms'].items():
            before, after = (price['cycles'][arm] for arm in triple[:2])
            estimates = price['delta_pct'][name]['edit']
            require(estimates[-1] == 0 and all(isclose(100 * (new/old - 1), delta, abs_tol=1e-10)
                    for old, new, delta in zip(before, after, estimates[:-1], strict=True)), key)
    print('accepted', len(keys), 'refused', len(table['refused']), 'physical splits', counts)
    return rows, table, costs, work, queue


if __name__ == '__main__':
    inspect(sys.argv[1])

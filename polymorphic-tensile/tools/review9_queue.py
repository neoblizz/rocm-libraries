#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_queue.py 0169a6b6bc8 (local packed launches)."""

from collections import Counter, defaultdict
import json
from math import isclose, log1p
import struct
import sys

from datetime import datetime, timedelta
from review9_dp import DATA, blob, blocks_from, check_case, load, logical, packets, require, seal, sha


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


def replay(commit, *runs):
    rows, table, costs, work, queue = inspect(commit)
    if not runs:
        return
    manifest = seal(commit, 'sk-')
    evidence = defaultdict(dict)
    for (key, arm, post), packet in queue.items():
        evidence[key][arm, post] = packet
    combined = {}
    for name in runs:
        folder = DATA / name
        start, end = (json.loads((folder / filename).read_bytes()) for filename in ('start.json', 'end.json'))
        group = start['mode']
        published = json.loads(blob('c278defccdd', f'graph/perfwave9/sk-{group}.json'))
        require(start == published['start'] and end == published['end'], group)
        require(start['freeze'] == sha(blob(commit, 'graph/perfwave9/sk-freeze.json'))
                and start['prices'] == manifest['price_sha256'] and not any(end['codes']), group)
        for meta in (start['before'], end['after']):
            require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], group)
        results, counts, times = {}, Counter(), []
        for path in sorted(folder.glob('gpu*.json')):
            info = json.loads(path.read_bytes())
            raw = path.with_suffix('.out').read_bytes()
            require(sha(raw) == published['batches'][path.stem]['stdout'], path.name)
            times.append(datetime.fromisoformat(info['started']) + timedelta(seconds=51.5))
            require(sha(raw) == info['stdout_sha256'] and not info['returncode']
                    and sha(b'') == info['stderr_sha256'], path.name)
            lines = iter(raw.decode().splitlines())
            require(next(lines).startswith('DEVICE gfx942 304 '), name)
            for key in info['cases']:
                require(next(lines) == 'CASE ' + key and key not in results and key not in combined, key)
                segment = list(iter(lambda: next(lines), 'END ' + key))
                pairs = blocks_from(segment)
                job = work['jobs'][key]
                require(job['tranche'] == group and list(pairs) == job['command'].split()[-len(pairs):], key)
                counts.update(check_case(rows[key], segment, evidence[key], pairs, table['rows'][key]['arms']))
                results[key] = pairs
            require(next(lines, None) is None, path.name)
        require(sorted(results) == sorted(manifest['admit'][group]), group)
        pending = {(key, pair): values for key, pairs in results.items() for pair, values in pairs.items()}
        for line in blob('c278defccdd', f'graph/perfwave9/sk-{group}-pairs.jsonl').splitlines():
            entry = json.loads(line)
            key, pair = entry['case'], entry['pair']
            observed, floor, spread = pending.pop((key, pair))
            require(all(isclose(entry[field], result, abs_tol=1e-10) for field, result in
                        [('observed', observed), ('floor', floor), ('sd_pp', spread),
                         ('r', log1p(observed / 100) - log1p(entry['prices'][1] / 100))]), key)
        require(not pending, group)
        print(group, min(times).isoformat(), counts)
        combined.update(results)
    return logical(combined, costs['rows'], work['jobs'], costs['ordered_methods'])


if __name__ == '__main__':
    replay(*sys.argv[1:])

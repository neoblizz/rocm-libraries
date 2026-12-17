#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_service.py [freeze] (offline GA2 attribution audit)."""

from collections import Counter
import json
from math import isclose
import sys

from review9_dp import DATA, blob, load, packets, require, sha


def panel(freeze='ecb7af962e1'):
    path = 'graph/busyrate9/service.json'
    manifest = blob(freeze, path)
    pin = json.loads(blob(freeze, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + path]
    require(sha(manifest) == pin['sha256'], 'registry')
    plan = json.loads(manifest)
    design = plan['design']
    for name, digest in plan['staged'].items():
        require(sha(blob(freeze, name)) == digest, name)
    frame, prices, work = load('ca39d019f5b')
    prior = {row['id']: row for row in frame['rows'] if row['ga'] == 2}
    stage = packets(DATA / 'packed.tsv', prices, work)
    for key in ('native', 'constants_sha256', 'packets_sha256', 'graph_sha256'):
        require(design[key] == prices[key], key)
    cold = json.loads(blob('c278defccdd', 'graph/perfwave9/c-plan.json'))['rows']
    for key in ('id', 'uid', 'body', 'symbol'):
        require({row[key] for row in cold}.isdisjoint(row[key] for row in prior.values()), key)
    profile = blob('7b0205ff430', 'graph/busyrate9/stream.json')
    require(sha(profile) == design['profile_sha256'], 'probe')
    levels = json.loads(profile)['stream_us']

    def interpolate(size, lane):
        lo = max((row for row in levels if row['bytes'] <= size), key=lambda row: row['bytes'])
        hi = min((row for row in levels if row['bytes'] >= size), key=lambda row: row['bytes'])
        slope = (hi[lane]['median'] - lo[lane]['median']) / max(1, hi['bytes'] - lo['bytes'])
        return lo[lane]['median'] + slope * (size - lo['bytes'])

    require(design['rows'].keys() == prior.keys() and len(prior) == 151, 'frame')
    remaining = set(prior)
    for gpu, batches in plan['shards'].items():
        for batch in batches:
            for command in batch['commands']:
                key = command.split()[0]
                remaining.remove(key)
                require(batch['release'] == prior[key]['release'] and design['rows'][key]['gpu'] == gpu, key)
    require(not remaining, 'omission')
    counts = Counter()
    for key, item in design['rows'].items():
        row = prior[key]
        require(all(item[field] == row[field] for field in ('uid', 'body', 'parts', 'natural', 'out')), key)
        counts[work['jobs'][key]['tranche'], row['natural'] == 1] += 1
        for arm in 'AGST':
            term = item['cycles'][arm]
            total = prices['rows'][key]['cycles'][arm][1]
            split = row['natural' if arm in 'AS' else 'parts']
            require(term['ext'] == total and isclose(total, term['main'] + term['post'])
                    and (term['post'] > 0) == (split > 1), key)
            images = [sha(stage[key, arm, post][6]) for post in range(1 + (split > 1))]
            require(images == term['packets'], (key, arm))
        for pair, delta in item['delta_pct'].items():
            base, change = [item['cycles'][arm]['ext'] for arm in pair]
            require(isclose(delta, 100 * (change / base - 1), abs_tol=1e-10), key)
        count = row['cell']['M'] * row['cell']['N']
        size = 4 * count * max(row['natural'], row['parts'])
        output = count * (4 if row['out'] == 'f32' else 2)
        proxy = (size + output) * .8
        expected = dict(partial_bytes=size, output_bytes=output, hot_reduce_us=interpolate(proxy, 'reduce'),
                        incremental_us=interpolate(proxy, 'consecutive') - interpolate(proxy, 'write'),
                        write_us=max(0, interpolate(size, 'write') - interpolate(size, 'control')))
        require(all(isclose(item['proxy'][field], value) for field, value in expected.items()), key)
    print(sha(manifest), pin['time'], counts)
    return plan, prior, stage


if __name__ == '__main__':
    panel(*sys.argv[1:])

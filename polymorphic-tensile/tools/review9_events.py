#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_events.py RESULT_COMMIT (offline gfx1201 receipts)."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from math import log, expm1
from statistics import median, stdev
import struct
import sys

from review9_clock import blob, git, require, sha
from review9_score import score


BASE = 'graph/gfx1201-9/'


def measure(row, price):
    arms = price['arms'] + ['clone']
    width = len(arms)
    require(len(row['event_us']) == len(row['enqueue_us']) == 4 * width**2, row['id'])
    centers, drift = defaultdict(list), defaultdict(list)
    for index in range(2 * width):
        start = 2 * width * index
        samples = row['event_us'][start:start + 2 * width]
        for position in range(width):
            label = arms[(index + (position if index < width else -position)) % width]
            left, right = samples[position], samples[-position-1]
            centers[label].append(log(left * right) / 2)
            drift[label].append(abs(log(left / right)))

    def ratios(after, before):
        return [first - second for first, second in zip(centers[after], centers[before], strict=True)]

    null = ratios('clone', 'on')
    noise = max(stdev(null), median(map(abs, null)))
    pairs = {}
    for pair in price['contrasts']:
        after, before = pair.split('/')
        pairs[pair] = median(ratios(after, before)), max(noise, median(drift[after]), median(drift[before]))
    return pairs, median(null)


def identity(row, case, price):
    require((row['uid'], row['index'], row['rc'], row['arch']) ==
            (case['uid'], case['solution_index'], 0, 'gfx1201') and price['uid'] == row['uid'], row['id'])
    require(struct.unpack_from('<8I', bytes.fromhex(row['normalized'])) ==
            (1, price['ends']['strict']['word'], price['traversal'], case['grid'],
             case['M'], case['N'], 1, case['K']), row['id'])
    require(set(row['gates']) == {'exact', 'mixed', 'rows', 'cols'}, 'missing gate')
    for pattern, gates in row['gates'].items():
        require(set(gates) == set(price['arms']), pattern)
        for arm, (mismatches, nonzero, output) in gates.items():
            if pattern in price['ends'][arm]['axes']:
                require(not mismatches, (row['id'], pattern, arm))
            if arm in ('remove', 'strip', 'panel'):
                require(output == gates['strict'][2], (row['id'], pattern, arm))


def main(commit):
    raw = blob(commit, BASE + 'receipts.jsonl').splitlines(keepends=True)
    chunks = list(map(json.loads, blob(commit, BASE + 'chunks.jsonl').splitlines()))
    prices = blob('244e2b88f00', BASE + 'predictions.jsonl')
    protocol = blob('d07377dd89f', BASE + 'protocol.json')
    require(sha(prices) == json.loads(protocol)['prices'] and prices == blob(commit, BASE + 'predictions.jsonl'), 'prices')
    cases = {row['id']: row for row in map(json.loads, blob(commit, BASE + 'panel.jsonl').splitlines())}
    forecasts = {row['id']: row for row in map(json.loads, prices.splitlines())}
    records = list(map(json.loads, raw))
    require([row['id'] for row in records] == list(forecasts)[:len(records)], 'receipt order')
    cursor = 0
    for chunk in chunks:
        size = sum(chunk['statuses'].values())
        group = records[cursor:cursor+size]
        require(sha(b''.join(raw[cursor:cursor+size])) == chunk['receipts_sha256'] and chunk['protocol'] == sha(protocol), 'chunk')
        stamp = int(git('show', '-s', '--format=%ct', chunk['commit']))
        require(all(row['t0'] > stamp and row['chunk'] == chunk['chunk'] for row in group), 'chronology')
        require(not chunk['initial']['workload_matches'] and not chunk['final']['workload_matches'], 'contention')
        cursor += size
    require(cursor == len(records), 'missing chunk')
    print('first UTC', datetime.fromtimestamp(records[0]['t0'], timezone.utc), 'chunks', len(chunks),
          'statuses', Counter(row['status'] for row in records))
    outcomes, recovery = defaultdict(list), Counter()
    for row in records:
        if row['status'] != 'ok':
            continue
        key = row['id']
        price = forecasts[key]
        identity(row, cases[key], price)
        pairs, drift = measure(row, price)
        target = price['proposal']
        if target is None:
            continue
        for pair, (observed, floor) in pairs.items():
            predictions = price['contrasts'][pair]['log_ratio']
            outcomes[pair].append(dict(id=key, observed=100 * expm1(observed),
                                       floor=abs(100 * expm1(floor if observed >= 0 else -floor)),
                                       prices={method: 100 * expm1(value) for method, value in predictions.items()}))
        loss, base = pairs['strict/on']
        if loss > base:
            cost, bound = pairs[target + '/on']
            direct, limit = pairs[target + '/strict']
            recovery.update(loss=1, parity=abs(cost) <= bound, faster=cost < -bound,
                            strict=direct < -limit and cost <= bound and max(base, bound, limit) <= .03 and abs(drift) <= .01)
    for pair, panel in sorted(outcomes.items()):
        if pair.endswith('/on'):
            print(pair, score(panel, 'traffic'), 'sliding', score(panel, 'sliding')['log_error'],
                  'zero', score(panel, 'zero')['log_error'])
    print('recovery', recovery)


if __name__ == '__main__':
    main(sys.argv[1])

#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_release.py FREEZE_REV SG|ST (committed projections, no labels)."""

from collections import Counter
import json
from math import isfinite
import sys

from review9_clock import blob, require, sha


def audit(pin, panel):
    require(panel in ('SG', 'ST'), 'unsupported contract')
    prefix = 'graph/eval12/' + panel.lower() + '-'
    name = prefix + 'release.json'
    raw = blob(pin, name)
    release = json.loads(raw)
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    require(registry['polymorphic-tensile/' + name]['sha256'] == sha(raw), 'ptq registry')
    for path, digest in release['inputs'].items():
        require(path.startswith(prefix) and sha(blob(pin, path)) == digest, 'input: ' + path)
    parts = {key: blob(pin, prefix + key + '.json') for key in ('gate', 'jobs', 'plan', 'prices')}
    frame, jobs, prices, gate = (json.loads(parts[key]) for key in ('plan', 'jobs', 'prices', 'gate'))
    for key, data in parts.items():
        require(release['inputs'][prefix + key + '.json'] == sha(data), 'missing pin')
    for key in ('contract', 'primary', 'replicate'):
        require(frame[key] == release[key], key)
    require(prices['gate_sha256'] == sha(parts['gate']) and not prices['s_only'], 'gate')
    require(frame['kernels_sha256'] == sha(blob(pin, prefix + 'kernels.json')) and
            frame['screen_sha256'] == sha(blob(pin, prefix + 'screen.json')), 'kernel or screen')
    packets = sha(blob(pin, prefix + 'packets.tsv'))
    require(all(item['packets_sha256'] == packets for item in (frame, prices, release, jobs)), 'packets')
    expected = {row['id'] for row in frame['rows']}
    require(len(expected) == len(frame['rows']) and expected == jobs['jobs'].keys() == prices['rows'].keys()
            == release['rows'].keys() == gate['rows'].keys(), 'roster')
    totals = Counter()
    for row in frame['rows']:
        case = row['id']
        price = prices['rows'][case]
        require(all(row[key] == price[key] for key in ('uid', 'body', 'problem', 'natural', 'parts', 'ga'))
                and price['packets_sha256'] == jobs['jobs'][case]['packets_sha256'], 'launch')
        before, after = (price['cycles'][arm] for arm in 'ST')
        require(before.keys() == after.keys() and all(value > 0 and isfinite(value) for item in (before, after)
                                                      for value in item.values()), 'invalid endpoint')
        deltas = {key: 100 * (after[key] / source - 1) for key, source in before.items()}
        deltas['zero'] = 0
        require(price['delta_pct'] == deltas, 'endpoint arithmetic')
        method = 'Fp8' if panel == 'SG' and row['ga'] == 3 else 'F0'
        require(price['default'] == method and price['predicted_delta'] == deltas[method], 'adoption')
        projection = {key: deltas[key] for key in ('F0', 'F2+GA3', 'zero')}
        if panel == 'SG':
            projection['P1'] = deltas[method]
            if row['natural'] == 1:
                projection['clip'] = max(0, projection['P1'])
        require(projection == release['rows'][case], 'released price')
        totals[row['stratum'], method, deltas[method] < 0] += 1
    print(panel, sha(raw), len(expected), 'repeats', len(frame['replicate']), 'gain calls by bucket', dict(totals))


if __name__ == '__main__':
    audit(*sys.argv[1:])

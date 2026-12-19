#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_ga2r.py  (H−1 exposed rows only; no new prices)."""

from collections import Counter, defaultdict
import json
from math import gcd, isclose, log1p
from statistics import median
import struct

from review12_score import blob, measurements, require, sha


def panel(pin, name):
    stem = 'graph/codex-sweep12' + name[0].lower() + '/' + name.lower() + '-'
    seal = json.loads(blob(pin, stem + 'commitment.json'))
    raw = blob(pin, stem + 'labels.jsonl')
    prices = blob(seal['timing_revision'], stem + 'prices.json')
    require(sha(raw) == seal['labels_sha256'] and sha(prices) == seal['forecast_sha256'] and
            prices == blob(pin, stem + 'prices.json'), 'changed labels or prices')
    costs = json.loads(prices)['rows']
    plan = json.loads(blob(seal['timing_revision'], stem + 'plan.json'))
    packets = blob(pin, stem + 'packets.tsv')
    require(sha(packets) == plan['packets_sha256'], 'changed launches')
    launches = defaultdict(dict)
    for line in packets.decode().splitlines():
        case, arm, natural, gsu, post, space, groups, width, _, image = line.split()
        key = arm + post
        require(key not in launches[case], 'duplicate launch')
        launches[case][key] = (int(natural), int(gsu), int(space), int(groups), int(width), bytes.fromhex(image))
    for row, label in zip(plan['rows'], measurements(plan, raw), strict=True):
        if (row['ga'], row['natural'], row['parts']) != (2, 2, 1):
            continue
        case, cell = row['id'], row['cell']
        price, pair = costs[case], launches[case]
        require(pair.keys() == {'S0', 'S1', 'T0'} and pair['S0'][:2] == (2, 2) and pair['T0'][:2] == (2, 1),
                'not a GA2 removal')
        size = cell['M'] * cell['N']
        natural, split, space, groups, width, image = pair['S1']
        words = struct.unpack(f'<{len(image) // 4}I', image)
        require((natural, split, width) == (2, 2, 256) and space == pair['S0'][2] >= 8 * size and
                words[-10:-6] == (cell['M'], cell['N'], 1, 2), 'helper packet')
        wide = size > 2048 and gcd(cell['M'], 4) == 4 and groups == (size + 1023) // 1024
        reason = ('type' if row['out'] not in ('bf16', 'f16', 'f32') else
                  'extent' if not 2**17 <= size <= 2**24 else 'width' if not wide else 'candidate')
        delta = price['delta_pct']
        require(price['default'] == 'F0' and price['predicted_delta'] == delta['F0'] and price['native_fallback'] and
                all(cost['F1'] == cost['F0'] and cost['F2'] == cost['Fp'] == cost['F2+GA3']
                    for cost in price['cycles'].values()), 'not a native post pair')
        clock = {cell['dtype'], cell['dtypeB']} <= {'fp8', 'bf8'}
        require(clock == ('Fp8' in delta), 'clock support')
        if clock:
            require(delta['F2'] == delta['F0'], 'FNUZ pressure difference')
        else:
            require(name == 'P05' and row['wire'] == 'x4p' and delta['F2'] != delta['F0'], 'off-type change')
            print(name, case, 'off-type', delta)
        for method in (('F0', 'Fp8') if clock else ('F0',)):
            ratio = price['cycles']['T'][method] / price['cycles']['S'][method]
            require(isclose(ratio, 1 + delta[method] / 100, rel_tol=1e-13), 'endpoint discrepancy')
        yield (row['wire'], reason, price['native_fallback'], label, delta)


def describe(rows, method):
    signed, outcomes = [], Counter()
    for _, _, _, label, delta in rows:
        predicted = delta[method]
        signed.append(log1p(predicted / 100) - log1p(label['observed'] / 100))
        if predicted < 0:
            result = 'wins' if label['observed'] < 0 else 'losses'
            outcomes[result if label['resolved'] else 'unresolved'] += 1
    print(method, 'n', len(rows), 'median absolute log error', median(map(abs, signed)), 'calls', outcomes.total(),
          dict(outcomes), 'net', outcomes['wins'] - outcomes['losses'])


if __name__ == '__main__':
    for pin, site, numbers in [('141361af9fb', 'P', range(1, 16)), ('cf1ed359e10', 'S', [1]), ('cf1ed359e10', 'S', [2])]:
        rows = [row for number in numbers for row in panel(pin, f'{site}{number:02}')]
        print(site, numbers, Counter((wire, reason, fallback) for wire, reason, fallback, _, _ in rows))
        for subset in (rows, [row for row in rows if row[1] == 'candidate']):
            if not subset:
                continue
            print('resolved gains', sum(label['resolved'] and label['observed'] < 0 for _, _, _, label, _ in subset))
            common = [row for row in subset if 'Fp8' in row[-1]]
            if len(common) != len(subset):
                describe(subset, 'F0')
            if common:
                for method in ('F0', 'Fp8'):
                    describe(common, method)

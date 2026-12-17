#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_splits.py (offline GA3 contrast audit)."""

from collections import Counter, defaultdict
import json
from math import ceil, isclose
from statistics import median
from struct import unpack_from

from review9_dp import DATA, blob, packets, require, sha
from review9_forecast import encoded
from review9_inline import exposed


PRICES = '6126bfe0f44'


def inspect():
    frames = exposed()
    raw = [blob(PRICES, f'graph/perfwave9/inline-{name}.json') for name in ('plan', 'prices', 'jobs')]
    plan, prices, jobs = map(json.loads, raw)
    require(sha(raw[0]) == prices['plan_sha256'] == jobs['plan_sha256'] and sha(raw[1]) == jobs['price_sha256'] and
            frames.keys() == jobs['jobs'].keys() == prices['rows'].keys() == plan['cases'].keys(), 'exposure')
    clock = blob(prices['clock_source'], 'graph/busyrate9/clocks.json')
    require(sha(clock) == prices['clocks_sha256'] and json.loads(clock)['compute_clocks_ghz'] ==
            prices['compute_clocks_ghz'], 'clock ladder')
    images = packets(DATA / 'inline-packed.tsv', prices, jobs)
    counts, forecasts = Counter(), defaultdict(list)
    evidence = defaultdict(dict)
    for key, (row, panel, width) in frames.items():
        case, price = plan['cases'][key], prices['rows'][key]
        cell, natural = row['cell'], row['natural']
        valid = [part for part in (1, 2, 4, 8) if (part > 1 or natural > 1) and
                 part * 32 <= cell['K'] and part <= ceil(cell['K'] / cell['DU'])]
        arms = {'S': natural, **{str(part): part for part in valid}}
        require((case['origin'], case['uid'], case['arms']) == (panel, row['uid'], arms), key)
        command = jobs['jobs'][key]['command'].split()
        require(command[:4] == [key, *(str(cell[axis]) for axis in 'MNK')] and int(command[7]) == len(arms), key)
        offset = 8
        for _ in arms:
            arm = command[offset]
            mode, forced, band, mask, index, uid, space = map(int, command[offset+1:offset+8])
            image = images.pop((key, arm, 0))
            evidence[key][arm, 0] = image
            split = arms[arm]
            require((mode, forced, band, mask, index, encoded(uid)) ==
                    (1, 0 if arm == 'S' else split, 0, 3, row['index'], row['uid']), key)
            require(image[:6] == (natural, split, space, split * row['tiles'], width, row['symbol']) and
                    command[offset+8:offset+13] == [str(image[3]), str(width), row['symbol'], sha(image[6]), '0'], key)
            control, traversal, grid, rows, cols, batch, depth = unpack_from('<7I', image[6], 4)
            require((control, grid, rows, cols, batch, depth) ==
                    (0xc000 + split, image[3], cell['M'], cell['N'], 1, cell['K']), key)
            offset += 13
            counts.update(arms=1, large=space > 256 * 2**20)
        require(len({unpack_from('<I', image[6], 8) for image in evidence[key].values()}) == 1, key)
        pairs = {f'S{part}' for part in valid if part != natural}
        if natural > 1:
            pairs.update(f'1{part}' for part in valid if part not in (1, natural))
        require(sorted(command[offset:]) == sorted(pairs) and price['delta_pct'].keys() == pairs, key)
        if natural in valid:
            require(evidence[key]['S', 0] == evidence[key][str(natural), 0], key)
        counts.update(pairs=len(pairs), aliases=natural in valid)
        for pair, values in price['delta_pct'].items():
            start, end = [price['cycles'][arm] for arm in pair]
            require(values[-1] == 0 and all(isclose(100 * (new/old - 1), value, abs_tol=1e-10)
                    for old, new, value in zip(start, end, values[:-1], strict=True)), key)
        for part, pair in case['from_one'].items():
            start, end = (price['cycles'][arm][2] for arm in pair)
            ratio = start/end if pair == 'S1' else end/start
            forecasts[natural > 1, int(part)].append(100 * (ratio - 1))
    require(not images, 'unclaimed launches')
    print('prices', sha(raw[1]), counts)
    for group in sorted(forecasts):
        print(group, len(forecasts[group]), median(forecasts[group]))
    return frames, plan, evidence, jobs


if __name__ == '__main__':
    inspect()

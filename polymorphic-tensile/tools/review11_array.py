#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_array.py COVER_REVISION (published FP8 controls only)."""

from collections import defaultdict
import json
from math import isclose
from statistics import median
import sys

from review9_clock import blob, require, sha


def audit(pin):
    path = 'graph/cover11/fp8-array'
    ledger = blob(pin, 'orchestration/ledger/busyrate9-fp8-array.jsonl')
    rows = list(map(json.loads, ledger.splitlines()))
    start, end = rows[0], rows[-1]
    result = json.loads(blob(pin, path + '-rates.json'))
    require(sha(ledger) == result['receipt_sha256'] and len(rows) == 10 and end['codes'] == [0, 0], 'receipt')
    plan = blob('d711bbb93e6', path + '.json')
    require(plan == blob(start['commit'], path + '.json') == blob(pin, path + '.json') and
            sha(plan) == start['sha256'] and start['before'] == [0] * 8, 'design')
    for name, digest in json.loads(plan)['staged'].items():
        require(sha(blob(start['commit'], name)) == digest, name)
    print(start['started'], end['ended'], start['commit'], sha(ledger))
    clocks, overlap = defaultdict(list), defaultdict(list)
    excluded = set()
    solo_end, first = 0, float('inf')
    for gpu in ('6', '7'):
        begin, run, shard, finish = [row for row in rows if row.get('gpu') == gpu]
        require(begin['commit'] == finish['commit'] == start['commit'] and
                begin['sha256'] == finish['sha256'] == sha(plan) and
                run['rc'] == finish['returncode'] == shard['before_use'] == shard['after_use'] == 0, gpu)
        for meta in (begin['meta'], shard['after_meta']):
            require(meta['power_cap_w'] == [750] * 8 and meta['sku'] == 'M3000100' and meta['clocks'], 'metadata')
        stream = iter(run['stdout'])
        require(next(stream) == 'DEVICE gfx942 304 70226015 70226015 2100000 100000 1', 'device')
        for phase, steps in ([(0, 4)] if gpu == '7' else []) + [(1, step) for step in (4, 8, 1, 0)]:
            for index in range(60):
                window, mix = next(stream).split(), next(stream).split()
                fill = 76 * (1 + (index + index // 4) % 4)
                require(window[:3] == ['WINDOW', str(phase), str(steps)] and
                        mix[:3] == ['MIX', str(index // 4), str(fill)], 'order')
                issued, finished, warm, tail = map(float, window[3:7])
                total = warm + tail + float(mix[3])
                require(min(warm, tail, float(mix[3])) > 0 and total <= finished - issued + 2, 'duration')
                if phase:
                    first = min(first, issued)
                    overlap[steps, index].append((finished-total, issued+warm, finished-tail, issued+total))
                else:
                    solo_end = max(solo_end, finished)
                if int(window[7]):
                    excluded.add((steps, index))
                stamps = list(map(int, mix[4:]))
                require(len(stamps) == 24 and sum(stamps[::3]) == fill and min(stamps) > 0, 'counters')
                ghz = sum(stamps[1::3]) / sum(stamps[2::3]) / 10
                clocks[steps, fill, gpu if phase else 'solo'].append((index, ghz))
        require(next(stream) == 'END' and next(stream, None) is None, 'trailing output')
    require(solo_end < first and len(overlap) == 240, 'solo isolation')
    for key, pair in overlap.items():
        require(len(pair) == 2, 'missing peer')
        opened, starts, ends, closed = zip(*pair)
        if max(opened) >= min(starts) or min(closed) <= max(ends):
            excluded.add(key)
    require(excluded == {(int(key), index) for key, indices in result['rejected'].items() for index in indices},
            'exclusion drift')
    print('excluded', sorted(excluded))
    for key, records in clocks.items():
        values = [rate for index, rate in records if (key[0], index) not in excluded]
        require(len(records) == 15 and len(values) >= 7 and all(0 < value < 2.2 for value in values), key)
        clocks[key] = values
    require(result['fills'] == [76, 152, 228, 304], 'fill knots')
    for steps, sample, coverage in zip((0, 8, 4, 1), result['profiles'], result['coverage'], strict=True):
        pressure = 4 / steps if steps else 0
        counts = [len(clocks[steps, fill, '6']) for fill in result['fills']]
        prices = [median(median(clocks[steps, fill, gpu]) for gpu in ('6', '7')) for fill in result['fills']]
        require(coverage['valid_per_fill'] == counts and sample['pressure'] == pressure and
                all(isclose(x, y, rel_tol=1e-12) for x, y in zip(prices, sample['ghz'], strict=True)), pressure)
        print(pressure, counts, prices)


if __name__ == '__main__':
    audit(sys.argv[1])

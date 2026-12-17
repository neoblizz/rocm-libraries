#!/usr/bin/env python3
"""Usage: tools/codex_review_placement7.py [--details]. Compare the registered static-grid integer maps."""

import argparse
from collections import Counter
from math import ceil

from codex_review_natural7 import DESIGN, PRIMARY, data, encode, packets, require


def coordinates(row, balanced=False):
    """Physical rank -> (M tile, N tile, OFF start), specialized to the U2 profiles."""
    cell, placement = row['cell'], row['placement']
    count, stripe, domains = row['grid'], placement['wgm'], placement['xcc']
    across, down = ceil(cell['M'] / cell['MT0']), ceil(cell['N'] / cell['MT1'])
    require(row['arch'] == PRIMARY and count == across * down <= 304 and domains == 8
            and placement['driver'] == 'N' and stripe > 0, 'not the registered mapping regime')
    complete, tail = divmod(count, domains)
    mapped = []
    for rank in range(count):
        serial, domain = divmod(rank, domains)
        linear = complete * domain + serial
        if balanced:
            linear += min(tail, domain)
        elif rank >= complete * domains:
            linear = rank
        band, within = divmod(linear, across * stripe)
        start = band * stripe
        tile_m, tile_n = divmod(within, min(stripe, down - start))
        tile_n += start
        offset = (tile_n % row['effective']) * placement['k_step']
        mapped.append((tile_m, tile_n, offset))
    require({(tile_m, tile_n) for tile_m, tile_n, _ in mapped} ==
            {(tile_m, tile_n) for tile_m in range(across) for tile_n in range(down)}, 'not a permutation')
    return mapped


def compare(row):
    static, balanced = coordinates(row), coordinates(row, True)
    require(sorted(static) == sorted(balanced), 'tile set changed')
    cell = row['cell']
    return dict(index=row['index'], grid=len(static), partial=bool(cell['M'] % cell['MT0'] or cell['N'] % cell['MT1']),
                tiles=sum(left != right for left, right in zip(static, balanced, strict=True)),
                off_starts=sum(left[-1] != right[-1] for left, right in zip(static, balanced, strict=True)),
                rr_domains=sum(Counter(tile[-1] for tile in static[domain::8]) !=
                               Counter(tile[-1] for tile in balanced[domain::8]) for domain in range(8)))


def review(label, details):
    plan = data(DESIGN, label)
    rows = []
    for row in plan['rows']:
        launch = packets(row, plan['kernels'][row['uid']])
        require(launch[11] >> 22 == 304, 'group')
        rows.append(compare(row))
    if details:
        return rows
    return dict(cases=len(rows), ranks=sum(row['grid'] for row in rows), partial=sum(row['partial'] for row in rows),
                **{field: dict(cases=sum(row[field] > 0 for row in rows), count=sum(row[field] for row in rows))
                   for field in ('tiles', 'off_starts', 'rr_domains')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--details', action='store_true')
    args = parser.parse_args()
    print(encode({name: review(name, args.details) for name in ('probe', 'panel')}).decode(), end='')

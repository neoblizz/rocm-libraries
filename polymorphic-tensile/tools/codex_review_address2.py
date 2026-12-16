#!/usr/bin/env python3
"""Usage: codex_review_address2.py REV — rederive the frozen RDNA endpoints and overlap certificates."""

import argparse
from collections import Counter, defaultdict
from functools import cache
import json
import math
import re
from statistics import median

from codex_review_archive2 import OUT, equal, keyed, panel
from codex_review_dispatch2 import BYTES, ceiling
from codex_review_graphrows import Snapshot, exact
from codex_review_library import unique
from codex_review_queue import require


@cache
def footprint(origin, stride, extent, count):
    mask = 0
    for index in range(extent):
        start = (origin + index * stride) % 4096
        for bucket in range(start // 256, (start + count - 1) // 256 + 1):
            mask |= 1 << (bucket % 16)
    return mask


def pair_bounds(masks):
    if len(masks) < 2:
        return 0., 0.
    pairs = math.comb(len(masks), 2)
    frequency = Counter(masks)
    certain = sum(math.comb(count, 2) for mask, count in frequency.items() if mask.bit_count() == 1)
    possible = sum(bool(mask & other) for index, mask in enumerate(masks) for other in masks[index + 1:])
    return certain / pairs, possible / pairs


class Geometry:
    def __init__(self, item):
        exact(item, arch='gfx1201', layout='TN', batch=1, cu=64, gsu=1)
        self.tile = tuple(map(int, item['mt'].split('x')))
        self.height, self.width, self.depth = map(int, (item['rows'], item['cols'], item['depth']))
        self.iters = ceiling(self.depth, self.tile[2])
        self.grid = ceiling(self.height, self.tile[0]), ceiling(self.width, self.tile[1])
        self.stagger, self.axis, self.shift = map(int, (item['stagger'], item['mapping'], item['shift']))
        self.words = [BYTES[value] for value in re.split('/|->', item['dtype'])]
        if len(self.words) == 1:
            self.words *= 3
        self.partial = int(item['ws_bytes'])
        self.volumes = (self.height * self.depth * self.words[0], self.width * self.depth * self.words[1])
        self.total = sum(self.volumes) + self.height * self.width * self.words[2]
        self.cold = min(1., max(self.volumes) / (64 << 20))
        self.waves = ceiling(math.prod(self.grid), 64)
        self.compute = 2 * self.waves * 64 * math.prod(self.tile) * self.iters / (64 * 2 * 512 * 2.97 / 640 * self.total)

    def schedule(self, name):
        axis = {'column': 0, 'map0': 0, 'map1': 1}.get(name, self.axis)
        shift = int(name[-1]) if name.startswith('shift') else self.shift
        starts = 0 if name in ('clamp', 'strip', 'pitch', 'panel') else self.stagger
        while (starts << shift) * self.tile[2] > self.depth:
            starts //= 2
        return axis, shift, max(1, min(self.grid[axis], starts))

    def pressure(self, name, parts=None):
        axis, shift, span = self.schedule(name)
        packed = name in ('strip', 'pitch', 'panel')
        lower = upper = 0.
        for side, tiles in enumerate(self.grid):
            length = self.tile[2] * self.words[side]
            stride = self.depth * self.words[side] + 256 * (name == 'pitch' and side == 1)
            masks = []
            for tile in range(min(64, tiles)):
                base = tile * (self.tile[side] * stride + 256 * (packed and side == 0))
                offset = length * ((tile % span) << shift) if side == axis else 0
                if parts is not None:
                    pitch = ceiling(self.iters, parts) if name == 'b4c' else 1
                    for group in range(parts):
                        start = offset if parts == 1 else group * length * pitch
                        masks.append(1 << (((base + start) // 256) % 16))
                else:
                    layout = length if side == 0 and name == 'strip' else stride
                    masks.append(footprint((base + offset) % 4096, layout, self.tile[side], length))
            forced, possible = pair_bounds(masks)
            weight = self.cold * self.volumes[side] / self.total / self.grid[1-side]
            lower += weight * forced
            upper += weight * possible
        return lower, upper

    def address(self, edit):
        name, _, packing = edit.partition('+')
        axis, shift, span = self.schedule(name)
        forced, possible = self.pressure(name)
        common = self.volumes[1-axis]
        lag = min(1., (span - 1) * (self.tile[2] << shift) / self.depth)
        reload = common / self.total * min(lag, min(1, (span - 1) * common / (64 << 20)) / self.waves)
        layout = 0
        if name in ('strip', 'panel', 'pitch'):
            layout = 4096 * (self.grid[0] - ceiling(self.grid[0], 16))
            if name == 'strip':
                layout -= self.volumes[0] / self.iters
            if name == 'pitch':
                layout += (self.width - 1) * 256
        convert = sum(2 * size for operand, size in zip('AB', self.volumes, strict=True) if operand in packing)
        return forced, possible, reload, (1 + layout / self.total) * (1 + convert / self.total)

    def split(self, edit):
        require(self.tile == (64, 64, 64) and self.words == [2, 2, 2] and self.partial == 4 and self.depth % 64 == 0,
                'unsupported split')
        parts = int(edit[1:].rstrip('crt'))
        base = self.pressure('keep', 1)[0]
        debt = self.pressure(edit, parts)[0]
        risk = sum(size for index, size in enumerate(self.volumes)
                   if self.grid[1-index] > 1 and edit != 'b4c' and 128 * parts > 512) / self.total
        spill = 2 * self.partial * parts * self.height * self.width / self.total
        return base, debt, risk, spill

    def interval(self, edit, prices):
        collision = prices['collision']
        if edit.startswith('b'):
            base, debt, risk, spill = self.split(edit)
            ratio = (max(self.compute, 1 + collision * debt + risk * prices['replay']) + spill) / max(
                self.compute, 1 + collision * base)
            return 'split', ratio, ratio
        if edit == 'extent_rule':
            edit = 'keep' if self.width <= 16 else 'clamp'
        old = self.schedule('keep')
        new = self.schedule(edit)
        if not edit.startswith(('strip', 'pitch', 'panel')) and (new == old or new[-1] == old[-1] == 1):
            return 'identity', 1., 1.
        before, after = self.address('keep'), self.address(edit)
        overlap = before[0] <= after[1] and after[0] <= before[1] and before[3] == after[3]

        def levels(terms):
            forced, possible, reload, serial = terms
            return (serial * max(self.compute, 1 + collision * forced),
                    serial * max(self.compute, 1 + collision * possible + reload))

        low, high = levels(before)
        floor, ceiling_price = levels(after)
        return 'always-overlap' if overlap else 'priceable', floor / high, ceiling_price / low


def replay(snapshot):
    rows = panel(snapshot)
    sets = {name: json.loads(snapshot.text(OUT + name + '.json'), object_pairs_hook=unique)['services']
            for name in ('prior', 'identified')}
    prices = {name: keyed(snapshot.csv(OUT + name + '.csv').values(), 'key') for name in sets}
    recorded = keyed(snapshot.csv(OUT + 'split-bounds.csv').values(), 'key')
    scored = snapshot.csv(OUT + 'scored.csv')
    counts, groups = Counter(), defaultdict(list)
    for key, row in rows.items():
        item = row['source']
        if row['family'] == 'stream':
            continue
        geo = Geometry(item)
        for arm, constants in sets.items():
            label, low, high = geo.interval(item['edit'], constants)
            saved = prices[arm][key,]
            exact(saved, path=label if label in ('identity', 'split') else 'address')
            equal(saved['lower_pct'], 100 * (low - 1), (key, arm, 'low'))
            equal(saved['upper_pct'], 100 * (high - 1), (key, arm, 'high'))
            if label in ('always-overlap', 'identity'):
                require(low <= 1 <= high and row['prices'][arm] == 0, (key, arm, label))
            counts[arm] += 1
        if row['family'] in ('removal', 'column', 'policy'):
            groups[row['family'], label].append(row)
        if item['edit'] not in ('b4', 'b4c'):
            continue
        certificate, clamp_low, clamp_high = geo.interval('clamp', sets['identified'])
        if certificate != 'always-overlap':
            continue
        base, debt, risk, spill = geo.split(item['edit'])
        require(geo.compute <= 1 and risk == 0 and clamp_low <= 1 <= clamp_high and base > 0, 'inactive assumption')
        minimum = 100 * (min(1 + spill, debt / base) - 1)
        result = recorded.pop((key,))
        exact(scored[int(result['scored_line'])], key=key)
        for suffix, name in (('on', 'keep'), ('off', 'clamp')):
            forced, possible = geo.pressure(name)
            equal(result['forced_' + suffix], forced, key)
            equal(result['possible_' + suffix], possible, key)
        _, split_ratio, _ = geo.interval(item['edit'], sets['identified'])
        for name, value in (('split_base', base), ('split_debt', debt), ('extra', spill), ('floor', geo.compute),
                            ('min_pct', minimum), ('measured_vs_clamp_pct', float(item['vs_clamp_pct']))):
            equal(result[name], value, (key, name))
        print(key, 'projected floor / ID interval floor / actual %', round(minimum, 5),
              round(100 * (split_ratio / clamp_high - 1), 5), result['measured_vs_clamp_pct'])
    require(not recorded and counts == {'prior': 659, 'identified': 659}, 'partial replay')
    saved = keyed(snapshot.csv(OUT + 'exposure.csv').values(), 'family', 'certificate')
    require(saved.keys() == groups.keys(), 'certificate coverage')
    for key, group in sorted(groups.items()):
        known = [row for row in group if row['floor'] is not None]
        exact(saved[key], n=len(group), problems=len({row['problem'] for row in group}), known_floor=len(known),
              zero_id=sum(row['prices']['identified'] == 0 for row in group),
              outside_floor_and_1pp=sum(abs(row['y']) > max(1, row['floor']) for row in known))
        equal(saved[key]['median_abs_observed_pct'], median(abs(row['y']) for row in group), key)
    print('verified intervals / certificate groups', dict(counts), len(groups))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    replay(Snapshot(parser.parse_args().revision))

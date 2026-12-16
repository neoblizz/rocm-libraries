#!/usr/bin/env python3
"""Usage: codex_review_dispatch2.py REV — replay 150 stream contrasts; bound common-dispatch compatibility."""

import argparse
from collections import Counter, defaultdict
import json
import math
import re
from statistics import median

from codex_review_archive2 import OUT, equal, keyed, panel
from codex_review_graphrows import Snapshot, exact
from codex_review_library import unique
from codex_review_queue import require


SPECS = {
    'gfx942': (304, 2.1, 5300, 34400, (2614.9, 1307.4, 163.4, 81.7)),
    'gfx950': (256, 2.4, 8000, 39300, (5033.2, 2516.6, 157.3, 78.6)),
}
BYTES = {'i8': 1, 'f8': 1, 'bf8': 1, 'f8n': 1, 'bf8n': 1, 'f16': 2, 'bf16': 2, 'f32': 4, 'i32': 4,
         'f64': 8, 'c32': 8, 'c64': 16}


def ceiling(size, unit):
    return (size + unit - 1) // unit


def schedule(mode, tiles, steps, cpus, grid, groups, parts):
    if mode == 'keep':
        rounds = ceiling(tiles * groups, cpus)
        return rounds * ceiling(steps, groups), rounds, 0, 0, 0
    if mode == 'static':
        workers = ceiling(grid, cpus)
        cuts = ceiling(grid, tiles) if grid >= tiles else (2 if tiles % grid else 1)
        return (workers * ceiling(tiles * steps, grid), workers * ceiling(tiles, grid),
                (min(steps, cuts) - 1).bit_length(), 0, 0)
    require(mode in ('queue', 'steal') and 0 < parts <= steps and grid <= tiles * parts, 'invalid queue')
    home = [len(range(index, grid, 8)) for index in range(8)]
    jobs = [len(range(index, tiles * parts, 8)) for index in range(8)]
    require(all(workers or count == 0 for count, workers in zip(jobs, home, strict=True)), 'no worker')
    rounds = max(ceiling(count, workers) for count, workers in zip(jobs, home, strict=True) if workers)
    tickets = [count + home[index] + (home[index - 1] if mode == 'steal' else 0) for index, count in enumerate(jobs)]
    require(sum(tickets) == tiles * parts + grid * (1 + (mode == 'steal')), 'ticket conservation')
    return rounds * ceiling(steps, parts), rounds, parts - 1, rounds + 1 + (mode == 'steal'), max(tickets)


def service(source, mode, parts, prices):
    units, clock, hbm, cache, rates = SPECS[source['arch']]
    exact(source, batch=1, cu=units)
    height, width, depth, grid, groups = [int(source[name]) for name in ('rows', 'cols', 'depth', 'grid', 'gsu')]
    tile_m, tile_n, step = map(int, source['mt'].split('x'))
    left, right, dest = [BYTES[name] for name in re.split('/|->', source['dtype'])]
    peak = dict(zip((1, 2, 4, 8), rates, strict=True))
    rate = peak[left // 2] / 4 if source['dtype'].startswith('c') else peak[max(left, right)]
    tile_area = tile_m * tile_n
    tiles = ceiling(height, tile_m) * ceiling(width, tile_n)
    steps = ceiling(depth, step)
    iterations, segments, levels, pops, tickets = schedule(mode, tiles, steps, units, grid, groups, parts)
    scale = 2.1 / clock
    load = prices['dependent_us'] * scale
    panel_bytes = step * (tile_m * left + tile_n * right)
    output = dest * tile_area
    partial = tile_area * int(source['ws_bytes'])
    per_cu = min(64 * clock * 1000, cache * 1000 / units)
    work = 2 * step * tile_area * units / (rate * 10**6)
    critical = iterations * max(load / 2, work, panel_bytes / per_cu) + segments * output / per_cu
    mandatory = depth * (height * left + width * right) + dest * height * width
    body = max(critical, mandatory / (1000 * hbm), tiles * (steps * panel_bytes + output) / (1000 * cache))
    if mode == 'keep':
        return body + (2 * groups * tiles * partial / 17200000 if groups > 1 else 0)
    tail = levels * (load + 2 * partial / per_cu) + segments * 218 / (1000 * clock)
    return body + tail + max(pops * load, tickets * prices['ticket_us'] * scale / 38)


def counts(snapshot, row):
    source = row['source']
    groups = int(source['gsu'])
    if row['path'] == 'steal_increment':
        return 'queue', (1, 1), (1, 1)
    if source['study'] == 'ws':
        require(groups == 1, 'unexpected WS split')
        return 'direct', (1, 1), (1, 1)
    record, = snapshot.lines(source['source'])
    exact(record, cell=source['cell'], solution=source['pin'], gsu_eff=groups)
    algorithm = 'direct'
    if groups > 1:
        algorithm, = re.findall('_GSUA(MBSK|MB)_', record['inc_kernel'])
        require('_AGGSUA0_' in record['inc_kernel'], 'adaptive launch')
    parallel = (row['path'] == 'static' and record['reduction'] == 'parallel' and
                int(source['grid']) >= 2 * int(record['tiles']))
    return algorithm, (1 + (groups > 1), 1), (1 + (algorithm == 'MB'), 1 + parallel)


def interval(base, edit, calls, delta, guard):
    before, after = calls
    lower, upper = 0., math.inf
    for sign in (-1, 1):
        edge = 1 + (delta + sign * guard) / 100
        coefficient = sign * (after - before * edge)
        bound = sign * (base * edge - edit)
        if coefficient < 0:
            lower = max(lower, bound / coefficient)
        elif coefficient > 0:
            upper = min(upper, bound / coefficient)
        elif bound < 0:
            return None
    return (lower, upper) if lower <= upper else None


def bound(group):
    events = Counter()
    eligible = {line: limits for line, limits in group if limits is not None}
    for start, end in eligible.values():
        events[start, 0] += 1
        events[end, 1] -= 1
    active, maximum = 0, 0
    for event in sorted(events):
        active += events[event]
        maximum = max(active, maximum)
    require(active == 0 and maximum <= len(eligible), 'invalid interval overlap')
    witness = next(((left, right) for left, (_, high) in eligible.items()
                    for right, (low, _) in eligible.items() if high < low), None)
    require((maximum < len(eligible)) == bool(witness), 'pairwise intersection')
    return len(group), len(eligible), maximum, witness


def audit(snapshot):
    rows = panel(snapshot)
    sources = snapshot.csv(OUT + 'scored.csv')
    plans = {name: json.loads(snapshot.text(OUT + name + '.json'), object_pairs_hook=unique)['services']
             for name in ('prior', 'identified')}
    archive = snapshot.csv(OUT + 'dispatch.csv')
    support = keyed(archive.values(), 'key')
    require(len(support) == 150 and {key for key, entry in rows.items() if entry['family'] == 'stream'} ==
            {key for key, in support}, 'stream support')
    groups, failures, losses = defaultdict(list), Counter(), defaultdict(list)
    for line, saved in archive.items():
        row = rows[saved['key']]
        source = row['source']
        require(sources[int(saved['scored_line'])]['key'] == row['id'], 'wrong source row')
        algorithm, initial, conditional = counts(snapshot, row)
        exact(saved, frame=row['frame'], algorithm=algorithm, gsu=source['gsu'], parts=row['parts'])
        ref, post = ('queue', 'steal') if row['path'] == 'steal_increment' else ('keep', row['path'])
        equal(saved['measured_pct'], row['y'], line)
        equal(saved['source_floor_pp'], row['floor'], line)
        for label, prices in plans.items():
            base, edit = (service(source, mode, row['parts'], prices) for mode in (ref, post))
            dispatch = prices['dispatch_us']
            ratio = (edit + initial[1] * dispatch) / (base + initial[0] * dispatch)
            equal(row['prices'][label], 100 * (ratio - 1), (line, label))
        equal(saved['base_nonlaunch_us'], base, line)
        equal(saved['edit_nonlaunch_us'], edit, line)
        for label, calls in [('frozen', initial), ('conditional', conditional)]:
            before, after = calls
            ratio = (edit + after * dispatch) / (base + before * dispatch)
            limits = sorted((100 * (edit / base - 1), 100 * (after / before - 1)))
            gap = max(0., limits[0] - row['y'], row['y'] - limits[1])
            for suffix, value in [('lower_pct', limits[0]), ('upper_pct', limits[1]), ('outside_pp', gap),
                                  ('predicted_pct', 100 * (ratio - 1)), ('ref', before), ('edit', after)]:
                equal(saved[label + '_' + suffix], value, (line, label, suffix))
            feasible = interval(base, edit, calls, row['y'], row['floor'])
            require((feasible is None) == (gap > row['floor']) == (saved[label + '_refuted'] == 'True'), line)
            for arch in (source['arch'], 'both'):
                groups[row['frame'], label, arch].append((line, feasible))
            for kind in ('all', algorithm):
                key = row['frame'], label, kind
                failures[key] += feasible is None
                losses[key].append(abs(math.log(ratio) - math.log1p(row['y'] / 100)))
    for saved in snapshot.csv(OUT + 'dispatch-summary.csv').values():
        for label in ('frozen', 'conditional'):
            key = saved['frame'], label, saved['algorithm']
            equal(saved['n'], len(losses[key]), key)
            equal(saved[label + '_refuted'], failures[key], key)
            equal(saved[label + '_log'], median(losses[key]), key)
    print('frame, path, architecture: total / individually feasible / maximum compatible / disjoint CSV lines')
    for key, group in sorted(groups.items()):
        print(*key, *bound(group))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    audit(Snapshot(parser.parse_args().revision))

#!/usr/bin/env python3
"""Usage: codex_review_queue.py [--occupancy CELL:A:Q:S ...] (fixed SK4 panel, CPU only).

Replay the line-service prediction and two logical counter schedules. No hardware
timing, solution selection, or inference of transfers from a reset word.
"""

import argparse
import csv
from dataclasses import dataclass
from io import StringIO
from itertools import chain
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]
BASE = '0327e72904d'
QUEUES = 8
UNITS = 304
FROZEN = {3: (6560, 6753, 6791), 8: (13952, 14028, 14066),
          12: (728, 364, 372), 24: (36480, 36746, 36784)}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def ceildiv(numerator, denominator):
    return (numerator + denominator - 1) // denominator


def dist(total):
    return [len(range(queue, total, QUEUES)) for queue in range(QUEUES)]


def check_transfers(items, workers, stolen):
    """Counts by victim queue for one complete persistent launch, no dummy work."""
    require(items >= workers >= QUEUES and len(stolen) == QUEUES, 'queue coverage')
    require(all(isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= capacity
                for value, capacity in zip(stolen, dist(items), strict=True)), 'victim capacity')
    require(0 in stolen, 'cyclic dependency: no queue could empty first')


def simulate(items, workers, serial):
    homes = dist(workers)
    useful = dist(items)
    limit = [useful[queue] + homes[queue] + homes[queue - 1] - 1 for queue in range(QUEUES)]
    counters = [0] * QUEUES
    home_misses = [0] * QUEUES
    steal_misses = [0] * QUEUES
    stolen = [0] * QUEUES
    claims = []
    groups = [[rank] for rank in range(QUEUES)] if serial else [list(range(QUEUES))]
    for block in groups:
        ready = [(rank, False) for rank in range(workers) if rank % QUEUES in block]
        while ready:
            following = []
            for rank, sticky in ready:
                for offset in ([1] if sticky else [0, 1]):
                    target = (rank + offset) % QUEUES
                    ticket = counters[target]
                    counters[target] = 0 if ticket >= limit[target] else ticket + 1
                    item = QUEUES * ticket + target
                    if item < items:
                        claims.append(item)
                        stolen[target] += offset
                        following.append((rank, bool(offset)))
                        break
                    misses = steal_misses if offset else home_misses
                    misses[target] += 1
            ready = following
    require(sorted(claims) == list(range(items)), 'not exactly once')
    require(not any(counters) and home_misses == homes and steal_misses == homes[-1:] + homes[:-1], 'reset')
    check_transfers(items, workers, stolen)
    require(stolen == ([0] + useful[1:] if serial else [0] * QUEUES), 'schedule')
    return sum(stolen)


@dataclass(frozen=True)
class Panel:
    tiles: int
    iterations: int
    factor: int
    panel: int
    output: int
    partial: int

    @property
    def items(self):
        return self.tiles * self.factor

    def cost(self, occupancy, edge, extra_tickets=0):
        work = self.tiles if edge == 'A' else self.items
        workers = min(work, UNITS * occupancy)
        layers = ceildiv(work, workers)
        if edge == 'A':
            return layers * (self.iterations * self.panel + self.output)
        homes = dist(workers)
        useful = dist(work)
        require(max(ceildiv(count, pool) for count, pool in zip(useful, homes)) == layers, 'makespan')
        busiest = max(count + homes[queue] + (homes[queue - 1] if edge == 'S' else 0)
                      for queue, count in enumerate(useful))
        fixup = 0 if self.factor == 1 else (self.factor + 1) * self.partial + extra_tickets
        return layers * (ceildiv(self.iterations, self.factor) * self.panel + self.output + fixup) + busiest


def read_table(tag):
    path = f'polymorphic-tensile/data/feature_enable_{tag}_gfx942.csv'
    text = subprocess.check_output(['git', 'show', f'{BASE}:{path}'], cwd=ROOT, text=True)
    return list(csv.DictReader(StringIO(text), strict=True))


def panels():
    original = read_table('checks')
    frozen = read_table('p2_frozen')
    by_cell = {int(row['cell']): row for row in frozen}
    require(len(by_cell) == len(frozen) == len(original) == 45, 'panel')
    widths = {4: 2, 7: 2, 11: 1, 12: 1, 13: 1, 14: 1}
    for cell in FROZEN:
        row = by_cell[cell]
        keys = 'M N B K solution mt0 mt1 depthu gsu'.split()
        require(all(original[cell - 2][key] == row[key] for key in keys), 'frozen source')
        height, width, batch, depth, _, tile_m, tile_n, unroll, _ = [int(row[key]) for key in keys]
        tiles = ceildiv(height, tile_m) * ceildiv(width, tile_n) * batch
        iters = ceildiv(depth, unroll)
        require([batch, tiles, iters, int(row['gsu_eff'])] == [1, int(row['tiles']), int(row['iters']), 1], cell)
        size_a, size_b, size_d = [widths[int(row['pt_' + key])] for key in ('DataTypeA', 'DataTypeB', 'DestDataType')]
        parts = 4 if cell == 12 else 1
        panel = unroll * (size_a * tile_m + size_b * tile_n)
        output = tile_m * tile_n * size_d
        partial = tile_m * tile_n * int(row['ws_bpe'])
        require(all(size % 128 == 0 for size in (panel, output, partial)), 'nonintegral line charge')
        yield cell, Panel(tiles, iters, parts, panel // 128, output // 128, partial // 128)


def occupancy(text):
    cell, incumbent, queue, steal = map(int, text.split(':'))
    require(cell in FROZEN and min(incumbent, queue, steal) > 0, text)
    return cell, (incumbent, queue, steal)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--occupancy', action='append', default=[], type=occupancy)
    entries = parser.parse_args().occupancy
    resident = dict(entries)
    require(len(entries) == len(resident) and (not entries or resident.keys() == FROZEN.keys()), 'incomplete occupancy')
    for cell, panel in panels():
        require(tuple(panel.cost(1, arm) for arm in 'AQS') == FROZEN[cell], 'one-resident reference')
        occupancy_by_arm = resident.get(cell, (1, 1, 1))
        costs = [panel.cost(occ, arm) for occ, arm in zip(occupancy_by_arm, 'AQS', strict=True)]
        contrasts = [(1, 0), (2, 0), (2, 1)]
        deltas = [f'{100 * (costs[num] / costs[den] - 1):+.3f}' for num, den in contrasts]
        workers = min(panel.items, UNITS * occupancy_by_arm[2])
        transfers = [simulate(panel.items, workers, serial) for serial in (False, True)]
        print(cell, 'occupancy', occupancy_by_arm, 'AQS', costs, 'Q/A S/A S/Q %', *deltas,
              'items workers', panel.items, workers, 'neighbor misses', workers, 'valid transfers', transfers)
        if panel.factor > 1:
            print('  add one serialized arrival per part on split path, Q/S:',
                  *(panel.cost(occ, arm, panel.factor) for occ, arm in zip(occupancy_by_arm[1:], 'QS')))
    for bad in chain(([1] * 8, [0] * 7, [0] * 9), ([val] + [0] * 7 for val in (-1, 9, 1.0, True))):
        try:
            check_transfers(64, 64, bad)
        except ValueError:
            continue
        raise ValueError(f'accepted impossible witness: {bad}')


if __name__ == '__main__':
    main()

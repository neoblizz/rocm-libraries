#!/usr/bin/env python3
"""Usage: codex_review_disjoint.py gfx1201:4352:128:16384:1:10613 [...]

Audit reservations, not measurements. Last fields are batch and full-library
index (not a scoped index or a UID). Reuse of an index is reported separately.
"""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import re

from codex_review_graphrows import Snapshot
from codex_review_queue import require


HISTORY = 'd41ad64c59a'


@dataclass(frozen=True)
class Problem:
    arch: str
    height: int
    width: int
    depth: int
    batch: int

    def __post_init__(self):
        require(self.arch in ('gfx1201', 'gfx942', 'gfx950'), self.arch)
        require(all(isinstance(value, int) and not isinstance(value, bool) and value > 0
                    for value in (*self.mnk, self.batch)), self)

    @property
    def mnk(self):
        return self.height, self.width, self.depth

    @property
    def swapped(self):
        return self.width, self.height, self.depth


def historical():
    base = Snapshot(HISTORY)
    groups = defaultdict(set)
    pins = defaultdict(list)
    predictions = base.csv('graph/eval/predictions.csv')
    scored = {row['mid']: row['usable'] for row in predictions.values()}
    require(len(scored) == len(predictions) == 1026 and Counter(scored.values()) == {'1': 893, '0': 133}, 'core')
    for row in base.csv('graph/measurements.csv').values():
        shape = Problem(row['arch'], *(int(row[key]) for key in ('M', 'N', 'K', 'batch')))
        if scored.pop(row['mid']) == '1':
            groups['core_scored'].add(shape)
        groups['core'].add(shape)
        pins[shape.arch, row['solution']].append((shape, row['case']))
    require(not scored, 'unbound core observations')
    peer = base.csv('graph/codex/measurements.csv')
    require(len(peer) == 1394 and sum(row['scope'] == 'test' for row in peer.values()) == 720, 'peer')
    for row in peer.values():
        shape = Problem(row['arch'], *(int(row[key]) for key in ('rows', 'cols', 'depth', 'batch')))
        if row['scope'] == 'test':
            groups['peer_scored'].add(shape)
        groups['peer'].add(shape)
    for stage in ('p2', 'p3'):
        for arch in ('gfx942', 'gfx950'):
            for row in base.csv(f'data/feature_enable_{stage}_frozen_{arch}.csv').values():
                require(row['arch'] == ('aquavanjaram' if arch == 'gfx942' else arch), stage)
                groups[stage].add(Problem(arch, *(int(row[key]) for key in ('M', 'N', 'K', 'B'))))
    for row in base.csv('data/benchset_gfx1201.csv').values():
        groups['benchset'].add(Problem('gfx1201', *(int(row[key]) for key in ('M', 'N', 'K', 'batch'))))
    for suffix in ('', 'd1_'):
        path = f'bench/gfx1201/results/uso_col_parity_{suffix}cells_gfx1201.csv'
        for row in base.csv(path).values():
            groups['parity'].add(Problem('gfx1201', int(row['N_out']), int(row['tokens']), int(row['K']), 1))
    return groups, pins


def parse(spec):
    require(re.fullmatch(r'gfx[0-9]+(?::[1-9][0-9]*){4}:(?:0|[1-9][0-9]*)', spec), 'arch:M:N:K:batch:index')
    arch, *dimensions, index = spec.split(':')
    return Problem(arch, *map(int, dimensions)), index


def audit(reservations):
    groups, pins = historical()
    menu = groups['core'] | groups['peer']
    scored = groups['core_scored'] | groups['peer_scored']
    extended = set.union(*groups.values())
    print('problem counts', {name: len(rows) for name, rows in groups.items()})
    print('scored/full/intersection/extended', len(scored), len(menu), len(groups['core'] & groups['peer']),
          len(extended), dict(sorted(Counter(row.arch for row in extended).items())))
    seen = set()
    conflicts = []
    for shape, index in reservations:
        require(re.fullmatch(r'0|[1-9][0-9]*', index), 'missing full index')
        exact = sorted(name for name, rows in groups.items() if shape in rows)
        broad = {row.mnk for row in extended if row.mnk in (shape.mnk, shape.swapped)}
        duplicate = shape.mnk in seen or shape.swapped in seen
        if broad or duplicate:
            conflicts.append(shape)
        seen.add(shape.mnk)
        reuse = pins[shape.arch, index]
        print(shape, 'exact', exact, 'any-arch/batch/either-axis', sorted(broad), 'reservation overlap', duplicate,
              'core index', index, 'rows/problems', len(reuse), len({problem for problem, _ in reuse}),
              dict(sorted(Counter(case for _, case in reuse).items())))
    require(seen and not conflicts, ('empty or non-disjoint under conservative screen', conflicts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reservation', nargs='+', type=parse, metavar='arch:M:N:K:batch:index')
    audit(parser.parse_args().reservation)

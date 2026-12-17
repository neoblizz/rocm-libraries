#!/usr/bin/env python3
"""Usage: codex_review_frame5.py [GRAPH_REV] — audit structural support, independent of phase-four prices."""

import argparse
from collections import Counter
import re

from codex_review_corefolds import cell_of, load
from codex_review_cross4 import read
from codex_review_graphrows import Snapshot
from codex_review_holdout4 import SPLIT, holdout
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_series5 import BASE
from codex_review_support4 import archive, collisions, id_sets, keys


PANEL = 'graph/codex-struct/panel.json'
M4 = 'data/graph_mag2_m4_set_gfx1201.csv'
LEDGER = 'graph/measurements.csv'
MAG = '387bb31a581'
STRUCT = '069bcc8985a'


def structure(row):
    return {field: row[field] for field in ('arch', 'dtype', 'dtypeB', 'transA', 'transB', 'layoutA',
                                            'M', 'N', 'K', 'batch', 'MT0', 'MT1', 'DU', 'PGR', 'WGM', 'SU',
                                            'mapping', 'shift', 'GSU_inc', 'SU_eff_override', 'bpe_d',
                                            'ws_bpe', 'occupancy')}


def states(graph, row):
    state = cell_of(structure(row), False)
    for field in ('base_edit', 'edit'):
        state, _, errors = graph.apply_edit(state, graph.parse_edit(row[field]))
        require(not errors, (row['mid'], field, errors))
        yield graph.mechanism_state(state)['g']


def registered(base, held):
    panel = read(base, PANEL)
    pins = {pin['index']: pin for pin in panel['pins']}
    require(len(pins) == len(panel['pins']) == 15, 'pin roster')
    for field, width in (('uid', 18), ('symbol_sha256', 64)):
        values = {pin[field] for pin in pins.values()}
        pattern = r'[1-9][0-9]+' if field == 'uid' else r'[0-9a-f]+'
        require(len(values) == len(pins) and all(len(value) == width and re.fullmatch(pattern, value)
                                                for value in values), 'missing or aliased ' + field)
    occupied = {keys(row) for row in held.values()}
    e_shapes = {row['problem'] for row in held.values()}
    names, shapes, counts, design = set(), set(), Counter(), {}
    for case in panel['cases']:
        pin = pins[case['index']]
        key = keys(dict(arch='gfx1201', dtype='f16', solution=str(pin['index']),
                        MT0=str(pin['height']), MT1=str(pin['width']), DU=str(pin['step'])))
        shape = ('gfx1201', *(str(case[field]) for field in ('rows', 'cols', 'depth')), '1')
        if case['role'] == 'design':
            design[case['name']] = (shape in e_shapes, key in occupied)
            continue
        require(case['role'] in ('id', 'test'), 'unknown STRUCT role')
        require(case['name'] not in names and shape not in shapes and shape not in e_shapes, 'shape exposure')
        require(all(entry.tile != key.tile and entry.pin != key.pin for entry in occupied), 'E kernel overlap')
        names.add(case['name'])
        shapes.add(shape)
        counts[case['family']] += 1
    require(len(names) == 25 and len(design) == 5 and len(panel['cases']) == 30, 'dropped attempts')
    print('STRUCT historical attempts', dict(counts), 'no E key or problem overlap')
    print('design only (problem, kernel in E)', design)
    return panel


def frame(target):
    base = Snapshot(BASE)
    require(ancestor(BASE, target.rev) and ancestor(BASE, 'origin/polymorphic-tensile'), 'publication')
    for source, files in ((MAG, (LEDGER, SPLIT, M4)), (STRUCT, (PANEL, 'graph/codex-struct/scores.json'))):
        require(ancestor(source, BASE), 'unpublished data pin')
        original = Snapshot(source)
        for path in files:
            require(target.text(path) == base.text(path) == original.text(path), 'changed source ' + path)
    rows, held, spill = holdout(target)
    problems = {row['problem'] for row in held.values()}
    axes = Counter('absent' if not row['solution'] else 'index' if row['solution'].isdigit() else 'other'
                   for row in held.values())
    print('E', len(held), len(problems), dict(axes), 'problems also among excluded rows', len(problems & spill))
    m4 = set()
    for row in base.csv(M4).values():
        require(row['solution_index'] == '10555', 'M4 index')
        m4.add(('gfx1201', *(row[field] for field in ('N_out', 'tokens', 'K')), '1'))
    meeting = [row for row in held.values() if row['problem'] in m4 and row['solution'] == '10555']
    require(len(m4) == 3 and len(meeting) == 36, 'M4 bridge')
    print('M4 index + problem in E', dict(Counter(row['case'] for row in meeting)))
    split = {mid: row for mid, row in rows.items() if row['case'] == 'option_b'}
    require(len(split) == 12 and not split.keys() & held.keys(), 'split frame')
    prior = id_sets(archive())['camp-kept']
    require(collisions(split, dict(enumerate(prior))).keys() == split.keys(), 'not all found in ID')
    transitions = Counter()
    with load(base) as graph:
        for row in held.values():
            if row['family'] == 'streamk+ws':
                continue
            require(row['arch'] == 'gfx1201', 'unexpected region')
            transitions[tuple(states(graph, row))] += 1
    require(transitions == {(1, 1): 253}, 'split activation changed')
    print('all option_b', len(split), 'excluded; E local modeled g before/after', dict(transitions))
    return held, registered(base, held)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph', nargs='?')
    args = parser.parse_args()
    frame(published('graph-reuse', args.graph))

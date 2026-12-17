#!/usr/bin/env python3
"""Usage: codex_review_menu5.py [GRAPH_REV] [HANDOFF_REV] — identify menu overlap and WGM aliases."""

import argparse
import json

from codex_review_corefolds import cell_of, load
from codex_review_graphrows import Snapshot
from codex_review_library import unique
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require
from codex_review_series5 import BASE


SCHEMA = 'polymorphic-tensile/graph-v2-pattern/1'
MEASUREMENTS = 'graph/measurements.csv'
GATES = 'data/codex_col_transpose_gates.csv'


def invalid(value):
    raise ValueError(value)


def document(snapshot, path):
    return json.loads(snapshot.text(path), object_pairs_hook=unique, parse_constant=invalid)


def inventory(snapshot):
    files = git('ls-tree', '--name-only', '-r', snapshot.rev, '--', PREFIX + 'graph/patterns/').decode()
    records = {}
    for path in files.splitlines():
        if path.endswith('.json'):
            record = document(snapshot, path.removeprefix(PREFIX))
            name = record['id']
            require(isinstance(name, str) and name and name not in records, 'empty or duplicate pattern ID')
            records[name] = record
    return records


def signature(record):
    if record.get('schema') != SCHEMA:
        return record.get('schema')
    return (record['trigger']['edit'], record['compensation']['edit'],
            record['compensation'].get('params'), record['compensation'].get('replaces_trigger', False),
            record['requirement'], record['needs'], record.get('applicability'), record.get('kind', 'performance'),
            record.get('admissible', True), record.get('unpriced', False))


def overlap(snapshot, records, original):
    require(original.keys() <= records.keys(), 'retired IDs')
    native = {name: record for name, record in records.items() if record.get('schema') == SCHEMA}
    added = sorted(records.keys() - original.keys())
    changed = sorted(name for name in original if signature(records[name]) != signature(original[name]))
    graph = document(snapshot, 'graph/graph-v2.json')
    actions = [edge['proposal']['ops'] for edge in graph['edges'] if 'proposal' in edge]
    literal = {name for name, record in native.items() if record['compensation']['edit'] in actions}
    eligible = {name for name, record in native.items() if record.get('admissible', True)
                and not record.get('unpriced', False) and record.get('kind', 'performance') == 'performance'}
    counts = (len(records), len(native), len(eligible), len(actions), len(literal), len(literal & eligible))
    print(snapshot.rev[:11], 'all/native/eligible/edge templates/literal/literal eligible', counts,
          'eligible without literal templates', sorted(eligible - literal), 'added', added, 'changed', changed)
    require(not changed, 'review changed action, trigger or eligibility')
    return counts


def alias(snapshot):
    base = Snapshot(BASE)
    require(base.text(GATES) == snapshot.text(GATES) and base.text(MEASUREMENTS) == snapshot.text(MEASUREMENTS),
            'historical packet or measurement frame changed')
    rows = base.csv(GATES)
    patch, private = rows[26], rows[27]
    for row, arm, word in [(patch, 'P', '08010001'), (private, 'V', '08010008')]:
        require([row[field] for field in ('arm', 'full', 'uid', 'mode', 'internalArgs', 'internalArgs1', 'bad_elements')]
                == [arm, '10132', '366143595750346751', '2', '01200001', word, '0'], 'scope or packet drift')
    require(patch['packet_sha256'] != private['packet_sha256'] and
            all(patch[field] == private[field] for field in ('exact_D_sha256', 'columns_D_sha256', 'general_D_sha256')),
            'P/V control changed')
    measured, = [row for row in base.csv(MEASUREMENTS).values() if row['mid'] == 'm6efb93ad76']
    require(measured['solution'] == '10132', 'geometry reference')
    cell = dict(cell_of(measured, False), PGR=2, shift=1, mapping=0, uso=2)
    with load(snapshot) as model:
        target = model.final_action(dict(cell, WGM=1))
        shift_only = model.final_action(dict(cell, WGM=8))
        before = model.final_action(dict(cell, WGM=8, shift=2))
    require(before != shift_only, 'shift not distinguished')
    print(snapshot.rev[:11], 'packet words distinct; final_action conflates P/V:', target == shift_only)
    return target == shift_only


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph', nargs='?')
    parser.add_argument('handoff', nargs='?')
    args = parser.parse_args()
    require(ancestor(BASE, 'origin/polymorphic-tensile'), 'unavailable historical base')
    base = Snapshot(BASE)
    original = inventory(base)
    require(overlap(base, original, original) == (15, 10, 8, 8, 7, 6) and alias(base), 'historical controls')
    for name, revision in [('graph-reuse', args.graph), ('codex-handoff', args.handoff)]:
        snapshot = published(name, revision)
        overlap(snapshot, inventory(snapshot), original)
        alias(snapshot)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Usage: codex_review_overlay.py REV [--previous REV]. Inspect the published graph without executing peer code."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
import re

from codex_review_graphrows import Snapshot
from codex_review_queue import require


PROBLEM = 'arch dtype transA transB M N K batch'.split()
FRAME = 'source edit_id edit base_edit'.split()


def unique(rows, field):
    keys = [row[field] for row in rows]
    require(all(keys) and len(keys) == len(set(keys)), 'missing or duplicate ' + field)
    return set(keys)


def schema(snapshot):
    graph = json.loads(snapshot.text('graph/graph-v2.json'))
    current = graph['schema'] == 'polymorphic-tensile/graph-v2/3'
    if current:
        for edge in graph['edges']:
            require(not {'src', 'dst', 'kind'} & edge.keys(), 'ambiguous edge')
            edge.update(src=edge['source'], dst=edge['target'], kind=edge['type'])
    base = snapshot.text(graph['overlay_of']['path'])
    prior = json.loads(base)
    require(sha256(base.encode()).hexdigest().startswith(graph['overlay_of']['sha256_16']) and
            all(len(prior[key]) == graph['overlay_of'][key] for key in ('nodes', 'edges')), 'v1 provenance')
    nodes = unique(graph['nodes'], 'id') | set(prior['nodes'])
    edges = unique(graph['edges'], 'id')
    dangling, missing = defaultdict(list), defaultdict(list)
    perf = {'sign', 'magnitude', 'regime', 'confidence', 'provenance'}
    substitution = {'duty', 'cost', 'regime', 'edit', 'confidence', 'provenance'}
    if current:
        substitution.update(perf | {'proposal', 'admissible'})
    for edge in graph['edges']:
        for key in ('src', 'dst'):
            if edge[key] not in nodes:
                dangling[edge[key]].append((edge['id'], edge['kind']))
        for key in {'perf': perf, 'substitution': substitution}.get(edge['kind'], set()):
            if edge.get(key) in (None, '', [], {}):
                missing[key].append(edge['id'])
    print(snapshot.rev[:11], 'v1', len(prior['nodes']), 'merged nodes', len(nodes), 'overlay edges', len(edges))
    broken = {name: kind for refs in dangling.values() for name, kind in refs}
    print('dangling endpoints', len(dangling), 'references', sum(map(len, dangling.values())),
          'edges', len(broken), dict(Counter(broken.values())))
    for key, refs in dangling.items():
        print(' unresolved', key, len(refs), refs[0][0])
    print('missing fields', {key: (len(refs), refs[0]) for key, refs in missing.items()})
    for kind in ('perf', 'substitution'):
        print(kind, 'confidence labels', dict(Counter(str(edge.get('confidence')) for edge in graph['edges']
                                                       if edge['kind'] == kind)))
    return len(broken) + sum(map(len, missing.values()))


def cited(source):
    timing, separator, context = source.partition('; ')
    if separator:
        require(re.fullmatch(r'data/[\w-]+\.(?:csv:[1-9]\d*|json#\d+)', context), source)
    composite = re.fullmatch(r'(origin/pt/[\w-]+@[0-9a-f]+:polymorphic-tensile/)graph/edits/'
                             r'[\w-]+\.json#measurements\[\d+\] \((data/[\w-]+\.json:[\d,-]+)\)', timing)
    if composite:
        timing = ''.join(composite.groups())
    path, spec = timing.rsplit(':', 1)
    refs = []
    for token in spec.split(','):
        require(re.fullmatch(r'[1-9]\d*(?:-[1-9]\d*)?', token), (source, token))
        start, _, end = token.partition('-')
        require(int(start) <= int(end or start) < 10**7, 'line range')
        refs.extend((path, index) for index in range(int(start), int(end or start) + 1))
    require(len(refs) == len(set(refs)), source)
    return refs


def key(row, fields):
    return tuple(row[field] for field in fields)


def overlap(rows, field, roster, purge=False):
    affected = set()
    for value in {row[field] for row in rows}:
        test = [row for row in rows if row[field] == value]
        excluded = {row['cell_key'] for row in test} if purge else set()
        train = {entry for row in rows if row[field] != value and row['cell_key'] not in excluded
                 for entry in roster[row['mid']]}
        affected.update(row['mid'] for row in test if train.intersection(roster[row['mid']]))
    return affected


def ledger(snapshot):
    rows = list(snapshot.csv('graph/measurements.csv').values())
    unique(rows, 'mid')
    for row in rows:
        require(all(key(row, PROBLEM)) and all(int(row[field]) > 0 for field in ('M', 'N', 'K', 'batch')),
                (row['mid'], 'shape'))
        require(math.isfinite(float(row['meas_pct'])) and float(row['meas_pct']) > -100, row['mid'])
        if row['noise_pct']:
            require(0 <= float(row['noise_pct']) < math.inf, row['mid'])
    print('ledger', len(rows), 'distinct citations', len({row['source'] for row in rows}),
          'distinct typed problems', len({key(row, PROBLEM) for row in rows}))
    print('valid', dict(Counter(row['valid'] for row in rows)))
    accepted = [row for row in rows if row['valid'] == 'yes']
    for label, test in [('incomplete', lambda row: 'incomplete' in row['coverage']),
                        ('zero strict', lambda row: row['coverage'].startswith('0 strict')),
                        ('absent noise', lambda row: not row['noise_pct']),
                        ('no pin', lambda row: not row['solution']),
                        ('no geometry', lambda row: not all(key(row, ('MT0', 'MT1', 'DU')))),
                        ('no baseline', lambda row: not row['base_us'])]:
        ids = [row['mid'] for row in accepted if test(row)]
        print('valid=yes', label, len(ids), ids[:2])
    accepted = [row for row in accepted if not row.get('exclude')]
    print('valid=yes and not explicitly excluded', len(accepted))
    slots = {row['mid']: cited(row['source']) for row in accepted}
    problem = {row['mid']: [key(row, PROBLEM)] for row in accepted}
    for partition in ('case', 'token_band', 'k_band', 'rho_band'):
        ready = [row for row in accepted if row[partition]]
        raw, exact, post_raw, post_problem = [overlap(ready, partition, roster, purge)
                                             for purge in (False, True) for roster in (slots, problem)]
        print('naive', partition, len(ready), 'overlap: source lines', len(raw), 'typed problem', len(exact),
              'after cell_key only: source', len(post_raw), 'problem', len(post_problem))
        if partition == 'case':
            print('source-sharing cases', dict(Counter(row['case'] for row in ready if row['mid'] in raw)))
            for roster, targets in [(slots, raw), (problem, post_problem)]:
                if targets:
                    first = min(targets)
                    print(' example', [(row['mid'], row['edit_id'], row['solution']) for row in ready
                                       if set(roster[first]).intersection(roster[row['mid']])][:6])
    return rows


def drift(rows, previous):
    prior = list(previous.csv('graph/measurements.csv').values())
    if 'mid_a5dd3377f7b' in rows[0] and 'mid_a5dd3377f7b' not in prior[0]:
        old = {row['mid']: row for row in prior}
        linked = [row for row in rows if row['mid_a5dd3377f7b']]
        aliases = unique(linked, 'mid_a5dd3377f7b')
        require(len(old) == len(prior) and aliases <= old.keys(), 'unknown crosswalk')
        fields = 'edit_id arch M N K batch shape selection solution meas_pct'.split()
        narrower, modified = [], Counter()
        for row in linked:
            origin = row['mid_a5dd3377f7b']
            before = old[origin]
            require(key(row, fields) == key(before, fields), origin)
            physical = set(cited(row['source']))
            earlier = set(cited(before['source']))
            require(physical <= earlier, origin)
            if physical < earlier:
                narrower.append(origin)
            modified.update(name for name in ('dtype', 'source', 'edit', 'base_edit', 'case')
                            if row[name] != before[name])
        print('previous', previous.rev[:11], 'linked', len(linked), 'retired', sorted(old.keys() - aliases),
              'narrowed', sorted(narrower), 'metadata revisions', dict(modified))
        return 0
    original = {row['mid']: key(row, FRAME) for row in prior}
    revised = {row['mid']: key(row, FRAME) for row in rows}
    changed = sorted(name for name in original.keys() & revised.keys() if original[name] != revised[name])
    print('previous', previous.rev[:11], 'reassigned or modified mid', len(changed), '/',
          len(original.keys() & revised.keys()))
    for name in changed[:2]:
        print(name, original[name][:2], '->', revised[name][:2])
    return len(changed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    parser.add_argument('--previous')
    args = parser.parse_args()
    snapshot = Snapshot(args.rev)
    issues = schema(snapshot)
    rows = ledger(snapshot)
    if args.previous:
        issues += drift(rows, Snapshot(args.previous))
    return int(bool(issues))


if __name__ == '__main__':
    raise SystemExit(main())

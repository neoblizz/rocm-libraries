#!/usr/bin/env python3
"""Usage: codex_review_schema4.py MAG_REV — independent D0 metadata, source counts, integrity and edge reach."""

import argparse
from collections import Counter
from hashlib import sha256
import json

from codex_review_cross4 import read
from codex_review_d0build4 import BASE, RECORD, V2
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require
from codex_review_support4 import archive


ADDED = '3a01f1bedde'
OLD_BASE = 'c477dc8dae1'
P3 = '880050e8a71'
P3_SCORE = 'graph/eval/p3_heldout.json'
ORIGINAL = '9520120628b7ae4b2192e54b1a81417c6242c192d7e2bb1cfb8be8be58a3fc0b'
FORECAST = '6b3f88e1293e75a8db6192a0b83ebe207a0f00dbabf9c2afa6739c947bb97f40'
SCHEMA = 'polymorphic-tensile/graph-core-p3-frozen/1'


def frozen(path, revision, digest, base):
    require(ancestor(revision, base.rev), 'unreachable pin')
    original = git('show', revision + ':' + PREFIX + path)
    require(sha256(original).hexdigest() == digest and original == base.text(path).encode(), 'base pin mismatch')
    return original


def confidence(edge):
    kind, weight, items = (edge[name] for name in ('kind', 'weight', 'evidence'))
    require(weight > 0 and items, 'empty support')
    if kind == 'derivation':
        require(weight == len(items), 'incomplete derivation sites')
        pure = sum(site.get('pure') is True for site in items)
        if pure == len(items):
            return 'high', f'derivation-pure: all {pure} site(s) pure'
        return 'medium', f'derivation-not-pure: {pure} of {weight} site(s) pure'
    if kind == 'constraint':
        return 'medium', f'constraint-static: {weight} reject site(s), guard attribution unverified'
    if kind == 'codegen':
        entry, = items
        return 'low', f"codegen-cooccurrence: {entry['count']} function(s)"
    require(kind == 'empirical', 'unexpected kind')
    verdicts = {item['verdict'] for item in items}
    require(verdicts <= {'survives', 'family-structure', 'weakened'}, 'class verdict')
    survives = sorted(item['arch'] for item in items if item['verdict'] == 'survives')
    if survives:
        return 'low', 'empirical-survives: ' + ','.join(survives)
    return 'unrated', 'empirical-no-survivor: ' + ','.join(sorted(verdicts))


def migration(target, base):
    old = read(base, BASE)
    require(old['schema'] == 1 and json.dumps(old, sort_keys=True, indent=1).encode() ==
            frozen(BASE, OLD_BASE, ORIGINAL, base), 'old graph serialization')
    nodes = {name for name, node in old['nodes'].items() if name == node['id']}
    require(len(nodes) == len(old['nodes']) == 456, 'node IDs')
    ids, ratings = set(), Counter()
    for edge in old['edges']:
        left, right = edge['src'], edge['dst']
        require({left, right} <= nodes and (edge['directed'] or left <= right), 'endpoints/order')
        key = f"v1:{edge['kind']}:{left}->{right}"
        require(key not in ids, 'ID collision')
        ids.add(key)
        rating, basis = confidence(edge)
        ratings[rating] += 1
        edge.update(id=key, confidence=rating, confidence_basis=basis)
    expected = json.dumps(old | dict(schema=2), indent=1, sort_keys=True)
    require(expected == target.text(BASE) and len(ids) == 4023, 'nonmetadata change or wrong rating')
    print('exact parameter graph bytes;', len(ids), 'edges', dict(ratings))
    return nodes, ids


def p3(target, base):
    migration = published('graph-mag-2', ADDED)
    require(ancestor(migration.rev, target.rev), 'not migrated')
    record = frozen(RECORD, P3, FORECAST, base)
    expected = b'{\n "schema": ' + json.dumps(SCHEMA).encode() + b',' + record[1:]
    require(expected == target.text(RECORD).encode() and read(target, RECORD)['schema'] == SCHEMA, 'P3 drift')
    origin = git('rev-parse', P3).decode().strip()
    touched = git('log', '--full-history', '-m', '--format=%H %P', target.rev, '--', PREFIX + RECORD).decode()
    touches = []
    for line in touched.splitlines():
        commit, *parents = line.split()
        if len(parents) < 2:
            touches.append(commit)
        else:
            raw = git('show', commit + ':' + PREFIX + RECORD)
            require(raw == (expected if ancestor(migration.rev, commit) else record), 'merge changed record')
    require(touches == [migration.rev, origin], 'forecast history')
    previous = read(base, P3_SCORE)
    current = read(target, P3_SCORE)
    rule = current['trusted_snapshot'].pop('rule')
    require(rule != previous['trusted_snapshot'].pop('rule') and previous == current, 'P3 scores changed')
    print('P3 exact insertion; forecast history', [item[:11] for item in touches], 'score unchanged except pin rule')


def overlay(target, previous, nodes, edges):
    data = read(target, V2)
    bound = data['overlay_of']
    require(bound['nodes'] == len(nodes) and bound['edges'] == len(edges) and bound['path'] == BASE and
            bound['sha256_16'] == sha256(target.text(BASE).encode()).hexdigest()[:16], 'broken base link')
    declared = {node['id'] for node in data['nodes']}
    universe = nodes | declared
    current = {edge['id']: edge for edge in data['edges']}
    require(len(declared) == len(data['nodes']) and len(current) == len(data['edges']) and not edges & current.keys(),
            'collision in overlay')
    for name, edge in current.items():
        require({edge['source'], edge['target']} <= universe, ('endpoint', name))
        if edge['type'] in ('perf', 'performance', 'substitution'):
            require(all(edge[field] for field in ('sign', 'regime', 'magnitude', 'provenance', 'confidence')), name)
    older = {edge['id']: edge for edge in read(previous, V2)['edges']}
    require(older.keys() <= current.keys(), 'lost historical edge')
    print('overlay', len(declared), len(current), 'changed existing', sum(current[key] != item for key, item in older.items()),
          'new', sorted(current.keys() - older.keys()))


def check(target):
    base = archive()
    nodes, edges = migration(target, base)
    p3(target, base)
    overlay(target, base, nodes, edges)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    check(published('graph-mag-2', parser.parse_args().graph))

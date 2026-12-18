#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_panel.py REV:graph/...-plan.json ... | --multiples REV PANEL ... (CPU only)."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

from review9_clock import blob, require, sha
from review9_panel import RELEASES, encoded, inspect_table, prior, problem, read, unpack_plan


DATA = Path.home() / 'pt-data'
FIELDS = ('uid', 'symbol', 'body', 'problem')


def close(blocked, links):
    pending = list(blocked)
    while pending:
        unseen = links.get(pending.pop(), set()) - blocked
        pending.extend(unseen)
        blocked.update(unseen)


def identities(rows, proof=False):
    for field in ('id', *FIELDS):
        if proof and field == 'problem':
            continue
        require(len({row[field] for row in rows}) == len(rows), 'duplicate ' + field)
    require(all(row['problem'] == problem(row['cell']) for row in rows), 'problem binding')
    return {row[field] for row in rows for field in FIELDS}


def location(name):
    paths = dict(RELEASES, EqBias='codex-eval10/eqbias')
    owner = 'codex-xcov11' if name == 'Single' or name.startswith('Pack') else 'codex-cover11'
    if name == 'TypeTNExplicit' or name.startswith(('Mixed', 'EqFn', 'PlainE')):
        owner = 'codex-tcov11'
    return DATA / paths.get(name, owner + '/' + name) / 'Tensile/library/gfx942'


def multiples(revision, *panels):
    axes = {'BoundSizeMultiple': 'K', 'Free0SizeMultiple': 'M', 'Free1SizeMultiple': 'N'}
    for panel in panels:
        prefix = 'graph/eval11/' + panel.lower() + '-'
        raw = blob(revision, prefix + 'plan.json')
        kernels = blob(revision, prefix + 'kernels.json') if 'kernels_sha256' in json.loads(raw) else None
        frame = unpack_plan(raw, kernels)
        groups = defaultdict(list)
        for row in frame['rows']:
            groups[row['release'], frame['kernels'][row['uid']]['table']].append(row)
        failures = []
        for (release, table), rows in groups.items():
            library = read(location(release) / (table + '.dat.zlib'))
            solutions = {item['index']: item for item in library['solutions']}
            for row in rows:
                item = solutions[row['index']]
                require(encoded(item['solutionUid']) == row['uid'] and item['problemPredicate']['type'] == 'And',
                        'wrong predicate binding')
                for term in item['problemPredicate']['value']:
                    if term['type'] not in axes:
                        continue
                    axis = axes[term['type']]
                    require(term['index'] in (-1, 0) and term['value'] > 0, 'predicate dimension')
                    size = row['cell'][axis]
                    if size % term['value']:
                        failures.append((row['id'], axis, size, term['value']))
        print(panel, 'rows', len(frame['rows']), 'multiple failures', len(failures), failures[:12])


def tables(plan, names, links, rows):
    targets = defaultdict(list)
    for row in rows:
        targets[row['release'], plan['kernels'][row['uid']]['table']].append(row)
    for name in sorted(names):
        folder = location(name)
        manifest = plan['releases'][name]['images']
        for filename, digest in manifest.items():
            require(sha((folder / filename).read_bytes()) == digest, filename)
        for table in read(folder / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib').values():
            inspect_table(folder, table, targets.pop((name, table), []), plan, links)
    require(not targets, 'unbound table')


def registry():
    raw = blob('f3e3214129a', 'graph/eval11/history.json')
    require(sha(raw) == 'c5ca8bf2ddae8acd1c26e46321e298862b2a8b90177fd2e36c2c689f625ef940', 'history')
    book = json.loads(raw)
    keys = book['keys']
    expected = {encoded(int(value)) for value in keys['uid'] if int(value) > 0}
    for field in ('symbol', 'body', 'problem'):
        expected.update(keys[field])
    plan = json.loads(blob('268675db651', 'graph/eval10/l2-plan.json'))
    blocked = prior(plan, DATA, 'l2')
    links = defaultdict(set)
    tables(plan, plan['releases'], links, [])
    close(blocked, links)
    require(not blocked.intersection(identities(plan['rows'])), 'L2 overlaps prior exposure')
    blocked.update(identities(plan['rows']))
    close(blocked, links)
    print('through L2', len(blocked), 'independent identities; missing', len(blocked - expected),
          'additional exclusions', len(expected - blocked))
    require(blocked == expected, 'ledger mismatch')
    return expected, links


def main(*specs):
    blocked, links = registry()
    for code, bodies in json.loads(blob('cd2dc2e0738', 'graph/eval11/extent.json'))['collisions'].items():
        for body in bodies:
            links[body].add(code)
            links[code].add(body)
    for spec in specs:
        revision, path = spec.split(':', 1)
        raw = blob(revision, path)
        kernels = None
        if 'kernels_sha256' in json.loads(raw):
            kernels = blob(revision, path.removesuffix('-plan.json') + '-kernels.json')
        plan = unpack_plan(raw, kernels)
        rows = plan['rows']
        proof = plan['schema'] == 'cover11/proof/1'
        fresh = identities(rows, proof)
        if any('code' in row for row in rows):
            codes = {row['code'] for row in rows}
            require(proof or len(codes) == len(rows), 'trimmed text alias')
            for row in rows:
                links[row['body']].add(row['code'])
                links[row['code']].add(row['body'])
            fresh.update(codes)
        tables(plan, plan['releases'], links, rows)
        close(blocked, links)
        hits = {field: sum(row[field] in blocked for row in rows) for field in FIELDS}
        print(spec, sha(raw), len(rows), hits, Counter((row['ga'], row['natural'], row['parts']) for row in rows))
        if not proof:
            require(not blocked.intersection(fresh), 'exposure')
        blocked.update(fresh)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--multiples']:
        multiples(*sys.argv[2:])
    else:
        main(*sys.argv[1:])

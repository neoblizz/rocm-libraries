#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m gfx1201_10.traversal [--write]. S8 disjoint WGM draw."""

import argparse
from collections import Counter, defaultdict

from detaxis.packet import uid_number
from gfx1201_9 import panel as prior
from gfx1201_9.screen import ARCHIVE, crosswalk, tracked, wave1
from gfx1201_10 import panel as first
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


BASE = 'c0fa050da289760d47b8bb3877a1bcdc2bd8656e'
OUT = first.OUT / 'wgm'
DATA = first.DATA / 'wgm'
CASES = OUT / 'panel.jsonl'
INVENTORY = OUT / 'inventory.json'
PRICES = OUT / 'predictions.jsonl'
RULE = ROOT / 'graph/edits' / (first.SESSION + '-wgm-freeze.json')
SEED = 'gfx1201-10/WGM/1217'


def replicas(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row['cohort'], row['sum']].append((sha(f"{SEED}:replica:{row['uid']}".encode()), row['id']))
    chosen = [item for group in groups.values() for item in sorted(group)[:(len(group) + 2) // 3]]
    return [key for _, key in sorted(chosen)]


def register():
    audit = dict(base=BASE, panels={}, hits={}, files={}, archive_sha256=sha(verified(ARCHIVE, BASE)))
    excluded = {}

    def exclude(blocked, identities):
        lookup = crosswalk(identities)

        def include(name, indices):
            present = set(indices) & identities.keys()
            if present:
                audit['files'][name] = len(present)
                blocked['index'].update(present)

        for path, size in ((prior.SAMPLE, 1300), (prior.CASES, 264), (first.CASES, 264)):
            cases = prior.read_lines(path)
            require(len(cases) == size, 'prior registration missing')
            audit['panels'][str(path.relative_to(ROOT))] = dict(n=size, sha256=sha(verified(path, BASE)))
            for case in cases:
                identity = identities[case['solution_index']]
                fields = ('symbol',) if path == prior.SAMPLE else ('body', 'code', 'symbol')
                require(identity['uid'] == str(uid_number(case['uid'])) and
                        all(identity[key] == case[key] for key in fields), 'prior identity drift')
                blocked['index'].add(case['solution_index'])
        for key, group in parse(ARCHIVE.read_bytes()).items():
            include('archive/' + key, group['indices'])
        include('wave1-nominal', {index for token in wave1() for index in lookup.get(token.encode(), ())})
        scanned = set()
        for name, indices in tracked(lookup, BASE, ('notes', 'handoff')):
            include(name, indices)
            scanned.add(name)
        require(set(audit['panels']) <= scanned and all('graph/perfwave9/' + plan + '.json' in scanned
                for plan in ('plan', 'c-plan', 'd-plan', 'inline-plan', 'e-plan')), 'incomplete exposure audit')
        prior.expand(blocked, identities)
        excluded.update(blocked)
        audit.update(scanned=len(scanned), release_indices=len(blocked['index'] & identities.keys()))

    inventory, rows = prior.panel(seed=SEED, exclude=exclude)
    for position, row in enumerate(rows):
        row.update(id=f'w{position:03}', cohort='multi' if row['starts'] > 1 else 'single')
        for field in ('index', 'uid', 'symbol', 'body', 'code'):
            value = str(uid_number(row['uid'])) if field == 'uid' else row['solution_index' if field == 'index' else field]
            hits = audit['hits'].setdefault(field, [])
            if value in excluded[field]:
                hits.append(row['id'])
    require(not any(audit['hits'].values()), 'exposed launch')
    inventory.update(exposure=audit, cohorts=Counter(row['cohort'] for row in rows), replicas=replicas(rows),
                     sample_sha256=sha(prior.json_lines(rows)))
    return rows, inventory


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    rows, inventory = register()
    if options.write:
        OUT.mkdir(exist_ok=True)
    publish(CASES, prior.json_lines(rows), options.write)
    publish(INVENTORY, encode(inventory), options.write)
    print({key: inventory[key] for key in ('counts', 'pool_codes', 'sampled_strata', 'cohorts')})
    print('replicas', len(inventory['replicas']), 'hits', inventory['exposure']['hits'])

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.panel [--write]."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from detaxis.packet import uid_number
from gfx1201_9 import panel as prior
from gfx1201_9.screen import ARCHIVE, crosswalk, tracked, wave1
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


BASE = '117f0c31d76373f47f6f0789eefcb00ebf3fd1ad'
SESSION = 'codex-gfx1201-10'
DATA = Path.home() / 'pt-data' / SESSION
OUT = ROOT / 'graph/gfx1201-10'
CASES = OUT / 'panel.jsonl'
INVENTORY = OUT / 'inventory.json'
SCREEN = OUT / 'screen.json'
MANIFEST = OUT / 'remap.json'
PRICES = OUT / 'predictions.jsonl'
RULE = ROOT / 'graph/edits' / (SESSION + '-freeze.json')
SEED = 'gfx1201-10/1217'


def replicas(rows):
    groups = defaultdict(list)
    for row in rows:
        key = row['cohort'], row['sum']
        groups[key].append((sha(f"{SEED}:replica:{row['uid']}".encode()), row['id']))
    chosen = [item for group in groups.values() for item in sorted(group)[:(len(group) + 2) // 3]]
    return [label for _, label in sorted(chosen)]


def register():
    audit = dict(base=BASE, files={}, archive_sha256=sha(verified(ARCHIVE, BASE)))
    excluded = {}

    def exclude(blocked, identities):
        lookup = crosswalk(identities)

        def include(name, indices):
            seen = set(indices) & identities.keys()
            audit['files'][name] = len(seen)
            blocked['index'].update(seen)

        registered = prior.read_lines(prior.CASES)
        require(len(registered) == 264 and sha(verified(prior.CASES, BASE)) ==
                parse(verified(prior.INVENTORY, BASE))['sample_sha256'], 'phase 9 registration changed')
        for row in registered:
            identity = identities[row['solution_index']]
            require(identity['uid'] == str(uid_number(row['uid'])) and all(
                row[key] == identity[key] for key in ('code', 'body', 'symbol')), 'phase 9 library drift')
            blocked['index'].add(row['solution_index'])
        for key, group in parse(ARCHIVE.read_bytes()).items():
            include('archive/' + key, group['indices'])
        include('wave1-nominal', {index for token in wave1() for index in lookup.get(token.encode(), ())})
        scanned = 0
        plans = ('plan', 'c-plan', 'd-plan', 'inline-plan', 'e-plan')
        required = {f'graph/perfwave9/{name}.json' for name in plans}
        for name, indices in tracked(lookup, BASE, ('notes', 'handoff')):
            if indices or name in required:
                include(name, indices)
            scanned += 1
        require(required <= audit['files'].keys(), 'missing exposure source')
        prior.expand(blocked, identities)
        excluded.update(blocked)
        audit.update(scanned=scanned, axis=1300, phase9=len(registered),
                     release_indices=len(blocked['index'] & identities.keys()))

    inventory, rows = prior.panel(seed=SEED, exclude=exclude)
    checks = dict(index='solution_index', uid='uid', symbol='symbol', body='body', code='code')
    audit['hits'] = {key: [row['id'] for row in rows if (
        str(uid_number(row[field])) if key == 'uid' else row[field]) in excluded[key]]
        for key, field in checks.items()}
    require(not any(audit['hits'].values()), 'exposed registration')
    audit.update(inventory=sha(encode(inventory)), cleared=[row['id'] for row in rows],
                 replicas=replicas(rows), destinations=Counter(row['dest'] for row in rows),
                 layouts=Counter(row['layout'] for row in rows))
    return rows, inventory, audit


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    write = parser.parse_args().write
    rows, inventory, audit = register()
    if write:
        OUT.mkdir(parents=True, exist_ok=True)
    publish(CASES, prior.json_lines(rows), write)
    publish(INVENTORY, encode(inventory), write)
    publish(SCREEN, encode(audit), write)
    print({key: inventory[key] for key in ('counts', 'pool_codes', 'sampled_strata', 'cohorts', 'sample_sha256')})
    print('replicas', len(audit['replicas']), 'exclusions', audit['release_indices'], 'hits', audit['hits'])

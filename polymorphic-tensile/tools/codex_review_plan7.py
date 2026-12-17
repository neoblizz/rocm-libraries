#!/usr/bin/env python3
"""Usage: tools/codex_review_plan7.py [--ledger SHA] [--split SHA]. No device calls or outcomes."""

import argparse
from collections import Counter, defaultdict
from math import ceil
from statistics import mean

from codex_review_exposure7 import (BASE, LOCAL, PRIMARY, anchor, blob, counts, encode, extend,
                                    inverse, key, keys, parse, pin, prior, require, sha, uid_string, unique)


def steering(revision):
    document = parse(blob(pin(revision, 'pt/graph-steer-6'), 'graph/steer6/exposure-ledger.json'))
    minimum, _ = prior()
    blocked = defaultdict(set)
    for name in ('hard', 'soft'):
        tier = document['keys'][name]
        require(counts(tier) == document['counts'][name], 'ledger count')
        extend(blocked, tier)
    blocked['uid'] = {uid_string(int(uid)) for uid in blocked['uid']}
    local = {key(LOCAL, item.split('|')[2]) for item in minimum['index'] if item.startswith(LOCAL + '|')}
    for name, values in minimum.items():
        require((local if name == 'index' else values) <= blocked[name], 'missing ' + name)
    require(minimum['body'] <= set(document['keys']['hard']['body']), 'soft-only text')
    blocked['index'] = minimum['index']
    return dict(blocked)


def disjoint(first, second):
    for field in ('uid', 'symbol', 'index', 'body', 'macro', 'problem'):
        require(first[field] and second[field] and first[field].isdisjoint(second[field]), 'collision: ' + field)


def service(rows, post, keep=None):
    """Support and diagonal leverage of C2's unconstrained design (not the constrained fit)."""
    calibration, target = {}, defaultdict(list)
    for row in rows:
        cell = row['cell']
        size = cell['M'] * cell['N'] * (4 * row['parts'] + (2 if post else -2))
        if row['role'] == 'probe':
            if keep is not None and row['id'] not in keep:
                continue
            group = (row['index'], row['level'])
            pair = calibration.setdefault(group, {})
            require(cell['K'] not in pair, 'duplicate probe depth')
            pair[cell['K']] = size
        elif not row['exact']:
            target[row['stratum']].append(size)
    values = {group: pair[512] for group, pair in calibration.items()
              if set(pair) == {512, 1024} and pair[512] == pair[1024]}
    require((keep is not None or len(values) == 6) and len(values) >= 4 and len(set(values.values())) >= 2,
            'inadequate matched probes')
    center = mean(values.values()) if post else 0
    norm = sum((value - center) ** 2 for value in values.values())
    leverage = {group: (size - center) ** 2 / norm + (1 / len(values) if post else 0)
                for group, size in values.items()}
    low, high = min(values.values()), max(values.values())
    return dict(range_bytes=[low, high], peak_group=max(leverage, key=leverage.get), peak=max(leverage.values()),
                outside={name: [sum(size < low for size in sizes), sum(size > high for size in sizes)]
                         for name, sizes in target.items()})


def bound(row, kernel, mapping):
    arch, case, uid = row['arch'], row['cell'], row['uid']
    require(row['anchor'] in kernel['anchors'], 'wrong source')
    source = anchor(arch, uid, kernel, row['anchor'])
    require(row['source'] == source['problem'] and row['exact'] is (row['problem'] == row['source'])
            and row['exact'] is (row['stratum'] == 'exact'), 'binding or transfer label')
    require(row['body'] == kernel['abi']['text_sha256'] and row['layout'] == kernel['layout']
            and row['layout'] == case['transA'] + case['transB'], 'text or transpose')
    for field in ('uid', 'symbol', 'index', 'macro'):
        require(encode(row[field]) == encode(source[field]), 'different ' + field)
    for field in ('DU', 'MT0', 'MT1', 'dtype', 'batch'):
        require(encode(case[field]) == encode(source['cell'][field]), 'cell ' + field)
    parts = row['parts']
    tiles = ceil(case['M'] / case['MT0']) * ceil(case['N'] / case['MT1'])
    slots = (304 if arch == PRIMARY else 32) * kernel['recipe']['size']['CUOccupancy']
    require(row['tiles'] == tiles and row['slots'] == slots and case['GSU'] == 1 and parts in (2, 4)
            and row['edit'] == f'add_node(SummationSplit,g={parts},GSUC=0,GA=2)'
            and row['base'] == 'add_node(USO,mode=1)' and case['K'] >= parts * case['DU'], 'split closure')
    require(row['workspace'] == 4 * parts * case['M'] * case['N'] <= 128 << 20
            and row['padded'] == 4 * parts * tiles * case['MT0'] * case['MT1'] <= 256 << 20, 'workspace')
    if row['role'] == 'probe':
        require(row['stratum'] == 'probe' and case['K'] in (512, 1024) and case['K'] % (parts * case['DU']) == 0,
                'bad probe regime')
    else:
        require(row['role'] == 'test', 'unexpected role')
        if not row['exact']:
            near = row['stratum'] == 'near2'
            require(tiles < slots and near == (2 * tiles >= slots) == (case['K'] < 6144)
                    and parts == (4 if row['stratum'] == 'long4' else 2), 'wrong stratum')
    result = keys(row, kernel['aliases'], row['body'], mapping)
    result['problem'].add(row['source'])
    return result


def support(frame, inventory, arch, blocked, candidates):
    registered = frame['panels'][arch]
    pool = inventory['panels'][arch]
    for field in ('images', 'libraries', 'post'):
        require(encode(pool[field]) == encode(registered[field]), 'different release')
    mapping = inverse(arch, pool['images'])
    selected = [row for row in frame['rows'] if row['arch'] == arch]
    roles = {name: defaultdict(set) for name in ('probe', 'test')}
    uid_strata, admissions = defaultdict(list), set()
    for row in selected:
        uid = row['uid']
        kernel = pool['kernels'][uid]
        require(encode(registered['kernels'][uid]) == encode({name: value for name, value in kernel.items()
                                                              if name != 'anchors'}), 'inventory mismatch')
        extend(roles[row['role']], bound(row, kernel, mapping))
        uid_strata[uid].append(row['stratum'])
        for problem in (row['source'], row['problem']):
            admissions.add((uid, row['index'], row['symbol'], row['body'], row['macro'], problem))
    for role in roles.values():
        disjoint(role, blocked)
    disjoint(*roles.values())
    require(len(selected) == len({row['problem'] for row in selected}) and uid_strata.keys() == registered['kernels'].keys()
            and len(uid_strata) == sum(len(role['body']) for role in roles.values()), 'repeated problem or body')
    require(len(candidates) == len(admissions) and all(record['arch'] == arch and not record['declared_soft']
            and record['build'] == pool['libraries']['library/libhipblaslt.so'] for record in candidates)
            and admissions == {(row['uid'], row['index'], row['symbol'], row['body'], row['macro'], row['problem'])
                               for row in candidates}, 'candidate export')
    totals = Counter(row['stratum'] for row in selected)
    for strata in uid_strata.values():
        require(strata == ['probe'] * 6 or sorted(strata) == ['bridge2', 'long4', 'near2']
                or sorted(strata) == ['bridge2', 'exact', 'long4', 'near2'], 'missing stratum')
    return dict(groups=totals, main=service(selected, False), post=service(selected, True),
                admissions=len(admissions), by_role={role: counts(items) for role, items in roles.items()})


def split(revision, blocked):
    full = pin(revision, 'pt/codex-splitcost')
    raw = blob(full, 'graph/splitcost/plan.json')
    frame = parse(raw)
    require(sha(raw) == 'eaabfc7b3b0391545655e51c6650c40085b0b80efafeebaa72ca4f9b9253e37a', 'not C2')
    original = blob(pin(frame['inventory'], 'pt/codex-splitcost'), 'graph/splitcost/inventory.json')
    require(sha(original) == frame['inventory_sha256'] and frame['revision'] == BASE, 'inventory or base')
    graph = parse(blob(full, 'graph/edits/codex-splitcost-plan.json'))
    require(graph['evidence'] == {'graph/splitcost/plan.json': sha(raw)}, 'wrong graph source')
    expected = unique((row['id'], row) for row in frame['rows'])
    require(len(expected) == len(graph['rows']) == 175, 'wrong planned support')
    for row, linked in zip(frame['rows'], graph['rows'], strict=True):
        require(encode(linked) == encode({field: row.get(field) for field in linked}), 'graph projection')
    return {arch: support(frame, parse(original), arch, blocked,
                          parse(blob(full, f'graph/splitcost/CANDIDATES-{arch}.json')))
            for arch in (PRIMARY, LOCAL)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ledger', default='d9871fcac46')
    parser.add_argument('--split', default='d6719b7c22e')
    args = parser.parse_args()
    print(encode(split(args.split, steering(args.ledger))).decode(), end='')

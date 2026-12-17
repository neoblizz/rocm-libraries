#!/usr/bin/env python3
"""Usage: tools/codex_review_exposure8.py [--keys] [--ledger SHA]. Check the exclusions from Git."""

import argparse
from collections import defaultdict
import re

from codex_review_exposure7 import (LOCAL, PRIMARY, blob, counts, encode, extend, git, inverse,
                                    key, keys, parse, prior, require, sha, uid_string, unique)
from codex_review_plan7 import bound, disjoint
from codex_review_usotail7 import packets


BASE = '6cec8bbf141795f115aba95fe9242cb18c6d28be'


def pin(revision, target):
    require(re.fullmatch('[a-f0-9]{10,40}', revision), 'expected commit ID')
    commit = git('rev-parse', '--verify', revision + '^{commit}')
    git('merge-base', '--is-ancestor', BASE, commit)
    git('merge-base', '--is-ancestor', commit, f'origin/pt/{target}')
    return commit


def data(name):
    return parse(blob(BASE, 'graph/' + name + '.json'))


def aliases(row, kernel, mapping):
    body, macro = row['body'], row['macro']
    recipe = kernel['recipe']
    require(kernel['abi'].get('text_sha256', kernel['abi'].get('body')) == body
            and kernel['macro'] == macro and recipe['arch'] == row['arch']
            and recipe['index'] == row['index'] and recipe['uid'] == row['uid']
            and recipe['symbol_sha256'] == row['symbol'], 'incumbent mismatch')
    group = keys(row, kernel['aliases'], body, mapping)
    for alias in kernel['aliases']:
        require(alias.get('body', body) == body and alias['macro'] == macro, 'unbound alias')
    return group


def earlier():
    ledger = data('steer6/exposure-ledger')
    blocked = defaultdict(set)
    for tier in ('hard', 'soft'):
        entries = ledger['keys'][tier]
        require(counts(entries) == counts({field: set(seq) for field, seq in entries.items()})
                == ledger['counts'][tier], 'ledger 6 coverage')
        extend(blocked, entries)
    blocked['uid'] = {uid_string(int(uid)) for uid in blocked['uid']}
    minimum, _ = prior()
    local = {key(LOCAL, item.split('|')[2]) for item in minimum['index'] if item.startswith(LOCAL + '|')}
    require(blocked['index'] == local, 'unknown ledger 6 index namespace')
    blocked['index'] = minimum['index']
    for field, values in minimum.items():
        require(values <= blocked[field], 'missing prior ' + field)
    return blocked


def split():
    plan, supplement = data('splitcost/plan'), data('splitcost/supplement')
    inventory = data('splitcost/inventory')
    require(sha(encode(inventory)) == plan['inventory_sha256'], 'wrong inventory')
    combined = plan['rows'] + supplement['rows']
    lookup = unique((row['id'], row) for row in combined)
    require(len(lookup) == 187 and len(plan['rows']) == 175, 'C roster')
    assigned = set()
    for role, expected in [('test', 141), ('probe', 36)]:
        passed = data('splitcost/' + role)['passed']
        require(len(passed) == expected and all(lookup[case]['role'] == role for case in passed), 'C timing')
        assigned.update(passed)
    blocked = defaultdict(set)
    for row in combined:
        arch = row['arch']
        panel = plan['panels'][arch]
        kernel = panel['kernels'][row['uid']]
        mapping = inverse(arch, panel['images'])
        group = aliases(row, kernel, mapping)
        group['problem'].add(row['source'])
        original = inventory['panels'][arch]['kernels'][row['uid']]
        require(encode(kernel) == encode({name: value for name, value in original.items() if name != 'anchors'})
                and group == bound(row, original, mapping), 'C source/run binding')
        extend(blocked, group)
    require(len({lookup[tag]['body'] for tag in assigned}) == 49 and len(blocked['body']) == 51
            and len(blocked['problem']) == 228, 'C exclusions')
    return blocked


def natural(name, arch, size):
    plan = data('origami/usotail/' + name)
    mapping = inverse(arch, plan['release']['images'])
    blocked = defaultdict(set)
    for row in plan['rows']:
        require(row['arch'] == arch, 'U architecture')
        kernel = plan['kernels'][row['uid']]
        packets(row, kernel)
        extend(blocked, aliases(row, kernel, mapping))
    require(len(plan['rows']) == len(plan['kernels']) == len(blocked['body']) == size, 'U roster')
    return blocked


def history():
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    blocked = earlier()
    report = {'prior': counts(blocked)}
    for name, group in [('C', split()), ('U6', natural('local', LOCAL, 6)),
                        ('U4', natural('probe', PRIMARY, 8)), ('U11', natural('panel', PRIMARY, 32))]:
        disjoint(blocked, group)
        report[name] = counts(group)
        extend(blocked, group)
    report['union'] = counts(blocked)
    return dict(blocked), report


def ledger(revision, minimum):
    raw = blob(pin(revision, 'graph-steer-7'), 'graph/steer7/exposure-ledger.json')
    doc = parse(raw)
    reference = minimum.copy()
    expected = earlier()
    inherited = {field: set(values) for field, values in data('steer6/exposure-ledger')['keys']['hard'].items()}
    inherited['uid'] = {uid_string(int(value)) for value in inherited['uid']}
    for group in (reference, expected):
        group['index'] = {key(LOCAL, value.split('|')[2]) for value in group['index'] if value.startswith(LOCAL + '|')}
    tiers = {}
    for name in ('hard', 'soft'):
        tier = {field: set(values) for field, values in doc['keys'][name].items()}
        tier['uid'] = {uid_string(int(value)) for value in tier['uid']}
        require(counts(tier) == counts(doc['keys'][name]) == doc['counts'][name]
                and tier.keys() == reference.keys(), 'ledger keys')
        tiers[name] = tier
    for kind in reference:
        hard, soft = tiers['hard'][kind], tiers['soft'][kind]
        require(hard.isdisjoint(soft), 'ledger tiers overlap')
        require(inherited[kind] <= hard and reference[kind] <= hard | soft
                and (reference[kind] - expected[kind]) <= hard, 'missing exclusion: ' + kind)
    result = {field: hard | tiers['soft'][field] for field, hard in tiers['hard'].items()}
    local = inverse(LOCAL, data('origami/usotail/local')['release']['images'])
    require(all(re.fullmatch(r'gfx1201\|(0|[1-9]\d*)', value) for value in result['index']), 'index namespace')
    report = dict(sha256=sha(raw), union=counts(result), extra=counts({field: values - reference[field]
                  for field, values in result.items()}))
    result['index'] = {key(LOCAL, local, value.split('|')[1]) for value in result['index']}
    require(all(value.startswith((LOCAL + '|' + local + '|', PRIMARY + '|')) for value in minimum['index']),
            'not one local release')
    result['index'].update(minimum['index'])
    return result, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--keys', action='store_true')
    parser.add_argument('--ledger')
    args = parser.parse_args()
    exclusions, summary = history()
    if args.ledger:
        exclusions, summary['steering'] = ledger(args.ledger, exclusions)
    rendered = encode({field: sorted(values) for field, values in exclusions.items()})
    summary['sha256'] = sha(rendered)
    print((rendered if args.keys else encode(summary)).decode(), end='')

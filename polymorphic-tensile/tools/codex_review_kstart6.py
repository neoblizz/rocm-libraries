#!/usr/bin/env python3
"""Usage: tools/codex_review_kstart6.py SPLIT_GFX942 SPLIT_GFX1201 A6_DIR [--keys]. CPU-only prior exposure audit."""

import argparse
from collections import defaultdict
from pathlib import Path

from codex_review_panels6 import (
    DEMAND, LOCAL, REMOTE, SPLIT, blob, encode, encoded, git, history, parse, require, sha, table,
)


def exposed(panel, rows, folder, arch):
    """Resolve aliases of every registered body, including support failures and unpriced gates."""
    solutions, shapes, _, inverse, bodies = table(arch, folder, panel)
    aliases = defaultdict(list)
    for index, record in sorted(solutions.items()):
        number = record['solutionUid']
        require(inverse[number] == index, 'inconsistent release inverse')
        symbol = record['kernelName']
        aliases[bodies[symbol]].append(dict(uid=encoded(number), index=index, symbol=sha(symbol.encode())))
    selected = set()
    require(len({row['problem'] for row in rows}) == len(rows)
            and {row['uid'] for row in rows} == panel['kernels'].keys(), 'missing or duplicate registration')
    for row in rows:
        kernel = panel['kernels'][row['uid']]
        body = kernel['abi']['text_sha256']
        shape = tuple(row['cell'][field] for field in ('M', 'N', 'batch', 'K'))
        identity = {key: row[key] for key in ('uid', 'index', 'symbol')}
        require(isinstance(row['index'], int) and not isinstance(row['index'], bool)
                and shapes[shape] == row['index'] and identity in aliases[body],
                'unresolved exposed identity')
        if 'aliases' in kernel:
            require(encode(kernel['aliases']) == encode(aliases[body]), 'incomplete declared aliases')
        selected.add(body)
    records = [item for body in sorted(selected) for item in aliases[body]]
    require(len(records) == len({item['uid'] for item in records}), 'non-unique release UID')
    return dict(uids={item['uid'] for item in records}, symbols={item['symbol'] for item in records},
                bodies=selected, problems={row['problem'] for row in rows}, macros={row['macro'] for row in rows})


def expanded(remote, local, demand):
    git('merge-base', '--is-ancestor', DEMAND, 'origin/polymorphic-tensile')
    git('merge-base', '--is-ancestor', SPLIT, 'origin/pt/codex-splitx')
    base = history(local)
    panel = parse(blob(DEMAND, 'graph/origami/demand/panel.json'))
    split = parse(blob(SPLIT, 'graph/splitx/plan.json'))
    admissions = {}
    for arch, folder in ((REMOTE, remote), (LOCAL, local)):
        subset = [row for row in split['rows'] if row['arch'] == arch]
        admissions[arch] = {'split': exposed(split['panels'][arch], subset, folder, arch)}
    released = panel['device'] | dict(kernels=panel['kernels'], matcher='EqualityMatching', available=411)
    admissions[REMOTE]['demand'] = exposed(released, panel['rows'], demand, REMOTE)
    results, counts = {}, {}
    for arch, sets in admissions.items():
        merged = base[arch].export() | dict(bodies=[])
        counts[arch] = {}
        for label, fields in sets.items():
            counts[arch][label] = {key: len(values) for key, values in fields.items()}
            for key, values in fields.items():
                if key in ('uids', 'symbols', 'bodies', 'problems'):
                    require(values.isdisjoint(merged[key]), f'{label} prior {key} overlap')
                merged[key] = sorted(values.union(merged[key]))
        results[arch] = merged
    return results, counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gfx942', type=Path)
    parser.add_argument('gfx1201', type=Path)
    parser.add_argument('demand', type=Path)
    parser.add_argument('--keys', action='store_true', help='emit original history plus expanded registration keys')
    args = parser.parse_args()
    keys, counts = expanded(args.gfx942, args.gfx1201, args.demand)
    print(encode(keys if args.keys else dict(sha256=sha(encode(keys)), phase5=counts)).decode(), end='')

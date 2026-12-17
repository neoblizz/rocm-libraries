#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.aliases [--write]. CPU audit of B1, never a sampler."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_library import encoded, read, unbundle
from codex_review_r2pins import metadata
from graph_origami.evidence import csv_rows, encode, parse, publish, require, sha, unique, verified
from splitx.forecast import DEMAND, LEDGER_HASH, STEERING, cross_check, text
from splitx.protocol import DATA, OUT, PANEL, PLAN, plan, uid_number
from splitx.register import BASE, LEDGER, LIB, LOCAL, PRIMARY, blob, exposure


FAIRPAIR = 'bench/gfx1201/results/fairpair_benchset_selection_gfx1201.csv'
ALIASES = OUT / 'aliases.json'


def macro(arch, record):
    require(all(record['problemType'][field] == 'BFloat16' for field in ('aType', 'bType')), 'non-BF16 input')
    size = record['sizeMapping']
    return '|'.join(map(str, [arch, 'bf16', *size['macroTile'][:2], size['depthU']]))


def prior(frame):
    keys, provenance = exposure()
    require(provenance == frame['exposure'], 'changed B1 history')
    raw = blob(STEERING, LEDGER)
    require(sha(raw) == LEDGER_HASH, 'wrong historical ledger')
    tiers = parse(raw)['keys']
    pins = set()
    for tier in tiers.values():
        for name in keys:
            keys[name].update(map(int, tier[name]) if name == 'uid' else tier[name])
        pins.update(int(key.split('|')[1]) for key in tier['index'] if key.startswith(LOCAL + '|'))
    require('gfx1201|4034' in tiers['soft']['index'] and 'gfx1201|4034' not in tiers['hard']['index'],
            'wrong historical tier')
    peer = cross_check(frame)
    demand = parse(blob(DEMAND, 'graph/origami/demand/panel.json'))
    for kernel in demand['kernels'].values():
        for item in kernel['aliases']:
            keys['uid'].add(uid_number(item['uid']))
            keys['symbol'].add(item['symbol'])
    for name in ('problem', 'macro'):
        keys[name].update(item[name] for item in demand['rows'])
    keys['body'] = {item['text'] for item in demand['rows']}
    return keys, pins, peer


def identity(arch, record, bodies):
    name = record['kernelName']
    return dict(index=record['index'], uid=encoded(record['solutionUid']), symbol=sha(name.encode()),
                body=sha(bodies[name]), macro=macro(arch, record))


def resolve(arch, panel):
    folder = LIB if arch == LOCAL else DATA / arch
    require(all(Path(name).name == name and sha((folder / name).read_bytes()) == digest
                for name, digest in panel['images'].items()), 'different B1 device library')
    image, = (folder / name for name in panel['images'] if name.endswith('.co'))
    table = read(image.with_suffix('.dat.zlib'))
    lookup = read(folder / f'TensileLiteLibrary_lazy_{arch}_Mapping.dat.zlib')
    inverse = read(folder / f'TensileLiteLibrary_lazy_{arch}_UidMapping.dat.zlib')
    matcher, = table['library']['rows']
    shapes = unique((tuple(item['key']), item['index']) for item in matcher['library']['table'])
    records = unique((record['index'], record) for record in table['solutions'])
    with TemporaryDirectory() as tmp:
        bodies = unbundle(image, int(arch[3:]), Path(tmp))
    require({record['kernelName'] for record in records.values()} == bodies.keys(), 'incomplete symbol table')
    for index, record in records.items():
        require(inverse[record['solutionUid']] == index and lookup[max(key for key in lookup if key <= index)]
                == image.stem, 'wrong UID or image mapping')
    return shapes, records, {index: identity(arch, record, bodies) for index, record in records.items()}


def clusters(rows, shapes, identities):
    groups = {}
    seen = set()
    for row in rows:
        shape = tuple(row['cell'][key] for key in ('M', 'N', 'batch', 'K'))
        item = identities[shapes[shape]]
        expected = {key: row[key] for key in ('index', 'uid', 'symbol', 'body', 'macro')}
        require(row['id'] not in seen and encode(item) == encode(expected), 'unbound registered identity')
        seen.add(row['id'])
        group = groups.setdefault(item['body'], dict(macro=item['macro'], cases=[], aliases=[]))
        group['cases'].append(row['id'])
    for index, item in sorted(identities.items()):
        if item['body'] in groups:
            group = groups[item['body']]
            require(index == item['index'] and item['macro'] == group['macro'], 'inconsistent alias')
            group['aliases'].append({key: item[key] for key in ('index', 'uid', 'symbol')})
    return groups


def collision(arch, rows, identities, keys):
    require(all(row[key] not in keys[key] for row in rows for key in ('problem', 'macro', 'body')),
            'direct history or demand hit')
    selected = {row['macro'] for row in rows}
    bodies = {row['body'] for row in rows}
    matches = [item for item in identities.values() if uid_number(item['uid']) in keys['uid']
               or item['symbol'] in keys['symbol'] or f"{arch}|{item['index']}" in keys['index']]
    hits = [item for item in matches if item['body'] in bodies or item['macro'] in selected]
    require([item['index'] for item in hits] == ([4034] if arch == LOCAL else []), 'unexpected historical hit')
    return dict(prior_matches=len(matches), collisions=hits)


def proxy(rows, pins, shapes, records, identities):
    raw = verified(FAIRPAIR, BASE)
    old, = (row for row in csv_rows(raw) if row['group'] == 's0148')
    shape = (int(old['M']), int(old['N']), 1, int(old['K']))
    require(old['dtype'] == 'BBS' and old['transpose'] == 'TN' and shapes[shape] == 4034
            and old['sol_base'] == old['sol_su0lib'] == '4034', 'wrong proxy')
    left, right = records[4034], records[4119]
    require(left.keys() == right.keys() and {key for key in left if left[key] != right[key]}
            == {'index', 'libraryLogicIndex', 'solutionUid'}, 'not a serialized alias')
    prior_records = metadata(LIB, pins)
    bf16 = {index: macro(LOCAL, item) for index, item in prior_records.items()
            if item['problemType']['aType'] == item['problemType']['bType'] == 'BFloat16'}
    selected = {row['macro'] for row in rows}
    require({index for index, key in bf16.items() if key in selected} == {4034}, 'cross-table macro conflict')
    history = identities[4034]
    affected = {key: [row['id'] for row in rows if row[key] == history[key]] for key in ('body', 'macro')}
    require(len(affected['body']) == 2 and len(affected['macro']) == 4, 'exposure support drift')
    return dict(source=FAIRPAIR + ':86', sha256=sha(raw), group=old['group'], tier='soft index, recorded timing',
                historical_index=4034, local_indices=len(pins), bf16_indices=len(bf16), affected=affected,
                scope='Conservative release join; historical CSV has no image digest. No new observations.')


def document():
    frame = plan()
    require(verified(OUT / 'plan.json', PANEL) == encode(frame), 'wrong registration')
    keys, pins, peer = prior(frame)
    result = dict(schema='polymorphic-tensile/splitx-aliases/1', panel=PANEL, plan_sha256=PLAN,
                  ledger=STEERING, ledger_sha256=LEDGER_HASH, demand=peer, panels={})
    for arch in (PRIMARY, LOCAL):
        panel = frame['panels'][arch]
        rows = [row | dict(body=text(frame, row)) for row in frame['rows'] if row['arch'] == arch]
        shapes, records, identities = resolve(arch, panel)
        groups = clusters(rows, shapes, identities)
        aliases = [item for group in groups.values() for item in group['aliases']]
        result['panels'][arch] = dict(library=panel['libraries']['library/libhipblaslt.so'], groups=groups,
                                     solutions=len(records), uids=len(aliases), cases=len(rows),
                                     symbols=len({item['symbol'] for item in aliases}),
                                     **collision(arch, rows, identities, keys))
        if arch == LOCAL:
            result['proxy'] = proxy(rows, pins, shapes, records, identities)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = document()
    publish(ALIASES, encode(result), args.write)
    print(result['proxy']['affected'])

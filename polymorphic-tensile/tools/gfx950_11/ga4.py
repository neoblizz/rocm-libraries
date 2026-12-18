#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx950_11.ga4 [--write --ledger]"""

import argparse
from collections import Counter, defaultdict

from gfx950_11 import census
from graph_origami.evidence import parse, require, sha
from graph_origami.panel import validate_uid
from perfwave9.panel import compact, save


OUTPUT = census.OUT / 'ga4.json'
RESERVED = census.OUT / 'ga4-reserved.json'
FILE = 'gfx950/GridBased/gfx950_Cijk_Ailk_Bjlk_I8II_BH_UserArgs.yaml'
DIGEST = '9617df746caf8a675731d51aa2feddefa0df3e7d06ba6aec33493cb4371dc672'
WITNESSES = {128: 37, 8192: 49}


def reserve():
    raw = (census.BASE / FILE).read_bytes()
    require(sha(raw) == DIGEST, 'GA4 source drift')
    doc = census.load(raw)
    entries = {state['SolutionIndex']: validate_uid(state['SolutionUID']) for state in doc['Solutions']}
    rows = []
    for shape, choice in doc['ExactLogic']:
        rows_m, cols_n, batch, depth_k = shape[:4]
        control = rows_m == cols_n == 128 and depth_k in WITNESSES
        if control:
            require(batch == 1 and WITNESSES[depth_k] == choice[0] and shape[4:] == [128] * 4, 'changed witness')
        rows.append(dict(logic_index=choice[0], uid=entries[choice[0]], key=shape, control=control,
                         problem=f'gfx950|{rows_m}|{cols_n}|{depth_k}|{batch}'))
    require(len(entries) == len(doc['Solutions']) == len({item['uid'] for item in rows}) == 50
            and len(rows) == 343 and sum(item['control'] for item in rows) == 2, 'different exposure')
    return dict(schema='gfx950-11/reserved/1', source=FILE, source_sha256=DIGEST, identities=rows,
                status='entire file excluded; require serialized bodies and alias closure before registration')


def geometry(shape, state):
    rows, cols, batch, depth = shape[:4]
    if batch != 1 or min(rows, cols, depth) <= 1:
        return 'batch_or_degenerate'
    tiles = -(-rows // state['MacroTile0']) * -(-cols // state['MacroTile1'])
    iters = -(-depth // state['DepthU'])
    if tiles > 128 or iters < 16:
        return 'outside_small_grid'
    return 'parallel_region' if tiles <= 64 and iters >= 64 else 'tree_region'


def classify(raw, record):
    require(sha(raw) == record['sha256'], 'not P1 source')
    _, solutions, exact = census.cover.sections(raw)
    defaults = census.load(census.cover.prior.section(raw, b'DefaultSolution')) if b'\nDefaultSolution:\n' in raw else {}
    modes, by_key, features, bands = (Counter() for _ in range(4))
    lookup = {}
    for block in solutions.split(b'\n- ')[1:]:
        if b'_GlobalAccumulation: PartialsBuffer' not in block:
            continue
        state = census.normalize(census.load(b'  ' + block), defaults)
        require(state['_GlobalAccumulation'] == 'PartialsBuffer', 'GA mismatch')
        policy = state['TileProcessingStrategy'] + '/' + state['WorkAssignment']
        modes[policy] += 1
        if record['family'] in ('GridBased', 'Equality'):
            require(state['SolutionIndex'] not in lookup, 'nonunique GA4 index')
            lookup[state['SolutionIndex']] = policy, state
        support = state.get('InternalSupportParams', {})
        for field in ('StreamKAtomic', 'GlobalSplitU', 'StreamKFixupTreeReduction', 'WorkQueueStealing'):
            features[field + '=' + str(state.get(field))] += 1
        features['SupportUserGSU=' + str(support.get('SupportUserGSU'))] += 1
    if lookup:
        for shape, choice in census.load(exact):
            if choice[0] in lookup:
                policy, state = lookup[choice[0]]
                by_key[policy] += 1
                bands[geometry(shape, state)] += 1
    require(sum(modes.values()) == record['solution_modes']['GA4'], 'GA4 entry count changed')
    if record['family'] not in ('Origami', 'Range'):
        require(sum(by_key.values()) == record['key_modes'].get('GA4', 0), 'GA4 point count changed')
    return dict(solutions=modes, point_keys=by_key, source_features=features, geometry=bands)


def census_ga4():
    source = parse(census.OUTPUT.read_bytes())
    require(source['tree'] == census.TREE, 'wrong P1 tree')
    directories = defaultdict(lambda: defaultdict(Counter))
    files = {}
    for name, record in source['files'].items():
        if not record['solution_modes'].get('GA4'):
            continue
        prefix = '/'.join(name.split('/')[:2])
        item = classify((census.BASE / name).read_bytes(), record)
        for field, counts in item.items():
            directories[prefix][field].update(counts)
        directories[prefix]['files'][record['abi'] or 'outside_frozen_abi'] += 1
        if record['family'] in ('GridBased', 'Equality'):
            files[name] = dict(item, abi=record['abi'], dtype=record['dtype'], layout=record['layout'])
            if record['abi']:
                directories[prefix]['abi_geometry'].update(item['geometry'])
    require(sum(sum(row['solutions'].values()) for row in directories.values()) == 85003, 'GA4 total changed')
    require(sum(sum(row['point_keys'].values()) for row in directories.values()) == 21758, 'point total changed')
    return dict(schema='gfx950-11/ga4/1', tree=source['tree'], census_sha256=sha(census.OUTPUT.read_bytes()),
                by_directory=directories, point_files=files,
                units='Unweighted source only. Geometry = batch 1 and M,N,K>1; ceil K/DU >=16 and tiles<=128; '
                      'parallel region if >=64 and <=64 respectively. Not an admission or execution forecast.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    save(RESERVED, compact(reserve()), args.write)
    result = census_ga4()
    save(OUTPUT, compact(result), args.write)
    for name, info in sorted(result['by_directory'].items()):
        print(name, dict(info['solutions']), dict(info['geometry']), dict(info.get('abi_geometry', {})))
    if args.ledger:
        census.ledger('ga4', OUTPUT, 'GA4 assignment and geometry only; no USO or launch admission')


if __name__ == '__main__':
    main()

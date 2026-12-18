#!/usr/bin/env python3
"""Usage: from polymorphic-tensile, PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_9.panel [--write]."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from codex_review_library import read, unbundle
from detaxis.packet import uid_number
from gfx1201_axis.frame import BUILD as BUILD
from gfx1201_axis.frame import EXPOSURE, SAMPLE, SOURCE, describe, forecast, line, read_table, size_class
from graph_core import ceil_div
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha
from graph_origami.panel import DEFAULT_RELEASE as LIB


SESSION = 'codex-gfx1201-9'
DATA = Path.home() / 'pt-data' / SESSION
OUT = ROOT / 'graph/gfx1201-9'
CASES = OUT / 'panel.jsonl'
INVENTORY = OUT / 'inventory.json'
SEED = 'gfx1201-9/1217'
BASE = '17645748406'
LEDGERS = ROOT / 'orchestration/ledger'
PRIOR = ('graph/splitx/CANDIDATES-gfx1201.json', 'graph/underfill/CANDIDATES-gfx1201.json',
         'graph/splitx/CANDIDATES-gfx942.json', 'graph/underfill/CANDIDATES-gfx942.json',
         'graph/detaxis/CANDIDATES-axis.json', 'graph/detaxis/CANDIDATES-column.json',
         'graph/split8/CANDIDATES-gfx942.json')
MAPPING = LIB / 'TensileLiteLibrary_lazy_gfx1201_Mapping.dat.zlib'
INVERSE = LIB / 'TensileLiteLibrary_lazy_gfx1201_UidMapping.dat.zlib'


def read_lines(path):
    return [parse(raw) for raw in path.read_bytes().splitlines()]


def json_lines(rows):
    return ''.join(map(line, rows)).encode()


def exposure():
    sources = {}
    blocked = defaultdict(set)

    def load(path):
        raw = path.read_bytes()
        rows = read_lines(path) if path.suffix == '.jsonl' else parse(raw)
        sources[str(path.relative_to(ROOT))] = dict(sha256=sha(raw), count=len(rows))
        return rows

    for keys in load(EXPOSURE)['keys'].values():
        for field in ('uid', 'symbol', 'body'):
            blocked[field].update(keys[field])
        blocked['index'].update(int(key.split('|')[1]) for key in keys['index'] if key.startswith('gfx1201|'))
    for name in PRIOR:
        for row in load(ROOT / name):
            blocked['uid'].add(str(uid_number(row['uid'])))
            blocked['symbol'].add(row['symbol'])
            if 'body' in row:
                blocked['body'].add(row['body'])
            if row['arch'] == 'gfx1201':
                blocked['index'].add(row['index'])
    for number in (1, 2, 3):
        for row in load(LEDGERS / f'libsample_mi300x_wave{number}.jsonl'):
            for field in ('uid', 'found_uid'):
                value = row.get(field)
                if value:
                    blocked['uid'].add(str(uid_number(value) if isinstance(value, str) else value))
            if row.get('kernel'):
                blocked['symbol'].add(sha(row['kernel'].encode()))
    axis = load(SAMPLE)
    attempts = load(LEDGERS / 'libsample_gfx1201.jsonl')
    require(len(axis) == len(attempts) == 1300, 'incomplete axis registration')
    for row, attempt in zip(axis, attempts, strict=True):
        require(row['id'] == attempt['id'] and row['uid'] == attempt['uid'], 'axis identity drift')
        blocked['uid'].add(str(uid_number(row['uid'])))
        blocked['symbol'].add(row['symbol'])
        blocked['index'].add(row['solution_index'])
        if 'picked_uid' in attempt:
            blocked['uid'].add(str(uid_number(attempt['picked_uid'])))
            blocked['symbol'].add(attempt['picked_symbol'])
    return blocked, axis, sources


def expand(blocked, identities):
    """Close UID, symbol and device-text aliases, including a last symbol with less link padding."""
    while True:
        before = sum(map(len, blocked.values()))
        for identity in identities.values():
            if any(value in blocked[key] for key, value in identity.items()):
                for key, value in identity.items():
                    blocked[key].add(value)
        if before == sum(map(len, blocked.values())):
            return


def release():
    mapping, inverse = read(MAPPING), read(INVERSE)
    identities, bundles = {}, {}
    skipped = 0
    for prefix in mapping.values():
        entries = read(LIB / (prefix + '.dat.zlib'))['solutions']
        if all(entry['internalArgsSupport']['version'] == 0 for entry in entries):
            skipped += len(entries)
            continue
        path = LIB / (prefix + '.co')
        with TemporaryDirectory() as directory:
            bodies = unbundle(path, 1201, Path(directory))
        require(bodies.keys() == {item['kernelName'] for item in entries}, 'unbound code object')
        bundles[prefix] = sha(path.read_bytes())
        for entry in entries:
            index, uid, name = (entry[key] for key in ('index', 'solutionUid', 'kernelName'))
            require(index not in identities and inverse[uid] == index
                    and mapping[max(start for start in mapping if start <= index)] == prefix, 'release join')
            text = bodies[name]
            identities[index] = dict(index=index, uid=str(uid), symbol=sha(name.encode()),
                                     body=sha(text), code=sha(text.rstrip(b'\0')))
    require(len(identities) + skipped == len(inverse) == 13928, 'unexpected library census')
    return identities, bundles, skipped


def recovery(row):
    rows, cols, depth = (row[key] for key in ('M', 'N', 'K'))
    height, width, step = row['mt']
    across, bands = ceil_div(rows, height), ceil_div(cols, width)
    if row['starts'] == 1:
        return 'control'
    if row['sum'] == 1 and bands in (2, 8) and min(across, row['effective']) > bands:
        return f'band{bands}'
    if (row['layout'][0] == 'T' and rows % height == cols % width == depth % 2048 == depth % step == 0
            and row['pgr'] == 2 and row['grvw'] == 8 and (2 * step << row['shift']) == 256
            and (2 * step * height) % 4096 == 0 and not row['direct_a']):
        return 'packM' if row['sum'] == 0 else 'packN'
    return 'dense'


def strata(row):
    return row['dtype'], row['dest'], row['layout'], row['sum'], row['size_class'], tuple(row['mt'])


def draw(candidates):
    """Target scarce transfers first, then round-robin over active and single-start strata."""
    selected, used = [], set()
    for target, limit in [('band2', 16), ('band8', 16), ('packM', 12), ('packN', 12), ('active', 240), ('control', 24)]:
        groups = defaultdict(list)
        for rank, row in candidates:
            if row['code'] in used or row['cohort'] != target and not (target == 'active' and row['starts'] > 1):
                continue
            groups[strata(row)].append((rank, row))
        if target == 'active':
            limit -= len(selected)
        ranked = [sorted(group, key=lambda entry: entry[0], reverse=True) for group in groups.values()]
        while limit > 0 and ranked:
            ranked = sorted((group for group in ranked if group), key=lambda group: group[-1][0])
            for group in ranked:
                while group and group[-1][1]['code'] in used:
                    group.pop()
                if not group:
                    continue
                rank, row = group.pop()
                if target == 'active':
                    row = dict(row, cohort='dense')
                selected.append((rank, row))
                used.add(row['code'])
                limit -= 1
                if not limit:
                    break
    rows = [dict(row, id=f'r{pos:03}') for pos, (_, row) in enumerate(sorted(selected))]
    for field in ('uid', 'symbol', 'body', 'code', 'solution_index'):
        require(len({row[field] for row in rows}) == len(rows), f'reused {field}')
    return rows


def panel(*, seed=SEED, exclude=None):
    blocked, axis, sources = exposure()
    identities, bundles, skipped = release()
    for case in axis:
        identity = identities[case['solution_index']]
        require(identity['uid'] == str(uid_number(case['uid'])) and identity['symbol'] == case['symbol'],
                'prior axis release changed')
    if exclude is not None:
        exclude(blocked, identities)
    expand(blocked, identities)
    counts, tables, candidates, pools = Counter(), {}, [], defaultdict(set)
    for path in sorted(SOURCE.glob('*.yaml')):
        if not re.search(r'_(HHS|HSS|BBS|BSS)_', path.name):
            continue
        problem, states, records, exact, info = read_table(path)
        tables[path.name] = dict(info, co_sha256=bundles[info['release'].removesuffix('.dat.zlib')])
        descriptions = {}
        for entry in exact:
            rows, cols, batch, depth = entry['key']
            index = entry['index']
            item, identity = records[index], identities[index]
            size = item['sizeMapping']
            operations = 2 * rows * cols * depth
            inputs = (rows + cols) * depth * 2
            output = rows * cols * (4 if problem['DestDataType'] == 0 else 2)
            precision = {0: 24, 4: 11, 7: 8}[problem['DestDataType']]
            if index in blocked['index']:
                counts['exposed'] += 1
            elif batch != 1 or size['globalSplitU'] != 1 or min(rows, cols, depth) < 2:
                counts['not_single'] += 1
            elif not (2**28 <= operations <= 2**36 and inputs + output <= 128 << 20 and rows * cols <= 2**24):
                counts['work_budget'] += 1
            elif rows <= size['macroTile'][0] or cols <= size['macroTile'][1]:
                counts['single_tile_axis'] += 1
            elif depth % (1 << max(0, depth.bit_length() - precision)):
                counts['inexact_reference'] += 1
            else:
                if index not in descriptions:
                    state = states[item['libraryLogicIndex']]
                    desc = describe(path, problem, state, item, {})
                    require(desc.pop('prior_uid_or_symbol') == [] and desc['symbol'] == identity['symbol']
                            and identity['uid'] == str(uid_number(desc['uid'])) and item['internalArgsSupport']['wgm']
                            and not item['internalArgsSupport']['useSFC'] and size['workGroupMappingXCCGroup'] == -1
                            and size['workGroupMappingXCC'] == 1 and size['workGroupMapping'] == 8
                            and size['WavefrontSize'] == 32 and size['globalAccumulation'] == 2
                            and desc['threads'] == size['waveNum'] * 32, 'outside packet ABI')
                    descriptions[index] = dict(desc, body=identity['body'], code=identity['code'],
                                               size_sha256=sha(encode(size)), grvw=size['grvwA'],
                                               direct_a=size['DirectToVgprA'] or size['DirectToLdsA'])
                row = dict(descriptions[index], M=rows, N=cols, K=depth, size_class=size_class(rows, cols, depth))
                row.update(forecast(row))
                row['cohort'] = recovery(row)
                rank = sha(f'{seed}:{index}:{rows}:{cols}:{depth}'.encode())
                candidates.append((rank, row))
                pools[row['cohort']].add(row['code'])
                counts['eligible'] += 1
    require(len(tables) == 12 and sum(counts.values()) == sum(item['keys'] for item in tables.values()), 'frame')
    rows = draw(candidates)
    require(len(rows) == 264 and all(row['code'] not in blocked['code'] for row in rows), 'held-out sample')
    inventory = dict(seed=seed, release_indices=len(identities), excluded_legacy_v0=skipped,
                     release_text_groups=len({value['code'] for value in identities.values()}),
                     release_identity_sha256=sha(encode(identities)), inverse_sha256=sha(INVERSE.read_bytes()),
                     mapping_sha256=sha(MAPPING.read_bytes()), tables=tables, counts=counts, sources=sources,
                     prior_axis_codes=len({identities[row['solution_index']]['code'] for row in axis}),
                     exposure_closure={key: len(values) for key, values in blocked.items()},
                     exposure_sha256=sha(encode({key: sorted(values) for key, values in blocked.items()})),
                     pool_codes={key: len(values) for key, values in pools.items()},
                     sampled_codes=len(rows), sampled_strata=len(set(map(strata, rows))),
                     cohorts=Counter(row['cohort'] for row in rows), sample_sha256=sha(json_lines(rows)))
    return inventory, rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    inventory, rows = panel()
    write = parser.parse_args().write
    if write:
        OUT.mkdir(parents=True, exist_ok=True)
    publish(CASES, json_lines(rows), write)
    publish(INVENTORY, encode(inventory), write)
    print({key: value for key, value in inventory.items() if key not in ('tables', 'sources')})

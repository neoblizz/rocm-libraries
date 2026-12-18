#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m gfx1201_10.single [--write]. S18 single-start census."""

import argparse
from collections import Counter, defaultdict

from detaxis.packet import uid_number
from gfx1201_9 import panel as frame
from gfx1201_9.screen import ARCHIVE, crosswalk, tracked, wave1
from gfx1201_10 import panel, traversal
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


BASE = '5e50efffefb476858dc54ec4d36550a04d7e93ae'
SEED = 'gfx1201-10/single/1217'
OUT = panel.OUT / 'single'
CASES = OUT / 'panel.jsonl'
INVENTORY = OUT / 'inventory.json'
PRICES = OUT / 'predictions.jsonl'
RULE = panel.RULE.with_name(panel.SESSION + '-single-freeze.json')
COUNT = 96


def sample(candidates):
    groups = defaultdict(list)
    for rank, row in sorted(candidates):
        groups[frame.strata(row)].append((rank, row))
    rounds = sorted((index, rank, row) for group in groups.values()
                    for index, (rank, row) in enumerate(group))
    require(len(rounds) >= COUNT, 'not enough single-start bodies')
    chosen = sorted((rank, row) for _, rank, row in rounds[:COUNT])
    return [dict(row, id=f's{position:03}', cohort='single') for position, (_, row) in enumerate(chosen)]


def exclusions(identities):
    blocked, _, sources = frame.exposure()
    lookup = crosswalk(identities)
    indices = blocked['index']
    archive = verified(ARCHIVE, BASE)
    panels, files, scanned = {}, {}, set()
    for path, size in ((frame.SAMPLE, 1300), (frame.CASES, 264), (panel.CASES, 264), (traversal.CASES, 264)):
        rows = frame.read_lines(path)
        require(len(rows) == size, 'prior panel missing')
        panels[str(path.relative_to(ROOT))] = dict(entries=size, sha256=sha(verified(path, BASE)))
        for row in rows:
            identity = identities[row['solution_index']]
            require(identity['uid'] == str(uid_number(row['uid'])) and identity['symbol'] == row['symbol'] and
                    (path == frame.SAMPLE or identity['code'] == row['code'] and identity['body'] == row['body']),
                    'registered identity differs')
            indices.add(row['solution_index'])
    for group in parse(archive).values():
        indices.update(group['indices'])
    for token in wave1():
        indices.update(lookup.get(token.encode(), ()))
    for name, found in tracked(lookup, BASE, ('notes', 'handoff')):
        scanned.add(name)
        present = set(found) & identities.keys()
        if present:
            files[name] = len(present)
            indices.update(present)
    require(panels.keys() <= scanned and all('graph/perfwave9/' + plan + '.json' in scanned
            for plan in ('plan', 'c-plan', 'd-plan', 'inline-plan', 'e-plan')), 'incomplete exposure audit')
    frame.expand(blocked, identities)
    return blocked, dict(base=BASE, sources=sources, archive=sha(archive), panels=panels, hits={}, files=files,
                         scanned=len(scanned), release_indices=len(indices & identities.keys()))


def classify(problem, item, key, blocked):
    rows, cols, batch, depth = key
    size = item['sizeMapping']
    precision = {0: 24, 4: 11, 7: 8}[problem['DestDataType']]
    result_bytes = rows * cols * (4 if precision == 24 else 2)
    if item['index'] in blocked['index']:
        return 'exposed'
    if batch != 1 or size['globalSplitU'] != 1 or min(rows, cols, depth) < 2:
        return 'not_single_split'
    if not (2**28 <= 2 * rows * cols * depth <= 2**36 and rows * cols <= 2**24 and
            (rows + cols) * depth * 2 + result_bytes <= 128 << 20):
        return 'work_budget'
    if rows <= size['macroTile'][0] or cols <= size['macroTile'][1]:
        return 'single_tile_axis'
    if depth % (1 << max(0, depth.bit_length() - precision)):
        return 'inexact_reference'
    return None


def register():
    prior = parse(verified(traversal.INVENTORY, BASE))
    identities, bundles, skipped = frame.release()
    require(sha(encode(identities)) == prior['release_identity_sha256'], 'different release')
    blocked, audit = exclusions(identities)
    counts, ranked, others = Counter(), {}, set()
    for name, proof in prior['tables'].items():
        path = frame.SOURCE / name
        problem, states, records, exact, info = frame.read_table(path)
        require(proof == dict(info, co_sha256=bundles[info['release'].removesuffix('.dat.zlib')]), 'logic drift')
        for entry in exact:
            index = entry['index']
            item = records[index]
            reason = classify(problem, item, entry['key'], blocked)
            if reason:
                counts[reason] += 1
                continue
            rows, cols, _, depth = entry['key']
            size, identity = item['sizeMapping'], identities[index]
            row = frame.describe(path, problem, states[item['libraryLogicIndex']], item, {})
            require(not row.pop('prior_uid_or_symbol') and identity['symbol'] == row['symbol'] and
                    identity['uid'] == str(uid_number(row['uid'])) and item['internalArgsSupport']['wgm'] and
                    not item['internalArgsSupport']['useSFC'] and size['workGroupMappingXCCGroup'] == -1 and
                    size['workGroupMappingXCC'] == 1 and size['workGroupMapping'] == 8 and
                    size['WavefrontSize'] == 32 and size['globalAccumulation'] == 2 and
                    row['threads'] == size['waveNum'] * 32, 'not the captured WGM ABI')
            row.update(body=identity['body'], code=identity['code'], size_sha256=sha(encode(size)),
                       M=rows, N=cols, K=depth, size_class=frame.size_class(rows, cols, depth))
            row.update(frame.forecast(row))
            if row['starts'] != 1:
                others.add(row['code'])
                counts['multi_start'] += 1
                continue
            require(row['effective'] <= 1 and row['prediction']['axis_su_on'] == ['rows', 'cols'], 'rotation')
            counts['eligible'] += 1
            rank = sha(f'{SEED}:{index}:{rows}:{cols}:{depth}'.encode())
            if row['code'] not in ranked or rank < ranked[row['code']][0]:
                ranked[row['code']] = rank, row
    require(sum(counts.values()) == 96096 and ranked, 'frame incomplete')
    rows = sample(ranked.values())
    for field in ('uid', 'symbol', 'body', 'code', 'index'):
        values = [identities[row['solution_index']][field] for row in rows]
        audit['hits'][field] = [row['id'] for row, value in zip(rows, values, strict=True) if value in blocked[field]]
        require(not audit['hits'][field] and len(set(values)) == len(rows), 'overlap: ' + field)
    repeat = sorted(rows, key=lambda row: sha(f"{SEED}:repeat:{row['uid']}".encode()))
    inventory = dict(seed=SEED, counts=counts, exposure=audit, tables=prior['tables'],
                     release_identity_sha256=prior['release_identity_sha256'], skipped=skipped,
                     pool_codes=len(ranked), sampled_codes=len(rows), multi_codes=len(others),
                     strata=len(set(map(frame.strata, rows))),
                     sample_sha256=sha(frame.json_lines(rows)), replicas=[row['id'] for row in repeat])
    return rows, inventory


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    rows, inventory = register()
    if args.write:
        OUT.mkdir(exist_ok=True)
    publish(CASES, frame.json_lines(rows), args.write)
    publish(INVENTORY, encode(inventory), args.write)
    print({key: inventory[key] for key in ('counts', 'sampled_codes', 'multi_codes', 'strata')})

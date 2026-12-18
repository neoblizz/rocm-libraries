#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m add11.g1 [--write] (masked CPU, S9)."""

import argparse
from collections import Counter, defaultdict
from math import prod
from pathlib import Path
import subprocess

from add11.adopt import BASE
from detaxis.packet import uid_number
from gfx1201_9 import panel, screen
from gfx1201_axis import frame
from graph_core import ARCH, ceil_div
from graph_origami import backend
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from graph_origami.panel import local_kernel
from perfwave9.panel import compact
from steer8.regime import auto_gsu


CPU11 = '9c3ef857160b532237060bf96ed282b2850b01e6'
OUT = ROOT / 'graph/add11'
DATA = Path.home() / 'pt-data/codex-add11'
HOST_UNITS = 32
RECEIPTS = frame.OUT / 'receipts.jsonl'
REGISTERED = (frame.SAMPLE, panel.CASES, ROOT / 'graph/gfx1201-10/panel.jsonl',
              ROOT / 'graph/gfx1201-10/single/panel.jsonl', ROOT / 'graph/gfx1201-10/wgm/panel.jsonl')


def exclusion(identities):
    blocked, _, _ = panel.exposure()
    lookup = screen.crosswalk(identities)
    sources = {}
    problems = {key for tier in parse(verified(frame.EXPOSURE, BASE))['keys'].values() for key in tier['problem']}
    for name in panel.PRIOR:
        if 'gfx1201' in name:
            problems.update(row['problem'] for row in parse(verified(name, BASE)))
    shapes = {tuple(map(int, key.split('|')[1:4])) for key in problems if key.startswith('gfx1201|')}
    for filename, count in zip(REGISTERED, [1300, 264, 264, 96, 264], strict=True):
        rows = list(map(parse, verified(filename, BASE).splitlines()))
        require(len(rows) == count, 'incomplete prior registrations')
        for row in rows:
            index = row['solution_index']
            identity = identities[index]
            require(identity['uid'] == str(uid_number(row['uid'])) and identity['symbol'] == row['symbol'] and
                    all(row.get(key, identity[key]) == identity[key] for key in ('code', 'body')), 'prior identity')
            blocked['index'].add(index)
            shapes.add((row['M'], row['N'], row['K']))
        sources[str(filename.relative_to(ROOT))] = {'rows': count, 'sha256': sha(filename.read_bytes())}
    for item in parse(verified(screen.ARCHIVE, BASE)).values():
        blocked['index'].update(item['indices'])
    for token in screen.wave1():
        blocked['index'].update(lookup.get(token.encode(), ()))
    scanned = {}
    for name, indices in screen.tracked(lookup, BASE, ('notes', 'handoff')):
        scanned[name] = len(indices)
        blocked['index'].update(indices)
    require(scanned['orchestration/libsample/gfx1201/receipts.jsonl'] and
            all(str(path.relative_to(ROOT)) in scanned for path in REGISTERED), 'missing prior screen')
    git('merge-base', '--is-ancestor', CPU11, 'origin/pt/codex-cpu11')
    prefix = 'polymorphic-tensile/graph/cpu11'
    extra = git('ls-tree', '-r', '--name-only', CPU11, '--', prefix).splitlines()
    for name in extra:
        raw = subprocess.check_output(['git', 'show', f'{CPU11}:{name}'], cwd=ROOT)
        indices = screen.find_indices(name, raw, lookup, True)
        blocked['index'].update(indices)
        sources[name.removeprefix('polymorphic-tensile/')] = dict(indices=len(indices), sha256=sha(raw))
    require(sources['graph/cpu11/wgm-work.jsonl']['indices'] >= 360, 'incomplete CPU11 aliases')
    panel.expand(blocked, identities)
    excluded = sorted(blocked['index'] & identities.keys())
    audit = dict(base=BASE, cpu11=CPU11, sources=sources, scanned=len(scanned), scan_sha256=sha(encode(scanned)),
                 shapes=len(shapes), shapes_sha256=sha(compact(sorted(shapes))),
                 excluded_indices=len(excluded), indices_sha256=sha(compact(excluded)),
                 definitions='gfx1201_9.screen:tracked + prior archive, axis, all registered indices, CPU11; '
                             'close index, UID, symbol, body, unpadded code; also exclude prior panel M,N,K')
    return blocked, shapes, audit


def geometry():
    raw = verified(RECEIPTS, BASE)
    words = [int(line.split()[5]) for row in map(parse, raw.splitlines())
             for line in row['stdout'].splitlines() if line.startswith('BIND ')]
    require(len(words) == 2594 and set(words) == {HOST_UNITS << 22 | 1 << 16 | 8}, 'different host WGM XCC group')
    require(ARCH['gfx1201']['cu'] == backend.HARDWARE['gfx1201']['N_CU'] == HOST_UNITS * 2,
            'different analytical compute geometry')
    return dict(host_units=HOST_UNITS, traversal=words[0], binds=len(words), receipts_sha256=sha(raw))


def describe(size, shape):
    rows, cols, batch, depth = shape
    height, width, _ = size['macroTile']
    step = size['depthU']
    params = dict(mt0=height, mt1=width, du=step, wg_threads=prod(size['workGroup']),
                  ga=size['globalAccumulation'], gsu=size['globalSplitU'], sync_per_wg=size['synchronizerSizePerWG'])
    natural = auto_gsu(params, rows, cols, depth, batch, HOST_UNITS)
    forced = 1 if natural > 1 else 2
    tiles = ceil_div(rows, height) * ceil_div(cols, width) * batch
    kind = {-1: 'auto', 1: 'one'}.get(params['gsu'], 'fixed-split')
    band = f"GA{params['ga']}/{kind}/" + ('remove' if natural > 1 else 'add')
    return natural, forced, tiles, band


def eligibility(item, shape, parts, tiles, dest):
    size, control = item['sizeMapping'], item['internalArgsSupport']
    rows, cols, batch, depth = shape
    if batch != 1 or min(rows, cols, depth) < 2:
        return 'batch_or_degenerate'
    if (size['workAssignment'] != 'StaticGrid' or size['tileProcessingStrategy'] != 'None' or size['adaptiveGemm']
            or size['packBatchDims'] or size['LocalSplitU'] != 1):
        return 'not_static'
    if (size['globalAccumulation'] not in (2, 3) or size['workspaceSizePerElemC'] != 4 or control['version'] != 3
            or not all(control[key] for key in ('gsu', 'staggerU', 'useUniversalArgs'))):
        return 'unsupported_reduction_or_ABI'
    if parts > ceil_div(depth, size['depthU']) or tiles * parts > 16777216 or tiles * parts * prod(size['workGroup']) >= 2**32:
        return 'grid_or_split'
    if size['globalAccumulation'] == 3 and tiles * size['synchronizerSizePerWG'] > 409600 * 16:
        return 'sync'
    precision = {0: 24, 4: 11, 7: 8}[dest]
    if depth % 2 or depth % (1 << max(0, depth.bit_length() - precision)) or dest == 4 and depth > 65504:
        return 'inexact_unit_reference'
    memory = 2 * (rows + cols) * depth + rows * cols * (4 if dest == 0 else 2)
    space = 4 * tiles * prod(size['macroTile']) * parts
    if memory > 128 << 20 or rows * cols > 2**24 or space > 128 << 20 or 2 * rows * cols * depth > 2**36:
        return 'work_budget'
    return 'candidate'


def census():
    host = geometry()
    identities, bundles, legacy = panel.release()
    expected = parse(verified(ROOT / 'graph/gfx1201-10/inventory.json', BASE))
    require(sha(encode(identities)) == expected['release_identity_sha256'], 'different device text')
    blocked, shapes, audit = exclusion(identities)
    inventory = parse(verified(frame.INVENTORY, BASE))
    counts, bodies = defaultdict(Counter), defaultdict(set)
    candidates, stored, tables = [], Counter(), {}
    print('excluded aliases', audit['excluded_indices'], 'shapes', len(shapes), flush=True)
    for name, previous in inventory['files'].items():
        problem, states, records, exact, meta = frame.read_table(frame.SOURCE / name)
        require(meta == previous, 'logic drift')
        tables[name] = dict(meta, co_sha256=bundles[meta['release'].removesuffix('.dat.zlib')])
        require(tables[name] == expected['tables'][name], 'code object drift')
        for entry in exact:
            shape, index = entry['key'], entry['index']
            rows, cols, batch, depth = shape
            item, identity = records[index], identities[index]
            size = item['sizeMapping']
            if batch != 1 or min(rows, cols) < 2:
                counts['outside_frame']['batch_or_degenerate'] += 1
                continue
            stored[size['globalSplitU']] += 1
            natural, forced, tiles, band = describe(size, shape)
            reason = eligibility(item, shape, max(natural, forced), tiles, problem['DestDataType'])
            if reason == 'candidate' and index in blocked['index']:
                reason = 'exposed_kernel'
            if reason == 'candidate' and (rows, cols, depth) in shapes:
                reason = 'registered_shape'
            counts[band][reason] += 1
            if reason != 'candidate':
                continue
            kernel = local_kernel(item)
            state = states[item['libraryLogicIndex']]
            require(kernel['uid'] == state['SolutionUID'] and size['globalSplitU'] == state['GlobalSplitU'] and
                    not any(value in blocked[key] for key, value in identity.items()), 'alias or GSU drift')
            bodies[band].add(identity['code'])
            candidates.append(dict(band=band, file=name, **identity, shape=shape, natural=natural, parts=forced,
                                   tiles=tiles, ga=size['globalAccumulation'], stored=size['globalSplitU']))
    require(len(tables) == 12 and sum(stored.values()) - stored[1] == inventory['counts']['auto_or_split']
            and sum(sum(group.values()) for group in counts.values()) == sum(value['keys'] for value in tables.values()),
            'incomplete G1 frame')
    supply = {}
    for mode in (2, 3):
        group = [row for row in candidates if row['ga'] == mode]
        supply['GA' + str(mode)] = dict(all=len({row['code'] for row in group}),
                                      auto_or_split=len({row['code'] for row in group if row['stored'] != 1}))
    raw = b''.join(map(compact, candidates))
    result = dict(schema='add11/g1-census/1', regime='gfx1201 exact batch 1, 12 FP16/BF16 tables, strict S->T',
                  receipt='structural candidates, not proof of packed launch or stock price support',
                  release_sha256=sha(encode(identities)), legacy=legacy, hardware=backend.HARDWARE['gfx1201'],
                  host=host, tables=tables, exposure=audit, stored=stored, counts=counts, candidate_sha256=sha(raw),
                  body_counts={key: len(value) for key, value in bodies.items()}, distinct_body_supply=supply)
    return result, raw


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result, raw = census()
    target = DATA / 'g1-candidates.jsonl'
    if args.write:
        DATA.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(raw)
    if target.exists():
        require(target.read_bytes() == raw, 'candidate population changed')
    publish(OUT / 'g1-census.json', encode(result), args.write)
    print(result['counts'], result['body_counts'], result['distinct_body_supply'])

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.register [--write] (CPU only)."""

import argparse
from collections import Counter
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from splitcost.inventory import (BASE, DATA, EDITS, HOST, KEYS, LEDGER, LEDGER_HASH, LOCAL, OUT, PRIMARY,
                                 WORKERS, history, problem_key, shipped)
from splitx.protocol import allocation, command
from splitx.register import LIMIT, PATHS


INVENTORY = '5f3b351c2e45d75aaf5343365e00cbe3b7fdbed7'
PROBES = {PRIMARY: (211, 35), LOCAL: (4156, 4115)}
GRIDS = ((4, 5), (10, 11), (17, 19))
ARMS = ('stock', 'ext', 'ext+cost', 'zero')
STRATA = ('long4', 'near2', 'bridge2')
PLAN = OUT / 'plan.json'
MIN_K = 6144


def source_shapes(arch, kernel):
    for shape in kernel['anchors']:
        result = shipped(arch, {'one': kernel | dict(anchors=[shape])})
        if any(result.get(key, 0) for key in ('near', 'full', 'short_under', 'long_under')):
            yield shape


def label(*items):
    return sha('|'.join(map(str, ['splitcost6', *items])).encode())[:16]


def draft(arch, kernel, anchor, shape, parts, stratum, lane):
    rows, cols, batch, depth = shape
    recipe = kernel['recipe']
    size = recipe['size']
    height, width = size['macroTile'][:2]
    step = size['depthU']
    tiles = math.ceil(rows / height) * math.ceil(cols / width)
    slots = WORKERS[arch] * size['CUOccupancy']
    role = 'probe' if stratum == 'probe' else 'test'
    body = kernel['abi']['text_sha256']
    uid = recipe['uid']
    source = problem_key(arch, anchor)
    problem = problem_key(arch, shape)
    require(source in {problem_key(arch, item) for item in kernel['anchors']}
            and (source == problem) == (stratum == 'exact'), 'wrong shipped binding')
    cell = dict(arch=arch, M=rows, N=cols, K=depth, batch=batch, dtype='bf16', dtypeB='bf16',
                transA=recipe['transA'], transB=recipe['transB'], MT0=height, MT1=width, DU=step,
                GSU=1, layoutA='natural')
    row = dict(arch=arch, role=role, id=arch + '-' + label(uid, problem, stratum), anchor=anchor,
               source=source, problem=problem, exact=source == problem, uid=uid, index=recipe['index'],
               symbol=recipe['symbol_sha256'], layout=kernel['layout'], body=body, macro=kernel['macro'],
               lane=lane, stratum=stratum, cell=cell, tiles=tiles, slots=slots, parts=parts,
               workspace=4 * parts * rows * cols, base='add_node(USO,mode=1)',
               edit=f'add_node(SummationSplit,g={parts},GSUC=0,GA=2)')
    require(parts in (2, 4) and batch == 1 and rows % 16 == cols % 16 == depth % 16 == 0 and depth >= step * parts
            and 2 * (rows + cols) * depth + 6 * rows * cols <= 512 * 2**20
            and row['workspace'] <= 128 * 2**20 and allocation(row) <= LIMIT, 'capacity or granularity')
    return row | dict(padded=allocation(row))


def probe_rows(arch, available):
    for offset, index in enumerate(PROBES[arch]):
        kernel, = [item for item in available.values() if item['recipe']['index'] == index]
        size = kernel['recipe']['size']
        height, width = size['macroTile'][:2]
        for level, (across, down) in enumerate(GRIDS):
            parts = (2, 4)[(level + offset) % 2]
            for depth in (512, 1024):
                require(depth % (parts * size['depthU']) == 0, 'partial exact-product control')
                shape = [height * across, width * down, 1, depth]
                row = draft(arch, kernel, kernel['anchors'][0], shape, parts, 'probe',
                            'local' if arch == LOCAL else 'bare')
                yield row | dict(level=level)


def transfer(kernel, stratum, forbidden):
    recipe = kernel['recipe']
    size, arch = recipe['size'], recipe['arch']
    height, width = size['macroTile'][:2]
    slots = WORKERS[arch] * size['CUOccupancy']
    code = int(label(recipe['uid'], stratum), 16)
    parts = 4 if stratum == 'long4' else 2
    fraction = {'long4': (20, 27, 39), 'near2': (59, 69, 82), 'bridge2': (21, 31, 42)}[stratum][code % 3]
    limit = (128 * 2**20) // (4 * parts * height * width)
    target = min(limit, max(1, slots * fraction // 100))
    across = max(1, round(math.sqrt(target * width / height)))
    down = max(1, target // across)
    if stratum == 'near2' and 2 * across * down < slots:
        down = math.ceil(slots / (2 * across))
    tiles = across * down
    require(tiles <= limit and tiles < slots and (2 * tiles < slots) == (stratum != 'near2'), 'wrong fill')
    quantum = parts * size['depthU']
    targets = (1536, 2048, 3072) if stratum == 'near2' else (6144, 8192, 12288)
    depth = math.ceil(targets[code // 3 % 3] / quantum) * quantum
    shape = [across * height, down * width, 1, depth]
    while problem_key(arch, shape) in forbidden:
        shape[3] += quantum
    require(shape[3] <= 16384 and (shape[3] >= MIN_K) == (stratum != 'near2'), 'K collision')
    return shape, parts


def test_rows(arch, available, probes, forbidden):
    reserved = {row['macro'] for row in probes}
    sources = {row['source'] for row in probes}
    choices = []
    for uid, kernel in available.items():
        if kernel['macro'] not in reserved and all(problem_key(arch, shape) not in sources for shape in kernel['anchors']):
            exact = list(source_shapes(arch, kernel))
            choices.append((not exact, label(uid), uid, exact))
    seen, macros = set(), set()
    counts = Counter()
    for _, _, uid, exact in sorted(choices):
        kernel = available[uid]
        body = kernel['abi']['text_sha256']
        if body in seen or (arch == LOCAL and not exact and kernel['macro'] in macros):
            continue
        seen.add(body)
        macros.add(kernel['macro'])
        anchor = (exact or kernel['anchors'])[0]
        layout = kernel['layout']
        lane = 'local' if arch == LOCAL else ('bare', 'scheduled')[counts[layout] % 2]
        counts[layout] += 1
        for stratum in STRATA:
            shape, parts = transfer(kernel, stratum, forbidden)
            row = draft(arch, kernel, anchor, shape, parts, stratum, lane)
            forbidden.add(row['problem'])
            yield row
        if exact:
            size = kernel['recipe']['size']
            height, width = size['macroTile'][:2]
            tiles = math.ceil(anchor[0] / height) * math.ceil(anchor[1] / width)
            parts = 4 if 2 * tiles < WORKERS[arch] * size['CUOccupancy'] else 2
            yield draft(arch, kernel, anchor, anchor, parts, 'exact', lane)


def candidates(rows, panel):
    registered = {}
    for row in rows:
        identity = {field: row[field] for field in ('arch', 'index', *KEYS)}
        for problem in (row['source'], row['problem']):
            key = (row['uid'], problem)
            entry = identity | dict(id=label(*key), problem=problem, build=panel['libraries'][HOST[0]], declared_soft=[])
            require(registered.setdefault(key, entry) == entry, 'inconsistent candidate identity')
    return list(registered.values())


def admission(arch, rows, panel, keys):
    cases = candidates(rows, panel)
    require(all(item['problem'] not in keys['problem'] for item in cases), 'prior problem or anchor')
    ledger = verified(LEDGER, BASE)
    require(sha(ledger) == LEDGER_HASH, 'wrong ledger pin')
    with TemporaryDirectory() as temp:
        path = Path(temp) / 'cases.json'
        path.write_bytes(encode(cases))
        check = subprocess.check_output([sys.executable, '-B', '-', 'admit', path, '--ledger', ROOT / LEDGER,
                                         '--ledger-sha256', LEDGER_HASH, '--release', panel['libraries'][HOST[0]]],
                                        input=verified('tools/steer5/exposure_ledger.py', BASE), cwd=ROOT)
    require(b'0 VIOLATION, 0 UNDECLARED-SOFT, 0 warning' in check, 'prior exposure')
    print(arch, check.decode().splitlines()[-2])
    return cases


def graph(step, evidence, rows):
    return dict(schema='polymorphic-tensile/splitcost/1', id='codex-splitcost-' + step,
                pattern='graph-core-uso1-split', nodes=['USO', 'SummationSplit', 'TIME', 'WORKSPACE'] +
                [edge.split('->')[1] for edge in PATHS], edges=PATHS +
                ['perf:' + edge.split('->')[1] + '->TIME' for edge in PATHS],
                base='add_node(USO,mode=1)', ops='add_node(SummationSplit,g={parts},GSUC=0,GA=2)',
                regime='BF16, batch=1, same source incumbent on both arms; exact and transfer separate',
                weight='Origami(after) - Origami(before); GRID_FILL plus split service; never select',
                rows=rows, evidence=evidence)


def register():
    raw = verified(OUT / 'inventory.json', INVENTORY)
    snapshot = parse(raw)
    keys, audit = history()
    require(audit == snapshot['exclusion'], 'inventory changed')
    panels, rows, admissions = {}, [], {}
    for arch in WORKERS:
        panel = snapshot['panels'][arch]
        available = panel['kernels']
        forbidden = keys['problem'] | {problem_key(arch, anchor) for kernel in available.values()
                                      for anchor in kernel['anchors']}
        probes = list(probe_rows(arch, available))
        require(len(probes) == 12 and all(row['problem'] not in forbidden for row in probes), 'probe exposure')
        forbidden.update(row['problem'] for row in probes)
        tests = list(test_rows(arch, available, probes, forbidden))
        for field in ('uid', 'index', 'symbol', 'body', 'macro', 'source', 'problem'):
            require({row[field] for row in probes}.isdisjoint(row[field] for row in tests), 'probe overlap ' + field)
        selected = probes + tests
        require(len({row['problem'] for row in selected}) == len(selected), 'duplicate test key')
        used = {row['uid'] for row in selected}
        kernels = {uid: {key: value for key, value in available[uid].items() if key != 'anchors'} for uid in used}
        require(len(used) == len({row['body'] for row in selected}), 'aliased primary unit')
        panels[arch] = dict(kernels=kernels, post=panel['post'], libraries=panel['libraries'], images=panel['images'])
        admissions[arch] = admission(arch, selected, panel, keys)
        rows.extend(selected)
        print(arch, Counter(row['stratum'] for row in selected), Counter(row['lane'] for row in selected))
    require(len({row['id'] for row in rows}) == len(rows), 'duplicate identifier')
    frame = dict(schema='splitcost/plan/1', revision=BASE, inventory=INVENTORY, inventory_sha256=sha(raw),
                 panels=panels, rows=rows, methods=ARMS, primary='gfx942 transfer UID: ext+cost minus zero',
                 probe_blocks=6, blocks=8, hot=48, warm=4, limit=LIMIT, resamples=10000, seed=6106,
                 executables={arch: sha((DATA / ('probe-' + arch)).read_bytes()) for arch in WORKERS})
    for row in rows:
        command(frame, row)
    edit = graph('plan', {'graph/splitcost/plan.json': sha(encode(frame))}, [
        {field: row[field] for field in ('id', 'uid', 'index', 'body', 'source', 'problem', 'exact', 'parts',
                                        'role', 'lane', 'stratum', 'tiles', 'slots', 'workspace', 'padded')}
        | dict(predicted_delta_pct=None, measured_delta_pct=None) for row in rows])
    return frame, admissions, edit


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame, lists, edit = register()
    for arch, entries in lists.items():
        publish(OUT / ('CANDIDATES-' + arch + '.json'), encode(entries), args.write)
    publish(PLAN, encode(frame), args.write)
    publish(EDITS / 'codex-splitcost-plan.json', encode(edit), args.write)

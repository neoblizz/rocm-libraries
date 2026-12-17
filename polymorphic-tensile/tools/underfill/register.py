#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m underfill.register [--write]. No price or outcome inputs."""

import argparse
from collections import Counter
import math
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from splitcost.inventory import problem_key
from splitcost.register import candidates, transfer
from splitx.protocol import allocation, command
from splitx.register import LIMIT, WORKERS
from underfill.inventory import ARCHES, BASE, DTYPE, HOST, LEDGER, LOCAL, OUT, PRIMARY, STEER, blob, inventory


INVENTORY = '59ad99822f1914a68714059c087ffd1e2e23c55dd1cc681c8ed71ace3b662b04'
PROBES = {LOCAL: (3188, 3195, 3220, 3221, 3229, 3238), PRIMARY: (2, 3, 49, 79, 54, 55)}
GRIDS = {LOCAL: ((2, 1), (4, 1), (4, 2), (8, 2), (8, 4), (12, 4), (16, 4)),
         PRIMARY: ((3, 3), (4, 5), (5, 8), (8, 10), (12, 12), (14, 16), (16, 19))}
CUS = {LOCAL: 64, PRIMARY: 304}
STRATA = ('long4', 'bridge2', 'near2')
METHODS = ('stock', 'ext+cost', 'ext+cost+cap', 'zero')


def label(*items):
    return sha(encode(['underfill7', *items]))[:16]


def activity(row, parts):
    grid, slots, cus = row['tiles'] * parts, row['slots'], CUS[row['arch']]
    return dict(grid=grid, slots=slots, fill=grid / slots, active=min(grid, cus), cus=cus,
                fraction=min(grid, cus) / cus, steps=math.ceil(grid / cus), resident_steps=math.ceil(grid / slots),
                multiwave_within_slots=cus < grid <= slots)


def draft(arch, kernel, shape, parts, stratum):
    recipe = kernel['recipe']
    size = recipe['size']
    height, width = size['macroTile'][:2]
    rows, cols, batch, depth = shape
    anchor = kernel['anchors'][0]
    problem, source = problem_key(arch, shape), problem_key(arch, anchor)
    uid = recipe['uid']
    tiles = (rows // height) * (cols // width)
    slots = WORKERS[arch] * size['CUOccupancy']
    probe = parts == 1
    cell = dict(arch=arch, M=rows, N=cols, K=depth, batch=batch, dtype=DTYPE[arch], dtypeB=DTYPE[arch],
                transA=recipe['transA'], transB=recipe['transB'], MT0=height, MT1=width, DU=size['depthU'],
                GSU=1, layoutA='natural')
    row = dict(arch=arch, role='probe' if probe else 'panel', id=arch + '-' + label(uid, problem, stratum),
               source=source, problem=problem, anchor=anchor, index=recipe['index'], uid=uid,
               body=kernel['abi']['body'], symbol=recipe['symbol_sha256'], layout=kernel['layout'],
               macro=kernel['macro'], lane='local' if arch == LOCAL else 'bare', cell=cell, tiles=tiles,
               stratum=stratum, slots=slots, parts=parts, workspace=0 if probe else 4 * parts * rows * cols,
               base='add_node(USO,mode=1)', edit='' if probe else f'add_node(SummationSplit,g={parts},GSUC=0,GA=2)')
    row['padded'] = 0 if probe else allocation(row)
    require(parts in (1, 2, 4) and batch == 1 and rows % height == cols % width == depth % (parts * size['depthU']) == 0
            and rows % 16 == cols % 16 == depth % 16 == 0 and source != problem and depth <= 16384
            and 2 * (rows + cols) * depth + 6 * rows * cols <= 512 * 2**20
            and row['workspace'] <= 128 * 2**20 and row['padded'] <= LIMIT, 'capacity or geometry')
    row['activity'] = [activity(row, count) for count in ([1] if probe else [1, parts])]
    return row


def series(arch, kernel, target, forbidden):
    size = kernel['recipe']['size']
    height, width = size['macroTile'][:2]
    require(WORKERS[arch] * size['CUOccupancy'] == CUS[arch], 'probe must fill CUs and slots together')
    grids = GRIDS[arch]
    if arch == LOCAL and height > width:
        grids = [(down, across) for across, down in grids]
    depth = target
    while True:
        shapes = [[height * across, width * down, 1, depth] for across, down in grids]
        if not any(problem_key(arch, shape) in forbidden for shape in shapes):
            break
        depth += 256
        require(depth < target + 4096, 'no fresh series K')
    key = label(arch, kernel['recipe']['uid'], depth)
    for level, shape in enumerate(shapes):
        row = draft(arch, kernel, shape, 1, 'probe')
        full = level == len(shapes) - 1
        require((row['tiles'] == row['slots']) == full and row['tiles'] <= row['slots'], 'invalid reference')
        forbidden.add(row['problem'])
        yield row | dict(series=key, level=level, reference=full)


def panel(arch, kernels, probes, forbidden):
    reserved = {row['macro'] for row in probes}
    seen = set()
    for uid in sorted(kernels, key=label):
        kernel = kernels[uid]
        key = kernel['macro'] if arch == LOCAL else kernel['abi']['body']
        if key in seen or kernel['macro'] in reserved:
            continue
        seen.add(key)
        for name in STRATA:
            shape, parts = transfer(kernel, name, forbidden)
            row = draft(arch, kernel, shape, parts, name)
            require(row['problem'] not in forbidden, 'panel collision')
            forbidden.add(row['problem'])
            yield row


def independent(probes, tests, kernels):
    for field in ('uid', 'body', 'index', 'symbol', 'macro'):
        def identities(rows):
            return {alias[field] for row in rows for alias in kernels[row['uid']]['aliases']}
        require(identities(probes).isdisjoint(identities(tests)), 'probe/panel overlap: ' + field)
    require({row[key] for key in ('source', 'problem') for row in probes}.isdisjoint(
        row[key] for key in ('source', 'problem') for row in tests), 'shared source or run key')


def admit(entries, release):
    raw = blob(STEER, 'graph/steer7/exposure-ledger.json')
    require(sha(raw) == LEDGER, 'wrong ledger 7')
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for number in (5, 6, 7):
            name = f'tools/steer{number}/exposure_ledger.py'
            tool = root / name
            tool.parent.mkdir(parents=True)
            tool.write_bytes(blob(STEER, name))
        ledger, path = root / 'ledger.json', root / 'candidates.json'
        ledger.write_bytes(raw)
        path.write_bytes(encode(entries))
        lines = subprocess.check_output([sys.executable, '-B', tool, 'admit', path, '--ledger', ledger,
                                         '--ledger-sha256', LEDGER, '--release', release], text=True, cwd=ROOT).splitlines()
    require(re.fullmatch(rf'{len(entries)} candidates: 0 VIOLATION, 0 UNDECLARED-SOFT, 0 RESERVED-ADMITTED, '
                         r'0 warning, \d+ info', lines[-2]), 'failed ledger 7 admission')
    return dict(tool_sha256=sha(blob(STEER, 'tools/steer7/exposure_ledger.py')), ledger_sha256=LEDGER,
                summary=lines[-2], output_sha256=sha(encode(lines)), candidates_sha256=sha(encode(entries)))


def register():
    report, available, forbidden = inventory()
    require(sha(encode(report)) == sha((OUT / 'inventory.json').read_bytes()) == INVENTORY, 'inventory drift')
    frame = dict(schema='underfill/plan/1', base=BASE, inventory_sha256=INVENTORY, panels={}, rows=[], limit=LIMIT,
                 methods=METHODS, probe_blocks=7, blocks=8, warm=4, probe_hot=24, hot=48, seed=7107, resamples=10000)
    lists = {}
    for arch, kernels in available.items():
        indexed = {item['recipe']['index']: item for item in kernels.values()}
        probes = [row for index in PROBES[arch] for depth in (8192, 12288)
                  for row in series(arch, indexed[index], depth, forbidden)]
        tests = list(panel(arch, kernels, probes, forbidden))
        independent(probes, tests, kernels)
        selected = probes + tests
        used = {row['uid'] for row in selected}
        require(len({row['body'] for row in selected}) == len(used) and len(tests) >= 12, 'body coverage')
        chosen = {uid: {field: value for field, value in kernels[uid].items() if field != 'anchors'} for uid in used}
        entry = report['releases'][arch] | dict(kernels=chosen)
        lists[arch] = candidates(selected, entry)
        entry['admission'] = admit(lists[arch], entry['libraries'][HOST[0]])
        frame['panels'][arch] = entry
        frame['rows'].extend(selected)
        print(arch, Counter(row['stratum'] for row in selected), entry['admission']['summary'])
        for row in selected:
            command(frame, row)
    require(all(len({row[key] for row in frame['rows']}) == len(frame['rows']) for key in ('id', 'problem')),
            'duplicate row or run key')
    return frame, lists


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    frame, lists = register()
    for arch, entries in lists.items():
        publish(OUT / f'CANDIDATES-{arch}.json', encode(entries), options.write)
    publish(OUT / 'plan.json', encode(frame), options.write)

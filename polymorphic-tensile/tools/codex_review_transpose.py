#!/usr/bin/env python3
"""Usage: codex_review_transpose.py ~/pt-data/codex-review-2/r57/square [--rev 2722efdab34]. CPU only."""

import argparse
from collections import defaultdict
from functools import cache
from hashlib import sha256
from math import comb, expm1, isclose
from pathlib import Path
import re
import subprocess

from codex_review_colpins import LOGIC, PINS, identities
from codex_review_corefolds import load
from codex_review_graphrows import Snapshot
from codex_review_library import encoded
from codex_review_queue import require
from codex_review_retrograph import index, read
from codex_review_ring import CASES, ranks
from codex_review_ring_images import SCOPED, manifest
from codex_review_transfer import lag, rates


FREEZE = '2722efdab34'
EDIT = 'edits/codex-col-transpose-issue-lag'
CASES5 = ('bb512', 'fb512', 'ff512', 'kv2048', 'kv8192')


@cache
def geometry(pin):
    label, source, uid, *_ = PINS[pin]
    folder = 'GridBased' if pin == 10132 else 'Origami'
    path = f'{LOGIC}/{folder}/gfx1201_Cijk_Alik_Bljk_{label}_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml'
    payload = subprocess.check_output(['git', 'show', f'{FREEZE}:{path}'], text=True)
    entries = re.split(r'(?m)^  - (?=\w)', payload)
    state, = [item for item in entries if f'\n    SolutionUID: {uid}\n' in item]

    def field(name):
        value, = re.findall(rf'(?m)^ *{name}: (.*)$', state)
        return value

    direct_a = re.findall(r'(?m)^ *DirectToVgprA: (.*)$', state)
    require(int(field('SolutionIndex')) == source and field('DirectToVgprB') == 'true' and
            direct_a == (['false'] if pin == 10132 else []) and field('PrefetchGlobalRead') == '2', pin)
    tile = [int(field(key)) for key in ('MacroTile0', 'MacroTile1', 'DepthU')]
    loads = [int(field('NumLoads' + axis)) for axis in ('A', 'B')]
    issued = [int(field('NumThreads')) * count * int(field('GlobalReadVectorWidth' + axis))
              for axis, count in zip(('A', 'B'), loads, strict=True)]
    require(issued == [tile[0] * tile[2], 2 * tile[1] * tile[2]], pin)
    return tile, issued, sum(loads)


def schedule(across, bands, iterations, shift, arm, treatment):
    stride = 2 if arm == 'P' and treatment else 2**shift
    starts = min(32, iterations // stride)
    require(starts >= 8 and starts & (starts - 1) == 0, 'stagger clamp')
    result = []
    positions = set()
    column_starts = {}
    for serial in range(across * bands):
        square, offset = divmod(serial, 64)
        major, minor = divmod(offset, 8)
        group_y, group_x = divmod(square, across // 8)
        if arm == 'T':
            major, minor = minor, major
        row, col = group_x * 8 + major, group_y * 8 + minor
        if arm == 'P' and treatment:
            row, col = serial % across, serial // across
        if arm == 'A':
            phase = col % starts * stride
        else:
            phase = row % 8 * stride
            require(column_starts.setdefault(row, phase) == phase, arm)
        require(0 <= row < across and 0 <= col < bands and (row, col) not in positions, serial)
        positions.add((row, col))
        result.append((row, col, phase))
    require(len(positions) == across * bands, arm)
    return result


def pressure(sequence, issued, iterations, result_bytes):
    neighbors = identical = extra = 0
    capacity = result_bytes
    for offset in range(0, len(sequence), 64):
        window = sequence[offset:offset + 64]
        require(len(window) == 64, 'short cohort')
        neighbors += 63
        identical += sum(first[2] == second[2] for first, second in zip(window[:-1], window[1:], strict=True))
        for axis, bytes_per_step in enumerate(issued):
            phases = defaultdict(set)
            for item in window:
                phases[item[axis]].add(item[2])
            for group in phases.values():
                span = min(max((value - origin) % iterations for value in group) for origin in group)
                extra += span * bytes_per_step
                capacity += iterations * bytes_per_step
    return extra, capacity, identical / neighbors


def compare(stated, calculated, label, tolerance=5.01e-7):
    require(stated.keys() == calculated.keys(), label)
    for key, expected in calculated.items():
        require(isclose(stated[key], expected, abs_tol=tolerance, rel_tol=0), (label, key, stated[key], expected))


def check_cell(name, doc, items, core, last_cache):
    pin, kind, rows, cols, depth, _ = CASES[name]
    item = items[pin]
    tile, requests, loads = geometry(pin)
    height, width, step = tile
    source, uid = PINS[pin][1:3]
    symbol = sha256(item['symbol'].encode()).hexdigest()
    require(doc['full_index'] == pin and doc['scoped_index'] == item['scoped'] == SCOPED[pin] and
            doc['source_index'] == source and doc['uid'] == str(item['uid']) and encoded(int(doc['uid'])) == uid and
            doc['symbol_sha256'] == symbol and doc['tile'] == tile and doc['geometry'] == [rows, cols, depth], name)
    require(item['loop'][0] == item['loop'][1] and item['loop'][0][3] == loads * 2, name)
    instructions = item['loop'][0][0] // 2
    word, destination, shift = (2, 2, 2) if kind == 'hh' else (1, 4, 1)
    dtype = {'hh': 'f16', 'bb': 'bf8/bf8->f32', 'fb': 'f8/bf8->f32', 'ff': 'f8/f8->f32'}[kind]
    across, bands, iterations = rows // height, cols // width, depth // step
    require(doc['dtype'] == dtype and doc['groups'] == across * bands and bands % 8 == across % 8 == 0, name)
    treatment = word * cols * depth >= last_cache
    require(treatment == (name == 'kv8192') and doc['changes_E'] is treatment, name)
    native = dict(arch='gfx1201', dtype='f16' if word == 2 else 'fp8', M=rows, N=cols, K=depth,
                  MT0=height, MT1=width, DU=step, batch=1, GSU=1, SU=32, shift=shift, mapping=1,
                  WGM=8, PGR=2, transA='T', transB='N')
    cap = 8 if bands == 8 else None
    require(core.e1_start_count(native) == cap, name)
    trigger = 'add_node(USO,mode=2)' + (';set(StaggerU=8)' if cap else '')
    proposed = trigger + (';set(WorkGroupMapping=1,strideShift=1)' if treatment else '')
    require(doc['edit'] == proposed, name)
    states = {'A': native}
    costs = {}
    for arm, op in [('E', trigger), ('P', proposed)]:
        reply = core.predict(native, core.parse_edit(op), core.load_constants(None))
        require(not reply['refusals'] and reply['edited']['mapping'] == 0, name)
        states[arm] = reply['edited']
        costs[arm + '/A'] = reply['delta_pct']
    compare(doc['core_pct'], costs, 'core', 1e-10)
    for arm, state in states.items():
        window = core.mechanism_state(state)
        require([window[key] for key in ('S_stagger', 'S', 'D_g', 'D_g_B', 'reuse_excess')] == doc['window'][arm], name)
    sequence = {arm: schedule(across, bands, iterations, shift, arm, treatment) for arm in 'AETP'}
    require(all(core.wgm_tile(idx, across, bands, 8) == item[:2] for idx, item in enumerate(sequence['A'])), name)
    equal = sum((idx % across, idx // across) == item[:2] for idx, item in enumerate(sequence['T']))
    require((equal == across * bands) == (across == 8), name)
    if treatment:
        require(all(one[:2] == two[:2] and one[2] == 2 * two[2]
                    for one, two in zip(sequence['T'], sequence['P'], strict=True)), name)
    effects = {arm: pressure(order, [size * word for size in requests], iterations, rows * cols * destination)
               for arm, order in sequence.items()}
    baseline = effects['A'][0] / effects['A'][1]
    factors = {}
    for arm, (lag_bytes, total, same) in effects.items():
        require(doc['lag_and_equal'][arm] == [lag_bytes / total, same], (name, arm))
        ratio = (total + lag_bytes) / (total * (1 + baseline))
        factors[arm] = ratio ** ((1 + same) / 2) if treatment else 1.
    factors['T'] *= 1 + 4 / (instructions * iterations)
    estimates = {key: 100 * (factors[key[0]] / factors[key[-1]] - 1)
                 for key in ('E/A', 'P/A', 'T/A', 'T/E', 'P/E', 'P/T')}
    compare(doc['predicted_pct'], estimates, 'issued lag')
    historical = rates(rows, cols, depth, pin, instructions)
    peer = {'E/A': historical['cap'], 'T/A': historical['transpose'], 'P/A': historical['cap']}
    if treatment:
        args = rows, cols, depth, height, width, step, word, destination, 1
        original, left = lag((*args, shift), 'native')
        changed, right = lag((*args, shift - 1), 'transpose')
        debt = sum(extent * max(0, new[0] - old[0], new[1] - old[1])
                   for extent, old, new in zip((rows, cols), left, right, strict=True))
        peer['P/A'] = changed - original + debt / (2 * (rows + cols))
    compare(doc['peer_pct'], {key: 100 * expm1(price) for key, price in peer.items()}, 'alias')
    print(name, pin, 'WGM1=T', equal, '/', across * bands, 'lag / capacity A E T P',
          [(extra, total) for extra, total, _ in effects.values()], 'P/A', doc['predicted_pct']['P/A'],
          doc['core_pct']['P/A'], doc['peer_pct']['P/A'])


def check(root, target, library):
    frozen = read(Snapshot(FREEZE), EDIT)
    now = read(target, EDIT)
    require(frozen['measured'] is None and dict(now, measured=None) == frozen, 'forecast changed')
    require(frozen['models'] == {'core': Snapshot('0f454eb8040').rev, 'peer': Snapshot('5184050d3c3').rev}, 'models')
    require(tuple(frozen['predicted']) == CASES5 and frozen['base'] == '0b9ed7ad655', 'predeclared roster')
    subprocess.run(['git', 'merge-base', '--is-ancestor', FREEZE, target.rev], check=True)
    graph_rev = Snapshot(frozen['models']['core'])
    graph = read(graph_rev, 'graph-v2')
    nodes = read(graph_rev, 'param-graph')['nodes'] | index(graph['nodes'])
    edges = index(graph['edges'])
    require(len(set(frozen['graph_path'])) == 4 and set(frozen['graph_path']) <= edges.keys(), 'base links')
    require(set(frozen['nodes']) - nodes.keys() == {'ISSUE_WEIGHTED_K_LAG'}, 'unexpected node')
    for source, destination, label in frozen['new_edges']:
        require(label and {source, destination} <= set(frozen['nodes']), 'unbound edit edge')
    items = manifest(root, square=True)
    shipped = identities(library)
    for pin, item in items.items():
        require(shipped[pin]['kernelName'] == item['symbol'] and shipped[pin]['solutionUid'] == int(item['uid']), pin)
    with load(graph_rev) as core:
        for name in CASES5:
            check_cell(name, frozen['predicted'][name], items, core, graph['arch']['gfx1201']['mall_mb'] << 20)
    first, last = ranks(32)
    coverage = 1 - sum(comb(32, count) for count in range(first)) / 2**31
    print('independent-lock sign interval', first, last, coverage)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('square', type=Path)
    parser.add_argument('--rev', default=FREEZE)
    parser.add_argument('--library', type=Path, default=Path.home() / 'pt-build/gfx1201/release/Tensile/library/gfx1201')
    args = parser.parse_args()
    check(args.square, Snapshot(args.rev), args.library)

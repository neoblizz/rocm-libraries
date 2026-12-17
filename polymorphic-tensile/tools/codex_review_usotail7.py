#!/usr/bin/env python3
"""Usage: tools/codex_review_usotail7.py [--source]. Check U2 launch words, aliases and split separation."""

import argparse
from collections import Counter, defaultdict
from math import ceil
from struct import pack

from codex_review_exposure7 import (BASE, LOCAL, PRIMARY, blob, counts, encode, extend, inverse,
                                    keys, parse, pin, require, sha, unique, verified)
from codex_review_plan7 import disjoint, steering
from graph_origami.fresh import equality, numeric
from graph_origami.panel import LOGIC


DESIGN = '619fe78f46de7df8c31a0ea47af153370443c562'
DIRECTORY = 'graph/origami/usotail/'


def source_table(release):
    raw = verified(LOGIC / release['logic'], BASE)
    require(sha(raw) == release['logic_sha256'] and release['revision'] == BASE, 'changed logic')
    problem, states, table = equality(raw)
    require(problem['DataType'] == problem['DestDataType'] == 4 and problem['TransposeA'], 'not FP16 T*')
    exact = unique((tuple(shape[:4]), choice[0]) for shape, choice in table)
    require(len(exact) == release['total_keys'] and len(states) == release['solutions'], 'table support')
    return exact, states, problem['TransposeB']


def packets(row, kernel, table=None):
    cell, arch = row['cell'], row['arch']
    recipe = kernel['recipe']
    size = recipe['size']
    height, width, single = size['macroTile']
    rows, cols, depth, step = (cell[field] for field in ('M', 'N', 'K', 'DU'))
    primary = arch == PRIMARY
    require(arch in (PRIMARY, LOCAL) and cell['arch'] == recipe['arch'] == arch
            and cell['transA'] == recipe['transA'] == 'T' and cell['transB'] == recipe['transB'] == ('T' if primary else 'N')
            and cell['batch'] == single == cell['GSU'] == 1 and min(rows, cols) > 1 and depth == 2048
            and (cell['MT0'], cell['MT1'], step) == (height, width, size['depthU']) and step in (64, 128),
            'shape, layout or grain')
    require(row['index'] == recipe['index'] and row['uid'] == recipe['uid'] and row['symbol'] == recipe['symbol_sha256']
            and kernel['abi']['body'] == row['body'] and row['logic_index'] == kernel['logic_index']
            and row['base'] == '' and row['edit'] == 'add_node(USO,mode=1)', 'incumbent or edit')
    if table is not None:
        exact, states, transposed = table
        choice = exact[rows, cols, 1, depth]
        state = states[choice]
        require(choice == row['logic_index'] and bool(transposed) == primary and state['SolutionUID'] == row['uid']
                and state['StreamK'] == 0 and not state.get('CustomKernelName')
                and (state['MacroTile0'], state['MacroTile1']) == (height, width), 'wrong logic or experimental')
        for field in ('DepthU', 'StaggerU', 'StaggerUMapping', 'GlobalSplitU', 'WorkGroupMapping', 'WorkGroupMappingXCC'):
            require(state[field] == size[field[0].lower() + field[1:]], 'source ' + field)
    across, down = ceil(rows / height), ceil(cols / width)
    groups, compute = across * down, 304 if primary else 32
    require(groups == row['grid'] and size['globalSplitU'] == (-1 if primary else 1)
            and (not primary or compute // groups <= 1), 'GSU1 not implied')
    shift, driver, requested = size['staggerStrideShift'], size['staggerUMapping'], size['staggerU']
    effective = min(requested, 1 << ((depth // (step << shift)).bit_length() - 1))
    starts = min(effective, (across, down)[driver])
    mapping, xcc = size['workGroupMapping'], size['workGroupMappingXCC']
    expected = dict(shift=shift, driver='MN'[driver], k_step=step << shift, xcc=xcc, wgm=mapping,
                    starts=list(range(0, starts * (step << shift), step << shift)))
    require(encode(row['placement']) == encode(expected) and effective == row['effective']
            and starts == row['starts'] >= 2 and size['workGroupMappingXCCGroup'] == -1, 'stagger or group')
    length = kernel['abi']['packed']
    require(length in ((192,) if primary else (204, 208)), 'unknown packet')
    word = mapping + xcc * 65536 + compute * 4194304
    low = 1 + 32768 * size['globalSplitUCoalesced'] + 16384 * size['globalSplitUWorkGroupMappingRoundRobin']
    staggered = low + 65536 * (requested + 256 * shift + 8192 * driver)
    packets = []
    for control in (staggered, low):
        normalized = bytearray(length)
        normalized[:32] = pack('<8I', 1, control, word, groups, rows, cols, 1, depth)
        normalized[48:68] = pack('<4If', depth, rows * depth, cols if primary else depth, cols * depth, 1 / 1024)
        normalized[88:104] = pack('<4I', rows, rows * cols, rows, rows * cols)
        normalized[{192: 120, 204: 152, 208: 156}[length]] = 4
        packets.append(normalized.hex())
    calls = min(128, max(4, ceil(2**35 / (rows * cols * depth))))
    expect = [rows, cols, depth, arch, row['index'], numeric(row['uid']), row['symbol'], groups,
              staggered, calls, kernel['threads'], word, *packets]
    require(encode(expect) == encode(row['launch']), 'registered packets or command differ')
    return expect


def review(source):
    pin(DESIGN, 'pt/codex-usotail')
    histories = [steering('d9871fcac46')]
    split = parse(blob(pin('d6719b7c22e', 'pt/codex-splitcost'), 'graph/splitcost/plan.json'))
    reserved = defaultdict(set)
    for row in split['rows']:
        arch = row['arch']
        panel = split['panels'][arch]
        extend(reserved, keys(row, panel['kernels'][row['uid']]['aliases'], row['body'], inverse(arch, panel['images'])))
        reserved['problem'].add(row['source'])
    histories.append(reserved)
    summary = {}
    for arch, names in [(LOCAL, ('local',)), (PRIMARY, ('probe', 'panel'))]:
        graph = parse(blob(DESIGN, 'graph/edits/codex-usotail-' + arch + '.json'))
        release, table = None, None
        for name in names:
            frame = parse(blob(DESIGN, DIRECTORY + name + '.json'))
            if release is None:
                release = frame['release']
                if source:
                    table = source_table(release)
            evidence = graph['evidence'][name]
            require(frame['release'] == release and sha(encode(frame)) == evidence['sha256'], 'graph or release')
            mapping = inverse(arch, release['images'])
            exported = blob(DESIGN, DIRECTORY + name + '-candidates.json')
            require(sha(exported) == frame['screen']['candidates_sha256'], 'screen input')
            group = defaultdict(set)
            for row, submitted in zip(frame['rows'], parse(exported), strict=True):
                require(submitted['build'] == release['libraries']['library/libhipblaslt.so']
                        and submitted['declared_soft'] == [] and all(encode(value) == encode(row[field])
                        for field, value in submitted.items() if field not in ('build', 'declared_soft')), 'wrong export')
                kernel = frame['kernels'][row['uid']]
                packets(row, kernel, table)
                extend(group, keys(row, kernel['aliases'], row['body'], mapping))
                group['macro'].update(alias['macro'] for alias in kernel['aliases'])
            rows = frame['rows']
            require(len(group['body']) == len(group['problem']) == len(rows) == len(frame['kernels'])
                    and Counter(str(row['cell']['DU']) for row in rows) == evidence['counts']
                    and Counter(row['lane'] for row in rows) == evidence['lanes'], 'support drift')
            for earlier in histories:
                disjoint(group, earlier)
            histories.append(group)
            summary[name] = dict(counts=counts(group), min_grid=min(row['grid'] for row in rows),
                                 starts=sorted({row['starts'] for row in rows}))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', action='store_true', help='also read the two logic YAMLs and verify every pick')
    print(encode(review(parser.parse_args().source)).decode(), end='')

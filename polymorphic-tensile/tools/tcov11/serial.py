#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.serial mixed. No device launches."""

import argparse
from collections import Counter
from math import prod
from pathlib import Path

import yaml

from cover11 import inventory as typed
from eval10 import library
from graph_origami.backend import cache_hint
from graph_origami.evidence import encode, require, sha, unique
from graph_origami.panel import local_kernel, uid_string
from perfwave9 import inventory as base
from perfwave9.panel import IDENTITY
from perfwave9.panel_d import token
from tcov11 import census, inventory, releases, tables


TOKEN = dict(typed.TOKEN, Double='f64')
MI_K = {'Half': 16, 'BFloat16': 16, 'XFloat32': 8, 'Double': 4, 'Int8': 32, 'Float8_fnuz': 32,
        'Float8BFloat8_fnuz': 32, 'BFloat8Float8_fnuz': 32, 'BFloat8_fnuz': 32}


def bind(raw, matcher, records, family, layout):
    """Bind every raw key and solution. Duplicate source indices are not permission to use the last record."""
    document = yaml.load(raw, Loader=yaml.CSafeLoader)
    selector = document.get('LibraryType', family)
    require(selector in ('Equality', 'GridBased') and matcher['predicate']['type'] == selector + 'Matching'
            and matcher['library'].get('distance', selector) == selector, 'changed matching rule')
    entries = [document['DefaultSolution'] | entry for entry in document['Solutions']]
    states = unique((entry['SolutionUID'], entry) for entry in entries)
    require(states.keys() == {uid_string(item['solutionUid']) for item in records.values()}
            and len(records) == len(states), 'source UID mismatch')
    multiplicity = Counter(entry['SolutionIndex'] for entry in entries)
    picks = unique((tuple(entry['key']), entry['index']) for entry in matcher['library']['table'])
    choices, seen = [], set()
    for key, pick in document['ExactLogic']:
        rows, cols, batch, depth, *strides = key
        shape = rows, cols, batch, depth
        source = tuple(key) if tuple(key) in picks else shape
        require(source not in seen and source in picks, 'missing or duplicate ExactLogic key')
        seen.add(source)
        index = picks[source]
        require(records[index]['libraryLogicIndex'] == pick[0], 'selector changed the incumbent')
        reason = None
        if multiplicity[pick[0]] != 1:
            reason = 'ambiguous_logic_index'
        if strides and strides != [rows, rows, depth if layout[0] == 'T' else rows, cols if layout[1] == 'T' else depth]:
            reason = 'non_dense_stride'
        choices.append((shape, index, reason))
    require(seen == picks.keys(), 'unplanned serialized key')
    return states, choices


def kernel(name, entry, prefix, problem, item, state, abi):
    size = item['sizeMapping']
    require(problem == item['problemType'] and item['libraryLogicIndex'] == state['SolutionIndex']
            and size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1]
            and size['depthU'] == state['DepthU'] and size['globalSplitU'] == state['GlobalSplitU']
            and size['workGroupMapping'] == state['WorkGroupMapping'], 'unbound solution')
    static = size['tileProcessingStrategy'] == 'None' and size['workAssignment'] == 'StaticGrid'
    recipe = dict(local_kernel(item), arch='gfx942') if static else dict(
        uid=uid_string(item['solutionUid']), index=item['index'], symbol_sha256=sha(item['kernelName'].encode()))
    left, right, dest = (TOKEN[problem[side + 'Type']] for side in 'abd')
    require('/'.join(typed.SOURCE.get(value, value) for value in (left, right, dest)) == entry['dtype'],
            'storage type changed')
    limits = [pred['value'] for pred in item['problemPredicate']['value'] if pred['type'] == 'GlobalSplitUCheckMinK']
    macro = '|'.join(map(str, ('gfx942', left, *size['macroTile'][:2], size['depthU'])))
    return dict(recipe=recipe, abi=abi, release=name, filename=Path(entry['path']).name, table=prefix,
                dtype=left, dtypeB=right, out=dest, logic_index=state['SolutionIndex'], macro=macro, limits=limits,
                threads=prod(size['workGroup']), internal=item['internalArgsSupport'], static=static,
                mapping_sha256=sha(encode(size)), adaptive_nt=size['adaptiveGemmNTAB'],
                sync_per_wg=size['synchronizerSizePerWG'], scale_ab=problem['useScaleAB'], scale_cd=problem['useScaleCD'],
                mbsk=state.get('MbskPrefetchMethod', -1), bias=problem['useBias'],
                compute_inputs=[problem['computeInputTypeA'], problem['computeInputTypeB']])


def read(job, group):
    name, folder, prefix = job
    table_file, image = (folder / (prefix + suffix) for suffix in ('.dat.zlib', '.co'))
    table = base.read(table_file)
    inverse = base.read(folder / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    matcher, = table['library']['rows']
    records = unique((item['index'], item) for item in table['solutions'])
    problem = table['solutions'][0]['problemType']
    layout = ''.join('T' if problem['trans' + side] else 'N' for side in 'AB')
    entry = group[layout]
    raw = (census.prior.BASE / entry['path']).read_bytes()
    require(sha(raw) == entry['source'], 'changed table source')
    states, choices = bind(raw, matcher, records, entry['family'], layout)
    require(len(choices) == entry['keys'] and len(states) == entry['solutions'], 'source cardinality')
    bodies = base.object_table(image, 'gfx942')
    codes = inventory.text_index(image)
    require(codes.keys() == bodies.keys() == {item['kernelName'] for item in records.values()}, 'different ELF')
    items = {}
    for index, item in records.items():
        symbol, number = item['kernelName'], item['solutionUid']
        padded, code = codes[symbol]
        require(inverse[number] == index and padded == bodies[symbol]['body'], 'different inverse UID map or text')
        items[index] = kernel(name, entry, prefix, problem, item, states[uid_string(number)],
                              dict(bodies[symbol], code=code))
    header = dict(path=entry['path'], release=name, source=entry['source'], layout=layout, family=entry['family'],
                  table=sha(table_file.read_bytes()), image=sha(image.read_bytes()), problem=sha(encode(problem)),
                  storage=[problem['aType'], problem['bType']], inputs=[problem['computeInputTypeA'],
                  problem['computeInputTypeB']], dest=problem['dType'], solutions=len(items), symbols=len(bodies),
                  keys=len(choices), class_name=entry['class_name'])
    if matcher['library']['distance'] != entry['family']:
        header['selector'] = matcher['library']['distance']
    return header, items, choices


def directory(target):
    seen = set()
    for name, group in tables.groups(target).items():
        tables.build(name, group, 4)
        for job in base.tables({name: releases.folder(name)}):
            header, items, choices = read(job, group)
            require(header['path'] not in seen, 'duplicate table')
            seen.add(header['path'])
            yield header, items, choices
    require(seen == {item['path'] for group in tables.groups(target).values() for item in group.values()},
            'unbound file')


def guard(item, blocked):
    """Only necessary pre-wire checks. Never infer a launch from a packet byte count."""
    recipe, internal = item['recipe'], item['internal']
    identity = dict(uid=recipe['uid'], symbol=recipe['symbol_sha256'], **item['abi'])
    if any(token(identity, key) in blocked.get(key, ()) for key in ('uid', 'symbol', 'body', 'code')):
        return 'exposed'
    if not item['static']:
        return 'not_static'
    size = recipe['size']
    mode, gsu = size['globalAccumulation'], size['globalSplitU']
    if mode not in (2, 3) or gsu not in (-1, 1) or item['limits'] != [[32, gsu]]:
        return 'split_schedule'
    if (size['CUOccupancy'] <= 0 or not size['BufferLoad'] or not size['BufferStore'] or size['adaptiveGemm']
            or item['adaptive_nt'] or recipe['swizzleA'] or recipe['swizzleB'] or size['staggerUMapping'] not in (0, 1)
            or size['workGroupMappingXCCGroup'] != -1 or size['workGroupMappingXCC'] not in (1, 2, 4, 8)
            or not 0 < size['workGroupMapping'] <= 32767):
        return 'unsupported_schedule'
    if (internal['version'] != 3 or internal['useSFC'] or
            not all(internal[key] for key in ('gsu', 'wgm', 'staggerU', 'useUniversalArgs'))):
        return 'control_word'
    if size['workspaceSizePerElemC'] != 4:
        return 'non_fp32_workspace'
    depth = MI_K.get(recipe['types']['mi'])
    if item['threads'] not in (128, 256) or size['matrixInstruction'] != [16, 16, depth, 1]:
        return 'matrix_or_workgroup'
    return service_guard(item)


def service_guard(item):
    size = item['recipe']['size']
    if any(cache_hint(size, side) for side in 'AB'):
        return 'outside_zero_hint_contract'
    if size['globalAccumulation'] == 3 and item['mbsk'] != 0:
        return 'other_mbsk_schedule'
    return None


def scan(header, items, choices, blocked):
    guards = {index: guard(item, blocked) for index, item in items.items()}
    reasons, rows = Counter(), []
    for shape, index, reason in choices:
        item = items[index]
        reason = reason or guards[index]
        if not reason and shape[2] != 1:
            reason = 'outside_X1_batch'
        if not reason:
            reason, row = library.candidate(shape, item, blocked)
            if row is not None:
                row['cell']['dtypeB'] = item['dtypeB']
                row.update(logic_file=header['path'], code=item['abi']['code'], scale_ab=item['scale_ab'],
                           scale_cd=item['scale_cd'], bias=item['bias'])
                require(all(token(row, key) not in blocked.get(key, ()) for key in (*IDENTITY, 'code')),
                        'exposure crossed schedule screen')
                rows.append(row)
        reasons[reason] += 1
    require(len(rows) == reasons['eligible'] and sum(reasons.values()) == header['keys'], 'key recount drift')
    return reasons, rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=tables.PREFIX)
    args = parser.parse_args()
    totals = Counter()
    for meta, kernels, exact in directory(args.target):
        counts, possible = scan(meta, kernels, exact, dict(problem=set(), macro=set()))
        totals.update(counts)
        print(meta['release'], meta['layout'], meta['keys'], len(possible), flush=True)
    print('before history and wire checks', totals)

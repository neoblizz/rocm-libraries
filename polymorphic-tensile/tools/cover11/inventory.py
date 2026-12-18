#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.inventory [--only TypeH] [--jobs 2]."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import prod
from pathlib import Path

import msgpack

from cover11 import census, releases
from eval10 import library
from graph_origami.backend import cache_hint
from graph_origami.evidence import encode, require, sha, unique
from graph_origami.panel import local_kernel, uid_string
from perfwave9 import inventory, panel
from split8.screen import exact_keys


CACHE = census.DATA / 'index'
TOKEN = {'Float8_fnuz': 'fp8', 'BFloat8_fnuz': 'bf8', 'Half': 'f16', 'BFloat16': 'bf16', 'Float': 'f32',
         'Int8': 'i8', 'Int32': 'i32'}
SOURCE = {'fp8': 'f8n', 'bf8': 'b8n'}


def types(problem, extension='x1'):
    left, right, dest = (TOKEN[problem[side + 'Type']] for side in 'abd')
    if extension == 'x2g':
        require(left == right == dest == 'bf16' and problem['cType'] == 'BFloat16'
                and problem['computeInputTypeA'] == problem['computeInputTypeB'] == 'BFloat16'
                and not problem['transA'] and problem['transB'] and problem['stridedBatched'] and not problem['groupedGemm']
                and problem['computeType'] == 'Float' and problem['useGradient'] and problem['useBias'] == 1
                and problem['biasSrcWhiteList'] == [1] and 'BFloat16' in problem['biasDataTypeWhiteList']
                and problem['activationType'] == 'None' and problem['useScaleAlphaVec']
                and not (problem['useE'] or problem['useScaleAB'] or problem['useScaleCD']), 'wrong B gradient ABI')
        return left, right, dest
    if extension == 'x2i':
        require(left == right == 'i8' and dest == 'i32' and problem['cType'] == problem['computeType'] == 'Int32'
                and problem['computeInputTypeA'] == problem['computeInputTypeB'] == 'Int8'
                and not (problem['useScaleAB'] or problem['useScaleCD'] or problem['useBias'] or problem['useE']
                         or problem['useGradient']) and problem['useScaleAlphaVec']
                and problem['activationType'] == 'Hipblaslt_all' and problem['activationComputeDataType'] == 'Int32',
                'wrong integer ABI')
        return left, right, dest
    mode = {'x1': 'Scalar', 'x2v': 'Vector'}[extension]
    require(left in SOURCE and right in SOURCE and problem['dType'] == problem['cType'] and problem['useScaleAB'] == mode
            and problem['useScaleCD'] == (dest in SOURCE) and problem['useBias'] == 1
            and problem['useScaleAlphaVec'] and problem['activationType'] == 'Hipblaslt_all', 'wrong epilogue')
    if extension == 'x2v':
        require(left == right == 'fp8' and dest in ('bf16', 'f16'), 'unsupported vector types')
    return left, right, dest


def index_table(job):
    name, folder, prefix = job
    table_file, image_file = (folder / (prefix + suffix) for suffix in ('.dat.zlib', '.co'))
    table = inventory.read(table_file)
    inverse = inventory.read(folder / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    matcher, = table['library']['rows']
    require(matcher['predicate']['type'] == 'GridBasedMatching', 'not a grid pick')
    records = unique((item['index'], item) for item in table['solutions'])
    first = next(iter(records.values()))['problemType']
    left, right, dest = types(first, releases.extension(name))
    layout = ''.join('T' if first['trans' + operand] else 'N' for operand in 'AB')
    entry = releases.groups(releases.extension(name))[name][layout]
    require(entry['dtype'] == '/'.join(SOURCE.get(token, token) for token in (left, right, dest)), 'wrong types')
    raw = (census.prior.BASE / entry['path']).read_bytes()
    require(sha(raw) == entry['source'], 'changed YAML')
    states, picks = exact_keys(raw, records, matcher['library']['table'])
    require((len(picks), len(records)) == (entry['keys'], entry['solutions']), 'key/solution count drift')
    bodies = inventory.object_table(image_file, 'gfx942')
    require({record['kernelName'] for record in records.values()} == bodies.keys(), 'ELF set')
    kernels = {}
    filename = Path(entry['path']).name
    for index, item in records.items():
        number, size, logic = item['solutionUid'], item['sizeMapping'], item['libraryLogicIndex']
        state = states[logic]
        require(first == item['problemType'] and inverse[number] == index and uid_string(number) == state['SolutionUID']
                and size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1]
                and size['depthU'] == state['DepthU'] and size['globalSplitU'] == state['GlobalSplitU']
                and size['workGroupMapping'] == state['WorkGroupMapping'], 'source identity mismatch')
        static = size['tileProcessingStrategy'] == 'None' and size['workAssignment'] == 'StaticGrid'
        symbol = item['kernelName']
        recipe = dict(local_kernel(item), arch='gfx942') if static else dict(
            uid=uid_string(number), index=index, symbol_sha256=sha(symbol.encode()))
        limits = [pred['value'] for pred in item['problemPredicate']['value'] if pred['type'] == 'GlobalSplitUCheckMinK']
        macro = '|'.join(map(str, ['gfx942', left, *size['macroTile'][:2], size['depthU']]))
        kernels[index] = dict(recipe=recipe, abi=bodies[symbol], release=name, filename=filename, table=prefix,
                              dtype=left, dtypeB=right, out=dest, logic_index=logic, macro=macro,
                              threads=prod(size['workGroup']), internal=item['internalArgsSupport'], static=static,
                              mapping_sha256=sha(encode(size)), adaptive_nt=size['adaptiveGemmNTAB'],
                              sync_per_wg=size['synchronizerSizePerWG'], scale_ab=first['useScaleAB'],
                              scale_cd=first['useScaleCD'], mbsk=state.get('MbskPrefetchMethod', -1), limits=limits)
        if name == 'GradB':
            kernels[index].update(gradient='B', bias_workspace=size['workspaceSizePerElemBias'])
    header = dict(file=filename, source=entry['source'], table=sha(table_file.read_bytes()), image=sha(image_file.read_bytes()),
                  kernels=len(kernels), bodies=len(bodies), keys=len(picks))
    cache = CACHE / name
    cache.mkdir(parents=True, exist_ok=True)
    encoded = msgpack.packb((header, kernels, list(picks.items())))
    target = cache / (prefix + '.mpk')
    temporary = target.with_suffix('.tmp')
    temporary.write_bytes(encoded)
    temporary.replace(target)
    return name, layout, Counter(schedule(item, None) or 'ok' for item in kernels.values()), len(bodies), len(picks)


def load(job):
    return inventory.load(job, cache_root=CACHE)


def schedule(item, blocked):
    recipe, internal = item['recipe'], item['internal']
    if blocked and (str(panel.uid_number(recipe['uid'])) in blocked['uid']
                    or recipe['symbol_sha256'] in blocked['symbol'] or item['abi']['body'] in blocked['body']):
        return 'exposed'
    if not item['static']:
        return 'not_static'
    size = recipe['size']
    mode = size['globalAccumulation']
    if mode not in (2, 3) or size['globalSplitU'] not in (-1, 1) or item['limits'] != [[32, size['globalSplitU']]]:
        return 'split_schedule'
    if (size['workspaceSizePerElemC'] != 4 or size['CUOccupancy'] <= 0 or not size['BufferLoad'] or not size['BufferStore']
            or size['adaptiveGemm'] or item['adaptive_nt'] or recipe['swizzleA'] or recipe['swizzleB']
            or size['staggerUMapping'] not in (0, 1) or size['workGroupMappingXCCGroup'] != -1
            or size['workGroupMappingXCC'] not in (1, 2, 4, 8) or not 0 < size['workGroupMapping'] <= 32767):
        return 'unsupported_schedule'
    if (internal['version'] != 3 or internal['useSFC'] or
            not all(internal[key] for key in ('gsu', 'wgm', 'staggerU', 'useUniversalArgs'))):
        return 'control_word'
    sizes = {2: 156, 3: 176} if item['release'] == 'Int8' else {2: 188, 3: 208}
    depth = 32
    if item['release'] == 'GradB':
        if mode != 2 or item['gradient'] != 'B' or item['bias_workspace'] != 4 or size['globalSplitU'] != 1:
            return 'unbound_gradient'
        sizes, depth = {2: 160}, 16
    if item['abi']['packed'] != sizes[mode] + 16 * item['scale_cd']:
        return 'packet_length'
    if item['threads'] not in (128, 256) or size['matrixInstruction'] != [16, 16, depth, 1]:
        return 'matrix_or_workgroup'
    if any(cache_hint(size, side) for side in 'AB'):
        return 'outside_zero_hint_contract'
    if mode == 3 and item['mbsk'] != 0:
        return 'other_mbsk_schedule'
    return None


def candidate(shape, kernel, blocked):
    if shape[2] != 1:
        return 'outside_X1_batch', None
    reason, row = library.candidate(shape, kernel, blocked)
    if row is not None:
        row['cell']['dtypeB'] = kernel['dtypeB']
        row['scale_ab'], row['scale_cd'] = kernel['scale_ab'], kernel['scale_cd']
        row['band'] = '/'.join([kernel['dtype'], kernel['dtypeB'], kernel['out'], row['layout']])
        if kernel['release'] == 'GradB':
            row['gradient'] = kernel['gradient']
            info = row['cell']
            if (row['ga'], row['natural'], row['parts']) != (2, 1, 2) or info['batch'] != 1:
                return 'gradient_split', None
            row['bias_bytes'] = 2 * info['N']
            row['bias_workspace'] = 2 * kernel['bias_workspace'] * info['N']
            padded = 8 * row['tiles'] * info['MT0'] * info['MT1']
            if (padded + row['bias_workspace'] > library.strata.PREFERENCE
                    or 8 * info['M'] * info['N'] + row['bias_workspace'] > library.strata.SPACE):
                return 'gradient_workspace', None
    return reason, row


def tables(names):
    return inventory.tables({name: releases.folder(name) for name in names})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--jobs', type=int, default=2)
    args = parser.parse_args()
    groups = releases.groups()
    names = args.only or sorted(groups)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for result in pool.map(index_table, tables(names)):
            print(*result, flush=True)


if __name__ == '__main__':
    main()

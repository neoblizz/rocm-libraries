#!/usr/bin/env python3
"""Usage: PYTHONPATH=polymorphic-tensile/tools python3 -B polymorphic-tensile/tools/demand/release.py."""

from collections import Counter, defaultdict
from math import ceil, prod
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

import yaml

from codex_review_library import LLVM, read, unbundle
from graph_core import effective_su, tiles_along
from graph_origami.evidence import ROOT, encode, require, sha, unique, verified
from graph_origami.fresh import numeric
from graph_origami.panel import LOGIC, local_kernel, uid_string


BASE = 'f117d96005a9131b0f8307238ec3fdab2a8a88d5'
FILE = (LOGIC / 'aquavanjaram/gfx942/Equality' /
        'aquavanjaram_Cijk_Alik_Bljk_HHS_BH_Bias_HAS_SAV_UserArgs.yaml')
LIB = Path.home() / 'pt-data/codex-demand/panel'
HOST = '2577e057961c6c44cc123f0ffba6f2b3491e85e099fcca078719d2a396089bbe'
DEVICE = 'MI300X bare node'
FRAME = 'd9812f6b3f7787e868ea61648784cea2ec67f64476630b836adf95f494a670fd'
COMPILED = '5bfafbd8d59ac991f1fa161c0de2ecf112970e6e5a13b49918f03181a1707ad4'
LIBRARIES = {'library/libhipblaslt.so': HOST,
             'tensilelite/libtensilelite-host.so': 'f12b705082f2704a2f9d6b3d03df11c47c4cb864c958c03288bc37f319d7cbaa',
             'libamdhip64.so': '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d'}
ABI = ('Gemm info', 'kernel info0', 'kernel info1', 'numWG', 'SizesFree0', 'SizesFree1',
       'SizesFree2', 'SizesSum0', 'A', 'B', 'strideA0', 'strideA1', 'strideB0', 'strideB1',
       'alpha', 'beta', 'D', 'C', 'strideD0', 'strideD1', 'strideC0', 'strideC1',
       'AddressScaleAlphaVec', 'bias', 'biasType', 'StrideBias', 'activationAlpha',
       'activationBeta', 'activationType', 'batchOffsetD', 'batchOffsetC', 'batchOffsetA',
       'batchOffsetB')


def abi(path):
    with TemporaryDirectory() as directory:
        work = Path(directory)
        text = unbundle(path, 942, work)
        raw = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', work / 'bundle.hsaco'], text=True)
    records = {}
    for part in raw.split('AMDGPU Metadata:\n')[1:]:
        document = yaml.load(part.lstrip().split('\n...')[0], Loader=yaml.CSafeLoader)
        for kernel in document['amdhsa.kernels']:
            name, args = kernel['.name'], kernel['.args']
            require(name in text and name not in records, 'ABI symbol crosswalk')
            expected = []
            packed = 0
            for field in ABI:
                length = 8 if field in ('A', 'B', 'D', 'C', 'AddressScaleAlphaVec', 'bias') or \
                    field.startswith('batchOffset') else 4
                expected.append((field, packed, length))
                packed += length
            actual = [(field['.name'], field['.offset'], field['.size']) for field in args]
            records[name] = dict(args_sha256=sha(encode(args)), text_sha256=sha(text[name]),
                                 segment=kernel['.kernarg_segment_size'], packed=actual[-1][1] + actual[-1][2],
                                 supported=actual == expected and kernel['.kernarg_segment_size'] == 176)
    require(set(records) == set(text), 'missing symbol')
    return records


def release(directory=LIB):
    logic = verified(FILE, BASE)
    require(sha(logic) == '292c6449ee71d123100da75c4bf6523a47f1d1fa39c1c758e3e43036a296ac96',
            'not the shipped logic')
    source = yaml.load(logic, Loader=yaml.CSafeLoader)
    require(source['LibraryType'] == 'Equality' and source['ArchitectureName'] == 'gfx942'
            and source['IndexOrder'] == [2, 3, 0, 1], 'wrong problem family')
    mapping = read(directory / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib')
    require(list(mapping) == [0], 'not the scoped release')
    table = mapping[0]
    images = {path.name: sha(path.read_bytes()) for path in sorted(directory.iterdir())}
    require(set(images) == {table + '.co', table + '.dat.zlib', 'Kernels.so-000-gfx942.hsaco',
                            'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib',
                            'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib',
                            'TensileLibrary_lazy_gfx942.dat.zlib'}, 'unexpected image set')
    uid_map = read(directory / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    metadata = abi(directory / (table + '.co'))
    generated = read(directory / (table + '.dat.zlib'))
    records = unique((entry['index'], entry) for entry in generated['solutions'])
    serialized = unique((entry['solutionUid'], entry['index']) for entry in records.values())
    require(uid_map == serialized and len(records) == len(source['Solutions']) == 338
            and set(records) == set(range(len(records))), 'UID/index crosswalk')
    choices = unique((tuple(shape), pair[0]) for shape, pair in source['ExactLogic'])
    matcher, = generated['library']['rows']
    actual = unique((tuple(row['key']), row['index']) for row in matcher['library']['table'])
    require(len(actual) == 411 and choices == actual and set(choices.values()) <= set(records),
            'shipped shape to index')
    kernels, aliases = {}, defaultdict(list)
    for index, original in enumerate(source['Solutions']):
        record = records[index]
        size = record['sizeMapping']
        recipe = dict(local_kernel(record), arch='gfx942')
        require(original['SolutionIndex'] == index == record['libraryLogicIndex']
                and original['SolutionUID'] == uid_string(record['solutionUid']) == recipe['uid']
                and [original['MacroTile0'], original['MacroTile1'], 1] == size['macroTile']
                and original['DepthU'] == size['depthU'] and original.get('StaggerU', 32) == size['staggerU']
                and original['PrefetchGlobalRead'] == size['PrefetchGlobalRead']
                and original.get('WorkGroup', [16, 16, 1]) == size['workGroup'], 'logic mismatch at ' + str(index))
        require(recipe['transA'] == 'T' and recipe['transB'] == 'N' and set(recipe['types'].values()) == {'Half'}
                and not recipe['swizzleA'] and not recipe['swizzleB'] and record['problemType']['useBias'] == 1,
                'unsupported problem')
        body = metadata[record['kernelName']]
        threads = prod(size['workGroup'])
        require(size['WavefrontSize'] == 64 and size['waveNum'] * 64 == threads, 'worker geometry')
        kernels[index] = dict(recipe=recipe, threads=threads, abi=body, internal=record['internalArgsSupport'],
                              adaptive_nt=size['adaptiveGemmNTAB'], mapping_sha256=sha(encode(size)))
        aliases[body['text_sha256']].append(index)
    for indices in aliases.values():
        for index in indices:
            kernels[index]['aliases'] = [dict(index=other, uid=kernels[other]['recipe']['uid'],
                                             symbol=kernels[other]['recipe']['symbol_sha256']) for other in indices]
    return choices, kernels, dict(logic=FILE.relative_to(ROOT.parent).as_posix(), revision=BASE,
                                  logic_sha256=sha(logic), images=images, host=LIBRARIES, environment=DEVICE,
                                  binary_sha256=FRAME, compiled_sha256=COMPILED, solutions=len(records),
                                  texts=len(aliases), symbols=len(metadata), mappings_sha256=sha(encode(kernels)))


def shape_keys(shape, kernel):
    rows, cols, batch, depth = shape
    size = kernel['recipe']['size']
    height, width, _ = size['macroTile']
    return f'gfx942|{rows}|{cols}|{depth}|{batch}', f'gfx942|f16|{height}|{width}|{size["depthU"]}'


def gate(shape, kernel):
    size = kernel['recipe']['size']
    support = kernel['internal']
    if size['globalSplitU'] != 1:
        return 'not_fixed_gsu1'
    if (kernel['adaptive_nt'] or not kernel['abi']['supported'] or kernel['threads'] not in (128, 256)
            or support['version'] != 3 or support['useSFC'] or not support['useUniversalArgs']
            or not all(support[name] for name in ('gsu', 'wgm', 'staggerU')) or not size['BufferLoad']):
        return 'unsupported_abi'
    group = size['workGroupMappingXCCGroup']
    group = 304 if group == -1 else group
    xcc = size['workGroupMappingXCC']
    if not (1 <= xcc < 64 and 1 <= group < 1024 and not group % xcc and 0 < size['workGroupMapping'] < 65536
            and size['staggerUMapping'] in (0, 1) and 0 <= size['staggerU'] < 256
            and 0 <= size['staggerStrideShift'] <= 31 and size['CUOccupancy'] > 0):
        return 'unresolved_mapping'
    rows, cols, batch, depth = shape
    if batch != 1 or rows * cols * 2 > 128 << 20 or (rows + cols) * depth * 2 > 512 << 20:
        return 'outside_budget'
    if depth > (1 << 24) or struct.unpack('<e', struct.pack('<e', depth / 1024))[0] != depth / 1024:
        return 'not_exact_control'
    return None


def candidate(shape, kernel):
    recipe = kernel['recipe']
    problem, macro = shape_keys(shape, kernel)
    rows, cols, batch, depth = shape
    size = recipe['size']
    height, width, _ = size['macroTile']
    tiles_m, tiles_n = ceil(rows / height), ceil(cols / width)
    groups = tiles_m * tiles_n
    lower = 1 | int(size['globalSplitUCoalesced']) << 15 | int(size['globalSplitUWorkGroupMappingRoundRobin']) << 14
    off = lower | size['staggerU'] << 16 | size['staggerStrideShift'] << 24 | size['staggerUMapping'] << 29
    group = size['workGroupMappingXCCGroup']
    group = 304 if group == -1 else group
    mapping = group << 22 | size['workGroupMappingXCC'] << 16 | size['workGroupMapping']
    repeats = max(4, min(128, ceil(2**36 / (2 * rows * cols * depth))))
    uid = recipe['uid']
    command = [rows, cols, depth, 'T', recipe['index'], numeric(uid), recipe['symbol_sha256'],
               groups, off, repeats, kernel['threads'], mapping]
    effective = effective_su(size['staggerU'], size['staggerStrideShift'], depth, size['depthU'],
                             1, size['PrefetchGlobalRead'])
    starts = min(max(1, effective), tiles_along(size['staggerUMapping'], tiles_m, tiles_n, 1))
    cell = dict(arch='gfx942', dtype='f16', dtypeB='f16', transA='T', transB='N', M=rows, N=cols,
                K=depth, batch=batch, DU=size['depthU'], MT0=height, MT1=width, GSU=1, layoutA='natural')
    return dict(id='d-' + sha((uid + ':' + problem).encode())[:16], uid=uid, index=recipe['index'],
                arch='gfx942', problem=problem, macro=macro, symbol=recipe['symbol_sha256'], cell=cell,
                base='', edit='add_node(USO,mode=1)', starts=starts,
                text=kernel['abi']['text_sha256'], launch=command, l2_label=(rows + cols) * depth * 2 <= 32 << 20)


if __name__ == '__main__':
    problem_map, registry, receipt = release()
    counts = Counter(gate(shape, registry[index]) for shape, index in problem_map.items())
    print(receipt['texts'], receipt['symbols'], counts)

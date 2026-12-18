#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.inventory x3f [--only Single] [--jobs 2]."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from codex_review_library import unbundle
from cover11 import inventory as typed
from graph_origami.backend import cache_hint
from graph_origami.evidence import require, sha
from perfwave9 import inventory as library, panel
from xcov11 import census, releases


CACHE = census.DATA / 'index'
TOKEN = typed.TOKEN
SOURCE = typed.SOURCE
DEPTH = {'f32': 4, 'f16': 16, 'bf16': 16, 'fp8': 32}


def types(problem, extension):
    left, right, dest = (TOKEN[problem[side + 'Type']] for side in 'abd')
    require(left == right and problem['cType'] == problem['dType'] and problem['stridedBatched']
            and not (problem['groupedGemm'] or problem['useGradient'] or problem['useE']
                     or problem['useScaleCD'] or problem.get('sparse') or problem.get('outputAmaxD'))
            and problem['computeType'] == 'Float' and problem['f32XdlMathOp'] == 'Float'
            and problem['computeInputTypeA'] == problem['computeInputTypeB'] == problem['aType'],
            'unexpected operand, metadata or accumulator')
    full = problem['useBias'] == 1
    require((full and problem['useScaleAlphaVec'] and problem['activationType'] == 'Hipblaslt_all'
             and problem['biasSrcWhiteList'] == [3]) or (not problem['useBias'] and not problem['useScaleAlphaVec']
             and problem['activationType'] == 'None'), 'unbound epilogue')
    swizzles = [side for side in 'AB' if problem['swizzleTensor' + side]]
    if extension == 'x3f':
        require(left == dest == 'f32' and full and not swizzles and not problem['useScaleAB']
                and not problem['highPrecisionAccumulate'], 'not native FP32')
    else:
        require(extension == 'x3s' and len(swizzles) == 1 and problem['transA'] and not problem['transB']
                and problem['highPrecisionAccumulate'] and left in ('fp8', 'bf16', 'f16')
                and dest in ('bf16', 'f16', 'f32') and ((left == 'fp8' and problem['useScaleAB'] in ('Scalar', 'Vector'))
                or (left != 'fp8' and not problem['useScaleAB'])), 'not single-side TN swizzle')
    return left, right, dest


def text_index(path):
    with TemporaryDirectory() as directory:
        bodies = unbundle(path, 942, Path(directory))
    return {symbol: (sha(text), sha(text.rstrip(b'\0'))) for symbol, text in bodies.items()}


def dense_grid(raw):
    """The GridBased matcher projects M,N,batch,K; bind optional LDD,LDC,LDA,LDB before projection."""
    header, exact = raw.split(b'\nExactLogic:\n', 1)
    require(header.endswith(b'IndexOrder: [2, 3, 0, 1]'), 'wrong TN grid projection')

    def project(match):
        rows, cols, batch, depth, *strides = map(int, match[1].split(b','))
        require(strides == [rows, rows, depth, depth], 'non-dense TN GridBased key')
        return f'- - [{rows}, {cols}, {batch}, {depth}]'.encode()

    if exact.split(b'\n', 1)[0].count(b',') == 3:
        return raw
    return header + b'\nExactLogic:\n' + re.sub(rb'^- - \[([0-9, ]+)\]', project, exact, flags=re.M)


def index_table(job):
    """Reuse the frozen YAML, UID, ELF and ExactLogic crosswalk. Add link-extent-independent text IDs."""
    name, folder, prefix = job
    extension = releases.extension(name)
    entry_by_layout = releases.source_groups(extension)[name]
    expected = library.object_table
    encode = typed.local_kernel
    formats = {}

    def keys(raw, records, table):
        return library.exact_keys(dense_grid(raw) if extension == 'x3s' else raw, records, table)

    def images(path, arch):
        result = expected(path, arch)
        texts = text_index(path)
        require(result.keys() == texts.keys(), 'ELF symbols changed')
        for symbol, image in result.items():
            padded, code = texts[symbol]
            require(image['body'] == padded, 'ELF extent changed')
            image.update(code=code)
        return result

    def recipe(record):
        result = encode(record)
        problem = record['problemType']
        layout = result['transA'] + result['transB']
        if layout not in formats:
            source = entry_by_layout[layout]['problem']
            require(all(bool(source['SwizzleTensor' + side]) == result['swizzle' + side] for side in 'AB')
                    and problem['useBias'] == source['UseBias'] and problem['useScaleAB'] == source['UseScaleAB']
                    and not source['Sparse'], 'source/serialized fields differ')
            formats[layout] = dict(bias=problem['useBias'], activation=problem['activationType'],
                                   bias_types=problem['biasDataTypeWhiteList'])
        return dict(result, epilogue=formats[layout])

    source = SimpleNamespace(extension=releases.extension, groups=releases.source_groups)
    with (patch.multiple(typed, releases=source, types=types, CACHE=CACHE, schedule=schedule, local_kernel=recipe,
                         exact_keys=keys),
          patch.object(library, 'object_table', images)):
        return typed.index_table(job)


def tables(names):
    return library.tables({name: releases.folder(name) for name in names})


def load(job):
    return library.load(job, cache_root=CACHE)


def schedule(item, blocked):
    recipe, internal, abi = item['recipe'], item['internal'], item['abi']
    if blocked and (str(panel.uid_number(recipe['uid'])) in blocked['uid']
                    or recipe['symbol_sha256'] in blocked['symbol'] or abi['body'] in blocked['body']
                    or abi['code'] in blocked.get('code', ())):
        return 'exposed'
    if not item['static']:
        return 'not_static'
    size = recipe['size']
    mode, split = size['globalAccumulation'], size['globalSplitU']
    if mode not in (2, 3) or split not in (-1, 1) or item['limits'] != [[32, split]]:
        return 'split_schedule'
    if (size['workspaceSizePerElemC'] != 4 or size['CUOccupancy'] <= 0 or not size['BufferLoad']
            or not size['BufferStore'] or size['adaptiveGemm'] or item['adaptive_nt']
            or size['staggerUMapping'] not in (0, 1) or size['workGroupMappingXCCGroup'] != -1
            or size['workGroupMappingXCC'] not in (1, 2, 4, 8) or not 0 < size['workGroupMapping'] <= 32767):
        return 'unsupported_schedule'
    if (internal['version'] != 3 or internal['useSFC'] or
            not all(internal[key] for key in ('gsu', 'wgm', 'staggerU', 'useUniversalArgs'))):
        return 'control_word'
    if item['threads'] not in (128, 256) or size['matrixInstruction'] != [16, 16, DEPTH[item['dtype']], 1]:
        return 'matrix_or_workgroup'
    if any(cache_hint(size, side) for side in 'AB'):
        return 'outside_zero_hint_contract'
    if mode == 3 and item['mbsk'] != 0:
        return 'other_mbsk_schedule'
    if (recipe['types']['mi'] != recipe['types']['a'] or item['dtype'] != item['dtypeB']
            or (recipe['swizzleA'] + recipe['swizzleB']) != int(item['dtype'] != 'f32')):
        return 'unbound_math_or_swizzle'
    epilogue = recipe['epilogue']
    if epilogue['bias'] and recipe['types']['d'] not in epilogue['bias_types']:
        return 'bias_type'
    expected = 136 + 36 * epilogue['bias'] + 20 * (mode == 3) + 16 * bool(item['scale_ab'])
    if abi['packed'] != expected:
        return 'packet_length'
    return None


def candidate(shape, kernel, blocked):
    if shape[2] != 1:
        return 'outside_X3_batch', None
    recipe = kernel['recipe']
    if recipe['swizzleA'] or recipe['swizzleB']:
        extent = shape[0] if recipe['swizzleA'] else shape[1]
        if extent % 16 or shape[3] % (2 * DEPTH[kernel['dtype']]):
            return 'swizzle_padding', None
    reason, row = typed.candidate(shape, kernel, blocked)
    if row is not None:
        row.update(code=kernel['abi']['code'], swizzle='A' if recipe['swizzleA'] else 'B' if recipe['swizzleB'] else '',
                   bias=recipe['epilogue']['bias'])
    return reason, row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extension', choices=['x3f', 'x3s'])
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--jobs', type=int, default=2)
    args = parser.parse_args()
    groups = releases.source_groups(args.extension)
    names = args.only or sorted(groups)
    require(set(names) <= groups.keys(), 'unknown release')
    totals = Counter()
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for name, layout, counts, symbols, keys in pool.map(index_table, tables(names)):
            print(name, layout, counts, symbols, keys, flush=True)
            totals.update(counts)
    print('entries', sum(totals.values()), totals)


if __name__ == '__main__':
    main()

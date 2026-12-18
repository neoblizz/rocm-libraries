#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.inventory [--f32] [--jobs 3]"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from math import prod
from pathlib import Path
import re

import msgpack

from codex_review_library import read
from detaxis.registry import library
from graph_origami.evidence import ROOT, encode, require, sha, unique
from graph_origami.panel import local_kernel, uid_string
from split8.screen import FAMILY, ROOTS, exact_keys
from steer8.wave2_sample import LIBS, TYPES
from usotail.registry import object_table


DATA = Path.home() / 'pt-data/codex-perfwave9'
CACHE = DATA / 'index'
OUT = ROOT / 'graph/perfwave9'
RELEASES = {**LIBS, 'GridF32': DATA / 'f32/Tensile/library/gfx942'}
HISTORY = {'Equality': library('Equality'), 'GridBF': ROOTS['GridBF']}
DTYPES = {**TYPES, ('Float', 'Float'): ('f32', 'f32', 'S_MX_B')}


def tables(releases):
    for release, folder in releases.items():
        mapping = read(folder / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib')
        for prefix in mapping.values():
            yield release, folder, prefix


def matching(release):
    return 'Equality' if release in ('Equality', 'EqBias') else 'GridBased'


def dense_equality(source, trans_a, trans_b):
    def check(match):
        dimensions = list(map(int, match[1].split(b',')))
        if len(dimensions) == 4:
            return match[0]
        rows, cols, batch, depth, *strides = dimensions
        require(strides == [depth if trans_a else rows, cols if trans_b else depth, rows, rows],
                'non-dense Equality key')
        return f'- - [{rows}, {cols}, {batch}, {depth}]'.encode()

    return re.sub(rb'^- - \[([0-9, ]+)\]', check, source, flags=re.M)


def index_table(job, *, cache_root=CACHE):
    release, folder, prefix = job
    table_file = folder / (prefix + '.dat.zlib')
    image_file = folder / (prefix + '.co')
    table = read(table_file)
    inverse = read(folder / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    matcher, = table['library']['rows']
    method = matching(release)
    require(matcher['predicate']['type'] == method + 'Matching', 'matching table')
    records = unique((item['index'], item) for item in table['solutions'])
    first = next(iter(records.values()))['problemType']
    dtype, dest, token = DTYPES[first['aType'], first['dType']]
    left = 'Alik' if first['transA'] else 'Ailk'
    right = 'Bjlk' if first['transB'] else 'Bljk'
    suffix = '' if release == 'Equality' else 'Bias_HAS_SAV_'
    datatype = token if dtype == 'f32' else token + '_BH'
    if release == 'EqBias' and token == 'BBS' and first['transA'] and not first['transB']:
        suffix = 'BiasSB_HAS_SAV_'
    filename = f'aquavanjaram_Cijk_{left}_{right}_{datatype}_{suffix}UserArgs.yaml'
    source = (FAMILY / method / filename).read_bytes()
    keys = dense_equality(source, first['transA'], first['transB']) if release == 'EqBias' else source
    states, picks = exact_keys(keys, records, matcher['library']['table'])
    bodies = object_table(image_file, 'gfx942')
    require({entry['kernelName'] for entry in records.values()} == bodies.keys(), 'ELF crosswalk')
    kernels = {}
    for index, item in records.items():
        number = item['solutionUid']
        size = item['sizeMapping']
        name = item['kernelName']
        logic = item['libraryLogicIndex']
        state = states[logic]
        require(inverse[number] == index and uid_string(number) == state['SolutionUID']
                and size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1]
                and size['depthU'] == state['DepthU'] and size['globalSplitU'] == state['GlobalSplitU']
                and size['workGroupMapping'] == state['WorkGroupMapping'], 'logic identity')
        static = size['tileProcessingStrategy'] == 'None' and size['workAssignment'] == 'StaticGrid'
        recipe = dict(local_kernel(item), arch='gfx942') if static else dict(
            uid=uid_string(number), index=index, symbol_sha256=sha(name.encode()))
        macro = '|'.join(map(str, ['gfx942', dtype, *size['macroTile'][:2], size['depthU']]))
        kernels[index] = dict(recipe=recipe, abi=bodies[name], release=release, filename=filename, table=prefix,
                              dtype=dtype, out=dest, logic_index=logic, macro=macro, threads=prod(size['workGroup']),
                              internal=item['internalArgsSupport'], static=static, mapping_sha256=sha(encode(size)),
                              adaptive_nt=size['adaptiveGemmNTAB'], sync_per_wg=size['synchronizerSizePerWG'])
    header = dict(file=filename, source=sha(source), table=sha(table_file.read_bytes()),
                  image=sha(image_file.read_bytes()), kernels=len(kernels), bodies=len(bodies), keys=len(picks))
    cache = cache_root / release
    cache.mkdir(parents=True, exist_ok=True)
    (cache / (prefix + '.mpk')).write_bytes(msgpack.packb((header, kernels, list(picks.items()))))
    return release, filename, len(picks), len(kernels), len(bodies)


def load(job, *, cache_root=CACHE):
    release, folder, prefix = job
    raw = (cache_root / release / (prefix + '.mpk')).read_bytes()
    header, kernels, choices = msgpack.unpackb(raw, strict_map_key=False)
    method = matching(release)
    require(header['table'] == sha((folder / (prefix + '.dat.zlib')).read_bytes())
            and header['image'] == sha((folder / (prefix + '.co')).read_bytes())
            and header['source'] == sha((FAMILY / method / header['file']).read_bytes())
            and len(kernels) == header['kernels'] and len(choices) == header['keys'], 'changed source or build')
    return header, kernels, choices


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--f32', action='store_true')
    parser.add_argument('--jobs', type=int, default=3)
    args = parser.parse_args()
    inputs = {'GridF32': RELEASES['GridF32']} if args.f32 else {**LIBS, **HISTORY}
    with ProcessPoolExecutor(max_workers=args.jobs) as executor:
        for result in executor.map(index_table, tables(inputs)):
            print(*result, flush=True)

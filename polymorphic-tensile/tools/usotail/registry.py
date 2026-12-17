#!/usr/bin/env python3
"""Usage: PYTHONPATH=polymorphic-tensile/tools python3 -B -m usotail.registry gfx942|gfx1201 [--audit]."""

import argparse
from collections import Counter, defaultdict
from math import ceil, prod
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import yaml

from codex_mech_local import LIB, LIBRARIES, SOLUTION
from codex_review_kstart6 import expanded, exclusions
from codex_review_library import LLVM, read, unbundle
from graph_core import effective_su, tiles_along
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, unique, verified
from graph_origami.fresh import equality, numeric
from graph_origami.panel import LOGIC, local_kernel, uid_string


BASE = 'd611b122582978d5cc43b7bc5c80854277527d26'
DATA = Path.home() / 'pt-data/codex-usotail'
RESULTS = ROOT / 'graph/origami/usotail'
EDITS = ROOT / 'graph/edits'
PRIMARY, LOCAL = 'gfx942', 'gfx1201'
LIBRARY = {PRIMARY: DATA / 'device/Tensile/library/gfx942', LOCAL: LIB}
FILES = {PRIMARY: 'aquavanjaram/gfx942/GridBased/aquavanjaram_Cijk_Alik_Bjlk_HHS_BH_Bias_HAS_SAV_UserArgs.yaml',
         LOCAL: 'gfx1201/GridBased/gfx1201_Cijk_Alik_Bljk_HHS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml'}
PREFIX = {PRIMARY: 'TensileLibrary_HH_HH_HA_Bias_SAV_UA_Type_HH_HPA_Contraction_l_Alik_Bjlk_Cijk_Dijk_gfx942',
          LOCAL: SOLUTION}
FIELDS = ('id', 'arch', 'uid', 'index', 'symbol', 'body', 'macro', 'problem')


def ledger(audit=False):
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    prior = DATA.parent / 'codex-kstart'
    expanded_keys = parse((prior / 'keys.json').read_bytes())
    blocked = exclusions(expanded_keys)
    if audit:
        result, _ = expanded(prior / 'inputs', LIB, DATA.parent / 'codex-demand/panel')
        require(encode(result) == encode(expanded_keys), 'old release aliases changed')
    evidence = dict(expanded_sha256=sha(encode(expanded_keys)))

    def pinned(name):
        raw = verified('graph/' + name + '.json', BASE)
        evidence[name] = sha(raw)
        return parse(raw)

    for tier in pinned('steer5/exposure-ledger')['keys'].values():
        for field, values in tier.items():
            blocked[field].update(values)

    def block(arch, body, macro, aliases):
        require(aliases, 'missing release aliases')
        blocked['body'].add(body)
        blocked['macro'].add(macro)
        for alias in aliases:
            blocked['uid'].add(str(numeric(alias['uid'])))
            blocked['symbol'].add(alias['symbol'])
            if arch == LOCAL:
                blocked['index'].add(f"{arch}|{alias['index']}")

    for label, count in [('probe', 8), ('panel', 19)]:
        plan = pinned('origami/kstart/' + label)
        require(len(plan['rows']) == count, 'incomplete K frame')
        for row in plan['rows']:
            kernel = plan['kernels'][row['uid']]
            require(kernel['abi']['text_sha256'] == row['body'], 'wrong K body')
            block(PRIMARY, row['body'], row['macro'], kernel['aliases'])
            blocked['problem'].add(row['problem'])
    for arch, panel in pinned('splitx/aliases')['panels'].items():
        for body, group in panel['groups'].items():
            block(arch, body, group['macro'], group['aliases'])
    return blocked, evidence


def object_table(path, arch):
    with TemporaryDirectory() as directory:
        work = Path(directory)
        bodies = unbundle(path, int(arch[3:]), work)
        metadata = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', work / 'bundle.hsaco'], text=True)
    images = {}
    for section in metadata.split('AMDGPU Metadata:\n')[1:]:
        document = yaml.load(section.lstrip().split('\n...')[0], Loader=yaml.CSafeLoader)
        for kernel in document['amdhsa.kernels']:
            name = kernel['.name']
            require(name in bodies and name not in images, 'repeated or unknown ELF symbol')
            args = kernel['.args']
            images[name] = dict(body=sha(bodies[name]), packed=args[-1]['.offset'] + args[-1]['.size'],
                                segment=kernel['.kernarg_segment_size'], args_sha256=sha(encode(args)))
    require(images.keys() == bodies.keys(), 'missing ELF metadata')
    return images


def release(arch):
    directory, prefix = LIBRARY[arch], PREFIX[arch]
    raw = verified(LOGIC / FILES[arch], BASE)
    problem, states, exact = equality(raw)
    logic = unique((tuple(shape), entry[0]) for shape, entry in exact)
    files = [prefix + '.co', prefix + '.dat.zlib', f'TensileLiteLibrary_lazy_{arch}_Mapping.dat.zlib',
             f'TensileLiteLibrary_lazy_{arch}_UidMapping.dat.zlib', f'TensileLibrary_lazy_{arch}.dat.zlib',
             f'Kernels.so-000-{arch}.hsaco']
    images = {name: sha((directory / name).read_bytes()) for name in files}
    table, mapping, inverse = (read(directory / name) for name in files[1:4])
    matcher, = table['library']['rows']
    choices = unique((tuple(item['key']), item['index']) for item in matcher['library']['table'])
    require(matcher['predicate']['type'] == 'GridBasedMatching' and logic.keys() == choices.keys()
            and len(choices) == (285772 if arch == PRIMARY else 9699)
            and problem['DataType'] == problem['DestDataType'] == 4, 'wrong GridBased table')
    records = unique((item['index'], item) for item in table['solutions'])
    symbols = object_table(directory / files[0], arch)
    require(len(records) == len(states) and {row['kernelName'] for row in records.values()} == symbols.keys()
            and {row['libraryLogicIndex'] for row in records.values()} == states.keys(), 'unbound solution')
    for shape, index in choices.items():
        require(len(shape) == 4 and type(index) is int and records[index]['libraryLogicIndex'] == logic[shape],
                'incorrect ExactLogic pick')
    families, kernels = defaultdict(list), {}
    for index, item in sorted(records.items()):
        recipe = dict(local_kernel(item), arch=arch)
        size, solution = item['sizeMapping'], states[item['libraryLogicIndex']]
        require(type(index) is int and inverse[item['solutionUid']] == index
                and recipe['uid'] == uid_string(item['solutionUid']) == solution['SolutionUID']
                and mapping[max(start for start in mapping if start <= index)] == prefix
                and size['macroTile'] == [solution['MacroTile0'], solution['MacroTile1'], 1]
                and size['depthU'] == solution['DepthU'] and size['globalSplitU'] == solution['GlobalSplitU']
                and size['staggerU'] == solution['StaggerU'] and size['staggerUMapping'] == solution['StaggerUMapping']
                and size['workGroupMapping'] == solution['WorkGroupMapping'], 'unbound serialized mapping')
        require(recipe['transA'] == 'T' and recipe['transB'] == ('T' if arch == PRIMARY else 'N')
                and set(recipe['types'].values()) == {'Half'} and not recipe['swizzleA'] and not recipe['swizzleB']
                and item['problemType']['useBias'] == 1 and prod(size['workGroup']) == size['waveNum'] * size['WavefrontSize'],
                'unsupported FP16 variant')
        abi = symbols[item['kernelName']]
        macro = '|'.join(map(str, (arch, 'f16', *size['macroTile'][:2], size['depthU'])))
        kernels[index] = dict(recipe=recipe, abi=abi, logic_index=item['libraryLogicIndex'], macro=macro,
                              threads=prod(size['workGroup']), internal=item['internalArgsSupport'],
                              adaptive_nt=size['adaptiveGemmNTAB'], mapping_sha256=sha(encode(size)))
        families[abi['body']].append(dict(uid=recipe['uid'], symbol=recipe['symbol_sha256'], index=index, macro=macro))
    for kernel in kernels.values():
        kernel['aliases'] = families[kernel['abi']['body']]
    libraries = parse(verified('graph/splitx/plan.json', BASE))['panels'][arch]['libraries']
    require(arch != LOCAL or libraries == LIBRARIES, 'local build')
    return choices, kernels, dict(logic=FILES[arch], logic_sha256=sha(raw), revision=BASE, images=images,
                                  libraries=libraries, total_keys=len(choices), solutions=len(kernels),
                                  symbols=len(symbols), bodies=len(families), kernels_sha256=sha(encode(kernels)))


def expand_release(blocked, arch, kernels):
    matched = []
    for index, kernel in kernels.items():
        recipe = kernel['recipe']
        if (kernel['abi']['body'] in blocked['body'] or recipe['symbol_sha256'] in blocked['symbol']
                or str(numeric(recipe['uid'])) in blocked['uid'] or f'{arch}|{index}' in blocked['index']):
            matched.append(index)
            blocked['body'].add(kernel['abi']['body'])
            for alias in kernel['aliases']:
                blocked['uid'].add(str(numeric(alias['uid'])))
                blocked['symbol'].add(alias['symbol'])
                blocked['macro'].add(alias['macro'])
    return matched


def candidate(shape, kernel, blocked):
    rows, cols, batch, depth = shape
    recipe, abi = kernel['recipe'], kernel['abi']
    arch, size, uid = recipe['arch'], recipe['size'], recipe['uid']
    height, width, _ = size['macroTile']
    step = size['depthU']
    vertical, horizontal = ceil(rows / height), ceil(cols / width)
    groups = vertical * horizontal
    if depth != 2048 or batch != 1 or min(rows, cols) < 2 or max(rows, cols) > 16384 or rows * cols > 2**24:
        return 'outside_frame'
    problem = f'{arch}|{rows}|{cols}|{depth}|1'
    if problem in blocked['problem'] or kernel['macro'] in blocked['macro'] or abi['body'] in blocked['body']:
        return 'exposed'
    if size['globalSplitU'] != 1 and (arch != PRIMARY or size['globalSplitU'] != -1 or groups <= 152):
        return 'not_single_partition'
    support = kernel['internal']
    if (size['LocalSplitU'] != 1 or step not in (32, 64, 128) or not size['BufferLoad'] or size['CUOccupancy'] <= 0
            or kernel['threads'] not in (64, 128, 256) or kernel['adaptive_nt'] or size['adaptiveGemm']
            or support['version'] != 3 or support['useSFC'] or not support['useUniversalArgs']
            or not all(support[field] for field in ('gsu', 'staggerU', 'wgm'))):
        return 'unsupported'
    available = effective_su(size['staggerU'], size['staggerStrideShift'], depth, step, 1, size['PrefetchGlobalRead'])
    starts = min(available, tiles_along(size['staggerUMapping'], vertical, horizontal, 1))
    if starts < 2:
        return 'inactive'
    label = sha(f'usotail|{uid}|{problem}'.encode())[:16]
    cell = dict(arch=arch, M=rows, N=cols, K=depth, batch=batch, dtype='f16', dtypeB='f16',
                transA='T', transB=recipe['transB'], MT0=height, MT1=width, DU=step, GSU=1, layoutA='natural')
    return dict(id='u-' + label, uid=uid, index=recipe['index'], arch=arch, symbol=recipe['symbol_sha256'],
                body=abi['body'], macro=kernel['macro'], problem=problem, cell=cell, starts=starts,
                grid=groups, effective=available, logic_index=kernel['logic_index'], edit='add_node(USO,mode=1)', base='')


def pool(arch, audit=False):
    blocked, screen = ledger(audit)
    choices, kernels, manifest = release(arch)
    matched = expand_release(blocked, arch, kernels)
    rows, excluded = [], Counter()
    for shape, index in choices.items():
        result = candidate(shape, kernels[index], blocked)
        if isinstance(result, str):
            excluded[result] += 1
        else:
            rows.append(result)
    screen.update(exclusions=dict(excluded), eligible=len(rows), hits=matched,
                  exclusion_sha256=sha(encode({field: sorted(keys) for field, keys in blocked.items()})))
    return sorted(rows, key=lambda row: row['id']), kernels, manifest, screen


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=[PRIMARY, LOCAL])
    parser.add_argument('--audit', action='store_true')
    arguments = parser.parse_args()
    rows, kernels, manifest, screen = pool(arguments.arch, arguments.audit)
    print(arguments.arch, screen['exclusions'], 'eligible', len(rows), 'exposed indices', len(screen['hits']))
    for step in (32, 64, 128):
        group = [row for row in rows if row['cell']['DU'] == step]
        print(step, {key: len({row[key] for row in group}) for key in ('id', 'uid', 'body', 'macro')},
              Counter(kernels[row['index']]['abi']['packed'] for row in group))

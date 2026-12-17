#!/usr/bin/env python3
"""Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m detaxis.registry."""

from collections import Counter, defaultdict
from math import ceil, prod
from pathlib import Path
import struct
import subprocess

from codex_review_library import read
from detaxis.packet import uid_number
from graph_core import effective_su
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, unique, verified
from graph_origami.fresh import equality
from graph_origami.panel import LOGIC, local_kernel
from usotail.registry import object_table


BASE = '6cec8bbf141795f115aba95fe9242cb18c6d28be'
HOST = '5ecc792883c8a818715620243f2b4195dc23917e'
LIBRARIES = {'library/libhipblaslt.so': '1d7e95282c5f766d8d5491594f7683902d4d73bb428496ef4730de174a16e78b',
             'tensilelite/libtensilelite-host.so': '8ce886660e7b4cb59f33392a1fde9107cbcb6fbd785c6ade2157d0afd0925d99'}
STEER = '5f05f6ef22d8e6be36711ee3fc9f20464d185fd8'
LEDGER = '55a3897b33e23a0090f60c2a351c6f4a2b7511f9017acfda289c617033d38e3b'
PEER = '2bbbbea84ce359f57d831f64254f578f62aaed0a'
DATA = Path.home() / 'pt-data/codex-detaxis'
OUT = ROOT / 'graph/detaxis'
KINDS = ('Equality', 'GridBased')
LAYOUTS = ('TT', 'NN', 'NT', 'TN')


def blob(pin, path):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{path}'], cwd=ROOT)


def ledger():
    git('merge-base', '--is-ancestor', STEER, 'origin/pt/graph-steer-7')
    raw = blob(STEER, 'graph/steer7/exposure-ledger.json')
    require(sha(raw) == LEDGER, 'wrong ledger')
    keys = parse(raw)['keys']
    blocked = {field: set(keys['hard'][field]) | set(keys['soft'][field]) for field in keys['hard']}
    blocked['macro'] = {key.replace('|HHS|', '|f16|').replace('|BBS|', '|bf16|') for key in blocked['macro']}
    git('merge-base', '--is-ancestor', PEER, 'origin/pt/codex-underfill')
    peer = parse(blob(PEER, 'graph/underfill/plan.json'))
    for row in peer['rows']:
        blocked['problem'].update([row['source'], row['problem']])
        kernel = peer['panels'][row['arch']]['kernels'][row['uid']]
        for item in [row, *kernel['aliases']]:
            blocked['uid'].add(str(uid_number(item['uid'])))
            blocked['index'].add(f"{row['arch']}|{item['index']}")
            for field in ('body', 'macro', 'symbol'):
                blocked[field].add(item[field])
    for name in ('probe', 'panel'):
        prior = parse(verified(f'graph/origami/usotail/{name}.json', BASE))
        for row in prior['rows']:
            blocked['index'].add(f"gfx942|{row['index']}")
    return blocked


def library(kind):
    require(kind in KINDS, 'unknown release')
    return DATA / 'device' / kind / 'Tensile/library/gfx942'


def inventory(kind):
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    directory = library(kind)
    files = {path.name: sha(path.read_bytes()) for path in sorted(directory.iterdir())}
    prefixes, inverse = (read(directory / f'TensileLiteLibrary_lazy_gfx942_{name}Mapping.dat.zlib')
                         for name in ('', 'Uid'))
    require(len(prefixes) == (7 if kind == 'Equality' else 4) and len(files) == 4 + 2 * len(prefixes),
            'incomplete release')
    manifest, kernels, choices = {}, {}, []
    for prefix in prefixes.values():
        table = read(directory / (prefix + '.dat.zlib'))
        matcher, = table['library']['rows']
        require(matcher['predicate']['type'] == kind + 'Matching', 'selector changed')
        records = unique((entry['index'], entry) for entry in table['solutions'])
        head = next(iter(records.values()))['problemType']
        left, right = ('Alik' if head['transA'] else 'Ailk'), ('Bjlk' if head['transB'] else 'Bljk')
        dtype, token = {'Half': ('f16', 'HHS'), 'BFloat16': ('bf16', 'BBS')}[head['aType']]
        suffix = 'Bias_HAS_SAV_' if kind == 'GridBased' else ''
        source = f'aquavanjaram/gfx942/{kind}/aquavanjaram_Cijk_{left}_{right}_{token}_BH_{suffix}UserArgs.yaml'
        raw = verified(LOGIC / source, BASE)
        _, states, exact = equality(raw)
        logic = unique((tuple(shape), pair[0]) for shape, pair in exact)
        picks = unique((tuple(item['key']), item['index']) for item in matcher['library']['table'])
        require(picks.keys() == logic.keys() and all(type(index) is int and len(shape) == 4
                and records[index]['libraryLogicIndex'] == logic[shape] for shape, index in picks.items()),
                'ExactLogic disagrees with release')
        images = object_table(directory / (prefix + '.co'), 'gfx942')
        require(len(states) == len(records) and {entry['kernelName'] for entry in records.values()} == images.keys()
                and {entry['libraryLogicIndex'] for entry in records.values()} == states.keys(), 'missing solution')
        manifest[prefix] = dict(logic=source, sha256=sha(raw), keys=len(picks), solutions=len(records), symbols=len(images))
        for index, entry in records.items():
            recipe = dict(local_kernel(entry), arch='gfx942')
            size = entry['sizeMapping']
            original = states[entry['libraryLogicIndex']]
            require(index not in kernels and inverse[entry['solutionUid']] == index
                    and prefixes[max(start for start in prefixes if start <= index)] == prefix
                    and entry['solutionUid'] == uid_number(recipe['uid']) and original['SolutionUID'] == recipe['uid']
                    and size['macroTile'] == [original['MacroTile0'], original['MacroTile1'], 1]
                    and size['depthU'] == original['DepthU'] and size['globalSplitU'] == original['GlobalSplitU']
                    and size['staggerU'] == original['StaggerU']
                    and size['staggerUMapping'] == (original['StaggerUMapping'] if original['StaggerU'] else 0)
                    and size['workGroupMapping'] == original['WorkGroupMapping'], 'unbound solution')
            require(set(recipe['types'].values()) == {head['aType']} and not recipe['swizzleA'] and not recipe['swizzleB']
                    and all(entry['problemType'][field] == head[field] for field in ('transA', 'transB'))
                    and entry['problemType']['useBias'] == int(kind == 'GridBased'), 'variant changed')
            macro = '|'.join(map(str, ('gfx942', dtype, *size['macroTile'][:2], size['depthU'])))
            kernels[index] = dict(recipe=recipe, abi=images[entry['kernelName']], release=kind, dtype=dtype,
                                  logic_index=entry['libraryLogicIndex'], macro=macro, threads=prod(size['workGroup']),
                                  internal=entry['internalArgsSupport'], adaptive_nt=size['adaptiveGemmNTAB'],
                                  mapping_sha256=sha(encode(size)))
        choices.extend(picks.items())
    require(len(kernels) == len(inverse), 'incomplete inverse UID mapping')
    return kernels, choices, dict(images=files, tables=manifest, solutions=len(kernels), keys=len(choices),
                                  kernels_sha256=sha(encode(kernels)), revision=BASE)


def expand(kernels, blocked):
    families = defaultdict(list)
    for kernel in kernels:
        recipe = kernel['recipe']
        families[kernel['abi']['body']].append(dict(uid=recipe['uid'], symbol=recipe['symbol_sha256'],
                                                    index=recipe['index'], release=kernel['release'], macro=kernel['macro']))
    while True:
        count = sum(map(len, blocked.values()))
        for body, aliases in families.items():
            if body in blocked['body'] or any(str(uid_number(item['uid'])) in blocked['uid'] or
                                             item['symbol'] in blocked['symbol'] for item in aliases):
                blocked['body'].add(body)
                for item in aliases:
                    blocked['uid'].add(str(uid_number(item['uid'])))
                    blocked['symbol'].add(item['symbol'])
                    blocked['macro'].add(item['macro'])
        if count == sum(map(len, blocked.values())):
            break
    for kernel in kernels:
        kernel['aliases'] = families[kernel['abi']['body']]


def candidate(shape, kernel, blocked):
    rows, cols, batch, depth = shape
    recipe, abi = kernel['recipe'], kernel['abi']
    size = recipe['size']
    if kernel['release'] == 'Equality' and kernel['dtype'] == 'f16' and recipe['transA'] == recipe['transB'] == 'N':
        return 'underfill_family'
    height, width, _ = size['macroTile']
    tiles_m, tiles_n = ceil(rows / height), ceil(cols / width)
    grid = tiles_m * tiles_n
    if batch != 1 or min(tiles_m, tiles_n) <= 1 or not 0 < depth <= 16384 or max(rows, cols) > 16384 \
            or rows * cols > 2**24 or (rows + cols) * depth > 2**27:
        return 'shape'
    dtype = kernel['dtype']
    if (struct.unpack('<e', struct.pack('<e', depth / 1024))[0] != depth / 1024 if dtype == 'f16'
            else struct.pack('<f', depth / 1024)[:2] != bytes(2)):
        return 'inexact_control'
    if size['globalSplitU'] != 1 and not (size['globalSplitU'] == -1 and grid > 152):
        return 'split'
    support = kernel['internal']
    if (size['LocalSplitU'] != 1 or not size['BufferLoad'] or size['CUOccupancy'] <= 0 or size['adaptiveGemm']
            or kernel['adaptive_nt'] or kernel['threads'] not in (64, 128, 256) or size['staggerUMapping'] not in (0, 1)
            or not (0 < size['workGroupMapping'] <= 65535 and 0 < size['workGroupMappingXCC'] < 64)
            or size['workGroupMappingXCCGroup'] not in (-1, 0, 304) or support['version'] != 3
            or support['useSFC'] or not all(support[key] for key in ('gsu', 'wgm', 'staggerU', 'useUniversalArgs'))):
        return 'abi_or_schedule'
    problem = f'gfx942|{rows}|{cols}|{depth}|1'
    if abi['body'] in blocked['body'] or kernel['macro'] in blocked['macro'] or problem in blocked['problem']:
        return 'exposed'
    if f"gfx942|{recipe['index']}" in blocked['index']:
        return 'peer_index'
    effective = effective_su(size['staggerU'], size['staggerStrideShift'], depth, size['depthU'], 1,
                             size['PrefetchGlobalRead'])
    starts = min(max(1, effective), (tiles_m, tiles_n)[size['staggerUMapping']])
    driver = 'MN'[size['staggerUMapping']] if starts > 1 else 'single'
    layout = recipe['transA'] + recipe['transB']
    cell = dict(M=rows, N=cols, K=depth, batch=batch, GSU=1, arch='gfx942', MT0=height, MT1=width,
                DU=size['depthU'], transA=layout[0], transB=layout[1], dtype=dtype, dtypeB=dtype, layoutA='natural')
    label = 'd7-' + sha(encode([recipe['uid'], problem, kernel['release']]))[:16]
    return dict(id=label, arch='gfx942', uid=recipe['uid'], index=recipe['index'], release=kernel['release'],
                symbol=recipe['symbol_sha256'], body=abi['body'], problem=problem, macro=kernel['macro'],
                grid=grid, starts=starts, effective=effective, driver=driver, layout=layout, cell=cell)


def pool():
    blocked = ledger()
    kernels, releases, tables = {}, {}, {}
    for kind in KINDS:
        entries, tables[kind], releases[kind] = inventory(kind)
        kernels.update({(kind, index): kernel for index, kernel in entries.items()})
    expand(list(kernels.values()), blocked)
    counts, rows = Counter(), []
    for kind in KINDS:
        for shape, index in tables[kind]:
            kernel = kernels[kind, index]
            recipe = kernel['recipe']
            size = recipe['size']
            driver = {0: 'M', 1: 'N'}.get(size['staggerUMapping'], 'other') if size['staggerU'] else 'zero'
            group = '/'.join((kind, kernel['dtype'], recipe['transA'] + recipe['transB'], driver))
            row = candidate(shape, kernel, blocked)
            if isinstance(row, str):
                counts[group + '/' + row] += 1
            else:
                counts[group + '/' + row['driver']] += 1
                rows.append(row)
    return kernels, releases, counts, rows


if __name__ == '__main__':
    kernels, releases, counts, rows = pool()
    print(dict(counts))
    print(len(rows), 'keys, candidates by layout/driving axis:')
    for layout in LAYOUTS:
        print(layout, {driver: len({row['body'] for row in rows if row['layout'] == layout and row['driver'] == driver})
                       for driver in ('M', 'N', 'single')})

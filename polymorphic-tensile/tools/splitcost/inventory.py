#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.inventory [--write] (host only)."""

import argparse
from collections import Counter, defaultdict
from math import prod
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from codex_mech_local import BUILD, LIB, LIBRARIES, SOLUTION
from codex_review_library import LLVM, read, unbundle
from codex_review_r2pins import metadata
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from graph_origami.fresh import equality, numeric
from graph_origami.panel import LOGIC, local_kernel, uid_string
from splitx.aliases import identity, macro
from splitx.register import LEDGER, LOCAL, PRIMARY, WORKERS, assembly


BASE = 'd611b122582978d5cc43b7bc5c80854277527d26'
LEDGER_HASH = 'c54c647960987de8ee4b6756f6de14ab10080c617820358c22711e86e1739438'
EXPANDED = '392cad662225f57b7dc60e3b0d27559314ebd4fe9b3420964f8f7e7969112e7d'
DATA = Path.home() / 'pt-data/codex-splitcost'
OUT = ROOT / 'graph/splitcost'
EDITS = ROOT / 'graph/edits'
HOST = ('library/libhipblaslt.so', 'tensilelite/libtensilelite-host.so')
KEYS = ('uid', 'symbol', 'body', 'macro', 'problem')


def problem_key(arch, shape):
    rows, cols, batch, depth = shape
    return f'{arch}|{rows}|{cols}|{depth}|{batch}'


def block_alias(keys, arch, alias):
    keys['uid'].add(numeric(alias['uid']))
    keys['symbol'].add(alias['symbol'])
    if arch == LOCAL:
        keys['index'].add(f"{arch}|{alias['index']}")


def historical_text(path, work):
    """Handle the CU32 object's sized ELF symbols as well as assembler labels."""
    if '_CU32_' not in path.name:
        return unbundle(path, 1201, work)
    bundler = LLVM / 'clang-offload-bundler'
    targets = subprocess.check_output([bundler, '--type=o', '--list', f'--input={path}'], text=True).splitlines()
    target, = [entry for entry in targets if entry.startswith('hip')]
    require(target.split(':')[0] == 'hipv4-amdgcn-amd-amdhsa--gfx1201', 'bad device')
    image = work / 'bundle.hsaco'
    subprocess.run([bundler, '--unbundle', '--type=o', f'--input={path}', f'--targets={target}',
                    f'--output={image}'], check=True)
    listing = subprocess.check_output([LLVM / 'llvm-readelf', '-SW', '--dyn-syms', image], text=True)
    section, = re.findall(r'\[\s*(\d+)\] \.text +PROGBITS +([0-9a-f]+) +([0-9a-f]+) +([0-9a-f]+)', listing)
    start, offset, extent = [int(item, 16) for item in section[1:]]
    code = image.read_bytes()[offset:offset + extent]
    symbols = re.findall(r'\d+: +([0-9a-f]+) +(\d+) FUNC +GLOBAL +PROTECTED +' + section[0] + r' (\S+)', listing)
    require(symbols and len(code) == extent, 'missing custom symbols')
    if all(size == '0' for _, size, _ in symbols):
        from codex_review_library import bodies
        return bodies(image)
    result = {}
    for base, size, name in symbols:
        position, length = int(base, 16) - start, int(size)
        require(name not in result and length > 0 and 0 <= position <= extent - length, 'invalid function extent')
        result[name] = code[position:position + length]
    return result


def history():
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    keys = defaultdict(set)
    sources = {}

    def source(name):
        raw = verified(name, BASE)
        sources[name] = sha(raw)
        return parse(raw)

    ledger = source(LEDGER)
    require(sources[LEDGER] == LEDGER_HASH, 'not ledger 5')
    for tier in ledger['keys'].values():
        for field in (*KEYS, 'index'):
            keys[field].update(map(int, tier[field]) if field == 'uid' else tier[field])
    raw = (Path.home() / 'pt-data/codex-kstart/keys.json').read_bytes()
    require(sha(raw) == EXPANDED, 'recreate pinned kstart.registry audit first')
    for arch, release in parse(raw).items():
        require(arch in WORKERS and (arch == LOCAL or not release['indices']), 'unmapped historic index')
        keys['index'].update(f'{arch}|{index}' for index in release['indices'])
        keys['uid'].update(map(numeric, release['uids']))
        for field in ('symbol', 'body', 'macro', 'problem'):
            keys[field].update(release['bodies' if field == 'body' else field + 's'])
    for name, count in [('kstart/probe', 8), ('kstart/panel', 19), ('demand/panel', 111)]:
        panel = source(f'graph/origami/{name}.json')
        require(len(panel['rows']) == len(panel['kernels']) == count, 'incomplete exclusion frame')
        for row in panel['rows']:
            keys['problem'].add(row['problem'])
            keys['macro'].add(row['macro'])
            kernel = panel['kernels'][row['uid']]
            keys['body'].add(kernel['abi']['text_sha256'])
            for alias in kernel['aliases']:
                block_alias(keys, PRIMARY, alias)
    for arch, panel in source('graph/splitx/aliases.json')['panels'].items():
        for body, group in panel['groups'].items():
            keys['body'].add(body)
            keys['macro'].add(group['macro'])
            for alias in group['aliases']:
                block_alias(keys, arch, alias)
    indices = {int(item.split('|')[1]) for item in keys['index'] if item.startswith(LOCAL + '|')}
    records = metadata(LIB, indices)
    require(records.keys() == indices and 4034 in records, 'incomplete local release inverse')
    mapping = read(LIB / 'TensileLiteLibrary_lazy_gfx1201_Mapping.dat.zlib')
    prefixes = defaultdict(list)
    for index, record in records.items():
        if record['problemType']['aType'] == record['problemType']['bType'] == 'BFloat16':
            prefixes[mapping[max(start for start in mapping if start <= index)]].append(record)
    crosswalk = []
    for prefix in sorted(prefixes):
        with TemporaryDirectory() as scratch:
            bodies = historical_text(LIB / (prefix + '.co'), Path(scratch))
        for record in sorted(prefixes[prefix], key=lambda item: item['index']):
            alias = identity(LOCAL, record, bodies)
            crosswalk.append(alias)
            block_alias(keys, LOCAL, alias)
            for field in ('body', 'macro'):
                keys[field].add(alias[field])
    keys['macro'].update(item.replace('|BBS|', '|bf16|') for item in list(keys['macro']))
    return keys, dict(sources=sources, expanded=EXPANDED, local_indices=len(indices),
                      resolved_bf16=crosswalk, union={key: len(items) for key, items in keys.items()},
                      union_sha256=sha(encode({key: sorted(items) for key, items in keys.items()})))


def guard(arch, item, aliases, keys):
    if item['body'] in keys['body'] or item['macro'] in keys['macro']:
        return 'prior-body-or-macro'
    for alias in aliases:
        if (numeric(alias['uid']) in keys['uid'] or alias['symbol'] in keys['symbol'] or
                (arch == LOCAL and f"{arch}|{alias['index']}" in keys['index'])):
            return 'prior-identity-or-alias'
    return None


def compatible(arch, record):
    size, support = record['sizeMapping'], record['internalArgsSupport']
    domains, group = size['workGroupMappingXCC'], size['workGroupMappingXCCGroup']
    if group == -1:
        group = WORKERS[arch]
    return (size['globalSplitU'] == 1 and size['globalAccumulation'] == 2 and size['globalSplitUPGR'] == 16
            and size['workspaceSizePerElemC'] == 4 and size['LocalSplitU'] == 1
            and not size['globalSplitUCoalesced'] and not size['globalSplitUWorkGroupMappingRoundRobin']
            and size['tileProcessingStrategy'] == 'None' and size['workAssignment'] == 'StaticGrid'
            and support['gsu'] and support['wgm'] and support['staggerU'] and support['version'] == 3
            and support['useUniversalArgs'] and not support['useSFC'] and not size['adaptiveGemm']
            and not size['adaptiveGemmNTAB'] and size['workGroupMapping'] > 0
            and domains > 0 and group > 0 and group % domains == 0 and size['CUOccupancy'] > 0
            and size['staggerUMapping'] in (0, 1))


def family(arch, layout):
    if arch == LOCAL:
        require(layout == 'TN', 'wrong local layout')
        return (SOLUTION.replace('HH', 'BB'),
                'gfx1201/GridBased/gfx1201_Cijk_Alik_Bljk_BBS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml')
    tensor = {'TN': 'Alik', 'NN': 'Ailk'}[layout]
    return (f'TensileLibrary_BB_BB_UA_Type_BB_HPA_Contraction_l_{tensor}_Bljk_Cijk_Dijk_gfx942',
            f'aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_{tensor}_Bljk_BBS_BH_UserArgs.yaml')


def census(arch, keys):
    release = BUILD if arch == LOCAL else DATA / 'build-gfx942'
    folder = release / 'Tensile/library' / arch
    host = {name: sha((release / name).read_bytes()) for name in HOST}
    require(arch != LOCAL or host == LIBRARIES, 'not the pinned local release')
    files = [folder / f'TensileLiteLibrary_lazy_{arch}_{kind}Mapping.dat.zlib' for kind in ('', 'Uid')]
    lookup, inverse = map(read, files)
    helper = folder / f'Kernels.so-000-{arch}.hsaco'
    files.extend([helper, folder / f'TensileLibrary_lazy_{arch}.dat.zlib'])
    kernels, groups, identities, sources = {}, defaultdict(list), {}, {}
    candidates = []
    for layout in (('TN',) if arch == LOCAL else ('TN', 'NN')):
        prefix, path = family(arch, layout)
        image, table = (folder / (prefix + suffix) for suffix in ('.co', '.dat.zlib'))
        files.extend([image, table])
        raw = verified(LOGIC / path, BASE)
        problem, states, exact = equality(raw)
        require(problem['DataType'] == problem['DestDataType'] == 7, 'not BF16')
        logic = unique((tuple(shape[:4]), pick[0]) for shape, pick in exact)
        contents = read(table)
        matcher, = contents['library']['rows']
        require(matcher['predicate']['type'] == ('GridBasedMatching' if arch == LOCAL else 'EqualityMatching'),
                'not a shipped matching table')
        shapes = unique((tuple(item['key']), item['index']) for item in matcher['library']['table'])
        records = unique((record['index'], record) for record in contents['solutions'])
        require(shapes.keys() == logic.keys() and records and shapes, 'partial compiled table')
        origins = defaultdict(list)
        for shape, index in shapes.items():
            record = records[index]
            require(record['libraryLogicIndex'] == logic[shape] and
                    states[logic[shape]]['SolutionUID'] == uid_string(record['solutionUid']), 'wrong incumbent')
            origins[index].append(shape)
        with TemporaryDirectory() as scratch:
            bodies = unbundle(image, int(arch[3:]), Path(scratch))
        require(bodies.keys() == {record['kernelName'] for record in records.values()}, 'incomplete ELF')
        requested = []
        for index, record in records.items():
            require(isinstance(index, int) and not isinstance(index, bool) and index >= 0 and index not in identities and
                    inverse[record['solutionUid']] == index and lookup[max(key for key in lookup if key <= index)]
                    == prefix, 'bad release binding')
            item = identity(arch, record, bodies)
            identities[index] = item
            groups[item['body']].append(item)
            if compatible(arch, record):
                requested.append(record)
        abis, post = assembly(arch, image, requested)
        for record in requested:
            index = record['index']
            recipe = local_kernel(record) | dict(arch=arch)
            item = identities[index]
            abi = abis[record['kernelName']]
            require(recipe['transA'] + recipe['transB'] == layout and not recipe['swizzleA'] and
                    not recipe['swizzleB'] and set(recipe['types'].values()) == {'BFloat16'} and
                    abi['text_sha256'] == item['body'] and item['macro'] == macro(arch, record), 'recipe mismatch')
            kernel = dict(recipe=recipe, abi=abi, threads=prod(record['sizeMapping']['workGroup']),
                          internal_args=record['internalArgsSupport'], layout=layout,
                          logic_index=record['libraryLogicIndex'], mapping_sha256=sha(encode(record['sizeMapping'])))
            candidates.append((item, kernel, origins[index]))
        sources[layout] = dict(path=path, sha256=sha(raw), matched=len(shapes), solutions=len(records),
                               compatible=len(requested))
    notes = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', helper], text=True)
    for parts in (2, 4):
        name = post.replace('PostGSU2_', f'PostGSU{parts}_')
        require(sum(line.split() == ['.name:', name] for line in notes.splitlines()) == 1, 'missing post helper')
    rejected = Counter()
    for item, kernel, origins in candidates:
        aliases = sorted(groups[item['body']], key=lambda alias: alias['index'])
        require(all(alias['macro'] == item['macro'] for alias in aliases), 'multi-macro aliases')
        reason = guard(arch, item, aliases, keys)
        anchors = [list(shape) for shape in origins if shape[2] == 1 and problem_key(arch, shape) not in keys['problem']]
        if reason or not anchors:
            rejected[reason or 'no-unexposed-single-key'] += 1
            continue
        require(item['uid'] not in kernels, 'duplicate UID')
        kernels[item['uid']] = kernel | dict(aliases=aliases, anchors=sorted(anchors), macro=item['macro'])
    details = dict(sources=sources, libraries=host, images={path.name: sha(path.read_bytes()) for path in files},
                   post=post, records=len(identities), bodies=len(groups), rejected=dict(rejected),
                   available=len(kernels), distinct=len({item['abi']['text_sha256'] for item in kernels.values()}),
                   release_crosswalk_sha256=sha(encode(list(identities.values()))))
    return details, kernels


def shipped(arch, kernels):
    counts = Counter()
    for kernel in kernels.values():
        size = kernel['recipe']['size']
        height, width = size['macroTile'][:2]
        slots = WORKERS[arch] * size['CUOccupancy']
        for rows, cols, _, depth in kernel['anchors']:
            tiles = ((rows + height - 1) // height) * ((cols + width - 1) // width)
            under = 2 * tiles < slots
            parts = 4 if under else 2
            counts['matched'] += 1
            counts['long_under_before_caps'] += int(under and depth >= 6144)
            if (rows % 16 or cols % 16 or depth % 16 or not 512 <= depth <= 65536
                    or 2 * rows * cols * depth < 2**27 or depth // size['depthU'] < parts
                    or 2 * (rows + cols) * depth + 6 * rows * cols > 512 * 2**20
                    or 4 * parts * rows * cols > 128 * 2**20 or 4 * parts * tiles * height * width > 256 * 2**20):
                continue
            counts['long_under' if under and depth >= 6144 else 'short_under' if under else
                   'near' if tiles < slots else 'full'] += 1
    return dict(counts)


def inventory():
    keys, exclusions = history()
    panels = {}
    for arch in WORKERS:
        details, kernels = census(arch, keys)
        panels[arch] = details | dict(kernels=kernels, shipped=shipped(arch, kernels))
        print(arch, details['sources'].keys(), details['available'], details['distinct'], details['rejected'],
              panels[arch]['shipped'])
    return dict(schema='splitcost/inventory/1', base=BASE, exclusion=exclusions, panels=panels), keys


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(OUT / 'inventory.json', encode(inventory()[0]), args.write)

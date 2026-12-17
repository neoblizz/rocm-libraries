#!/usr/bin/env python3
"""Usage: tools/codex_review_panels6.py GFX942_DIR GFX1201_DIR [--demand A6_DIR]. CPU only."""

import argparse
from collections import Counter, defaultdict
from math import prod
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_history6 import BASE, LOCAL, REMOTE, blob, history, key
from codex_review_library import encoded, read, unbundle
from graph_core import effective_su, tiles_along
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, unique, verified
from graph_origami.fresh import equality
from graph_origami.panel import local_kernel


SPLIT = '5ecb01fd1f70909cb81dbd74ced6631c74df19a6'
DEMAND = '666e90adc6eb3c51b1d9f2e98402123479daa4bd'
WORKERS = {REMOTE: 304, LOCAL: 32}


def table(arch, folder, panel):
    """Resolve every shipped exact shape, not just a reported index or a name fragment."""
    raw = verified(ROOT.parent / panel['logic'], BASE)
    require(sha(raw) == panel['logic_sha256'], 'source hash')
    _, states, exact = equality(raw)
    logic = unique((tuple(shape[:4]), choice[0]) for shape, choice in exact)
    images = panel['images']
    require(len(images) == 6 and all(Path(name).name == name and sha((folder / name).read_bytes()) == digest
                                     for name, digest in images.items()), 'image set')
    image, = (folder / name for name in images if name.endswith('.co'))
    records = read(image.with_suffix('.dat.zlib'))
    inverse = read(folder / f'TensileLiteLibrary_lazy_{arch}_UidMapping.dat.zlib')
    mapping = read(folder / f'TensileLiteLibrary_lazy_{arch}_Mapping.dat.zlib')
    solutions = unique((row['index'], row) for row in records['solutions'])
    matcher, = records['library']['rows']
    shapes = unique((tuple(row['key']), row['index']) for row in matcher['library']['table'])
    require(matcher['predicate']['type'] == panel['matcher'] and logic.keys() == shapes.keys()
            and len(logic) == panel['available'], 'exact keys')
    for shape, index in shapes.items():
        record = solutions[index]
        require(mapping[max(start for start in mapping if start <= index)] == image.stem
                and record['libraryLogicIndex'] == logic[shape]
                and states[logic[shape]]['SolutionUID'] == encoded(record['solutionUid']), 'exact binding')
    with TemporaryDirectory() as directory:
        bodies = unbundle(image, int(arch[3:]), Path(directory))
    return solutions, shapes, states, inverse, {name: sha(body) for name, body in bodies.items()}


def verify_mapping(arch, record, state, spec, texts):
    size = record['sizeMapping']
    require(encode(spec['recipe']) == encode(local_kernel(record) | dict(arch=arch))
            and spec['mapping_sha256'] == sha(encode(size))
            and encode(spec['internal_args']) == encode(record['internalArgsSupport'])
            and spec['threads'] == prod(size['workGroup'])
            and spec['abi']['text_sha256'] == texts[record['kernelName']], 'serialized recipe or text')
    for field in ('WorkGroupMapping', 'WorkGroupMappingXCC', 'WorkGroupMappingXCCGroup',
                  'StaggerU', 'StaggerUMapping', 'DepthU', 'GlobalSplitU'):
        source = 0 if field == 'StaggerUMapping' and state['StaggerU'] == 0 else state[field]
        require(size[field[0].lower() + field[1:]] == source, 'source mismatch: ' + field)
    require(size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1], 'tile')


def verify_split(row, size):
    arch, cell = row['arch'], row['cell']
    rows, cols, depth = cell['M'], cell['N'], cell['K']
    height, width, _ = size['macroTile']
    step = size['depthU']
    require(encode(cell) == encode(dict(M=rows, N=cols, K=depth, MT0=height, MT1=width, DU=step, GSU=1,
                                       arch=arch, batch=1, dtype='bf16', dtypeB='bf16', layoutA='natural',
                                       transA='T', transB='N')), 'cell')
    require(size['globalSplitU'] == 1 and size['globalAccumulation'] == 2
            and size['workspaceSizePerElemC'] == 4 and not size['globalSplitUCoalesced']
            and not size['globalSplitUWorkGroupMappingRoundRobin'] and size['workAssignment'] == 'StaticGrid',
            'unsupported baseline')
    tiles = ((rows + height - 1) // height) * ((cols + width - 1) // width)
    slots = WORKERS[arch] * size['CUOccupancy']
    regime = 'full' if tiles >= slots else 'near' if 2 * tiles >= slots else 'under'
    parts = 2
    cap = min(depth // step, (256 << 20) // (4 * rows * cols), 16)
    while tiles * parts < slots and parts * 2 <= cap:
        parts *= 2
    require(parts <= cap and row['parts'] == parts and row['tiles'] == tiles and row['slots'] == slots
            and row['stratum'] == regime and row['workspace'] == parts * 4 * rows * cols
            and row['base'] == 'add_node(USO,mode=1)'
            and row['edit'] == f'add_node(SummationSplit,g={parts},GSUC=0,GA=2)', 'split closure')
    return tiles * parts * height * width * size['workspaceSizePerElemC']


def inspect(arch, folder, panel, rows, prior):
    solutions, shapes, states, inverse, texts = table(arch, folder, panel)
    previous = [record for index, record in solutions.items() if index in prior.indices
                or encoded(record['solutionUid']) in prior.uids or sha(record['kernelName'].encode()) in prior.symbols]
    exposed = {texts[record['kernelName']] for record in previous}
    kernels = panel['kernels']
    candidates = parse(blob(SPLIT, 'graph/splitx/CANDIDATES-' + arch + '.json'))
    require(len(rows) == len(candidates) == len({row['problem'] for row in rows})
            and {row['uid'] for row in rows} == kernels.keys(), 'support')
    bodies, xcc, normalizations = defaultdict(set), {}, set()
    reservations = {}
    for row, submitted in zip(rows, candidates, strict=True):
        cell = row['cell']
        shape = (cell['M'], cell['N'], cell['batch'], cell['K'])
        record = solutions[shapes[shape]]
        index, uid, logic = record['index'], encoded(record['solutionUid']), record['libraryLogicIndex']
        require(inverse[record['solutionUid']] == index and logic == row['logic_index'], 'UID or index')
        spec, state, size = kernels[uid], states[logic], record['sizeMapping']
        verify_mapping(arch, record, state, spec, texts)
        require(record['taskPredicate'] == {'type': 'And', 'value': [{'type': 'WorkspaceCheck'},
                                                                     {'type': 'LaunchLimits'}]}, 'support predicate')
        reservations[row['id']] = verify_split(row, size)
        if state['StaggerUMapping'] != size['staggerUMapping']:
            normalizations.add(index)
        problem = key(arch, cell['M'], cell['N'], cell['K'], cell['batch'])
        macro = key(arch, 'bf16', *size['macroTile'][:2], size['depthU'])
        symbol = sha(record['kernelName'].encode())
        tag = arch + '-' + sha(key('splitx-5', uid, problem).encode())[:12]
        checks = dict(arch=arch, id=tag, index=index, uid=uid, problem=problem, macro=macro, symbol=symbol)
        require(encode({name: row[name] for name in checks}) == encode(checks)
                and encode(submitted) == encode(checks | dict(build=panel['libraries']['library/libhipblaslt.so'],
                                                              declared_soft=[])), 'candidate mismatch')
        text = texts[record['kernelName']]
        require(uid not in prior.uids and index not in prior.indices and problem not in prior.problems
                and macro not in prior.macros and symbol not in prior.symbols and text not in exposed,
                'overlap: ' + tag)
        bodies[text].add(index)
        xcc[index] = size['workGroupMappingXCC']
    require(len(xcc) == len(kernels) == len({row['symbol'] for row in rows}), 'alias within release')
    return dict(exact=len(shapes), problems=len(rows), uids=len(kernels), texts=len(bodies),
                prior_same_object=len(previous), aliases=sorted(sorted(pair) for pair in bodies.values() if len(pair) > 1),
                xcc=dict(Counter(xcc.values())), normalized_mapping=len(normalizations),
                padded=sum(reservations[row['id']] > row['workspace'] for row in rows),
                logical_refusals=sorted(row['index'] for row in rows if row['workspace'] > 128 << 20),
                exceeds_cap={tag: size for tag, size in reservations.items() if size > 256 << 20},
                splits=dict(Counter(row['parts'] for row in rows)))


def demand(folder, prior, split_plan):
    git('merge-base', '--is-ancestor', DEMAND, 'origin/pt/codex-demand')
    directory = 'graph/origami/demand/'
    panel = parse(blob(DEMAND, directory + 'panel.json'))
    device = panel['device']
    solutions, shapes, states, inverse, texts = table(
        REMOTE, folder, device | dict(matcher='EqualityMatching', available=411))
    require(len(solutions) == len(inverse) == 338 and len(panel['rows']) == len(panel['kernels']) == 111,
            'demand frame')
    aliases = defaultdict(list)
    for index, record in sorted(solutions.items()):
        require(inverse[record['solutionUid']] == index, 'demand UID')
        aliases[texts[record['kernelName']]].append(dict(index=index, uid=encoded(record['solutionUid']),
                                                       symbol=sha(record['kernelName'].encode())))
    split_texts = {kernel['abi']['text_sha256'] for spec in split_plan['panels'].values()
                   for kernel in spec['kernels'].values()}
    excluded = {name: getattr(prior, name + 's') | {row[name] for row in split_plan['rows']}
                for name in ('uid', 'symbol', 'macro', 'problem')}
    for name in ('uid', 'index', 'id', 'symbol', 'text', 'problem'):
        require(len({row[name] for row in panel['rows']}) == len(panel['rows']), 'duplicate A6 ' + name)
    counts, xcc, covered = Counter(), Counter(), 0
    candidates = parse(blob(DEMAND, directory + 'candidates.json'))
    for row, entry in zip(panel['rows'], candidates, strict=True):
        cell = row['cell']
        rows, cols, depth = cell['M'], cell['N'], cell['K']
        index = shapes[rows, cols, 1, depth]
        record = solutions[index]
        uid, size = encoded(record['solutionUid']), record['sizeMapping']
        spec = panel['kernels'][uid]
        verify_mapping(REMOTE, record, states[record['libraryLogicIndex']], spec | dict(internal_args=spec['internal']),
                       texts)
        text = texts[record['kernelName']]
        require(text == row['text'] and text not in split_texts and encode(aliases[text]) == encode(spec['aliases']),
                'wrong or shared body')
        for alias in aliases[text]:
            require(alias['uid'] not in excluded['uid'] and alias['symbol'] not in excluded['symbol'], 'shared alias')
            covered += 1
        height, width, _ = size['macroTile']
        problem = key(REMOTE, rows, cols, depth, 1)
        macro = key(REMOTE, 'f16', height, width, size['depthU'])
        tag = 'd-' + sha((uid + ':' + problem).encode())[:16]
        expected = dict(id=tag, index=index, uid=uid, symbol=sha(record['kernelName'].encode()),
                        macro=macro, problem=problem, arch=REMOTE)
        require(problem not in excluded['problem'] and macro not in excluded['macro']
                and encode({name: row[name] for name in expected}) == encode(expected)
                and encode(entry) == encode(expected | dict(declared_soft=[], build=device['host']['library/libhipblaslt.so'])),
                'exposure or identity mismatch')
        tiles = ((rows + height - 1) // height, (cols + width - 1) // width)
        starts = effective_su(size['staggerU'], size['staggerStrideShift'], depth, size['depthU'],
                              1, size['PrefetchGlobalRead'])
        active = min(tiles_along(size['staggerUMapping'], *tiles, 1), max(1, starts))
        band = 'inactive' if active == 1 else 'high' if row['demand_bytes']['off'] >= 608 << 10 else 'low'
        require(active == row['starts'] and row['stratum'] == band and row['base'] == ''
                and row['edit'] == 'add_node(USO,mode=1)' and cell['GSU'] == size['globalSplitU'] == 1,
                'wrong A6 edit or stratum')
        counts[band] += 1
        xcc[size['workGroupMappingXCC']] += 1
    require(dict(counts) | dict(active=counts['low'] + counts['high'], pooled=sum(counts.values()))
            == panel['counts'], 'stratum counts')
    return dict(exact=len(shapes), uids=len(panel['rows']), aliases=covered, xcc=dict(xcc), strata=dict(counts))


def split(remote, local, demand_dir=None):
    git('merge-base', '--is-ancestor', SPLIT, 'origin/pt/codex-splitx')
    plan = parse(blob(SPLIT, 'graph/splitx/plan.json'))
    require(plan['revision'] == BASE and len(plan['rows']) == 60 and plan['panels'].keys() == WORKERS.keys(),
            'registered frame')
    prior = history(local)
    results = {arch: inspect(arch, folder, plan['panels'][arch],
                             [row for row in plan['rows'] if row['arch'] == arch], prior[arch])
               for arch, folder in ((REMOTE, remote), (LOCAL, local))}
    if demand_dir:
        results['demand'] = demand(demand_dir, prior[REMOTE], plan)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gfx942', type=Path)
    parser.add_argument('gfx1201', type=Path)
    parser.add_argument('--demand', type=Path)
    args = parser.parse_args()
    print(encode(split(args.gfx942, args.gfx1201, args.demand)).decode(), end='')

#!/usr/bin/env python3
"""Usage: tools/sk11/cpu.sh census [--write --ledger] [--jobs 3]. Source only, not admission."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess

from cover11 import census as cover
from gfx950_11.census import load, normalize
from graph_origami.evidence import ROOT, git, parse, require, sha
from perfwave9.panel import compact, save


OUT = ROOT / 'graph/sk11'
DATA = Path.home() / 'pt-data/codex-sk11'
OUTPUT = OUT / 'census.json'
ROWS = DATA / 'points.json'
CU = 304
AMPLE = 256 << 20
DOUBLE = 'f64/f64/f64'
FIELDS = ('policies', 'features', 'capability', 'geometry', 'cuts', 'parts', 'solutions_by_stratum')


def ledger(kind, path, summary, **metrics):
    record = dict(kind='sk11-' + kind, summary=summary, artifact=str(path.relative_to(ROOT)),
                  sha256=sha(path.read_bytes()), **metrics)
    subprocess.run([ROOT / 'orchestration/bin/ptq', 'ledger-add', compact(record).decode()], check=True)


def native(tiles, iters, tile_bytes, budget=AMPLE, per_tile=True):
    """304-CU k_split_aware under USO1, unclustered. Only resolve the all-tile split contrast."""
    require(min(tiles, iters, tile_bytes) > 0 and budget >= 0, 'invalid grid inputs')
    if tiles > CU // 2 or iters < 16:
        return 'whole', 1
    limit = min(CU // tiles, iters // 8)
    parallel = tiles <= CU // 4 and iters >= 64
    proposed = limit if parallel else next(div for div in (16, 12, 8, 6, 4, 3, 2, 1) if div <= limit)
    if tile_bytes * tiles * proposed > budget:
        return 'whole', 1
    for parts in range(proposed, 1, -1):
        if parallel or (tiles * parts <= 2048 and (per_tile or not iters % parts)):
            return ('parallel' if parallel else 'tree'), parts
    return 'whole', 1


def capability(problem, state):
    if (state['TileProcessingStrategy'], state['WorkAssignment']) != ('StreamK', 'StaticGrid'):
        return 'unresolved_assignment'
    if state.get('CustomKernelName') or state.get('DebugStreamK') or state.get('WorkQueueStealing'):
        return 'custom_or_debug_or_queue'
    if state.get('StreamKAtomic') or problem.get('UseInitialStridesCD') or state.get('PackBatchDims'):
        return 'atomic_or_layout'
    if state['WorkGroup'][2] > 1 or state.get('LocalSplitU', 1) != 1 or state.get('ClusterDim', [1, 1])[:2] != [1, 1]:
        return 'local_or_cluster'
    if any(problem.get(field) for field in ('MXBlockA', 'MXBlockB', 'Sparse', 'GroupedGemm', 'Gradient', 'OutputAmaxD')):
        return 'mx_or_auxiliary'
    if state.get('GlobalSplitU') != 0 or state.get('InternalSupportParams', {}).get('SupportUserGSU') is not False:
        return 'gsu_contract'
    return 'static_uso_candidate'


def cut(shape, problem, state, dtype, obstacle, kind):
    rows, cols, batch, depth = shape[:4]
    if batch != 1 or min(rows, cols, depth) < 2:
        return 'batch_or_degenerate'
    if obstacle != 'static_uso_candidate':
        return obstacle
    if kind == 'whole':
        return 'native_whole'
    if dtype.startswith(('c32/', 'c64/')):
        return 'no_complex_mfma'
    if len(shape) != 4 and shape[4:] != [depth if problem['TransposeA'] else rows,
                                         cols if problem['TransposeB'] else depth, rows, rows]:
        return 'noncanonical_strides'
    if any(size % state.get('Assert' + axis + 'ElementMultiple', 1)
           for size, axis in [(rows, 'Free0'), (cols, 'Free1'), (depth, 'Summation')]):
        return 'source_multiple'
    if not state.get('SolutionUID'):
        return 'missing_uid'
    if depth > 65536 or depth % 2 or 8 * ((rows + cols) * depth + 2 * rows * cols) > 640 << 20:
        return 'validation_budget'
    if dtype != DOUBLE:
        return 'other_real_' + kind
    return 'bind_' + kind


def inspect(job):
    path, reference = job
    raw = (cover.prior.BASE / path).read_bytes()
    require(sha(raw) == reference['sha256'], 'source drift: ' + path)
    marker = b'_GlobalAccumulation: PartialsBuffer'
    if marker not in raw:
        return path, None, []
    problem, blocks, exact = cover.sections(raw)
    defaults = load(cover.prior.section(raw, b'DefaultSolution')) if b'\nDefaultSolution:\n' in raw else {}
    require(defaults.get('_GlobalAccumulation') != 'PartialsBuffer', 'inherited GA4')
    dtype, layout = cover.axes(problem)
    family = path.split('/')[1]
    counters = {field: Counter() for field in FIELDS}
    lookup, points, identities = {}, [], []
    for block in blocks.split(b'\n- ')[1:]:
        if marker not in block:
            continue
        state = normalize(load(b'  ' + block), defaults)
        require(state['_GlobalAccumulation'] == 'PartialsBuffer', 'GA4 parsing')
        policy = state['TileProcessingStrategy'] + '/' + state['WorkAssignment']
        obstacle = capability(problem, state)
        counters['policies'][policy] += 1
        counters['capability'][obstacle] += 1
        internal = state.get('InternalSupportParams', {})
        for name in ('StreamKAtomic', 'GlobalSplitU', 'StreamKFixupTreeReduction', 'WorkQueueStealing',
                     '_WorkspaceSizePerElemC', 'SupportUserGSU', 'UseUniversalArgs', 'SupportStreamKPerTileExtraIters'):
            counters['features'][name + '=' + str(state.get(name, internal.get(name)))] += 1
        index = state.get('SolutionIndex')
        identities.append([index, state.get('SolutionUID'), policy, obstacle, state['GlobalSplitU']])
        if exact:
            require(index is not None and index not in lookup, 'ambiguous GA4 index: ' + path)
            lookup[index] = state, obstacle
    size = len(identities)
    require(size == raw.count(marker) and bool(exact) == (family in ('GridBased', 'Equality')), 'denominator: ' + path)
    strata = defaultdict(set)
    keys = 0
    for match in cover.prior.KEY.finditer(exact):
        keys += 1
        index = int(match[2])
        if index not in lookup:
            continue
        state, obstacle = lookup[index]
        shape = list(map(int, match[1].split(b',')))
        rows, cols, batch, depth = shape[:4]
        height, width, unroll = state['MacroTile0'], state['MacroTile1'], state['DepthU']
        tiles, iters = -(-rows // height) * -(-cols // width), -(-depth // unroll)
        tile_bytes = height * width * state['_WorkspaceSizePerElemC']
        if batch != 1 or min(rows, cols, depth) < 2:
            kind, parts = 'batch_or_degenerate', None
        else:
            kind, parts = native(tiles, iters, tile_bytes)
        counters['geometry'][kind] += 1
        strata[kind].add(index)
        refusal = cut(shape, problem, state, dtype, obstacle, kind)
        counters['cuts'][refusal] += 1
        if refusal.startswith(('bind_', 'other_real_')):
            counters['parts'][str(parts)] += 1
        points.append(dict(shape=shape, logic=index, uid=state.get('SolutionUID'), tile=[height, width, unroll],
                           tiles=tiles, iters=iters, tile_bytes=tile_bytes, kind=kind, parts=parts, cut=refusal))
    require(keys == exact.count(b'\n- - '), 'missed point rows: ' + path)
    counters['solutions_by_stratum'].update({key: len(indices) for key, indices in strata.items()})
    record = dict(family=family, dtype=dtype, layout=layout, sha256=reference['sha256'], solutions=size,
                  identities_sha256=sha(compact(identities)), keys=len(points), all_file_keys=keys,
                  points_sha256=sha(compact(points)), **counters)
    return path, record, points


def summarize(files):
    summary = {key: Counter() for key in FIELDS}
    for record in files.values():
        for key in FIELDS:
            summary[key].update(record[key])
    return dict(**summary, files=len(files), solutions=sum(summary['policies'].values()),
                keys=sum(summary['geometry'].values()))


def census(jobs):
    original = cover.prior.OUTPUT.read_bytes()
    base = parse(original)
    ref = 'HEAD:' + base['base']
    require(sha(original) == cover.CENSUS and git('rev-parse', ref) == base['tree'] == cover.prior.TREE
            and set(git('ls-tree', '-r', '--name-only', ref).splitlines()) == base['files'].keys(), 'population drift')
    tasks = [(path, entry) for path, entry in base['files'].items() if path.startswith('gfx942/')]
    require(len(tasks) == 679 and 1 <= jobs <= 4, 'unexpected source population or parallelism')
    files, rows = {}, {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for path, item, points in pool.map(inspect, tasks):
            if item:
                files[path] = item
            if points:
                rows[path] = points
    by_family = {family: summarize({path: info for path, info in files.items() if info['family'] == family})
                 for family in sorted({path.split('/')[1] for path, _ in tasks})}
    by_type = {dtype: summarize({path: info for path, info in files.items() if info['dtype'] == dtype})
               for dtype in sorted({item['dtype'] for item in files.values() if item['keys']})}
    result = dict(schema='sk11/source/1', tree=base['tree'], baseline_sha256=cover.CENSUS, checked_files=len(tasks),
                  gfx942=summarize(files), files=files, by_family=by_family, point_types=by_type,
                  units='Source GA4 entries and exact point rows; no keys inferred for selector-only files. '
                        '304 CU, batch one, USO1. Geometry before capability cuts, not verified native supply. '
                        'A solution may cover multiple strata. Other CU roots excluded.', points_sha256=sha(compact(rows)))
    return result, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=3)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result, rows = census(args.jobs)
    DATA.mkdir(exist_ok=True, parents=True)
    OUT.mkdir(exist_ok=True, parents=True)
    save(ROWS, compact(rows), not ROWS.exists())
    save(OUTPUT, compact(result), args.write)
    print(sha(compact(result)), result['gfx942'])
    for name, group in result['point_types'].items():
        print(name, group['keys'], dict(group['cuts']))
    if args.ledger:
        ledger('source', OUTPUT, 'gfx942 GA4 point geometry before native predicate gates. No timing.',
               **{name: result['gfx942'][name] for name in ('files', 'solutions', 'keys', 'cuts')})


if __name__ == '__main__':
    main()

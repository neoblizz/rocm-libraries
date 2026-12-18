#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx950_11.supply [--native] [--write --ledger] [--materialize]"""

import argparse
from collections import Counter
from math import prod

from eval10 import strata
from gfx950_11 import census, ga4, pack, release, sk_packets
from graph_origami.evidence import parse, require, sha
from graph_origami.panel import validate_uid
from perfwave9.panel import compact, save
from perfwave9.panel_c import LIMITS


OUTPUT = census.OUT / 'supply.json'
NATIVE = census.OUT / 'native.json'
FILE_CAP = 12
DIRECTORIES = ('gfx950_id75a3', 'gfx950', 'gfx950_id75a8')
RESOURCES = 256
MIN_ITERS = 8
FLAG_ELEMENTS = 2048
FACTORS = (16, 12, 8, 6, 4, 3, 2, 1)
REDUCTIONS = ('tree', 'parallel')


def split(tiles, iters, tile_bytes, threads, budget, *, extra_iters=True):
    """Model removal eligibility, not the whole-tile grid for long problems (OS:444,782; CS:7783)."""
    require(min(tiles, iters, tile_bytes, threads) > 0 and budget >= 0, 'invalid shape or workspace')
    if tiles > RESOURCES // 2 or iters < 2 * MIN_ITERS:
        return 1, 'tree'
    parallel = tiles <= RESOURCES // 4 and iters >= 64
    cap = min(RESOURCES // tiles, iters // MIN_ITERS)
    native = cap if parallel else next(factor for factor in FACTORS if factor <= cap)
    if tile_bytes * tiles * native > budget:
        return 1, 'tree'
    if parallel:
        return native, 'parallel'
    parts = next(factor for factor in range(native, 0, -1)
                 if (extra_iters or not iters % factor) and tiles * factor <= FLAG_ELEMENTS)
    if iters >= 65536 or tiles * iters // (tiles * parts) >= 65536 or tiles * iters >= (1 << 32) // threads:
        return 1, 'tree'
    return parts, 'tree'


def obstacle(problem, state, *, native=False):
    custom = state.get('CustomKernel')
    handwritten = bool(state.get('CustomKernelName'))
    if isinstance(custom, dict) and custom.get('name'):
        handwritten = not custom.get('generated')
    if handwritten:
        return 'custom'
    internal = state.get('InternalSupportParams', {})
    if (state['TileProcessingStrategy'] != 'StreamK' or state['WorkAssignment'] not in ('StaticGrid', 'Hybrid')
            or state['GlobalSplitU'] != 0 or internal.get('SupportUserGSU') is not False or state['StreamKAtomic']
            or state.get('DebugStreamK') or state.get('ClusterDim', [1, 1]) != [1, 1]
            or state.get('KernelLanguage') != 'Assembly' or state.get('ISA') != [9, 5, 0]):
        return 'not_generated_plain_static_SK'
    if (problem.get('UseInitialStridesCD') or state.get('PackBatchDims') or problem.get('NumIndicesC') != 3
            or problem.get('NumIndicesFree') != 2 or problem.get('NumIndicesSummation') != 1
            or any(problem.get(key) for key in ('MXBlockA', 'MXBlockB', 'MXScaleFormat', 'UseE', 'Gradient'))):
        return 'uso_packing_or_mx'
    if state['WorkGroup'][2] > 1 and state.get('LocalSplitU', 1) <= 1:
        return 'uso_wave_split_k'
    writable = internal.get('SupportCustomStaggerU')
    if not internal.get('UseUniversalArgs') or not (writable is True or (native and writable is False)):
        return 'missing_control_word'
    if state.get('_WorkspaceSizePerElemC') != 4 or not state.get('BufferLoad') or not state.get('BufferStore'):
        return 'different_partial_or_buffer_abi'
    return None


def guard(shape, state, parts):
    rows, cols, _, depth = shape[:4]
    if depth % 2 or depth > 65536:
        return 'exact_pattern_or_depth'
    if 4 * ((rows + cols) * depth + rows * cols) > LIMITS['allocation']:
        return 'allocation'
    if 4 * rows * cols * parts > strata.SPACE or max(rows, cols) * depth > strata.ELEMENTS:
        return 'logical_workspace_or_addressing'
    if state.get('LocalSplitU', 1) != 1:
        return 'local_split'
    if state.get('AdaptiveGemm') or state.get('AdaptiveGemmNTAB'):
        return 'adaptive'
    if (not 0 < state['WorkGroupMapping'] <= 32767 or state['WorkGroupMappingXCCGroup'] != -1
            or state['WorkGroupMappingXCC'] not in (1, 2, 4, 8) or state.get('SpaceFillingAlgo')
            or not state['InternalSupportParams'].get('SupportCustomWGM')):
        return 'mapping'
    if prod(state['WorkGroup']) not in (128, 256):
        return 'workgroup'
    return None


def simple(dtype, state, parts):
    """Narrow phase-12 starting stratum, not a claim that other schedules cannot run."""
    if dtype.split('/')[0] not in ('f16', 'bf16'):
        return 'not_half_or_bf16'
    if state['MatrixInstruction'] not in ([16, 16, 32, 1], [32, 32, 16, 1]):
        return 'unverified_mi'
    if state.get('UseSubtileImpl') or state.get('StreamKFixupTreeReduction'):
        return 'other_loop_or_fixup'
    if parts > 8:
        return 'more_than_eight'
    if state['NonTemporalA'] or state['NonTemporalB']:
        return 'nonzero_hint'
    return None


def exclusions():
    identities = [row for path in (release.EXPOSURE, sk_packets.EXPOSURE)
                  for row in parse(path.read_bytes())['identities']]
    excluded = {key: {item[key] for item in identities} for key in ('uid', 'body', 'symbol')}
    excluded['problem'] = {problem for item in identities for problem in item['problems']}
    return excluded


def inspect(name, record, blocked, *, native=False):
    raw = (census.BASE / name).read_bytes()
    require(sha(raw) == record['sha256'], 'source digest drift')
    doc = census.load(raw)
    problem = doc['ProblemType']
    states = {item['SolutionIndex']: census.normalize(item, doc['DefaultSolution']) for item in doc['Solutions']}
    require(len(states) == len(doc['Solutions']) and record['family'] == 'Equality' and record['abi'] == 'L',
            'wrong logic format')
    cuts, counts = Counter(), Counter()
    candidates = []
    for shape, choice in doc['ExactLogic']:
        state = states[choice[0]]
        if state.get('_GlobalAccumulation') != 'PartialsBuffer':
            continue
        rows, cols, batch, depth = shape[:4]
        problem_id = f'gfx950|{rows}|{cols}|{depth}|{batch}'
        uid = validate_uid(state['SolutionUID'])
        counts['GA4'] += 1
        region = ga4.geometry(shape, state)
        if region not in ('tree_region', 'parallel_region'):
            cuts[region] += 1
            continue
        counts['geometry'] += 1
        if len(shape) != 4:
            cuts['nonstandard_leading_dimensions'] += 1
            continue
        reason = obstacle(problem, state, native=native)
        if reason:
            cuts[reason] += 1
            continue
        tile_m, tile_n, unroll = state['MacroTile0'], state['MacroTile1'], state['DepthU']
        tiles = -(-rows // tile_m) * -(-cols // tile_n)
        iters = -(-depth // unroll)
        args = (tiles, iters, 4 * tile_m * tile_n, prod(state['WorkGroup']))
        parts, reduction = split(*args, strata.PREFERENCE)
        if parts == 1:
            cuts['no_native_split'] += 1
            continue
        require(split(*args, 0) == (1, 'tree') and region == reduction + '_region', 'not a removal')
        counts['native/' + reduction] += 1
        if uid in blocked['uid'] or problem_id in blocked['problem']:
            cuts['exposed/' + reduction] += 1
            continue
        counts['unexposed/' + reduction] += 1
        reason = guard(shape, state, parts)
        if reason:
            cuts['guard/' + reason + '/' + reduction] += 1
            continue
        counts['guarded/' + reduction] += 1
        reason = simple(record['dtype'], state, parts)
        cuts[(('additional/' + reason) if reason else 'simple') + '/' + reduction] += 1
        if not reason:
            counts['simple/' + reduction] += 1
        candidates.append(dict(source=name, uid=uid, logic_index=choice[0], problem=problem_id, shape=shape,
                               dtype=record['dtype'], layout=record['layout'], macro=[tile_m, tile_n, unroll],
                               reduction=reduction, assignment=state['WorkAssignment'], grid=tiles * parts,
                               workspace=parts * tiles * args[2], parts=parts, iters=iters, simple=not reason,
                               schedule_cut=reason, even=(iters % parts == 0), original_su=state['StaggerU']))
        if native:
            candidates[-1].update(writable_su=state['InternalSupportParams']['SupportCustomStaggerU'],
                                  mi=state['MatrixInstruction'], hints=[state['NonTemporalA'], state['NonTemporalB']],
                                  frame=reason in (None, 'nonzero_hint'))
    require(sum(cuts.values()) == counts['GA4'] == record['key_modes'].get('GA4', 0), 'lost GA4 key')
    return counts, cuts, candidates


def describe(candidates, *, frame=False):
    uid = Counter(item['uid'] for item in candidates)
    problems = Counter(item['problem'] for item in candidates)
    groups = {}
    for reduction in REDUCTIONS:
        items = [item for item in candidates if item['reduction'] == reduction]
        singletons = [item for item in items if uid[item['uid']] == problems[item['problem']] == 1]
        groups[reduction] = dict(keys=len(items), uids=len({row['uid'] for row in items}),
                                 problems=len({row['problem'] for row in items}), files=Counter(row['source'] for row in items),
                                 parts=Counter(str(row['parts']) for row in items),
                                 assignment=Counter(row['assignment'] for row in items),
                                 dtype=Counter(row['dtype'] for row in items), even=sum(row['even'] for row in items),
                                 singleton_both=len(singletons),
                                 singleton_files=Counter(row['source'] for row in singletons))
        if frame:
            sizes = groups[reduction]['singleton_files'].values()
            groups[reduction].update(
                singleton_capped=sum(min(count, FILE_CAP) for count in sizes),
                singleton_fixed_zero=sum(not row['writable_su'] for row in singletons),
                singleton_hints=Counter('/'.join(map(str, row['hints'])) for row in singletons),
                singleton_parts=Counter(str(row['parts']) for row in singletons),
                singleton_even=sum(row['even'] for row in singletons))
    return groups


def population(result, raw):
    """Emit the full P6.3 source frame before release cuts, file caps or any seeded draw."""
    require(sha(raw) == result['candidates_sha256'], 'changed native source rows')
    directory = 'gfx950_id75a3'
    summary = result['by_directory'][directory]
    frame = [row for row in map(parse, raw.splitlines()) if row['frame'] and
             row['source'].startswith(directory + '/Equality/')]
    uids = Counter(validate_uid(row['uid']) for row in frame)
    problems = Counter(row['problem'] for row in frame)
    selected = []
    for row in frame:
        if uids[row['uid']] == problems[row['problem']] == 1:
            source = row['source']
            require(row['reduction'] in REDUCTIONS and source.endswith('.yaml'), 'invalid source stratum')
            selected.append(dict(row, numeric_uid=str(pack.numeric(row['uid'])),
                                 logic_filter='gfx950/' + source.removesuffix('.yaml'),
                                 source_sha256=summary['files'][source]['source']))
    for reduction in REDUCTIONS:
        actual = Counter(row['source'] for row in selected if row['reduction'] == reduction)
        require(dict(actual) == summary['frame'][reduction]['singleton_files'], 'changed singleton files')
    return b''.join(map(compact, selected))


def screen(*, native=False):
    source = parse(census.OUTPUT.read_bytes())
    ga4_source = parse(ga4.OUTPUT.read_bytes())
    blocked = exclusions()
    directories, candidates = {}, []
    for directory in DIRECTORIES:
        prefix = directory + '/Equality'
        files, cuts, counts, rows = {}, Counter(), Counter(), []
        for name, record in sorted(source['files'].items()):
            if not (name.startswith(prefix + '/') and record['abi'] and record['key_modes'].get('GA4')):
                continue
            summary, refusals, controls = inspect(name, record, blocked, native=native)
            files[name] = dict(source=record['sha256'], counts=summary, first_reason=refusals)
            counts.update(summary)
            cuts.update(refusals)
            rows.extend(controls)
        reference = ga4_source['by_directory'][prefix]['abi_geometry']
        require(counts['GA4'] == sum(reference.values()) and counts['geometry'] ==
                reference.get('tree_region', 0) + reference.get('parallel_region', 0), 'GA4 geometry mismatch')
        directories[directory] = dict(files=files, counts=counts, first_reason=cuts, guarded=describe(rows),
                                      simple=describe([item for item in rows if item['simple']]))
        if native:
            frame = describe([row for row in rows if row['frame']], frame=True)
            directories[directory]['frame'] = frame
            print('Frame before/after cap', {key: (result['singleton_both'], result['singleton_capped'])
                                              for key, result in frame.items()})
        candidates.extend(rows)
        print(directory, dict(counts))
    raw = b''.join(map(compact, candidates))
    result = dict(schema='gfx950-11/removal-supply/1', by_directory=directories,
                allocation=LIMITS['allocation'], logical=strata.SPACE, ample=strata.PREFERENCE,
                exclusion_set_sizes={key: len(value) for key, value in blocked.items()},
                sources={path.name: sha(path.read_bytes()) for path in (census.OUTPUT, ga4.OUTPUT, release.EXPOSURE,
                                                                        sk_packets.EXPOSURE)},
                candidates_sha256=sha(raw), count=len(candidates),
                scope='Source model for a regenerated static USO1 launch. Not an executed roster. No labels or prices. '
                      'Only UID and problem exclusions at source; full body and symbol closure required at release.')
    if native:
        result.update(schema='gfx950-11/native-removals/1', singleton_file_cap=FILE_CAP,
                      frame='Generated USO1, writable or fixed-zero stagger, otherwise simple with actual cache hints.')
    return result, raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', action='store_true', help='P6.2: include generated fixed-zero stagger')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    parser.add_argument('--materialize', action='store_true')
    args = parser.parse_args()
    result, data = screen(native=args.native)
    output = NATIVE if args.native else OUTPUT
    save(output, compact(result), args.write)
    if args.materialize:
        directory = census.DATA / 'supply'
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / ('native.jsonl' if args.native else 'guarded.jsonl')
        save(target, data, not target.exists())
        if args.native:
            frame = population(result, data)
            target = directory / 'source-frame.jsonl'
            save(target, frame, not target.exists())
            print(sha(frame), len(frame.splitlines()), 'P6.3 source rows before binary gates and caps')
    print(sha(output.read_bytes()), result['count'], 'source candidates, variants not pooled')
    if args.ledger:
        kind = 'native' if args.native else 'removals'
        census.ledger(kind, output, 'Equality GA4 native split removals, source only, pre-draw and pre-binary')


if __name__ == '__main__':
    main()

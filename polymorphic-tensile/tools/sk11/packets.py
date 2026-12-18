#!/usr/bin/env python3
"""Usage: tools/sk11/cpu.sh packets [--write --ledger]. No device or performance data."""

import argparse
from collections import Counter
import gzip
import math
from pathlib import Path
import struct

from graph_origami.evidence import parse, require, sha, unique
from graph_origami.panel import reduced_mapping, uid_string
from perfwave9.panel import compact, problem, save, uid_number
from sk11 import census
from sk11.capture import identity


HOST = census.DATA / 'host.json.gz'
BOUND = census.DATA / 'bound.json'
REPORT = census.OUT / 'binding.json'
EXPOSED = census.OUT / 'exposed.json'
KEYS = ('uid', 'symbol', 'body', 'code', 'problem')
ARMS = ('S', 'T')
LAYOUTS = ('NN', 'NT', 'TN', 'TT')
KINDS = ('tree', 'parallel')
SEED = 'sk11-exposed-v1'
UINT = 1 << 32
HARDWARE = {'type': 'AMDGPU', 'value': {'type': 'Processor', 'value': 'gfx942'}}
PREDICATES = set('''Activation ActivationComputeType ActivationNoGuard AmaxDCheck BiasDataTypeWhiteList BiasSrcWhiteList
BufferLoadOffsetLimitCheck BufferLoadOffsetLimitCheck_Beta BufferStoreOffsetLimitCheck DataTypeE F32XdlMathOp FusedA2A
GateResidualDataTypeWhiteList GroupedGemm HighPrecisionAccumulate KernelLanguageCompatible LeadingFree0SizesGreaterOrEqual
LeadingFree1SizesGreaterOrEqual MXBlockA MXBlockB OperationIdentifierEqual PeerDCheck Sparse StridedBatched
SupportDeviceUserArguments SwizzleTensorA SwizzleTensorB TypesEqual UseBias UseE UseGateResidual UseGradient UseScaleAB
UseScaleAlphaVec UseScaleCD WorkgroupMappingXCCCheck'''.split())


def magic(iters):
    """Unsigned TL MagicDivision.hpp:magicNumberAlg2 stopping rule, with SK3 USO bit 29."""
    require(0 < iters < UINT, 'invalid divisor')
    last = UINT - 1 - UINT % iters
    for shift in range(33):
        power = UINT << shift
        quotient, remainder = divmod(power - 1, iters)
        if power > last * (iters - 1 - remainder) or shift == 32:
            return [(quotient + 1) % UINT, (quotient >= UINT - 1) << 31 | 1 << 29 | shift]
    raise AssertionError('unreachable')


def decode(line):
    case, arm, index, flags, status, *fields = line.split()
    require(arm in ARMS and status == 'OK' and flags == '111111', f'predicate or selection refusal: {case} {flags}')
    number, gsu, space, grid, reduction, count, *calls = fields
    require(gsu == '0' and reduction in KINDS and len(calls) == 8 * int(count) and count in ('1', '2'),
            'unresolved GA4 plan')
    launches = []
    for start in range(0, len(calls), 8):
        groups, height, batch, width, extra, planes, symbol, packet = calls[start:start + 8]
        data = bytes.fromhex(packet)
        require(height == batch == extra == planes == '1' and len(symbol) == 64 and len(data) % 4 == 0,
                'not a 1D dispatch')
        launches.append(dict(groups=int(groups), width=int(width), symbol=symbol, sha=sha(data),
                             raw=list(struct.unpack(f'<{len(data) // 4}I', data))))
    return (case, arm), dict(pick=int(index), uid=uid_string(int(number)), flags=flags, gsu=0, workspace=int(space),
                             grid=int(grid), reduction=reduction, budget=census.AMPLE if arm == 'S' else 0,
                             launches=launches)


def check_abi(item, layout):
    size = item['sizeMapping']
    abi = item['problemType']
    internal = item['internalArgsSupport']
    require(item['hardwarePredicate'] == HARDWARE and item['problemPredicate']['type'] == 'And', 'wrong predicate')
    names = [test['type'] for test in item['problemPredicate']['value']]
    require(set(names) == PREDICATES and len(names) == len(PREDICATES), 'unexpected predicate; rebind before use')
    require(all(abi[field] == 'Double' for field in ('aType', 'bType', 'cType', 'dType', 'computeType',
                                                     'computeInputTypeA', 'computeInputTypeB')) and
            not any(abi[field] for field in ('swizzleTensorA', 'swizzleTensorB', 'useBias', 'useE', 'useGradient',
                                             'useScaleAB', 'useScaleCD', 'useScaleAlphaVec', 'groupedGemm', 'sparse',
                                             'highPrecisionAccumulate')) and abi['stridedBatched'] and
            abi['activationType'] == 'None' and [abi['transA'], abi['transB']] == [mode == 'T' for mode in layout],
            'not stock Double')
    require(size['tileProcessingStrategy'] == 'StreamK' and size['workAssignment'] == 'StaticGrid'
            and size['globalAccumulation'] == 4 and size['globalSplitU'] == size['streamKAtomic'] == 0
            and size['workspaceSizePerElemC'] == 8 and not internal['gsu'] and internal['perTileExtraIters']
            and internal['version'] == 3 and internal['useUniversalArgs'] and not size['globalSplitUCoalesced']
            and not size['globalSplitUWorkGroupMappingRoundRobin'] and size['LocalSplitU'] == 1
            and size['clusterDim'] == [1, 1] and not size['useSubtileImpl'] and size['workGroupMappingXCCGroup'] == -1
            and size['workGroupMappingXCC'] > 0 and census.CU % size['workGroupMappingXCC'] == 0
            and size['CUOccupancy'] > 0 and item['abi']['packed'] == 184, 'not a resolved SK3 capability')


def check_call(call, symbol, groups, width, expected):
    require(call['symbol'] == symbol and (call['groups'], call['width']) == (groups, width)
            and call['raw'] == expected and call['sha'] == sha(struct.pack(f'<{len(expected)}I', *expected)),
            'wrong symbol, geometry or normalized packet')


def check_pair(row):
    recipe = row['recipe']
    size = recipe['size']
    rows, cols, batch, depth = row['shape']
    height, width, plane = size['macroTile']
    tiles = -(-rows // height) * -(-cols // width)
    iters = -(-depth // size['depthU'])
    tile_bytes = height * width * 8
    kind, split = census.native(tiles, iters, tile_bytes)
    require(batch == plane == 1 and (kind, split, tiles, iters) == (row['kind'], row['parts'], row['tiles'], row['iters'])
            and kind in KINDS and split > 1 and size['globalAccumulation'] == 4 and size['globalSplitU'] == 0
            and row['uid'] == recipe['uid'] and row['index'] == recipe['index'] and row['symbol'] == recipe['symbol_sha256']
            and row['layout'] == recipe['transA'] + recipe['transB'] and set(row['arms']) == set(ARMS), 'not a removal')
    lda, ldb = depth if recipe['transA'] == 'T' else rows, cols if recipe['transB'] == 'T' else depth
    resolved = size['workGroupMapping'] or math.ceil(math.sqrt(census.CU // 8))
    traversal = census.CU << 22 | size['workGroupMappingXCC'] << 16 | (resolved & 0xffff)
    strides = [rows, rows * cols]
    scalars = [0, 0x3ff00000, 0, 0]
    for arm in ARMS:
        entry = row['arms'][arm]
        parts = split if arm == 'S' else 1
        parallel = parts > 1 and kind == 'parallel'
        grid = tiles * parts
        space = grid * tile_bytes if parts > 1 else 0
        budget = census.AMPLE if arm == 'S' else 0
        require(entry['uid'] == row['uid'] and entry['pick'] == row['index'] and entry['flags'] == '111111'
                and entry['gsu'] == 0 and entry['workspace'] == space <= budget == entry['budget'] and entry['grid'] == grid
                and entry['reduction'] == ('parallel' if parallel else 'tree') and len(entry['launches']) == 1 + parallel,
                'endpoint drift')
        header = [1, 0, traversal, grid, rows, cols, 1, depth, 1, 0, 2, 0, lda, rows * depth % UINT,
                  ldb, cols * depth % UINT, 0 if parallel else 6, 0]
        slots = [iters, *magic(iters), iters // parts, grid, parts if parallel else tiles]
        tail = scalars + [4 if budget else 0, 0] + [4 if parallel else 3, 0] * 2 + strides * 2 + [0] * 8
        check_call(entry['launches'][0], row['symbol'], grid, row['threads'], header + slots + tail)
        if parallel:
            vector = 2 if rows * cols > 2048 and rows % 2 == 0 else 1
            groups = -(-(rows * cols) // (256 * vector))
            post = [3, 0, 4, 0, 3, 0] + scalars + strides * 3 + [rows, cols, 1, parts] + [0] * 6
            check_call(entry['launches'][1], row['helper'], groups, 256, post)
    return resolved


def bind(layout, release, source, points):
    path = release['source']
    choices = unique((tuple(shape), index) for shape, index in release['choices'])
    directory = release['directory']
    require(len(choices) == source['all_file_keys'] and len(points) == source['keys']
            and sha(compact(points)) == source['points_sha256'] and layout == source['layout'], 'different table')
    payload = release['packets']
    require(sha(payload.encode()) == release['packets_sha256'], 'packet stream changed')
    records = unique(decode(line) for line in payload.splitlines())
    counters, rows = Counter(), []
    predicates = {}
    for index, item in directory.items():
        if item['sizeMapping']['globalAccumulation'] == 4:
            check_abi(item, layout)
            predicates[index] = item['problemPredicate']
    order = [case for case, arm in records if arm == 'S']
    require(list(records) == [(case, arm) for case in order for arm in ARMS], 'unpaired stream')
    feed = {}
    for point in points:
        shape = point['shape']
        index = choices[tuple(shape)]
        item = directory[str(index)]
        number = item['solutionUid']
        size = item['sizeMapping']
        require(point['logic'] == item['libraryLogicIndex'] and number == uid_number(point['uid'])
                and [*size['macroTile'][:2], size['depthU']] == point['tile'], 'original key or tile changed')
        if point['cut'] in ('unresolved_assignment', 'batch_or_degenerate'):
            counters[point['cut']] += 1
            if point['cut'] == 'unresolved_assignment':
                require(size['tileProcessingStrategy'] == 'None' and size['globalSplitU'] == 1
                        and size['globalAccumulation'] == 2, 'unexpected non-SK serialization')
            continue
        require(str(index) in predicates, 'not serialized GA4')
        case = identity(path, shape, number)
        height, width, batch, depth = shape
        feed[case] = f"{case} {index} {number} {item['symbol']} {height} {width} {depth}\n"
        arms = {arm: records.pop((case, arm)) for arm in ARMS}
        require(all(end['pick'] == index and end['uid'] == point['uid'] and
                    end['launches'][0]['symbol'] == item['symbol'] for end in arms.values()), 'selection changed')
        counters['predicate_keys'] += 1
        if point['kind'] == 'whole':
            require(all(end['grid'] <= point['tiles'] and not end['workspace'] and len(end['launches']) == 1
                        for end in arms.values()), 'unexpected split')
            counters['native_whole'] += 1
            continue
        recipe = dict(arch='gfx942', uid=point['uid'], index=index, symbol_sha256=item['symbol'],
                      types={key: 'Double' for key in ('a', 'b', 'c', 'd', 'mi')}, transA=layout[0], transB=layout[1],
                      swizzleA=False, swizzleB=False, size=reduced_mapping(size), source='release-sizeMapping')
        helpers = arms['S']['launches'][1:]
        helper = helpers[0]['symbol'] if helpers else None
        if helper:
            require(release['helpers'][helper]['packed'] == 104, 'helper not present or ABI changed')
        row = dict(point, id=case, index=index, recipe=recipe, layout=layout, arms=arms, helper=helper,
                   problem=problem(height, width, depth), logic_file=path, threads=math.prod(size['workGroup']),
                   body=item['abi']['body'], code=item['abi']['code'], symbol=item['symbol'],
                   code_object=release['files'][release['prefix'] + '.co'],
                   predicate_sha256=sha(compact(item['problemPredicate'])))
        check_pair(row)
        counters['native_' + point['kind']] += 1
        counters['auto_wgm_7'] += size['workGroupMapping'] == 0
        counters['stored_nonzero_stagger'] += bool(size['staggerU'])
        if point['cut'] == 'validation_budget':
            counters['validation_budget_' + point['kind']] += 1
            continue
        require(point['cut'] == 'bind_' + point['kind'] and batch == 1 and
                max(height, width) * depth < UINT, 'unsupported validation row')
        counters[point['kind']] += 1
        rows.append(row)
    require(not records and sha(''.join(feed[case] for case in order).encode()) == release['input_sha256'],
            'different masked cohort')
    record = {key: release[key] for key in ('source', 'files', 'input_sha256', 'packets_sha256')}
    record.update(counts=counters, table_keys=len(choices), directory=len(directory), ga4=len(predicates),
                  predicates_sha256=sha(compact(predicates)), directory_sha256=sha(compact(directory)))
    return record, rows


def controls(values, points):
    cases = {point['uid']: point for group in points.values() for point in group if point['cut'].startswith('other_real_')}
    require(len(cases) == len(values) == 2, 'wrong control count')
    result = {}
    for label, control in values.items():
        point = cases.pop(control['uid'])
        size = control['mapping']
        require(control['shape'] == point['shape'] and control['logic'] == point['logic'] and size['globalSplitU'] == 0
                and size['globalAccumulation'] == 4 and size['workAssignment'] == 'StaticGrid' and not control['abi']['gsu']
                and control['abi']['perTileExtraIters'] and size['tileProcessingStrategy'] == 'StreamK'
                and control['predicate']['type'] == 'And' and
                {test['type'] for test in control['predicate']['value']} == PREDICATES | {'ActivationEnumWhiteList'},
                'control identity drift')
        endpoints = unique(decode(line) for line in control['packets'].splitlines())
        arms = {arm: endpoints[(label, arm)] for arm in ARMS}
        for arm, end in arms.items():
            parts = point['parts'] if arm == 'S' else 1
            parallel = parts > 1 and point['kind'] == 'parallel'
            main = end['launches'][0]
            require(end['pick'] == control['index'] and end['uid'] == control['uid'] and main['symbol'] == control['symbol']
                    and end['grid'] == main['groups'] == point['tiles'] * parts and len(end['launches']) == 1 + parallel
                    and end['workspace'] == (end['grid'] * point['tile_bytes'] if parts > 1 else 0)
                    and end['reduction'] == ('parallel' if parallel else 'tree') and
                    main['raw'][18:24] == [point['iters'], *magic(point['iters']), point['iters'] // parts,
                                            end['grid'], parts if parallel else point['tiles']], 'control refusal')
        result[label] = dict(point, arms=arms, symbol=control['symbol'], index=control['index'], table=control['table'],
                             predicate_sha256=sha(compact(control['predicate'])), refusal='outside plain Double device ABI')
    return result


def draw(rows, per_cell=8):
    used, sample, counts = set(), [], Counter()
    for row in sorted(rows, key=lambda item: sha(compact([SEED, item['id']]))):
        group = row['layout'], row['kind']
        tokens = {row[key] for key in KEYS}
        if counts[group] == per_cell or used & tokens:
            continue
        used.update(tokens)
        counts[group] += 1
        sample.append(row)
    require(all(counts[layout, kind] == per_cell for layout in LAYOUTS for kind in KINDS), 'incomplete draw')
    return sample


def run():
    raw = gzip.decompress(HOST.read_bytes())
    require(sha(raw) == 'f8f047217d9264e7457fbd811c5c3c7d877c384099a8e3d0c9fa5ae1c4ba4501', 'different masked release')
    host, other = parse(raw), parse((census.DATA / 'controls.json').read_bytes())
    source, points = parse(census.OUTPUT.read_bytes()), parse(census.ROWS.read_bytes())
    require(sha(compact(points)) == source['points_sha256'] and host['source'] == other['source'] ==
            sha(Path(__file__).with_name('pack.cpp').read_bytes()) and host['binary'] == other['binary'], 'input drift')
    releases, rows, totals = {}, [], Counter()
    for layout in LAYOUTS:
        entry = host['releases'][layout]
        path = entry['source']
        record, admitted = bind(layout, entry, source['files'][path], points[path])
        releases[layout] = record
        totals.update(record['counts'])
        rows.extend(admitted)
    require(len(rows) == len({row['id'] for row in rows}) == 3093, 'different supply')
    distinct = {kind: {key: len({row[key] for row in rows if kind in ('all', row['kind'])}) for key in KEYS}
                for kind in (*KINDS, 'all')}
    sample = dict(schema='sk11/exposed/1', seed=SEED, rows=draw(rows), status='reserved before pricing; live gate required')
    report = dict(schema='sk11/binding/1', sources=sha(census.OUTPUT.read_bytes()), host_sha256=sha(raw),
                  packer=host['binary'], pack_cpp=host['source'], files=releases, distinct=distinct, counts=totals,
                  controls=controls(other['releases'], points), predicates=sorted(PREDICATES), hardware=HARDWARE,
                  bound_sha256=sha(compact(rows)), exposed_sha256=sha(compact(sample)),
                  units='Dense Double point keys; native before validation budget, tree/parallel after. CPU only.')
    return report, rows, sample


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    report, rows, sample = run()
    print(report['counts'], report['distinct'], report['bound_sha256'], report['exposed_sha256'])
    for path, artifact in ((BOUND, rows), (EXPOSED, sample), (REPORT, report)):
        save(path, compact(artifact), args.write)
    if args.ledger:
        census.ledger('packets', REPORT, 'K2 masked full D27 predicate + endpoint selector and SK3 packet crosswalk',
                      keys=len(rows), reserved=len(sample['rows']), device=False)


if __name__ == '__main__':
    main()

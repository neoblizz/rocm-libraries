"""Usage: tools/origami_eval.py fresh [--release DIR] [--write]. CPU-only blind frame F."""

from collections import Counter
import math

import yaml

import graph_core as core
from graph_origami.evidence import (
    BASE, MEASUREMENTS, OUT, REGISTRY, ROOT, STRUCT, csv_rows, encode, parse, publish, require, sha, verified,
)
from graph_origami.panel import ALPHABET, DEFAULT_RELEASE, LOGIC, local_kernel, uid_string, validate_uid


ARCH = 'gfx1201'
FORMAT = {0: ('f32', 4), 4: ('f16', 2)}
INPUTS = (MEASUREMENTS, REGISTRY, STRUCT)
FRESH = OUT / 'fresh.json'


def numeric(uid):
    validate_uid(uid)
    result = 0
    for digit in uid[2:]:
        result = 62 * result + ALPHABET.index(digit)
    return result


def key(*parts):
    return '|'.join(map(str, (ARCH, *parts)))


def exclusions(sources, release):
    from codex_review_r2pins import metadata

    registry, struct = (parse(sources[path]) for path in (REGISTRY, STRUCT))
    macros = set(registry['identification_union']['macro_keys'] + registry['e']['macro_keys'])
    problems = set(registry['e']['problem_keys'])
    uids = set(registry['identification_union']['uids'])
    indices = set()
    for group in registry['groups']:
        for row in group['cells']:
            if row['arch'] != ARCH:
                continue
            problems.add(key(*row['problem'].split('x'), 1))
            macros.add(row['macro_key'])
            uids.update(row.get('uids', []))
            if str(row['pin']).isdigit():
                indices.add(int(row['pin']))
    for item in struct['cases']:
        problems.add(key(item['rows'], item['cols'], item['depth'], 1))
    for pin in struct['pins']:
        macros.add(key('f16', pin['height'], pin['width'], pin['step']))
        indices.add(pin['index'])
        uids.add(uid_string(int(pin['uid'])))
    columns = 'arch dtype M N K batch MT0 MT1 DU solution'.split()
    for row in csv_rows(sources[MEASUREMENTS], columns):
        if row['arch'] != ARCH:
            continue
        problems.add(key(row['M'], row['N'], row['K'], row['batch'] or 1))
        macros.add(key(row['dtype'], row['MT0'], row['MT1'], row['DU']))
        if row['solution'].isdigit():
            indices.add(int(row['solution']))
    prior = metadata(release, indices)
    uids.update(uid_string(record['solutionUid']) for record in prior.values())
    symbols = {sha(record['kernelName'].encode()) for record in prior.values()}
    return dict(problems=sorted(item for item in problems if item.startswith(ARCH + '|')),
                macros=sorted(item for item in macros if item.startswith(ARCH + '|')),
                uids=sorted(uids), indices=sorted(indices), symbols=sorted(symbols))


def equality(raw):
    document = yaml.load(raw, Loader=yaml.CSafeLoader)
    if isinstance(document, list):
        return document[4], {row['SolutionIndex']: row for row in document[5]}, document[7]
    return (document['ProblemType'], {row['SolutionIndex']: document.get('DefaultSolution', {}) | row
                                     for row in document['Solutions']}, document['ExactLogic'])


def candidates(excluded, digests):
    for path in sorted((LOGIC / ARCH / 'Equality').glob('*.yaml')):
        relative = path.relative_to(ROOT.parent).as_posix()
        raw = verified(path)
        digests[relative] = sha(raw)
        problem, solutions, exact = equality(raw)
        code = problem['DataType']
        if code not in FORMAT or code != problem['DestDataType']:
            continue
        dtype, width = FORMAT[code]
        for shape, pick in exact:
            if len(shape) != 4:
                continue
            rows, cols, batch, depth = shape
            if batch != 1 or min(rows, cols) < 64 or depth < 64 or depth % 16:
                continue
            if 2 * rows * cols * depth < 2**27 or width * (rows * cols + (rows + cols) * depth) > 768 * 2**20:
                continue
            state = solutions[pick[0]]
            if state['GlobalSplitU'] != 1 or not state['WorkGroupMapping'] or state['WorkGroupMappingXCC'] < 1:
                continue
            if state['StaggerUMapping'] not in (0, 1) or not state['BufferLoad'] or not state['BufferStore']:
                continue
            macro = key(dtype, state['MacroTile0'], state['MacroTile1'], state['DepthU'])
            shape_id = key(rows, cols, depth, batch)
            uid = validate_uid(state['SolutionUID'])
            if macro in excluded['macros'] or shape_id in excluded['problems'] or uid in excluded['uids']:
                continue
            yield dict(problem=shape_id, macro=macro, uid=uid, dtype=dtype, source=relative,
                       source_index=pick[0], shape=[rows, cols, depth, batch],
                       transA='T' if problem['TransposeA'] else 'N', transB='T' if problem['TransposeB'] else 'N')


def case_for(item, kernel):
    size = kernel['size']
    rows, cols, depth, batch = item['shape']
    height, width = size['macroTile'][:2]
    count = core.effective_su(size['staggerU'], size['staggerStrideShift'], depth,
                              size['depthU'], 1, size['PrefetchGlobalRead'])
    axis = core.tiles_along(size['staggerUMapping'], core.ceil_div(rows, height), core.ceil_div(cols, width), batch)
    starts = min(count, axis)
    require(kernel['uid'] == item['uid'] and kernel['transA'] == item['transA'] and kernel['transB'] == item['transB']
            and key(item['dtype'], height, width, size['depthU']) == item['macro'], 'Equality/release mismatch')
    dtype = item['dtype']
    require(all(kernel['types'][field] == {'f16': 'Half', 'f32': 'Float'}[dtype] for field in 'abcd'),
            'different compiled problem')
    require(size['globalSplitU'] == 1 and size['workGroupMapping'] and size['workGroupMappingXCC'] > 0
            and size['staggerUMapping'] in (0, 1) and size['BufferLoad'] and size['BufferStore'], 'automatic launch')
    cell = dict(arch=ARCH, M=rows, N=cols, K=depth, batch=batch, MT0=height, MT1=width, DU=size['depthU'],
                dtype=dtype, dtypeB=dtype, GSU=1, layoutA='natural', transA=item['transA'], transB=item['transB'])
    return dict(id='F-' + sha(encode(item))[:12], uid=kernel['uid'], source_index=kernel['index'],
                cohort='F', case='su_removal', family='active' if starts > 1 else 'inactive', starts=starts,
                edit_id='uso1', base='', edit='add_node(USO,mode=1)', cell=cell, evidence='pinned',
                floor_source='repeat', refusal=None, equality=item)


def build(release=DEFAULT_RELEASE):
    from codex_review_library import read
    from codex_review_r2pins import metadata

    sources = {name: verified(name) for name in INPUTS}
    excluded = exclusions(sources, release)
    digests = {name: sha(raw) for name, raw in sources.items()}
    eligible = sorted(candidates(excluded, digests), key=lambda item: sha(encode(item)))
    require(eligible, 'no eligible Equality problems')
    inverse_file = release / 'TensileLiteLibrary_lazy_gfx1201_UidMapping.dat.zlib'
    inverse = read(inverse_file)
    entries = metadata(release, {inverse[numeric(item['uid'])] for item in eligible})
    rows, kernels, attempts = [], {}, []
    count, used = Counter(), set()
    for item in eligible:
        uid = item['uid']
        index = inverse[numeric(uid)]
        kernel = local_kernel(entries[index])
        skip = ('exposed_index' if index in excluded['indices'] else
                'exposed_symbol' if kernel['symbol_sha256'] in excluded['symbols'] else
                'duplicate_problem' if item['problem'] in used else 'uid_cap' if count[uid] >= 2 else None)
        attempts.append(dict(candidate=item, index=index, symbol_sha256=kernel['symbol_sha256'], excluded=skip))
        if skip:
            continue
        rows.append(case_for(item, kernel))
        kernels[uid] = kernel
        count[uid] += 1
        used.add(item['problem'])
    strata = Counter(row['family'] for row in rows)
    require(set(strata) == {'active', 'inactive'}, 'no blind control or treatment')
    widths = {name: .003 * math.sqrt(145 / size) for name, size in dict(strata, full=len(rows)).items()}
    return dict(schema='graph-origami/fresh/1', revision=BASE, sha256=digests, calibration=[],
                uid_mapping_sha256=sha(inverse_file.read_bytes()), exclusions=excluded,
                eligible_before_caps=len(eligible), attempts=attempts, strata=strata,
                planning_half_width=widths,
                planning_gap={name: width * (1 + .841621 / 1.959964) for name, width in widths.items()},
                kernels=kernels, rows=rows)


def fresh(release, write):
    document = build(release or DEFAULT_RELEASE)
    publish(FRESH, encode(document), write)
    print('F', document['strata'], len(document['kernels']), 'UIDs, planning gaps', document['planning_gap'])

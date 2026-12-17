"""Usage: tools/origami_eval.py panel [--write] [--release DIR]. CPU identity audit only."""

from collections import Counter, defaultdict
from pathlib import Path
import re

import yaml

from graph_origami.evidence import (
    BASE, FRAME, M4, MEASUREMENTS, REGISTRY, ROOT, STRUCT, csv_rows, parse, require, sha,
    unique, verified,
)


DEFAULT_RELEASE = Path.home() / 'pt-build/gfx1201/release/Tensile/library/gfx1201'
LOGIC = ROOT.parent / 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full'
DTYPES = ('Float', 'Double', 'ComplexFloat', 'ComplexDouble', 'Half', 'Int8x4', 'Int32',
          'BFloat16', 'Int8', 'Int64', 'XFloat32', 'Float8_fnuz', 'BFloat8_fnuz',
          'Float8BFloat8_fnuz', 'BFloat8Float8_fnuz', 'Float8', 'BFloat8')
TOKENS = ('f32', 'f64', 'c64', 'c128', 'f16', 'i8x4', 'i32', 'bf16', 'i8', 'i64', 'xf32',
          'fp8', 'bf8', 'fp8', 'bf8', 'fp8', 'bf8')
MIXED = {13: (11, 12), 14: (12, 11), 17: (15, 16), 18: (16, 15)}
ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
GEOMETRY = ('MT0', 'MT1', 'DU')
SHAPE = ('M', 'N', 'K', 'batch')
E_FIELDS = ('mid case edit_id edit base_edit arch dtype dtypeB transA transB shape M N K batch '
            'selection solution MT0 MT1 DU PGR WGM SU shift mapping GSU_inc SU_eff_override '
            'layoutA bpe_d ws_bpe occupancy noise_kind valid exclude').split()
NULL_PREFIX = ('measured', 'median |null', 'cost-window null', 'source SD of N/A')


def uid_string(value):
    require(type(value) is int and 0 < value < 2**64, 'invalid numeric UID')
    digits = ''
    while value:
        value, rem = divmod(value, 62)
        digits = ALPHABET[rem] + digits
    return '0u' + digits


def validate_uid(value):
    require(isinstance(value, str) and re.fullmatch('0u[1-9A-Za-z][0-9A-Za-z]{0,10}', value),
            'invalid base62 UID')
    number = 0
    for digit in value[2:]:
        number = number * 62 + ALPHABET.index(digit)
    require(uid_string(number) == value, 'noncanonical UID')
    return value


def reduced_mapping(size):
    """SizeMapping from Contractions.py; keep fields needed by either endpoint, not names."""
    keys = ('macroTile depthU matrixInstruction LocalSplitU WaveGroup WavefrontSize waveNum '
            'CUOccupancy workGroupMapping workGroupMappingXCC workGroupMappingXCCGroup '
            'staggerU staggerStrideShift staggerUMapping globalSplitU globalSplitUCoalesced '
            'globalSplitUWorkGroupMappingRoundRobin globalAccumulation workspaceSizePerElemC '
            'grvwA grvwB gwvwD VectorWidthA VectorWidthB customMainLoopScheduling useSubtileImpl '
            'DirectToVgprA DirectToVgprB DirectToLdsA DirectToLdsB PrefetchGlobalRead '
            'BufferLoad BufferStore OneLDSBuffer SourceSwap UnrollMajorLDSA UnrollMajorLDSB '
            'enableLDSTrA enableLDSTrB PrefetchGL2 PrefetchLocalRead HalfPLR TDMInst TDMFuse '
            'Multicast adaptiveGemm hasTemporalHint temporalHintA temporalHintB temporalHintD '
            'nonTemporalA nonTemporalB NonTemporalD clusterDim').split()
    return {key: size[key] for key in keys}


def local_kernel(record):
    problem = record['problemType']
    size = record['sizeMapping']
    require(size['tileProcessingStrategy'] == 'None' and size['workAssignment'] == 'StaticGrid',
            'not a DP incumbent')
    types = {key: problem[key + 'Type'] for key in 'abcd'}
    types['mi'] = ('XFloat32' if problem['f32XdlMathOp'] == 'XFloat32'
                   else problem['computeInputTypeA'])
    return dict(arch='gfx1201', index=record['index'], uid=uid_string(record['solutionUid']),
                source='release-sizeMapping', symbol_sha256=sha(record['kernelName'].encode()),
                types=types, transA='T' if problem['transA'] else 'N',
                transB='T' if problem['transB'] else 'N', swizzleA=problem['swizzleTensorA'],
                swizzleB=problem['swizzleTensorB'], size=reduced_mapping(size))


def logic_solution(raw, index, shape):
    """Read one entry, without materializing the entire multi-MB ExactLogic table."""
    before, body = raw.decode().split('\nSolutions:\n', 1)
    solutions, exact = body.split('\nExactLogic:\n', 1)
    solutions = re.split(r'(?m)^\w+:', solutions, 1)[0]
    needle = re.compile(rf'^[- ] SolutionIndex: {index}$', re.M)
    hits = [item for item in re.split(r'(?m)^(?=- )', solutions) if needle.search(item)]
    require(len(hits) == 1, f'nonunique solution {index}')
    dims = ', '.join(str(value) for value in shape)
    require(re.search(rf'^- - \[{dims}(?:,|\]).*\n  - \[{index},', exact, re.M),
            f'missing ExactLogic {shape} -> {index}')
    head = yaml.load(before, Loader=yaml.CSafeLoader)
    entry, = yaml.load(hits[0], Loader=yaml.CSafeLoader)
    require(entry['SolutionIndex'] == index, 'wrong source index')
    return head['DefaultSolution'] | entry, head['ProblemType']


def logic_kernel(frozen, raw, name):
    index = int(frozen['solution'])
    shape = tuple(int(frozen[key]) for key in ('M', 'N', 'B', 'K'))
    state, problem = logic_solution(raw, index, shape)
    code = int(frozen['pt_DataType'])
    left, right = (int(frozen['pt_DataType' + key] or code) for key in 'AB')
    left, right = MIXED.get(left, (left, right))
    dest = int(frozen['pt_DestDataType'] or left)
    require(problem['DataType'] == code and problem['DestDataType'] == dest, 'wrong logic type')
    require(not state.get('SpaceFillingAlgo'), 'unsupported space-filling WGM')
    compute = 10 if frozen['pt_F32XdlMathOp'] == '10' else int(problem.get('MacDataTypeA', code))
    if compute in MIXED:
        compute = MIXED[compute][0]
    types = dict(a=DTYPES[left], b=DTYPES[right], c=DTYPES[dest], d=DTYPES[dest], mi=DTYPES[compute])
    size = dict(macroTile=[state['MacroTile0'], state['MacroTile1'], 1],
                depthU=state['DepthU'], matrixInstruction=state['MatrixInstruction'],
                WaveGroup=state['MIWaveGroup'], waveNum=state['NumThreads'] // state['WavefrontSize'],
                CUOccupancy=state.get('CUOccupancy', -1), clusterDim=state.get('ClusterDim', [1, 1]),
                workGroupMapping=state['WorkGroupMapping'], workGroupMappingXCC=state['WorkGroupMappingXCC'],
                workGroupMappingXCCGroup=state['WorkGroupMappingXCCGroup'], staggerU=state['StaggerU'],
                staggerStrideShift=state.get('_staggerStrideShift', 0), staggerUMapping=state['StaggerUMapping'],
                globalSplitU=state['GlobalSplitU'], globalSplitUCoalesced=state['GlobalSplitUCoalesced'],
                globalSplitUWorkGroupMappingRoundRobin=state['GlobalSplitUWorkGroupMappingRoundRobin'],
                globalAccumulation={None: 0, 'SingleBuffer': 1, 'MultipleBuffer': 2,
                                    'MultipleBufferSingleKernel': 3}[state.get('_GlobalAccumulation')],
                workspaceSizePerElemC=int(frozen['ws_bpe']), grvwA=state['GlobalReadVectorWidthA'],
                grvwB=state['GlobalReadVectorWidthB'], gwvwD=state['StoreVectorWidth'],
                customMainLoopScheduling=state.get('UseCustomMainLoopSchedule', 0),
                useSubtileImpl=state.get('UseSubtileImpl', False), OneLDSBuffer=bool(state['1LDSBuffer']),
                adaptiveGemm=state.get('AdaptiveGemm', 0), hasTemporalHint=state.get('_HasTemporalHint', False),
                nonTemporalA=state['NonTemporalA'], nonTemporalB=state['NonTemporalB'])
    for key in ('LocalSplitU WavefrontSize VectorWidthA VectorWidthB DirectToVgprA DirectToVgprB '
                'DirectToLdsA DirectToLdsB PrefetchGlobalRead BufferLoad BufferStore SourceSwap '
                'UnrollMajorLDSA UnrollMajorLDSB PrefetchLocalRead NonTemporalD').split():
        size[key] = state[key]
    for key in 'ABD':
        size['temporalHint' + key] = state.get('TemporalHint' + key, 0)
    for key in ('enableLDSTrA', 'enableLDSTrB', 'PrefetchGL2', 'HalfPLR', 'TDMInst', 'TDMFuse', 'Multicast'):
        size[key] = state.get(key, 0)
    arch = {'aquavanjaram': 'gfx942', 'gfx950': 'gfx950'}[frozen['arch']]
    return dict(arch=arch, index=index, uid=validate_uid(state['SolutionUID']),
                source=name, types=types, transA='T' if problem['TransposeA'] else 'N',
                transB='T' if problem['TransposeB'] else 'N', swizzleA=problem.get('SwizzleTensorA', False),
                swizzleB=problem.get('SwizzleTensorB', False), size=reduced_mapping(size))


def audit_identity(row, kernel):
    size = kernel['size']
    tile = (*size['macroTile'][:2], size['depthU'])
    require(tile == tuple(int(row[key]) for key in GEOMETRY), f"{row['mid']}: tile mismatch")
    for key in ('arch', 'transA', 'transB'):
        require(row[key] == kernel[key], f"{row['mid']}: wrong {key}")
    for tensor, token in [('a', row['dtype']), ('b', row['dtypeB'] or row['dtype'])]:
        require(TOKENS[DTYPES.index(kernel['types'][tensor])] == token, f"{row['mid']}: wrong {tensor}")
    for field, mapping in [('PGR', 'PrefetchGlobalRead'), ('WGM', 'workGroupMapping'),
                           ('SU', 'staggerU'), ('mapping', 'staggerUMapping'), ('shift', 'staggerStrideShift')]:
        if row[field]:
            require(int(row[field]) == size[mapping], f"{row['mid']}: inconsistent {field}")


def test_groups(rows, registry, panel):
    """No calibration here. Test the independently registered exclusion keys as well."""
    ids = registry['identification_union']
    e_keys = registry['e']
    struct_ids = [pin for pin in panel['pins'] if pin['index'] in {
        case['index'] for case in panel['cases'] if case['role'] == 'id'}]
    struct_keys = {f"gfx1201|f16|{pin['height']}|{pin['width']}|{pin['step']}" for pin in struct_ids}
    struct_uids = {uid_string(int(pin['uid'])) for pin in struct_ids}
    tested = defaultdict(set)
    for row in rows:
        study = row['cohort']
        if study == 'M4':
            require(row['uid'] in tested['E'], 'M4 expected to overlap E')
            continue
        cell = row['cell']
        macro = '|'.join(str(cell[key]) for key in ('arch', 'dtype', *GEOMETRY))
        solution = f"{cell['arch']}|{cell['dtype']}|{row['source_index']}"
        require(macro not in ids['macro_keys'] and solution not in ids['solution_keys']
                and row['uid'] not in ids['uids'], f"ID overlap: {row['id']}")
        if study == 'STRUCT':
            require(macro not in struct_keys and macro not in e_keys['macro_keys']
                    and solution not in e_keys['solution_keys'] and row['uid'] not in struct_uids
                    and row['uid'] not in tested['E'], 'STRUCT leakage')
        if row['uid']:
            tested[study].add(row['uid'])
    return {name: len(keys) for name, keys in tested.items()}


def build(release=DEFAULT_RELEASE):
    from codex_review_r2pins import metadata

    sources = {}

    def source(name):
        raw = verified(name)
        sources[str(name)] = sha(raw)
        return raw

    frame = list(csv_rows(source(FRAME)))
    registry = parse(source(REGISTRY))
    panel = parse(source(STRUCT))
    m4 = list(csv_rows(source(M4)))
    ledger = unique((row['mid'], row) for row in csv_rows(source(MEASUREMENTS), E_FIELDS))
    require(len(frame) == len({row['mid'] for row in frame}) == 305, 'E cardinality')
    cases = [row for row in panel['cases'] if row['role'] == 'test']
    require(len(cases) == 22 and len(m4) == 3, 'panel cardinality')
    pins = {int(row['solution']) for row in frame if row['arch'] == 'gfx1201' and row['solution']}
    pins.update(row['index'] for row in cases)
    id_pins = {int(cell['pin']) for group in registry['groups'] if group['id'] not in ('m4', 'm2-probe-only')
               for cell in group['cells'] if cell['arch'] == 'gfx1201'}
    id_pins.update(case['index'] for case in panel['cases'] if case['role'] == 'id')
    records = metadata(release, pins | id_pins)
    local = {index: local_kernel(records[index]) for index in pins}
    for field in ('solutionUid', 'kernelName'):
        require({records[index][field] for index in id_pins}.isdisjoint(
            records[index][field] for index in pins), f'ID/test {field} alias')
    remote = {}
    plans = {}
    for arch, folder in [('gfx942', 'aquavanjaram'), ('gfx950', 'gfx950')]:
        plan = unique((row['cell'], row) for row in csv_rows(source(f'data/feature_enable_p2_frozen_{arch}.csv')))
        for item in frame:
            if item['arch'] != arch:
                continue
            name = ledger[item['mid']]['shape'].split('cell')[-1]
            if (arch, name) in remote:
                continue
            frozen = plan[name]
            file = LOGIC / folder / frozen['group'] / frozen['file']
            raw = verified(file)
            path = str(file.relative_to(ROOT.parent))
            sources[path] = sha(raw)
            remote[arch, name] = logic_kernel(frozen, raw, path)
            plans[arch, name] = frozen
    queue = parse(source('data/codex_ws_plan.json'))
    rows = []
    for item in frame:
        row = ledger[item['mid']]
        for field in ('case', 'arch', 'edit_id', 'solution', 'dtype', *SHAPE, *GEOMETRY):
            require(row[field] == item[field], f'E join failed: {field}')
        require(row['valid'] == 'yes' and not row['exclude'], f"invalid E row {row['mid']}")
        cell = {key: int(row[key]) for key in (*SHAPE, *GEOMETRY)}
        cell.update({key: row[key] for key in ('arch', 'transA', 'transB', 'dtype')})
        cell.update(dtypeB=row['dtypeB'] or row['dtype'], layoutA=row['layoutA'] or 'natural',
                    GSU=int(row['GSU_inc'] or 1))
        for key in ('SU', 'mapping', 'shift', 'PGR', 'WGM', 'SU_eff_override', 'ws_bpe', 'occupancy'):
            if row[key]:
                cell[key] = int(row[key])
        index = row['solution']
        kernel = None
        if row['arch'] == 'gfx1201':
            if index:
                kernel = local[int(index)]
        else:
            name = row['shape'].split('cell')[-1]
            kernel = remote[row['arch'], name]
            frozen = plans[row['arch'], name]
            require(all(row[key] == frozen[key] for key in ('M', 'N', 'K'))
                    and row['batch'] == frozen['B'] and cell['GSU'] == int(frozen['gsu_eff']), 'plan join')
            if index.startswith('ws-'):
                arms = queue[name]['arms']
                require(index == 'ws-cell' + name and arms['A']['uid'] == kernel['uid'], 'WS UID')
                require(arms['Q']['grid'] == arms['S']['grid'] and arms['Q']['parts'] == arms['S']['parts'],
                        'queue contrast')
                cell.update(queue_grid=arms['Q']['grid'], queue_parts=arms['Q']['parts'])
            else:
                require(index == frozen['solution'], 'source solution changed')
                cell.update(planned_grid=int(frozen['sk_grid']), planned_reduction=frozen['reduction'])
        synthetic = row['edit_id'] == 'uso_q4' and index == '10793'
        if synthetic:
            require(all(cell[field] == 1 for field in GEOMETRY), 'expected synthetic wvSplitK')
        elif kernel:
            audit_identity(row, kernel)
        refusal = ('substitution' if item['family'] == 'kernel_substitution' else
                   'synthetic_geometry' if synthetic else
                   'unknown_incumbent' if not kernel else None)
        rows.append(dict(id=row['mid'], cohort='E', family=item['family'], case=row['case'],
                         edit_id=row['edit_id'], base=row['base_edit'], edit=row['edit'], cell=cell,
                         uid=kernel['uid'] if kernel else None, source_index=kernel['index'] if kernel else None,
                         evidence=row['selection'], refusal=refusal,
                         floor_source=('qualification_sd' if row['noise_kind'].startswith('source SD of N/A')
                                       else 'repeat' if row['noise_kind'].startswith(NULL_PREFIX) else None)))
    for case in cases:
        kernel = local[case['index']]
        pin, = (entry for entry in panel['pins'] if entry['index'] == case['index'])
        require(uid_string(int(pin['uid'])) == kernel['uid'] and pin['symbol_sha256'] == kernel['symbol_sha256'],
                'STRUCT physical identity')
        cap = case['family'] == 'cap'
        edit = 'set(StaggerU=2)' if cap else f"add_node(SummationSplit,g={case['parts']},GSUC=0,GA=2)"
        rows.append(local_case('STRUCT', case['name'], case['family'], case['rows'], case['cols'],
                               case['depth'], kernel, 2 if cap else 1, edit))
    for case in m4:
        rows.append(local_case('M4', case['name'], 'cap', case['N_out'], case['tokens'], case['K'],
                               local[int(case['solution_index'])], 2, 'set(StaggerU=2)'))
    kernels = unique((kernel['uid'], kernel) for kernel in [*local.values(), *remote.values()])
    require(len(set(row['id'] for row in rows)) == len(rows), 'duplicate row id')
    counts = test_groups(rows, registry, panel)
    return dict(schema='polymorphic-tensile/origami-panel/1', revision=BASE, sources=sources,
                calibration=[], local_id_pins=sorted(id_pins), unique_uids=counts, kernels=kernels, rows=rows,
                refusals=Counter(row['refusal'] for row in rows if row['refusal']))


def local_case(cohort, name, family, rows, cols, depth, kernel, mode, edit):
    size = kernel['size']
    cell = dict(arch='gfx1201', M=int(rows), N=int(cols), K=int(depth), batch=1, dtype='f16',
                dtypeB='f16', transA='T', transB='N', MT0=size['macroTile'][0], MT1=size['macroTile'][1],
                DU=size['depthU'], GSU=1, layoutA='natural')
    return dict(id=name, cohort=cohort, family=family, case=family, base=f'add_node(USO,mode={mode})',
                edit=edit, edit_id=family, cell=cell, source_index=kernel['index'], uid=kernel['uid'],
                evidence='pinned', refusal=None, floor_source='repeat')

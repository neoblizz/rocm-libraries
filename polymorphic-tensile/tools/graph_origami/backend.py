"""Usage: tools/origami_eval.py freeze. One analytical cost per closed endpoint; never rank."""

from functools import lru_cache
import math
import os
from pathlib import Path
import sys

import graph_core as core
from graph_origami.evidence import BASE, OUT, encode, git, parse, require, sha
from graph_origami.panel import DTYPES, GEOMETRY, SHAPE, TOKENS, validate_uid


PANEL_REV = 'c2e60383af6'
HARDWARE = parse((OUT / 'constants.json').read_bytes())['profiles']
TREES = ('shared/origami', 'bindings/python/rocm-origami')
MAX_WORKSPACE = 2**64 - 1
MODE = {'static': 3, 'queue': 4, 'hybrid': 5}
STATIC_FIELDS = ('arch', 'transA', 'transB', 'dtype', 'dtypeB', *GEOMETRY, *SHAPE)


def clean_environment():
    require(not any(key.startswith(('ANALYTICAL_GEMM_', 'ORIGAMI_')) for key in os.environ),
            'use a clean process without Origami overrides')


@lru_cache(maxsize=2)
def binding(revision=BASE):
    clean_environment()
    import origami
    from origami import _pyorigami

    library = Path(_pyorigami.__file__).resolve()
    root = library.parents[2]
    require(library.parent == root / 'py/origami', 'use the isolated build from build.sh')
    require((root / 'trees').read_text().splitlines() == [git('rev-parse', f'{revision}:{tree}') for tree in TREES],
            'wrong Origami source tree')
    artifacts = (root / 'artifacts.sha256').read_text().splitlines()
    expected = {path for path in library.parent.glob('*.py')} | {library}
    for line in artifacts:
        digest, name = line.split('  ')
        path = root / 'py' / name
        require(path in expected and sha(path.read_bytes()) == digest, 'unverified binding file')
        expected.remove(path)
    require(not expected, 'incomplete binding manifest')
    return origami


def bind(kernel, regime, *, revision=BASE):
    """Bind the requested physical incumbent before applying (and never during) edits."""
    validate_uid(kernel['uid'])
    require(type(kernel['index']) is int and kernel['index'] >= 0, 'missing solution index')
    for field in ('arch', 'transA', 'transB'):
        require(regime[field] == kernel[field], f'wrong {field} for incumbent')
    for operand, field in [('a', 'dtype'), ('b', 'dtypeB')]:
        require(regime[field] == TOKENS[DTYPES.index(kernel['types'][operand])], f'wrong {field}')
    size = kernel['size']
    require(tuple(regime[field] for field in GEOMETRY) == (*size['macroTile'][:2], size['depthU']),
            'incumbent tile mismatch')
    for field in (*SHAPE, *GEOMETRY, 'GSU'):
        require(type(regime[field]) is int and regime[field] > 0, f'invalid {field}')
    cell = dict(regime)
    for field, name in [('SU', 'staggerU'), ('mapping', 'staggerUMapping'), ('shift', 'staggerStrideShift'),
                        ('WGM', 'workGroupMapping'), ('PGR', 'PrefetchGlobalRead')]:
        require(cell.setdefault(field, size[name]) == size[name], f'incumbent {field} mismatch')
    if size['globalSplitU'] > 0:
        require(cell['GSU'] == size['globalSplitU'], 'GSU differs before closure')
    cell.update(GA=size['globalAccumulation'], GSUC=int(size['globalSplitUCoalesced']),
                GSUWGMRR=int(size['globalSplitUWorkGroupMappingRoundRobin']))
    cell.setdefault('occupancy', max(1, size['CUOccupancy']))
    cell.setdefault('ws_bpe', size['workspaceSizePerElemC'])
    api = binding(revision)
    cell.setdefault('bpe_d', api.datatype_to_bits(getattr(api.data_type_t, kernel['types']['d'])) // 8)
    return cell


def close(kernel, regime, base_edit, edit, graph, *, revision=BASE):
    """Reuse the canonical requested/effective layers. Never allow a substitution edge to pick a kernel."""
    before_ops = core.parse_edit(base_edit) if isinstance(base_edit, str) else base_edit
    after_ops = core.parse_edit(edit) if isinstance(edit, str) else edit
    for _, args, _ in [*before_ops, *after_ops]:
        require('KernelSubstitution' not in args, 'kernel substitution forbidden')
    start = bind(kernel, regime, revision=revision)
    before, reference_trace, refused = core.apply_edit(start, before_ops, graph)
    require(not refused, f'reference gate: {refused}')
    after, trace, refused = core.apply_edit(before, after_ops, graph)
    require(not refused, f'edit gate: {refused}')
    for key in STATIC_FIELDS:
        require(start[key] == before[key] == after[key], f'not a fixed-incumbent edit: {key}')
    return before, after, reference_trace, trace


def resolved_stagger(cell):
    if (cell['SU'] and cell.get('SU_eff_override') is not None
            and tuple(cell['SU_eff_at']) == core._su_sig(cell)):
        return cell['SU_eff_override']
    return core.effective_su(cell['SU'], cell['shift'], cell['K'], cell['DU'], cell['GSU'], cell['PGR'])


def cache_hint(size, operand):
    if size['hasTemporalHint']:
        return 4 if size['temporalHint' + operand] in ((1,) if operand == 'D' else (1, 3)) else 0
    return size['NonTemporalD' if operand == 'D' else 'nonTemporal' + operand]


def arguments(kernel, cell):
    """Serializable problem_t/config_t/hardware_t constructor inputs, not a search space."""
    size = kernel['size']
    group = size['WaveGroup']
    is_sk = cell.get('TPS') == 'SK'
    problem = dict(size=[cell[key] for key in ('M', 'N', 'K')], batch=cell['batch'], num_cus=0,
                   contention_unknown=False, a_transpose=cell['transA'], b_transpose=cell['transB'],
                   uniform_summation_order=bool(cell.get('uso')),
                   **{name + '_dtype': value for name, value in kernel['types'].items()})
    matrix = size['matrixInstruction'][:3]
    if not any(matrix):
        matrix = [1, 1, 64]
    require(len(matrix) == 3 and min(matrix) > 0, 'invalid MI')
    config = dict(mt=[cell[key] for key in GEOMETRY], mi=matrix,
                  hand_optimized_main_loop=size['customMainLoopScheduling'] > 0,
                  subtile=bool(size['useSubtileImpl']), occupancy=cell['occupancy'],
                  workgroup_mapping=cell['WGM'], workspace_size=MAX_WORKSPACE,
                  workspace_size_per_elem_c=cell['ws_bpe'], stream_k=MODE[cell['WA']] if is_sk else 0,
                  grvw_a=size['grvwA'], grvw_b=size['grvwB'], gwvw_d=size['gwvwD'],
                  vector_width_a=size['VectorWidthA'], vector_width_b=size['VectorWidthB'],
                  cluster_dim=[*size['clusterDim'][:2], 1],
                  **{'cache_hints_' + key.lower(): cache_hint(size, key) for key in 'ABD'})
    tensile = dict(depth_u=cell['DU'], global_split_u=cell['GSU'], local_split_u=size['LocalSplitU'],
                   global_accumulation=4 if cell['GA'] == 'PartialsBuffer' else cell['GA'],
                   global_split_u_coalesced=bool(cell['GSUC']),
                   global_split_u_wgm_round_robin=bool(cell['GSUWGMRR']),
                   wave_num=size['waveNum'], wavefront_size=size['WavefrontSize'],
                   wave_group_m=group[0], wave_group_n=group[1], prefetch_global_read=cell['PGR'],
                   workgroup_mapping_xcc=size['workGroupMappingXCC'],
                   workgroup_mapping_xcc_group=size['workGroupMappingXCCGroup'],
                   buffer_load=bool(size['BufferLoad']), buffer_store=bool(size['BufferStore']),
                   one_lds_buffer=bool(size['OneLDSBuffer']), source_swap=bool(size['SourceSwap']),
                   tdm_inst=size['TDMInst'], tdm_fuse=size['TDMFuse'], prefetch_gl2=size['PrefetchGL2'],
                   prefetch_local_read=size['PrefetchLocalRead'], half_plr=size['HalfPLR'],
                   multicast=bool(size['Multicast']), adaptive_gemm=size['adaptiveGemm'])
    for operand in 'AB':
        suffix = operand.lower()
        tensile['direct_to_vgpr_' + suffix] = bool(size['DirectToVgpr' + operand])
        tensile['direct_to_lds_' + suffix] = bool(size['DirectToLds' + operand])
        tensile['unroll_major_lds_' + suffix] = int(size['UnrollMajorLDS' + operand])
        tensile['lds_transpose_read_' + suffix] = bool(size['enableLDSTr' + operand])
        tensile['swizzle_' + suffix] = bool(kernel['swizzle' + operand])
    for operand in 'ABD':
        tensile['temporal_hint_' + operand.lower()] = size['temporalHint' + operand] if size['hasTemporalHint'] else -1
    return dict(arch=cell['arch'], hardware=HARDWARE[cell['arch']], problem=problem, config=config, tensile=tensile)


def native(spec, *, revision=BASE):
    api = binding(revision)
    hardware = api.get_hardware_for_arch(getattr(api.architecture_t, spec['arch']), **spec['hardware'])
    problem, config = api.problem_t(), api.config_t()
    for key, value in spec['problem'].items():
        if key.endswith('_dtype'):
            value = getattr(api.data_type_t, value)
        elif key.endswith('_transpose'):
            value = getattr(api.transpose_t, value)
        elif key == 'size':
            value = api.dim3_t(*value)
        setattr(problem, key, value)
    config.prediction_mode = api.prediction_modes_t.estimation
    config.grid_selection = api.grid_selection_t.k_split_aware
    for key, value in spec['config'].items():
        setattr(config, key, api.dim3_t(*value) if key in ('mt', 'mi', 'cluster_dim') else value)
    tensile = config.tensile()
    for key, value in spec['tensile'].items():
        if key in ('buffer_load', 'buffer_store'):
            require(value is True, f'{key} differs from unbound native default')
            continue
        setattr(tensile, key, value)
    return problem, hardware, config


def valid_cost(cost):
    return type(cost) in (int, float) and math.isfinite(cost) and 0 < cost < sys.float_info.max


def launch(cell, kernel, context):
    """Contrast requested geometry with the stock estimator's actual context, not its input struct."""
    is_sk = cell.get('TPS') == 'SK'
    expected = (cell.get('sk_grid', cell.get('planned_grid')) if is_sk
                else context.num_output_tiles * cell['GSU'])
    reduction = context.reduction_strategy.name.lower() if is_sk else None
    wanted = cell.get('planned_reduction') if is_sk and cell['WA'] == 'static' else None
    size = kernel['size']
    flags = []
    if not is_sk and cell['GSU'] > 1:
        flags.append('dp_gsu_unmodeled')
    if expected is None:
        flags.append('grid_unverified')
    elif expected != context.num_wgs:
        flags.append('grid_differs')
    if is_sk and wanted and wanted != reduction:
        flags.append('reduction_differs')
    if is_sk and cell['WA'] != 'static':
        flags.append('queue_or_hybrid_unverified')
    if context.wgm.wgm != cell['WGM']:
        flags.append('wgm_differs')
    if size['workGroupMappingXCC'] != context.wgm.wgmxcc:
        flags.append('xcc_differs')
    if size['workGroupMappingXCCGroup'] > 0 and size['workGroupMappingXCCGroup'] != context.wgm.wgmxccchunk:
        flags.append('xcc_group_differs')
    if cell['arch'] == 'gfx1201' and size['globalSplitU'] == -1:
        flags.append('reference_auto_gsu')
    if size['CUOccupancy'] <= 0 and cell['occupancy'] == 1:
        flags.append('occupancy_floor')
    return dict(grid=context.num_wgs, expected_grid=expected, split=context.splitting_factor,
                reduction=reduction, expected_reduction=wanted, wgm=context.wgm.wgm,
                xcc=context.wgm.wgmxcc, chunk=context.wgm.wgmxccchunk, flags=flags)


def endpoint(kernel, cell):
    spec = arguments(kernel, cell)
    result = dict(input_sha256=sha(encode(spec)), effective_su=resolved_stagger(cell),
                  mapping=cell['mapping'], shift=cell['shift'], gsu=cell['GSU'], wgm=cell['WGM'],
                  stream_k=spec['config']['stream_k'], stealing=bool(cell.get('WQS')))
    args = native(spec)
    cost = binding().compute_total_latency(*args)
    if not valid_cost(cost):
        return dict(result, cycles=None, refusal='DBL_MAX' if cost == sys.float_info.max else 'invalid_latency')
    return dict(result, cycles=cost, launch=launch(cell, kernel, binding().context_t(*args)))


def predict(edit, incumbent, regime, *, base_edit='', graph=None):
    """Price one same-incumbent transition. Positive signed percent means more latency."""
    clean_environment()
    before, after, reference_trace, trace = close(incumbent, regime, base_edit, edit, graph)
    left, right = endpoint(incumbent, before), endpoint(incumbent, after)
    changed = sorted(key for key in before.keys() | after.keys()
                     if not key.startswith('_') and before.get(key) != after.get(key))
    result = dict(uid=incumbent['uid'], before=left, after=right, changed=changed,
                  closure=[edge for edge, _ in reference_trace + trace if not edge.startswith('op:')],
                  delta_cycles=None, delta_pct=None, compatible=False, refusal=None)
    if not all(valid_cost(side['cycles']) for side in (left, right)):
        result['refusal'] = 'stock_rejected'
        return result
    delta = right['cycles'] - left['cycles']
    flags = set(left['launch']['flags'] + right['launch']['flags'])
    grid_flags = {'grid_differs', 'grid_unverified', 'dp_gsu_unmodeled', 'queue_or_hybrid_unverified',
                  'reduction_differs', 'reference_auto_gsu'}
    return dict(result, delta_cycles=delta, delta_pct=100 * delta / left['cycles'],
                grid_compatible=not flags.intersection(grid_flags), compatible=not flags,
                projected_tie=delta == 0 and bool(changed))

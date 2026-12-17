"""Usage: tools/origami_eval.py switched. Price one incumbent with pinned native mechanisms."""

from functools import lru_cache
import math
import subprocess
import sys

from graph_origami import backend
from graph_origami.evidence import ROOT, encode, parse, require, sha


NATIVE = '371a329f7b60774e6f71a7dd1459b8ef8b9a6f05'
CONSTANTS = 'polymorphic-tensile/graph/origami/constants-ext.json'
SWITCHES = {
    'stock': (), 'reuse': ('reuse',), 'camping': ('camping',), 'traffic': ('reuse', 'camping'),
    'fixup': ('fixup',), 'stealing': ('stealing',), 'all': ('reuse', 'camping', 'fixup', 'stealing'),
    'sliding': ('reuse', 'camping', 'sliding'),
}
OBSERVABLES = ('grid resident_workers rounds l2_read_bytes l2_miss_bytes mall_read_bytes dram_read_bytes '
               'concentration partial_reads partial_writes partial_bytes peak_peers fixup_cycles '
               'tickets stolen_items queue_cycles').split()


@lru_cache(maxsize=1)
def constants():
    raw = subprocess.check_output(['git', 'show', f'{NATIVE}:{CONSTANTS}'], cwd=ROOT)
    return parse(raw), sha(raw)


def resolved_launch(cell, kernel):
    """Carry only explicit graph/archived decisions. Never run a host chooser to complete a plan."""
    local = cell['arch'] == 'gfx1201'
    profile = constants()[0]
    phase, queue = profile['address_phase'], profile['queue']
    size = kernel['size']
    tiles = math.ceil(cell['M'] / cell['MT0']) * math.ceil(cell['N'] / cell['MT1']) * cell['batch']
    stream = cell.get('TPS') == 'SK'
    dynamic = stream and cell['WA'] == 'queue'
    flags = []
    if stream:
        require(cell['WA'] in ('static', 'queue'), 'need executed static/queue mode')
        if dynamic:
            grid = cell.get('sk_grid', cell.get('queue_grid'))
            parts = cell.get('sk_parts', cell.get('queue_parts'))
            reduction = 'tree'
            flags.append('arrival_proxy')
        else:
            grid = cell.get('sk_grid', cell.get('planned_grid'))
            parts = 1
            reduction = cell.get('planned_reduction')
            require(reduction in ('parallel', 'tree'), 'need resolved static reduction')
            flags.append('static_region_model')
    else:
        parts = cell['GSU']
        grid = tiles * parts
        reduction = None
        if parts > 1:
            require(cell['GA'] in (2, 3), 'unsupported DP accumulation')
            reduction = 'parallel' if cell['GA'] == 2 else 'tree'
            if cell['GA'] == 3:
                flags.append('inline_reduction_proxy')
        if local and size['globalSplitU'] == -1:
            flags.append('unverified_local_auto_gsu')
    require(type(grid) is int and grid > 0 and type(parts) is int and parts > 0, 'need resolved grid and parts')
    if size['CUOccupancy'] <= 0 and cell['occupancy'] == 1:
        flags.append('occupancy_floor')
    if cell.get('kring'):
        flags.append('kring_work_unpriced')
    if cell.get('layoutB') == 'PanelPitchB':
        flags.append('panel_b_unpriced')
    layout = cell.get('layoutA', 'natural')
    require(layout in ('natural', 'PanelPitchA', 'StripA'), 'unsupported A layout')
    if layout != 'natural':
        flags.append('packing_unpriced')
    xcc = size['workGroupMappingXCC']
    group = size['workGroupMappingXCCGroup']
    require(cell['WGM'] and xcc > 0, 'automatic mapping needs a recorded resolution')
    if group == -1:
        group = backend.HARDWARE[cell['arch']]['N_CU'] if not local else 32
    require(group > 0 and group % xcc == 0, 'unsupported XCC group')
    ticket_cycles = queue['ticket_round_us'] * queue['reference_clock_ghz'] * 1000 / queue['workers_per_queue']
    launch = dict(grid=grid, parts=parts, dynamic=dynamic, work_stealing=bool(cell.get('WQS')),
                  reduction=reduction, warm=local, mall_bytes=profile['devices'][cell['arch']]['mall_bytes'],
                  mall_phase_excess=phase['mall_excess'] if local else 0.,
                  dram_phase_excess=phase['dram_excess'] if local else 0.,
                  ticket_cycles=ticket_cycles if dynamic else 0., queues=0,
                  lda=cell.get('lda', 0), ldb=cell.get('ldb', 0), strip_a=layout == 'StripA',
                  panel_gap_a_bytes=cell.get('panel_pitch', 256) if layout == 'PanelPitchA' else 0,
                  mapping=dict(wgm=cell['WGM'], wgmxcc=xcc, wgmxccchunk=group // xcc if xcc > 1 else 0,
                               wgmxccsplitk=0),
                  stagger=dict(staggerU=backend.resolved_stagger(cell), staggerUMapping=cell['mapping'],
                               staggerUStrideShift=cell['shift']))
    require(not launch['work_stealing'] or dynamic, 'stealing requires an executed queue')
    return launch, flags


def options(api, launch, method):
    require(method in SWITCHES, 'unknown switch')
    result = api.mechanisms_t()
    for name in SWITCHES[method]:
        setattr(result, name, True)
    for key, value in launch.items():
        if key in ('mapping', 'stagger'):
            setting = api.workgroup_mapping_t() if key == 'mapping' else api.staggerU_t()
            for field, member in value.items():
                setattr(setting, field, member)
            value = setting
        elif key == 'reduction' and value is not None:
            value = getattr(api.reduction_t, value.title())
        setattr(result, key, value)
    return result


def observations(result, cell, method, launch):
    values = {name: getattr(result, name) for name in OBSERVABLES}
    require(all(math.isfinite(value) and value >= 0 for value in values.values()), 'invalid native diagnostics')
    require(result.grid == launch['grid'], 'native grid changed')
    if 'reuse' in SWITCHES[method] or 'camping' in SWITCHES[method]:
        units = backend.HARDWARE[cell['arch']]['N_CU'] // (2 if cell['arch'] == 'gfx1201' else 1)
        require(result.resident_workers == min(result.grid, units * cell['occupancy']), 'occupancy units')
        require(result.dram_read_bytes <= result.l2_miss_bytes <= result.l2_read_bytes
                and result.concentration <= 1, 'traffic conservation')
    return values


def endpoint(kernel, cell, methods, reference=None):
    api = backend.binding(NATIVE)
    spec = backend.arguments(kernel, cell)
    inputs = backend.native(spec, revision=NATIVE)
    spec_hash = sha(encode(spec))
    stock = api.compute_total_latency(*inputs)
    off = api.estimate_with_mechanisms(*inputs, api.mechanisms_t())
    require(stock == off.stock_cycles == off.cycles, 'disabled extensions changed stock')
    if reference is not None:
        require(reference['input_sha256'] == spec_hash and
                (reference['cycles'] == stock or (stock == sys.float_info.max and reference.get('refusal') == 'DBL_MAX')),
                'stock inputs or cycles changed between builds')
    output = dict(input_sha256=spec_hash, costs=dict.fromkeys(methods), observables={}, refusals={})
    if not backend.valid_cost(stock):
        output['refusals'] = dict.fromkeys(methods, 'stock_rejected')
        return output
    output['stock_launch'] = backend.launch(cell, kernel, api.context_t(*inputs))
    if 'stock' in methods:
        output['costs']['stock'] = stock
    try:
        launch, flags = resolved_launch(cell, kernel)
    except ValueError as error:
        output['refusals'] = {name: str(error) for name in methods if name != 'stock'}
        return output
    output.update(launch=launch, flags=flags)
    for name in methods:
        if name == 'stock':
            continue
        try:
            estimate = api.estimate_with_mechanisms(*inputs, options(api, launch, name))
        except ValueError as error:
            output['refusals'][name] = str(error)
            continue
        require(estimate.stock_cycles == stock, 'inconsistent native reference')
        if not backend.valid_cost(estimate.cycles):
            output['refusals'][name] = 'invalid_latency'
            continue
        output['costs'][name] = estimate.cycles
        diagnostics = observations(estimate, cell, name, launch)
        if name in ('all', 'traffic', 'sliding') or len(methods) == 1:
            output['observables'][name] = diagnostics
    return output


def transition(kernel, before, after, methods, reference=None):
    require(methods and set(methods) <= SWITCHES.keys(), 'unknown mechanisms')
    backend.clean_environment()
    endpoints = {key: endpoint(kernel, cell, methods, reference[key] if reference else None)
                 for key, cell in (('before', before), ('after', after))}
    deltas, percentages = {}, {}
    for name in methods:
        left, right = (endpoints[side]['costs'][name] for side in ('before', 'after'))
        valid = backend.valid_cost(left) and backend.valid_cost(right)
        deltas[name] = right - left if valid else None
        percentages[name] = 100 * (right - left) / left if valid else None
    return dict(**endpoints, delta_pct=percentages, delta_cycles=deltas)

"""Usage: tools/origami_eval.py predict --case ID [--edit OPS] [--method stock|all] [--as-graph]."""

from copy import deepcopy
from functools import lru_cache

import graph_core as core
from graph_origami import backend, device, extensions, freeze
from graph_origami.evidence import BASE, GRAPH, OUT, encode, parse, require, sha, verified


SCHEMA = 'polymorphic-tensile/graph-origami-weight/1'
MODEL = 'dcc13e3a69bdbe0cf4b8bb1ce095c074caa34df3'
TRAFFIC = {'SU', 'mapping', 'shift', 'WGM', 'panel_pitch', 'layoutA', 'layoutB', 'uso'}
SPLIT = {'GSU', 'GSUC', 'GA', 'GSUWGMRR'}
STREAM = {'TPS', 'WA', 'sk_grid', 'sk_parts'}
CONTRACTS = {'PREPACKED_WEIGHTS', 'WORKSPACE'}
REGIME = {*backend.STATIC_FIELDS, 'GSU', 'occupancy', 'ws_bpe', 'PGR', 'SU', 'shift', 'mapping', 'WGM',
          'layoutA', 'layoutB', 'panel_pitch', 'prepacked', 'lda', 'ldb', 'uso', 'SU_eff_override', 'SU_eff_at',
          'planned_grid', 'planned_reduction', 'queue_grid', 'queue_parts', 'grouped', 'fusedA2A', 'n_sum_idx',
          'persistent'}


@lru_cache(maxsize=1)
def _graph():
    raw = verified(GRAPH)
    return parse(raw), sha(raw)


@lru_cache(maxsize=1)
def mapping_hash():
    return sha(verified(OUT / 'mapping.json', MODEL))


def fixed_graph(graph=None):
    canonical, _ = _graph()
    if isinstance(graph, core.Graph):
        graph = graph.v2
    require(graph is None or encode(graph) == encode(canonical), 'only the fixed structural graph is supported')
    return deepcopy(canonical)


def case_inputs(key):
    frame = device.frame() if key.startswith('F-') else freeze.inputs()[0]
    cases = [row for row in frame['rows'] if row['id'] == key]
    require(len(cases) == 1, 'case not found or ambiguous')
    case = cases[0]
    require(not case['refusal'], 'no price: ' + str(case['refusal']))
    kernel = frame['kernels'][case['uid']]
    require((kernel['uid'], kernel['index']) == (case['uid'], case['source_index']), 'case/recipe mismatch')
    return case, kernel


def validate(incumbent, regime):
    require(not regime.keys() - REGIME, f'unrecognized incumbent fields: {sorted(regime.keys() - REGIME)}')
    require(not any(regime.get(field) for field in ('grouped', 'fusedA2A', 'persistent'))
            and regime.get('n_sum_idx', 1) == 1, 'need one dense, nonpersistent GEMM')
    require(incumbent['arch'] in backend.HARDWARE, 'missing hardware profile')
    require(regime.get('layoutA', 'natural') in ('natural', 'StripA', 'PanelPitchA')
            and regime.get('layoutB', 'natural') in ('natural', 'PanelPitchB'), 'unsupported layout')
    for key in ('occupancy', 'lda', 'ldb', 'panel_pitch', 'planned_grid', 'queue_grid', 'queue_parts'):
        if key in regime:
            require(type(regime[key]) is int and regime[key] > 0, f'need a positive integer for {key}')
    size = incumbent['size']
    if size['CUOccupancy'] > 0:
        require(regime.get('occupancy', size['CUOccupancy']) == size['CUOccupancy'], 'occupancy mismatch')
    require(regime.get('ws_bpe', size['workspaceSizePerElemC']) == size['workspaceSizePerElemC'],
            'workspace bytes differ from incumbent')
    if 'uso' in regime:
        require(type(regime['uso']) is int and regime['uso'] in (0, 1, 2), 'invalid USO mode')
    if 'prepacked' in regime:
        require(type(regime['prepacked']) is bool, 'prepacking contract must be explicit')
    if 'SU_eff_at' in regime:
        require('SU_eff_override' in regime and type(regime['SU_eff_at']) in (tuple, list)
                and len(regime['SU_eff_at']) == len(core.SU_SIG), 'invalid override signature')
    if 'SU_eff_override' in regime:
        count = regime['SU_eff_override']
        require(type(count) is int and 0 <= count <= size['staggerU'] and not count & (count - 1),
                'invalid observed stagger count')


def closed(edit, incumbent, regime, base_edit, method, graph):
    require(method in extensions.SWITCHES, 'unknown weight method')
    require(method != 'sliding' or regime['arch'] == 'gfx1201', 'sliding sensitivity is local only')
    require(isinstance(edit, str) and isinstance(base_edit, str), 'use canonical edit strings')
    validate(incumbent, regime)
    revision = BASE if method == 'stock' else extensions.NATIVE
    backend.clean_environment()
    pair = backend.close(incumbent, regime, base_edit, edit, graph, revision=revision)
    for cell in pair[:2]:
        require(type(cell['WGM']) is int and cell['WGM'] > 0, 'positive resolved WGM required')
        require(cell['GA'] == 'PartialsBuffer' or (type(cell['GA']) is int and cell['GA'] in range(5)),
                'unknown accumulation mode')
        if cell.get('TPS') == 'SK' and cell.get('WA') == 'static':
            require('sk_parts' not in cell, 'static parts are not a free input')
            if 'sk_grid' in cell and 'planned_grid' in cell:
                require(cell['sk_grid'] == cell['planned_grid'], 'different static plan')
        if cell.get('TPS') == 'SK' and cell.get('WA') == 'queue':
            for suffix in ('grid', 'parts'):
                explicit, planned = cell.get('sk_' + suffix), cell.get('queue_' + suffix)
                require(explicit is None or planned is None or explicit == planned, 'different queue plan')
        if cell.get('TPS') == 'SK':
            require(cell.get('WA') in ('static', 'queue'), 'supply executed schedule instead of hybrid')
    return pair


def paths(changed, before, after, graph):
    terms = []
    if changed & (TRAFFIC | SPLIT | STREAM):
        terms.extend(('CHANNEL_CAMPING', 'SHARED_OPERAND_REUSE'))
    if changed & SPLIT and max(before['GSU'], after['GSU']) > 1:
        terms.extend(('GRID_FILL', 'REDUCTION_TRAFFIC', 'EXTRA_LAUNCH'))
    if changed & STREAM:
        terms.append('STREAMK')
    if 'WQS' in changed or ('WA' in changed and 'queue' in (before.get('WA'), after.get('WA'))):
        terms.append('QUEUE')
    edges = {edge['id']: edge for edge in graph['edges']}
    traces, targets = [], set()
    for term in terms:
        keys = core.MECH_EDGES[term]
        traces.append(dict(mechanism=term, edge_ids=list(keys)))
        for key in keys:
            edge = edges[key]
            if edge['type'] != 'perf' or edge['target'] != 'TIME':
                continue
            if term == 'STREAMK' and edge['source'] not in ('TAIL_WAVE_FILL', 'PARTIAL_TILE_FIXUP'):
                continue
            targets.add(key)
    return traces, sorted(targets)


def contracts(cell, graph):
    active = {cell.get('layoutA'), cell.get('layoutB')}
    if cell.get('TPS') == 'SK':
        active.add('StreamK')
    if cell['GSU'] > 1:
        active.add('SummationSplit')
    return sorted({edge['target'] for edge in graph['edges'] if edge['type'] == 'requires'
                   and edge['source'] in active and edge['target'] in CONTRACTS})


def endpoint(kernel, cell, method):
    if method == 'stock':
        stock = backend.endpoint(kernel, cell)
        return dict(cycles=stock['cycles'], input_sha256=stock['input_sha256'],
                    stock_launch=stock.get('launch'), refusal=stock.get('refusal'), flags=[],
                    effective_su_pre_partial=stock['effective_su'])
    native = extensions.endpoint(kernel, cell, [method])
    return dict(cycles=native['costs'][method], input_sha256=native['input_sha256'],
                stock_launch=native.get('stock_launch'), refusal=native['refusals'].get(method),
                flags=native.get('flags', []), launch=native.get('launch'),
                observables=native['observables'].get(method), effective_su_pre_partial=backend.resolved_stagger(cell))


def limitations(cell, end, method):
    reasons = []
    if end['refusal']:
        return [end['refusal']]
    flags = end['stock_launch']['flags']
    enabled = extensions.SWITCHES[method]
    if 'reference_auto_gsu' in flags:
        reasons.append('unverified_auto_gsu')
    if 'fixup' not in enabled:
        reasons.extend(item for item in flags if item in ('dp_gsu_unmodeled', 'grid_differs', 'grid_unverified',
                                                          'reduction_differs', 'queue_or_hybrid_unverified'))
    if cell.get('kring'):
        reasons.append('kring_work_unpriced')
    if cell.get('layoutB') == 'PanelPitchB':
        reasons.append('panel_b_unpriced')
    if cell.get('layoutA', 'natural') != 'natural':
        if cell['transA'] != 'T':
            reasons.append('layout_needs_contiguous_k')
        if not cell.get('prepacked'):
            reasons.append('packing_unpriced')
        if 'reuse' not in enabled and 'camping' not in enabled:
            reasons.append('layout_unmodeled')
    if cell.get('TPS') == 'SK' and cell.get('WA') == 'static' and not cell.get('planned_reduction'):
        reasons.append('unverified_reduction')
    return reasons


def joint(incumbent, regime, method, graph, before, after, left, right, base_edit, edit, closure,
          *, trigger=None, substitutions=()):
    changed = {key for key in before.keys() | after.keys() if not key.startswith('_') and before.get(key) != after.get(key)}
    traces, targets = paths(changed, before, after, graph)
    targets = sorted(set(targets) | set(substitutions))
    reasons = limitations(before, left, method) + limitations(after, right, method)
    if before['arch'] == 'gfx950' and 'uso' not in regime:
        reasons.append('unverified_off_mode')
    valid = all(backend.valid_cost(end['cycles']) for end in (left, right))
    delta = right['cycles'] - left['cycles'] if valid else None
    percentage = 100 * delta / left['cycles'] if valid else None
    require(reasons or valid, 'invalid cost without explicit refusal')
    status = 'unsupported' if reasons else 'projected_tie' if delta == 0 else 'priced_grid_proxy'
    source = BASE if method == 'stock' else extensions.NATIVE
    basis = dict(method=method, model_commit=MODEL, source_revision=source, uid=incumbent['uid'],
                 source_index=incumbent['index'], graph_sha256=_graph()[1], mapping_sha256=mapping_hash(),
                 regime=dict(regime), recipe_sha256=sha(encode(incumbent)),
                 base_edit=base_edit, trigger=trigger, edit=edit, before=left, after=right)
    if method != 'stock':
        basis['native_inputs_sha256'] = extensions.constants()[1]
    weight = dict(**basis, status=status, refusals=sorted(set(reasons)), edge_ids=targets,
                  role='edit' if trigger is None else 'recovery', needs=contracts(after, graph),
                  delta_cycles=None if reasons else delta, delta_pct=None if reasons else percentage,
                  projection=dict(delta_cycles=delta, delta_pct=percentage),
                  units='cycles; percent of reference latency, positive slower', aggregation='joint_once')
    return dict(schema=SCHEMA, graph_schema=graph['schema'], uid=incumbent['uid'], status=status,
                delta_cycles=weight['delta_cycles'], delta_pct=weight['delta_pct'], refusals=weight['refusals'],
                weight_id=sha(encode(weight)), weight=weight, edge_ids=targets.copy(), paths=traces,
                reference=before, edited=after, changed=sorted(changed), needs=contracts(after, graph),
                closure=closure)


def predict(edit, incumbent, regime, *, method='stock', base_edit='', graph=None):
    """Price a joint transition. Raw projections stay visible but unsupported deltas are null."""
    graph = fixed_graph(graph)
    before, after, reference, trace = closed(edit, incumbent, regime, base_edit, method, graph)
    left, right = (endpoint(incumbent, cell, method) for cell in (before, after))
    return joint(incumbent, regime, method, graph, before, after, left, right, base_edit, edit,
                 {'base': reference, 'edit': trace})


def attach(prices, graph=None):
    """Produce a new graph-v2 document. Structural edges are preserved byte-for-byte."""
    document = fixed_graph(graph)
    edges = {edge['id']: edge for edge in document['edges']}
    weights = {}
    for price in prices:
        key, weight = price['weight_id'], price['weight']
        require(price['schema'] == SCHEMA and key == sha(encode(weight))
                and price['edge_ids'] == weight['edge_ids'] and weight['graph_sha256'] == _graph()[1],
                'wrong price or graph')
        weights[key] = deepcopy(weight)
        for target in price['edge_ids']:
            require(target in edges and edges[target]['type'] in ('perf', 'substitution'), 'not a weight edge')
            edge = edges[target]
            refs = edge.setdefault('origami_weight_ids', [])
            if key not in refs:
                refs.append(key)
    document['origami'] = dict(schema=SCHEMA, weights=weights)
    return document

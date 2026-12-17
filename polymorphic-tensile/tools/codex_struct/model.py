#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/model.py [--write] — structural priors, no labels or GPU."""

import argparse
from dataclasses import asdict, dataclass
import math

from panel import CASES, EDITS, HERE, MAG, PANEL, blob, digest, load, publish, require
from topology import TOPOLOGY, binding, snapshot


TOPOLOGY_COMMIT = '0cb92e8c984ba7ed64f421da1169aaababd381d8'
PRIORS = EDITS / 'codex-struct-priors.json'
COHORT = 'COHORT_FLOOR'
DIVERGENCE = 'B_PHASE_LOSS'
HOT = 'HOT_GRID_SERVICE'
ESCAPE = 'COLD_STREAM_FLOOR'
IDLE = 'PRIVATE_SLOT_DEFICIT'
PASS = 'PARTIAL_PASS'
CAP = (COHORT, DIVERGENCE)
SPLIT = (HOT, ESCAPE, IDLE, PASS)
CONTROLS = {'no_reuse': DIVERGENCE, 'no_cold': ESCAPE, 'no_idle': IDLE, 'no_post': PASS}


@dataclass(frozen=True)
class Services:
    reuse: float
    idle: float
    post: float

    def __post_init__(self):
        require(all(type(value) in (int, float) and math.isfinite(value) and value >= 0
                    for value in asdict(self).values()) and max(self.reuse, self.idle) <= 1,
                'invalid service')


def rates(arch):
    dram = arch['dram_gbs'] * 1e3
    fabric = arch['cu'] * arch['cu_fill_bytes_per_clk'] * arch['clock_ghz'] * 1e3
    return dram, fabric, arch['peak_tflops']['f16'] * 1e6


def prior(arch):
    dram, fabric, _ = rates(arch)
    return Services(dram / fabric, 0.5, (1 + dram / fabric) / 2)


def additions(arch):
    """Canonical v2 definitions. The new TIME inputs are alternatives, never p3 surcharges."""
    constants = {
        'struct_reuse': dict(value=prior(arch).reuse, unit='exposed fraction of excess B demand at DRAM price'),
        'struct_idle': dict(value=prior(arch).idle, unit='exposed fraction of hot idle time'),
        'struct_post': dict(value=prior(arch).post, unit='effective time per partial byte / DRAM byte time'),
    }
    nodes, edges = [], []
    provenance = [dict(type='derivation', at='notes/codex-struct.md §3; tools/codex_struct/model.py:components')]

    def mechanism(name, label, expression, parents, time_form, parameter=None):
        regime = dict(arch='gfx1201', dtype='f16', transpose='TN', batch=1, WGM=8,
                      contrast='USO2 F/C, two N tiles' if name in CAP else 'USO1 g/1, GA2, GSUC0',
                      scope='graph/codex-struct/panel.json:cases')
        nodes.append(dict(id=name, kind='mechanism', label=label, expr=expression,
                          in_v1=False, hypothesis=True))
        for parent in parents.split():
            if parent in ('SU_eff', 'SummationSplit'):
                sign = '-' if name == IDLE else '+'
                edges.append(dict(id=f'perf:{parent}->{name}', source=parent, target=name, type='perf',
                                  sign=sign, magnitude=dict(form=expression), regime=regime,
                                  confidence='low', provenance=provenance))
            else:
                edges.append(dict(id=f'der:{parent}->{name}', source=parent, target=name,
                                  type='derivation', provenance=provenance))
        params = ['struct_' + parameter] if parameter else []
        edges.append(dict(id=f'perf:{name}->TIME', source=name, target='TIME', type='perf', sign='+',
                          magnitude=dict(form=time_form, params=params), regime=regime,
                          provenance=provenance, confidence='low'))

    mechanism(COHORT, 'Co-issued panel floor', 'max(unique A+B panel bytes / BW, cohort FLOP / peak)',
              'CONCURRENCY_WINDOW tiles0 tiles1 MacroTile0 MacroTile1 DepthU occupancy arch', 'one cohort step (us)')
    mechanism(DIVERGENCE, 'Noncoincident B demand',
              '2 DU MT1 sum_y(distinct effective starts at y - 1) min(1,2NK/L2)',
              'SU_eff StaggerUMapping CONCURRENCY_WINDOW occupancy tiles0 tiles1 MacroTile1 DepthU Ksize tokens arch',
              'struct_reuse * B_PHASE_LOSS / BW (us)', 'reuse')
    mechanism(HOT, 'Full grid hot service', 'max(issued FLOP / peak, all panel bytes / CU fabric rate)',
              'arch MacroTile0 MacroTile1 Ksize tiles0 tiles1', 'hot grid floor H (us)')
    mechanism(ESCAPE, 'Cold stream excess', '[V > MALL] max(0, V / BW - H), V=2(MK+NK+MN)',
              'HOT_GRID_SERVICE mall_bytes N_out tokens Ksize arch', 'common excess over H (us)')
    mechanism(IDLE, 'Unfilled private issue slots', 'H max(0, min(CU,WGP*occupancy)/(tiles*g) - 1)',
              'HOT_GRID_SERVICE SummationSplit tiles0 tiles1 occupancy archCaps.CUCount archCaps.FillSlots',
              'struct_idle * PRIVATE_SLOT_DEFICIT (us)', 'idle')
    mechanism(PASS, 'MultipleBuffer extra pass', '[g>1] 8gMN', 'SummationSplit N_out tokens arch',
              'struct_post * PARTIAL_PASS / BW (us)', 'post')
    return dict(nodes=nodes, edges=edges, constants_prior=constants,
                replaces_in_projection_only=['perf:' + name + '->TIME' for name in (
                    'CHANNEL_CAMPING', 'WG_SPAN_PENALTY', 'SHARED_OPERAND_REUSE', 'GRID_FILL',
                    'REDUCTION_TRAFFIC', 'EXTRA_LAUNCH', 'SPLIT_OVERHEAD')])


def extend(core, folder, overlay):
    """Rebuild in the private snapshot and round trip through Graph, never edit the shared graph."""
    core.V2_NODES.extend(overlay['nodes'])
    core.V2_EDGES.extend(core._internal(edge) for edge in overlay['edges'])
    core.PRIOR_CONSTANTS.update(overlay['constants_prior'])
    path = folder / 'extended.json'
    doc = core.build_graph(path)
    require(doc == load(path.read_bytes()), 'nonportable graph')
    graph = core.Graph(path)
    known = {edge['id']: core._external(edge) for edge in graph.v2['edges']}
    require(set(overlay['replaces_in_projection_only']) <= known.keys(), 'unbound price replacement')
    for edge in overlay['edges']:
        require(known[edge['id']] == edge and edge['source'] in graph.nodes and edge['target'] in graph.nodes,
                'cannot bind extra edge')
    return graph


def closure(core, graph, case, pin):
    initial = case.cell(pin)
    reference, trace, refused = core.apply_edit(initial, core.parse_edit(case.trigger), graph)
    edited, actions, blocked = core.apply_edit(reference, core.parse_edit(case.edit), graph)
    require(not (refused or blocked), 'graph refused action')
    for cell, changed in ((reference, False), (edited, True)):
        expected = dict(uso=2 if case.cap else 1, SU=(2 if changed else 32) if case.cap else 0,
                        mapping=0, shift=pin.shift if case.cap else 0, GSU=case.parts if changed else 1,
                        GSUC=0, GA=2, GSUWGMRR=0)
        for key in ('M', 'N', 'K', 'MT0', 'MT1', 'DU', 'batch', 'WGM', 'PGR', 'occupancy'):
            expected[key] = initial[key]
        require(all(cell[key] == value for key, value in expected.items()), 'wrong closure')
        correct = core.correctness(cell)
        require(correct['COL_UNIFORM'] and (case.cap or correct['ROW_UNIFORM']), 'uniformity not predicted')
    clamps = list(dict.fromkeys(item[0] for item in trace + actions if item[0].startswith('clamp:')))
    return reference, edited, clamps


def packet(cell):
    return (cell['mapping'] << 29) | (cell['shift'] << 24) | (cell['SU'] << 16) | cell['GSU']


def components(core, arch, cell, cap):
    """Unweighted us in one representative step (cap) or a complete grid (split)."""
    dram, fabric, peak = rates(arch)
    rows, cols, depth = (cell[key] for key in ('M', 'N', 'K'))
    height, width, step = (cell[key] for key in ('MT0', 'MT1', 'DU'))
    across, down = core.ceil_div(rows, height), core.ceil_div(cols, width)
    resident = arch['fill_slots'] * cell['occupancy']
    require(resident == cell['resident_wg'], 'invalid residency basis')
    if cap:
        require(down == 2 and cell['mapping'] == 0 and cell['GSU'] == 1, 'not an M-driven cap')
        cohort = core.resident_tiles(across, down, cell['WGM'], resident)
        extent = core.mechanism_state(cell)['SU_eff']
        mask = max(0, extent - 1)
        phases = {(column, core.stagger_j(row, column, 0, mask, across) << cell['shift'])
                  for row, column in cohort}
        unique_rows = len({row for row, _ in cohort})
        unique_cols = len({column for _, column in cohort})
        panels = 2 * step * (height * unique_rows + width * unique_cols)
        floor = max(panels / dram, 2 * step * height * width * len(cohort) / peak)
        pressure = min(1., 2 * cols * depth / (arch['l2_mb'] * 2**20))
        excess = 2 * step * width * (len(phases) - unique_cols)
        facts = dict(groups=len(cohort), effective_su=extent, b_phases=len(phases),
                     ideal_bytes=panels, excess_bytes=excess, pressure=pressure)
        return {COHORT: floor, DIVERGENCE: pressure * excess / dram}, facts
    require(cell['SU'] == 0 and cell['GSUC'] == 0 and cell['GA'] == 2, 'not clamped MultipleBuffer')
    parts = cell['GSU']
    tiles = across * down
    groups = tiles * parts
    issued = 2 * tiles * height * width * depth
    panels = 2 * tiles * (height + width) * depth
    hot = max(issued / peak, panels / fabric)
    bytes_total = 2 * (rows * depth + cols * depth + rows * cols)
    cold = bytes_total > arch['mall_mb'] * 2**20
    excess = max(0., bytes_total / dram - hot) if cold else 0.
    workspace = 4 * parts * rows * cols if parts > 1 else 0
    slots = min(arch['cu'], resident)
    terms = {HOT: hot, ESCAPE: excess, IDLE: hot * max(0., slots / groups - 1), PASS: 2 * workspace / dram}
    facts = dict(groups=groups, slots=slots, footprint_bytes=bytes_total, cold=cold,
                 workspace_bytes=workspace, issued_flop=issued, panel_bytes=panels)
    return terms, facts


def contrast(arms, services, cut=None, slots=None):
    """Recompute both levels, including the normalization, for each ablation."""
    weights = {DIVERGENCE: services.reuse, IDLE: services.idle, PASS: services.post}
    costs = []
    for arm in arms:
        terms = arm['units_us'].copy()
        if slots is not None and IDLE in terms:
            terms[IDLE] = terms[HOT] * max(0., slots / arm['regime']['groups'] - 1)
        costs.append({name: 0. if name == cut else value * weights.get(name, 1.)
                      for name, value in terms.items()})
    reference, edit = costs
    scale = math.fsum(reference.values())
    contributions = {name: 100 * (edit[name] - value) / scale for name, value in reference.items()}
    ratio = math.fsum(edit.values()) / scale
    require(ratio > 0 and math.isclose(100 * (ratio - 1), math.fsum(contributions.values()), abs_tol=1e-12),
            'price decomposition')
    return dict(delta_pct=100 * (ratio - 1), contributions_pp=contributions)


def forecast(arms, services, arch):
    controls = {name: contrast(arms, services, cut=node)['delta_pct'] for name, node in CONTROLS.items()}
    controls['wgp_only'] = contrast(arms, services, slots=arch['fill_slots'])['delta_pct']
    controls['cu_only'] = contrast(arms, services, slots=arch['cu'])['delta_pct']
    return dict(**contrast(arms, services), controls_pct=controls)


def project(core, graph, overlay, case, pin, services):
    arch = graph.v2['arch']['gfx1201']
    reference, edited, clamps = closure(core, graph, case, pin)
    terms = CAP if case.cap else SPLIT
    links = clamps + [edge['id'] for edge in overlay['edges'] if edge['source'] in terms or edge['target'] in terms]
    if case.cap:
        links.extend(['der:StaggerU->SU_eff', 'der:strideShift->SU_eff', 'der:DepthU->SU_eff',
                      'der:GlobalSplitU->SU_eff', 'der:WorkGroupMapping->CONCURRENCY_WINDOW',
                      'der:archCaps.CUCount->CONCURRENCY_WINDOW'])
    else:
        links.append('req:SummationSplit->WORKSPACE')
    live = {edge['id']: edge for edge in graph.v2['edges']}
    require(len(links) == len(set(links)) and set(links) <= live.keys(), 'missing edge')
    arms = []
    for cell in (reference, edited):
        values, facts = components(core, arch, cell, case.cap)
        require(tuple(values) == terms, 'wrong mechanism set')
        arms.append(dict(word=packet(cell), regime=facts, units_us=values))
    return dict(role=case.role, family=case.family, index=pin.index, uid=pin.uid, problem=list(case.problem),
                trigger=case.trigger, edit=case.edit, edge_ids=links, arms=arms,
                prediction=forecast(arms, services, arch), measured_delta=None)


def document():
    pins = binding()
    require(TOPOLOGY.read_bytes() == blob(TOPOLOGY_COMMIT, 'graph/edits/' + TOPOLOGY.name), 'topology control')
    controls = load(TOPOLOGY.read_bytes())['predictions']
    with snapshot() as (core, folder, hashes):
        arch = core.ARCH['gfx1201']
        services = prior(arch)
        overlay = additions(arch)
        graph = extend(core, folder, overlay)
        rows = {}
        for case in CASES:
            price = project(core, graph, overlay, case, pins[case.index], services)
            price['prediction']['controls_pct']['p3'] = controls[case.name]['published']['recovery_pct']
            rows[case.name] = price
        return dict(schema='codex-struct/prior/1', graph_schema=graph.v2['schema'], underlying_model=MAG,
                    source_sha256=digest((HERE / 'model.py').read_bytes()), inputs=hashes,
                    registration_sha256=digest(PANEL.read_bytes()), extended_sha256=digest((folder / 'extended.json').read_bytes()),
                    overlay=overlay, constants=asdict(services), regime='gfx1201 f16 TN; one split/clamp or F/C per case',
                    evidence='pre-acquisition; diagnostics D1-D5 previously exposed, never ID or test', predictions=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    result = document()
    publish(PRIORS, result, options.write)
    for label, row in result['predictions'].items():
        prediction = row['prediction']
        print(label, row['index'], *(f'{arm["word"]:08x}' for arm in row['arms']),
              'prior %.4f  p3 %.4f' % (prediction['delta_pct'], prediction['controls_pct']['p3']))

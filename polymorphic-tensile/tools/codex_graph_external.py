#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_external.py [--check] (plans only; no timing inputs).

External forecast manifest for the merged P3, band/square and ring panels.
Use a separate process for any scoring. Preserve the original CDNA paths.
"""

import argparse
import json
import math
from collections import defaultdict
from statistics import mean

from codex_graph_audit import records
from codex_graph_cap import PLAN, REVISION
from codex_graph_evidence import OUT, ROOT, Regime, check, read, publish, table
from codex_graph_model import PRIOR, coincidence, effective, widths
from codex_graph_p3 import predict
from codex_graph_schema import EDGES, edge, links
from col_ring.panel import CELLS


BASE = '8f4c2e40182'
FREEZE = '91115f46382f94218034ea7a40fb78e9da3b0fb7'
FORECAST = OUT / 'external-plan.csv'
RECORD = ROOT / 'graph/edits/codex-graph-external.json'


def cyclic_lag(starts, length):
    """Minimum range of iterations covering simultaneous uses of one panel."""
    ordered = sorted(starts)
    return length - max(right - left for left, right in zip(ordered, ordered[1:] + [length + ordered[0]]))


def issue(regime, state):
    height, width, _ = regime.tile
    across, bands = regime.rows // height, regime.cols // width
    check(state in ('native', 'column', 'clamp', 'cap', 'transpose'), 'unknown issue order')
    check(regime.arch == 'gfx1201' and min(across, bands, regime.depth, regime.cu) > 0
          and regime.layout == 'TN' and regime.batch == regime.gsu == 1 and regime.mapping in (0, 1)
          and not (regime.rows % height or regime.cols % width or regime.depth % regime.tile[2]), 'unsupported panel')
    band = min(8, bands)
    check(not (bands % band or across % band or band & (band - 1)), 'partial band')
    starts = effective(regime)
    if state in ('cap', 'transpose') and regime.mapping == 1:
        starts = min(band, starts)
    if state == 'clamp':
        starts = 1
    check(starts > 0 and starts & (starts - 1) == 0, 'power-of-two start count')
    for origin in range(0, bands, band):
        for tile in range(across):
            for lane in range(band):
                row, col = tile, origin + lane
                if state == 'transpose':
                    swap = (row ^ col) & (band - 1)
                    row, col = row ^ swap, col ^ swap
                driver = col if state == 'native' and regime.mapping == 1 else row
                yield row, col, (driver % starts) << regime.shift


def cohort(regime, state):
    """Charge each *distinct* resident panel's K lag, not the full shared matrix per start."""
    issued = list(issue(regime, state))
    check(len({(row, col) for row, col, _ in issued}) == len(issued) == regime.tiles, 'not a permutation')
    if state != 'native':
        check(len({(row, phase) for row, _, phase in issued}) == regime.rows // regime.tile[0], 'not column USO')
    left, right, dest = widths(regime.dtype)
    height, width, depth = regime.tile
    lag_bytes, volume = 0, regime.rows * regime.cols * dest
    collisions = []
    for axis, size, word in ((0, height, left), (1, width, right)):
        addresses = [(item[axis] * size * regime.depth + item[2] * depth) * word for item in issued]
        local = []
        for offset in range(0, len(issued), regime.cu):
            panels = defaultdict(set)
            for item in issued[offset:offset + regime.cu]:
                panels[item[axis]].add(item[2])
            volume += len(panels) * size * word * regime.depth
            lag_bytes += sum(cyclic_lag(phases, regime.iters) for phases in panels.values()) * size * depth * word
            local.append(coincidence(addresses[offset:offset + regime.cu]))
        collisions.append((mean(local), coincidence(addresses)))
    return math.log1p(lag_bytes / volume), collisions


def rdna_prices(regime, instructions, requirement='column'):
    """No IDs, timings, verdicts or peer constants. Lower estimates win; exact ties keep the simpler arm."""
    check(requirement == 'column', 'the driver and band edits only implement column USO')
    check(instructions is None or instructions > 0, 'expected positive loop length')
    left, right, _ = widths(regime.dtype)
    weights = (regime.rows * left, regime.cols * right)
    base_lag, base_pairs = cohort(regime, 'native')
    prices = {'native': 0.0}
    available = ('clamp', 'column', 'cap') + (('transpose',) if instructions and regime.mapping == 1 else ())
    for state in available:
        lag, pairs = cohort(regime, state)
        lost = sum(weight * max(0, local - first, global_ - second)
                   for weight, (local, global_), (first, second) in zip(weights, pairs, base_pairs, strict=True))
        setup = math.log1p(4 / (instructions * regime.iters)) if state == 'transpose' else 0
        prices[state] = lag - base_lag + PRIOR * lost / sum(weights) + setup
    choice = min(available, key=prices.get)
    return prices, choice


def previous_cap():
    """Diagnostic only. E1 and the band edit have identical starts on these ten plan cells."""
    for line, item in records(REVISION, PLAN).items():
        pin = int(item['solution_index'])
        if pin == -1:
            check(item['name'] == 'gate128', 'unexpected heuristic selection')
            pin = 10475
        tile = {10614: '64x256x32', 10555: '128x256x32', 10132: '128x128x32', 10475: '64x128x64'}
        words = [item[key].removesuffix('_r') for key in ('a_type', 'b_type', 'd_type')]
        regime = Regime(int(item['N_out']), int(item['tokens']), int(item['K']),
                        f'{words[0]}/{words[1]}->{words[2]}', tile.get(pin, '64x64x128'),
                        mapping=int(pin != 10475), shift=2 if pin in (10614, 10555, 10132) else 1)
        logs, choice = rdna_prices(regime, None)
        for option, reference in [('column', 'native'), ('cap', 'native'), ('cap', 'column')]:
            yield dict(panel='e1', arch=regime.arch, cell=item['name'], pin=pin, grid=regime.tiles,
                       source=f'{REVISION[:11]}:{PLAN}:{line}', option=option, reference=reference,
                       predicted_pct=100 * math.expm1(logs[option] - logs[reference]), proposal=choice)


def rdna_plans():
    for name, cell in sorted(CELLS.items()):
        pin = cell.pin
        dtype = {'hh': 'f16', 'fb': 'f8/bf8->f32', 'ff': 'f8/f8->f32', 'bb': 'bf8/bf8->f32'}[pin.dtype]
        regime = Regime(cell.rows, cell.columns, cell.depth, dtype, f'{pin.height}x{pin.width}x{pin.depth}',
                        mapping=int(cell.index != 10475), shift=2 if pin.depth == 32 else 1)
        logs, choice = rdna_prices(regime, pin.instructions)
        common = dict(arch='gfx1201', cell=name, pin=cell.index, grid=regime.tiles,
                      source='tools/col_ring/panel.py:CELLS.' + name)
        if cell.index != 10475:
            for option, reference in [('cap', 'native'), ('transpose', 'native'), ('transpose', 'cap')]:
                yield dict(panel='square', **common, option=option, reference=reference,
                           predicted_pct=100 * math.expm1(logs[option] - logs[reference]), proposal=choice)
        prefetch = 1 if pin.width == 256 else 2
        logs['ring'] = logs['column'] + math.log1p(-7 / pin.instructions * (1 - prefetch / regime.iters))
        ring_choice = min(('clamp', 'column', 'ring'), key=logs.get)
        for option, reference in [('column', 'native'), ('ring', 'column'), ('ring', 'native')]:
            yield dict(panel='ring', **common, option=option, reference=reference,
                       predicted_pct=100 * math.expm1(logs[option] - logs[reference]), proposal=ring_choice)


def plans():
    for arch in ('gfx942', 'gfx950'):
        for probe in read(f'data/feature_enable_p3_frozen_{arch}.csv'):
            regimes, prices, choice = predict(probe, arch)
            for edit, value in prices.items():
                increment = edit == 'steal_increment'
                yield dict(panel='p3', arch=arch, cell=probe['cell'], pin=probe['solution'], grid=regimes[edit].grid,
                           source=f"{probe['_path']}:{probe['_line']}", option=edit,
                           reference='queue' if increment else 'incumbent', predicted_pct=value,
                           proposal=('steal' if value < 0 else 'queue') if increment else choice)
    yield from rdna_plans()
    yield from previous_cap()


def manifest():
    nodes = [dict(id=key, kind=kind, label=label) for key, kind, label in (
        ('WorkGroupMapping', 'parameter', 'Issue band width'), ('SquareTranspose', 'feature', 'Transpose lanes'),
        ('KRing', 'feature', 'Ring address update'), ('PanelLag', 'mechanism', 'Phase span per resident panel'),
        ('PrefetchGlobalRead', 'parameter', 'Prefetched iterations'),
        ('LoopOps', 'regime', 'Scalar and vector operations per unroll'))]
    extra = [edge('band.width', 'WorkGroupMapping', 'TileGrid', 'derivation', 'issue', 'full WGM8',
                  'b=min(8,Y); permute within b by b squares'),
             edge('band.rotate', 'SquareTranspose', 'TileGrid', 'codegen', 'issue', 'complete squares',
                  'exchange the low log2(b) bits of the two tile coordinates'),
             edge('band.mask', 'TileGrid', 'StaggerU', 'substitution', 'issue', 'map1 to column USO, complete squares',
                  'use the lower of the effective count and b=min(8,Y); change K starts, not the tile', '+/-'),
             edge('band.setup', 'SquareTranspose', 'Latency', 'performance', 'rdna_prices', 'four scalar ops',
                  'log1p(4/(instructions*iterations))', '+'),
             edge('band.ops', 'LoopOps', 'Latency', 'derivation', 'rdna_prices', 'square or ring only',
                  'normalize scalar operations by the loop length'),
             edge('band.cohort', 'CU', 'PanelLag', 'derivation', 'cohort', 'one issued group per CU',
                  'partition the launch order into consecutive CU-sized chunks'),
             edge('band.volume', 'OperandBytes', 'PanelLag', 'derivation', 'cohort', 'distinct panels per cohort',
                  'sum(panel elements * word bytes * K) plus output bytes once'),
             edge('band.alias', 'CU', 'Coincidence', 'derivation', 'cohort', 'WGM8 or transpose',
                  'compare both CU-sized chunks and the complete launch'),
             edge('band.weight', 'OperandBytes', 'Coincidence', 'derivation', 'rdna_prices', 'A and B only',
                  'per operand bytes / (A bytes + B bytes)'),
             edge('band.pressure', 'Coincidence', 'Latency', 'performance', 'rdna_prices', 'native is adequate',
                  '0.5*sum(weight*max(0, local excess, whole launch excess))', '+'),
             edge('band.lag', 'K_START_SPREAD', 'PanelLag', 'performance', 'cohort', 'one group per CU',
                  'minimum cyclic span per panel times bytes per step', '+/-'),
             edge('band.time', 'PanelLag', 'Latency', 'performance', 'cohort', 'aligned full tiles',
                  'log1p(lag bytes/resident panel volume)', '+'),
             edge('ring.prefetch', 'PrefetchGlobalRead', 'KRing', 'derivation', 'rdna_plans', 'ring only',
                  'non-prefetched fraction=1-PGR/iterations'),
             edge('ring.time', 'KRing', 'Latency', 'performance', 'rdna_plans', 'ring codegen',
                  'log1p(-7*(1-PGR/iterations)/instructions)', '-')]
    for link in extra:
        link['provenance'] = link['provenance'].replace('codex_graph_model', 'codex_graph_external')
    edges = {link['id']: link for link in EDGES + extra}
    check(len(edges) == len(EDGES + extra), 'duplicate edge')
    column = [key for key in links('column').split()
              if key not in ('waves', 'shared', 'weight', 'cohort', 'pressure', 'reuse', 'rtime')]
    column += ['band.width', 'band.cohort', 'band.volume', 'band.alias', 'band.weight', 'band.pressure',
               'band.lag', 'band.time']
    paths = {edit: links(edit).split() for edit in ('sk3', 'queue', 'steal', 'steal_increment')}
    paths.update(column=column, cap=column + ['band.mask'],
                 transpose=column + ['band.mask', 'band.rotate', 'band.setup', 'band.ops'],
                 ring=column + ['ring.prefetch', 'ring.time', 'band.ops'])

    def endpoints(keys):
        return sorted({edges[key][field] for key in keys for field in ('source', 'target')})

    active = sorted(set().union(*paths.values()) | {'clamp', 'cohort', 'pressure', 'reuse'})
    return dict(schema_version='codex.delta/1:extension/1', id='cx.external', session='codex-graph',
                source_revision=BASE, base='graph/edits/codex-graph-recovery.json', nodes=nodes, edges=extra,
                scope='retrospective; some outcomes already known; no fitting or measurement',
                forecast_revision=FREEZE, predicted_delta='graph/codex/external-plan.csv:predicted_pct',
                measured_delta='graph/codex/external-results.csv:observed_pct', evidence='graph/codex/external-results.csv:evidence',
                scorecard='graph/codex/external-scores.csv', device_sensitivity='graph/codex/external-device.csv',
                key=['panel', 'arch', 'cell', 'option', 'reference'], unit='latency percent vs reference',
                node_ids=endpoints(active), edge_ids=active,
                paths=[dict(id='cx.external.' + edit, option=edit, edge_ids=keys, node_ids=endpoints(keys))
                       for edit, keys in paths.items()],
                ops=[dict(op='rewire_edge', edge_id='driver', mapping=0),
                     dict(op='rewire_edge', edge_id='mask', via='band.mask', value='min(SU_eff,min(8,Y))'),
                     dict(op='rewire_edge', edge_id='cohort', value='WGM8 or low-bit transpose, group by CU'),
                     dict(op='add_node', node='SquareTranspose', via='band.rotate'),
                     dict(op='rewire_edge', edge_id='reuse', value='minimal cyclic cover of distinct panel phases'),
                     dict(op='rewire_edge', edge_id='pressure', value='max excess local or global alias vs shipped'),
                     dict(op='add_node', node='KRing', value='7 scalar operations per non-prefetched step saved'),
                     dict(op='add_node', node='StreamK', via='tail'),
                     dict(op='add_node', node='DynamicWorkQueue', via='claims'),
                     dict(op='add_node', node='WorkQueueStealing', via='steal')],
                regime='RDNA WGM8 full squares or P3 frozen grid-based incumbents',
                graph_path='tools/codex_graph_external.py:rdna_prices; tools/codex_graph_p3.py:predict')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    forecasts = list(plans())
    keys = {(row['panel'], row['arch'], row['cell'], row['option'], row['reference']) for row in forecasts}
    check(len(keys) == len(forecasts) == 183, 'plan coverage')
    publish(FORECAST, table(forecasts), args.check)
    publish(RECORD, json.dumps(manifest(), indent=2, allow_nan=False) + '\n', args.check)
    print(len(forecasts), 'forecasts; no timing files read')


if __name__ == '__main__':
    main()

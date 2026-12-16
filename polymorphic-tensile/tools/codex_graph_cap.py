#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_cap.py [--check] (fetch pt/uso-col-parity first).

Price a later column start-count cap with the independent, unfitted graph.
All measurements are pre-existing. Do not pool them with training or LOCO.
"""

import argparse
import json
import math
import re
from dataclasses import replace
from itertools import combinations, product
from statistics import median

from codex_graph_audit import records
from codex_graph_evidence import ROOT, check, collect, percent, publish
from codex_graph_model import PRIOR, rdna_service, span
from codex_graph_schema import EDGES, links


REVISION = 'dd1c03e7ec3aef072dc079465230156a60e5a48f'
PLAN = 'bench/gfx1201/results/uso_col_parity_cells_gfx1201.csv'
PREFIX = 'data/uso_col_parity_inproc_'
RUNS = PREFIX + 'runs_gfx1201.csv'
SUMMARY = PREFIX + 'summary_gfx1201.csv'
INTERVALS = PREFIX + 'intervals_gfx1201.csv'
BASE = 'graph/edits/codex-graph-recovery.json'


def handoff_cap(native, patch, proof):
    """Conservative structural match, not dispatch authority. Unknown host facts never qualify."""
    fields = ('rows', 'cols', 'depth', 'batch', 'gsu', 'mapping', 'stagger', 'shift')
    values = (getattr(native, name, None) for name in fields)
    if (any(not isinstance(value, int) or isinstance(value, bool) for value in values) or
            not isinstance(native.mt, str) or not re.fullmatch(r'[1-9][0-9]{0,8}(x[1-9][0-9]{0,8}){2}', native.mt)):
        return None
    required = dict(uso=2, grouped=False, persistent=False, fusedA2A=False, summations=1, defaultControls=True)
    if patch == 'band':
        required.update(uid=366143595390346780, WGM=8, WGMXCC=1, internalStagger=True, strided=True,
                        dense=True, betaZero=True, noEpilogue=True, deviceScalarAlpha=False)
    if (patch not in ('band', 'E1g') or not isinstance(proof, dict) or proof.keys() != required.keys() or
            any(type(proof[key]) is not type(value) or proof[key] != value for key, value in required.items())):
        return None
    if (native.arch != 'gfx1201' or native.layout != 'TN' or native.batch != 1 or native.gsu != 1 or
            native.mapping != 1 or native.stagger not in (2, 4, 8, 16, 32, 64) or
            min(native.rows, native.cols, native.depth, *native.tile) <= 0 or not 0 <= native.shift <= 31 or
            native.depth % native.tile[2]):
        return None
    if patch == 'band':
        match = (native.dtype in ('f16', 'f16/f16->f16') and native.tile == (128, 256, 32) and
                 native.stagger == 32 and native.shift == 2 and native.cols == 512 and
                 (native.rows, native.depth) in ((14336, 4096), (8192, 8192), (28672, 8192)))
        return 2 if match else None
    shipped = span(native)
    ceiling = 1 << (shipped - 1).bit_length()
    return ceiling if shipped >= 2 and ceiling < span(replace(native, mapping=0)) else None


def forecast(native):
    """Retrospective word reconstruction only. Use handoff_cap for a guarded proposal."""
    column = replace(native, mapping=0)
    shipped = span(native)
    ceiling = 1 << (shipped - 1).bit_length()
    fires = native.mapping == 1 and shipped >= 2 and ceiling < span(column)
    cap = replace(column, stagger=ceiling) if fires else column
    base, trigger, edit = [rdna_service(cell, 'keep') for cell in (native, column, cap)]
    effect = edit - trigger
    estimates = dict(col_off=(trigger - base).delta(), e1_off=(edit - base).delta(), e1_col=effect.delta())
    return (native, column, cap), dict(
        starts=[shipped, span(column), span(cap)], fires=fires,
        predicted_pct={key: round(value, 6) for key, value in estimates.items()},
        e1_col_envelope_pct=sorted(round(effect.delta(limit), 6) for limit in (0, 1)),
        log_pressure=round(PRIOR * effect.pressure, 9), log_reuse=round(effect.reuse, 9),
        propose='cap' if estimates['e1_col'] < 0 else 'keep_column')


def ratios(runs):
    for row in runs:
        check(0 < float(row['off_us']) < math.inf and 0 <= float(row['inproc_floor_pct']) < math.inf,
              'invalid process time or floor')
        check(all(-100 < float(row[key]) < math.inf for key in ('on_vs_off_pct', 'x_vs_off_pct', 'nul_vs_off_pct')),
              'invalid latency ratio')
    by_arm = {arm: [row for row in runs if row['lib'] == arm] for arm in ('col', 'e1')}
    for arm in by_arm.values():
        check([int(row['rep']) for row in arm] == list(range(1, 10)) and
              all(row['rounds'] == '15' for row in arm), 'process coverage')

    def ratio(left, right, field='x_vs_off_pct'):
        return percent(100 + float(left[field]), 100 + float(right[field]))

    col, cap = by_arm['col'], by_arm['e1']
    within = median(abs(ratio(left, right)) for group in (col, cap) for left, right in combinations(group, 2))
    between = median(abs(ratio(left, right, 'on_vs_off_pct')) for left, right in product(cap, col))
    internal = median(float(row['inproc_floor_pct']) for row in runs)
    paired = sorted(ratio(left, right) for left, right in zip(cap, col, strict=True))
    return dict(col_vs_off_pct=median(float(row['x_vs_off_pct']) for row in col),
                e1_vs_off_pct=median(float(row['x_vs_off_pct']) for row in cap),
                e1_vs_col_pct=median(ratio(left, right) for left, right in product(cap, col)),
                tol_pct=max(0.3, within, between, internal), e1_vs_col_matched_median=paired[4],
                e1_vs_col_matched_lo=paired[1], e1_vs_col_matched_hi=paired[7])


def validate_case(case, summary, interval):
    name = case['name']
    check(summary['cell'] == interval['cell'] == name, 'summary key')
    request = '-1' if name == 'gate128' else summary['solution']
    check(case['solution_index'] == request and int(summary['solution']) >= 0, 'pin mismatch')
    check(summary['runs_col'] == summary['runs_e1'] == interval['n'] == '9', 'summary coverage')
    check(interval['ranks'] == '2..8' and interval['nominal_coverage'] == '0.9609', 'interval contract')
    check(0 < float(summary['off_us']) < math.inf, 'summary clock')


def path_nodes(graph, path):
    edges = {edge['id']: edge for edge in graph['edges']}
    check(graph['schema_version'] == 'codex.delta/1' and len(edges) == len(graph['edges']) and
          edges == {edge['id']: edge for edge in EDGES}, 'base edge definitions')
    nodes = {edges[key][field] for key in path for field in ('source', 'target')}
    check(nodes <= {node['id'] for node in graph['nodes']}, 'absent path node')
    return sorted(nodes)


def replay():
    originals = [row for row in collect() if row.scope == 'test' and row.regime.arch == 'gfx1201']
    plan = records(REVISION, PLAN)
    estimates = records(REVISION, SUMMARY)
    intervals = records(REVISION, INTERVALS)
    runs = records(REVISION, RUNS)
    check(len(plan) == len(estimates) == len(intervals) == 10 and len(runs) == 180, 'coverage')
    for line, case in plan.items():
        name, summary = case['name'], estimates[line]
        validate_case(case, summary, intervals[line])
        pin = summary['solution']
        matches = [row for row in originals if row.pin == pin]
        check(len({(row.regime.mt, row.regime.stagger, row.regime.mapping, row.regime.shift,
                    row.regime.gsu, row.regime.layout) for row in matches}) == 1, 'ambiguous pin')
        inputs = [case[field].removesuffix('_r') for field in ('a_type', 'b_type', 'd_type')]
        native = replace(matches[0].regime, rows=int(case['N_out']), cols=int(case['tokens']),
                         depth=int(case['K']), dtype=f'{inputs[0]}/{inputs[1]}->{inputs[2]}')
        check(native.gsu == 1 and native.layout == 'TN' and not native.depth % native.tile[2], name)
        variants, prediction = forecast(native)
        for label, cell in zip(('off', 'col', 'e1'), variants, strict=True):
            word = cell.mapping << 29 | cell.shift << 24 | cell.stagger << 16 | cell.gsu
            check(word == int(summary['word_' + label], 16), 'word mismatch: ' + name)
        lines = [number for number, row in runs.items() if row['cell'] == name]
        check(lines == list(range(lines[0], lines[0] + 18)), 'non-contiguous run frame')
        actual = ratios([runs[number] for number in lines])
        for field, value in actual.items():
            target = intervals[line] if 'matched' in field else summary
            check(abs(value - float(target[field])) <= 0.002, f'{name}: {field}')
        lower, upper = prediction['e1_col_envelope_pct']
        disjoint = lower > actual['e1_vs_col_matched_hi'] or upper < actual['e1_vs_col_matched_lo']
        yield dict(id='cx.cap.' + name, pin=pin, shape=[native.rows, native.cols, native.depth],
                   dtype=native.dtype, tile=native.mt, shift=native.shift, **prediction,
                   disjoint_matched_interval=disjoint,
                   measured_pct={field: round(value, 6) for field, value in actual.items()},
                   evidence=[f'{PLAN}:{line}', matches[0].geometry, f'{RUNS}:{lines[0]}-{lines[-1]}',
                             f'{SUMMARY}:{line}', f'{INTERVALS}:{line}'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    cells = list(replay())
    graph = json.loads((ROOT / BASE).read_text())
    path = links('column').split()
    nodes = path_nodes(graph, path)
    record = dict(schema_version='codex.delta/1:extension/1', id='cx.cap', session='codex-graph',
                  base=BASE, source_revision=REVISION, scope='retrospective; no new measurements or fit',
                  node_ids=nodes, edge_ids=path, regime='gfx1201 TN, dense, GSU1, batch1, column USO',
                  ops=[dict(op='rewire_edge', edge_id='driver', mapping=0),
                       dict(op='rewire_edge', edge_id='mask', parameter='StaggerU',
                            value='ceil_pow2(S_ship)', guard='native map1; 2 <= S_ship <= value < S_col')],
                  graph_path='tools/codex_graph_cap.py:forecast; 100*expm1(log_pressure + log_reuse)',
                  handoff=dict(rule='tools/codex_graph_cap.py:handoff_cap', revision='423a131c1c6',
                               scope='geometry replay only; host facts absent from these plans, no dispatch credit',
                               guard='require explicit single problem, nonpersistent, fusedA2A=false, one summation, '
                                     'resolved GSU1, exact K/DU, mapping 1, default controls, column-only USO'),
                  alpha=PRIOR, envelope='analytic min/max over 0 <= alpha <= 1; monotone in alpha',
                  unit='latency percent; E1=capped, COL=ordinary column, OFF=shipped; E1/COL is incremental',
                  costs='no pack or new device kernel; host overhead unpriced', cells=cells)
    output = ROOT / 'graph/edits/codex-graph-cap.json'
    publish(output, json.dumps(record, indent=2, allow_nan=False) + '\n', args.check)
    print(len(cells), 'cells confirmed;', sum(row['fires'] for row in cells), 'changed words')


if __name__ == '__main__':
    main()

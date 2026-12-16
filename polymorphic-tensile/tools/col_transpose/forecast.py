#!/usr/bin/env python3
"""Usage: python3 -B forecast.py [--write]. CPU only; fetch both graph branches first."""

import argparse
from collections import defaultdict
from dataclasses import replace
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'tools'))
from col_ring.panel import CELLS, SCOPED, ensure

CORE = '0f454eb8040e338aa2beab89e3c2b0ec8664231e'
PEER = '5184050d3c3b5ab8171341185d28a15591bdadcf'
RECORD = PROJECT / 'graph/edits/codex-col-transpose-issue-lag.json'
NAMES = ('bb512', 'fb512', 'ff512', 'kv2048', 'kv8192')
PATH = ['der:StaggerUMapping->K_START_SPREAD', 'der:WorkGroupMapping->CONCURRENCY_WINDOW',
        'der:CONCURRENCY_WINDOW->SHARED_OPERAND_REUSE', 'perf:SHARED_OPERAND_REUSE->TIME']


def models(folder):
    for commit, paths in [(CORE, ['tools/graph_core.py', 'graph/graph-v2.json', 'graph/param-graph.json']),
                          (PEER, [f'tools/codex_graph_{part}.py' for part in
                                  ('model', 'external', 'evidence', 'schema', 'p3', 'audit', 'cap')])]:
        for relative in paths:
            target = folder / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(subprocess.check_output(
                ['git', 'show', f'{commit}:polymorphic-tensile/{relative}'], cwd=PROJECT))
    sys.path.insert(0, str(folder / 'tools'))
    import graph_core as core
    import codex_graph_external as peer
    graph = core.Graph()
    ensure(set(PATH) <= {edge.get('id') for edge in graph.edges}, 'graph path changed')
    return core, graph, peer


def compensation(regime, fanout, prefetch, last_cache_bytes):
    """Geometry-only proposal on eligible dense, static TN incumbents, not an enable."""
    height, width, depth = regime.tile
    across = regime.rows // height
    bands = regime.cols // width
    eligible = (regime.arch == 'gfx1201' and regime.layout == 'TN' and regime.dtype == 'f16'
                and regime.batch == regime.gsu == 1 and regime.mapping == 1 and regime.shift == 2
                and regime.stagger == 32 and not (regime.rows % height or regime.cols % width
                or regime.depth % depth) and height == width and depth == 32 and across == 8
                and bands % 8 == 0 and min(bands, regime.stagger, regime.iters >> regime.shift) > across
                and fanout == (1, 2) and prefetch == 2 and 2 * regime.cols * regime.depth >= last_cache_bytes)
    if not eligible:
        return None
    interval = (1 << regime.shift) * fanout[0] // fanout[1]
    ensure(interval == prefetch, 'new click must cover the pipeline')
    return {'WGM': 1, 'shift': interval.bit_length() - 1}


def load_pressure(peer, regime, issued, fanout):
    """Count nominal issue bytes, not cache-line traffic or DRAM reads."""
    height, width, depth = regime.tile
    left, right, dest = peer.widths(regime.dtype)
    capacity = regime.rows * regime.cols * dest
    lag = repeats = neighbors = 0
    for offset in range(0, len(issued), regime.cu):
        window = issued[offset:offset + regime.cu]
        ensure(len(window) == regime.cu, 'partial window')
        neighbors += len(window) - 1
        repeats += sum(prev[2] == curr[2] for prev, curr in zip(window, window[1:]))
        for axis, size, word in ((0, height, left), (1, width, right)):
            panels = defaultdict(set)
            for item in window:
                panels[item[axis]].add(item[2])
            step_bytes = fanout[axis] * size * word * depth
            capacity += len(panels) * step_bytes * regime.iters
            lag += sum(peer.cyclic_lag(phases, regime.iters) for phases in panels.values()) * step_bytes
    return lag / capacity, repeats / neighbors


def price(core, graph, peer, case):
    pin = case.pin
    half = pin.dtype == 'hh'
    dtype = {'hh': 'f16', 'bb': 'bf8/bf8->f32', 'fb': 'f8/bf8->f32', 'ff': 'f8/f8->f32'}[pin.dtype]
    regime = peer.Regime(case.rows, case.columns, case.depth, dtype,
                         f'{pin.height}x{pin.width}x{pin.depth}', mapping=1, shift=2 if half else 1)
    native = dict(arch=regime.arch, M=case.rows, N=case.columns, K=case.depth, MT0=pin.height,
                  MT1=pin.width, DU=pin.depth, SU=32, shift=regime.shift, mapping=1, WGM=8, PGR=2,
                  batch=1, GSU=1, dtype='f16' if half else 'fp8', transA='T', transB='N')
    base_state = core.mechanism_state(native)
    mask = core.e1_start_count(native)
    ensure(mask == (None if half else 8), 'E1g mask')
    trigger = 'add_node(USO,mode=2)' + (';set(StaggerU=8)' if mask else '')
    constants = core.load_constants(None)
    current = core.predict(native, core.parse_edit(trigger), constants, graph=graph)
    ensure(not current['refusals'] and current['edited']['mapping'] == 0, 'column closure')
    fanout = (1, 2)
    proposal = compensation(regime, fanout, 2, graph.v2['arch']['gfx1201']['mall_mb'] << 20)
    candidate = trigger + (';set(WorkGroupMapping=1,strideShift=1)' if proposal else '')
    result = core.predict(native, core.parse_edit(candidate), constants, graph=graph)
    ensure(not result['refusals'] and result['edited']['mapping'] == 0, 'proposal refused')
    states = {arm: core.mechanism_state(cell) for arm, cell in
              [('A', native), ('E', current['edited']), ('P', result['edited'])]}
    ensure(base_state['n_resident'] == regime.cu, 'different window')
    issue = {arm: list(peer.issue(regime, kind)) for arm, kind in
             [('A', 'native'), ('E', 'cap'), ('T', 'transpose')]}
    ensure(all(item[2] == (item[0] % (mask or 32)) << regime.shift for item in issue['E']), 'cap order')
    issue['P'] = issue['E']
    if proposal:
        ensure(proposal == {'WGM': 1, 'shift': 1}, 'unexpected edit')
        issue['P'] = []
        for serial, (row, col, phase) in enumerate(issue['T']):
            ensure(core.wgm_tile(serial, 8, case.columns // pin.width, 1) == (row, col), 'not the square')
            ensure(phase == row << regime.shift, 'wrong old phase')
            issue['P'].append((row, col, row << proposal['shift']))
    pressure = {arm: load_pressure(peer, regime, seq, fanout) for arm, seq in issue.items()}
    reference = pressure['A'][0]
    setup = 4 / (pin.instructions * regime.iters)
    logs = {arm: ((0.5 + 0.5 * equal) * math.log((1 + lag) / (1 + reference)) if proposal else 0)
            + (math.log1p(setup) if arm == 'T' else 0) for arm, (lag, equal) in pressure.items()}
    pairs = ('E/A', 'T/A', 'P/A', 'P/T', 'P/E', 'T/E')
    predictions = {pair: round(100 * math.expm1(logs[pair[0]] - logs[pair[2]]), 6) for pair in pairs}
    peer_logs, _ = peer.rdna_prices(regime, pin.instructions)
    peer_proposal = peer_logs['cap']
    if proposal:
        shorter = replace(regime, shift=proposal['shift'])
        ensure(list(peer.issue(shorter, 'transpose')) == issue['P'], 'unmatched proposal')
        lag, pairs_new = peer.cohort(shorter, 'transpose')
        lag_base, pairs_base = peer.cohort(regime, 'native')
        lost = [max(0, new[0] - old[0], new[1] - old[1]) for new, old in zip(pairs_new, pairs_base)]
        ensure(lost[0] == lost[1], 'asymmetric alias penalty')
        peer_proposal = lag - lag_base + peer.PRIOR * lost[0]
    return dict(full_index=case.index, scoped_index=SCOPED[case.index], source_index=pin.source,
                uid=str(pin.uid), symbol_sha256=pin.symbol, dtype=dtype, geometry=[case.rows, case.columns, case.depth],
                tile=list(regime.tile), groups=case.groups, edit=candidate, changes_E=bool(proposal),
                window={arm: [state[key] for key in ('S_stagger', 'S', 'D_g', 'D_g_B', 'reuse_excess')]
                        for arm, state in states.items()}, lag_and_equal=pressure,
                core_pct={'E/A': current['delta_pct'], 'P/A': result['delta_pct']},
                peer_pct={pair: round(100 * math.expm1(cost), 6) for pair, cost in
                          [('E/A', peer_logs['cap']), ('T/A', peer_logs['transpose']), ('P/A', peer_proposal)]},
                predicted_pct=predictions)


def record():
    with tempfile.TemporaryDirectory() as root:
        core, graph, peer = models(Path(root))
        cells = {name: price(core, graph, peer, CELLS[name]) for name in NAMES}
    ensure([name for name in NAMES if cells[name]['changes_E']] == ['kv8192'], 'treatment set')
    return dict(id='codex-col-transpose-issue-lag', base='0b9ed7ad655', models={'core': CORE, 'peer': PEER},
                regime='Single full dense TN gfx1201, static GSU1, no epilogue, DTVB, WGM8, PGR2; see forecast.py:compensation',
                ops=['add_node(USO,mode=2)', 'add_node(ISSUE_WEIGHTED_K_LAG)',
                     'rewire_edge(SHARED_OPERAND_REUSE,ISSUE_WEIGHTED_K_LAG)',
                     'remove_node(SquareTranspose)', 'set(WorkGroupMapping=1,strideShift=1)'],
                nodes=['StaggerUMapping', 'WorkGroupMapping', 'K_START_SPREAD', 'CONCURRENCY_WINDOW',
                       'SHARED_OPERAND_REUSE', 'DirectToVgprB', 'strideShift', 'ISSUE_WEIGHTED_K_LAG', 'TIME'],
                graph_path=PATH,
                new_edges=[['CONCURRENCY_WINDOW', 'ISSUE_WEIGHTED_K_LAG', 'ordered phase repeats'],
                           ['SHARED_OPERAND_REUSE', 'ISSUE_WEIGHTED_K_LAG', 'cyclic span per panel'],
                           ['DirectToVgprB', 'ISSUE_WEIGHTED_K_LAG', 'load fanout from issued vector bytes'],
                           ['ISSUE_WEIGHTED_K_LAG', 'strideShift', 'halve step for doubled fanout'],
                           ['ISSUE_WEIGHTED_K_LAG', 'TIME', 'positive, cache-capacity gated log ratio']],
                arms={'A': 'SU-on', 'N': 'second A', 'E': 'E1g', 'T': 'historical square + band cap',
                      'P': 'proposal; aliases E outside treatment'},
                window_fields=['S_stagger', 'S', 'D_g', 'D_g_B', 'reuse_excess'],
                units='100*(device time ratio - 1); positive is slower', predicted=cells,
                evidence=['notes/codex-col-transpose.md', 'tools/col_transpose/forecast.py:price'], measured=None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    expected = record()
    for name, row in expected['predicted'].items():
        print(name, row['predicted_pct'], 'core', row['core_pct'], 'peer', row['peer_pct'])
    if args.write:
        with RECORD.open('x') as output:
            json.dump(expected, output, indent=2, allow_nan=False)
            output.write('\n')
    actual = json.loads(RECORD.read_text())
    actual['measured'] = None
    ensure(actual == json.loads(json.dumps(expected)), 'frozen design drift')

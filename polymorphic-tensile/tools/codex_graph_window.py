#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_window.py [--check] (Git + CPU only).

Compare two frozen cap paths on the same interventions. Test the first
resident-window model analytically, without learning a reuse coefficient.
"""

import argparse
import json
from collections import Counter
from tempfile import TemporaryDirectory

from codex_graph_audit import records, text
from codex_graph_cap import replay
from codex_graph_compare import load_peer
from codex_graph_evidence import ROOT, check, publish
from codex_graph_external import BASE, FREEZE, manifest
from codex_graph_external_score import score_rows
from codex_graph_peer_p3 import configuration, metrics
from codex_graph_revised import LEDGER, REVISED


def probes(core, graph):
    """Snapshot-specific counterexamples; no assertion about an evolving branch."""
    prior = core.load_constants(None)
    gate = dict(arch='gfx1201', dtype='f16', M=14336, N=128, K=4096, batch=1, MT0=64, MT1=128,
                DU=64, SU=32, mapping=0, shift=1, GSU=1, WGM=8, PGR=2)
    clamp, column = 'add_node(USO,mode=1)', 'add_node(USO,mode=2)'
    actions = core.parse_edit(clamp)
    plain = core.predict(gate, actions, prior, graph=graph)
    removed = {}
    for kind in ('clamp', 'perf'):
        cut = dict(graph, edges=[item for item in graph['edges'] if item['kind'] != kind])
        removed[kind] = core.predict(gate, actions, prior, graph=cut)['delta_pct']
    recovered = core.apply_edit(plain['edited'], core.parse_edit(column), graph=graph)[0]
    direct = core.apply_edit(gate, core.parse_edit(column), graph=graph)[0]
    check(recovered == direct and recovered['SU'] == 32, 'noncomposing clamp')
    refusal = core.compensate(dict(gate, handwritten=True), clamp, 'both', k=prior, available=('WORKSPACE',),
                              graph=graph)
    refused = [item['edit'] for item in refusal['ranked'] if not item['admissible']]
    plan = records(BASE, 'data/feature_enable_p3_frozen_gfx942.csv')[5]
    check(plan['cell'] == '11', 'wrong P3 case')
    menu = core.compensate(configuration(plan, 'gfx942'), 'add_node(StreamK)', 'none', k=prior, graph=graph)
    comp = [item['edit'] for item in menu['ranked'] if item['edge'] and item['edge'].endswith('~StaggerU')]
    conflicts = {}
    for edit in ('add_node(USO,mod=2)', 'set(StaggerU=0,StaggerU=32)', 'add_node(StreamK,grid=-5,parts=0)',
                 'add_node(WorkQueueStealing);add_node(StreamK,WA=static)'):
        state, _, rejected = core.apply_edit(gate, core.parse_edit(edit), graph=graph)
        conflicts[edit] = {key: state.get(key) for key in ('uso', 'SU', 'WQS', 'WA', 'sk_grid', 'sk_parts')}
        conflicts[edit]['refusals'] = rejected
    large = dict(gate, M=28672, N=512, K=8192, MT0=128, MT1=256, DU=32, shift=2, PGR=1)
    previous = core.CONCURRENCY
    try:
        core._STATE_MEMO.clear()
        core.CONCURRENCY = 'window'
        first = core.mechanism_state(large)
        split = core.mechanism_state(dict(large, GSU=4, SU=0))
        core.CONCURRENCY = 'rectangle'
        cached = core.mechanism_state(large)
        fresh = core._mechanism_state(large)
    finally:
        core.CONCURRENCY = previous
        core._STATE_MEMO.clear()
    counters = [{key: item[key] for key in ('n_resident', 'reuse_excess')} for item in (first, cached, fresh)]
    return dict(gate=gate, clamp_pct=plain['delta_pct'], after_kind_cut_pct=removed, restored_su=recovered['SU'],
                refused_but_ranked=refused, unrelated_ranked_on_gfx942_cell11=comp, accepted=conflicts,
                large=large, window_cached_rectangle_fresh_rectangle=counters,
                split4=dict(n_resident=split['n_resident'], distinct_starts=split['S'],
                            nominal_workers=core.arch_of(large)['cu'], tiles0=split['tiles0']),
                duplicate_ids=[key for key, count in Counter(node['id'] for node in graph['nodes']).items() if count > 1])


def compare(core, ingest):
    cases = {item['id'].removeprefix('cx.cap.'): item for item in replay()}
    inputs = {(row['panel'], row['cell'], row['reference']): row for row in score_rows() if row['option'] == 'cap'}
    prior = core.load_constants(None)
    check(prior['kappa_reuse'] == 0, 'nonzero reuse prior')
    for line, row in records(REVISED, LEDGER).items():
        if row['edit_id'] not in ('ccp_band_FA', 'ucp_E1'):
            continue
        panel = 'square' if row['edit_id'] == 'ccp_band_FA' else 'e1'
        name, = [entry[5:] for entry in row['tags'].split(';') if entry.startswith('cell=')]
        base = ingest.row_cell(row)
        base.pop('base_us', None)
        column, mask = row['edit'].split(';')
        column_state, _, refused = core.apply_edit(base, core.parse_edit(column))
        check(not refused, 'column refused')
        from_native = core.predict(base, core.parse_edit(row['edit']), prior)
        from_column = core.predict(column_state, core.parse_edit(mask), prior)
        check(from_native['edited'] == from_column['edited'] and not from_native['refusals'], 'cap closure')
        states = [core.mechanism_state(case) for case in (base, column_state, from_native['edited'])]
        paths = [('native', from_native)] + ([('column', from_column)] if panel == 'e1' else [])
        for reference, estimate in paths:
            item = inputs[panel, name, reference]
            check(item['pin'] == row['solution'] and int(item['grid']) == states[0]['regime']['wg'], 'wrong solution')
            observed = item['observed_pct']
            if reference == 'native':
                check(abs(observed - float(row['meas_pct'])) < 0.00051, 'native contrast')
            interval = None
            if reference == 'column':
                measure = cases[name]['measured_pct']
                interval = [measure['e1_vs_col_matched_' + side] for side in ('lo', 'hi')]
            yield dict(id='cx.window.' + '.'.join([panel, name, reference]), panel=panel, cell=name,
                       pin=row['solution'], peer_line=line, reference=reference, observed_pct=observed,
                       guard_pct=item['noise_pct'], scope=item['scope'], independent=float(item['predicted_pct']),
                       core=estimate['delta_pct'], matched_interval_pct=interval,
                       scaled_rho=states[0]['rho'] / prior['rho0'],
                       reuse=[state['reuse_excess'] for state in states],
                       diversity=[[state['D_g'], state['D_g_B']] for state in states],
                       evidence=item['evidence'], forecast_line=item['forecast_line'])


def bound(rows):
    changes = {row['cell']: row for row in rows if row['reference'] == 'column'}
    gated = changes['pin10555-70b-gateup-512']
    query = changes['pin10555-70b-q-512']
    check(gated['reuse'] == query['reuse'] and gated['scaled_rho'] < query['scaled_rho'], 'monotonicity premise')
    check(gated['reuse'][2] < gated['reuse'][1] and gated['reuse'][2] >= 0, 'cap excess ordering')
    minimum = (100 + gated['core']) / (100 + query['core'])
    maximum = (100 + gated['matched_interval_pct'][1]) / (100 + query['matched_interval_pct'][0])
    check(minimum > maximum, 'overlapping ranges')
    fixed = [item['id'] for item in changes.values() if item['core'] == 0 and item['reuse'][1] == item['reuse'][2]
             and item['matched_interval_pct'][1] < 0]
    check(len(fixed) == 3, 'fp8 coverage')
    return dict(domain='kappa_reuse >= 0, other graph-core constants at prior',
                effect='multiply by ((1+(r*(1+k*F))^4)/(1+(r*(1+k*C))^4))^(1/4), F<C',
                pair=[gated['id'], query['id']], predicted_gate_over_q_min=minimum,
                interval_gate_over_q_max=maximum, fixed_zero_outside_interval=fixed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    graph = json.loads(text(REVISED, 'graph/graph-v2.json'))
    with TemporaryDirectory() as folder:
        core, ingest = load_peer(folder, REVISED)
        checks = probes(core, graph)
        rows = list(compare(core, ingest))
    check(len(rows) == 23, 'missing cap estimate')
    scores = []
    for panel, ref in (('square', 'native'), ('e1', 'native'), ('e1', 'column')):
        frame = [row for row in rows if row['panel'] == panel and row['reference'] == ref]
        for field in ('independent', 'core'):
            scores.append(dict(panel=panel, reference=ref, model=field, **metrics(frame, field)))
    extension = manifest()
    cap = next(path for path in extension['paths'] if path['option'] == 'cap')
    report = dict(schema_version=extension['schema_version'], id='cx.window', session='codex-graph',
                  scope='retrospective validation only; not new measurements or calibrated coefficients',
                  base='graph/edits/codex-graph-external.json', source_revision=BASE,
                  forecast_revision=FREEZE, peer_revision=REVISED, node_ids=cap['node_ids'], edge_ids=cap['edge_ids'],
                  ops=[dict(op='rewire_edge', edge_id='driver', mapping=0),
                       dict(op='rewire_edge', edge_id='mask', via='band.mask')],
                  regime='gfx1201 recorded TN full tiles, GSU1, column only; E1 changes only',
                  graph_path='cx.external.cap vs peer CONCURRENCY_WINDOW -> SHARED_OPERAND_REUSE -> TIME',
                  unit='latency percent vs reference', predicted_delta=['cells.independent', 'cells.core'],
                  measured_delta='cells.observed_pct', cells=rows, bound=bound(rows), scores=scores, probes=checks)
    publish(ROOT / 'graph/edits/codex-graph-window.json', json.dumps(report, indent=2, allow_nan=False) + '\n', args.check)
    print('verified window bound', report['bound'])
    for card in scores:
        print(card['panel'], card['reference'], card['model'], card['spearman'], card['med_abs_log'], card['within_one_floor'])


if __name__ == '__main__':
    main()

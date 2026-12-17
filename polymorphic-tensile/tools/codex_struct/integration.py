#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/integration.py [--write] — reproduce the frozen cuts in graph-v2."""

import argparse

import numpy as np

import device
import diagnostics
import model
import stats
import topology
from panel import CASES, EDITS, MAG, digest, encode, load, publish, require


REPLAY = EDITS / 'codex-struct-replay.json'


def cut(core, folder, raw, edge_id):
    document = load(raw)
    removed, = [edge for edge in document['edges'] if edge['id'] == edge_id]
    require(removed['type'] == 'perf' and removed['target'] == 'TIME', 'not a terminal performance edge')
    document['edges'].remove(removed)
    path = folder / 'cut.json'
    path.write_bytes(encode(document))
    graph = core.Graph(path)
    require(removed['source'] not in core.time_terms(graph), 'ineffective cut')
    return graph


def validate_extension(raw, frozen):
    require(digest(raw) == frozen['extended_sha256'], 'changed extended graph')
    document = load(raw)
    require(document['schema'] == frozen['graph_schema'], 'wrong overlay schema')
    live = {edge['id'] for edge in document['edges']}
    require(len(live) == len(document['edges']), 'duplicate edge id')
    for row in frozen['predictions'].values():
        require(set(row['edge_ids']) <= live, 'dead forecast link')
    return document


def proposal_cuts(core, folder, frozen):
    graph = model.extend(core, folder, frozen['overlay'])
    raw = (folder / 'extended.json').read_bytes()
    document = validate_extension(raw, frozen)
    full = core.time_terms(graph)
    prices = model.Services(**frozen['services'])
    results = {}
    for label, term in model.CONTROLS.items():
        edge_id = f'perf:{term}->TIME'
        variant = cut(core, folder, raw, edge_id)
        removed = full - core.time_terms(variant)
        require(removed == {term}, 'incorrect cut set')
        changed = []
        for key, row in frozen['predictions'].items():
            terms = set(row['arms'][0]['units_us'])
            require(terms <= full and terms == set(row['arms'][1]['units_us']), 'unpriced projection')
            missing = terms.intersection(removed)
            price = model.contrast(row['arms'], prices, cut=next(iter(missing), None))['delta_pct']
            require(price == row['prediction']['controls_pct'][label], 'cannot reproduce frozen control')
            if price != row['prediction']['delta_pct']:
                changed.append(key)
        results[edge_id] = dict(control=label, changed=changed)
    return dict(status='rejected; projections only', sha256=digest(raw), schema=document['schema'],
                nodes=len(document['nodes']), edges=len(document['edges']), terminal_cuts=results)


def fill_cut(core, folder, rows):
    registered = load(device.committed(topology.TOPOLOGY, model.TOPOLOGY_COMMIT))['predictions']
    pins = topology.binding()
    intact = core.Graph()
    ablated = cut(core, folder, (folder / topology.OVERLAY).read_bytes(), topology.FILL)
    prices = {name: record['value'] for name, record in core.PRIOR_CONSTANTS.items()}
    prices.update(load((folder / topology.CONSTANTS).read_bytes())['p3_constants'])
    results = {}
    for case in CASES:
        if case.role != 'test':
            continue
        key, pin = case.name, pins[case.index]
        row = rows[key]
        require(row['index'] == pin.index and row['uid'] == pin.uid and row['symbol_sha256'] == pin.symbol_sha256
                and row['problem'] == list(case.problem), 'identity mismatch')
        restored, removed = [topology.canonical(core, view, case, pin, prices) for view in (intact, ablated)]
        expected_cuts = ['GRID_FILL'] if case.family == 'under' else []
        require(removed == registered[key]['stale'] and removed['cuts'] == expected_cuts
                and restored == registered[key]['published'] and restored['recovery_pct'] == row['prices']['p3'],
                'not the archived controls')
        results[key] = dict(index=pin.index, trigger=case.trigger, edit=case.edit,
                            restored_pct=restored['recovery_pct'], cut_pct=removed['recovery_pct'],
                            measured_delta=row['measured_delta'], evidence=row['evidence'])
    require(list(results) == list(rows), 'support mismatch')
    return results


def paired_controls(edits, panel):
    rows = [edits[key] for key in panel['cases']]
    indices = [row['index'] for row in rows]
    losses = {name: np.array([stats.loss(row[field] if field else 0., row['measured_delta']) for row in rows])
              for name, field in [('model', 'restored_pct'), ('cut', 'cut_pct'), ('zero', None)]}
    kernel_losses = {name: np.array([np.median(column[np.equal(indices, pin)]) for pin in panel['pins']])
                     for name, column in losses.items()}
    results = {}
    for unit, values in [('problems', losses), ('equal_pin', kernel_losses)]:
        paired, _ = stats.paired(values)
        require(paired['model']['gap_ci'] == panel[unit]['p3']['gap_ci'], 'unpaired p3 control')
        control = paired['cut']
        results[unit] = dict(cut_vs_zero=control['gap_vs_zero'], cut_vs_zero_ci=control['gap_ci'],
                             restored_vs_cut=control['model_minus_control'],
                             restored_vs_cut_ci=control['model_minus_control_ci'])
    return results


def document():
    frozen, trials, primary = diagnostics.verified()
    with topology.snapshot() as (core, folder, hashes):
        edits = fill_cut(core, folder, trials['edits'])
        proposals = proposal_cuts(core, folder, frozen)
    changed = [key for key, item in edits.items() if item['cut_pct'] != item['restored_pct']]
    require(changed == primary['panels']['under']['cases'], 'not isolated to underfill')
    panels = {label: paired_controls(edits, panel) for label, panel in primary['panels'].items()}
    return dict(schema='codex-struct/replay/1', source=MAG, inputs=hashes, forecast=model.TOPOLOGY_COMMIT,
                result=diagnostics.SCORED, status='post hoc attribution of pre-acquisition controls, no acceptance',
                unit='latency percent vs trigger; paired median absolute log error gaps as in scores.json',
                operation='remove terminal performance edge at fixed p3; restore generator-defined graph',
                edge_id=topology.FILL, changed=changed, edits=edits, panels=panels, preview=proposals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = document()
    publish(REPLAY, result, args.write)
    print(result['edge_id'], result['changed'])
    print('pooled', result['panels']['pooled'])
    print('preview', result['preview'])

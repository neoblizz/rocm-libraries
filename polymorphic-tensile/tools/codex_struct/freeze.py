#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/freeze.py [--write] — ID replay and final prospective prices."""

import argparse
from copy import deepcopy
from statistics import mean, median

import device
import identify
import model
from panel import CASES, EDITS, HERE, MAG, digest, encode, publish, require
from topology import binding, snapshot


ID_REV = '4973b4d01778d7b0a3ddb79dae2ab45687c775db'
ID_RUN = '0fe321ab1b3d629b34efaff81bd95a2bb54414f8'
ID_RECORD = EDITS / 'codex-struct-identification.json'
CU_DEFAULT = 'der:archCaps.CUCount->CONCURRENCY_WINDOW'
WINDOW = ('archCaps.FillSlots', 'occupancy')


def deletion_sensitivity(series, direction):
    results = []
    for skip in range(identify.BLOCKS):
        subset = series[:skip] + series[skip + 1:]
        ratios = [mean(edit) / mean(reference) for reference, edit in subset]
        floors = [100 * median(abs(block[arm][1] - block[arm][0]) / mean(block[arm]) for block in subset)
                  for arm in (0, 1)]
        effect = 100 * (median(ratios) - 1)
        results.append(dict(delete_block=skip, null_pct=floors, delta_pct=effect,
                            admitted=max(floors) <= 5, resolved=direction * effect > max(floors)))
    return results


def correct_window(overlay):
    corrected = deepcopy(overlay)
    for source in WINDOW:
        corrected['edges'].append(dict(id=f'der:{source}->CONCURRENCY_WINDOW', source=source,
                                       target='CONCURRENCY_WINDOW', type='derivation',
                                       note='gfx1201 cap: explicit resident_wg = FillSlots * occupancy',
                                       provenance=[dict(type='derivation', at='tools/codex_struct/model.py:components')]))
    return corrected


def correct_links(case, links):
    if not case.cap:
        return links
    require(links.count(CU_DEFAULT) == 1, 'changed resident-window path')
    return [link for link in links if link != CU_DEFAULT] + [f'der:{source}->CONCURRENCY_WINDOW' for source in WINDOW]


def assemble():
    device.committed(HERE / 'topology.py', device.PRIOR_COMMIT)
    original = device.priors()
    require(encode(model.document()) == encode(original), 'cannot reproduce prior archive')
    trials = device.archived('id', ID_REV)
    require(trials['commit'] == ID_RUN, 'wrong ID acquisition')
    observed = trials.pop('series')
    services, decisions = identify.estimate(observed, original)
    for parameter, decision in decisions.items():
        decision['deletion_diagnostics'] = deletion_sensitivity(observed[decision['case']],
                                                                  1 if parameter == 'post' else -1)
    overlay = correct_window(original['overlay'])
    pins = binding()
    records, held = {}, {}
    with snapshot() as (core, folder, _):
        graph = model.extend(core, folder, overlay)
        live = {edge['id'] for edge in graph.v2['edges']}
        extended = digest((folder / 'extended.json').read_bytes())
        for case in CASES:
            pin = pins[case.index]
            row = model.project(core, graph, overlay, case, pin, services)
            prior = original['predictions'][case.name]
            row['edge_ids'] = correct_links(case, row['edge_ids'])
            require(set(row['edge_ids']) <= live, 'dead edge')
            row['prediction']['controls_pct']['p3'] = prior['prediction']['controls_pct']['p3']
            require(encode(row['prediction']) == encode(prior['prediction']), 'unexpected change to fallback price')
            row.update(symbol_sha256=pin.symbol_sha256, trial_batch=next((batch for batch, names in
                       device.BATCHES.items() if case.name in names), None))
            if case.role == 'test':
                held[case.name] = row
            elif case.role == 'id':
                observed_case = identify.reduce_blocks(observed[case.name])
                row.update(measured_delta=observed_case['delta_pct'], evidence='graph/codex-struct/raw/id-measure.txt')
                records[case.name] = row
    require(len(held) == 22 and len(records) == 3, 'support mismatch')
    common = dict(graph_schema=original['graph_schema'], model=MAG, prior_commit=device.PRIOR_COMMIT,
                  prior_sha256=digest(encode(original)), id_commit=ID_REV, services=vars(services),
                  identification='all priors retained; zero fitted coefficients',
                  regime=original['regime'], overlay=overlay, extended_sha256=extended)
    id_record = dict(schema='codex-struct/id/1', **common, evidence=trials, decisions=decisions, edits=records)
    frozen = dict(schema='codex-struct/forecast/1', **common, id_record_sha256=digest(encode(id_record)),
                  evidence='prospective; no test measurements', predictions=held)
    return id_record, frozen


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.write:
        require(not any((device.RAW / f'{batch}-gate.txt').exists() for batch in device.BATCHES if batch != 'id'),
                'test launches already recorded')
    receipt, forecast = assemble()
    publish(ID_RECORD, receipt, args.write)
    publish(device.FROZEN, forecast, args.write)
    for key, estimate in receipt['decisions'].items():
        diagnostics = estimate['deletion_diagnostics']
        print(key, 'identified', estimate['identified'], 'deleted null pass', sum(trial['admitted'] for trial in diagnostics),
              'deleted signed resolution', sum(trial['resolved'] for trial in diagnostics))

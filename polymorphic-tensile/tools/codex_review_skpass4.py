#!/usr/bin/env python3
"""Usage: codex_review_skpass4.py MAG_REV — check validation-filtered M3 freezes separately from protocol replay."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from codex_review_id4 import near, timeline
from codex_review_library import unique
from codex_review_mag import digest
from codex_review_phase3 import keyed
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_skplan4 import accounting_pair
from codex_review_skprice4 import NEUTRAL, audit as replay, estimate, folds, log_error, transfer
from codex_review_sktrials4 import EFREEZE, EPRICES, PARAMS, TOOL


REV = '048df86e664'
CONSTANTS = 'graph/graph-mag2-sk-constants-passpass.json'
LOCK = 'b78811f52e94f396b5ffbd0e2f0ee842fc4e86c1f3e43aba5feeaa7d465070ae'
PRICES = 'graph/eval/graph-mag2-sk-e-predictions-passpass.csv'
CHECKSUM = '157638f5ef3cca9dbad82fcff11484d6ac0910ce8e5e66f4b9c962df82f9544f'


def receipts(target):
    timeline(target, ((REV, (CONSTANTS, PRICES, PRICES + '.sha256')),), start=EFREEZE)
    source = published('graph-mag-2', REV)
    require(digest(target, CONSTANTS) == LOCK and digest(target, PRICES) == CHECKSUM and
            target.text(PRICES + '.sha256') == CHECKSUM + '  ' + Path(PRICES).name + '\n', 'pass/pass drift')
    result = json.loads(source.text(CONSTANTS), object_pairs_hook=unique)
    prior = published('graph-mag-2', result['model_commit'])
    require(ancestor(prior.rev, source.rev), 'unknown fitter base')
    for item in result['inputs'].values():
        path = item['path']
        text = source.text(path)
        if path == TOOL:
            text = text.replace(f'CONST_PP_SHA = "{LOCK}"', 'CONST_PP_SHA = None')
        require(sha256(text.encode()).hexdigest() == item['sha256'], ('source mismatch', path))
    return result


def summary(rows, ledger, structures, forecast):
    arms = forecast['design_constants'] | dict(phase2=NEUTRAL | forecast['phase2_constants'])
    values = {}
    for name in ('all', 'S', 'P'):
        group = [key for key in rows if int(key) >= 201 and (name == 'all' or rows[key]['stratum'] == name)]
        targets = [float(ledger[key,]['meas_pct']) for key in group]
        output = dict(n=len(group), cells=list(map(int, group)), resolved=sum(abs(value) > 1 for value in targets),
                      zero=median(abs(log_error(0, value)) for value in targets))
        for label, params in arms.items():
            for mode in ('anchored', 'structure'):
                predictions = [round(estimate(*structures[key], params,
                                              float(ledger[key,]['base_us']) if mode == 'anchored' else None), 4)
                               for key in group]
                field = label + '_' + mode
                output[field] = median(abs(log_error(price, measured)) for price, measured in zip(predictions, targets))
                output[field + '_sign_right'] = sum((price >= 0) == (measured >= 0)
                                                    for price, measured in zip(predictions, targets) if abs(measured) > 1)
        values[name] = output
    return values


def verify_gates(model, rows, ledger, structures):
    variants = model['variants']
    choice = min(variants, key=lambda name: (variants[name]['pooled_lopo'], name))
    near(model, dict(selected=choice, gate=variants[choice]['gate']))
    near(model['constants'], NEUTRAL | variants[choice]['constants'])
    for variant in variants.values():
        params = NEUTRAL | variant['constants']
        control, inside = {}, {}
        for key in rows:
            target, anchor = (float(ledger[key,][field]) for field in ('meas_pct', 'base_us'))
            control[key] = abs(log_error(0, target))
            inside[key] = abs(log_error(estimate(*structures[key], params, anchor), target))
        near(variant, dict(pooled_zero=median(control.values()), pooled_in_sample=median(inside.values())))
        for band in 'WCPS':
            members = [key for key in rows if rows[key]['stratum'] == band]
            check = variant['gate'][band]
            near(check, dict(cells=list(map(int, members)), n=len(members), problems=len(members),
                             zero=median(control[key] for key in members), in_sample=median(inside[key] for key in members),
                             priced=check['lopo'] < check['zero']))
    print('model', choice, 'support', len(rows), 'paid gates', [name for name, gate in model['gate'].items() if gate['priced']])


def geometry_check(target, result, forecast, rows, ledger, structures):
    path = 'graph/eval/graph-mag2-sk-r14-forecast.json'
    timeline(target, (('741559b4631', (path,)),), start='d6954fb6253')
    record = json.loads(target.text(path), object_pairs_hook=unique)
    original = json.loads(target.text(PARAMS), object_pairs_hook=unique)
    sets = {'design_' + name: values for name, values in forecast['design_constants'].items()}
    sets.update(replay_A=original['constants'] | dict(ws_probe_us=0.), passpass_A=result['constants'],
                sens_B=result['sensitivity_twoarm']['constants'])
    require([item['cell'] for item in record['cells']] == list(range(201, 211)), 'scenario roster')
    maxima = dict.fromkeys(sets, 0.)
    for item in record['cells']:
        key = str(item['cell'])
        row = rows[key]
        cell, path_state = structures[key]
        anchor = float(ledger[key,]['base_us'])
        near(item, dict(base_us=anchor, passpass=row['inc_valid'] == row['sk3_valid'] == 'pass'))
        _, global_plan, conditional = accounting_pair(row)
        for scenario, schedule in [('global', global_plan), ('pertile', conditional)]:
            peak = schedule['peak_segments']
            near(record['geometry'][key][scenario], dict(peak_segs=peak, transfers=schedule['transfers'], cuts=schedule['cuts']))
            traffic = path_state['traffic_sk'] + 8 * cell['MT0'] * cell['MT1'] * (schedule['transfers'] - path_state['n_inside'])
            changes = dict(seg=dict(segs=peak), traffic=dict(traffic_sk=traffic), both=dict(segs=peak, traffic_sk=traffic))
            for label, params in sets.items():
                for arm, clock in [('anchored', anchor), ('structure', None)]:
                    reference = estimate(cell, path_state, params, clock)
                    delta = {kind: round(estimate(cell, path_state | update, params, clock) - reference, 6)
                             for kind, update in changes.items()}
                    near(item['changes_pp'][scenario][label][arm], delta)
                    maxima[label] = max(maxima[label], abs(delta['both']))
    for label, amount in maxima.items():
        near(abs(record['max_abs_pp'][label]['pp']), amount)
    print('R14 all 600 changes reproduced; largest joint absolute pp', maxima)


def audit(target, geometry=False):
    forecast, allrows, ledger, structures = replay(target)
    result = receipts(target)
    admitted = {key: row for key, row in allrows.items() if row['inc_valid'] == row['sk3_valid'] == 'pass'}
    margins = {key: max(1., float(ledger[key,]['aa_null_pct']), float(ledger[key,]['sk_null_pct'])) for key in admitted}
    clean = {key: row for key, row in admitted.items() if margins[key] <= 5}
    near(result['rows'], dict(retained=40, admissible_passpass=30, excluded_not_passpass=sorted(map(int, allrows.keys() - admitted))))
    require(len(admitted) == 30 and len(clean) == 28, 'unexpected support')
    sensitivity = result['sensitivity_twoarm']
    near(sensitivity, dict(n_rows=28, dropped=sorted(map(int, admitted.keys() - clean))))
    for variant in result['variants'].values():
        for observation in variant['rows']:
            near(observation, dict(twoarm_floor_pct=margins[str(observation['cell'])]))
    folds(result | dict(n_rows=30, n_problems=30), admitted, ledger, structures)
    verify_gates(result, admitted, ledger, structures)
    verify_gates(sensitivity, clean, ledger, structures)
    near(result['frozen_test_passpass'], dict(summary=summary(admitted, ledger, structures, forecast),
                                              replay_all_retained=summary(allrows, ledger, structures, forecast)))
    transfer(target, result, forecast, REV, PRICES)
    transfer(target, sensitivity | dict(ws_probe_us=sensitivity['constants']['ws_probe_us']), forecast, REV, PRICES, 'sens_')
    if geometry:
        geometry_check(target, result, forecast, allrows, ledger, structures)
    old, new = (keyed(target.csv(path).values(), 'mid') for path in (EPRICES, PRICES))
    for field in ('gate_priced', 'p3_anchored_pct', 'p3_gated_anchored_pct'):
        print(field, 'original->pass/pass', sum(old[mid][field] != row[field] for mid, row in new.items()),
              'pass/pass->both-clean', sum(row[field] != row['sens_' + field] for row in new.values()))
    return new


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--geometry', action='store_true')
    options = parser.parse_args()
    audit(published('graph-mag-2', options.revision), options.geometry)

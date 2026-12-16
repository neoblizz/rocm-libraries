#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_patterns.py [--check] after fetching pt/graph-core.

Audit the graph-v2/3 recovery catalogue, closed decisions and open proposals.
Remove the catalogue's observations before lookup. Do not run the evaluator.
"""

import argparse
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from codex_graph_audit import text
from codex_graph_cap import replay
from codex_graph_compare import GATED, PRECISE, SCORECARD, V3, load_peer
from codex_graph_evidence import OUT, ROOT, check, publish, table
from codex_graph_final import load, observed, read_json


CLAMP = 'add_node(USO,mode=1)'
COLUMN = 'add_node(USO,mode=2)'
NATIVE = 'graph/patterns/graph-core-'


def change(edit, reference):
    return 100 * (edit - reference) / (100 + reference)


def identity(item):
    row = item.row
    source = row['source'].split('; ')[0].rsplit(':', 1)[0]
    return (source, item.problem, *(row[key] for key in (
        'solution', 'dtype', 'dtypeB', 'bpe_d', 'transA', 'transB', 'MT0', 'MT1', 'DU', 'WGM', 'SU', 'mapping', 'shift')))


def audit_group(group, index, cross):
    """Enumerate eligible joins instead of trusting peer mid pairs or first-match selection."""
    published = {pair['compensation_mid']: pair for pair in group['pairs']}
    effects, faster, slower = [], 0, 0
    for pin, edits in index.items():
        triggers = edits.get(group['trigger'], []) if group['trigger'] else [None]
        for item in edits.get(group['compensation'], []):
            if not triggers:
                continue
            check(len(triggers) == 1, 'ambiguous trigger')
            base = triggers[0]
            pair = published.pop(item.key)
            check(pair['trigger_mid'] == (base.key if base else None), 'trigger ' + item.key)
            check(pair['problem'] == '|'.join(pin[1]) and pair['solution'] == pin[2], 'pin ' + item.key)
            before = float(base.row['meas_pct']) if base else 0
            after = float(item.row['meas_pct'])
            check(before == pair['trigger_vs_base_pct'] and after == pair['compensation_vs_base_pct'], item.key)
            derived = change(after, before)
            floor = max(float(item.row['noise_pct'] or 0), float(base.row['noise_pct'] or 0) if base else 0)
            check(abs(pair['derived_vs_trigger_pct'] - derived) <= .000501 and
                  abs(pair['floor_pct'] - floor) <= .000501, 'ratio or floor ' + item.key)
            if group['compensation'] == 'ucp_E1':
                cell = next(tag[5:] for tag in item.row['tags'].split(';') if tag.startswith('cell='))
                check(abs(cross[cell] - pair['paired_vs_trigger_pct']) < .002, 'cross-library price')
                derived = pair['paired_vs_trigger_pct']
            else:
                check(pair['paired_vs_trigger_pct'] is None, 'unexpected paired evidence')
            value = pair['recovery_vs_trigger_pct']
            check(abs(value - derived) <= .000501, 'recovery ' + item.key)
            effects.append(value)
            faster += value < -pair['floor_pct']
            slower += value > pair['floor_pct']
    check(not published and len(effects) == group['n'] == len(group['pairs']), 'group coverage')
    check((faster, slower) == (group['faster_than_trigger'], group['slower_than_trigger']), 'direction')
    check((round(median(effects), 3) if effects else None) == group['median_recovery_vs_trigger_pct'], 'median')
    check(([min(effects), max(effects)] if effects else None) == group['range_pct'], 'range')
    return len(effects)


def catalogue(directory, samples, revision=V3):
    cross = {item['id'][7:]: item['measured_pct']['e1_vs_col_pct'] for item in replay()}
    index = defaultdict(lambda: defaultdict(list))
    for item in samples.values():
        if item.ok:
            index[identity(item)][item.row['edit_id']].append(item)
    paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', revision, '--', 'graph/patterns'],
                                    cwd=ROOT, text=True).splitlines()
    patterns = Path(directory) / 'graph/patterns'
    patterns.mkdir(parents=True)
    graph = read_json('graph-v2', revision)
    nodes = set(read_json('param-graph', revision)['nodes']) | {node['id'] for node in graph['nodes']}
    edges = {edge['id'] for edge in graph['edges']}
    groups, pairs = 0, 0
    for path in paths:
        if not path.startswith(NATIVE):
            continue
        pattern = json.loads(text(revision, path))
        for part in ('trigger', 'compensation'):
            check(set(pattern[part]['node_ids']) <= nodes and set(pattern[part]['edge_ids']) <= edges, path)
        for group in pattern.pop('measured_recovery'):
            pairs += audit_group(group, index, cross)
            groups += 1
        (Path(directory) / path).write_text(json.dumps(pattern))
    total = 14 if revision in (SCORECARD, GATED, PRECISE) else 13
    check((len(paths), len(list(patterns.glob('*.json'))), groups, pairs) == (total, 10, 19, 159), 'catalogue')


def menu_prices(menu, samples, constants):
    estimates, actual, floors = {}, {}, {}
    active = {}
    for option in menu['options']:
        name = option['id']
        item = samples.get(option['mid'])
        if item:
            check(item.ok and not item.refused and '|'.join(item.problem) == menu['problem'], item.key)
            check(item.row['solution'] == menu['solution'], 'pin mismatch ' + item.key)
            active[name] = item
        else:
            check(name == 'keep' and option['mid'] is None, 'missing intervention')
        estimates[name] = observed(item.price(constants, menu['arm'])) if item else 0
        actual[name] = observed(item.actual) if item else 0
        floors[name] = item.noise if item else 0
        for field, vector in [('pred_pct', estimates), ('meas_pct', actual), ('floor_pct', floors)]:
            check(abs(vector[name] - option[field]) <= .000501, 'closed ' + field)
    check(len(set(map(identity, active.values()))) == 1, 'mixed pin, geometry or source')
    return active, estimates, actual, floors


def lookup(core, menu, active, constants, threshold, contracts):
    first = next(iter(active.values()))
    trigger = CLAMP
    if menu['family'] == 'col_stagger_cap':
        trigger = COLUMN
    if menu['family'] == 'streamk+ws':
        trigger = active['ws_QA'].row['edit'] if 'ws_QA' in active else ''
    check(trigger == menu['proposal']['trigger'], 'unexpected open reference')
    offers = core.pattern_lookup(first.base, trigger, menu['requirement'], k=constants, available=contracts,
                                 threshold_pp=threshold, base_us=first.anchor if menu['arm'] == 'anchored' else None)
    check(not any(offer['measured_support'] or offer['measured'] for offer in offers), 'observation leakage')
    return next((offer for offer in offers if offer['proposable']), {})


def verify_prices(menu, active, estimates, actual, floors, band, threshold):
    """Audit the decision revision's arm vs base, pick vs keep and E1 vs COL separately."""
    check(menu['null_failed'] == any('null_failed' in item.row['tags'] for item in active.values()), 'null credit')
    pick = menu['graph_pick']
    for label, action in [('best', menu['measured_best']), ('pick', pick)]:
        error = abs(estimates[action] - actual[action])
        key = label + '_price_'
        check(abs(error - menu[key + 'err_pp']) < .000501 and
              (error <= band) == menu[key + 'within_band'] and
              (error <= floors[action]) == menu[key + 'within_floor'], 'arm price ' + action)
    check(abs(change(actual[pick], actual['keep']) - menu['pick_measured_recovery_vs_keep_pct']) < .000501,
          'observed recovery')
    increment = menu['pick_increment_vs_keep']
    if pick != 'keep' and 'keep' in active:
        predicted = change(estimates[pick], estimates['keep'])
        measured = change(actual[pick], actual['keep'])
        error = abs(predicted - measured)
        check(abs(predicted - increment['pred_pct']) < .000501 and abs(measured - increment['meas_pct']) < .000501
              and abs(error - increment['err_pp']) < .000501 and
              (error <= max(floors[pick], floors['keep'])) == increment['within_floor'], 'increment price')
    else:
        check(increment is None, 'increment against synthetic zero or itself')
    if 'ucp_E1' in active:
        trigger = menu['vs_trigger']
        check(trigger['trigger'] == 'ucp_COL', 'wrong incremental reference')
        option = trigger['options'][1]
        price = change(estimates['ucp_E1'], estimates['ucp_COL'])
        effect = change(actual['ucp_E1'], actual['ucp_COL'])
        noise = max(floors['ucp_COL'], floors['ucp_E1'])
        check(option['id'] == 'ucp_E1' and abs(option['pred_pct'] - price) < .000501 and
              abs(option['meas_pct'] - effect) < .000501 and abs(option['floor_pct'] - noise) < .000501 and
              (trigger['graph_pick'] == 'ucp_E1') == (price < -threshold) and
              (trigger['measured_best'] == 'ucp_E1') == (effect < 0), 'cap increment')


def decide(core, menu, samples, fold, threshold):
    arm = menu['arm']
    constants = {**core.load_constants(None), **fold['constants']}
    active, estimates, actual, floors = menu_prices(menu, samples, constants)
    order = sorted(estimates, key=estimates.get)
    pick = order[0] if estimates[order[0]] < estimates['keep'] - threshold else 'keep'
    best = min(actual, key=actual.get)
    check(pick == menu['graph_pick'] and best == menu['measured_best'], 'decision mismatch')
    tied = [key for key in estimates if key != pick and abs(estimates[key] - estimates[pick]) < .05]
    resolved = all(actual[key] - actual[best] > max(floors[key], floors[best]) for key in estimates if key != best)
    near = actual[pick] - actual[best] <= max(floors[pick], floors[best])
    result = 'strict' if pick == best and not tied and resolved else 'near' if near else 'miss'
    check(tied == menu['graph_ties_with_pick'] and result == menu['outcome'], 'tie or observed margin')
    band = fold['band_pp']
    rank_gap = estimates[best] - estimates[order[0]]
    check((rank_gap <= band) == menu.get('measured_best_rank_gap_within_band',
                                        menu.get('measured_best_within_band_of_top')), 'rank gap')
    if 'best_price_err_pp' in menu:
        verify_prices(menu, active, estimates, actual, floors, band, threshold)
    default = lookup(core, menu, active, constants, threshold, ('PREPACKED_WEIGHTS', 'WORKSPACE'))
    restricted = lookup(core, menu, active, constants, threshold, ('WORKSPACE',))
    proposal = menu['proposal']
    for name, field in [('pattern', 'proposed'), ('compensation', 'proposed_compensation')]:
        check(default.get(name) == proposal[field], 'open ranking ' + menu['problem'])
        if 'proposal_no_prepack' in menu:
            check(restricted.get(name) == menu['proposal_no_prepack'][field], 'no-prepack ranking ' + menu['problem'])
    if default:
        check(abs(default['pred_recovery_pp'] - proposal['pred_recovery_pp']) < .000501, 'open price')
    mapped = [key for key, item in active.items() if list(core.final_action(item.edit)) == default.get('final_action')]
    check(len(mapped) <= 1, 'ambiguous open action')
    match = mapped[0] if mapped else None
    fallback = 'ucp_COL' if 'ucp_E1' in active else 'ws_QA' if 'ws_QA' in active else 'keep'
    predicted = change(estimates[match], estimates[fallback]) if match else None
    measured = change(actual[match], actual[fallback]) if match else None
    if match:
        check(abs(predicted + default['pred_recovery_ratio_pct']) < 1e-7, 'increment mismatch ' + match)
    return dict(fold=menu['fold'], arm=arm, problem=menu['problem'], pin=menu['solution'],
                source=next(iter(active.values())).row['source'], trigger=fallback, best=best, pick=pick,
                outcome=result, rank_gap_pp=rank_gap, band_pp=band,
                best_price_error_pp=abs(estimates[best] - actual[best]),
                pick_price_error_pp=abs(estimates[pick] - actual[pick]), pick_floor_pp=floors[pick],
                failed_null=any('null_failed' in item.row['tags'] for item in active.values()),
                family_match=proposal['matching_proposed'], proposed=default.get('pattern'),
                no_prepack=restricted.get('pattern'), observed_action=match,
                proposal_pred_pct=default.get('pred_delta_vs_base_pct'), proposal_meas_pct=actual.get(match),
                pred_vs_trigger_pct=predicted, meas_vs_trigger_pct=measured,
                exact_winner=match == best and resolved, arm_mids=';'.join(item.key for item in active.values()))


def probes(core, samples):
    """Witnesses on the pinned historical code, not expectations for a future version."""
    base = next(item.base for item in samples.values() if item.row['edit_id'] == 'ucp_E1' and item.row['M'] == '8192')
    prior = core.load_constants(None)

    def offers(**fields):
        return {item['pattern']: item for item in core.pattern_lookup(dict(base, **fields), COLUMN, 'col', k=prior)}

    band, start = 'graph-core-col-band-cap', 'graph-core-uso2-keep-start-count'
    check(offers()[start]['handoff_same_final_action_as'] == band, 'cap double-count')
    grouped = offers(grouped=True)
    check(grouped[band]['not_applicable'] and grouped[band]['handoff_guard_qualified'] and
          not grouped[start]['handoff_guard_qualified'], 'grouped guard witness')
    check(offers(mapping=0, WGM=4, DU=64, transA='N')[band]['handoff_guard_qualified'], 'wrong pin witness')
    check(offers(mapping=2, batch=2)[start]['handoff_guard_qualified'], 'wrong mapping witness')
    check(not offers(mapping=0)[start]['handoff_guard_qualified'] and
          offers(mapping=0, E1_SU=2)[start]['handoff_guard_qualified'], 'shadowed derivation')
    check(not core.pattern_lookup(base, 'remove_node(StaggerU)', 'col', k=prior), 'literal removal trigger')
    for bad in ('add_node(USO,mod=2)', 'set(StaggerU=0,StaggerU=32)', 'add_node(StreamK,grid=-5,parts=0)',
                'add_node(WorkQueueStealing);add_node(StreamK,WA=static)'):
        try:
            core.apply_edit(base, core.parse_edit(bad))
        except ValueError:
            continue
        raise AssertionError('invalid closure ' + bad)
    refusal = core.compensate(dict(base, handwritten=True), CLAMP, 'both', k=prior)
    check(refusal['infeasible'] and not refusal['ranked'], 'gate refusal bypass')


def proposal_counts(rows):
    offers = [row for row in rows if row['proposed']]
    measured = [row for row in offers if row['observed_action']]
    winners = [row for row in measured if row['exact_winner']]
    priced = [row for row in winners if abs(row['proposal_pred_pct'] - row['proposal_meas_pct']) <= 1 and
              abs(row['pred_vs_trigger_pct'] - row['meas_vs_trigger_pct']) <= 1]
    return tuple(map(len, (offers, measured, winners, priced)))


def replay_menus(core, samples, revision):
    folds = {fold['fold']: fold['arms'] for fold in read_json('eval/folds', revision)}
    results = read_json('eval/success', revision)
    check(results['decision_threshold_pp'] == 1 and len(results['menus']) == 240, 'decision frame')
    rows = [decide(core, menu, samples, folds[menu['fold']][menu['arm']], 1) for menu in results['menus']]
    for arm in ('structure', 'anchored'):
        panel = [row for row in rows if row['arm'] == arm]
        counts = proposal_counts(panel)
        qualified = proposal_counts(row for row in panel if not row['failed_null'])
        check(counts == (61, 19, 12, 0) and qualified == (59, 17, 11, 0), 'offer denominator ' + arm)
        print(arm, Counter(row['fold'] for row in panel if row['proposed']))
        print('Offered, observed, resolved best, both priced:', counts, 'after null veto:', qualified)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        core, ingest = load_peer(directory, V3)
        samples = load(core, ingest)
        catalogue(directory, samples)
        probes(core, samples)
        rows = replay_menus(core, samples, V3)
    publish(OUT / 'v3-menus.csv', table(rows), args.check)


if __name__ == '__main__':
    main()

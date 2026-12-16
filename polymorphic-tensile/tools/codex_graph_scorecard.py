#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_scorecard.py [--check] after fetching pt/graph-core.

Audit the first peer magnitude scoreboard, its action bindings and proposal
denominators. Compare frozen predictions on the predeclared common panel.
"""

import argparse
import math
from collections import Counter, defaultdict
from statistics import median
from tempfile import TemporaryDirectory

from codex_graph_audit import records
from codex_graph_bindings import bind
from codex_graph_checks import recovery
from codex_graph_compare import COVERAGE, SCORECARD, load_peer
from codex_graph_evidence import OUT, check, collect, publish, table
from codex_graph_final import common, load, observed, read_json, replay_folds, score
from codex_graph_model import SUBSTITUTIONS, decisions as local_menus, folds, graph_record, metrics, spearman
from codex_graph_overlap_score import balanced, read_plan
from codex_graph_patterns import COLUMN, catalogue, menu_prices, replay_menus
from codex_graph_zeros import verify_sources


def scoreboard(samples, forecasts):
    by_family = defaultdict(list)
    for item in samples.values():
        if item.ok:
            by_family[item.family].append(item)
            by_family['all'].append(item)
            if 'null_failed' not in item.row['tags']:
                by_family['null-clean'].append(item)
    check((len(by_family['all']), len(by_family['null-clean'])) == (893, 887), 'eligibility')
    for family, panel in sorted(by_family.items()):
        for arm, prices in forecasts.items():
            estimates = [prices[item.key] for item in panel]
            values = score(panel, estimates)
            errors = defaultdict(list)
            for item, price in zip(panel, estimates, strict=True):
                errors[item.problem].append(abs(price - item.actual))
            actual = [float(item.row['meas_pct']) for item in panel]
            yield dict(family=family, arm=arm, n=len(panel), problems=len(errors),
                       rho=spearman(actual, list(map(observed, estimates))), med_abs_log=values['med_abs_log'],
                       problem_log=median(map(median, errors.values())), floors=values['n_floor'],
                       hits=round(values['within_one_floor'] * values['n_floor']) if values['n_floor'] else None)


def forecasts(samples, prior, structure):
    constants = {fold['fold']: {**prior, **fold['arms']['anchored']['constants']}
                 for fold in read_json('eval/folds', SCORECARD) if fold['fold'].startswith('LOCO:')}
    anchored = {item.key: item.price(constants['LOCO:' + item.family], 'anchored') for item in samples.values()}
    results = dict(structure=structure, anchored=anchored, zero=dict.fromkeys(samples, 0))
    for arm in ('structure', 'anchored'):
        results[arm + '-printed'] = {
            item.key: math.log1p(float(item.published[f'loco_{arm}_pct']) / 100) for item in samples.values()}
    return results


def matched(outcomes, additional=None):
    rows = collect()
    interval, _ = read_plan(rows, interval=True)
    local = {row.key: row for row in rows if row.scope == 'test'}
    panels = defaultdict(list)
    for point in outcomes:
        point['interval_pct'] = interval[point['key']]
        for name, prices in (additional or {}).items():
            point[name + '_pct'] = observed(prices[point['mid']])
        panels[point['family']].append(point)
        panels['all'].append(point)
    check(len(outcomes) == len({row['key'] for row in outcomes}) == len({row['mid'] for row in outcomes}) == 333,
          'common panel multiplicity')
    for family, panel in sorted(panels.items()):
        group = [local[point['key']] for point in panel]
        for label in ('independent', 'interval', 'core', *(additional or {}), 'zero'):
            estimates = [point[label + '_pct'] if label != 'zero' else 0 for point in panel]
            yield dict(family=family, model=label, **metrics(group, estimates), **balanced(group, estimates))


def common_menus(samples, outcomes, prior, *, gated_price=None):
    """Compare complete menus only. Price even the fallback with the intervention's held fold."""
    rows = collect()
    interval, _ = read_plan(rows, interval=True)
    scores, predictions = folds(rows)
    original = list(local_menus(rows, scores))
    publish(OUT / 'decisions.csv', table(original), True)
    scales = {entry['fold']: entry['exposure'] for entry in scores
              if entry['axis'] == 'case' and entry['model'] == 'purged'}
    graph = graph_record(rows, predictions)
    links = {item['compensation_edit_id']: item['id'] for item in graph['patterns']}
    patterns = {key: links[item['id']] for item in graph['edits'] if item['id'] in links for key in item['row_keys']}
    mids = {point['key']: point['mid'] for point in outcomes}
    frames = defaultdict(dict)
    for row in rows:
        if row.key in mids:
            frames[row.study, row.cell][row.edit] = row
    menus = {frozenset(option['mid'] for option in menu['options']): menu
             for menu in read_json('eval/success', SCORECARD)['menus'] if menu['arm'] == 'structure'}
    check(len(menus) == 120, 'non-unique peer menu')
    coefficients = {fold['fold']: {**prior, **fold['arms']['structure']['constants']}
                    for fold in read_json('eval/folds', SCORECARD)}
    complete, matched_counts = Counter(), Counter()
    for line, menu in enumerate(original, 2):
        if menu['fold'] == 'removal':
            continue
        frame = frames[menu['study'], menu['cell']]
        actions = menu['ranked'].split('>')
        if set(actions) - {'keep'} - frame.keys():
            continue
        complete[menu['fold']] += 1
        mapping = {action: None if action == 'keep' else mids[frame[action].key] for action in actions}
        peer = menus.pop(frozenset(mapping.values()), None)
        if peer is None:
            continue
        role = {'column': 'col', 'both': 'both', 'optional': 'none'}[menu['requirement']]
        check(role == peer['requirement'] and not menu['null_failed'] and not peer['null_failed'], 'eligibility')
        names = {option['mid']: option['id'] for option in peer['options']}
        check(names[mapping[menu['baseline']]] == 'keep', 'different fallback')
        matched_counts[menu['fold']] += 1
        _, prices, _, _ = menu_prices(peer, samples, coefficients[peer['fold']])
        model_prices = dict(independent=None, interval={action: interval[frame[action].key] if key else 0
                                                       for action, key in mapping.items()},
                            core={action: prices[names[key]] for action, key in mapping.items()})
        if gated_price:
            model_prices['gated'] = {action: gated_price(peer['fold'], samples[key]) if key else 0
                                     for action, key in mapping.items()}
        for model, estimates in model_prices.items():
            ranking = None
            if estimates:
                allowed = SUBSTITUTIONS[menu['requirement']]
                ranking = sorted(((arm, estimates[arm]) for arm in allowed if arm in actions), key=lambda pair: pair[1])
            card = recovery(menu, frame, scales[menu['fold']], patterns, ranking=ranking)
            yield dict(decision_line=line, family=menu['fold'], context=menu['context'], model=model,
                       core_fold=peer['fold'], mids=';'.join(sorted(key for key in mapping.values() if key)), **card)
    check(complete == {'column': 27, 'remap': 6, 'stream': 45}, 'complete independent frames')
    check(matched_counts == {'column': 23, 'remap': 6, 'stream': 29}, 'identical menus')


def guard_witnesses(core, samples, *, updated=False):
    """Reproduce the reviewed revision's partial matches, including malformed zeros."""
    base = next(item.base for item in samples.values() if item.row['edit_id'] == 'ucp_E1' and item.row['M'] == '8192')
    stated = dict(base, dtypeB='f16', grouped=False, GSU=1, TPS='DP', persistent=0, fusedA2A=0, n_sum_idx=1)

    def guard(cell):
        offers = core.pattern_lookup(cell, COLUMN, 'col', k=core.load_constants(None))
        status = {offer['pattern']: offer['handoff_guard_shape_match'] for offer in offers}
        return status['graph-core-col-band-cap'], status['graph-core-uso2-keep-start-count']

    check(guard(base) == ('unknown', 'unknown') and guard(stated) == (True, True), 'known/unknown clauses')
    for changes in (dict(grouped=True), dict(fusedA2A=1), dict(mapping=0, E1_SU=2), dict(mapping=2, batch=2)):
        check(guard({**stated, **changes}) == (False, False), 'contradictory shape ' + str(changes))
    if updated:
        for changes in (dict(persistent=1), dict(batch=0), dict(GSU=0)):
            check(guard({**stated, **changes}) == (False, False), 'regression ' + str(changes))
        for count in (0, 1.5, True, 2):
            check(guard(dict(stated, n_sum_idx=count))[1] is False, 'unqualified E1 summation count')
        check(guard(dict(stated, n_sum_idx=None))[1] == 'unknown' and
              guard(dict(stated, n_sum_idx=' '))[1] is True, 'whitespace witness')
        return
    check(guard(dict(stated, persistent=1)) == (True, False), 'persistent witness')
    check(guard(dict(stated, n_sum_idx=2))[1] is False and guard(dict(stated, n_sum_idx=0))[1] is True,
          'summation index witness')
    check(guard(dict(stated, batch=0)) == (True, True), 'zero batch witness')


def decisions(revision):
    for arm in ('structure', 'anchored'):
        menus = [menu for menu in read_json('eval/success', revision)['menus'] if menu['arm'] == arm]
        strict = [menu for menu in menus if menu['family'] == 'column_mode' and menu['outcome'] == 'strict'
                  and menu['graph_pick'] != 'keep']
        check(Counter(menu['pick_col_class'] for menu in strict) == {'identity': 12, 'safe_flip': 9}, 'controls')
        joint = [menu for menu in menus if menu['pick_price_within_floor'] and
                 (menu['pick_increment_vs_keep'] or {}).get('within_floor')]
        hits = [option['mid'] for menu in joint for option in menu['options'] if option['id'] == menu['graph_pick']]
        check(sorted(hits) == ['m26737d0047', 'mf826f846c4'] and all(menu in strict for menu in joint), 'joint price')
        keeps = [menu for menu in menus if menu['family'] == 'streamk+ws' and menu['pick_price_within_floor']]
        check(len(keeps) == 30 and all(menu['graph_pick'] == 'keep' and any(
            option['id'] == 'keep' and option['mid'] is None for option in menu['options']) for menu in keeps),
            'synthetic keeps')
        triggered = [menu['vs_trigger'] for menu in menus if menu.get('vs_trigger')]
        check(Counter((item['graph_pick'], item['outcome']) for item in triggered) ==
              {('keep', 'miss'): 6, ('keep', 'strict'): 1}, 'E1/COL actions')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    verify_sources(SCORECARD, 44)
    bound, corrections = bind(SCORECARD, records(SCORECARD, 'graph/measurements.csv'))
    check(len(bound) == 893 and not corrections, 'unbound actions')
    external = read_json('eval/p3_heldout', SCORECARD)
    check(external.pop('trusted_snapshot') and external == read_json('eval/p3_heldout', COVERAGE), 'P3 drift')
    with TemporaryDirectory() as directory:
        core, ingest = load_peer(directory, SCORECARD)
        samples = load(core, ingest, SCORECARD, excluded=133)
        prior = core.load_constants(None)
        results, prices = replay_folds(samples, prior, SCORECARD, exclude_null=True)
        outcomes, _, _ = common(samples, prices, retired=('m23298ba0c4',))
        cards = list(scoreboard(samples, forecasts(samples, prior, prices)))
        catalogue(directory, samples, SCORECARD)
        menus = replay_menus(core, samples, SCORECARD)
        decisions(SCORECARD)
        guard_witnesses(core, samples)
        paired = list(common_menus(samples, outcomes, prior))
    publish(OUT / 'scorecard-core.csv', table(cards), args.check)
    publish(OUT / 'scorecard-common.csv', table(list(matched(outcomes))), args.check)
    publish(OUT / 'scorecard-menus.csv', table(paired), args.check)
    print(len(samples), 'ledger rows;', len(results), 'fold arms;', len(menus), 'menus;', len(outcomes), 'aligned')


if __name__ == '__main__':
    main()

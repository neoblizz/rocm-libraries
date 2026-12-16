#!/usr/bin/env python3
"""Usage: codex_review_coremenus.py 8ac4c8e47ea (trusted graph, fixed historical menus, CPU only)."""

import argparse
from collections import Counter, defaultdict
import json
from math import expm1, isfinite
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from codex_review_corefolds import cell_of, load
from codex_review_graphrows import exact, match
from codex_review_corev3 import ARMS, Snapshot, keyed, partitions, prepare, require, split, strict_json, unique


USO1 = 'add_node(USO,mode=1)'
USO2 = 'add_node(USO,mode=2)'
SPECS = {
    'remap_strip_off': ('remap_strip_panel', 'remap_strip_strip'),
    'remap_r2_off': ('remap_r2_panel', 'remap_r2_pitch'),
    'remap_r1_off': ('remap_r1_panel',),
    'uso_col_uso1': ('uso_col_col', 'uso_col_map0'),
    'uso1': ('uso2_col',),
    'ucp_ON': ('ucp_COL', 'ucp_E1'),
    'optb_run_uso1': ('optb_b4', 'optb_b8', 'optb_b16', 'optb_b8rt', 'optb_b4c'),
    'queue': ('ws_QA', 'ws_SA'),
    'static': ('sk_sk3',),
}


def patterns(snapshot, folder):
    target = Path(folder)
    files = subprocess.check_output(['git', 'ls-tree', '--name-only', f'{snapshot.rev}:polymorphic-tensile/graph/patterns'],
                                    text=True).splitlines()
    for filename in files:
        if filename.endswith('.json'):
            record = json.loads(snapshot.text('graph/patterns/' + filename))
            record.pop('measured_recovery', None)
            (target / filename).write_text(json.dumps(record))


def menus(rows):
    groups = defaultdict(dict)
    used = set(SPECS).union(*SPECS.values())
    for mid, row in rows.items():
        name = row['edit_id']
        if not row['usable'] or name not in used:
            continue
        src = row['source'].split(';')[0].rsplit(':', 1)[0].split('@')[-1].split('polymorphic-tensile/')[-1]
        header = tuple(row[key] for key in ('arch', 'M', 'N', 'K', 'batch', 'solution', 'dtype', 'dtypeB',
                                             'transA', 'transB', 'MT0', 'MT1', 'DU'))
        group = groups[header, src]
        require(name not in group, (name, mid, group))
        group[name] = mid
    result = {}
    for group in groups.values():
        for baseline, choices in SPECS.items():
            options = {edit: group[edit] for edit in choices if edit in group}
            if not options or (baseline not in ('queue', 'static') and baseline not in group):
                continue
            members = {'keep': group.get(baseline)} | options
            key = tuple(members.values())
            require(key not in result, key)
            result[key] = baseline, members
    return result


def ratio(change, reference):
    return 100 * (change - reference) / (100 + reference)


def close(left, right):
    require(isfinite(left) and isfinite(right) and abs(left - right) <= .000500001, (left, right))


def price_menu(graph, rows, menu, members, constants, training, band):
    prices, observations, floors, actions = {}, {}, {}, {}
    require(not menu['contaminated'] and not menu['inadmissible'], menu['problem'])
    for item in menu['options']:
        name, mid = item['id'], item['mid']
        require(members[name] == mid and name not in prices, (name, mid))
        if mid:
            row = rows[mid]
            require(mid not in training and menu['problem'] == '|'.join(row['problem']) and
                    row['solution'] == menu['solution'] and not row['base_edit'], mid)
            action, _, errors = graph.apply_edit(cell_of(row, False), graph.parse_edit(row['edit']))
            require(not errors and graph.requirement_ok(action, menu['requirement']), (name, errors))
            actions[name] = graph.final_action(action)
            prices[name] = 100 * expm1(row['price'](constants, menu['arm']))
            observations[name] = 100 * expm1(row['y'])
            floors[name] = float(row['noise_pct'] or 1)
        else:
            require(name == 'keep', name)
            prices[name] = observations[name] = floors[name] = 0.
        for field, values in [('pred_pct', prices), ('meas_pct', observations), ('floor_pct', floors)]:
            close(item[field], values[name])
    require(list(members) == list(prices), members)
    active = decision(menu, prices, observations, floors, band, bool(members['keep']))
    if 'null_failed' in menu:
        require(menu['null_failed'] is any('null_failed' in rows[mid]['tags'] for mid in members.values() if mid),
                menu['problem'])
        if 'pick_col_class' in menu:
            for prefix, field in [('pick', 'graph_pick'), ('best', 'measured_best')]:
                mid = members[menu[field]]
                tags = rows[mid]['tags'].split(';') if mid else []
                classes = [tag.split('=', 1)[1] for tag in tags if tag.startswith('col_class=')]
                require(len(classes) <= 1 and menu[prefix + '_col_class'] == (classes or [None])[0], mid)
        require(('vs_trigger' in menu) == ('ucp_E1' in members), menu['problem'])
        if 'vs_trigger' in menu:
            contrast = menu['vs_trigger']
            reference = 'ucp_COL'
            require(contrast['trigger'] == reference, menu['problem'])
            options = {'keep': reference, 'ucp_E1': 'ucp_E1'}
            forecast, actual = [{name: ratio(table[key], table[reference]) for name, key in options.items()}
                                for table in (prices, observations)]
            tolerance = {name: max(floors[key], floors[reference]) for name, key in options.items()}
            for (name, key), option in zip(options.items(), contrast['options'], strict=True):
                require(option['id'] == key, option)
                for field, table in [('pred_pct', forecast), ('meas_pct', actual), ('floor_pct', tolerance)]:
                    close(option[field], table[name])
            decision(contrast, forecast, actual, tolerance, band, False)
    return actions, prices, observations, floors, active


def decision(menu, prices, observations, floors, band, paid_keep):
    members = list(prices)
    identifier = menu.get('problem', menu.get('trigger'))
    order = sorted(members, key=prices.get)
    pick = order[0] if prices['keep'] - prices[order[0]] > 1 else 'keep'
    best = min(members, key=observations.get)
    ties = [item for item in members if item != pick and abs(prices[item] - prices[pick]) < .05]
    resolved = {item for item in members if observations[item] - observations[best] >
                max(floors[best], floors[item], 1e-9)}
    decisive = len(resolved) + 1 == len(members)
    strict = pick == best and decisive and not ties
    outcome = 'strict' if strict else 'miss' if pick in resolved else 'near'
    gap = prices[best] - prices[order[0]]
    require((pick, best, ties, outcome) == (menu['graph_pick'], menu['measured_best'],
            menu['graph_ties_with_pick'], menu['outcome']), (identifier, pick, best, ties, outcome))
    require(order.index(best) + 1 == menu['measured_best_rank_in_graph_order'], identifier)
    close(menu['pick_measured_recovery_vs_keep_pct'], ratio(observations[pick], observations['keep']))
    close(menu['band_pp'], band)
    metric, = {'measured_best_pred_gap_pp', 'measured_best_rank_gap_pp'} & menu.keys()
    close(menu[metric], gap)
    if metric == 'measured_best_pred_gap_pp':
        require((gap <= band) == menu['measured_best_within_band_of_top'], identifier)
    else:
        require(menu['measured_best_rank_gap_within_band'] is (gap <= band), identifier)
        require(menu['all_options_within_band_of_top'] is (max(prices.values()) - min(prices.values()) <= band),
                identifier)
        require(menu['top_tied_within_0p05'] is (prices[order[1]] - prices[order[0]] < .05), identifier)
        for prefix, name in [('pick', pick), ('best', best)]:
            error = abs(prices[name] - observations[name])
            close(menu[prefix + '_price_err_pp'], error)
            require(menu[prefix + '_price_within_band'] is (error <= band) and
                    menu[prefix + '_price_within_floor'] is (error <= max(floors[name], 1e-9)), identifier)
        incremental = menu['pick_increment_vs_keep']
        if paid_keep and pick != 'keep':
            pred, meas = (ratio(table[pick], table['keep']) for table in (prices, observations))
            close(incremental['pred_pct'], pred)
            close(incremental['meas_pct'], meas)
            close(incremental['err_pp'], abs(pred - meas))
            require(incremental['within_floor'] is (abs(pred - meas) <= max(floors[pick], floors['keep'], 1e-9)),
                    identifier)
        else:
            require(incremental is None, identifier)
    return decisive and best != 'keep'


def open_action(graph, folder, rows, menu, baseline, members, constants, *, prepack=True):
    proposal = menu['proposal' if prepack else 'proposal_no_prepack']
    available = ('PREPACKED_WEIGHTS', 'WORKSPACE') if prepack else ('WORKSPACE',)
    if 'available' in proposal:
        require(list(available) == proposal['available'], menu['problem'])
    first = next(mid for mid in members.values() if mid)
    row = rows[first]
    reference = 'ws_QA' if baseline == 'queue' else 'ucp_COL' if 'ucp_E1' in members else 'keep'
    trigger = rows[members[reference]]['edit'] if members[reference] else ''
    require(trigger == proposal['trigger'] and proposal['requirement'] == menu['requirement'], first)
    clock = float(row['base_us']) if menu['arm'] == 'anchored' and row['base_us'] else None
    responses = graph.pattern_lookup(cell_of(row, False), trigger, menu['requirement'], constants,
                                     base_us=clock, threshold_pp=1, pdir=folder, available=available)
    for value, saved in zip(responses, proposal['considered'], strict=True):
        for field, target in saved.items():
            if field == 'pred_recovery_pp' and target is not None:
                close(value[field], target)
            else:
                require(value.get(field) == target, (first, field, value.get(field), target))
    offered = [result for result in responses if result['proposable']]
    require(len(offered) == len({tuple(result['final_action']) for result in offered}), first)
    selected = offered[0] if offered else None
    require(proposal['proposed'] == (selected and selected['pattern']) and
            proposal['proposed_compensation'] == (selected and selected['compensation']), first)
    if selected:
        close(proposal['pred_recovery_pp'], selected['pred_recovery_pp'])
    return reference, selected


def peer_check(graph, folder, peer, rows, menu, members, reference, selected, actual, active, constants,
               actions, prices, measurements, floors, band, tally):
    ids = [mid for mid in members.values() if mid]
    first, arm = rows[ids[0]], menu['arm']
    card = peer.pop((arm, ';'.join(ids)))
    clock = float(first['base_us']) if arm == 'anchored' and first['base_us'] else None
    restricted = graph.pattern_lookup(cell_of(first, False), menu['proposal']['trigger'], menu['requirement'], constants,
                                      base_us=clock, threshold_pp=1, available=('WORKSPACE',), pdir=folder)
    offer = next((item for item in restricted if item['proposable']), None)
    observed = [name for name in actions if offer and actions[name] == tuple(offer['final_action'])]
    require(len(observed) <= 1, menu['problem'])
    failed = any('null_failed' in rows[mid]['tags'] for mid in ids)
    best, pick = menu['measured_best'], menu['graph_pick']
    exact(card, fold=menu['fold'], problem=menu['problem'], pin=menu['solution'], source=first['source'],
          trigger=reference, best=best, pick=pick, outcome=menu['outcome'], failed_null=failed,
          family_match=menu['proposal']['matching_proposed'], proposed=selected['pattern'] if selected else '',
          no_prepack=offer['pattern'] if offer else '', observed_action=actual or '', exact_winner=active and actual == best)
    match(card, rank_gap_pp=prices[best] - min(prices.values()), band_pp=band,
          best_price_error_pp=abs(measurements[best] - prices[best]),
          pick_price_error_pp=abs(measurements[pick] - prices[pick]), pick_floor_pp=floors[pick],
          proposal_pred_pct=selected and selected['pred_delta_vs_base_pct'],
          proposal_meas_pct=actual and measurements[actual],
          pred_vs_trigger_pct=actual and ratio(prices[actual], prices[reference]),
          meas_vs_trigger_pct=actual and ratio(measurements[actual], measurements[reference]))
    tally['no-prepack'] += bool(offer)
    tally['no-prepack-matched'] += bool(observed)
    tally['no-prepack-best'] += active and best in observed
    if actual:
        tally['both-1pp'] += abs(prices[actual] - measurements[actual]) <= 1 and abs(
            ratio(prices[actual], prices[reference]) - ratio(measurements[actual], measurements[reference])) <= 1
    if not failed:
        tally['clean-offers'] += bool(selected)
        tally['clean-observed'] += bool(actual)
        tally['clean-best'] += active and best == actual
    if observed:
        name, = observed
        increment = ratio(measurements[name], measurements[reference])
        priced = abs(prices[name] - measurements[name]) <= floors[name] and abs(
            ratio(prices[name], prices[reference]) - increment) <= max(floors[name], floors[reference])
        tally['no-prepack-dual'] += priced and active and name == best
        tally['no-prepack-loss'] += increment > max(floors[name], floors[reference])


def novelty(snapshot, rows, results, training):
    def signature(row):
        return tuple(row[field] for field in ('arch', 'dtype', 'dtypeB', 'transA', 'transB', 'solution',
                                              'MT0', 'MT1', 'DU', 'layoutA', 'SU', 'shift', 'mapping', 'GSU_inc'))

    def support(name, query):
        if name not in patterns_by_id:
            data = json.loads(snapshot.text('graph/patterns/' + name + '.json'), object_pairs_hook=unique)
            require(data['id'] == name, name)
            patterns_by_id[name] = data
        for example in patterns_by_id[name].get('measured_recovery', []):
            for item in example.get('pairs', []):
                mid = item['compensation_mid']
                row = rows[mid]
                require(item['problem'] == '|'.join(row['problem']) and item['solution'] == row['solution'], mid)
                if row['problem'] == query['problem']:
                    yield mid

    patterns_by_id = {}
    fitted = {label: [rows[mid] for mid in mids if rows[mid]['trainable']]
              for label, mids in training.items()}
    exposures = defaultdict(list)
    for menu, _, members, active, actual, _ in results:
        if menu['arm'] != 'structure':
            continue
        group = [rows[mid] for mid in members.values() if mid]
        query = group[0]
        require(len({signature(row) for row in group}) == 1, members)
        family = menu['family']
        pin = signature(query)
        train = fitted['LOCO:' + family]
        require(all(row['problem'] != query['problem'] for row in train), members)
        seen = bool(query['solution']) and any(signature(row) == pin for row in train)
        offered = menu['proposal']['proposed']
        prior = list(support(offered, query)) if offered else []
        winner = bool(actual and active and actual == menu['measured_best'])
        flags = dict(active=active, offered=bool(offered), matched=bool(actual), wins=winner)
        metadata = dict(unpinned=not query['solution'], train_label=seen, same_problem=bool(prior),
                        other_pin_or_type=any(signature(rows[mid]) != pin for mid in prior),
                        same_pin=bool(query['solution']) and any(signature(rows[mid]) == pin for mid in prior),
                        exact_mid=bool(actual and members[actual] in prior))
        for population in ('all', 'null-veto'):
            if population != 'all' and any('null_failed' in row['tags'] for row in group):
                continue
            for label in ['menu'] + [key for key, present in flags.items() if present]:
                exposures[population, label].append((query['problem'], pin, metadata))
                if label == 'wins' and population == 'all':
                    exposures[family, label].append((query['problem'], pin, metadata))
    require(len(exposures['all', 'menu']) == 120, 'incomplete structure panel')
    for frame, entries in exposures.items():
        flags = Counter()
        for _, _, values in entries:
            flags.update(values)
        print('exposure', *frame, 'n/problems/contexts', len(entries), len({item[0] for item in entries}),
              len({item[:2] for item in entries}), dict(flags))


def reachability(graph, folder, rows, results, folds, training):
    names = keyed(graph.load_patterns(folder), 'id')
    require(len(names) == 10, 'expected graph-native pattern roster')
    prior = graph.load_constants(None)
    counts = {name: Counter() for name in names}
    overlap = Counter()
    pins = {label: {(rows[mid]['arch'], rows[mid]['solution']) for mid in mids
                    if rows[mid]['solution'] and rows[mid]['trainable']}
            for label, mids in training.items()}
    for menu, _, members, active, actual, reference in results:
        if menu['arm'] != 'structure':
            continue
        base = cell_of(rows[next(mid for mid in members.values() if mid)], False)
        trigger = menu['proposal']['trigger']
        actions = {}
        for option, mid in members.items():
            if mid:
                row = rows[mid]
                edited, _, errors = graph.apply_edit(cell_of(row, False), graph.parse_edit(row['edit']))
                require(not errors, mid)
                actions[option] = tuple(graph.final_action(edited))
        updated = prior | folds[menu['fold'],]['arms']['structure']['constants']
        endpoints = []
        for label, params in [('fold', updated), ('prior', prior)]:
            options = graph.pattern_lookup(base, trigger, menu['requirement'], params, threshold_pp=1, pdir=folder)
            require(len(keyed(options, 'pattern')) == len(options), menu['problem'])
            top = next((option for option in options if option['proposable']), None)
            endpoint = tuple(top['final_action']) if top else None
            endpoints.append(endpoint)
            if label == 'fold':
                require((top and top['pattern']) == menu['proposal']['proposed'], menu['problem'])
                require((actual is not None) == (endpoint in actions.values()), menu['problem'])
            matches = [key for key, value in actions.items() if value == endpoint]
            require(len(matches) <= 1, menu['problem'])
            if matches:
                record = rows[members[matches[0]]]
                baseline = rows[members[reference]] if members[reference] else None
                value = float(record['meas_pct'])
                increment = ratio(value, float(baseline['meas_pct']) if baseline else 0)
                floor = float(record['noise_pct'] or 1)
                incremental_floor = max(floor, float(baseline['noise_pct'] or 1) if baseline else 0)
                reliable = not any('null_failed' in rows[mid]['tags'] for mid in members.values() if mid)
                measured_win = active and matches[0] == menu['measured_best']
                priced = abs(value - top['pred_delta_vs_base_pct']) <= floor and abs(
                    increment + top['pred_recovery_ratio_pct']) <= incremental_floor
                overlap[label + ' dual'] += priced
                overlap[label + ' clean priced win'] += priced and reliable and measured_win
                overlap[label + ' clean labeled win'] += reliable and measured_win and bool(record['solution'])
                overlap[label + ' clean label in train'] += bool(reliable and measured_win and
                    (record['arch'], record['solution']) in pins[menu['fold']])
                overlap[label + ' clean win'] += reliable and measured_win
                if priced and reliable and measured_win:
                    print('reach priced', label, record['mid'], record['selection'], record['solution'],
                          record['coverage'], record['source'], round(value, 3), round(increment, 3))
            for option in options:
                tally = counts[option['pattern'],]
                if label == 'fold':
                    tally['matched trigger'] += 1
                    tally['priced'] += not option['unpriced'] and option['pred_delta_vs_base_pct'] is not None
                    tally['offered'] += option['proposable']
                if top is option:
                    tally[label + ' top'] += 1
                    tally[label + ' measured'] += endpoint in actions.values()
                    tally[label + ' wins'] += active and endpoint == actions.get(menu['measured_best'])
        overlap['menus'] += 1
        if endpoints[0] != endpoints[1]:
            overlap['changed'] += 1
            overlap['both measured'] += all(endpoint in actions.values() for endpoint in endpoints)
            overlap['prior measured'] += endpoints[1] in actions.values()
            overlap['fold measured'] += endpoints[0] in actions.values()
            overlap['only prior offers'] += endpoints[0] is None
            overlap['only fold offers'] += endpoints[1] is None
    require(overlap['menus'] == 120, 'reachability frame')
    for (name,), tally in sorted(counts.items()):
        print('reach', name, dict(tally))
    print('reach overlap', dict(overlap))


def evaluate(snapshot, graph, folder, comparison=None, check_novelty=False, check_reach=False):
    rows = prepare(snapshot, graph)
    scores = strict_json(snapshot, 'success')
    require(scores['decision_threshold_pp'] == 1, 'decision rule')
    roster = menus(rows)
    folds = keyed(strict_json(snapshot, 'folds'), 'fold')
    train = {label: {row['mid'] for row in split(rows, label, subset)[0]}
             for label, column, subset in partitions(rows) if column == 'loco'}
    require(len(roster) == 120, ('menus', len(roster)))
    prior = graph.load_constants(None)
    results = []
    peer = keyed(comparison.csv('graph/codex/v3-menus.csv').values(), 'arm', 'arm_mids') if comparison else None
    for arm in ARMS:
        counts = defaultdict(Counter)
        todo = dict(roster)
        for menu in scores['menus']:
            if menu['arm'] != arm:
                continue
            baseline, members = todo.pop(tuple(option['mid'] for option in menu['options']))
            family = menu['family']
            fold = 'LOCO:' + family
            require(menu['fold'] == fold, menu['problem'])
            detail = folds[fold,]['arms'][arm]
            constants = prior | detail['constants']
            actions, prices, measurements, floors, active = price_menu(graph, rows, menu, members, constants,
                                                                      train[fold], detail['band_pp'])
            reference, selected = open_action(graph, folder, rows, menu, baseline, members, constants)
            if 'null_failed' in menu:
                require(('proposal_no_prepack' in menu) == (family in ('column_mode', 'col_stagger_cap', 'option_b')),
                        menu['problem'])
                if 'proposal_no_prepack' in menu:
                    open_action(graph, folder, rows, menu, baseline, members, constants, prepack=False)
            names = [key for key in actions if selected and actions[key] == tuple(selected['final_action'])]
            require(len(names) <= 1, (members, names))
            actual = names[0] if names else None
            best = menu['measured_best']
            tally = counts[family]
            if peer is not None:
                peer_check(graph, folder, peer, rows, menu, members, reference, selected, actual, active, constants,
                           actions, prices, measurements, floors, detail['band_pp'], tally)
            tally['menus'] += 1
            if menu.get('null_failed'):
                tally['null_failed_menus'] += 1
                tally['null_failed_' + menu['outcome']] += 1
            else:
                tally['credited_menus'] += 1
                tally[menu['outcome']] += 1
                tally['strict_keep'] += menu['outcome'] == 'strict' and menu['graph_pick'] == 'keep'
                if 'pick_col_class' in menu:
                    tally['strict_action_control'] += (menu['outcome'] == 'strict' and menu['graph_pick'] != 'keep'
                                                       and menu['pick_col_class'] in ('identity', 'safe_flip'))
                increment_row = menu.get('pick_increment_vs_keep')
                if increment_row:
                    dual = menu['pick_price_within_floor'] and increment_row['within_floor']
                    tally['pick_arm_and_increment_within_floor'] += dual
                    if 'pick_col_class' in menu:
                        tally['pick_arm_and_increment_within_floor_active'] += (
                            dual and menu['pick_col_class'] not in ('identity', 'safe_flip'))
            tally['resolved-active'] += active
            tally['closed-active'] += menu['outcome'] == 'strict' and active
            tally['changed-trigger'] += reference != 'keep'
            tally['offered'] += bool(selected)
            tally['family-tag'] += bool(menu['proposal']['matching_proposed'])
            tally['matched'] += bool(actual)
            if actual:
                prediction = selected['pred_delta_vs_base_pct']
                close(prices[actual], prediction)
                increment = ratio(measurements[actual], measurements[reference])
                arm_ok = abs(prediction - measurements[actual]) <= floors[actual]
                delta_ok = abs(-selected['pred_recovery_ratio_pct'] - increment) <= max(floors[reference], floors[actual])
                tally['resolved-hit'] += active and actual == best
                tally['priced-hit'] += active and actual == best and arm_ok and delta_ok
                tally['priced-any'] += arm_ok and delta_ok
                tally['loss-vs-trigger'] += increment > max(floors[reference], floors[actual])
                if increment > max(floors[reference], floors[actual]):
                    print(arm, 'loss', rows[members[actual]]['shape'], actual, round(prediction, 3), round(increment, 3))
            results.append((menu, baseline, members, active, actual, reference))
        require(not todo, ('missing menus', len(todo)))
        total = Counter()
        for family, count in sorted(counts.items()):
            summary = scores['by_family'][arm][family]
            fields = ['menus', 'strict', 'near', 'miss']
            if 'credited_menus' in summary:
                fields += ['null_failed_menus', 'credited_menus', 'null_failed_near', 'null_failed_miss',
                           'null_failed_strict', 'strict_keep', 'pick_arm_and_increment_within_floor']
            if 'strict_action_control' in summary:
                fields += ['strict_action_control', 'pick_arm_and_increment_within_floor_active']
            for field in fields:
                require(summary.get(field, 0) == count[field], (arm, family, field))
            total.update(count)
            if arm == 'structure':
                print(family, dict(count))
        print(arm, dict(total))
    require(not peer, 'extra peer decisions')
    if check_novelty:
        novelty(snapshot, rows, results, train)
    if check_reach:
        reachability(graph, folder, rows, results, folds, train)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('--peer')
    parser.add_argument('--novelty', action='store_true', help='compare held-out contexts with pattern support')
    parser.add_argument('--reach', action='store_true', help='compare the same trigger at the prior and LOCO weights')
    args = parser.parse_args()
    source = Snapshot(args.core)
    with TemporaryDirectory() as directory, load(source) as model:
        patterns(source, directory)
        evaluate(source, model, directory, Snapshot(args.peer) if args.peer else None, args.novelty, args.reach)

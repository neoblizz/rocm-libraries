#!/usr/bin/env python3
"""Usage: codex_review_support.py e6bef3f4fed. Audit fixed recovery examples and menu claims, CPU only."""

import argparse
from collections import Counter, defaultdict
import json
import re
from statistics import median

from codex_review_coremenus import close, ratio
from codex_review_corev3 import Snapshot, identifiers, keyed, require, strict_json, unique


EVIDENCE = {
    'uso1-col-rewire': [('uso_col_uso1', 'uso_col_col'), ('uso1', 'uso2_col'), ('ucp_ON', 'ucp_COL')],
    'uso1-panelpitch': [(prefix + '_off', prefix + '_panel') for prefix in ('remap_strip', 'remap_r2', 'remap_r1')],
    'uso1-strip': [('remap_strip_off', 'remap_strip_strip')],
    'uso1-split': [('optb_run_uso1', 'optb_' + role) for role in ('b4', 'b8', 'b16', 'b8rt', 'b4c')],
    'col-band-cap': [('ccp_CA', 'ccp_band_FA')],
    'uso2-keep-start-count': [('ucp_COL', 'ucp_E1')],
    'streamk-enable': [(None, 'sk_sk3')],
    'streamk-ws': [('ws_QA', 'ws_SA')],
}
IDENTITY = ('arch', 'M', 'N', 'K', 'batch', 'solution', 'dtype', 'dtypeB', 'transA', 'transB', 'MT0', 'MT1', 'DU')
BASELINE = [('v2_su0_incumbent', 'v2_su0_pick' + str(number)) for number in (1, 2, 3)]


def group(row):
    source = row['source'].split(';')[0].rsplit(':', 1)[0].split('polymorphic-tensile/')[-1]
    return tuple(row[field] for field in IDENTITY) + (source,)


def partial(row):
    counts = re.match(r'(\d+) strict of (\d+)', row['coverage'])
    return bool(counts and int(counts[1]) < int(counts[2]))


def paired(rows, entry, expected):
    trigger, compensation = expected
    require((entry['trigger'], entry['compensation']) == expected, expected)
    catalog = keyed(entry['pairs'], 'compensation_mid')
    records = []
    for key, options in rows.items():
        if compensation not in options or (trigger and trigger not in options):
            continue
        price = options[compensation]
        reference = options.get(trigger)
        pair = catalog.pop((price['mid'],))
        require(pair['trigger_mid'] == (reference and reference['mid']) and pair['shape'] == price['shape']
                and pair['problem'] == '|'.join(key[:5]) and pair['solution'] == key[5], price['mid'])
        before = float(reference['meas_pct']) if reference else 0.
        after = float(price['meas_pct'])
        change = ratio(after, before)
        floor = max(float(row['noise_pct'] or '0') for row in (price, reference) if row)
        tags = dict(token.split('=', 1) for token in price['tags'].split(';') if '=' in token)
        contrast = float(tags['e1_vs_col']) if compensation == 'ucp_E1' else None
        require(pair['paired_vs_trigger_pct'] == contrast, price['mid'])
        value = change if contrast is None else contrast
        for field, comparison in [('trigger_vs_base_pct', before), ('compensation_vs_base_pct', after),
                                  ('derived_vs_trigger_pct', change), ('recovery_vs_trigger_pct', value),
                                  ('floor_pct', floor)]:
            close(pair[field], comparison)
        flags = Counter()
        flags['no label'] += not price['solution']
        flags['failed null'] += any('null_failed' in row['tags'] for row in (price, reference) if row)
        flags['partial strict'] += any(partial(row) for row in (price, reference) if row)
        if reference:
            flags['different base'] += reference['base_us'] != price['base_us']
            flags['different citation'] += reference['source'] != price['source']
        if compensation == 'ws_SA':
            measured = options['ws_SQ']
            require(abs(float(measured['meas_pct']) - change) < .001, price['mid'])
            flags['S/Q floor differs'] += abs(float(measured['noise_pct']) - floor) > .001
            flags['S/Q verdict differs'] += (abs(value) > floor) != (abs(value) > float(measured['noise_pct']))
        records.append((round(value, 3), round(floor, 3), flags))
    require(not catalog and len(records) == entry['n'], (expected, len(records), entry['n'], catalog.keys()))
    direct, = {'n_paired', 'n_direct'} & entry.keys()
    if not records:
        require(entry['median_recovery_vs_trigger_pct'] is None and not entry[direct], expected)
        return []
    values, floors, flags = zip(*records, strict=True)
    close(entry['median_recovery_vs_trigger_pct'], median(values))
    require(entry['range_pct'] == [min(values), max(values)], expected)
    require(entry[direct] == (len(records) if compensation == 'ucp_E1' else 0), expected)
    if direct == 'n_direct' and compensation == 'ucp_E1':
        require(all('9x9' in pair['recovery_basis'] and 'NOT nine' in pair['recovery_basis']
                    for pair in entry['pairs']), expected)
    faster = sum(value < -floor for value, floor in zip(values, floors, strict=True))
    slower = sum(value > floor for value, floor in zip(values, floors, strict=True))
    require((faster, slower) == (entry['faster_than_trigger'], entry['slower_than_trigger']), expected)
    print(compensation, len(records), 'median', round(median(values), 4), 'faster/slower', faster, slower,
          dict(sum(flags, Counter())))
    return records


def audit(snapshot):
    source = identifiers(snapshot, 'measurements')
    rows = defaultdict(dict)
    used = {edit for entries in (*EVIDENCE.values(), BASELINE) for entry in entries for edit in entry} | {'ws_SQ'}
    for row in source.values():
        if row['edit_id'] not in used or row['valid'] != 'yes' or row['exclude']:
            continue
        options = rows[group(row)]
        require(row['edit_id'] not in options, row['mid'])
        options[row['edit_id']] = row
    records = []
    for name, evidence in EVIDENCE.items():
        data = json.loads(snapshot.text('graph/patterns/graph-core-' + name + '.json'), object_pairs_hook=unique)
        require(data['id'] == 'graph-core-' + name, name)
        for entry, expected in zip(data['measured_recovery'], evidence, strict=True):
            records.extend(paired(rows, entry, expected))
    print('pairs', len(records), dict(sum((flags for _, _, flags in records), Counter())))
    require(len(records) == 139, 'historical support coverage')
    baseline = json.loads(snapshot.text('graph/patterns/graph-core-kernel-substitution.json'), object_pairs_hook=unique)
    require(baseline['unpriced'] and not baseline['admissible'], 'substitution must remain baseline only')
    controls = [paired(rows, entry, expected) for entry, expected in
                zip(baseline['measured_recovery'], BASELINE, strict=True)]
    require(sum(map(len, controls)) == 20, 'baseline-only catalogue coverage')
    cards(snapshot, source)


def cards(snapshot, source):
    menus = strict_json(snapshot, 'success')['menus']
    require(len(menus) == 240, 'decision coverage')
    tables = defaultdict(Counter)
    layout = defaultdict(list)
    for menu in menus:
        options = {name: entry for (name,), entry in keyed(menu['options'], 'id').items()}
        ordered = sorted(options, key=lambda name: options[name]['pred_pct'])
        best, pick = menu['measured_best'], menu['graph_pick']
        band = menu['band_pp']
        first = options[ordered[0]]['pred_pct']
        gap = options[best]['pred_pct'] - first
        require(abs(gap - band) > .002, 'replay ambiguous at printed resolution')
        metric, = {'measured_best_within_band_of_top', 'measured_best_rank_gap_within_band'} & menu.keys()
        require((gap <= band) == menu[metric], menu['problem'])
        require(ordered.index(best) + 1 == menu['measured_best_rank_in_graph_order'], menu['problem'])
        flags = tables[menu['arm'], menu['family']]
        flags['n'] += 1
        flags['first'] += best == ordered[0]
        flags['first with tie'] += best == ordered[0] and options[ordered[1]]['pred_pct'] - first < .05
        flags['band'] += gap <= band
        flags['all'] += options[ordered[-1]]['pred_pct'] - first <= band
        flags['miss in band'] += menu['outcome'] == 'miss' and gap <= band
        flags['wrong pick in band'] += pick != best and gap <= band
        flags['strict'] += menu['outcome'] == 'strict'
        flags['no pin'] += not menu['solution']
        flags['incomplete'] += any(entry['mid'] and partial(source[entry['mid']]) for entry in options.values())
        if menu['family'] == 'layout_remap' and menu['proposal']['proposed'] == 'graph-core-uso1-panelpitch':
            panel, = [entry for name, entry in options.items() if name.endswith('_panel')]
            keep = options['keep']
            estimate = menu['proposal']['pred_recovery_pp']
            rounding_bound = 3 * .000500001
            require(abs(estimate - keep['pred_pct'] + panel['pred_pct']) <= rounding_bound, menu['problem'])
            if menu['arm'] == 'anchored':
                layout[menu['problem']].append((round(estimate, 2), round(keep['meas_pct'] - panel['meas_pct'], 2),
                                                round(ratio(panel['pred_pct'], keep['pred_pct']), 2),
                                                round(ratio(panel['meas_pct'], keep['meas_pct']), 2),
                                                menu['outcome'], pick == panel['id']))
    for label, values in sorted(tables.items()):
        print(*label, dict(values))
    for problem, arms in sorted(layout.items()):
        print(problem, 'pred vs measured recovery pp, ratios, closed, same pick', arms)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    audit(Snapshot(parser.parse_args().rev))

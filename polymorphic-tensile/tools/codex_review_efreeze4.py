#!/usr/bin/env python3
"""Usage: codex_review_efreeze4.py MAG_REV — replay E prices, ID lineage and gate decisions without E labels."""

import argparse
from collections import Counter
import math

from codex_review_corefolds import load
from codex_review_corev3 import identifiers, replay
from codex_review_cross4 import read
from codex_review_fill_trials4 import CELLS as SECOND, MANIFEST
from codex_review_graphrows import exact
from codex_review_holdout4 import FREEZE as PARTITION, SPLIT, holdout
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_mall4 import CELLS as FIRST, FROZEN as MALL
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_skpass4 import PRICES as STREAM


FORMS = '9f2e85cbc98'
FREEZE = '8bf40fa2e9a'
LEDGER = 'graph/measurements.csv'
MODEL = 'graph/graph-mag2-p3-constants.json'
PRICES = 'graph/eval/graph-mag2-p3-e-predictions.csv'
RECEIPT = PRICES[:-4] + '.json'
LOCK = '4b03aabe2031fd3f273be582fabb1714d6a22e44b9fe4c682e791d61177204a0'
CORE = 'tools/graph_core.py'
DATA = dict(p2_id='data/graph_mag_id_cells_gfx1201.csv', p2_split='data/graph_mag_split_cells_gfx1201.csv',
            m1=FIRST, m2=SECOND)
CAMP = {'CHANNEL_CAMPING', 'WG_SPAN_PENALTY', 'SHARED_OPERAND_REUSE', 'PACKING_COST'}
MODES = ('anchored', 'structure')
FIELDS = tuple(f'p3_{gate}{mode}_pct' for gate in ('', 'gated_') for mode in MODES)


def provenance(target):
    timeline(target, ((FORMS, (MODEL,)), (FREEZE, (PRICES, PRICES + '.sha256', RECEIPT))), start=PARTITION)
    source = published('graph-mag-2', FREEZE)
    report = read(source, RECEIPT)
    require(digest(target, PRICES) == LOCK and target.text(PRICES + '.sha256').split() ==
            [LOCK, PRICES.split('/')[-1]], 'forecast digest')
    near(report, dict(predictions=dict(path=PRICES, sha256=LOCK)))
    inputs = dict(constants=MODEL, sk_freeze=STREAM, E=SPLIT, measurements_structure_only=LEDGER, graph_core=CORE)
    require(set(inputs) == set(report['inputs']), 'additional source')
    for name, path in inputs.items():
        entry = report['inputs'][name]
        require(entry.get('path', CORE) == path and entry['sha256'] == digest(source, path), 'input ' + name)
        if path != CORE:
            require(source.text(path) == target.text(path), 'input drift ' + path)
    model = read(source, MODEL)
    inputs = dict(graph_core=CORE, m1_freeze=MALL, m1_cells=FIRST, m2_cells=SECOND, m2_manifest=MANIFEST)
    require(model['inputs'] == {name: digest(source, path) for name, path in inputs.items()}, 'ID digest')
    forms = published('graph-mag-2', FORMS)
    for path in (*inputs.values(), *DATA.values()):
        require(source.text(path) == forms.text(path), 'ID changed before pricing')
    return source, report, model


def lineage(source, model):
    summaries, shapes, camp, split = {}, set(), {}, {}
    for name, path in DATA.items():
        active = [row for row in source.csv(path).values() if row['retained'] == '1']
        price = [row for row in active if row.get('arm', 'uso1') == 'uso1']
        summaries[name] = len(price)
        for row in price:
            key = row['cell_id']
            shape = tuple(row[field] for field in 'MNK')
            require(key not in camp, 'duplicate clamp')
            camp[key] = shape
            shapes.add(shape)
            if name in ('p2_split', 'm2'):
                arms = [item['arm'] for item in active if item['cell_id'] == key]
                require(sorted(arms) == ['s2', 's4', 's8', 'uso1'], 'missing split')
                split[key] = shape
    near(model, dict(id_rows=summaries, id_problems=len(shapes)))
    require(len(set(split.values())) == len(split) == 13 and split.items() <= camp.items(), 'ID overlap')
    for name, values in [('camping', camp), ('fill', split)]:
        count = len(values) * (4 if name == 'fill' else 1)
        for result in model[name].values():
            for kind in ('in_sample', 'lopo'):
                near(result[kind], dict(rows=count, problems=len(set(values.values()))))
        best = min(model[name], key=lambda label: (model[name][label]['lopo']['problems_med_abs_log'], label))
        require(best == model['chosen_' + name], 'form rule')
    chosen, fill = [model[name][model['chosen_' + name]] for name in ('camping', 'fill')]
    require(model['p3_constants'] == chosen['constants'] | fill['constants'], 'chosen constants')
    priced = []
    for band, record in chosen['lopo_by_rho_band'].items():
        active = record['problems'] >= 6 and record['rows_med_abs_log'] < record['zero_rows_med_abs_log']
        require(active == record['priced'], band)
        if active:
            priced.append(band)
    require(sorted(priced) == model['priced_rho_bands'] == ['memory'], 'camping gate')
    print('camp ID', summaries, len(shapes), 'problems; split IDs shared with upstream fit', len(split), '/', len(split))


def predict(graph, row, meta, params, bands, stream, active):
    result = {field: meta[field] for field in ('mid', 'arch', 'family', 'problem', 'solution', 'macro_key',
                                                'tier', 'rho_band', 'token_band')}
    if row['family'] == 'streamk+ws':
        price = stream[row['mid']]
        exact(price, **{field: result[field] for field in ('arch', 'family', 'problem', 'solution', 'macro_key')})
        require(not price['refused'] and price['gate_priced'] in ('0', '1'), 'Stream-K price')
        ab = price['gate_priced'] != '1'
        reason = f"stratum {price['stratum']} {'abstains' if ab else 'priced'} (M3 gate)"
        return result | {key: f'{float(price[key]):.6f}' for key in FIELDS} | dict(
            source='m3_sk_freeze_passpass', kind=price['kind'], p3_gated_abstain=str(int(ab)), p3_gate_reason=reason)
    structural = {key: value for key, value in row.items() if key not in (
        'meas_pct', 'meas_min_pct', 'noise_pct', 'noise_kind', 'n', 'coverage', 'source', 'refs')}
    kind, price, _, _ = replay(graph, structural | dict(tags='', note=''))
    require(kind in ('camp', 'kring'), row['mid'])
    result.update(kind=kind, source='graph_core')
    abstentions = []
    for mode in MODES:
        terms = price.contributions(params, mode)
        if mode == 'structure':
            active.update(term for term, amount in terms.items() if abs(amount) > 1e-6)
        delta = math.fsum(terms.values())
        near(price(params, mode), delta)
        result[f'p3_{mode}_pct'] = f'{100 * math.expm1(delta):.6f}'
        band = meta['rho_band']
        if kind == 'kring' or row['family'] in ('codegen_kring', 'kernel_substitution'):
            ab, reason = True, row['family'] + ': unpriced mechanism (always abstains)'
        elif row['arch'] != 'gfx1201':
            ab, reason = True, 'camping constants identified on gfx1201 only'
        elif band in bands:
            ab, reason = False, f'rho band {band} priced'
        else:
            delta = math.fsum(value for term, value in terms.items() if term not in CAMP)
            ab, reason = abs(delta) <= 1e-6, f'rho band {band} not priced: camping-type terms cut'
        result[f'p3_gated_{mode}_pct'] = '0.000000' if ab else f'{100 * math.expm1(delta):.6f}'
        abstentions.append(ab)
    require(len(set(abstentions)) == 1, 'mode-dependent gate')
    return result | dict(p3_gated_abstain=str(int(all(abstentions))), p3_gate_reason=reason)


def fill_cut(source, eligible, prices, model, split, stream):
    affected = Counter()
    with load(source) as graph:
        params = {name: item['value'] for name, item in graph.PRIOR_CONSTANTS.items()} | model['p3_constants']
        require(params['fill_bw_frac'] > 0, 'edge not enabled')
        for mid, row in eligible.items():
            edited = predict(graph, row, split[mid], params | dict(fill_bw_frac=0.), model['priced_rho_bands'],
                             stream, Counter())
            require(edited['p3_gated_abstain'] == prices[mid]['p3_gated_abstain'], 'gate changed')
            for field in FIELDS:
                if float(edited[field]) != float(prices[mid][field]):
                    affected[field, row['family']] += 1
            if row['family'] == 'kernel_substitution':
                _, price, _, _ = replay(graph, row)
                print(mid, 'fill log delta, original pp, cut pp', price.contributions(params, 'structure')['GRID_FILL'],
                      prices[mid]['p3_structure_pct'], edited['p3_structure_pct'])
    print('isolated GRID_FILL cut, forecast changes', dict(affected), 'of', len(prices) * len(FIELDS))


def audit(target, cut=False):
    source, report, model = provenance(target)
    lineage(source, model)
    records, eligible, spill = holdout(source)
    split, prices, stream = [identifiers(source, path[6:-4]) for path in (SPLIT, PRICES, STREAM)]
    require(list(split) == list(prices) and set(stream) == {mid for mid, row in eligible.items()
                                                           if row['family'] == 'streamk+ws'}, 'E keys')
    active, counts, zero = Counter(), Counter(), Counter()
    with load(source) as graph:
        params = {name: item['value'] for name, item in graph.PRIOR_CONSTANTS.items()} | model['p3_constants']
        for mid, row in eligible.items():
            saved = prices[mid]
            result = predict(graph, row, split[mid], params, model['priced_rho_bands'], stream, active)
            require(result.keys() == saved.keys(), 'fields')
            exact(saved, **result)
            counts[result['source'] + '|gated_abstain=' + result['p3_gated_abstain']] += 1
            if result['p3_gated_abstain'] == '0' and float(result['p3_gated_structure_pct']) == 0:
                zero[result['family']] += 1
    require(dict(counts) == report['counts'], 'gate totals')
    print('replayed', len(prices) * len(FIELDS), 'prices;', dict(counts))
    print('active non-stream terms', dict(active), 'priced zeros', dict(zero))
    if cut:
        fill_cut(source, eligible, prices, model, split, stream)
    return records, eligible, spill, prices


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('--cut', action='store_true')
    options = parser.parse_args()
    audit(published('graph-mag-2', options.graph), options.cut)

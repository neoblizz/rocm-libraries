#!/usr/bin/env python3
"""Usage: codex_review_fill_cross4.py MAG_REV MECH_REV — M2 matched endpoints, intervals and leverage."""

import argparse
from collections import Counter, defaultdict
from statistics import median

import numpy as np

from codex_review_cross4 import read, verify_panel
from codex_review_fill4 import COMPARISON, COMPARE, FREEZE, MECH, PIN, PROJECTION
from codex_review_fill_trials4 import ARCHIVE, CELLS, LOCK, MANIFEST, bind, ratio
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_mech4 import sample
from codex_review_phase3 import keyed
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_score4 import bootstrap


SCORE = 'graph/codex-mech/peer-split-score.json'
EDIT = 'graph/edits/codex-mech-cross-fill.json'
RESULT = '1937bc5e0ca'
AMENDED = '059a56b7b5e'
METHODS = ('ours', 'fill_wgp', 'fill_cu', 'nofill', 'off', 'wgp_cut', 'zero')
CONTROLS = ('zero', 'fill_wgp', 'off', 'wgp_cut')


def rows(mag, peer):
    frozen, ledger, _ = bind(mag, None, None)
    original = published('codex-mech', RESULT)
    timeline(original, ((PROJECTION, (MECH,)), (COMPARISON, (COMPARE,)), (RESULT, (SCORE, EDIT))))
    require(ancestor(original.rev, peer.rev) and peer.text(EDIT) == original.text(EDIT), 'scored edit changed')
    source = read(peer, MECH)
    matching = keyed(read(peer, COMPARE)['contrasts'], 'key')
    prices = keyed(frozen['cells'], 'cell_id')
    report, edit = read(peer, SCORE), read(peer, EDIT)
    require({key: value for key, value in report.items() if key != 'post_hoc_dependence'} == read(original, SCORE),
            'original score changed')
    if 'post_hoc_dependence' in report:
        updated = published('codex-mech', AMENDED)
        require(ancestor(updated.rev, peer.rev) and peer.text(SCORE) == updated.text(SCORE), 'amendment drift')
    projection = published('codex-mech', PROJECTION).rev
    freeze, timing = [published('graph-mag-2', short).rev for short in (FREEZE, '767e3ab34dc')]
    near(report, dict(our_projection=projection, peer_freeze=freeze, peer_timing=timing, seed=20261216, draws=10000))
    rejected = {key: row['why'] for (key, arm), row in ledger.items() if arm == 'uso1' and row['retained'] == '0'}
    near(edit, dict(forecast_commit=projection, forecast_sha256=digest(peer, MECH), peer_forecast=freeze,
                    peer_sha256=PIN, peer_timing=timing, input_sha256={CELLS: LOCK, MANIFEST: ARCHIVE}))
    require(edit['rejected'] == rejected and len(rejected) == 3, 'exclusion support')
    saved = keyed([row for action in edit['edits'] for row in action['predictions']], 'key')
    results = []
    for entry in source['predictions']:
        key, cell, arm = (entry[field] for field in ('key', 'cell', 'arm'))
        if cell in rejected:
            continue
        base, changed = [ledger[cell, item] for item in ('uso1', arm)]
        require(changed['retained'] == base['retained'] == '1', 'partial arm')
        price = prices[cell,]['arms']
        estimates = {method: ratio(amount, price['uso1'][method]) for method, amount in price[arm].items()}
        cut = matching[key,]['predictions']['wgp_cut'] if matching[key,]['peer_log_fill'] else estimates['fill_wgp']
        estimates.update(ours=entry['pred_pct'], off=entry['off_pct'], wgp_cut=cut, zero=0.)
        delta = ratio(float(changed['delta_pct']), float(base['delta_pct']))
        direct = [100 * (float(changed[f't_rep{rep}']) / float(base[f't_rep{rep}']) - 1) for rep in range(4)]
        floor = max(float(row['floor_pct']) for row in (base, changed))
        near(saved[key,], dict(mid=key, cell=cell, arm=arm, predictions=estimates, identity=entry['identity'],
                               edit=entry['edit'], base_edit=entry['base_edit'], shape=entry['problem'],
                               kernel=entry['kernel'], meas_pct=delta, paired_repeats_pct=direct,
                               paired_pct=median(direct), noise_pct=floor))
        results.append(dict(key=key, problem=entry['problem'], kernel=entry['kernel'], grid=prices[cell,]['base_grid'],
                            stratum=entry['regime']['stratum'], arm=arm, delta=delta, paired=median(direct),
                            floor=floor, details=entry['details'], **estimates))
    require(len(results) == len(saved) == len(set(item['key'] for item in results)) == 24, 'split coverage')
    return results, report, edit['order_witness']


def witness(records, saved):
    short, long = pair = [row for label in ('11008', '24576') for row in records
                          if row['problem'] == f'gfx1201|2048|128|{label}|1' and row['arm'] == 's2']
    service = []
    post = 8 * 2048 * 128 * 2
    for item in pair:
        require(item['kernel'] == '10591' and item['grid'] == 8, 'mismatched kernel')
        base, edited = (item['details'][field] for field in ('base', 'edit'))
        near(edited, dict(service=base['service'], post=post, shortfall=1.))
        near(base, dict(post=0, shortfall=3.))
        service.append(base['service'])
    bound = 100 * post * (1 / service[0] - 1 / service[1])
    observed = short['delta'] - long['delta']
    upper = observed + short['floor'] + long['floor']
    near(saved, dict(mids=[row['key'] for row in pair], B_bytes=service, post_bytes=post,
                     predicted_pp_range=[bound / 4, bound], fixed_pp=short['ours'] - long['ours'],
                     observed_pp=observed, plus_two_floors_pp=upper, paired_pp=short['paired'] - long['paired']))
    print('K order, predicted range / measured / +2 floors pp', bound / 4, bound, observed, upper)


def leverage(label, group, saved):
    print(label, 'support', dict(Counter(item['kernel'] for item in group)))
    for method in ('ours', 'fill_wgp'):
        result = bootstrap(sample(group, method))
        print(' ', method, 'point, CI', *[round(float(val), 6) for val in (result['gaps'][1], *result['intervals'][1])])
        for unit in ('problem', 'kernel'):
            effects = {}
            for omitted in sorted({row[unit] for row in group}):
                retained = [row for row in group if row[unit] != omitted]
                by_problem = defaultdict(list)
                for entry in sample(retained, method):
                    by_problem[entry.problem].append(entry.losses())
                scores = [list(map(median, zip(*losses))) for losses in by_problem.values()]
                price, zero = map(median, zip(*scores))
                effects[omitted] = price - zero
            if method == 'ours' and saved:
                near(saved['gap_omit_' + unit], effects)
            rounded = {key: round(value, 6) for key, value in effects.items()}
            print('   omit', unit, (min(rounded.values()), max(rounded.values())) if unit == 'problem' else rounded)
        if saved:
            by_kernel = defaultdict(lambda: defaultdict(list))
            for item, entry in zip(group, sample(group, method), strict=True):
                by_kernel[item['kernel']][entry.problem].append(entry.losses())
            centers = np.array([np.median([np.median(arms, axis=0) for arms in problems.values()], axis=0)
                                for _, problems in sorted(by_kernel.items())])
            amount, baseline = np.median(centers, axis=0).tolist()
            near(saved['equal_kernel'], {method: amount, 'zero': baseline})
            if method == 'ours':
                draws = np.random.default_rng(20261216).integers(len(centers), size=(10000, len(centers)))
                fitted, control = np.median(centers[draws], axis=1).T
                limits = np.quantile(fitted - control, [.025, .975]).tolist()
                near(saved['paired_vs_zero'], dict(delta=amount - baseline, ci95=limits))
                print('   kernel-weighted gap and CI', round(amount - baseline, 6), *[round(val, 6) for val in limits])


def audit(mag, peer):
    results, report, saved = rows(mag, peer)
    witness(results, saved)
    intervals = 0
    for section, field in [('panels', 'delta'), ('directly_paired', 'paired')]:
        groups = defaultdict(list)
        for item in results:
            row = item | dict(delta=item[field])
            groups['all'].append(row)
            groups[row['stratum']].append(row)
            if row['grid'] < 64:
                groups['below32' if row['grid'] < 32 else '32to63'].append(row)
        require(groups.keys() == report[section].keys(), 'missing panel')
        for name, group in groups.items():
            verify_panel(report[section][name], group, METHODS, CONTROLS)
            intervals += len(CONTROLS) * (len(METHODS) - 1)
            if name in ('all', 'under'):
                saved = report.get('post_hoc_dependence', {}).get(name) if section == 'panels' else None
                leverage(section + ':' + name, group, saved)
    print('matched intervals', intervals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('mech')
    options = parser.parse_args()
    audit(published('graph-mag-2', options.graph), published('codex-mech', options.mech))

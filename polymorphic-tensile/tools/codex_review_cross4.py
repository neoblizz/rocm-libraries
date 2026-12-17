#!/usr/bin/env python3
"""Usage: codex_review_cross4.py MAG_REV MECH_REV — verify fixed peer projections and six paired M3 panels."""

import argparse
import json

from codex_review_id4 import near, timeline
from codex_review_library import unique
from codex_review_mag import digest, dimensions
from codex_review_mall_trials4 import commit_time
from codex_review_mech4 import sample
from codex_review_model4 import exposed, stream
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_score4 import bootstrap
from codex_review_skplan4 import FREEZE, FROZEN, PLAN, SIZES, accounting_pair
from codex_review_skprice4 import audit as prices, estimate, log_error
from codex_review_sktrials4 import RESULT
from codex_review_transfer4 import FROZEN as PEER, LOCK, PRICES, cdna


PROJECTION = '2398682d911'
RESULTS = 'ec2f98f29d4'
FORECAST = 'graph/edits/codex-mech-cross-sk.json'
REPORT = 'graph/edits/codex-mech-cross-score.json'
PEAK = {'bf16': 1307.4, 'f32': 163.4, 'fp8': 2614.9}
SUITE = ('ours', 'A', 'B', 'zero')


def read(snapshot, path):
    return json.loads(snapshot.text(path), object_pairs_hook=unique)


def receipt(mag, peer):
    timeline(peer, ((PROJECTION, (FORECAST,)), (RESULTS, (REPORT,))), start=PRICES)
    require(commit_time(FREEZE) < commit_time(PROJECTION) < commit_time(RESULT) < commit_time(RESULTS),
            'cross-branch publication chronology')
    origin, forecast, report = (read(peer, path) for path in (PEER, FORECAST, REPORT))
    require(digest(peer, PEER) == LOCK, 'wrong peer freeze')
    near(forecast, dict(peer_design=published('graph-mag-2', FREEZE).rev, design_sha256=digest(mag, PLAN),
                        forecast_commit=published('codex-mech', PRICES).rev, constants=origin['constants']))
    near(report, dict(forecast_commit=published('codex-mech', PROJECTION).rev, forecast_sha256=digest(peer, FORECAST),
                      peer_freeze=forecast['peer_design'], peer_sha256=digest(mag, FROZEN),
                      timing_commit=published('graph-mag-2', RESULT).rev, seed=20261216, draws=10000,
                      both_clean_panels='identical', decision='no enablement', constants=origin['constants']))
    require(len(report['input_sha256']) == 4 and all(digest(mag, path) == expected
            for path, expected in report['input_sha256'].items()), 'cross receipts')
    return forecast, report


def build(frozen, row, saved, geometry, forecast, entry):
    key = row['cell']
    shape = dimensions(row, ('M', 'N', 'K', 'MT0', 'MT1', 'DU'))
    sizes = (SIZES[row['dtype']],) * 3
    tile = dict(zip(('rows', 'cols', 'depth', 'height', 'width', 'step', 'left', 'right'), shape + sizes[:2], strict=True))
    identity = {field: row[field] for field in ('inc_index', 'sk3_index', 'inc_uid', 'sk3_uid')}
    identity.update(sk3_tiles=row['tiles'], sk3_final=row['grid'], sk3_skTiles=row['probe_skTiles'],
                    sk3_skSplit=row['probe_skSplit'], sk3_reduction=row['probe_reduction'])
    near(frozen, dict(cell=key, tile=tile, arm='sk3', measured_pct=None, kernel=row['kernel'], identity=identity))
    active, _, _ = accounting_pair(row)
    if active or row['inc_valid'] != 'pass' or row['sk3_valid'] != 'pass':
        near(frozen, dict(reason='ambiguous per-tile extra iterations' if active else 'validation not passed'))
        return None
    work = stream(shape, sizes, int(row['grid']), int(row['probe_skTiles']), row['probe_reduction'])
    baseline, delta = float(saved['base_us']), float(saved['meas_pct'])
    nulls = [float(saved[field]) for field in ('aa_null_pct', 'sk_null_pct')]
    margin = max(1., *nulls)
    require(margin <= 5 and saved['retained'] == '1', 'ineligible')
    constants = forecast['constants']
    parts = cdna(shape, sizes, PEAK[row['dtype']], work, baseline, constants)
    fraction = constants['cdna_private']
    slope = exposed(work, fraction, 'sk') / exposed(work, fraction, 'dp')
    intercept = (1 + work['parallel'] - slope) * constants['dispatch_us']
    intercept += constants['setup_us'] + work['rounds'] * constants['peer_us']
    near(frozen, dict(slope=slope, intercept_us=intercept, work=work, pred_pct=parts['pred_structure_pct'],
                      structure_anchor_us=parts['details']['structural_anchor_us']))
    near(100 * (slope - 1 + intercept / baseline), parts['pred_pct'])
    anchored = dict(ours=parts['pred_pct'], zero=0.)
    direct = dict(ours=parts['pred_structure_pct'], zero=0.)
    for label, settings in entry['design_constants'].items():
        anchored[label] = estimate(*geometry, settings, baseline)
        direct[label] = round(estimate(*geometry, settings), 6)
    metadata = dict(key='sk/' + key, stratum=row['stratum'], kernel=row['kernel'],
                    problem='|'.join(['gfx942', row['M'], row['N'], row['K'], '1']))

    def losses(arm):
        return {name: abs(log_error(amount, delta)) for name, amount in arm.items()}

    return dict(**metadata, tile=tile, identity=identity, predictions=anchored, structure=direct,
                anchor_us=baseline, measured_pct=delta, meas_pct=delta, details=parts['details'], terms_pp=parts['terms_pp'],
                losses=losses(anchored), structure_losses=losses(direct), check_margin_pp=margin,
                validation='pass/pass', slots=24, arm_nulls_pct=nulls, both_clean=True)


def verify_panel(saved, group, methods=SUITE, comparators=('A', 'B', 'zero')):
    near(saved, dict(contrasts=len(group), kernels=len({item['kernel'] for item in group}),
                     problems=len({item['problem'] for item in group})))
    require(set(saved['keys']) == {item['key'] for item in group} and len(saved['keys']) == len(group)
            and set(saved['scores']) == set(methods) and set(saved['against']) == set(comparators), 'panel membership')
    for control in comparators:
        require(set(saved['against'][control]) == set(methods) - {control}, 'contrast coverage')
        for arm, summary in saved['against'][control].items():
            check = bootstrap(sample(group, arm, control), seed=20261216)
            near(saved['scores'], dict(zip((arm, control), check['points'][1].tolist(), strict=True)))
            lower, upper = check['intervals'][1].tolist()
            label = ('one problem' if check['problems'] == 1 else 'win' if upper < 0 else
                     'loss' if lower > 0 else 'unresolved')
            near(summary, dict(delta=float(check['gaps'][1]), ci95=[lower, upper], verdict=label))


def audit(mag, peer):
    entry, design, ledger, structures = prices(mag)
    forecast, report = receipt(mag, peer)
    rows = forecast['predictions'] + forecast['excluded']
    require(len(rows) == len({row['cell'] for row in rows}) == 10, 'forecast support')
    expected, exclusions = [], {}
    for row in rows:
        key = row['cell']
        calculated = build(row, design[key], ledger[key,], structures[key], forecast, entry)
        if calculated:
            expected.append(calculated)
        else:
            exclusions[key] = row['reason']
    require(len(expected) == 6 and exclusions == report['excluded'], 'admission support')
    edit, = report['edits']
    near(edit, dict(n=6, predictions=expected))
    for kind, section in [('predictions', 'panels'), ('structure', 'structure_panels')]:
        require(set(report[section]) == {'SP', 'S', 'P'}, 'cohorts')
        for cohort, saved in report[section].items():
            group = [row | row[kind] | dict(delta=row['measured_pct']) for row in expected if row['stratum'] in cohort]
            verify_panel(saved, group)
            result = bootstrap(sample(group, 'ours'))
            print(kind, cohort, 'medians (peer, A, B, zero)', *(round(saved['scores'][label], 6) for label in SUITE),
                  'R0 gap CI', *(round(float(value), 6) for value in result['intervals'][1]))
    return expected


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('mech')
    options = parser.parse_args()
    audit(published('graph-mag-2', options.graph), published('codex-mech', options.mech))

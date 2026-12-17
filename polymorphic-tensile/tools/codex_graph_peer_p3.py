#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_peer_p3.py [--check] [--refit]

Audit the graph-core P3 freeze on the same planned workers and source guards
as the independent forecasts. Only optional replication of the 19-row fit
needs SciPy. Do not import the peer's fitter, scoring code or decisions.
"""

import argparse
import json
import math
from collections import Counter
from statistics import mean, median
from tempfile import TemporaryDirectory

from codex_graph_audit import records, text
from codex_graph_compare import load_peer
from codex_graph_evidence import OUT, check, collect, groups, percent, publish, stream_regime, table, unique
from codex_graph_external import BASE
from codex_graph_external_score import score_rows
from codex_graph_model import spearman, widths
from codex_graph_p3 import ARMS
from graph_viz.p3_record import same_record


FREEZE = '880050e8a71'
MODEL = '59a75479b6f'
SCORE = '028303af342'
RECORD = 'graph/edits/graph-core-p3-frozen.json'
FIELDS = {'core': 'pred_structure_only_pct', 'anchor': 'pred_anchored_pct', 'source': 'p3_session_frozen_pct'}
OPTIONS = {**ARMS, 'S/Q': 'steal_increment'}
PARAMS = ('t_fixed_us', 'sk_fixed_us', 'sk_tile_us', 'ws_probe_us')


def training(frozen):
    plans = {(arch, *[int(item[key]) for key in ('M', 'N', 'K', 'B')]) for arch in ('gfx942', 'gfx950')
             for item in records(BASE, f'data/feature_enable_p3_frozen_{arch}.csv').values()}
    check(sorted('|'.join(map(str, key)) for key in plans) == frozen['fit']['purged_problems'], 'problem purge')
    expected = {item.source for item in collect() if item.case == 'stream' and item.scope == 'test'
                and item.regime.problem not in plans}
    rows = [item for item in records(MODEL, 'graph/measurements.csv').values()
            if item['source'].split('; ')[0] in expected]
    check(len(rows) == len(expected) == frozen['fit']['rows'] == 19 and
          [row['mid'] for row in rows] == frozen['fit']['mids'], 'training rows')
    print('fit rows:', Counter(row['edit_id'] for row in rows), 'problems:', len({row['problem_key'] for row in rows}))
    return rows


def ratio(structure, constants, anchor, increment, steals):
    """Independent readout of the frozen primitives; intentionally preserve the A denominator."""
    fixed, setup, segment, probe = constants
    base = anchor or (structure['t_est_us'] + fixed)
    if increment:
        return math.log1p(probe / base)
    if structure['degraded']:
        return 0.0
    work = max(0.05 * base, base - fixed)
    service = max(work * structure['path_ratio'], structure['traffic_sk'] / structure['bw_tier_Bpus'])
    if structure['whole'] and structure['dp_path'] == structure['sk_path']:
        service = work
    cost = service + segment * structure['segs'] + probe * steals - work + setup
    return math.log1p(max(-0.99, cost / base))


def reproduce(core, ingest, rows, anchored):
    from scipy.optimize import least_squares

    inputs = []
    for row in rows:
        base = ingest.row_cell(row)
        anchor = base.pop('base_us') if anchored else None
        changed, _, refused = core.apply_edit(base, core.parse_edit(';'.join(filter(None, [row['base_edit'], row['edit']]))))
        check(not refused, 'refused training edit')
        inputs.append((core.streamk_structure(changed), anchor, row['edit_id'] == 'ws_SQ', bool(changed.get('WQS')),
                       math.log1p(float(row['meas_pct']) / 100), math.sqrt((float(row['noise_pct']) / 100)**2 + .01**2)))

    def residual(values):
        return [(ratio(path, values, clock, increment, steals) - observed) / noise
                for path, clock, increment, steals, observed, noise in inputs]

    fits = [least_squares(residual, start, bounds=([0, -2, -1, -5], [9, 10, 5, 20]),
                          loss='soft_l1', max_nfev=300) for start in ([0, 0, 0, 0], [2, 1, .5, .5])]
    return min(fits, key=lambda fit: fit.cost).x


def configuration(plan, arch):
    regime = stream_regime(plan, arch)
    tokens = {'f8n': 'fp8', 'f8': 'fp8', 'bf8n': 'bf8', 'c32': 'c64', 'c64': 'c128'}
    left, right = regime.dtype.split('->')[0].split('/')
    return dict(arch=arch, M=regime.rows, N=regime.cols, K=regime.depth, batch=regime.batch,
                MT0=regime.tile[0], MT1=regime.tile[1], DU=regime.tile[2], GSU=regime.gsu, GSU_inc=regime.gsu,
                transA=regime.layout[0], transB=regime.layout[1], dtype=tokens.get(left, left),
                dtypeB=tokens.get(right, right), bpe_d=widths(regime.dtype)[2], ws_bpe=regime.ws_bytes,
                occupancy=max(1, int(plan['occupancy'] or 1)))


def rebuild(directory, frozen, refit):
    check(frozen['model_commit'] == MODEL and same_record(text(FREEZE, RECORD), text(SCORE, RECORD)), 'mutated freeze')
    core, ingest = load_peer(directory, MODEL)
    train = training(frozen)
    constants = {}
    for field, branch in [('core', 'structure_only'), ('anchor', 'anchored')]:
        archived = [frozen['fit']['constants_' + branch][name] for name in PARAMS]
        values = reproduce(core, ingest, train, field == 'anchor') if refit else archived
        check(max(abs(actual - prior) for actual, prior in zip(values, archived)) <= 0.000051, 'fit drift')
        constants[field] = values
        print(field, 'fit', ', '.join(f'{value:.5f}' for value in values))
    times = {}
    for arch in ('gfx942', 'gfx950'):
        for row in records(BASE, f'data/feature_enable_p3_measured_{arch}.csv').values():
            if row['arm']:
                times[arch, row['cell']] = float(row['inc_mean_us'])
    errors = []
    for price in frozen['predictions']:
        arch, cell, arm = (price[key] for key in ('arch', 'cell', 'arm'))
        plan = records(BASE, f'data/feature_enable_p3_frozen_{arch}.csv')[int(price['source'].split(':')[-1])]
        check(plan['cell'] == cell, 'plan row')
        base = configuration(plan, arch)
        edit = ';'.join(filter(None, [price['base_edit'], price['edit']]))
        changed, _, refused = core.apply_edit(base, core.parse_edit(edit))
        check(not refused, 'refused P3 edit')
        path = core.streamk_structure(changed)
        for key in ('tier', 'dp_path', 'sk_path', 'segs', 'n_inside', 'whole', 'grid'):
            check(path['grid_used' if key == 'grid' else key] == price['graph_path'][key], 'frozen graph path: ' + key)
        for field in ('core', 'anchor'):
            if field == 'anchor' and (arch, cell) not in times:
                check((arch, cell) == ('gfx942', '20') and price[FIELDS[field]] is None, 'missing anchor')
                continue
            clock = times[arch, cell] if field == 'anchor' else None
            value = ratio(path, constants[field], clock, arm == 'S/Q', bool(changed.get('WQS')))
            errors.append(abs(100 * math.expm1(value) - price[FIELDS[field]]))
    check(len(errors) == 188 and max(errors) <= (0.001 if refit else 0.01), 'frozen price drift: ' + str(max(errors)))
    print('independent price arithmetic: max deviation', round(max(errors), 6), 'pp')


def metrics(rows, field, floor='guard_pct'):
    pairs = [(row[field], row['observed_pct'], row[floor]) for row in rows if row[field] is not None]
    if not pairs:
        return dict(n=0)
    observed = [actual for _, actual, _ in pairs]
    estimates = [price for price, _, _ in pairs]
    resolved = [(price, actual) for price, actual, noise in pairs if abs(actual) > noise]
    return dict(n=len(pairs), spearman=spearman(estimates, observed),
                med_abs_log=median(abs(math.log((100 + price) / (100 + actual))) for price, actual, _ in pairs),
                within_one_floor=mean(abs(price - actual) <= noise for price, actual, noise in pairs),
                n_resolved=len(resolved),
                sign_acc_resolved=mean(price * actual > 0 for price, actual in resolved) if resolved else None)


def decisions(rows, field, floor='guard_pct'):
    enabled = [row for row in rows if row[field] < -1]
    gained = [row for row in rows if row['observed_pct'] < -row[floor]]
    return dict(enabled=len(enabled), enabled_and_gain=sum(row in gained for row in enabled),
                enabled_but_slower=sum(row['observed_pct'] > row[floor] for row in enabled),
                missed_gains=sum(row not in enabled for row in gained), measured_gains=len(gained))


def pair(frozen, scored):
    locked = unique(frozen['predictions'], 'arch', 'cell', 'arm')
    independent = {(row['arch'], row['cell'], row['option']): row for row in score_rows() if row['panel'] == 'p3'}
    for item in scored['rows']:
        arch, cell, arm = (item[key] for key in ('arch', 'cell', 'arm'))
        price = locked.pop((arch, cell, arm))
        check(all(item[key] == value for key, value in price.items()), 'unfrozen price')
        evidence = independent.pop((arch, cell, OPTIONS[arm]))
        check(abs(item['meas_pct'] - evidence['observed_pct']) < 1e-8 and item['valid'], 'observation drift')
        check(int(evidence['grid']) == price['graph_path']['grid'] and
              int(item['final_grid']) == evidence['actual_grid'], 'grid mismatch')
        path, line = item['src'].split(':')
        source = records(BASE, path)[int(line)]
        check(source['cell'] == cell and source['arm'] == ('sk4_ws' if arm == 'S/Q' else arm), 'source arm')
        floor = 100 * float(source['ws_vs_q_floor' if arm == 'S/Q' else 'floor_used'])
        check(abs(item['floor_pct'] - floor) < 1e-8, 'incorrect peer floor')
        yield dict(arch=arch, cell=cell, arm=arm, scope=evidence['scope'], grid=int(evidence['grid']),
                   realized=evidence['actual_grid'], observed_pct=evidence['observed_pct'], floor_pct=floor,
                   guard_pct=evidence['noise_pct'], independent=float(evidence['predicted_pct']),
                   **{name: price[key] for name, key in FIELDS.items()}, zero=0.0,
                   enabled=source['cell_enable'], evidence=evidence['evidence'])
    check(not independent and set(locked) == {('gfx942', '20', arm) for arm in OPTIONS}, 'unpaired forecast')


def score(rows, published):
    labels = {'core': 'graph structure-only', 'anchor': 'graph anchored', 'source': 'P3 session frozen', 'zero': 'zero'}
    for label, expected in published['by'].items():
        frame = [row for row in rows if (row['arm'] != 'S/Q' if label == 'all arms' else row['arm'] == label)]
        matched = [row for row in frame if row['scope'] == 'matched']
        check(len(frame) == expected['n'] and len(frame) - len(matched) == expected['unrealized_grid'], 'grid counts')
        for field, name in labels.items():
            original = metrics(frame, field, 'floor_pct')
            for key, value in expected['metrics'][name].items():
                check(original[key] == value or abs(original[key] - value) < 1e-10, 'published score: ' + key)
            if label != 'S/Q' and field in ('core', 'anchor'):
                check(decisions(frame, field, 'floor_pct') == expected['decisions'][name[6:]], 'published decisions')
        fields = ['independent', *labels]
        if label == 'S/Q':
            fields.extend(['core_composed', 'anchor_composed'])
        for field in fields:
            details = metrics(matched, field)
            if not details['n']:
                continue
            yield dict(panel=label, model=field, **details, **decisions(matched, field))


def composition(rows):
    for (arch, cell), panel in groups(rows, 'arch', 'cell').items():
        frame = {row['arm']: row for row in panel}
        check(len(frame) == len(panel) == 4 and len({row['enabled'] for row in panel}) == 1, 'incomplete P3 menu')
        increment = frame['S/Q']
        result = dict(arch=arch, cell=cell, scope=increment['scope'], guarded=increment['enabled'])
        for field in ('independent', 'core', 'anchor', 'source', 'observed_pct'):
            if field != 'source':
                chained = percent(100 + frame['sk4_ws'][field], 100 + frame['sk4'][field])
                result[field + '_direct'] = increment[field]
                result[field + '_composed'] = chained
                result[field + '_gap'] = chained - increment[field]
                increment[field + '_composed'] = chained
            if field != 'observed_pct':
                best = min(ARMS, key=lambda arm: frame[arm][field])
                result[field + '_choice'] = best if frame[best][field] < -1 else 'inc'
        check(abs(result['independent_gap']) < 1e-6 and abs(result['observed_pct_gap']) < 0.05, 'composition control')
        yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--refit', action='store_true', help='replicate prior fit using its purged training rows only')
    args = parser.parse_args()
    frozen = json.loads(text(FREEZE, RECORD))
    published = json.loads(text(SCORE, 'graph/eval/p3_heldout.json'))
    with TemporaryDirectory() as directory:
        rebuild(directory, frozen, args.refit)
    rows = list(pair(frozen, published))
    menus = list(composition(rows))
    cards = list(score(rows, published))
    check(len(rows) == 92 and len(menus) == 23, 'P3 coverage')
    publish(OUT / 'core-p3-composition.csv', table(menus), args.check)
    publish(OUT / 'core-p3-scores.csv', table(cards), args.check)
    print('all published metrics verified;', len(cards), 'matched comparisons')
    for field in ('core', 'anchor', 'independent', 'source'):
        print(field, Counter((row[field + '_choice'], row['guarded']) for row in menus if row['scope'] == 'matched'))


if __name__ == '__main__':
    main()

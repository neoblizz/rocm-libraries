#!/usr/bin/env python3
"""Usage: codex_review_skfit3.py TRUSTED_MAG_REV [--routing] — stream objective, Jacobian, LOPO; never refit."""

import argparse
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
import math
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from codex_review_graphrows import Snapshot
from codex_review_mag import dimensions
from codex_review_mag_guard import reader
from codex_review_mag_id import binding, close
from codex_review_pub3 import introduced
from codex_review_queue import require
from codex_review_serial import bounds
from codex_review_skbounds3 import FIT, setup
from codex_review_skdesign3 import percentage
from codex_review_skfaults3 import FILES, MODULES, REPORT, PRED, EDIT
from codex_review_tierscore import errors


FOLDS = 'graph/eval/graph-mag-sk-lopo-folds.json'
NAMES = ('t_fixed_us', 'sk_fixed_us', 'sk_tile_us')
ALT = dict(t_fixed_us=3., sk_fixed_us=0., sk_tile_us=.5)


def scaled(row, path, vector):
    duration = float(row['base_us'])
    scale = math.hypot(float(row['noise_pct'])/100, .01)
    work = max(.05 * duration, duration - vector['t_fixed_us'])
    tier = path['traffic_sk'] / path['bw_tier_Bpus']
    inert = path['whole'] and path['dp_path'] == path['sk_path']
    branch = not inert and tier > work * path['path_ratio']
    pinned = duration - vector['t_fixed_us'] < .05 * duration
    derivative = 0. if inert or pinned else (1. if branch else 1. - path['path_ratio'])
    predicted = percentage(path, vector, duration)
    require(predicted > -99, 'clipped derivative')
    total = duration * (1 + predicted / 100)
    slopes = np.array([derivative, 1., path['segs']]) / total
    forward = np.log1p(.001 * slopes) / (.001 * scale)
    residual = math.log((100 + predicted) / (100 + float(row['meas_pct']))) / scale
    return residual, forward, slopes / scale, '+'.join(name for name, active in [('work', pinned), ('tier', branch)] if active)


def identification(record, train, names, paths, rows, vector):
    data = [scaled(rows[key], paths[key], vector) for key in train]
    columns = [NAMES.index(name) for name in names]
    jac = np.array([point[1] for point in data])[:, columns]
    fisher = jac.T @ jac
    cov = np.linalg.inv(fisher)
    standard = np.sqrt(np.diag(cov))
    correlations = cov / np.outer(standard, standard)
    require(math.isclose(record['condition_number'], np.linalg.cond(fisher), rel_tol=1e-8), 'condition number')
    if 'jacobian_rank' in record:
        require(np.linalg.matrix_rank(jac) == record['jacobian_rank'] and
                np.allclose(np.linalg.svd(jac, compute_uv=False), record['jacobian_singular_values'], rtol=1e-9), 'SVD')
    for index, name in enumerate(names):
        values = {label: correlations[index, other] for other, label in enumerate(names) if label != name}
        partner = max(values, key=lambda label: abs(values[label]))
        expected = dict(nominal_se_us=standard[index], max_abs_corr=abs(values[partner]), corr_partner=partner, corr=values)
        close(record['constants'][name], expected, name, 2e-8)
        if 'moved' in record:
            hits = [rows[key]['stratum'] for key, item in zip(train, jac, strict=True) if abs(item[index]) > 1e-9]
            close(record['moved'][name], dict(rows=len(hits), problems=len(hits), strata=dict(Counter(hits))), name)
    analytic = np.array([point[2] for point in data])[:, columns]
    residuals = np.array([point[0] for point in data])
    robust = analytic / (1 + residuals[:, None]**2)**.75
    inverse = np.linalg.inv(robust.T @ robust)
    local = np.sqrt(np.diag(inverse))
    print(len(train), 'rows; published J condition(JTJ), SE', round(float(np.linalg.cond(fisher)), 5),
          standard.round(5).tolist(), 'soft-L1 Jacobian sensitivity SE/max corr', local.round(5).tolist(),
          round(float(np.max(abs(inverse / np.outer(local, local) - np.eye(len(names))))), 6))


def collect(source, snapshot, plan, paths, rows, settings):
    fit = json.loads(source.text(FIT))
    folds = json.loads(source.text(FOLDS))
    require(introduced(snapshot, FOLDS).rev == source.rev and folds['reproduces'] == binding(source, FIT)
            and folds['folds'] == fit['folds'] and tuple(fit['fitted']) == tuple(folds['fitted']) == NAMES, 'LOPO')
    limits = bounds(source)
    require(fit['bounds'] == {name: list(limits[name]) for name in NAMES}, 'domain')
    selected = [key for key in rows if rows[key]['stratum'] in 'WPC']
    control = [key for key in selected if rows[key]['stratum'] in 'WC']
    require(fit['primary_strata'] == list('WPC') and fit['n_primary'] == fit['n_primary_problems'] == len(selected) == 23
            and len(fit['folds']) == 23 and len(control) == 13 and
            len({dimensions(plan[key], 'MNK') for key in selected}) == 23, 'primary mask')
    trials = []
    phase1 = settings['phase1_calibrated']

    def at(train, record, names):
        terms = record['constants']
        require(tuple(terms) == names, 'free variables')
        for name, value in terms.items():
            low, high = limits[name]
            side = 'lower' if value <= low + 1e-9 else 'upper' if value >= high - 1e-9 else ''
            require(low <= value <= high and record['at_bound'][name] == side, name)
        vector = phase1 | terms
        residuals = [scaled(rows[key], paths[key], vector)[0] for key in train]
        cost = math.fsum(math.hypot(1, value) - 1 for value in residuals)
        if 'cost' in record:
            close(cost, record['cost'], 'objective', 1e-9)
        trials.append((train, names, terms, residuals, record.get('cost', cost)))
        if 'identification' in record:
            identification(record['identification'], train, names, paths, rows, vector)
        return vector

    primary = at(selected, fit, NAMES)
    prices = {key: {} for key in rows}
    for key in rows:
        for name, vector in [('phase1', phase1), ('priors', settings['priors']), ('fit', primary)]:
            prices[key][name] = percentage(paths[key], vector, float(rows[key]['base_us']))
    for key, fold in zip(selected, fit['folds'], strict=True):
        train = [other for other in selected if other != key]
        require(fold['left_out'] == int(key) and fold['problem'] == list(dimensions(plan[key], 'MNK')) and
                fold['n_train'] == len(train) and fold['left_out_meas_pct'] == float(rows[key]['meas_pct']), 'fold ID')
        vector = at(train, fold, NAMES)
        predicted = percentage(paths[key], vector, float(rows[key]['base_us']))
        close(fold['left_out_pred_pct'], predicted, key)
        close(fold['left_out_pred_log'], math.log1p(predicted / 100), key)
        prices[key]['lopo'] = predicted
    at(list(rows), fit['secondary']['all_strata'], NAMES)
    at(control, fit['secondary']['W+C_t_fixed_at_phase1'], NAMES[1:])
    for label, vector in [('fit', primary), ('phase1', phase1)]:
        counts = Counter(scaled(rows[key], paths[key], vector)[3] or 'none' for key in selected)
        require(fit['active_floors_at_measured_anchors'][label] == counts, 'active floor counts')

    def score(members, name, stored):
        metrics = errors([(prices[key][name], float(rows[key]['meas_pct'])) for key in members])
        close(stored, dict(n=len(members), graph=metrics['med_abs_log'], rho=metrics['spearman'], zero=metrics['zero']), name)

    for name, label in [('fit', 'in_sample'), ('lopo', 'lopo'), ('phase1', 'frozen_phase1_anchored'),
                        ('priors', 'frozen_priors_anchored')]:
        score(selected, name, fit[label])
    for stratum in 'WPC':
        members = [key for key in selected if rows[key]['stratum'] == stratum]
        panel = fit['by_stratum'][stratum]
        for name in ('fit', 'lopo', 'phase1'):
            score(members, name, panel[name])
        print(stratum, 'LOPO/zero', *(round(panel['lopo'][name], 6) for name in ('graph', 'zero')))
    skinny = [key for key in rows if key not in selected]
    for key in skinny:
        prices[key]['structure_phase1'] = percentage(paths[key], phase1)
    for name, saved in fit['skinny']['scores'].items():
        score(skinny, name, saved)
    print('cost', round(fit['cost'], 6), 'floors', fit['active_floors_at_measured_anchors'], 'LOPO', fit['lopo'])
    return fit, trials, limits


def routing(source, fit, trials, limits):
    files = tuple(path for path in FILES if path not in (REPORT, EDIT, PRED, PRED + '.sha256'))
    with reader(source, MODULES, files) as (peer, root):
        original = peer.fit_sk
        starts = []
        pending = list(trials)

        def inspect(train, base, names=NAMES):
            expected, labels, terms, values, cost = pending.pop(0)
            require(names == labels and [str(item.cid) for item in train] == expected, 'routing order')
            points = [[1e-6 if name == 't_fixed_us' else 0. for name in names], [ALT[name] for name in names]]

            def check(function, start, *, bounds, loss, f_scale, max_nfev):
                require(start == points.pop(0) and loss == 'soft_l1' and f_scale == 1 and max_nfev == 200,
                        'optimizer settings')
                require(bounds == tuple([limits[name][side] for name in names] for side in (0, 1)), 'bounds')
                vector = list(terms.values())
                require(np.allclose(function(vector), values, rtol=1e-11, atol=1e-11), 'residuals')
                starts.append(len(train))
                return SimpleNamespace(x=vector, cost=cost)

            with patch.object(peer, 'least_squares', side_effect=check):
                output = original(train, base, names)
            require(not points, 'missing starts')
            return output

        with patch.object(peer, 'git_head', return_value=fit['model_commit']), patch.object(peer, 'fit_sk',
                          side_effect=inspect), redirect_stdout(StringIO()):
            require(peer.cmd_fit(SimpleNamespace()) == 0, 'fit routing')
        require(not pending and json.loads((root / FIT).read_text()) == fit, 'reconstructed fit report')
        print('intercepted solver calls', len(starts), 'residuals', sum(starts), 'full fit JSON matches')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--routing', action='store_true')
    args = parser.parse_args()
    snapshot = Snapshot(args.mag)
    source, plan, paths, rows, settings = setup(snapshot)
    fit, trials, limits = collect(source, snapshot, plan, paths, rows, settings)
    if args.routing:
        routing(source, fit, trials, limits)

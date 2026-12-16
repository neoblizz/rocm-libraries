#!/usr/bin/env python3
"""Usage: codex_review_tierfit.py TRUSTED_MAG_REV [--routing] — inspect published split vectors, never refit."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
import math
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from scipy import optimize

from codex_review_archive2 import keyed
from codex_review_corefolds import load, prices
from codex_review_graphrows import Snapshot, exact
from codex_review_mag import TRIPLE, digest
from codex_review_mag_guard import TOOLS, reader
from codex_review_mag_id import binding, close
from codex_review_mag_score import LEDGER
from codex_review_pub3 import introduced
from codex_review_queue import require
from codex_review_tier3 import ARMS, CODE, CORE, archive, price, problem, workspace
from codex_review_tierraw import RAW
from codex_review_tierscore import CELLS, FOLDS, SCORE, SOURCES, by_problem, errors, fold_vectors, publication


FIT = 'graph/graph-mag-split-constants.json'
EDIT = 'graph/edits/graph-mag-split-heldout-frozen.json'
PRED = 'graph/eval/graph-mag-split-heldout.csv'
REPORT = 'graph/eval/graph-mag-split-heldout-score.json'
SPLIT = ('split_wg_cost', 'launch_us', 'reduce_eff')
UPPER = (2., 200., 20.)
MODES = ('anchored', 'structure')
MODULES = (*TOOLS[:-1], 'graph_mag_eval', 'graph_mag_split')
FILES = (*SOURCES, CELLS, CELLS + '.json', SCORE, FOLDS, LEDGER, FIT, EDIT, PRED, PRED + '.sha256')


def freeze_at(snapshot):
    original, _, plan, probes = archive(snapshot)
    source = publication(snapshot)
    require(all(introduced(snapshot, path).rev == source.rev for path in (FIT, EDIT, PRED, PRED + '.sha256')),
            'forecast order')
    require(digest(source, EDIT) == '7b57c5a3a4178531d568ab810a2837f68f64f5077c6711e95d39976a79ad9560', 'edit drift')
    frozen = json.loads(source.text(EDIT))
    expected = dict(split_constants=FIT, section2_folds=FOLDS, graph_core=CORE, graph_mag_split=CODE)
    require(frozen['inputs'] == {name: binding(source, path) for name, path in expected.items()}, 'freeze inputs')
    require(frozen['predictions'] == binding(source, PRED) and source.text(PRED + '.sha256') ==
            f"{digest(source, PRED)}  graph-mag-split-heldout.csv\n", 'forecast binding')
    fit = json.loads(source.text(FIT))
    options = dict(stat='mean', s2=False, reduction='pct')
    require(fit['cells'] == binding(source, CELLS) | dict(options=options) and fit['score'] == binding(source, SCORE)
            and fit['section2_folds'] == binding(source, FOLDS), 'fit sources')
    require(fit['model'] == frozen['model'] == 'E0' and fit['tau'] == .01 and
            frozen['constants'] == {arm: fit['arms'][arm]['constants'] for arm in MODES}, 'fit/forecast mismatch')
    require(fit['bounds'] == {field: [0, cap] for field, cap in zip(SPLIT, UPPER, strict=True)}, 'bounds')
    require(binding(source, LEDGER) == json.loads(source.text(FOLDS))['measurements'], 'historical menu')
    selected = [row for row in source.csv(CELLS).values() if row['arm'] != 'uso1' and row['retained'] == '1']
    rows = keyed(selected, 'cell_id', 'arm')
    require(len(rows) == 15 and len({(row['M'], row['K']) for row in selected}) == 5, 'primary mask')
    return original, source, plan, probes, fit, rows


def evidence(model, plan, probes, rows, arm, base, saved):
    parameters = saved['constants']
    require(tuple(parameters) == SPLIT and all(0 <= parameters[key] <= cap for key, cap in zip(SPLIT, UPPER, strict=True)),
            'parameter domain')
    require(saved['n_cells'] == 15 and saved['n_weights'] == 5 and list(keyed(saved['rows'], 'cell_id', 'arm')) == list(rows),
            'fit frame')
    cases, losses, tests, prior = {}, [], [], []
    for ((key, name), row), record in zip(rows.items(), saved['rows'], strict=True):
        expected = float(row['delta_pct'])
        require(record['meas_pct'] == expected, 'training outcome')
        anchor = float(row['t_base_us']) if arm == 'anchored' else None
        cell, split = problem(plan[key], probes[key]), ARMS[name]
        reference, estimate, _ = price(model, cell, split, base, anchor)
        terms = reference['E0']
        duration = estimate if anchor is None else anchor
        features = np.array([split - 1, 1 / duration, 2 * workspace(cell, split) / (640000 * duration)])
        offset = math.fsum(value for label, value in terms.items() if label not in
                           ('SPLIT_OVERHEAD', 'EXTRA_LAUNCH', 'REDUCTION_TRAFFIC'))
        coefficients = np.array([parameters[field] for field in SPLIT])
        fraction = features * coefficients
        forecast = offset + np.log1p(fraction).sum()
        predicted = 100 * math.expm1(forecast)
        close(record['fit_pct'], predicted, (key, arm, name))
        scale = math.hypot(float(row['floor_pct']) / 100, .01)
        residual = (forecast - math.log1p(expected / 100)) / scale
        gradient = features / (1 + fraction) / scale
        cases[key, name] = (residual, gradient, (row['M'], row['K']))
        losses.append((predicted, expected))
        tests.append((record['lowo_pct'], expected))
        prior.append((100 * math.expm1(math.fsum(terms.values())), expected))
    for group, values in [('in_sample', losses), ('lowo', tests), ('base_vector_unfitted', prior)]:
        close(saved[group], errors(values), group)
    grouped = {key: errors([pair for (cid, _), pair in zip(rows, tests, strict=True) if cid == key])
               for key in {cid for cid, _ in rows}}
    close(saved['lowo_per_problem'], by_problem(grouped, 'sp-'), 'weighted error')
    residuals, derivatives, _ = zip(*cases.values(), strict=True)
    result = objective(np.array(residuals), np.array(derivatives))
    close(saved['cost'], result.cost, 'soft_l1')
    covariance = np.linalg.inv(result.jac.T @ result.jac)
    standard = np.sqrt(np.diag(covariance))
    correlations = covariance / np.outer(standard, standard)
    for index, field in enumerate(SPLIT):
        info = saved['identification_local_nominal'][field]
        correlation, partner = max((abs(correlations[index, other]), label) for other, label in enumerate(SPLIT)
                                   if other != index)
        require(info['value'] == parameters[field] and info['corr_partner'] == partner and
                info['at_bound'] == ('lower' if field == 'launch_us' else ''), 'identification')
        require(np.allclose([info['se_local_nominal'], info['se_over_bound_width'], info['max_abs_corr']],
                            [standard[index], standard[index] / UPPER[index], correlation], rtol=2e-5, atol=1e-8), field)
    print(arm, 'cost, local SE, max |corr|', round(result.cost, 6), standard.round(6).tolist(),
          round(float(np.max(abs(correlations - np.eye(3)))), 5), 'LOWO/zero',
          *(round(saved['lowo'][field], 6) for field in ('med_abs_log', 'zero')))
    return cases


def objective(residuals, derivatives):
    norm = np.hypot(1, residuals)
    return SimpleNamespace(cost=float(sum(norm - 1)), jac=derivatives / norm[:, None]**1.5)


def forecast(source, model, vectors, fit):
    observations = keyed([row for row in source.csv(LEDGER).values() if row['case'] == 'option_b'], 'mid')
    frozen = keyed(source.csv(PRED).values(), 'mid')
    require(list(observations) == list(frozen) and len(frozen) == 12, 'test panel')
    for arm in MODES:
        saved = fit['arms'][arm]
        coefficients = vectors[arm] | saved['constants']
        outputs = []
        for index, row in observations.items():
            exact(row, valid='yes', exclude='', selection='pinned')
            predict = prices(model, row, arm == 'anchored')
            value = predict(coefficients)
            outputs.append((predict, value))
            exact(frozen[index], problem='|'.join(row[field] for field in ('arch', 'M', 'N', 'K', 'batch')),
                  **{f'split_{arm}_pct': round(100 * math.expm1(value), 6)})
        trace = saved['trace_heldout']
        require(set(trace) == {'kappa_reuse', *TRIPLE, *SPLIT}, 'unexpected provenance')
        for name, entry in trace.items():
            source_name = 'ID triple:' if name in TRIPLE else 'split fit' if name in SPLIT else 'section-2 LOCO:option_b'
            require(entry['source'].startswith(source_name) and entry['value'] == coefficients[name], 'trace source')
            variant = coefficients | {name: 1.1 * entry['value'] + .01}
            close(entry['max_dlog_at_perturbation'], max(abs(predict(variant) - value) for predict, value in outputs), name)
    print('24 frozen forecasts and 14 declared coefficient traces agree', source.rev[:11])


def routing(source, fit, vectors, observations):
    with reader(source, MODULES, FILES) as (peer, root):
        pending = [(mode, held) for mode in MODES for held in [None, *sorted({case[2] for case in observations[mode].values()})]]
        original = peer.fit_split
        counts = []

        def intercept(train, base, method):
            mode, held = pending.pop(0)
            selected = {key: case for key, case in observations[mode].items() if case[2] != held}
            require(method == 'E0' and base == vectors[mode] and list(selected) == [(item['cid'], item['arm']) for item in train],
                    'training mask')
            actual = fit['arms'][mode]['constants']
            values = [actual[field] for field in SPLIT]
            expected, derivatives, _ = zip(*selected.values(), strict=True)

            def check(residuals, start, *, bounds, loss, f_scale, max_nfev):
                require(loss == 'soft_l1' and f_scale == 1 and max_nfev == 400 and len(start) == 3 and
                        bounds == ([0., 0., 0.], list(UPPER)), 'residual settings')
                computed = residuals(values)
                require(np.allclose(computed, expected, atol=1e-12, rtol=1e-12), 'residuals')
                result = objective(computed, np.array(derivatives))
                result.x = values
                return result

            with patch.object(optimize, 'least_squares', side_effect=check) as calls:
                result = original(train, base, method)
            require(calls.call_count == 2, 'two declared starts')
            counts.append(len(selected))
            return result

        options = SimpleNamespace(raw=str(RAW), cells=str(root / CELLS), score=str(root / SCORE), out=str(root / 'copy.json'))
        with patch.object(peer, 'git_head', return_value=fit['code_commit']), patch.object(peer, 'fit_split',
                          side_effect=intercept), redirect_stdout(StringIO()):
            require(peer.cmd_fit(options) == 0, 'intercepted routing')
        require(not pending and counts == [15, 12, 12, 12, 12, 12] * 2, 'LOWO coverage')
        print('intercepted full/held-weight designs', len(counts), 'residuals per start', sum(counts),
              'full vectors only; not a reproduction of unreported fold vectors')


def audit(snapshot, inspect):
    original, source, plan, probes, fit, rows = freeze_at(snapshot)
    with load(original) as model:
        vectors = fold_vectors(original, model)
        cases = {arm: evidence(model, plan, probes, rows, arm, vectors[arm], fit['arms'][arm]) for arm in MODES}
        forecast(source, model, vectors, fit)
    if inspect:
        routing(source, fit, vectors, cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--routing', action='store_true')
    args = parser.parse_args()
    audit(Snapshot(args.mag), args.routing)

#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_purged.py [--check] [--refit]

Paired LOCO on the exact acquisition intersection. Replay needs only Git and
Python; --refit also needs NumPy and SciPy for the peer's pinned calibration.
"""

import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_graph_audit import text
from codex_graph_compare import EVALUATION, load_peer, matches
from codex_graph_eval_audit import identities, price
from codex_graph_evidence import OUT, check, publish, table
from codex_graph_model import context, fit_fold, menus, metrics, propose, trace, widths


CALIBRATION = OUT / 'paired-coefficients.json'


def fit_peer(directory, train, ledger):
    path = Path(directory) / 'tools/graph_core_eval.py'
    path.write_text(text(EVALUATION, 'tools/graph_core_eval.py'))
    import graph_core_eval

    training = Path(directory) / 'train.csv'
    training.write_text(table([ledger[row.key] for row in train]))
    prepared = graph_core_eval.prepare(training)
    check(len(prepared) == len(train) and all(item.ok and item.base_us is None for item in prepared),
          'training changed or contains measured anchors')
    constants, active, result = graph_core_eval.fit(prepared)
    check(result.success, 'calibration did not converge')
    return dict(constants=constants, active=active)


def panels():
    """Frozen input-width/workspace comparison; check destinations and grids separately."""
    local, ledger = [], {}
    for panel, row, peer in matches(EVALUATION):
        if 'diagnostic' in panel:
            continue
        local.append(row)
        ledger[row.key] = dict(peer, base_us='', meas_pct=row.delta_pct, noise_pct=row.noise_pct)
    check(len(local) == len(ledger) == 310, 'common acquisition set changed')
    return local, ledger


def stream_regimes(core, ingest):
    for panel, row, peer in matches(EVALUATION):
        if row.case != 'stream':
            continue
        cell = ingest.row_cell(peer)
        regime = core.regime(cell)
        structure = core.streamk_structure(cell)
        left, right, dest = widths(row.regime.dtype)
        common = (left, right) == (regime['bpe'],) * 2 and row.regime.ws_bytes == structure['ws_bpe']
        check(common == ('diagnostic' not in panel), 'input-width comparison drift')
        yield dict(key=row.key, mid=peer['mid'], a=left, b=right, d=dest, workspace=row.regime.ws_bytes,
                   grid=row.regime.grid, peer_ab=regime['bpe'], peer_d=regime['bpe_d'],
                   peer_workspace=structure['ws_bpe'], peer_grid=structure['sk_grid'],
                   output_affects_clock=regime['t_est_us'] != core.regime(dict(cell, bpe_d=dest))['t_est_us'],
                   input_matched=common, exact=common and dest == regime['bpe_d']
                   and row.regime.grid == structure['sk_grid'], source=row.source)


def split(local, ledger, case):
    held = [row for row in local if row.case == case]
    problems = {row.regime.problem for row in held}
    train = [row for row in local if row.case != case and row.regime.problem not in problems]
    sources = {key for row in train for key in identities(ledger[row.key])['source']}
    check(all(not sources.intersection(identities(ledger[row.key])['source']) for row in held), 'raw leak')
    digest = hashlib.sha256(table([ledger[row.key] for row in train]).encode()).hexdigest()
    return train, held, digest


def decisions(local, case, label, predict):
    frames = defaultdict(dict)
    for row in local:
        frames[row.study, row.cell][row.edit] = row
    for (study, cell), frame in sorted(frames.items()):
        for family, requirement, actions in menus(frame):
            if family != case and not (case == 'removal' and 'clamp' in actions):
                continue
            base = 'keep' if 'keep' in actions else 'clamp'
            regimes = {frame[action].regime for action in actions - {'keep'}}
            check(len(regimes) == 1, 'unaligned menu')
            regime = regimes.pop()
            available = [action for action, _ in propose(regime, requirement, actions)]
            check(set(available) == actions, 'unsupported candidate')
            forecast = {action: 0.0 if action == 'keep' else predict(frame[action]) for action in available}
            top = [arm for arm, value in forecast.items() if value <= min(forecast.values()) + 1e-9]
            observed = {arm: 0.0 if arm == 'keep' else frame[arm].delta_pct for arm in actions}
            best = min(observed.values())
            winner = sorted(arm for arm in actions if observed[arm] == best)
            available_gain = observed[base] - best
            chosen = top[0] if len(top) == 1 else None
            hit = chosen not in (None, base) and available_gain > 1 and observed[chosen] - best <= 1
            error = abs(forecast[chosen] - observed[chosen]) if chosen else None
            yield dict(fold=case, model=label, study=study, cell=cell, requirement=requirement,
                       context=context(regime, requirement, actions), top='|'.join(sorted(top)),
                       price_pct=min(forecast.values()), observed_pct=observed.get(chosen),
                       measured_best='|'.join(winner), best_pct=best, gain_pp=available_gain,
                       hit_1pp=hit and error <= 1, hit_floor=hit and error <= frame[chosen].noise_pct)


def evaluate(directory, refit):
    core, ingest = load_peer(directory, EVALUATION)
    local, ledger = panels()
    regimes = list(stream_regimes(core, ingest))
    exact = {record['key'] for record in regimes if record['exact']}
    selected = [row for row in local if row.key in exact]
    complete = {(row.study, row.cell) for row in selected}
    check(len(regimes) == 61 and len(selected) == len(exact) == 15 and len(complete) == 12, 'regime drift')
    check(all(row.key in exact for row in local if (row.study, row.cell) in complete), 'partial menu')
    fit = {'revision': EVALUATION, 'folds': {}} if refit else json.loads(CALIBRATION.read_text())
    check(fit['revision'] == EVALUATION, 'different fit revision')
    scores, choices, strict = [], [], []
    for case in sorted({row.case for row in local}):
        train, held, digest = split(local, ledger, case)
        scale, subset = fit_fold(local, held, 'case', case)
        if refit:
            fit['folds'][case] = dict(train_sha256=digest, **fit_peer(directory, train, ledger))
        frozen = fit['folds'][case]
        check(frozen['train_sha256'] == digest, 'calibration rows changed')
        constants = frozen['constants']

        def peer(row, params=constants):
            return 100 * math.expm1(price(core, ingest, ledger[row.key], params, False))

        models = [('zero', 0, lambda row: 0.0),
                  ('independent', len(subset), lambda row, alpha=scale: trace(row.regime, row.edit).delta(alpha)),
                  ('core', len(train), peer)]
        if case == 'stream':
            check('t_fixed_us' not in frozen['active'], 'stream leakage')
            cold = dict(constants, t_fixed_us=0.0)
            models.append(('core-cold', len(train), lambda row, params=cold: peer(row, params)))
        for label, count, predict in models:
            estimates = [predict(row) for row in held]
            scores.append(dict(fold=case, model=label, pool=len(train), train=count,
                               alpha=scale if label == 'independent' else None, **metrics(held, estimates)))
            if case == 'stream':
                compatible = [value for row, value in zip(held, estimates, strict=True) if row.key in exact]
                strict.append(dict(model=label, **metrics(selected, compatible)))
            if label != 'zero':
                choices.extend(decisions(local, case, label, predict))
                if case == 'stream':
                    subset_choices = [item for item in choices if item['model'] == label
                                      and (item['study'], item['cell']) in complete]
                    print(label, 'exact menus', len(subset_choices), 'opportunities',
                          sum(item['gain_pp'] > 1 for item in subset_choices), 'floor hits',
                          sum(item['hit_floor'] for item in subset_choices), '1 pp hits',
                          sum(item['hit_1pp'] for item in subset_choices))
    return fit, scores, choices, regimes, strict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--refit', action='store_true', help='fit on the purged training rows only')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        fit, scores, choices, regimes, strict = evaluate(directory, args.refit)
    publish(CALIBRATION, json.dumps(fit, sort_keys=True, indent=2, allow_nan=False) + '\n', args.check)
    publish(OUT / 'paired-folds.csv', table(scores), args.check)
    publish(OUT / 'paired-choices.csv', table(choices), args.check)
    publish(OUT / 'paired-regimes.csv', table(regimes), args.check)
    publish(OUT / 'paired-exact.csv', table(strict), args.check)
    print(len(scores), 'side-by-side scores;', len(choices), 'menu checks')


if __name__ == '__main__':
    main()

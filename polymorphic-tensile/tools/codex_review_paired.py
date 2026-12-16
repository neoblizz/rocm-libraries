#!/usr/bin/env python3
"""Usage: codex_review_paired.py 9caae0910ec (or 9e95e691a6b --exact). Replay saved forecasts; no fit."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from math import expm1, isfinite, log1p

from codex_review_corefolds import cell_of, load, prices
from codex_review_folds import bytes_per, contrast, indexed, metrics, predict, role, shape
from codex_review_graphrows import PREFIX, Snapshot, audit, exact, match
from codex_review_overlay import cited
from codex_review_queue import require


FIRST, CALIBRATED = 'a5dd3377f7b', 'a5287ab0774'
ALIAS = {edit: 'clamp' for edit in ('uso1', 'v1_su0', 'v1b_su0', 'v2_su0_incumbent', 'env_su0', 'uso_col_uso1')}
ALIAS.update(uso2_col='column', uso_col_col='column', env_map0='map0', uso_col_map0='map0', env_map1='map1',
             sk_sk3='sk3', sk_sk5_ws='hybrid_static', ws_QA='queue', ws_SA='steal', ws_SQ='steal_increment')


def aligned(snapshot, data, observed):
    by_source = {}
    for name, row in data.items():
        if row['scope'] != 'test' or 'null CI fails' in row['detail']:
            continue
        key = row['source'], row['edit']
        require(key not in by_source, ('ambiguous source', key))
        by_source[key] = name
    result = {}
    for record in snapshot.csv('graph/measurements.csv').values():
        edit = record['edit_id']
        arm = ALIAS.get(edit)
        if edit.startswith(('remap_strip_', 'remap_r2_')):
            arm = 'clamp' if edit.endswith('_off') else edit.rsplit('_', 1)[1]
        name = by_source.get((record['source'], arm))
        if not name or record['valid'] != 'yes':
            continue
        row = data[name]
        if edit.startswith(('env_', 'uso_col_')) and row['count'] != '1':
            continue
        require(name not in result, ('duplicate comparison', name))
        require(shape(row) == tuple(record[field] for field in ('arch', 'M', 'N', 'K', 'batch')), name)
        exact(row, mt='x'.join(record[key] for key in ('MT0', 'MT1', 'DU')),
              layout=record['transA'] + record['transB'], gsu=record['GSU_inc'] or 1)
        exact(record, base_edit='add_node(StreamK,WA=queue)' if row['reference'] == 'queue' else '')
        if row['study'] == 'ws':
            exact(record, solution='ws-cell' + row['cell'])
        elif row['study'] == 'graph_delta_ab':
            exact(record, solution='')
            exact(row, pin=-1)
        else:
            exact(record, solution=row['pin'])
        if row['case'] != 'stream':
            exact(row, stagger=record['SU'], shift=record['shift'], mapping=record['mapping'])
        require(abs(observed[name] - float(record['meas_pct'])) <= .00051, name)
        result[name] = record
    return result


def check_priors(local, data, observed, terms):
    initial = Snapshot(FIRST)
    paired = aligned(initial, data, observed)
    saved = indexed(local, 'paired-priors', 'key')
    require(saved.keys() == paired.keys(), 'prior coverage')
    with load(initial) as model:
        prior = model.load_constants(None)
        for name, record in paired.items():
            base, _, refused = model.apply_edit(cell_of(record, False), model.parse_edit(record['base_edit']))
            result = model.predict(base, model.parse_edit(record['edit']), prior)
            require('base_us' not in base and not refused and not result['refusals'], name)
            exact(saved[name], mid=record['mid'], context=role(data[name]))
            match(saved[name], independent_pct=predict(terms[name], .5), core_pct=result['delta_pct'],
                  observed_pct=observed[name], noise_pct=float(data[name]['noise_pct']))
    print(len(paired), 'source + reference + edit joins and unanchored prior pairs')
    return saved


def regimes(model, data, peer, saved, catalog):
    keep, mismatch, clock, grids = {}, set(), [], []
    require(saved.keys() == peer.keys(), 'first vs calibrated intersection')
    for name, record in peer.items():
        row = data[name]
        exact(saved[name], mid=record['mid'])
        base = cell_of(record, False)
        widths = bytes_per(row)
        regime = model.regime(base)
        stream = row['case'] == 'stream'
        if stream:
            edited = base
            for field in ('base_edit', 'edit'):
                edited, _, refused = model.apply_edit(edited, model.parse_edit(record[field]))
                require(not refused, name)
            structure = model.streamk_structure(edited)
            predicted = structure['sk_grid']
            workspace = structure['ws_bpe']
        else:
            workspace = 4
        excluded = widths[:2] != [regime['bpe']] * 2 or int(row['ws_bytes']) != workspace
        require(excluded == ('diagnostic' in saved[name]['panel']), name)
        affects_clock = model.regime(dict(base, bpe_d=widths[-1]))['t_est_us'] != regime['t_est_us']
        if stream and catalog is not None:
            complete = not excluded and regime['bpe_d'] == widths[-1] and int(row['grid']) == predicted
            exact(catalog.pop(name), mid=record['mid'], source=row['source'], workspace=row['ws_bytes'],
                  grid=row['grid'], peer_ab=regime['bpe'], peer_d=regime['bpe_d'], peer_workspace=workspace,
                  peer_grid=predicted, output_affects_clock=affects_clock, input_matched=not excluded,
                  exact=complete, **dict(zip(('a', 'b', 'd'), widths, strict=True)))
        if excluded:
            continue
        keep[name] = record
        if widths[-1] != regime['bpe_d']:
            mismatch.add(name)
            if affects_clock:
                clock.append(name)
        if stream and int(row['grid']) != predicted:
            grids.append((name, row['grid'], predicted))
            mismatch.add(name)
    require(not catalog, 'unmatched regime rows')
    print(len(keep), 'input matched;', len(mismatch), 'D or grid mismatches;', len(clock), 'clock differences')
    print('grid disagreements:', grids)
    return keep, mismatch


def training_digest(train, data, peer):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=peer[train[0]], lineterminator='\n')
    writer.writeheader()
    for name in train:
        writer.writerow(dict(peer[name], base_us='', meas_pct=float(data[name]['delta_pct']),
                             noise_pct=float(data[name]['noise_pct'])))
    return hashlib.sha256(buffer.getvalue().encode()).hexdigest()


def menus(data, pool, held):
    frames = defaultdict(dict)
    for name in pool:
        row = data[name]
        frames[row['study'], row['cell']][row['edit']] = name
    for (study, cell), frame in frames.items():
        actions = set(frame)
        for requirement, candidates in [('column', {'column', 'map0'}), ('row', {'map1'}),
                                        ('both', {'panel', 'pitch', 'strip'}),
                                        ('increment', {'steal_increment'}),
                                        ('optional', {'sk3', 'hybrid_static', 'queue', 'steal'})]:
            arms = actions & candidates
            if not arms:
                continue
            fallback = 'keep' if requirement in ('optional', 'increment') else 'clamp'
            if fallback == 'clamp':
                arms.add(fallback)
            if not any(frame[arm] in held for arm in arms):
                continue
            require(len({(shape(data[frame[arm]]), data[frame[arm]]['pin']) for arm in arms}) == 1, cell)
            yield '/'.join((study, cell, requirement)), frame, arms, fallback


def decisions(fold, label, records, data, observed, eligible, pool, held, estimates, mismatch):
    outcomes = Counter()
    for suffix, frame, arms, fallback in menus(data, pool, held):
        name = '/'.join((fold, label, suffix))
        saved = records.pop(name)
        require(not eligible.intersection(frame[arm] for arm in arms), ('trained menu', name))
        scores = {arm: estimates[frame[arm]] for arm in arms}
        truth = {arm: observed[frame[arm]] for arm in arms}
        if fallback == 'keep':
            scores[fallback] = truth[fallback] = 0.
        top, best = min(scores.values()), min(truth.values())
        winners = sorted(arm for arm, price in scores.items() if price - top <= 1e-9)
        measured = sorted(arm for arm in truth if truth[arm] == best)
        picked = winners[0] if len(winners) == 1 else None
        gain = truth[fallback] - best
        close = bool(picked and picked != fallback and gain > 1 and truth[picked] - best <= 1)
        error = abs(truth[picked] - top) if picked else None
        hit = close and error <= float(data[frame[picked]]['noise_pct'])
        exact(saved, top='|'.join(winners), measured_best='|'.join(measured), hit_floor=hit, hit_1pp=close and error <= 1)
        match(saved, observed_pct=truth.get(picked), price_pct=top, best_pct=best, gain_pp=gain)
        strict = not mismatch.intersection(frame[arm] for arm in arms)
        outcomes.update(dict(menus=1, opportunities=gain > 1, tied=not picked, hits=hit,
                             exact_menus=strict, exact_opportunities=strict and gain > 1, exact_hits=strict and hit))
    print(fold, label, dict(outcomes))


def evaluate(local, data, observed, terms, saved, corrected):
    snapshot = Snapshot(CALIBRATED)
    config = json.loads(local.text(PREFIX + 'paired-coefficients.json'))
    require(config['revision'] == snapshot.rev, 'different calibration revision')
    cards = indexed(local, 'paired-folds', 'fold model')
    choices = indexed(local, 'paired-choices', 'fold model study cell requirement')
    catalog = indexed(local, 'paired-regimes', 'key') if corrected else None
    revised = indexed(local, 'paired-exact', 'model') if corrected else None
    with load(snapshot) as model:
        pool, mismatch = regimes(model, data, aligned(snapshot, data, observed), saved, catalog)
        cost = {name: prices(model, record, False) for name, record in pool.items()}
        require({data[name]['case'] for name in pool} == set(config['folds']), 'families')
        for fold, fit in config['folds'].items():
            held = [name for name in pool if data[name]['case'] == fold]
            excluded = {shape(data[name]) for name in held}
            train = [name for name in pool if shape(data[name]) not in excluded]
            raw = {entry for name in train for entry in cited(pool[name]['source'])}
            require(not any(raw.intersection(cited(pool[name]['source'])) for name in held), 'raw data leakage')
            require(training_digest(train, data, pool) == fit['train_sha256'], (fold, 'training inputs'))
            subset = [name for name in train if data[name]['study'] == 'r2' and data[name]['edit'] == 'clamp']
            norm = sum(terms[name][0] ** 2 for name in subset)
            cross = sum(terms[name][0] * (log1p(observed[name] / 100) - sum(terms[name][1:])) for name in subset)
            scale = max(0, min(1, cross / norm)) if norm else .5
            params = fit['constants']
            variants = {'zero': (0, lambda name: 0.),
                        'core': (len(train), lambda name: 100 * expm1(cost[name](params))),
                        'independent': (len(subset), lambda name: predict(terms[name], scale))}
            if fold == 'stream':
                require(params['t_fixed_us'] == 5.5 and 't_fixed_us' not in fit['active'], 'fixed time changed')
                cold = dict(params, t_fixed_us=0.)
                variants['core-cold'] = (len(train), lambda name: 100 * expm1(cost[name](cold)))
            for label, (count, price) in variants.items():
                estimates = {name: price(name) for name in pool if name not in train}
                require(all(isfinite(value) for value in estimates.values()), label)
                stats = metrics(held, data, observed, [estimates[name] for name in held])
                match(cards.pop(fold + '/' + label), pool=len(train), train=count,
                      alpha=scale if label == 'independent' else None, **stats)
                if fold == 'stream':
                    strict = [name for name in held if name not in mismatch]
                    summary = metrics(strict, data, observed, [estimates[name] for name in strict])
                    if corrected:
                        match(revised.pop(label), **summary)
                        retained_frames = {(data[name]['study'], data[name]['cell']) for name in strict}
                        require(not any((data[name]['study'], data[name]['cell']) in retained_frames
                                        for name in mismatch), 'partial stream frame')
                    print(label, 'matched A/B/D, workspace, grid', {key: summary[key] for key in
                          ('n', 'groups', 'rho', 'med_abs_log', 'within_noise')})
                if label != 'zero':
                    decisions(fold, label, choices, data, observed, set(train), pool, set(held), estimates, mismatch)
    require(not cards and not choices and not revised, ('coverage', len(cards), len(choices)))
    return bool(mismatch) and not corrected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--exact', action='store_true', help='require corrected regime and exact subset tables')
    args = parser.parse_args()
    local = Snapshot(args.revision)
    data = indexed(local, 'measurements', 'study cell edit')
    observed = audit(local)
    terms = {key: contrast(row) for key, row in data.items() if row['scope'] == 'test'}
    saved = check_priors(local, data, observed, terms)
    return evaluate(local, data, observed, terms, saved, args.exact)


if __name__ == '__main__':
    raise SystemExit(main())

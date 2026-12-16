#!/usr/bin/env python3
"""Usage: codex_review_tierrecovery.py MAG_REV SERVICE_REV [--detail] [--published] — split vs USO, no fit."""

import argparse
from collections import defaultdict
import math
from pathlib import Path
from statistics import geometric_mean, median

from codex_review_archive2 import OUT, keyed
from codex_review_common2 import HASH, ROSTER
from codex_review_corefolds import cell_of, load, prices
from codex_review_corev3 import strict_json
from codex_review_disjoint import HISTORY
from codex_review_graphrows import Snapshot, exact
from codex_review_mag import digest, pair
from codex_review_mag_id import binding, close
from codex_review_queue import require
from codex_review_tier3 import ARMS, CODE, price, problem
from codex_review_tierfit import FIT, LEDGER, MODES, PRED, SPLIT, freeze_at
from codex_review_tierraw import RAW, RELEASE, probes_checked, timings
from codex_review_tierscore import FOLDS, by_problem, check_ledger, errors, fold_vectors, ledger, published_paths


PENALTIES = {'SPLIT_OVERHEAD', 'REDUCTION_TRAFFIC', 'EXTRA_LAUNCH'}


def lower(terms):
    require(PENALTIES <= terms.keys() and all(terms[name] >= 0 for name in PENALTIES), 'signed penalty')
    return math.fsum(value for name, value in terms.items() if name not in PENALTIES)


def ratios(terms, control):
    require(all(control[name] == 0 for name in PENALTIES), 'split trigger')
    baseline = math.fsum(control.values())
    bound = math.exp(lower(terms) - baseline)
    point = math.exp(math.fsum(terms.values()) - baseline)
    require(0 < bound <= point + 1e-12, 'bound violation')
    return bound, point


def inspect(label, results, detail):
    impossible, grouped = [], defaultdict(list)
    for name, group, bound, predicted, measured, trials, null in results:
        ceiling = max(trials) * (1 + null)
        fails = bound > ceiling
        if fails:
            impossible.append(name)
        if detail or (fails and label in ('mean', 'S1', 'anchored/canonical')):
            print(label, name, 'lower/point/measured/max-trial/null/expanded',
                  *(round(value, 7) for value in (bound, predicted, measured, max(trials), null, ceiling)),
                  'miss' if fails else '')
        grouped[group].append((100 * (predicted - 1), 100 * (measured - 1)))
    pairs = [item for group in grouped.values() for item in group]
    stats = errors(pairs)
    parts = [errors(group) for group in grouped.values()]
    scores = [stats[key] for key in ('med_abs_log', 'zero')]
    scores += [median(part[key] for part in parts) for key in ('med_abs_log', 'zero')]
    print(label, 'n, impossible, signs, predicted/actual gains', len(results), len(impossible),
          sum(predicted * measured > 0 for predicted, measured in pairs),
          sum(predicted < 0 for predicted, _ in pairs), sum(measured < 0 for _, measured in pairs),
          'error/zero rows, problems', *(round(value, 7) for value in scores))


def design(model, source, plan, probes, vector, complete, detail):
    for label, statistic in [('mean', 'mean_us'), ('S1', 'us')]:
        rows, times = ledger(plan, complete, statistic, False)
        check_ledger(plan, rows, keyed(source.csv(published_paths(label)[0]).values(), 'cell_id', 'arm'))
        results = []
        for key, clock in times.items():
            control = rows[key, 'uso1']
            if not control['retained']:
                continue
            cell = problem(plan[key], probes[key])
            anchor = control['t_base_us']
            trigger = price(model, cell, 1, vector, anchor)[0]['E0']
            null = max(abs(after / before - 1) for before, after in zip(clock['nA'], clock['nB'], strict=True))
            for arm, split in ARMS.items():
                if split == 1:
                    continue
                estimate = price(model, cell, split, vector, anchor)[0]
                bound, point = ratios(estimate['E0'], trigger)
                close(bound, ratios(estimate['E1'], trigger)[0], 'tier-independent lower bound')
                matched = [after / before for before, after in zip(clock['uso1'], clock[arm], strict=True)]
                require(len(matched) == 4 and rows[key, arm]['t_base_us'] == anchor, 'repeat frame')
                results.append((key + '/' + arm, key, bound, point, median(matched), matched, null))
        require(len(results) == (15 if label == 'mean' else 18), 'retention')
        inspect(label, results, detail)


def costs(model, row, vector, anchored):
    cell = cell_of(row, anchored)
    (original, state), (edited, target) = pair(model, cell, row['base_edit'], row['edit'])
    anchor = cell.get('base_us')
    start = model.log_cost(original, vector, anchor, st=state)[0]
    end = model.log_cost(edited, vector, anchor, st=target)[0]
    terms = {key: value - start[key] for key, value in end.items()}
    close(math.fsum(terms.values()), prices(model, row, anchored)(vector), 'anchored price')
    return terms


def check_set(snapshot, model, plan, probes, complete, vectors):
    panels = strict_json(snapshot, 'graph-mag-split-recovery-bound')['split_set']
    require(set(panels) == set(MODES), 'split panel modes')
    rows, times = ledger(plan, complete, 'mean_us', False)
    for mode, panel in panels.items():
        expected = {}
        misses = set()
        for key, clock in times.items():
            control = rows[key, 'uso1']
            if not control['retained']:
                continue
            cell = problem(plan[key], probes[key])
            anchor = control['t_base_us'] if mode == 'anchored' else None
            trigger = price(model, cell, 1, vectors[mode], anchor)[0]['E0']
            for arm, split in ARMS.items():
                if split == 1:
                    continue
                terms = price(model, cell, split, vectors[mode], anchor)[0]['E0']
                bound, _ = ratios(terms, trigger)
                floor = rows[key, arm]['floor_pct']
                repeats = list(zip(clock[arm], clock['uso1'], strict=True))
                require(len(repeats) == 4, 'incomplete matched times')
                largest = max(round(after, 4) / round(before, 4) for after, before in repeats)
                unreachable = bound > largest * (1 + floor / 100)
                require(unreachable == (bound > max(after / before for after, before in repeats) * (1 + floor / 100)),
                        'classification depends on rounding')
                if unreachable:
                    misses.add((key, arm))
                expected[key, arm] = dict(cell_id=key, arm=arm, bound_pct=100 * (bound - 1), floor_pct=floor,
                                          max_rep_vs_clamp_pct=100 * (largest - 1), unreachable=unreachable)
        require(len(expected) == 15 and misses == {('sp-f16-1792x128x12800', arm) for arm in ('s2', 's4', 's8')}
                and panel['unreachable'] == len(misses), 'primary coverage')
        close(keyed(panel['cells'], 'cell_id', 'arm'), expected, mode)
        print('primary', mode, 'unreachable', len(misses), '/', len(expected))


def check_report(snapshot, source, expected):
    report = strict_json(snapshot, 'graph-mag-split-recovery-bound')
    extended = 'def split_set_bound(' in snapshot.text(CODE)
    require(('split_set' in report) == extended, 'primary-set coverage')
    require(report['label'].startswith('post hoc') and set(report['arms']) == set(MODES) and
            report['split_constants'] == binding(source, FIT) and report['section2_folds'] == binding(source, FOLDS),
            'recovery header')
    for mode, table in report['arms'].items():
        saved = keyed(table['rows'], 'compensation_mid')
        close(saved, expected[mode], mode)
        missed = {row['compensation_mid'] for row in saved.values() if row['unreachable']}
        require(table['unreachable'] == len(missed) == 6 and
                missed == {mid for (mid,), row in saved.items() if row['edit_id'] in ('optb_b4', 'optb_b4c')}, mode)
        summary = {}
        for name in ('split_5_6', 'section2', 'bound_penalties_0'):
            pairs = [(row[name], row['measured_vs_clamp_pct']) for row in saved.values()]
            require(all(abs(row['measured_vs_clamp_pct']) > row['floor_pct'] for row in saved.values()), 'resolution')
            summary[name] = errors(pairs) | dict(sign_agree=sum(pred * obs > 0 for pred, obs in pairs), sign_n=len(pairs))
            if extended:
                groups = defaultdict(list)
                for row in saved.values():
                    groups[row['problem']].append((row[name], row['measured_vs_clamp_pct']))
                require(len(groups) == 2, 'historical voting units')
                summary[name]['per_problem'] = by_problem({key: errors(values) for key, values in groups.items()}, '')
            print('published', mode, name, round(summary[name]['med_abs_log'], 7), 'rho',
                  round(summary[name]['spearman'], 7), 'signs', summary[name]['sign_agree'])
        close(table['summary'], summary, mode)


def historical(model, source, service, vectors, detail, published=None):
    base = Snapshot(HISTORY)
    require(digest(service, ROSTER) == HASH, 'service roster')
    roster = keyed(service.csv(ROSTER).values(), 'mid')
    observed = keyed(source.csv(LEDGER).values(), 'mid')
    predictions = keyed(source.csv(PRED).values(), 'mid')
    joins = keyed(service.csv(OUT + 'recovery.csv').values(), 'compensation_mid')
    require(joins.keys() == predictions.keys() and len(joins) == 12, 'split coverage')
    results = defaultdict(list)
    previous = fold_vectors(source, model)
    expected = defaultdict(dict)
    for index, item in joins.items():
        mid, = index
        first = item['trigger_mid'],
        original, split = observed[first], observed[index]
        exact(original, edit_id='optb_run_uso1', solution=10613, selection='pinned', case='su_removal')
        exact(split, edit_id=item['action'], selection='pinned', case='option_b', solution=10613, n=2, valid='yes')
        require(cell_of(original, True) == cell_of(split, True) and split['base_edit'] == original['base_edit'] == '' and
                roster[first]['evidence'] == roster[index]['evidence'] == item['source'], 'mismatched clamp')
        canonical = (100 + float(split['meas_pct'])) / (100 + float(original['meas_pct']))
        column = item['action'].removeprefix('optb_') + '_mean_pct'
        repeats = list(base.lines(item['source']))
        require(len(repeats) == len({rep['rep'] for rep in repeats}) == 2, 'historical repeats')
        for rep in repeats:
            exact(rep, whole=1, strict=1, solution_index=729, shape=split['shape'], tokens=split['N'])
        for row, field in [(original, 'uso1_mean_pct'), (split, column)]:
            close(float(row['meas_pct']), round(median(float(rep[field]) for rep in repeats), 3), 'on contrast')
            close(float(row['base_us']), median(float(rep['base_mean_us']) for rep in repeats), 'anchor')
        null = max(abs(float(rep['null_pct'])) for rep in repeats) / 100
        trials = [(100 + float(rep[column])) / (100 + float(rep['uso1_mean_pct'])) for rep in repeats]
        exact(item, canonical_pct=round(100 * (canonical - 1), 3), problem=predictions[index]['problem'])
        close(float(item['within_repeat_pct']), 100 * (geometric_mean(trials) - 1), 'matched recovery', 5.1e-9)
        for mode in MODES:
            terms = costs(model, split, vectors[mode], mode == 'anchored')
            control = costs(model, original, vectors[mode], mode == 'anchored')
            close(float(predictions[index][f'split_{mode}_pct']), 100 * math.expm1(math.fsum(terms.values())),
                  'historical split price', 5.001e-7)
            bound, point = ratios(terms, control)
            if published:
                prior = previous[mode]
                prior_bound, prior_point = ratios(costs(model, split, prior, mode == 'anchored'),
                                                  costs(model, original, prior, mode == 'anchored'))
                close(bound, prior_bound, mid)
                floor = round(max(float(row['noise_pct']) for row in (split, original)), 3)
                observation = float(item['canonical_pct'])
                limit = 100 * (bound - 1)
                expected[mode][index] = dict(trigger_mid=first[0], compensation_mid=mid, edit_id=item['action'],
                                             edit=split['edit'], problem=item['problem'], measured_vs_clamp_pct=observation,
                                             floor_pct=floor, split_5_6=100 * (point - 1), section2=100 * (prior_point - 1),
                                             bound_penalties_0=limit, unreachable=limit > observation + floor)
            for label, measured in [('canonical', 1 + float(item['canonical_pct']) / 100),
                                    ('paired', geometric_mean(trials))]:
                results[mode, label].append((mid, item['problem'], bound, point, measured, trials, null))
    for (mode, label), data in results.items():
        inspect(f'{mode}/{label}', data, detail)
    if published:
        check_report(published, source, expected)


def audit(snapshot, service, raw, release, detail, published=False):
    original, source, plan, probes, fit, _ = freeze_at(snapshot)
    _, devices = probes_checked(original, plan, probes, raw, release)
    complete = timings(original, plan, probes, raw, devices, s2=True)
    with load(original) as model:
        vectors = fold_vectors(original, model)
        for mode in MODES:
            terms = fit['arms'][mode]['constants']
            require(tuple(terms) == SPLIT and min(terms.values()) >= 0, 'penalty domain')
            vectors[mode].update(terms)
        design(model, source, plan, probes, vectors['anchored'], complete, detail)
        historical(model, source, service, vectors, detail, snapshot if published else None)
        if published and 'def split_set_bound(' in snapshot.text(CODE):
            check_set(snapshot, model, plan, probes, complete, vectors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('service')
    parser.add_argument('--detail', action='store_true')
    parser.add_argument('--published', action='store_true')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--release', type=Path, default=RELEASE)
    args = parser.parse_args()
    audit(Snapshot(args.mag), Snapshot(args.service), args.raw, args.release, args.detail, args.published)

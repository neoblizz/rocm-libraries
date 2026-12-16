#!/usr/bin/env python3
"""Usage: codex_review_tierscore.py TRUSTED_MAG_REV [--published] [--detail] [--raw DIR] [--release DIR] — CPU only."""

import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import csv
from io import StringIO
import json
import math
from pathlib import Path
from statistics import mean, median, stdev
from types import SimpleNamespace

from codex_review_archive2 import keyed, rho
from codex_review_corefolds import load
from codex_review_graphrows import Snapshot, exact
from codex_review_mag import digest
from codex_review_mag_guard import reader
from codex_review_mag_id import binding, close
from codex_review_pub3 import before, introduced
from codex_review_queue import require
from codex_review_tier3 import ARMS, FIT, FREEZE, LIMIT, PLAN, PRIOR, PROBE, archive, constants, price, problem, workspace
from codex_review_tierraw import RAW, REFUSED, RELEASE, PROVENANCE, probes_checked, timings


MANIFEST = 'data/graph_mag_split_raw_manifest.txt'
LOCK = '5293b8ecda9c305585fa392c7b9df0218a5b1e3eac94b4662196edde1de843b9'
SOURCES = (PLAN, PROBE, FREEZE, FIT, PRIOR, MANIFEST)
SETS = ('phase1_calibrated', 'id_triple')
FOLDS = 'graph/eval/graph-mag-predictions.json'
FOLD_LOCK = 'd6050caf81912a9b15d9c675c9fa69efe5e7a516549b287a2db9542fa2a87a7c'
CELLS = 'data/graph_mag_split_cells_gfx1201.csv'
SCORE = 'graph/eval/graph-mag-split-score.json'
PANELS = {'mean': '', 'S1': 'median', 'S2': 's2', 'L': 'log'}


def published_paths(label):
    suffix = PANELS[label]
    if not suffix:
        return CELLS, SCORE
    return CELLS.replace('_gfx', f'_{suffix}_gfx'), SCORE.replace('.json', f'-{suffix}.json')


def publication(snapshot):
    source = introduced(snapshot, CELLS)
    before(introduced(snapshot, FREEZE), introduced(snapshot, MANIFEST))
    before(introduced(snapshot, MANIFEST), source)
    for label in PANELS:
        cells, scores = published_paths(label)
        for path in (cells, cells + '.json', scores):
            require(introduced(snapshot, path).rev == source.rev, ('publication', path))
    return source


def fold_vectors(freeze, model):
    require(digest(freeze, FOLDS) == FOLD_LOCK, 'LOCO vector drift')
    document = json.loads(freeze.text(FOLDS))
    fold, = [item for item in document['folds'] if item['fold'] == 'LOCO:option_b']
    vectors = {}
    for mode, entry in fold['arms'].items():
        require(entry['n_fit'] == 785 and set(entry['constants']) == set(entry['fitted']) | document['triple'].keys(), mode)
        require(not {'split_wg_cost', 'launch_us', 'reduce_eff'} & entry['constants'].keys(), 'prior split defaults')
        vectors[mode] = model.load_constants(None) | entry['constants']
    return vectors


def reduce_calls(frames, statistic):
    by_arm = defaultdict(list)
    for frame in frames:
        slots = defaultdict(list)
        for call in frame:
            slots[call['arm']].append(call[statistic])
        for arm, values in slots.items():
            require(len(values) == (1 if arm in ('nA', 'nB') else 2), 'unpaired slots')
            by_arm[arm].append(math.sqrt(math.prod(values)) if len(values) == 2 else values[0])
    return by_arm


def deltas(values, control):
    return [100 * (cost / reference - 1) for cost, reference in zip(values, control, strict=True)]


def ledger(plan, complete, statistic, s2, convention='pct'):
    rows, times = {}, {}
    for key, row in plan.items():
        if key == REFUSED and not s2:
            continue
        frames = complete[key]
        indices = [0, 1, 3] if key == REFUSED else list(range(4))
        require(len(frames) == len(indices), 'wrong repeats')
        clock = times[key] = reduce_calls(frames, statistic)
        null = median(map(abs, deltas(clock['nB'], clock['nA'])))
        require(convention in ('log', 'pct'), 'convention')
        base_cv = max(slot['cv'] for frame in frames for slot in frame if slot['arm'] == 'base')
        null_cv = max(slot['cv'] for frame in frames for slot in frame if slot['arm'] in ('nA', 'nB'))
        for arm, split in ARMS.items():
            changes = deltas(clock[arm], clock['base'])
            if convention == 'log':
                costs = [math.log1p(change / 100) for change in changes]
                center = median(costs)
                delta = 100 * math.expm1(center)
                scatter = 100 * median(abs(value - center) for value in costs)
            else:
                delta = median(changes)
                scatter = median(abs(value - delta) for value in changes)
            cvs = [slot['cv'] for frame in frames for slot in frame if slot['arm'] == arm]
            record = {field: row[field] for field in ('cell_id', 'M', 'N', 'K', 'l2_onset_g')}
            record.update(arm=arm, G=split, retained=int(null <= 3), delta_pct=round(delta, 4),
                          floor_pct=round(max(null, scatter), 4), null_med_pct=round(null, 4),
                          mad_pct=round(scatter, 4), base_max_cv=round(base_cv, 4), null_max_cv=round(null_cv, 4),
                          reps_used=' '.join(map(str, indices)), t_base_med_us=round(median(clock['base']), 4),
                          t_base_us=round(mean(clock['base']), 4), t_arm_us=round(mean(clock[arm]), 4),
                          max_cv=round(max(cvs), 4), noisy_slots=sum(value > .2 for value in cvs), prov=PROVENANCE)
            record.update({f'd_rep{index}': round(value, 4) for index, value in zip(indices, changes, strict=True)})
            record.update({f't_rep{index}': round(value, 4) for index, value in zip(indices, clock[arm], strict=True)})
            if key == REFUSED:
                record['t_rep2'] = record['d_rep2'] = ''
            rows[key, arm] = record
    return rows, times


def check_ledger(plan, rows, received):
    expected = {(key, arm) for key in plan for arm in ARMS}
    require(received.keys() == expected, 'incomplete frame')
    for index, saved in received.items():
        key, arm = index
        if index not in rows:
            require(key == REFUSED and saved['why'] and not any(saved[field] for field in
                    ('G', 'delta_pct', 'floor_pct', 'd_rep0', 'd_rep1', 'd_rep2', 'd_rep3', 't_base_us', 't_arm_us')),
                    'partial problem credited')
            exact(saved, retained=0, **{field: plan[key][field] for field in ('M', 'N', 'K', 'l2_onset_g')})
            continue
        actual = rows[index]
        exact(saved, **actual)
        require(bool(saved['why']) == (actual['retained'] == 0 or key == REFUSED), ('reason', index))
        if key == REFUSED:
            require('S2:' in saved['why'], 'sensitivity not marked')


def errors(pairs):
    forecasts, observations = zip(*pairs, strict=True)
    require(all(-100 < value < math.inf for value in (*forecasts, *observations)), 'invalid price')
    residuals = [math.log1p(predicted / 100) - math.log1p(observed / 100) for predicted, observed in pairs]
    return dict(n=len(pairs), med_abs_log=median(map(abs, residuals)),
                zero=median(abs(math.log1p(value / 100)) for value in observations),
                spearman=rho(forecasts, observations) if len(pairs) >= 5 else None, median_signed_log=median(residuals))


def contrasts(rows, times):
    results = {}
    hits = {name: Counter() for name in ('H-tier', 'H-g8')}
    for key, clock in times.items():
        if not rows[key, 'uso1']['retained']:
            continue
        sequence = list(ARMS)
        increment, matched = {}, {}
        for left, right in zip(sequence[:-1], sequence[1:], strict=True):
            split = ARMS[right]
            first, second = (rows[key, name]['t_arm_us'] for name in (left, right))
            increment[str(split)] = round(second - first, 3)
            matched[split] = median(math.log(round(after, 4) / round(before, 4))
                                    for before, after in zip(clock[left], clock[right], strict=True))
        peak, runner, _ = sorted(matched, key=matched.get, reverse=True)
        reference = rows[key, 'uso1']
        onset, threshold = int(reference['l2_onset_g']), math.log1p(reference['null_med_pct'] / 100)
        resolved = matched[peak] - matched[runner] > threshold
        tier = peak == onset if resolved else None
        if not onset:
            tier = matched[peak] <= math.log(1.1)
        tests = {'H-tier': tier, 'H-g8': peak == 8 if resolved else None}
        for name, success in tests.items():
            hits[name][{True: 'hit', False: 'miss', None: 'tie'}[success]] += 1
        results[key] = dict(log_gap={str(split): round(gap, 5) for split, gap in matched.items()},
                            us_increment=increment, largest_at_G=peak, l2_onset_g=onset, second_G=runner,
                            tie_allowance=round(threshold, 5), resolved=resolved, reps=reference['reps_used'].split(), **tests)
    lower, upper = (results[f'sp-f16-4608x128x{depth}'] for depth in (9216, 18432))
    point = str(lower['largest_at_G'])
    ratio = upper['us_increment'][point] / lower['us_increment'][point]
    comparison = dict(G=int(point), resolved_K9216=lower['resolved'], us_ratio_K18432_over_K9216=round(ratio, 4))
    pair = {key: results.get(key, {}).get('largest_at_G') for key in times if key.startswith('sp-f16-6144x')}
    return dict(cliff=results, cliff_score={name: dict(values) for name, values in hits.items()},
                n_pair=pair, k_pair=comparison)


def reprice(model, settings, plan, probes, rows):
    data = {}
    for index, row in rows.items():
        if not row['retained']:
            continue
        key, arm = index
        prices = {}
        for label, coefficients in settings.items():
            for kind, anchor in [('structure', None), ('anchored', row['t_base_us']),
                                 ('anchored_median_anchor', row['t_base_med_us'])]:
                terms, _, _ = price(model, problem(plan[key], probes[key]), ARMS[arm], coefficients, anchor)
                for method, values in terms.items():
                    prediction = 100 * math.expm1(math.fsum(values.values()))
                    prices[f'{kind}/{label}/{method}'] = prediction if anchor else round(prediction, 6)
        data[index] = dict(cell_id=key, arm=arm, meas_pct=row['delta_pct'], floor_pct=row['floor_pct'], prices=prices)
    return data


def evaluate(data, plan):
    panels = {}
    for method in next(iter(data.values()))['prices']:
        contributions = defaultdict(list)
        for (key, arm), item in data.items():
            pair = item['prices'][method], item['meas_pct']
            for group in ('all', arm, 'all:' + key):
                contributions[group].append(pair)
            if arm != 'uso1':
                contributions['split'].append(pair)
                contributions[key].append(pair)
                if workspace(plan[key], ARMS[arm]) <= LIMIT:
                    contributions['active'].append(pair)
        panels[method] = {name: errors(pairs) for name, pairs in contributions.items()}
    return panels


def by_problem(groups, prefix):
    selected = [entry for name, entry in groups.items() if name.startswith(prefix)]
    return dict(n_problems=len(selected), med_abs_log=median(item['med_abs_log'] for item in selected),
                zero=median(item['zero'] for item in selected))


def check_score(saved, data, panels, cliffs):
    require(len(saved['rows']) == len(data) and panels.keys() == saved['arms'].keys(), 'score coverage')
    require(saved['retained_problems'] == sorted({key for key, _ in data}), 'problem mask')
    for row, expected in zip(saved['rows'], data.values(), strict=True):
        close(row, expected, 'reprice')
    for method, groups in panels.items():
        expected = dict(all=groups['all'], split=groups['split'], by_arm={arm: groups[arm] for arm in ARMS},
                        per_problem_all=by_problem(groups, 'all:'), per_problem_split=by_problem(groups, 'sp-'))
        close(saved['arms'][method], expected, method)
    close({name: saved[name] for name in cliffs}, cliffs, 'cliff test')


def compare_reader(peer, root, raw, plan, data, panels, rows, cliffs, statistic, s2, how):
    cells, scores = root / 'cells.csv', root / 'scores.json'
    options = SimpleNamespace(out=str(cells), raw=str(raw), stat='mean' if statistic == 'mean_us' else 'median',
                              s2=s2, reduction=how)
    with redirect_stdout(StringIO()):
        require(peer.cmd_cells(options) == 0, 'cells command')
        received = keyed(list(csv.DictReader(StringIO(cells.read_text()), strict=True)), 'cell_id', 'arm')
        check_ledger(plan, rows, received)
        require(peer.cmd_score(SimpleNamespace(out=str(scores), cells=str(cells), raw=str(raw))) == 0, 'score command')
    check_score(json.loads(scores.read_text()), data, panels, cliffs)
    return cells.read_text()


def compare_blobs(source, label, generated, data, panels, cliffs):
    cells, scores = published_paths(label)
    require(source.text(cells) == generated, ('ledger vs regeneration', cells))
    side = json.loads(source.text(cells + '.json'))
    spec = dict(stat='median' if label == 'S1' else 'mean', s2=label == 'S2', reduction='log' if label == 'L' else 'pct')
    require(side == dict(options=spec, manifest=binding(source, MANIFEST), cells=binding(source, cells)), 'sidecar')
    stored = json.loads(source.text(scores))
    require(stored['cells'] == side['cells'] | dict(options=spec) and stored['manifest'] == side['manifest'] and
            stored['frozen'] == binding(source, FREEZE), ('bindings', scores))
    check_score(stored, data, panels, cliffs)
    print('verified published cells/score', label, len(data), 'cells ×', len(panels), 'prices')


def report(label, panels, detail, mode='anchored'):
    scores = []
    for name in SETS:
        for version in ('E0', 'E1'):
            group = panels[f'{mode}/{name}/{version}']
            scores.append(group['split']['med_abs_log'])
            if detail:
                grouped = [entry['med_abs_log'] for key, entry in group.items() if key.startswith('sp-')]
                print(name, version, 'all/split/problem/active', *(round(value, 6) for value in
                      (group['all']['med_abs_log'], scores[-1], median(grouped), group['active']['med_abs_log'])),
                      'rank', round(group['split']['spearman'], 5))
    print(label, 'n/split/active', *(group[key]['n'] for key in ('all', 'split', 'active')),
          'zero, phase1 E0/1, ID E0/1', *(round(value, 6) for value in [group['split']['zero'], *scores]))
    if detail:
        zero = [entry['zero'] for key, entry in group.items() if key.startswith('sp-')]
        print('zero all/split/problem/active', *(round(value, 6) for value in
              (group['all']['zero'], group['split']['zero'], median(zero), group['active']['zero'])))


def audit(snapshot, raw, release, detail, published):
    freeze, _, plan, probes = archive(snapshot)
    if published:
        snapshot = publication(snapshot)
    require(digest(snapshot, MANIFEST) == LOCK, 'raw manifest')
    _, devices = probes_checked(freeze, plan, probes, raw, release)
    complete = timings(freeze, plan, probes, raw, devices, s2=True)
    with reader(snapshot, ('graph_core', 'graph_mag_split'), SOURCES) as (peer, root), load(freeze) as model:
        settings = constants(freeze, model)
        local = root / 'frames'
        local.mkdir()
        for path in raw.glob('*_sp-*'):
            (local / path.name).write_bytes(path.read_bytes())
        require(peer.manifest_text(str(local)) == snapshot.text(MANIFEST), 'peer manifest differs from raw')
        primary = None
        for label, statistic, s2, how in [('mean', 'mean_us', False, 'pct'), ('S1', 'us', False, 'pct'),
                                          ('S2', 'mean_us', True, 'pct'), ('S1+S2', 'us', True, 'pct'),
                                          ('L', 'mean_us', False, 'log')]:
            rows, times = ledger(plan, complete, statistic, s2, how)
            data = reprice(model, settings, plan, probes, rows)
            panels = evaluate(data, plan)
            cliffs = contrasts(rows, times)
            generated = compare_reader(peer, root, local, plan, data, panels, rows, cliffs, statistic, s2, how)
            if published and label in PANELS:
                compare_blobs(snapshot, label, generated, data, panels, cliffs)
            report(label, panels, detail)
            print('matched cliffs', [values['largest_at_G'] for values in cliffs['cliff'].values()],
                  cliffs['cliff_score'], 'K ratio', cliffs['k_pair']['us_ratio_K18432_over_K9216'])
            if label == 'mean':
                primary = rows
                fixed = {'purged': fold_vectors(freeze, model)['anchored']}
                clean = evaluate(reprice(model, fixed, plan, probes, rows), plan)
                for version in ('E0', 'E1'):
                    print('purged default split costs', version, clean['anchored/purged/' + version]['split'])
            if label == 'L':
                print('largest percent-vs-log delta/floor gaps', *(round(max(abs(row[field] - primary[key][field])
                      for key, row in rows.items()), 5) for field in ('delta_pct', 'floor_pct')))
                continue
            if s2:
                continue
            deviations = [stdev(item[f'd_rep{rep}'] for rep in range(4)) for item in rows.values() if item['retained']]
            print('median floor/SD pp', median(item['floor_pct'] for item in rows.values() if item['retained']),
                  round(median(deviations), 5), 'nulls', [item['null_med_pct'] for item in rows.values() if item['arm'] == 'uso1'])
            report(label + '/median-anchor', panels, False, 'anchored_median_anchor')
            report(label + '/structure', panels, False, 'structure')
            if detail:
                for key, item in cliffs['cliff'].items():
                    print(key, 'onset', item['l2_onset_g'], 'log', list(item['log_gap'].values()), 'ID E0/1 vs zero',
                          *(round(panels['anchored/id_triple/' + variant][key]['med_abs_log'], 6) for variant in ('E0', 'E1')),
                          round(panels['anchored/id_triple/E0'][key]['zero'], 6))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--release', type=Path, default=RELEASE)
    parser.add_argument('--detail', action='store_true')
    parser.add_argument('--published', action='store_true')
    args = parser.parse_args()
    audit(Snapshot(args.mag), args.raw, args.release, args.detail, args.published)

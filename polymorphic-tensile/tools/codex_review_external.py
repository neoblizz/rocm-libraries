#!/usr/bin/env python3
"""Usage: codex_review_external.py [--score 028303af342] [--peer c4acb277f4c]. Fixed P3 forecasts, no fit."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from math import isfinite, log1p
from statistics import correlation, mean, median
import subprocess

from codex_review_corefolds import load, ranks
from codex_review_folds import contrast, predict
from codex_review_graphp3 import NAMES
from codex_review_graphrows import Snapshot, delta, exact, positive
from codex_review_library import unique
from codex_review_phase3 import CELLS, keyed
from codex_review_queue import require
from graph_viz.p3_record import same_record


BASE, CORE, PEER = '8f4c2e40182', '880050e8a71', '91115f46382'
FROZEN = 'graph/edits/graph-core-p3-frozen.json'
SCORES = 'graph/eval/p3_heldout.json'
PEER_ARMS = {**NAMES, 'S/Q': 'steal_increment'}
ARMS = ('sk3', 'sk4', 'sk4_ws', 'S/Q')
PRICES = {'core': 'pred_structure_only_pct', 'anchor': 'pred_anchored_pct', 'session': 'p3_session_frozen_pct'}


def summary(measured, predicted, floors):
    require(len(measured) == len(predicted) == len(floors) > 0, 'frame')
    require(all(isfinite(value) and value > -100 for value in measured + predicted), 'invalid latency ratio')
    require(all(isfinite(value) and value >= 0 for value in floors), 'invalid floor')
    rho = None
    if min(len(set(measured)), len(set(predicted))) > 1:
        rho = correlation(ranks(measured), ranks(predicted))
    gaps = [abs(obs - price) for obs, price in zip(measured, predicted, strict=True)]
    logs = [abs(log1p(obs / 100) - log1p(price / 100)) for obs, price in zip(measured, predicted, strict=True)]
    signs = [price * obs > 0 for obs, price, limit in zip(measured, predicted, floors, strict=True) if abs(obs) > limit]
    hits = [gap <= limit for gap, limit in zip(gaps, floors, strict=True)]
    return dict(n=len(measured), spearman=rho, med_abs_log=median(logs), med_abs_pp=median(gaps),
                within_one_floor=mean(hits), hits=sum(hits), pp_hits=sum(gap <= 1 for gap in gaps),
                n_resolved=len(signs), sign_acc_resolved=mean(signs) if signs else None, signs=sum(signs))


def display(label, stats):
    rho = stats['spearman']
    print(label, stats['n'], 'rho', '-' if rho is None else round(rho, 5),
          'med |log|, |pp|', round(stats['med_abs_log'], 5), round(stats['med_abs_pp'], 4),
          'floor', stats['hits'], '1pp', stats['pp_hits'], 'sign', stats['signs'], '/', stats['n_resolved'])


def problem(row, arch, batch):
    return '|'.join([arch, row['M'], row['N'], row['K'], row[batch]])


def purged(fit, plans):
    hide = {problem(row, arch, 'B') for (arch, _), (_, row) in plans.items()}
    require(sorted(hide) == fit['purged_problems'], 'frozen exclusion list')
    stream = [row for row in Snapshot(CORE).csv('graph/measurements.csv').values()
              if row['case'] in ('streamk', 'work_stealing') and row['valid'] == 'yes' and not row['exclude']]
    train = [row for row in stream if problem(row, row['arch'], 'batch') not in hide]
    require([row['mid'] for row in train] == fit['mids'] and len(train) == fit['rows'] == 19, 'training membership')
    require(all('feature_enable_p3' not in row['source'] for row in train), 'P3 in train')
    print('held problems', len(hide), 'train', len(train), 'of', len(stream), 'train problems',
          len({problem(row, row['arch'], 'batch') for row in train}), 'terms', dict(Counter(row['edit_id'] for row in train)))


def evidence(archive, plans):
    measured = {}
    for number, cells in CELLS.items():
        arch = 'gfx' + str(number)
        path = 'data/feature_enable_p3_measured_' + arch + '.csv'
        source = archive.csv(path)
        expected = {(str(cell), arm) for cell in cells if cell != 20 for arm in ARMS[:3]}
        if number == 942:
            expected.add(('20', ''))
        require(expected == keyed(list(source.values()), 'cell', 'arm').keys(), 'incomplete arms')
        for line, row in source.items():
            cell, arm = row['cell'], row['arm']
            if not arm:
                require(not row['meas_delta_mean'], 'untimed')
                continue
            _, plan = plans[arch, cell]
            exact(row, **{key: plan[key] for key in ('M', 'N', 'K', 'B', 'solution', 'gsu_eff', 'file', 'tiles',
                                                     'iters', 'sk_grid')}, identity_binding='compiled', edit_probe_ok=1,
                  edit_summary_ok=1, edit_launched_ok=1, edit_sk_ran=1, edit_selected=row['edit_final'],
                  edit_effective='StaticGrid' if arm == 'sk3' else 'DynamicWorkQueue',
                  edit_isDynamic='no' if arm == 'sk3' else 'yes', edit_n_summaries=1, slot_problems='',
                  binding_problems='', inc_valid='pass', edit_valid='pass', blocks=6, n_inc=12, n_edit=12)
            require(row['edit_uid'] and row['inc_kernel'] and row['edit_kernel'] and
                    len(row['block_deltas'].split()) == 6, 'empty launch binding')
            measured[arch, cell, arm] = dict(row, src=f'{path}:{line}')
    require(len(measured) == len({row['edit_uid'] for row in measured.values()}) == 69, 'UID roster')
    return measured


def external(score):
    core, peer, production = Snapshot(CORE), Snapshot(PEER), Snapshot(BASE)
    saved = json.loads(score.text(SCORES), object_pairs_hook=unique)
    revised = 'input_sha256' in saved
    if revised:
        exact(saved, frozen_record=FROZEN, frozen_record_commit=CORE)
        require(len(saved['input_sha256']) == 4, 'P3 hash coverage')
        for name, digest in saved['input_sha256'].items():
            require(name.startswith('data/feature_enable_p3_'), name)
            for source in (production, score):
                blob = subprocess.check_output(['git', 'show', f'{source.rev}:polymorphic-tensile/{name}'])
                require(sha256(blob).hexdigest() == digest, (source.rev, name))
        require(sorted(saved['absent']) == sorted('gfx942:20:' + arm for arm in ARMS), 'unscored cells')
    require(same_record(core.text(FROZEN), score.text(FROZEN)), 'mutated prices')
    locked = json.loads(core.text(FROZEN), object_pairs_hook=unique)
    require(locked['model_commit'] == saved['frozen_model_commit'] == '59a75479b6f', 'frozen model')
    plans = {}
    for arch in CELLS:
        label = 'gfx' + str(arch)
        path = 'data/feature_enable_p3_frozen_' + label + '.csv'
        require(production.text(path) == Snapshot('445f17d9415').text(path), 'mutated session plan')
        for line, item in production.csv(path).items():
            plans[label, item['cell']] = f'{path}:{line}', item
    require(set(plans) == {('gfx' + str(number), str(cell)) for number, cells in CELLS.items() for cell in cells}, 'plans')
    purged(locked['fit'], plans)
    submission = keyed(locked['predictions'], 'arch', 'cell', 'arm')
    records = keyed(saved['rows'], 'arch', 'cell', 'arm')
    manifest = [row for row in peer.csv('graph/codex/external-plan.csv').values() if row['panel'] == 'p3']
    independent = keyed(manifest, 'arch', 'cell', 'option')
    old = keyed(list(peer.csv('graph/codex/p3-replay.csv').values()), 'arch', 'cell', 'edit')
    require(len(independent) == len(submission) == 96 and len(old) == len(records) == 92, 'forecast coverage')
    measured = evidence(production, plans)
    result, misses = [], []
    for (arch, cell), (citation, plan) in plans.items():
        for arm in ARMS:
            key = arch, cell, arm
            earlier = submission.pop(key)
            increment = arm == 'S/Q'
            origin = 'sk4_ws' if increment else arm
            competitor = independent.pop((arch, cell, PEER_ARMS[arm]))
            intended = plan['sk_grid' if origin == 'sk3' else origin + '_dyn_grid']
            exact(competitor, source=citation, grid=intended, pin=plan['solution'],
                  reference='queue' if increment else 'incumbent')
            exact(earlier, source=BASE + ':polymorphic-tensile/' + citation)
            require(str(earlier['graph_path']['grid']) == intended, (key, 'planned workers'))
            if not increment:
                require(earlier['p3_session_frozen_pct'] == round(100 * float(plan['predicted_delta_' + arm]), 3), key)
            if (arch, cell) == ('gfx942', '20'):
                require(earlier['pred_anchored_pct'] is None, 'anchor without observation')
                continue
            row = measured[arch, cell, origin]
            static = measured[arch, cell, 'sk3']
            queue = measured[arch, cell, 'sk4']
            if increment:
                exact(row, edit_final=queue['edit_final'])
                require(len(row['ws_vs_q_blocks'].split()) == 6, key)
            exact(row, cell_enable=static['cell_enable'], inc_kernel=static['inc_kernel'], inc_mean_us=static['inc_mean_us'])
            actual = 100 * float(row['ws_vs_q_mean' if increment else 'meas_delta_mean'])
            base = queue['edit_mean_us'] if increment else row['inc_mean_us']
            require(abs(delta(row['edit_mean_us'], base) - actual) < .05, (key, 'units'))
            floor = 100 * positive(row['ws_vs_q_floor' if increment else 'guard_floor'])
            verdict = 100 * positive(row['ws_vs_q_floor' if increment else 'floor_used'])
            match = row['edit_final'] == intended
            if not match:
                misses.append(key)
            check = records.pop(key)
            require(all(check[field] == value for field, value in earlier.items()), (key, 'changed after freeze'))
            require(check['valid'] and check['meas_pct'] == actual and check['floor_pct'] == verdict, (key, 'delta'))
            if revised:
                refs = f"{queue['src']} (Q); {row['src']} (S)" if increment else row['src']
                exact(check, measured_src=refs, planned_grid=intended, priced_grid=intended,
                      launched_grid=row['edit_final'], verdict=row['ws_vs_q_verdict' if increment else 'verdict'])
                require(check['guard_floor_pct'] == floor and check['intent_miss'] is not match, key)
            else:
                require(check['final_grid'] == row['edit_final'] and check['grid_realized_as_planned'] == match and
                        check['src'] == row['src'], (key, 'measured join'))
            comparison = old.pop((arch, cell, PEER_ARMS[arm]))
            exact(comparison, pin=plan['solution'], grid=intended, realized_grid=row['edit_final'],
                  scope='test' if match else 'intent', predicted_pct=competitor['predicted_pct'])
            price = float(competitor['predicted_pct'])
            require(abs(price - predict(contrast(comparison), .5)) < 5.1e-9, key)
            result.append(dict(key=key, arm=arm, match=match, actual=actual, guard=floor, verdict=verdict,
                               chosen=competitor['proposal'], enabled=NAMES[row['cell_enable']], peer=price, zero=0.,
                               **{name: earlier[field] for name, field in PRICES.items()}))
    require(not (submission or records or independent or old), 'unmatched prediction')
    if revised:
        book = {row['key']: row for row in result}
        require(set(saved['intent_misses']) == {':'.join(miss) + ' priced 304 launched 912' for miss in misses},
                'unexpected grid miss')
        for item in saved['rows']:
            if item['arm'] != 'S/Q':
                require(item['coherent_sq_pct'] is None, item['arm'])
                continue
            target = book[item['arch'], item['cell'], item['arm']]
            for arm in ('core', 'anchor'):
                steal, queue = [book[item['arch'], item['cell'], option][arm] for option in ('sk4_ws', 'sk4')]
                implied = delta(100 + steal, 100 + queue)
                require(abs(item['coherent_sq_pct'][PRICES[arm]] - implied) < 1e-10, 'S/Q coherence')
                target['composed_' + arm] = implied
    print('mismatched', misses, 'different verdict/guard floors', sum(row['guard'] != row['verdict'] for row in result))
    return result, saved['by']


def metrics(rows, method, floor):
    return summary([row['actual'] for row in rows], [row[method] for row in rows], [row[floor] for row in rows])


def reprice():
    frozen = json.loads(Snapshot(CORE).text(FROZEN), object_pairs_hook=unique)
    archive = Snapshot(BASE)
    errors = []
    types = {0: 'f32', 1: 'f64', 2: 'c64', 3: 'c128', 4: 'f16', 6: 'i32', 7: 'bf16', 8: 'i8',
             11: 'fp8', 12: 'bf8', 13: 'fp8', 14: 'bf8', 15: 'fp8', 16: 'bf8'}
    with load(Snapshot(frozen['model_commit'])) as model:
        for row in frozen['predictions']:
            ref, path, line = row['source'].split(':')
            require(ref == BASE, 'wrong plan')
            plan = archive.csv(path.removeprefix('polymorphic-tensile/'))[int(line)]
            arch, cell, arm = row['arch'], row['cell'], row['arm']
            exact(plan, cell=cell)
            source = archive.csv(f'data/feature_enable_p3_measured_{arch}.csv')
            times = [positive(item['inc_mean_us']) for item in source.values() if item['cell'] == cell and item['arm']]
            left, right = [types[int(plan['pt_DataType' + name] or plan['pt_DataType'])] for name in ('A', 'B')]
            state = dict(arch=arch, dtype=left, dtypeB=right, bpe_d=model.BPE[types[int(plan['pt_DestDataType'])]],
                         ws_bpe=int(plan['ws_bpe']), M=int(plan['M']), N=int(plan['N']), K=int(plan['K']),
                         batch=int(plan['B']), MT0=int(plan['mt0']), MT1=int(plan['mt1']), DU=int(plan['depthu']),
                         GSU_inc=int(plan['gsu_eff']), GSU=int(plan['gsu_eff']), occupancy=max(1, int(plan['occupancy'])),
                         transA='T' if plan['pt_TransposeA'] == 'True' else 'N',
                         transB='T' if plan['pt_TransposeB'] == 'True' else 'N')
            base, _, refused = model.apply_edit(state, model.parse_edit(row['base_edit']))
            edited, _, more = model.apply_edit(base, model.parse_edit(row['edit']))
            require(not (refused or more), (cell, arm, 'refused'))
            structure = model.streamk_structure(edited)
            for name in ('tier', 'dp_path', 'sk_path', 'segs', 'n_inside', 'whole'):
                require(row['graph_path'][name] == structure[name], (arch, cell, arm, name))
            require(row['graph_path']['grid'] == structure['grid_used'], 'path mismatch')
            for method, key in [('structure_only', 'core'), ('anchored', 'anchor')]:
                if key == 'anchor' and not times:
                    continue
                params = dict(model.load_constants(None), **frozen['fit']['constants_' + method])
                duration = median(times) if key == 'anchor' else None
                estimate = model.predict(base, model.parse_edit(row['edit']), params, base_us=duration)
                errors.append((abs(estimate['delta_pct'] - row[PRICES[key]]), arch, cell, arm, key))
    print('prices from rounded constants', len(errors), 'max pp drift', max(errors))
    require(len(errors) == 188 and max(errors)[0] < .01, 'prices outside rounding check')


def triangles(rows):
    data = keyed(rows, 'key')
    for method in ('core', 'anchor', 'peer', 'actual'):
        gaps = []
        for row in rows:
            if row['arm'] != 'S/Q' or not row['match']:
                continue
            arch, cell, _ = row['key']
            steal, queue = [data[(arch, cell, arm),][method] for arm in ('sk4_ws', 'sk4')]
            implied = delta(100 + steal, 100 + queue)
            gaps.append((abs(implied - row[method]), arch, cell, implied, row[method]))
        print(method, 'S/Q triangle median gap', round(median(item[0] for item in gaps), 7),
              'over 0.1pp', sum(item[0] > .1 for item in gaps), 'max, id, implied, direct', max(gaps))


def paired(rows, peer):
    saved = keyed(list(peer.csv('graph/codex/core-p3-composition.csv').values()), 'arch', 'cell')
    entries = keyed(rows, 'key')
    methods = dict(core='core', anchor='anchor', independent='peer', source='session', observed_pct='actual')
    choices = Counter()
    names = {value: name for name, value in NAMES.items()}
    for row in rows:
        if row['arm'] != 'S/Q':
            continue
        arch, cell, _ = row['key']
        result = saved.pop((arch, cell))
        enabled = names[row['enabled']]
        exact(result, guarded=enabled, scope='matched' if row['match'] else 'intent')
        for label, method in methods.items():
            arms = {arm: entries[(arch, cell, arm),][method] for arm in ARMS[:3]}
            if method != 'session':
                direct = row[method]
                chained = delta(100 + arms['sk4_ws'], 100 + arms['sk4'])
                row[method + '_composed'] = chained
                for key, value in [('direct', direct), ('composed', chained), ('gap', chained - direct)]:
                    require(abs(float(result[label + '_' + key]) - value) <= 5.1e-9, (label, cell, key))
            if method != 'actual':
                action = min(arms, key=arms.get) if min(arms.values()) < -1 else 'inc'
                exact(result, **{label + '_choice': action})
                if row['match']:
                    choices[label, action, enabled] += 1
    require(not saved, 'unexpected decision')
    cards = list(peer.csv('graph/codex/core-p3-scores.csv').values())
    require(len(keyed(cards, 'panel', 'model')) == 26, 'comparison frame')
    for card in cards:
        label, key = card['panel'], card['model']
        method = methods.get(key, key)
        frame = [row for row in rows if row['match'] and
                 (row['arm'] != 'S/Q' if label == 'all arms' else row['arm'] == label)]
        results = metrics(frame, method, 'guard')
        for field in ('n', 'spearman', 'med_abs_log', 'within_one_floor', 'n_resolved', 'sign_acc_resolved'):
            expected = results[field]
            require((card[field] == '' if expected is None else abs(float(card[field]) - expected) <= 5.1e-9),
                    (label, key, field, expected, card[field]))
        gains = [row for row in frame if row['actual'] < -row['guard']]
        predicted = [row for row in frame if row[method] < -1.]
        exact(card, enabled=len(predicted), measured_gains=len(gains),
              enabled_and_gain=sum(row in gains for row in predicted),
              enabled_but_slower=sum(row['actual'] > row['guard'] for row in predicted),
              missed_gains=sum(row not in predicted for row in gains))
    print('23 composition records and 26 scorecards reproduce; matched menus', dict(choices))


def cellwise(rows):
    book = keyed(rows, 'key')
    cells = sorted({row['key'][:2] for row in rows})
    require(len(cells) == 23 and len(book) == len(cells) * 4, 'missing cell contrast')
    complete = {}
    for identity in cells:
        members = [book[identity + (arm,),] for arm in ARMS]
        require(len({row['enabled'] for row in members}) == 1, identity)
        if all(row['match'] for row in members):
            complete[identity] = members[:3]
        else:
            require(identity == ('gfx942', '3') and [row['match'] for row in members] == [True, False, False, False],
                    identity)
    require(len(complete) == 22, 'not the complete matched frame')

    def errors(group, name):
        return median(abs(log1p(row['actual'] / 100) - log1p(row[name] / 100)) for row in group)

    for name in ('core', 'anchor', 'peer', 'session', 'zero'):
        counts = Counter()
        median_errors = []
        for identity, group in complete.items():
            individual = errors(group, name)
            baseline = errors(group, 'zero')
            median_errors.append(individual)
            counts['beats zero'] += individual < baseline - 1e-12
            counts['loses to zero'] += individual > baseline + 1e-12
            hits = sum(abs(row[name] - row['actual']) <= row['guard'] for row in group)
            counts['hits'] += hits
            counts['all three'] += hits == 3
            counts['none'] += hits == 0
            offered = [row for row in group if row[name] < -1]
            counts['offers'] += len(offered)
            counts['offered cells'] += bool(offered)
            counts['guarded offers'] += sum(PEER_ARMS[row['arm']] == row['enabled'] for row in offered)
            for row in group:
                if abs(row['actual']) > row['guard']:
                    counts[identity[0] + ' resolved'] += 1
                    counts[identity[0] + ' sign'] += row[name] * row['actual'] > 0
        print('complete cells', name, round(median(median_errors), 6), dict(counts))


def decisions(rows, method, floor):
    proposed = [row for row in rows if row[method] < -1]
    wins = [row for row in rows if row['actual'] < -row[floor]]
    return dict(point_enables=len(proposed), enabled_and_gain=sum(row in wins for row in proposed),
                enabled_clear_loss=sum(row['actual'] > row[floor] for row in proposed),
                missed_gains=sum(row not in proposed for row in wins), measured_gains=len(wins))


def revised_audit(result, reported):
    names = {'graph structure-only': 'core', 'graph anchored': 'anchor', 'zero': 'zero', 'P3 session frozen': 'session'}
    fields = {'n', 'spearman', 'med_abs_log', 'within_one_floor', 'n_resolved', 'sign_acc_resolved'}
    checked = 0
    for group in (*ARMS, 'all arms'):
        base = [row for row in result if (row['arm'] != 'S/Q' if group == 'all arms' else row['arm'] == group)]
        methods = dict(names)
        if group == 'S/Q':
            methods.update({'coherent structure-only': 'composed_core', 'coherent anchored': 'composed_anchor'})
        for subset in ('all valid', 'matched grid'):
            frame = base if subset == 'all valid' else [row for row in base if row['match']]
            card = reported.pop(group + ' / ' + subset)
            require(len(frame) == card['n'] and set(card['metrics']) == {'floor_pct', 'guard_floor_pct'}, group)
            for label, floor in [('floor_pct', 'verdict'), ('guard_floor_pct', 'guard')]:
                records = card['metrics'][label]
                require(records.keys() == methods.keys(), group)
                for name, method in methods.items():
                    usable = [row for row in frame if row[method] is not None]
                    scores = metrics(usable, method, floor) if usable else {'n': 0}
                    saved = records[name]
                    require(set(saved) == (fields if usable else {'n'}), name)
                    for key, value in saved.items():
                        require(scores[key] == value or (value is not None and scores[key] is not None and
                                abs(scores[key] - value) < 1e-10), (name, key, value, scores[key]))
                    checked += 1
                    if usable and group == 'S/Q' and subset == 'matched grid' and floor == 'guard':
                        display(group + '/' + method, scores)
            expected = {} if group == 'S/Q' else {label: decisions(frame, method, 'verdict')
                        for label, method in [('structure-only', 'core'), ('anchored', 'anchor')]}
            require(card['decisions'] == expected, (group, subset, 'point decisions'))
            if group == 'all arms' and subset == 'matched grid':
                for method in ('core', 'anchor'):
                    print(method, 'matched decisions verdict then guard', decisions(frame, method, 'verdict'),
                          decisions(frame, method, 'guard'))
                for method in ('core', 'anchor', 'peer', 'zero'):
                    display(group + '/' + method, metrics(frame, method, 'guard'))
    require(not reported and checked == 88, 'revised score coverage')
    print('verified', checked, 'metric blocks and 16 point-decision cards')


def audit(result, reported):
    if 'all arms / all valid' in reported:
        return revised_audit(result, dict(reported))
    for arm in (*ARMS, 'all arms'):
        raw = [row for row in result if (row['arm'] != 'S/Q' if arm == 'all arms' else row['arm'] == arm)]
        matched = [row for row in raw if row['match']]
        require(reported[arm]['unrealized_grid'] == len(raw) - len(matched), 'intent count')
        labels = {'core': 'graph structure-only', 'anchor': 'graph anchored', 'session': 'P3 session frozen', 'zero': 'zero'}
        for name, label in labels.items():
            if arm == 'S/Q' and name == 'session':
                continue
            reduced = metrics(raw, name, 'verdict')
            for field, value in reported[arm]['metrics'][label].items():
                require(reduced[field] == value or (value is not None and abs(reduced[field] - value) < 1e-10),
                        (arm, label, field, value, reduced[field]))
        for name in ('core', 'anchor', 'peer', 'zero'):
            display(arm + '/' + name, metrics(matched, name, 'guard'))
        if arm in ('all arms', 'S/Q'):
            for method in ('core', 'anchor'):
                en = [row for row in matched if row[method] < -1]
                print(arm, method, 'proposed', len(en), 'gain', sum(row['actual'] < -row['guard'] for row in en),
                      'loss', sum(row['actual'] > row['guard'] for row in en), 'enabled same arm',
                      sum(PEER_ARMS[row['arm']] == row['enabled'] for row in en))
        if arm == 'sk3':
            print('independent menu proposal / actual', dict(Counter((row['chosen'], row['enabled']) for row in matched)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--score', default='028303af342')
    parser.add_argument('--peer')
    parser.add_argument('--cellwise', action='store_true', help='score matched three-arm panels by cell')
    arguments = parser.parse_args()
    panel, report = external(Snapshot(arguments.score))
    audit(panel, report)
    reprice()
    triangles(panel)
    if arguments.peer:
        paired(panel, Snapshot(arguments.peer))
    if arguments.cellwise:
        cellwise(panel)

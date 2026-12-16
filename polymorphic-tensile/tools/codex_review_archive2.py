#!/usr/bin/env python3
"""Usage: codex_review_archive2.py REV — reproduce paired scores from the pre-spec archive and both freezes."""

import argparse
from collections import Counter, defaultdict
import json
import math
from statistics import correlation, mean, median

from codex_review_corefolds import ranks
from codex_review_disjoint import HISTORY
from codex_review_graphrows import Snapshot, audit, exact
from codex_review_library import unique
from codex_review_mag import digest
from codex_review_queue import require
from codex_review_service import OUT


LEDGERS = {'predecessor': 'graph/codex/measurements.csv', 'transfer': 'graph/codex/p3-replay.csv'}
LOCK = {'prior': '9560d10e7a24ebd39cb0a100a6fc5a1eef30f451c52744db30788209e5c694bb',
        'identified': '772a7ad4b299c2933c8115d95a086853e1cfc99f65ae5a78fc071c84ea7b44e7'}


def keyed(rows, *fields):
    result = {tuple(row[name] for name in fields): row for row in rows}
    require(len(result) == len(rows) and all(all(key) for key in result), ('duplicate or blank', fields))
    return result


def rho(left, right):
    if len(set(left)) > 1 and len(set(right)) > 1:
        return correlation(ranks(left), ranks(right))
    return None


def metrics(samples):
    problems = defaultdict(list)
    hits, near, original = [], [], []
    for problem, observed, price, floor in samples:
        require(-100 < observed < math.inf and -100 < price < math.inf, (problem, observed, price))
        actual, estimate = math.log1p(observed / 100), math.log1p(price / 100)
        problems[problem].append((actual, estimate, abs(estimate - actual), abs(actual)))
        near.append(abs(observed - price) <= 1)
        original.append(abs(observed) <= 1)
        if floor is not None:
            require(0 <= floor < math.inf, (problem, floor))
            hits.append(abs(observed - price) <= floor)
    require(problems, 'empty score')
    aggregated = [tuple(map(median, zip(*values, strict=True))) for values in problems.values()]
    pgold, ppred, perror, pzero = zip(*aggregated, strict=True)
    gold, predicted, losses, zero = zip(*(row for group in problems.values() for row in group), strict=True)
    dropped = []
    if len(problems) > 1:
        for omitted in problems:
            keep = [row for key, values in problems.items() if key != omitted for row in values]
            dropped.append(median(row[2] for row in keep) - median(row[3] for row in keep))
    pairs = list(zip(losses, zero, strict=True))
    return dict(n=len(losses), groups=len(problems), rho=rho(gold, predicted), med_abs_log=median(losses),
                factor=math.exp(median(losses)), within_noise=mean(hits) if hits else None, n_noise=len(hits),
                within_1pp=mean(near), zero_med_abs_log=median(zero), zero_within_1pp=mean(original),
                problem_rho=rho(pgold, ppred), problem_log=median(perror), problem_zero=median(pzero),
                log_gap=median(losses)-median(zero), problem_gap=median(perror)-median(pzero),
                drop_one_min_gap=min(dropped, default=None), drop_one_max_gap=max(dropped, default=None),
                better=sum(loss < ref for loss, ref in pairs), equal=sum(loss == ref for loss, ref in pairs),
                worse=sum(loss > ref for loss, ref in pairs), predicted_zero=predicted.count(0))


def equal(stored, value, label, tol=5.1e-9):
    valid = stored == '' if value is None else abs(float(stored) - value) <= tol
    require(valid, (label, stored, value))


def source_key(item):
    return '/'.join(item[field] for field in ('study', 'cell', 'edit'))


def panel(snapshot):
    base = Snapshot(HISTORY)
    data = {label: base.csv(path) for label, path in LEDGERS.items()}
    original = audit(base)
    require(all(snapshot.text(path) == base.text(path) for path in LEDGERS.values()), 'observation drift')
    expected = {(label, str(line)): item for label, rows in data.items()
                for line, item in rows.items() if item['scope'] == 'test'}
    require(Counter(label for label, _ in expected) == {'predecessor': 720, 'transfer': 89}, 'scope drift')
    plans = {}
    for label, checksum in LOCK.items():
        path = OUT + label + '.csv'
        require(digest(snapshot, path) == checksum, label)
        plans[label] = keyed(snapshot.csv(path).values(), 'frame', 'line')
        require(expected.keys() == plans[label].keys(), 'price population')
    intervals = keyed(base.csv('graph/codex/interval-plan.csv').values(), 'key', 'line')
    scored = keyed(snapshot.csv(OUT + 'scored.csv').values(), 'frame', 'line')
    require(scored.keys() == expected.keys(), 'scored population')
    joined = {}
    for address, item in expected.items():
        frame, line = address
        key, family = source_key(item), item['case']
        require(key not in joined and item['source'] and item['geometry'] and int(item['count']) > 0, key)
        planned = plans['identified'][address]
        scope = 'legacy-heuristic' if item['pin'] == '-1' else 'indexed'
        require(int(item['pin']) >= -1, 'unknown pin')
        problem = ':'.join(item[field] for field in ('arch', 'rows', 'cols', 'depth', 'batch'))
        observed = original[key] if frame == 'predecessor' else float(item['delta_pct'])
        noise = float(item['noise_pct']) if item['noise_pct'] else None
        prices = dict(zero=0.)
        for label, census in plans.items():
            entry = census[address]
            exact(entry, key=key, family=family, scope=scope, pin=item['pin'], parts=planned['parts'], path=planned['path'])
            low, price, high = [float(entry[name + '_pct']) for name in ('lower', 'predicted', 'upper')]
            require(-100 < low <= price <= high < math.inf and price == min(high, max(0., low)), key)
            prices[label] = price
        if frame == 'predecessor':
            prices['interval'] = float(intervals[key, line]['predicted_pct'])
        else:
            require((key, line) not in intervals, key)
        if family == 'stream':
            exact(item, reference='queue' if item['edit'] == 'steal_increment' else 'incumbent', count=6)
            if item['study'] != 'ws':
                exact(item, realized_grid=item['grid'])
        result = scored[address]
        proof = 'slot-pins' if item['study'] == 'ws' else 'compiled-summary' if frame == 'transfer' else scope
        exact(result, key=key, family=family, problem=problem, path=planned['path'], proof=proof, dtype=item['dtype'],
              pin=item['pin'], reference=item['reference'], count=item['count'], measured_source=item['source'],
              detail=item['detail'], release_eligible=False)
        for name in ('prior', 'identified', 'interval'):
            equal(result[name + '_pct'], prices.get(name), (key, name))
        equal(result['observed_pct'], observed, key)
        equal(result['noise_pct'], noise, key)
        equal(result['identified_error_pp'], prices['identified'] - observed, key)
        joined[key] = dict(source=item, frame=frame, id=key, family=family, problem=problem, scope=scope,
                           path=planned['path'], parts=int(planned['parts']), y=observed, floor=noise, prices=prices)
    return joined


def membership(row):
    source, family, path = row['source'], row['family'], row['path']
    selectors = [('family', label) for label in ('all', family)]
    if row['frame'] == 'predecessor':
        clean = 'null CI fails' not in source['detail']
        selectors.append(('sensitivity', row['scope']))
        if family != 'policy':
            selectors.append(('sensitivity', 'without-policy'))
        if clean:
            selectors.append(('sensitivity', 'no-flagged-null-failure'))
        if clean and int(source['pin']) >= 0 and not any(tag in source['detail'] for tag in ('CV incomplete', 'conflict')):
            selectors.append(('support', 'indexed-no-flags'))
    if source['study'] == 'ws':
        selectors.append(('sensitivity', 'ws-pinned-slots'))
    if family in ('column', 'removal'):
        selectors.extend(((row['scope'], family), (family + '-path', path)))
    if family == 'split':
        risk = source['edit'] in ('b8', 'b8rt', 'b16')
        selectors.extend((('split', source['edit']), ('split-stride', 'at-risk' if risk else 'other')))
    if family == 'stream':
        selectors.extend((('stream-path', path), ('stream-arch', source['arch']),
                          ('stream-path-arch', path + ':' + source['arch']),
                          ('stream-gsu', 'g=1' if int(source['gsu']) == 1 else 'g>1')))
    return selectors


def score(snapshot, rows):
    groups = defaultdict(list)
    for item in rows.values():
        for axis, label in membership(item):
            for model, price in item['prices'].items():
                groups[item['frame'], axis, label, model].append((item['problem'], item['y'], price, item['floor']))
    saved = keyed(snapshot.csv(OUT + 'scores.csv').values(), 'frame', 'axis', 'label', 'model')
    require(len(groups) == 218 and saved.keys() == groups.keys(), 'score axes')
    for tag, samples in groups.items():
        summary = metrics(samples)
        for field, value in summary.items():
            equal(saved[tag][field], value, (tag, field))
        if tag[1] == 'family' and tag[3] == 'identified':
            print(tag[0], tag[2], *(round(summary[field], 8) for field in (
                'n', 'groups', 'rho', 'med_abs_log', 'zero_med_abs_log', 'problem_gap', 'drop_one_min_gap', 'drop_one_max_gap')))
    print('all score rows verified', len(groups))


def recovery(snapshot, rows):
    overlay = json.loads(snapshot.text('graph/edits/codex-graph-2-split.json'), object_pairs_hook=unique)
    records = keyed(overlay['contrasts'], 'key')
    require(len(records) == 12, 'recovery set')
    signs = Counter()
    for key, split in rows.items():
        if split['family'] != 'split':
            continue
        control = rows[key.rsplit('/', 1)[0] + '/clamp']
        source = split['source']
        require(control['problem'] == split['problem'] and control['source']['source'] == source['source'], key)
        exact(source, pin=control['source']['pin'], count=2)
        projected = 100 * ((100 + split['prices']['identified']) / (100 + control['prices']['identified']) - 1)
        actual = 100 * ((100 + split['y']) / (100 + control['y']) - 1)
        equal(source['vs_clamp_pct'], actual, key)
        record = records[key,]
        equal(record['predicted_vs_clamp'], projected, key)
        equal(record['measured_vs_clamp'], actual, key, 1.1e-8)
        groups = int(source['edit'][1:].rstrip('crt'))
        require(record['workspace_bytes'] == 4 * groups * int(source['rows']) * int(source['cols']) and
                record['gsu'] == groups and record['gsuc'] == int(source['edit'] == 'b4c'), key)
        signs[groups, projected > 0, actual > 0] += 1
    require(sum(signs.values()) == 12, 'missing recovery')
    print('split vs clamp (groups, predicted slower, observed slower)', dict(signs))


def support(rows):
    problems = defaultdict(set)
    rulers = defaultdict(list)
    for entry in rows.values():
        frame, noise = entry['frame'], entry['source']['noise_kind']
        problems[frame].add(entry['problem'])
        if entry['floor'] is not None:
            rulers[frame, noise].append((entry['y'], entry['prices']['identified'], entry['floor']))
    print('transfer problems present in predecessor', len(set.intersection(*problems.values())), '/', len(problems['transfer']))
    for key, group in sorted(rulers.items()):
        print(*key, 'rows/model/zero within stated tolerance', len(group),
              sum(abs(price - truth) <= noise for truth, price, noise in group),
              sum(abs(truth) <= noise for truth, _, noise in group))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    target = Snapshot(parser.parse_args().revision)
    entries = panel(target)
    score(target, entries)
    recovery(target, entries)
    support(entries)

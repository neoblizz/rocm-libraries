#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_signs.py ATTR_REV [--partial | --removals]. CPU-only sign audits."""

from collections import Counter, defaultdict
import json
from statistics import median
import sys

from review9_clock import blob, git, require, sha


ROOT = 'graph/attr11/t19/'
EDIT = 'graph/edits/codex-attr11-t19-'


def keyed(raw):
    rows = raw.splitlines()
    result = {row['case']: row for row in map(json.loads, rows)}
    require(len(result) == len(rows), 'duplicate case')
    return result


def outcome(label):
    if not label['resolved']:
        return 'unresolved'
    require(label['observed'] != 0, 'resolved tie')
    return 'win' if label['observed'] < 0 else 'loss'


def removals(revision):
    """Pre-T35 exposure, by attempted case, not just the usable measurements."""
    sources = {panel: panel.lower() for panel in ('L4', 'L5', 'L6')}
    sources.update({panel: 't19/' + panel.lower() + 'g' for panel in ('L8', 'L9', 'L11')})
    seen, totals = set(), Counter()
    for panel in 'A L3 L4 L5 L6 L7 L8 L9 L11 L13 L14 L15'.split():
        labels = keyed(blob('4217e6083f9', 'graph/eval11/' + panel.lower() + '-labels.jsonl'))
        cases = {case: label for case, label in labels.items() if label['ga'] == 3 and label['natural'] > 1}
        if not cases:
            continue
        for label in cases.values():
            require(label['body'] not in seen, 'duplicate removal')
            seen.add(label['body'])
        if panel == 'L14':
            print(panel, 'no prior requests', len(cases), 'files', len({row['logic_file'] for row in cases.values()}))
            continue
        if panel == 'L3':
            reads = keyed(blob('8e3d962cbb2', 'graph/add11/ea-observed.jsonl'))
        else:
            reads = keyed(blob(revision, 'graph/attr11/' + sources[panel] + '-r.jsonl'))
        expected = {case for case, label in labels.items() if panel not in ('L8', 'L9', 'L11') or label['ga'] == 3}
        require(reads.keys() == expected, 'attempt roster: ' + panel)
        counts = Counter(attempted=len(cases))
        for case, label in cases.items():
            row = reads[case]
            if row['invalid']:
                continue
            if panel == 'L3':
                visits = row['paired']
                require(len(visits) == 6, 'L3 visit count')
                total = median(visit[0] + visit[1] for visit in visits)
                writes = median(visit[1] for visit in visits)
            else:
                total, _, writes = row['change'][:3]
            joint = writes < 0 and total > 0
            win = outcome(label) == 'win'
            counts.update(valid=1, writes_down=int(writes < 0), total_up=int(total > 0), joint=int(joint),
                          wins=int(win), joint_wins=int(win and joint))
        print(panel, dict(counts))
        totals.update(counts)
    print('GA3 removals', len(seen), 'pre-T35', dict(totals))


def score(rows):
    calls = Counter(outcome(label) for label, price in rows if price < 0)
    actual = Counter(outcome(label) for label, price in rows)
    return dict(bodies=len(rows), resolved=len(rows) - actual['unresolved'], wins=actual['win'], losses=actual['loss'],
                sign_hits=sum(label['resolved'] and label['observed'] * price > 0 for label, price in rows),
                predicted_gains=sum(calls.values()), gain_wins=calls['win'], gain_losses=calls['loss'],
                gain_unresolved=calls['unresolved'])


def partition(rows, reads, clocks, category):
    cases = {label['case']: label['observed'] for label, price in rows if outcome(label) == category}
    bills = {case: clocks[case]['bill'] for case in cases if clocks[case]['valid'] >= 4}
    traffic = {case: reads[case]['change'][0] for case in cases if not reads[case]['invalid']}
    gains = {case for case, bill in bills.items() if bill['full'] < 0}
    counts = dict(n=len(cases), profile=len(bills), profile_gains=len(gains),
                  same_sign=sum(bill['full'] * cases[case] > 0 for case, bill in bills.items()),
                  main_not_faster_on_profile_gain=sum(bills[case]['main'] >= 0 for case in gains),
                  ea_pairs=len(traffic), fewer_requests=sum(value < 0 for value in traffic.values()))
    for field, key in [('work', 'less_work'), ('service', 'better_service'), ('main', 'faster_main'),
                       ('post', 'post_saved')]:
        counts[key] = sum(bill[field] < 0 for bill in bills.values())
    if category == 'win':
        main = {case for case in gains if bills[case]['main'] < 0}
        work = {case for case in main if bills[case]['work'] < 0}
        service = {case for case in main if bills[case]['service'] < 0}
        require(work | service == main, 'unexplained gain')
        splits = [clocks[case]['split'] for case in gains if clocks[case]['both'] >= 4]
        counts.update(no_profile=len(cases) - len(bills), discordant=len(bills) - len(gains),
                      needs_post=len(gains - main), both_better=len(work & service),
                      work_only=len(work - service), service_only=len(service - work),
                      confirmed_r=len(gains & traffic.keys()), confirmed_less_ea=sum(traffic[case] < 0
                                                                                   for case in gains & traffic.keys()),
                      confirmed_split=len(splits), confirmed_faster_clock=sum(row['clock'] < 0 for row in splits),
                      confirmed_better_duty=sum(row['duty'] < 0 for row in splits))
    return counts


def check_groups(revision, prefix, groups, pooled):
    reads, clocks = [keyed(blob(revision, prefix + suffix + '.jsonl')) for suffix in ('r', 'c')]
    cases = {label['case'] for (cell, dtype), rows in groups.items() if dtype == 'all' for label, price in rows}
    require(reads.keys() == clocks.keys() == cases, 'counter coverage')
    for report in map(json.loads, blob(revision, prefix + 'mechanisms.jsonl').splitlines()):
        cell, dtype = report['cell'], report['dtype']
        rows = groups.pop((cell, dtype))
        require(report['bodies'] == len(rows), 'wrong sign roster')
        for category in ('win', 'loss', 'unresolved'):
            actual = partition(rows, reads, clocks, category)
            entry = report['signs'][category]
            for field, saved in [('profile', 'profile_n'), ('same_sign', 'matching'), ('n', 'n'),
                                 ('profile_gains', 'profile_gains')]:
                require(actual[field] == entry[saved], (prefix, cell, dtype, category, field))
            if dtype == 'all':
                pooled[cell][category].update(actual)
                if category == 'win':
                    print(prefix.split('/')[-1], cell, 'wins/profile gains', actual['n'], actual['same_sign'],
                          'work/service/both/post', *(actual[key] for key in
                                                     ('work_only', 'service_only', 'both_better', 'needs_post')))
    require(not groups, 'missing sign group')


def audit(revision, partial):
    frozen = blob(revision, EDIT + 'forecast.json')
    plans = json.loads(frozen)['predicted_delta']
    tree = revision + ':polymorphic-tensile/' + ROOT.rstrip('/')
    available = set(git('ls-tree', '--full-tree', '--name-only', tree).decode().splitlines())
    require('runs.jsonl' in available, 'missing acquisition index')
    pooled = defaultdict(lambda: defaultdict(Counter))
    scores, seen, bodies = {}, set(), set()
    directions, files, repeats, baseline = defaultdict(list), defaultdict(list), Counter(), []
    for key, plan in plans.items():
        panel, evidence = plan['panel'], plan['evidence']
        method = 'F2+GA3' if plan['ga'] == 2 else ('Fp8' if panel == 'L11' else 'Fp')
        path = 'graph/eval11/' + panel.lower() + '-'
        raw = blob(revision, plan['path'])
        require(sha(raw) == plan['sha256'], 'changed prediction')
        predictions = keyed(raw)
        labels = blob(evidence['reveal'], path + 'labels.jsonl')
        release = blob(evidence['reveal'], path + 'release.json')
        require(sha(labels) == evidence['hashes']['labels.jsonl'] and sha(release) == evidence['hashes']['release.json'],
                'changed reveal')
        prices = json.loads(release)['rows']
        groups = defaultdict(list)
        for case, label in keyed(labels).items():
            if label['ga'] != plan['ga']:
                continue
            forecast = predictions.pop(case)
            price = prices[case][method]
            require(case not in seen and label['body'] not in bodies and price == forecast['delta_pct'][method] and
                    all(forecast[field] == label[field] for field in ('ga', 'natural', 'parts')), 'roster or arm')
            seen.add(case)
            bodies.add(label['body'])
            cell = f"GA{label['ga']}/" + ('add' if label['natural'] == 1 else 'remove')
            directions[cell].append((label, price))
            require(prices[case]['F0'] == forecast['delta_pct']['F0'], 'F0 drift')
            baseline.append((label, prices[case]['F0']))
            if key == 'L8A':
                files[label['logic_file']].append((label, price))
            if outcome(label) == 'win':
                repeats[label['repeat'] is not None, label['confirmed']] += 1
            for dtype in ('all', forecast['dtype']):
                groups[cell, dtype].append((label, price))
        require(not predictions and {cell: len(rows) for (cell, dtype), rows in groups.items() if dtype == 'all'}
                == plan['groups'], 'prediction coverage')
        for cell in plan['groups']:
            scores[panel + '/' + cell] = score(groups[cell, 'all'])
            print(panel, cell, method, scores[panel + '/' + cell])
        if partial and key.lower() + '-mechanisms.jsonl' not in available:
            print(key, 'no profile table yet')
            continue
        check_groups(revision, ROOT + key.lower() + '-', groups, pooled)
    totals = Counter()
    for row in scores.values():
        totals.update(row)
    require(totals['bodies'] == len(seen) == 4716, 'T19 support')
    print('T19 adopted mix timing signs', dict(totals))
    print('T19 F0 alone', score(baseline))
    print('wins by (repeated, confirmed)', dict(repeats))
    for name, members in sorted([*directions.items(), *files.items()]):
        print(name, score(members))
    if partial:
        return
    atlas = json.loads(blob(revision, ROOT + 'atlas.json'))
    record = json.loads(blob(revision, EDIT + 'observed.json'))
    measured = record['measured_delta']
    require(atlas['forecast'] == sha(frozen) and atlas['sign_counts'] == pooled, 'atlas partition')
    require(measured['sign_score'] == dict(totals) and scores == {cell: row['sign_score']
            for cell, row in measured['cells'].items()}, 'graph score')
    require(measured['confirmed_win_partition'] == {cell: dict(row['win']) for cell, row in pooled.items()}, 'wins')
    for path, digest in record['evidence']['artifact_sha256'].items():
        require(sha(blob(revision, path)) == digest, path)
    print('T19 sealed record matches')


if __name__ == '__main__':
    require(len(sys.argv) >= 2 and sys.argv[2:] in ([], ['--partial'], ['--removals']), __doc__)
    if sys.argv[2:] == ['--removals']:
        removals(sys.argv[1])
    else:
        audit(sys.argv[1], bool(sys.argv[2:]))

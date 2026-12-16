#!/usr/bin/env python3
"""Usage: codex_review_influence.py CORE_REV PEER_REV [--floors]. Paired loss, no refit or model choice."""

import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import io
from math import expm1, isfinite, log1p
from statistics import median

from codex_review_corefolds import load
from codex_review_corev3 import ARMS, SUBSETS, Snapshot, audit, require
from codex_review_envelope import original, plan, scores
from codex_review_folds import shape
from codex_review_graphrows import audit as observed_rows


def gap(errors):
    model, zero = zip(*errors, strict=True)
    return median(model) - median(zero)


def signs(values):
    return '/'.join(map(str, (sum(value < 0 for value in values), values.count(0), sum(value > 0 for value in values))))


def compare(name, observations):
    buckets = defaultdict(list)
    for problem, truth, price in observations:
        require(len(problem) == 5 and all(problem) and isfinite(price) and isfinite(truth), (name, problem))
        buckets[problem].append((abs(price - truth), abs(truth)))
    by_problem = {key: [tuple(map(median, zip(*pairs, strict=True)))] for key, pairs in buckets.items()}
    require(len(by_problem) > 2, name)
    for label, groups in (('row', buckets), ('problem', by_problem)):
        errors = [pair for group in groups.values() for pair in group]
        diffs = [left - right for left, right in errors]
        deleted = [gap(pair for key, group in groups.items() if key != removed for pair in group) for removed in groups]
        print(name, label, len(errors), 'wtl', signs(diffs), 'gap', f'{gap(errors):+.7f}', 'delete', signs(deleted),
              f'[{min(deleted):+.7f},{max(deleted):+.7f}]')


def display(name, frame):
    raw = [100 * expm1(entry[1]) for entry in frame]
    counts = [sum(bool(entry[5]) for entry in frame), sum(bool(value) for value in raw)]
    for digits in (3, 6):
        printed = [float(f'{value:.{digits}f}') for value in raw]
        counts.extend([sum(bool(value) for value in printed), sum(abs(value) > .001 for value in printed)])
    print('display', name, 'active/net/3dp/3dp>.001/6dp/6dp>.001', *counts)


def floor_table(label, records):
    buckets = defaultdict(Counter)
    for key, measured, estimate, noise in records:
        require(all(map(isfinite, (measured, estimate))), label)
        for group in ('all', key):
            table = buckets[group]
            table.update(n=1, one=abs(estimate - measured) <= 1, zero_one=abs(measured) <= 1)
            if noise is not None:
                require(isfinite(noise) and noise >= 0, (label, noise))
                hit, null = abs(estimate - measured) <= noise, abs(measured) <= noise
                table.update(known=1, model=hit, zero=null, gained=hit and not null, lost=null and not hit)
    for group, counts in sorted(buckets.items()):
        require(counts['model'] - counts['zero'] == counts['gained'] - counts['lost'], (label, group))
        print(label, group, 'n/known/model/zero/gained/lost/1pp/zero1pp',
              *(counts[key] for key in ('n', 'known', 'model', 'zero', 'gained', 'lost', 'one', 'zero_one')))
    return buckets['all']


def selective(frame):
    from codex_review_gatefit import losses

    same = [entry for entry in frame.values() if entry[0]['family'] != 'kernel_substitution']
    active = [entry for entry in same if entry[5]]
    problems = {entry[0]['problem'] for entry in active}
    require((len(frame), len(same), len(active), len(problems)) == (893, 875, 118, 20), 'LOCO active support')
    expanded = [entry for entry in same if entry[0]['problem'] in problems]
    print('anchored rows/problems, gated/ordinary/zero by row and by problem')
    for label, entries in [('active', active), ('all on same problems', expanded)]:
        clean = [entry for entry in entries if 'null_failed' not in entry[0]['tags']]
        require({entry[0]['problem'] for entry in clean} == problems, (label, 'null-clean support'))
        print(label, *losses(entries))
        print(label, 'null-clean', *losses(clean))


def floors(snapshot, peer):
    from codex_review_overlap_scores import statistics
    from codex_review_scorecard import common_summary

    frames = defaultdict(dict)
    with redirect_stdout(io.StringIO()), load(snapshot) as model:
        rows, held = audit(snapshot, model, frames)
        gated = {'gated_structure': {mid: entry[1] for mid, entry in frames['loco', 'structure'].items()}}
        binding, data, observed, prices = common_summary(peer, rows, held, gated)
    selective(frames['loco', 'anchored'])
    members = [key for key, row in data.items() if row['scope'] == 'test']
    interval = floor_table('interval', ((data[key]['noise_kind'], observed[key], prices['interval'][key],
                                        float(data[key]['noise_pct']) if data[key]['noise_pct'] else None)
                                       for key in members))
    require((interval['n'], interval['known']) == (720, 706), 'peer noise support')
    methods = held | {'gated': {mid: entry[1] for mid, entry in frames['loco', 'anchored'].items()}}
    for arm, estimates in methods.items():
        table = floor_table(arm, ((row['noise_kind'] if row['floor'] else 'not-floor',
                                   float(row['meas_pct']), 100 * expm1(estimates[mid]),
                                   float(row['noise_pct']) if row['floor'] else None)
                                  for mid, row in rows.items() if row['usable']))
        require((table['n'], table['known']) == (893, 559), 'core noise support')
    availability, shared = Counter(), []
    for key, mid in binding.items():
        row = rows[mid]
        have = bool(data[key]['noise_pct']), row['floor']
        availability[have] += 1
        if all(have):
            shared.append(key)
    require(availability == {(True, True): 299, (True, False): 34}, availability)
    print('common noise availability (peer,core)', dict(availability))
    for label, estimates in prices.items():
        result = statistics(shared, data, observed, [estimates[key] for key in shared])
        print(label, 'shared rows/problems/rho/row log/problem log',
              *(result[field] for field in ('n', 'groups', 'rho', 'med_abs_log', 'problem_log')))
        if label == 'zero':
            continue
        for ruler in ('peer', 'core'):
            table = floor_table(label + '-common-' + ruler, (
                ('paired', observed[key], estimates[key],
                 float((data[key] if ruler == 'peer' else rows[binding[key]])['noise_pct'])) for key in shared))
            require(table['known'] == table['n'] == len(shared), (label, ruler))


def core(snapshot):
    frames = defaultdict(dict)
    with redirect_stdout(io.StringIO()), load(snapshot) as model:
        rows, _ = audit(snapshot, model, frames)
    axes = ['in_sample', 'loco'] + ['loso_' + key for key in SUBSETS]
    require(set(frames) == {(axis, arm) for axis in axes for arm in ARMS}, 'core frame coverage')
    members = {mid for mid, row in rows.items() if row['usable']}
    require(len(members) == 893, 'core support')
    for (axis, arm), records in sorted(frames.items()):
        require(records.keys() == members, (axis, arm))
        panel = list(records.values())
        display(axis + '/' + arm, panel)
        groups = {axis: panel}
        if axis == 'loco':
            groups['loco-clean-same'] = [entry for entry in panel if entry[0]['family'] != 'kernel_substitution'
                                         and 'null_failed' not in entry[0]['tags']]
        for group, entries in groups.items():
            for index, condition in ((1, 'gated'), (2, 'ordinary')):
                compare('/'.join((group, arm, condition)),
                        ((entry[0]['problem'], entry[0]['y'], entry[index]) for entry in entries))


def interval(snapshot):
    with redirect_stdout(io.StringIO()):
        data, _, _, _ = original(snapshot)
        points, _ = plan(snapshot, 'interval', data)
        observed = observed_rows(snapshot)
        scores(snapshot, data, observed, points, 'interval')
    test = [key for key, row in data.items() if row['scope'] == 'test']
    require(len(test) == 720 and len({shape(data[key]) for key in test}) == 91, 'interval support')
    compare('peer/interval', ((shape(data[key]), log1p(observed[key] / 100), log1p(points[key] / 100)) for key in test))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('peer')
    parser.add_argument('--floors', action='store_true', help='audit existing tolerances rather than influence')
    args = parser.parse_args()
    if args.floors:
        floors(Snapshot(args.core), Snapshot(args.peer))
    else:
        core(Snapshot(args.core))
        interval(Snapshot(args.peer))

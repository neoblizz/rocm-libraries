#!/usr/bin/env python3
"""Usage: codex_review_influence.py CORE_REV PEER_REV. Paired loss, no refit or model choice."""

import argparse
from collections import defaultdict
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
    args = parser.parse_args()
    core(Snapshot(args.core))
    interval(Snapshot(args.peer))

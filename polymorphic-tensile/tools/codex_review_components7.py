#!/usr/bin/env python3
"""Usage: tools/codex_review_components7.py PROBE_SHA [--constants SHA]. CPU-only paired split and fit."""

import argparse
from collections import Counter, defaultdict
from math import fsum
import re

import numpy as np

from codex_review_price7 import PROBE, features, frame, gates, review
from codex_review_split7 import (DESIGN, LANES, LOCAL, PRIMARY, S1, T0, authorization, commit_time,
                                 document, encode, envelope, git, images, prefix, require, revision, sha, stamp)


PROBE_ORDERS = ('012210', '120021', '201102', '210012', '102201', '021120')
TEST_ORDERS = ('0110', '1001') * 4
CLOCK = {PRIMARY: 2100, LOCAL: 2970}


def samples(lines, probe):
    orders = PROBE_ORDERS if probe else TEST_ORDERS
    direct, split, posts, skipped = 1, 1, 1, 0
    events, enqueues, blocks = [], [], []
    for block, order in enumerate(orders):
        group = [[] for _ in range(len(order) // 2)]
        for slot, symbol in enumerate(order):
            arm = int(symbol)
            direct += 52 * (arm == 0)
            split += 52 * (arm != 0)
            posts += 52 * (arm == len(group) - 1)
            skipped += 52 * (probe and arm == 1)
            header = f"{'COMP' if probe else 'SLOT'} {block} {slot} {arm} 48 "
            header += f'{direct} {split} {posts} {skipped}' if probe else (f'{split} {posts}' if arm else f'{direct} 0')
            match = re.fullmatch(header + r' ((?:0|[1-9][0-9]*)\.[0-9]{9})' * 2, next(lines))
            require(match, 'incorrect dispatch order, repeats or launch counts')
            event, host = map(float, match.groups())
            require(0 < event < 1e6 and 0 < host < 1e6, 'timing value')
            events.append(event)
            enqueues.append(host)
            group[arm].append(event)
        blocks.append(group)
    require(list(lines) == [f'END {direct} 0 {split} {posts} {skipped}'], 'partial or extra repeat')
    return dict(blocks=blocks, host_slots=enqueues), max(fsum(events), fsum(enqueues)) * 48 / 1e6


def measured(panel, row, item, gate):
    end = item['end']
    record, lines = prefix(panel, row, end)
    require('refused' not in record and encode(record) == encode({key: gate[key] for key in record}), 'endpoint drift')
    for _, kernel, payload in images(panel, row):
        require(next(lines) == kernel and next(lines) == payload, 'timed packet drift')
    result, minimum = samples(lines, row['role'] == 'probe')
    require(stamp(end['ended_utc']) - stamp(end['launched_utc']) >= minimum, 'impossible timing')
    return result | dict(attempt_sha256=sha(encode(item)))


def collect(role, at, freeze_pin, authorities):
    frozen = document(freeze_pin, role + '-freeze')
    review(role, freeze_pin)
    plan, gate = frame(role), gates(role, frozen['gate_pin'])
    permits, after = {}, {}
    for arch, (publication, decisions) in authorities.items():
        git('merge-base', '--is-ancestor', freeze_pin, publication)
        git('merge-base', '--is-ancestor', publication, at)
        permit = authorization(role, arch, publication, decisions, frozen['plan_sha256'])
        request = document(permit['code_pin'], role + '-' + arch + '-request')
        require(request == dict(stage=role, arch=arch, plan_sha256=frozen['plan_sha256'],
                                supplement_sha256=frozen['supplement_sha256'], freeze_sha256=sha(encode(frozen)))
                and permit['code_pin'] == decisions[-1][1] and sha(encode(frozen)) == permit['inputs'][role + '-freeze.json'],
                'wrong architecture, approval or forecast')
        permits[arch], after[arch] = permit, commit_time(publication)
    raw = document(at, role + '-raw')
    records = iter(raw)
    passed, refused, windows = {}, {}, {}
    runtime = document(freeze_pin, 'runtime')
    for lane, arch in LANES.items():
        previous = after[arch], 0
        for row in plan['rows']:
            case = row['id']
            if row['lane'] != lane or case not in frozen['forecasts']:
                continue
            count = 0
            while True:
                item = next(records)
                previous = envelope(item, previous, commit_time(at) + 1, plan['panels'][arch], row,
                                    permits[arch], runtime, count)
                windows.setdefault(lane, [item['end']['clock_brackets'][0]['workstation_start'], None])[1] = (
                    item['end']['clock_brackets'][1]['workstation_end'])
                if item['end']['state'] != 'busy':
                    break
                count += 1
            if item['end']['state'] == 'interfered':
                refused[case] = 'post-dispatch-interference'
            else:
                passed[case] = measured(plan['panels'][arch], row, item, gate['passed'][case])
    summary = dict(role=role, stage=role, plan_sha256=frozen['plan_sha256'], passed=passed, refused=refused,
                   attempts_sha256=sha(encode(raw)), permit_pin=','.join(dict.fromkeys(pin for pin, _ in authorities.values())),
                   permit_sha256={arch: sha(encode(permit)) for arch, permit in permits.items()})
    require(not list(records) and passed and set(frozen['forecasts']) == passed.keys() | refused.keys()
            and encode(summary) == encode(document(at, role)), 'coverage or archive mismatch')
    return summary, dict(windows=windows, states=Counter(item['end']['state'] for item in raw))


def coefficients(post, excess, extra_rounds, observed, residual):
    """Solve free-intercept least squares, projecting onto the relevant nonnegative face if needed."""
    centered = post - post.mean()
    slope = (observed @ centered) / (centered @ centered)
    intercept = observed.mean(axis=-1) - slope * post.mean()
    origin = (observed @ post) / (post @ post)
    fixed = np.maximum(0, np.where(slope < 0, observed.mean(axis=-1), intercept))
    reduction = np.maximum(0, np.where(intercept < 0, origin, slope))
    write = np.maximum(0, (residual @ excess) / (excess @ excess))
    result = {'F': fixed, 'R': reduction, 'W': write}
    if np.any(extra_rounds):
        result['round'] = np.maximum(0, (residual @ extra_rounds) / (extra_rounds @ extra_rounds))
    return result


def verify_folds(report, matched, predictors):
    def close(left, right):
        require(np.allclose(left, right, rtol=1e-11, atol=1e-9), 'pair or held-body estimate')

    uids = np.array([row['uid'] for row, *_ in matched])
    post = np.array([values[0] for _, values, _ in matched])
    main = np.array([values[0] for _, _, values in matched])
    for pair, (row, first, second) in zip(report['pairs'], matched, strict=True):
        require(all(pair[key] == row[key] for key in ('index', 'uid', 'level', 'parts', 'arch'))
                and pair['features'] == features(row), 'wrong paired unit')
        close([pair['u'], pair['v']], [first[0], second[0]])
    folds = report['leave_one_body_out']
    require(len(folds) == 2 and {fold['held_uid'] for fold in folds} == set(uids), 'body holdouts')
    for fold in folds:
        test = uids == fold['held_uid']
        train = ~test
        require(fold['training_uids'] == sorted(set(uids[train])), 'body leakage')
        rates = coefficients(*(values[train] for values in predictors), post[train], main[train])
        for name, rate in rates.items():
            close(fold['rates'][name], rate)
        costs = rates['F'] + rates['R'] * predictors[0][test]
        writes = rates['W'] * predictors[1][test]
        errors = fold['median_absolute_error']
        close(errors['post_error'], np.median(abs(costs - post[test])))
        close(errors['main_error'], np.median(abs(writes - main[test])))
        close(errors['zero_main_error'], np.median(abs(main[test])))


def fit(arch, measurements, draws=10000, report=None):
    plan = frame('probe')
    frozen = document(PROBE, 'probe-freeze')['forecasts']
    require(set(measurements) <= frozen.keys(), 'non-probe observations')
    pairs = defaultdict(dict)
    generator = np.random.default_rng(6106)
    for row in plan['rows']:
        case = row['id']
        if row['arch'] != arch or case not in measurements:
            continue
        extent = row['cell']['K']
        group = pairs[row['uid'], row['level']]
        require(row['role'] == 'probe' and extent in (512, 1024) and extent not in group, 'not a probe pair')
        samples = np.asarray(measurements[case]['blocks'])
        require(samples.shape == (6, 3, 2) and np.isfinite(samples).all() and samples.min() > 0, 'missing probe mirror')
        means = samples.mean(axis=2) * CLOCK[arch]
        differences = np.diff(means, axis=1)
        indices = generator.integers(6, size=(draws, 6))
        estimates = np.vstack((np.median(differences, axis=0), np.median(differences[indices], axis=1)))
        prior = frozen[case]['component_cycles']
        group[extent] = (row, estimates[:, 1], estimates[:, 0] - (prior['M'] - prior['D']))
    matched = []
    for group in pairs.values():
        if len(group) != 2:
            continue
        row, post_low, residual_low = group[512]
        high, post_high, residual_high = group[1024]
        require(all(row[key] == high[key] for key in ('uid', 'index', 'body', 'parts', 'tiles', 'slots', 'workspace'))
                and features(row) == features(high), 'unmatched probe pair')
        matched.append((row, (post_low + post_high) / 2, 2 * residual_low - residual_high))
    if (len(matched) < 4 or len({row['body'] for row, *_ in matched}) != 2 or
            {row['parts'] for row, *_ in matched} != {2, 4} or len({features(row)['post_bytes'] for row, *_ in matched}) < 2):
        return dict(pairs=len(matched), rates=None)
    predictors = [np.array([features(row)[key] for row, *_ in matched], dtype=float)
                  for key in ('post_bytes', 'excess_bytes', 'extra_rounds')]
    rates = coefficients(*predictors, np.stack([item[1] for item in matched], axis=-1),
                         np.stack([item[2] for item in matched], axis=-1))
    result = dict(pairs=len(matched), rates={name: float(value[0]) for name, value in rates.items()},
                  ci={name: np.percentile(value[1:], [2.5, 97.5]).tolist() for name, value in rates.items()})
    if report is not None:
        require(report['rates']['arch'] == arch and report['refusal'] is None and not report['incomplete_pairs']
                and report['reference_cycles_per_us'] == CLOCK[arch] and set(report['rates']) == set(rates) | {'arch'}
                and set(report['ci95']) == set(rates), 'rate scope')
        for name in rates:
            require(np.allclose([report['rates'][name], *report['ci95'][name]],
                                [result['rates'][name], *result['ci'][name]], rtol=1e-11, atol=1e-15), 'rate or interval')
        verify_folds(report, matched, predictors)
    return result


def probe_authorizations():
    steps = [('probe', DESIGN, T0), ('supplement', revision(S1), '2026-12-17T12:23:27Z')]
    return {LOCAL: (revision('cc190899476'), steps + [('acquisition', revision(PROBE), '2026-12-17T12:29:11Z')]),
            PRIMARY: (revision('9bde59ab650'), steps + [('acquisition', revision('bb6f1d2afab'), '2026-12-17T12:30:48Z')])}


def test_authorizations():
    steps = [('panel', DESIGN, T0), ('supplement', revision(S1), '2026-12-17T12:23:27Z'),
             ('constants', revision('b04e7717bee'), '2026-12-17T12:38:31Z'),
             ('freeze', revision('b34ec47cc06'), '2026-12-17T12:46:03Z')]
    return {arch: (revision('8134bd85bca'), steps) for arch in (LOCAL, PRIMARY)}


def probe(at, constants=None):
    receipt = revision(at)
    summary, audit = collect('probe', receipt, revision(PROBE), probe_authorizations())
    reports = {}
    if constants:
        git('merge-base', '--is-ancestor', receipt, revision(constants))
        doc = document(constants, 'constants')
        require(doc['freeze'] == revision(PROBE) and doc['pre_sha256'] == sha(encode(document(PROBE, 'probe-freeze')))
                and doc['probe_pin'] == receipt and doc['probe_sha256'] == sha(encode(summary)) and doc['seed'] == 6106
                and doc['resamples'] == 10000 and not doc['refused'] and set(doc['arches']) == set(CLOCK), 'fit inputs')
        reports = doc['arches']
        audit['constants'] = sha(encode(doc))
    return dict(**audit, fits={arch: fit(arch, summary['passed'], report=reports.get(arch)) for arch in (PRIMARY, LOCAL)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('probe')
    parser.add_argument('--constants')
    args = parser.parse_args()
    print(encode(probe(args.probe, args.constants)).decode(), end='')

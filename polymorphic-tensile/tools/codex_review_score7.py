#!/usr/bin/env python3
"""Usage: tools/codex_review_score7.py TEST_RAW_SHA [--scores SHA]. Independent CPU split-cost replay."""

import argparse
from collections import Counter
from math import isclose, isfinite

import numpy as np
from scipy.stats import rankdata

from codex_review_components7 import TEST_ORDERS, collect, test_authorizations
from codex_review_price7 import LOCAL, PRIMARY, blob, document, encode, frame, gates, git, parse, require, revision, sha
from codex_review_score6 import paired


FREEZE = 'b34ec47cc06'
COST = 'ext+cost'
SCOPES = ('uid', 'problem')


def compare(expected, actual, path='result'):
    if isinstance(expected, dict):
        require(type(actual) is dict and actual.keys() == expected.keys(), path + ' fields')
        for name, value in expected.items():
            compare(value, actual[name], path + '/' + str(name))
    elif isinstance(expected, list):
        require(type(actual) is list and len(actual) == len(expected), path + ' length')
        for index, value in enumerate(expected):
            compare(value, actual[index], path + '/' + str(index))
    elif isinstance(expected, float):
        require(type(actual) in (int, float) and isfinite(expected) and isclose(expected, actual, rel_tol=1e-11,
                abs_tol=1e-11), f'{path} {expected} vs {actual}')
    else:
        require(type(expected) is type(actual) and actual == expected, path + ' mismatch')


def observations(entry):
    events = np.asarray(entry['blocks'])
    result = paired(entry['blocks'])
    elapsed = [events[block, int(label), slot // 2] for block, order in enumerate(TEST_ORDERS)
               for slot, label in enumerate(order)]
    host = np.asarray(entry['host_slots']) / elapsed
    means = events.mean(axis=2)
    return dict(observed=result['observed'], floor=result['floor'], sd_pp=result['sd'],
                mirror_pp=(100 * np.median(np.ptp(events, axis=2) / means, axis=0)).tolist(),
                ratios=(means[:, 1] / means[:, 0]).tolist(), median_us=np.median(means, axis=0).tolist(),
                host_over_event_max=float(host.max()), host_at_least_event=int((host >= 1).sum()),
                attempt_sha256=entry['attempt_sha256'])


def reconstruct(receipts, frozen):
    rows = []
    captures = gates('test', frozen['gate_pin'])['passed']
    for row in frame('test')['rows']:
        case = row['id']
        key = {name: row[name] for name in ('id', 'arch', 'uid', 'index', 'body', 'symbol', 'lane', 'source', 'problem',
                                             'stratum', 'exact', 'parts', 'tiles', 'slots')}
        key.update(frozen['support'][case], gate_sha256=captures.get(case, {}).get('attempt_sha256'),
                   prices=frozen['forecasts'].get(case, {}).get('delta_pct'))
        if case in receipts['passed']:
            require(case in captures and key['prices'] is not None, 'unpriced test')
            key.update(observations(receipts['passed'][case]))
        elif case in frozen['refused']:
            key.update(refused_at='forecast' if case in captures else 'gate', reason=frozen['refused'][case])
        else:
            key.update(refused_at='timing', reason=receipts['refused'][case])
        rows.append(key)
    require(len(rows) == len({row['id'] for row in rows}) == 151 and len(receipts['passed']) ==
            len({row['attempt_sha256'] for row in rows if 'observed' in row}), 'test set')
    return rows


def interval(values, nullable=False):
    defined = np.isfinite(values[1:])
    samples = values[1:][defined]
    require(nullable or (defined.all() and np.isfinite(values[0])), 'nonfinite statistic')
    summary = dict(estimate=float(values[0]) if np.isfinite(values[0]) else None,
                   ci95=np.percentile(samples, [2.5, 97.5]).tolist() if len(samples) else None)
    if nullable:
        summary['defined_draws'] = len(samples)
    return summary


def ratio(numerator, denominator):
    return np.divide(numerator, denominator, where=denominator > 0, out=np.full(len(denominator), np.nan))


def population(rows, unit, seed=6106, draws=10000):
    """Explicitly expand every resampled cluster, including ties and unequal size, instead of weighting rows."""
    require(unit in SCOPES and rows and len({row['problem'] for row in rows}) == len(rows)
            and len({row['arch'] for row in rows}) == 1, 'panel')
    uids, membership = np.unique([row['uid'] for row in rows], return_inverse=True)
    clusters = [np.flatnonzero(membership == index) for index in range(len(uids))]
    sizes = np.array(list(map(len, clusters)))
    methods = sorted(rows[0]['prices'])
    require({'zero', 'stock', 'ext', COST} <= set(methods) and all(row['uid'] and row['problem'] and
            sorted(row['prices']) == methods and not row['prices']['zero'] for row in rows), 'forecast support')
    generator = np.random.default_rng(seed)
    ids = np.vstack((np.arange(len(uids)), generator.integers(len(uids), size=(draws, len(uids)))))
    if unit == 'problem':
        width = sizes[ids].sum(axis=1)
        lookup = np.array([np.pad(group, (0, sizes.max() - len(group)), constant_values=-1) for group in clusters])
        expanded = lookup[ids].reshape(len(ids), -1)
        indices = []
        for size in np.unique(width):
            position = np.flatnonzero(width == size)
            subset = expanded[position]
            indices.append((position, subset[subset >= 0].reshape(len(position), size)))
    else:
        indices = [(np.arange(len(ids)), ids)]

    def fold(values, reducer=np.median):
        if unit == 'uid':
            return np.array([reducer(values[group]) for group in clusters])
        return values

    def sample(values, reducer=np.median):
        table = fold(values, reducer)
        output = np.empty(len(ids))
        for position, order in indices:
            output[position] = reducer(table[order], axis=1)
        return output

    def proportion(flags):
        return interval(sample(flags, np.mean))

    def conditional(eligible, hits):
        matched = eligible & hits
        return dict(**interval(ratio(sample(matched, np.mean), sample(eligible, np.mean)), True),
                    hit_mass=float(fold(matched, np.mean).sum()), eligible_mass=float(fold(eligible, np.mean).sum()))

    observed, floor = np.array([(row['observed'], row['floor']) for row in rows]).T
    require(np.isfinite(observed).all() and np.isfinite(floor).all() and observed.min() > -100 and floor.min() >= 0,
            'changes or floor')
    sign, size = abs(observed) > floor, abs(observed) > 2 * floor

    def rank(predicted):
        left, right = fold(observed), fold(predicted)
        output = np.full(len(ids), np.nan)
        if np.ptp(left) and np.ptp(right):
            for position, order in indices:
                first, second = [rankdata(data[order], axis=1) - (order.shape[1] + 1) / 2 for data in (left, right)]
                output[position] = ratio((first * second).sum(axis=1),
                                         np.linalg.norm(first, axis=1) * np.linalg.norm(second, axis=1))
        return interval(output, True)

    models, distributions = {}, {}
    for method in methods:
        prediction = np.array([row['prices'][method] for row in rows])
        require(np.isfinite(prediction).all() and prediction.min() > -100, 'bad price')
        signed, unsigned = prediction - observed, abs(prediction) - abs(observed)
        log_error = np.log((100 + prediction) / (100 + observed))
        distributions[method] = dict(loss=sample(abs(log_error)), signed_change_mae_pp=sample(abs(signed)),
                                     absolute_size_mae_pp=sample(abs(unsigned)))
        models[method] = {name: interval(values) for name, values in distributions[method].items()}
        models[method].update(predicted=interval(sample(prediction)), bias_pp=interval(sample(signed)),
            bias_log=interval(sample(log_error)), size_bias_pp=interval(sample(unsigned)), rank=rank(prediction),
            sign_accuracy=conditional(sign, prediction * observed > 0), predicted_speedups=proportion(prediction < 0),
            forecast_resolved=proportion(abs(prediction) > floor), signed_within_floor=conditional(size, abs(signed) <= floor),
            absolute_within_floor=conditional(size, abs(unsigned) <= floor), signed_within_floor_all=proportion(abs(signed) <= floor),
            absolute_within_floor_all=proportion(abs(unsigned) <= floor))
    for method, values in distributions.items():
        for control in ('zero', 'ext'):
            models[method]['vs_' + control] = {key: interval(column - distributions[control][key])
                                                for key, column in values.items()}
    return dict(count=len(fold(observed)), clusters=len(uids), observed=interval(sample(observed)),
                floor=interval(sample(floor)), speedups=proportion(observed < -floor), sign_resolved=proportion(sign),
                size_resolved=proportion(size), models=models)


def group(rows):
    kept = [row for row in rows if 'observed' in row]
    result = dict(assigned=len(rows), assigned_uids=len({row['uid'] for row in rows}), complete=len(kept),
                  refused=dict(Counter(row['refused_at'] for row in rows if 'refused_at' in row)))
    if kept:
        result.update({unit: population(kept, unit) for unit in SCOPES})
    return result


def cuts(rows, arch):
    all_rows = [row for row in rows if row['arch'] == arch]
    transfer = [row for row in all_rows if not row['exact']]
    groups = dict(transfer=group(transfer), exact=group([row for row in all_rows if row['exact']]))
    for field in ('stratum', 'layout', 'extrapolated'):
        for value in sorted({row[field] for row in transfer}):
            label = ('extrapolated' if value else 'inside') if field == 'extrapolated' else value
            groups[label] = group([row for row in transfer if row[field] == value])
    return groups


def verdict(primary):
    model = primary['uid']['models'][COST]
    first, second = model['vs_zero']['loss'], model['vs_ext']['loss']
    success = first['ci95'][1] < 0
    return dict(H1=dict(**first, passed=success), H2=dict(**second, confirmatory=success,
                passed=success and second['ci95'][1] < 0))


def endpoint_diagnostic(rows, frozen):
    result = {}
    for stratum in ('long4', 'bridge2', 'near2'):
        sample = [row for row in rows if row['arch'] == PRIMARY and not row['exact'] and
                  row['stratum'] == stratum and 'observed' in row]
        result[stratum] = {}
        for arm, side, method in ((0, 'before', 'ext'), (1, 'after', COST)):
            ratios = np.array([frozen['forecasts'][row['id']][side]['cycles'][method] /
                               (2100 * row['median_us'][arm]) for row in sample])
            result[stratum][side] = dict(n=len(ratios), ratio_p10_median_p90=np.percentile(ratios, [10, 50, 90]).tolist(),
                                         median_abs_relative_error=float(np.median(abs(ratios - 1))),
                                         within_four_percent=int((abs(ratios - 1) <= .04).sum()))
    return result


def check_edit(publication, report, rows, decisions):
    location = 'graph/edits/codex-splitcost-test'
    frozen = parse(blob(FREEZE, location + '-freeze.json'))
    after = parse(blob(publication, location + '.json'))
    require(after['forecast_pin'] == report['freeze'] and after['archive_pin'] == report['test_pin']
            and after['hypotheses'] == report['hypotheses'], 'graph pins')
    require(all(after[name] == frozen[name] for name in ('nodes', 'edges', 'ops', 'base', 'pattern', 'regime')),
            'changed graph path')
    expected = frozen['evidence'] | {location + '-freeze.json': sha(encode(frozen)),
        'graph/splitcost/scores.json': sha(encode(report)), 'graph/splitcost/test-raw.json': report['test_raw_sha256'],
        'graph/splitcost/test.json': report['test_sha256']}
    require(after['evidence'] == expected and all(sha(blob(publication, name)) == digest for name, digest in expected.items()),
            'graph evidence')
    for before, row, measured in zip(frozen['rows'], rows, after['rows'], strict=True):
        require(row['id'] == before['id'] and row['prices'] == before['predicted_delta_pct'], 'different row')
        linked = dict(before, symbol=row['symbol'], gate_sha256=row['gate_sha256'])
        if 'refused_at' in row:
            linked.update(refused_at=row['refused_at'], refusal=row['reason'])
        else:
            actual, predicted = row['observed'], row['prices'][COST]
            linked.update(measured_delta_pct=actual, sd_pp=row['sd_pp'], floor_pp=row['floor'],
                          sign_resolved=abs(actual) > row['floor'], size_resolved=abs(actual) > 2 * row['floor'],
                          signed_error_pp=predicted - actual, size_error_pp=abs(predicted) - abs(actual),
                          attempt_sha256=row['attempt_sha256'])
        compare(linked, measured, 'graph/' + row['id'])
    recovery = after['recovery']
    require(recovery['enabled_by_default'] is False and recovery['beats_ext'] is decisions['H2']['passed']
            and recovery['candidate_price'] == (COST if decisions['H1']['passed'] else None), 'overclaim')
    return sha(encode(after))


def replay(at, scores=None):
    raw, freeze = revision(at), revision(FREEZE)
    receipts, audit = collect('test', raw, freeze, test_authorizations())
    frozen = document(freeze, 'test-freeze')
    rows = reconstruct(receipts, frozen)
    groups = {arch: cuts(rows, arch) for arch in (PRIMARY, LOCAL)}
    decisions = verdict(groups[PRIMARY]['transfer'])
    if scores:
        publication = revision(scores)
        git('merge-base', '--is-ancestor', raw, publication)
        report = document(publication, 'scores')
        require(report['test_pin'] == raw and report['test_sha256'] == sha(encode(receipts))
                and report['test_raw_sha256'] == receipts['attempts_sha256'] and report['freeze'] == freeze
                and report['freeze_sha256'] == sha(encode(frozen)) and report['permits'] == receipts['permit_pin']
                and report['constants_pin'] == revision('b04e7717bee') and report['seed'] == 6106
                and report['resamples'] == 10000 and set(report['arches']) == set(groups), 'score provenance')
        compare(rows, report['rows'], 'scores/rows')
        compare(decisions, report['hypotheses'], 'scores/hypotheses')
        for arch, summaries in groups.items():
            compare(summaries, report['arches'][arch]['groups'], 'scores/' + arch)
        audit['score_sha256'] = sha(encode(report))
        audit['edit_sha256'] = check_edit(publication, report, rows, decisions)
    return dict(audit=audit, hypotheses=decisions, groups=groups, descriptive_endpoints=endpoint_diagnostic(rows, frozen))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw')
    parser.add_argument('--scores')
    args = parser.parse_args()
    output = replay(args.raw, args.scores)
    print(encode(output).decode(), end='')

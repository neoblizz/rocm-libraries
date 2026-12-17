#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.fit PROBE_ARCHIVE_PIN [--write]. No panel timings."""

import argparse
from collections import defaultdict
import math
from statistics import median

import numpy as np

from graph_origami.evidence import encode, git, publish, require, sha, verified
from graph_origami.score import bounds
from splitcost.audit import audit
from splitcost.inventory import EDITS, LOCAL, PRIMARY
from splitcost.model import cycles_per_us, features
from splitcost.prepare import published
from splitcost.protocol import EXTRA, OUT, PLAN, gates, read, stage_frame
from splitcost.register import graph
from splitcost.trace import ORDER


PRE = '0da9213644b1d0dc4ad06d936e0edbddf0c687e2'
PRE_HASH = '3339f3a78c8388534c67345d47d36e81cfbeeea1d49359394e04c44ff4b68929'
BYTE_FIELDS = ('dense_bytes', 'post_bytes', 'excess_bytes')
LABELS = ('F', 'R', 'W', 'round')


def summarize(row, forecast, measured):
    data = np.asarray(measured['blocks'], dtype=float)
    host = np.asarray(measured['host_slots'], dtype=float)
    require(data.shape == (6, 3, 2) and host.shape == (36,) and np.isfinite(data).all() and (data > 0).all()
            and np.isfinite(host).all() and (host > 0).all(), 'incomplete probe timing')
    events = [data[block, role, slot // 3] for block, order in enumerate(ORDER)
              for slot, role in enumerate(order + order[::-1])]
    means = data.mean(axis=2)
    direct, main, complete = means.T
    main_diff, post_diff = main - direct, complete - main
    factor = cycles_per_us(row['arch'])
    prior = forecast['component_cycles']
    require(forecast['features'] == features(row) and forecast['uid'] == row['uid'] and forecast['index'] == row['index']
            and forecast['body'] == row['body'] and prior['M'] == prior['C'] - forecast['after']['native_post'],
            'probe forecast identity or decomposition')
    paired = np.stack((factor * post_diff, factor * main_diff - (prior['M'] - prior['D'])), axis=1)
    info = dict(id=row['id'], uid=row['uid'], index=row['index'], level=row['level'], arch=row['arch'],
                parts=row['parts'], problem=row['problem'], depth=row['cell']['K'], features=features(row),
                medians_us=dict(zip('DMC', np.median(means, axis=0).tolist(), strict=True)),
                sd_us=dict(zip('DMC', means.std(axis=0, ddof=1).tolist(), strict=True)),
                mirror_pp=dict(zip('DMC', (100 * np.median(np.abs(data[:, :, 0] - data[:, :, 1]) / means,
                                                          axis=0)).tolist(), strict=True)),
                paired_sd_us=dict(post=float(post_diff.std(ddof=1)), main=float(main_diff.std(ddof=1))),
                paired_us=dict(post=float(np.median(post_diff)), main=float(np.median(main_diff))),
                main_residual_cycles=float(np.median(paired[:, 1])), post_cycles=float(np.median(paired[:, 0])),
                native_post_cycles=forecast['after']['native_post'],
                host_at_least_event=int(np.sum(host >= events)), host_over_event_max=float(np.max(host / events)),
                observed_pct=float(100 * (np.median(complete / direct) - 1)), predicted_pct=forecast['delta_pct'],
                attempt_sha256=measured['attempt_sha256'])
    return info, paired


def line(design, response):
    require(design.ndim == 1 and response.shape[-1] == design.size and design.size > 1
            and np.ptp(design) > 0 and (design > 0).all() and np.isfinite(design).all()
            and np.isfinite(response).all(), 'degenerate post regression')
    centered = design - design.mean()
    slope = np.maximum(0, np.sum(response * centered, axis=-1) / np.sum(centered ** 2))
    fixed = np.maximum(0, response.mean(axis=-1) - slope * design.mean())
    return fixed, np.where(fixed > 0, slope, through_zero(design, response))


def through_zero(design, response):
    require(design.ndim == 1 and design.size and response.shape[-1] == design.size
            and np.isfinite(response).all() and np.isfinite(design).all() and (design >= 0).all(), 'bad slope design')
    if not np.any(design):
        return None
    return np.maximum(0, np.sum(response * design, axis=-1) / np.sum(design ** 2))


def coefficients(pairs, post, excess):
    def vector(field):
        return np.array([pair['features'][field] for pair in pairs], dtype=float)

    fixed, read = line(vector('post_bytes'), post)
    write = through_zero(vector('excess_bytes'), excess)
    rounds = through_zero(vector('extra_rounds'), excess)
    return dict(zip(LABELS, (fixed, read, write, rounds), strict=True))


def targets(medians):
    return medians[..., 0].mean(axis=-1), 2 * medians[..., 0, 1] - medians[..., 1, 1]


def estimates(pairs, medians):
    result = coefficients(pairs, *targets(medians))
    return {key: None if value is None else float(value) for key, value in result.items()}


def leverage(pairs):
    post = [pair['features']['post_bytes'] for pair in pairs]
    main = [pair['features']['excess_bytes'] for pair in pairs]
    center = sum(post) / len(post)
    spread = sum((value - center) ** 2 for value in post)
    norm = sum(value ** 2 for value in main)
    for pair, read_bytes, write_bytes in zip(pairs, post, main, strict=True):
        pair['leverage'] = dict(post=1 / len(pairs) + (read_bytes - center) ** 2 / spread,
                                main=write_bytes ** 2 / norm)


def forecast_pair(pair, rates):
    design = pair['features']
    post = rates['F'] + rates['R'] * design['post_bytes']
    main = rates['W'] * design['excess_bytes']
    return dict(post=post, main=main, post_error=post - pair['u'], main_error=main - pair['v'],
                native_post_error=pair['native_post'] - pair['u'], zero_main_error=-pair['v'])


def held_body(pairs, medians):
    folds = []
    for uid in sorted({pair['uid'] for pair in pairs}):
        train = [index for index, pair in enumerate(pairs) if pair['uid'] != uid]
        subset = [pairs[index] for index in train]
        validation = [pair for pair in pairs if pair['uid'] == uid]
        if len({item['features']['post_bytes'] for item in subset}) < 2:
            folds.append(dict(held_uid=uid, rates=None, refused='insufficient post levels in training body'))
            continue
        rates = estimates(subset, medians[train])
        checks = [dict(level=pair['level'], **forecast_pair(pair, rates)) for pair in validation]
        errors = {name: median(abs(check[name]) for check in checks) for name in checks[0] if name.endswith('error')}
        folds.append(dict(held_uid=uid, training_uids=sorted({pair['uid'] for pair in subset}),
                          rates=rates, predictions=checks, median_absolute_error=errors))
    return folds


def enough(pairs):
    return (len(pairs) >= 4 and len({pair['uid'] for pair in pairs}) == 2 and {pair['parts'] for pair in pairs} == {2, 4}
            and all(len({item['features'][field] for item in pairs}) >= 2 for field in BYTE_FIELDS))


def fit(arch, pairs, blocks, seed, repetitions):
    require(all(item['arch'] == arch for item in pairs), 'mixed probe architectures')
    if not enough(pairs):
        return dict(rates=None, refusal='probe support rule')
    require(blocks.shape == (len(pairs), 2, 6, 2) and np.isfinite(blocks).all(), 'partial matched pair')
    medians = np.median(blocks, axis=2)
    post, excess = targets(medians)
    for pair, price, residual in zip(pairs, post, excess, strict=True):
        pair.update(u=float(price), v=float(residual))
    fitted = estimates(pairs, medians)
    leverage(pairs)
    for pair in pairs:
        pair['predicted'] = forecast_pair(pair, fitted)
    rng = np.random.default_rng(seed)
    samples = rng.integers(6, size=(len(pairs), 2, repetitions, 6)).transpose(2, 0, 1, 3)
    draws = np.take_along_axis(blocks[None], samples[..., None], axis=3)
    boot = coefficients(pairs, *targets(np.median(draws, axis=3)))
    intervals = {key: None if values is None else bounds(values) for key, values in boot.items()}
    require(all(value is None or (math.isfinite(value) and value >= 0) for value in fitted.values()), 'invalid fit')
    return dict(rates=dict(arch=arch, **fitted), ci95=intervals, refusal=None, leave_one_body_out=held_body(pairs, medians))


def coverage(design, tests):
    require(len({row['arch'] for row in tests}) == 1, 'mixed test support')
    support, outside = {}, defaultdict(list)
    if not design:
        return None
    for field in BYTE_FIELDS:
        probe = [features(row)[field] for row in design]
        low, high = min(probe), max(probe)
        values = [features(row)[field] for row in tests]
        for item, value in zip(tests, values, strict=True):
            if value < low or value > high:
                outside[item['id']].append(field + (':below' if value < low else ':above'))
        support[field] = dict(probe=[low, high], test=[min(values), max(values)],
                              below=sum(value < low for value in values), above=sum(value > high for value in values))
    return dict(ranges=support, cases=len(tests), extrapolated=len(outside), reasons=dict(outside))


def prior_errors(summaries, freeze):
    errors = defaultdict(list)
    for case, stats in summaries.items():
        forecast = freeze['forecasts'][case]
        predicted = forecast['predicted_us']
        observed = stats['medians_us']
        for role in 'DMC':
            errors['ext_' + role + '_us'].append(predicted[role] - observed[role])
        for role, endpoint in [('D', 'before'), ('C', 'after')]:
            stock = forecast[endpoint]['cycles']['stock'] / cycles_per_us(stats['arch'])
            errors['stock_' + role + '_us'].append(stock - observed[role])
        errors['ext_post_us'].append(predicted['C'] - predicted['M'] - stats['paired_us']['post'])
        for method in ('ext', 'stock'):
            errors[method + '_delta_pp'].append(stats['predicted_pct'][method] - stats['observed_pct'])
    return {name: dict(bias=median(values), mae_median=median(map(abs, values))) for name, values in errors.items()}


def architecture(frame, arch, freeze, record):
    rows = [row for row in frame['rows'] if row['arch'] == arch]
    probes = [row for row in rows if row['role'] == 'probe']
    by_key = defaultdict(dict)
    for row in probes:
        pair = by_key[row['uid'], row['level']]
        depth = row['cell']['K']
        require(depth not in pair and depth in (512, 1024), 'invalid probe K match')
        pair[depth] = row
    pairs, blocks, summaries, missing = [], [], {}, []
    complete = []
    for (uid, level), group in by_key.items():
        short, long = group[512], group[1024]
        require(features(short) == features(long) and short['parts'] == long['parts']
                and short['body'] == long['body'] and short['source'] == long['source'], 'pair mismatch')
        trial = []
        for row in (short, long):
            case = row['id']
            if case in record['passed']:
                summaries[case], differences = summarize(row, freeze['forecasts'][case], record['passed'][case])
                trial.append(differences)
        keys = [short['id'], long['id']]
        if len(trial) != 2:
            missing.append(keys)
            continue
        complete.append(short)
        pairs.append(dict(arch=arch, uid=uid, index=short['index'], level=level, parts=short['parts'], ids=keys,
                          features=features(short), native_post=median(summaries[key]['native_post_cycles'] for key in keys)))
        blocks.append(trial)
    result = fit(arch, pairs, np.asarray(blocks), frame['seed'], frame['resamples'])
    ranges = {}
    for name, design in [('C2', [row for row in probes if row['level'] in (0, 1, 2)]), ('admitted', complete)]:
        ranges[name] = {group: coverage(design, [row for row in rows if row['role'] == 'test' and row['exact'] == exact])
                        for group, exact in [('transfer', False), ('exact', True)]}
    return dict(**result, reference_cycles_per_us=cycles_per_us(arch), probe_cases=summaries, pairs=pairs,
                layouts=sorted({row['layout'] for row in complete}), incomplete_pairs=missing, coverage=ranges,
                prior_prediction_minus_observed=prior_errors(summaries, freeze))


def document(pin, code_pin):
    published(pin, PRE)
    published(code_pin, pin)
    frame = stage_frame('probe')
    require(sha(verified(OUT / 'probe-freeze.json', PRE)) == PRE_HASH, 'pre-probe price changed')
    freeze = read(OUT / 'probe-freeze.json')
    require(freeze['role'] == 'probe' and freeze['constants_pin'] is None and freeze['gate_sha256'] ==
            sha(encode(gates('probe'))), 'invalid probe forecast')
    record = audit('probe', read(OUT / 'probe.json')['permit_pin'], at=pin)
    require(record['role'] == 'probe' and (record['passed'].keys() | record['refused'].keys()) ==
            freeze['forecasts'].keys(), 'incomplete or contaminated probe')
    output = {arch: architecture(frame, arch, freeze, record) for arch in (PRIMARY, LOCAL)}
    data = dict(schema='splitcost/constants/1', plan_sha256=PLAN, supplement_sha256=EXTRA, freeze=PRE,
                pre_sha256=PRE_HASH, probe_pin=pin, probe_sha256=sha(encode(record)), code_pin=code_pin,
                fit_sha256=sha(verified('tools/splitcost/fit.py', code_pin)), seed=frame['seed'],
                resamples=frame['resamples'], uncertainty='95% percentile over paired blocks conditional on design',
                units='F cycles, R and W cycles/byte, round cycles/extra round (descriptive only)',
                scope='probe-only; no test labels, no cross-architecture borrowing', arches=output,
                refused=record['refused'] | freeze['refused'])
    rows = []
    for row in frame['rows']:
        if row['role'] == 'probe':
            case = row['id']
            observation = output[row['arch']]['probe_cases'].get(case, {})
            rows.append({key: row[key] for key in ('id', 'uid', 'arch', 'index', 'parts', 'problem', 'source', 'edit')}
                        | dict(features=features(row), predicted_delta_pct=freeze['forecasts'].get(case, {}).get('delta_pct'),
                               measured_delta_pct=observation.get('observed_pct'), refused=data['refused'].get(case)))
    evidence = {'graph/splitcost/probe-freeze.json': PRE_HASH, 'graph/splitcost/probe.json': sha(encode(record)),
                'graph/splitcost/constants.json': sha(encode(data))}
    edit = graph('probe', evidence, rows) | dict(scope='calibration only; not out-of-sample evaluation',
                                                rates={arch: info['rates'] for arch, info in output.items()})
    return data, edit


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    path = OUT / 'constants.json'
    constants, edit = document(args.pin, git('rev-parse', 'HEAD') if args.write else read(path)['code_pin'])
    publish(path, encode(constants), args.write)
    publish(EDITS / 'codex-splitcost-probe.json', encode(edit), args.write)
    for arch, info in constants['arches'].items():
        print(arch, len(info['pairs']), info['rates'], info.get('ci95'))

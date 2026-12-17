#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m underfill.freeze [--write]. CPU only, no timing data."""

import argparse
from math import log

from graph_origami.evidence import ROOT, encode, publish, require, sha, verified
from splitcost.model import cycles_per_us
from underfill.cap import FLOOR, LOCAL, PRIMARY, curves, fit, probe_points
from underfill.design import EDITS, OUT, PLAN, ROOFS, UNCAPPED, edit, identity, plan, roofs, series
from underfill.model import stock_control
from underfill.protocol import PRIOR, REGISTRATION


ARMS = EDITS / 'codex-underfill-arms-freeze.json'
BOUNDS = OUT / 'bounds.json'
METHODS = ('stock', UNCAPPED)
PRECISION = 1.e-6


def pair_bound(before, after):
    require((before.share, before.peak) == (after.share, after.peak), 'different service domains')
    nominal = after.fair / before.fair
    low = after.fastest / before.fair
    high = after.fair / before.fastest

    def point(service):
        return service, log(before.price(service) / before.fair), log(after.price(service) / after.fair)

    left, right = point(before.share), point(before.peak)
    peak_shift = right[2] - right[1]
    attained = abs(peak_shift)
    outer = max(log(high / nominal), log(nominal / low))
    stack = [(left, right)]
    while stack:
        left, right = stack.pop()
        require(left[1] + 1.e-12 >= right[1] and left[2] + 1.e-12 >= right[2], 'non-monotone service')
        if max(left[2] - right[1], left[1] - right[2]) <= attained + PRECISION:
            continue
        middle = point((left[0] + right[0]) / 2)
        require(left[0] < middle[0] < right[0], 'cannot enclose common-service leverage')
        attained = max(attained, abs(middle[2] - middle[1]))
        stack.extend([(left, middle), (middle, right)])
    require(attained <= outer + 1.e-12, 'invalid outer bound')
    return dict(fair_ratio=nominal, independent_limits=[low, high], outer_abs_log=outer,
                peak_signed_log=peak_shift, common_max_abs_log=[attained, max(attained, min(outer, attained + PRECISION))],
                possible_sign_flip=low <= 1 <= high)


def bounds(frame, models):
    report = dict(schema='underfill/bounds/1', registration=REGISTRATION, plan_sha256=PLAN, roofs_sha256=ROOFS,
                  leverage_floor=FLOOR, common_precision=PRECISION, panel_role='bounds only; not forecasts', arches={})
    for arch in (PRIMARY, LOCAL):
        points = probe_points(frame, models, arch)
        levels = {key: item['leverage'] for key, item in points.items()}
        pairs = {}
        for row in frame['rows']:
            if row['arch'] != arch or row['role'] != 'panel':
                continue
            arms = models[row['id']]
            data = [dict(activity=arm.item['activity'], fair_cycles=arm.fair, peak_cycles=arm.fastest) for arm in arms]
            pairs[row['id']] = dict(arms=data, **pair_bound(*arms))
        summary = dict(min_probe=min(levels.values()), max_probe=max(levels.values()),
                       probe_sensitive=sum(value >= FLOOR for value in levels.values()),
                       l2_over_compute=sum(item['curve'].item['terms']['l2'] > item['curve'].item['terms']['compute']
                                           for item in points.values()),
                       max_outer=max(item['outer_abs_log'] for item in pairs.values()),
                       max_common=max(item['common_max_abs_log'][1] for item in pairs.values()),
                       outer_sensitive=sum(item['outer_abs_log'] >= FLOOR for item in pairs.values()),
                       common_sensitive=sum(item['common_max_abs_log'][0] >= FLOOR for item in pairs.values()),
                       possible_sign_flips=sum(item['possible_sign_flip'] for item in pairs.values()))
        require(len(levels) == 72 and len(pairs) == (36 if arch == PRIMARY else 18), 'incomplete bounds')
        print(arch, summary)
        report['arches'][arch] = dict(levels=levels, pairs=pairs, summary=summary)
    primary = report['arches'][PRIMARY]['summary']
    require(not primary['probe_sensitive'] and not primary['outer_sensitive'], 'revisit primary stop')
    report['item1_primary'] = dict(status='not identifiable on F1', service=None, H1=None, H2=None,
                                   reason='no level or pair has 0.02 log leverage; no cap timing or fit')
    local = probe_points(frame, models, LOCAL)
    stress = fit(local, {key: .9 * item['curve'].fastest / item['reference'] for key, item in local.items()})
    require(stress['stop'] == ['peak-boundary'], 'right censoring not detected')
    report['synthetic_only'] = {key: value for key, value in stress.items() if key != 'rows'}
    return report


def endpoint(curve, arch):
    cycles = {key: curve.item['cycles'][key] for key in METHODS}
    return dict(parts=curve.item['parts'], cycles=cycles, reference_us={key: value / cycles_per_us(arch)
                                                                     for key, value in cycles.items()},
                native_post=curve.item['native_post'], input_sha256=curve.item['input_sha256'])


def arms(frame, models, report):
    result = edit('arms-freeze')
    result.update(regime='item 2 only: gfx942 NN FP16 USO1, batch=1. Same F1 body; probe levels vs full or panel GSU edit.',
                  hypothesis='Unsplit vs split absolute attribution, descriptive; no cap or candidate selection',
                  method='max GRBM_GUI_ACTIVE over eight XCDs; sum dispatch maxima, compare with event separately',
                  reference_cycles_per_us=cycles_per_us(PRIMARY), zero='zero predicted change only; no arm price',
                  item1_primary=report['item1_primary'], registration=REGISTRATION,
                  probe_ops='vary M,N within fixed body and K; no split',
                  probe_path='M,N -> GRID_FILL -> active CUs -> TIME', stock=roofs()['stock'], extension=roofs()['extension'])
    result['evidence'].update({BOUNDS.relative_to(ROOT).as_posix(): sha(encode(report)),
                               'graph/edits/codex-underfill-probe-freeze.json': PRIOR,
                               'graph/splitcost/constants.json': roofs()['rates_sha256']})
    refs = {batch: rows[-1]['id'] for batch, rows in series(frame, PRIMARY).items()}
    for row in frame['rows']:
        if row['arch'] != PRIMARY:
            continue
        key = row['id']
        probe = row['role'] == 'probe'
        reference = refs[row['series']] if probe else key
        before = endpoint(models[reference][0], PRIMARY)
        after = endpoint(models[key][-1], PRIMARY)
        predicted = {name: 100 * (after['cycles'][name] / before['cycles'][name] - 1) for name in METHODS}
        result['rows'].append(identity(row) | dict(reference=reference, level=row.get('level'),
                             before=before, after=after, predicted_delta_pct=predicted | dict(zero=0),
                             measured_delta_pct=None))
    require(len(result['rows']) == 120, 'incomplete arm freeze')
    return result


def freeze(write=False):
    frame = plan()
    require(sha(verified(EDITS / 'codex-underfill-probe-freeze.json', REGISTRATION)) == PRIOR, 'prior drift')
    models = curves(frame)
    stock = stock_control()
    require(models.keys() == stock.keys(), 'wrong isolated stock scope')
    for key, entries in models.items():
        for curve, control in zip(entries, stock[key], strict=True):
            require(curve.item['input_sha256'] == control['input_sha256'] and control['effective_su'] == 0
                    and control['gsu'] == curve.item['parts'] and curve.item['cycles']['stock'] == control['cycles'],
                    'isolated stock mismatch')
    report = bounds(frame, models)
    publish(BOUNDS, encode(report), write)
    publish(ARMS, encode(arms(frame, models, report)), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    freeze(parser.parse_args().write)

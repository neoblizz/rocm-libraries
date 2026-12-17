#!/usr/bin/env python3
"""Usage: codex_review_struct_score4.py STRUCT_REV [--detail] [--controls] [--exact] [--p3] [--cut] — CPU reduction."""

import argparse
from collections import Counter
from contextlib import redirect_stdout
from dataclasses import dataclass, replace
from functools import cache
from io import StringIO
from itertools import combinations_with_replacement, groupby
import math
from statistics import median

from codex_review_cross4 import read
from codex_review_id4 import near, timeline
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap
from codex_review_struct_id4 import LOCKED, binding, drift
from codex_review_struct_panel4 import GRID, MAG, MODEL, TOPOLOGY, cell, registration
from codex_review_struct_trials4 import BATCHES, RAW, metrics, trials
from codex_review_structure4 import graphs, invoke


RESULTS = 'cc8990e3b50'
TEST = tuple(batch for batch in BATCHES if batch != 'id')
PANELS = ('cap', 'split', 'under', 'full', 'grid8', 'grid40', 'pooled')
NAMES = ('struct', 'zero', 'p3', 'no_idle', 'no_post', 'no_cold', 'no_reuse', 'cu_only', 'wgp_only')
REGISTERED = dict(seed=20261216, repeats=10000, sort=False)


@dataclass(frozen=True)
class Sample:
    label: str
    family: str
    pin: int
    problem: str
    groups: int
    prices: dict
    observed: dict
    motion: dict

    def member(self, panel):
        if panel == 'pooled':
            return True
        if panel == 'split':
            return self.family in ('full', 'under')
        if panel in ('grid8', 'grid40'):
            return self.family == 'under' and self.groups == int(panel[4:])
        require(panel in ('full', 'under', 'cap'), 'unknown family')
        return self.family == panel

    def contrast(self, model='struct', comparator='zero', scope='pooled', unit='problem'):
        key = self.problem if unit == 'problem' else str(self.pin)
        baseline = self.prices[comparator]
        forecast = self.prices[model] if self.member(scope) else baseline
        return Contrast(self.label, key, forecast, self.observed['delta_pct'], baseline)


def readout(source, detail=False):
    with redirect_stdout(StringIO()) as log:
        _, frozen = binding(source)
        paths = tuple(RAW + batch + '-' + stage + '.txt' for batch in TEST for stage in ('gate', 'measure'))
        timeline(source, ((RESULTS, paths),), start=LOCKED)
        data, sources = trials(source, TEST)
    if detail:
        print(log.getvalue().strip())
    require(all(report['commit'] == published('codex-struct', LOCKED).rev for report in sources.values()), 'run commit')
    require(list(data) == list(frozen['predictions']), 'forecast coverage or order')
    samples = []
    for label, entry in frozen['predictions'].items():
        require(entry['role'] == 'test' and entry['measured_delta'] is None, 'not prospective test')
        prediction = entry['prediction']
        prices = dict(struct=prediction['delta_pct'], zero=0., **prediction['controls_pct'])
        require(set(prices) == set(NAMES), 'missing or unexpected control')
        key = 'gfx1201|' + '|'.join(map(str, entry['problem']))
        sample = Sample(label, entry['family'], entry['index'], key, entry['arms'][0]['regime']['groups'],
                        prices, metrics(data[label]), drift(data[label]))
        require(sample.observed['retained'] == (max(sample.observed['null_pct']) <= 5), 'mask')
        samples.append(sample)
    require(len({sample.problem for sample in samples}) == len(samples) == 22 and
            len({sample.pin for sample in samples}) == 11, 'not the registered test population')
    return samples, sources


def scores(samples, model='struct', comparator='zero', scope='pooled', unit='problem', independent=False):
    rows = [sample.contrast(model, comparator, scope, unit) for sample in samples]
    result = bootstrap(rows, **({} if independent else REGISTERED))
    return dict(rows=len(rows), groups=result['problems'], rank=result['rho'], model=float(result['points'][1, 0]),
                baseline=float(result['points'][1, 1]), gap=float(result['gaps'][1]),
                interval=result['intervals'][1].tolist())


def point(samples, model, comparator, scope='pooled'):
    proposed, reference = zip(*(sample.contrast(model, comparator, scope).losses() for sample in samples))
    return median(proposed) - median(reference)


def deletions(samples, model='struct', comparator='zero', scope='pooled'):
    return {str(pin): point([sample for sample in samples if sample.pin != pin], model, comparator, scope)
            for pin in sorted({sample.pin for sample in samples})}


@cache
def enumerated(count):
    require(1 <= count <= 10, 'only small-sample enumeration')
    draws = []
    for positions in combinations_with_replacement(range(count), count):
        weight = math.factorial(count) // math.prod(math.factorial(len(list(group))) for _, group in groupby(positions))
        draws.append((positions, weight))
    require(sum(weight for _, weight in draws) == count**count, 'unaccounted draws')
    return draws


def exact_gap(samples, comparator, unit, model='struct'):
    groups = {}
    for sample in samples:
        contrast = sample.contrast(model=model, comparator=comparator, unit=unit)
        groups.setdefault(contrast.problem, []).append(contrast.losses())
    voting = [tuple(map(median, zip(*values))) for values in groups.values()]
    count = len(voting)
    mass = Counter()
    for positions, weight in enumerated(count):
        trial, reference = zip(*(voting[index] for index in positions))
        mass[median(trial) - median(reference)] += weight
    def quantile(numerator):
        weighted = 0
        for value, weight in sorted(mass.items()):
            weighted += weight
            if 40 * weighted >= numerator * count**count:
                return value
        raise ValueError('incomplete quantile')
    return quantile(1), quantile(39)


def exact_intervals(samples):
    directions = Counter()
    for panel in PANELS:
        cohort = [sample for sample in samples if sample.member(panel)]
        for unit in ('problem', 'pin'):
            count = len(cohort) if unit == 'problem' else len({sample.pin for sample in cohort})
            if count > 10:
                continue
            for comparator in ('zero', 'p3', 'no_cold'):
                interval = exact_gap(cohort, comparator, unit)
                random = scores(cohort, comparator=comparator, unit=unit)['interval']
                def sign(values):
                    return 'win' if values[1] < 0 else 'loss' if values[0] > 0 else 'unresolved'
                directions[sign(interval), sign(random)] += 1
                print('exact', panel, unit, count, comparator, *(round(value, 7) for value in interval),
                      sign(interval), 'draws', sign(random))
    print('exact vs 10000-draw classification', dict(directions))


def cases(samples, detail):
    counts = Counter()
    for sample in samples:
        result = sample.contrast()
        predicted, observed = [math.log1p(value / 100) for value in (result.predicted, result.measured)]
        loss, reference = result.losses()
        require((loss < reference) == (predicted * (2 * observed - predicted) > 0), 'loss sign identity')
        counts[sample.family, 'win'] += int(loss < reference)
        counts[sample.family, 'sign'] += int(predicted * observed > 0)
        floor = max(sample.observed['null_pct'])
        if abs(result.measured) <= floor:
            print('effect within larger null', sample.label, round(result.measured, 6), round(floor, 6))
        for first, second in [('abba', 'baab'), ('first', 'last')]:
            if sample.motion[first] * sample.motion[second] <= 0:
                print('order or drift disagreement', sample.label, first, second,
                      *(round(sample.motion[key], 6) for key in (first, second)))
        if detail:
            print(sample.label, 'effect, null, ABBA, BAAB, first 3, last 3, min, max',
                  *(round(value, 5) for value in (result.measured, floor, *sample.motion.values())))
    print('strict per-case gain and sign counts', dict(counts))


def pairs(samples):
    matched = {sample.label: sample for sample in samples if sample.member('grid8')}
    total = correct = 0
    for prefix in ('K1', 'K2', 'K3'):
        if not all(prefix + suffix in matched for suffix in 'sl'):
            continue
        short, long = [matched[prefix + suffix] for suffix in 'sl']
        require(short.pin == long.pin and short.problem.split('|')[:3] == long.problem.split('|')[:3]
                and int(short.problem.split('|')[3]) < int(long.problem.split('|')[3]), 'pair identity')
        actual = short.observed['delta_pct'] - long.observed['delta_pct']
        forecasts = [short.prices[key] - long.prices[key] for key in ('struct', 'no_cold', 'p3')]
        print(prefix, 'short minus long pp observed, structural, no cold, P3',
              *(round(value, 7) for value in [actual, *forecasts]))
        total += 1
        correct += int(actual * forecasts[0] > 0)
    require(total == 3 and len(matched) == 6, 'missing K pair')
    tier = scores(list(matched.values()), comparator='no_cold')
    print('K order correct', correct, '/', total, 'tier vs cut', formatted(tier))
    return total >= 2 and 2 * correct > total and tier['gap'] < 0


def formatted(score):
    values = (score['model'], score['baseline'], score['gap'], *score['interval'])
    return ' '.join(f'{value:+.7f}' for value in values)


def predecessor(samples):
    for name in PANELS:
        group = [sample for sample in samples if sample.member(name)]
        rows = [sample.contrast('p3') for sample in group]
        main = scores(group, model='p3')
        pin = scores(sorted(group, key=lambda sample: sample.pin), model='p3', unit='pin')
        independent = scores(group, model='p3', independent=True)
        omitted = deletions(group, model='p3')
        wins = sum(left < right for left, right in (row.losses() for row in rows))
        signs = sum(row.predicted * row.measured > 0 for row in rows)
        distinct = sum(row.predicted != 0. for row in rows)
        print('P3', name, 'nonzero, sign, strict wins', distinct, signs, wins, 'rank', round(main['rank'], 6),
              'vs zero', formatted(main), 'pin', formatted(pin), 'R0 CI and drop-one point range',
              *(round(value, 7) for value in (*independent['interval'], min(omitted.values()), max(omitted.values()))))


def fill_cut(source, samples, report=None):
    mag = published('graph-mag-2', MAG)
    pins, cases, _ = registration(source)
    stored = read(source, TOPOLOGY)['predictions']
    changed = []
    paired = []
    with graphs(mag) as (core, _, current, _, _):
        prices = {key: value['value'] for key, value in core.PRIOR_CONSTANTS.items()}
        prices.update(read(mag, MODEL)['p3_constants'])
        edges = current.v2['edges']
        cut = current.v2 | {'edges': [edge for edge in edges if edge['id'] != GRID]}
        require(len(cut['edges']) == len(edges) - 1, 'not one terminal cut')
        for sample in samples:
            record = stored[sample.label]
            base = cell(cases[sample.label], pins[sample.pin])
            ref = invoke(core, cut, prices, base, record['reference'])
            direct = invoke(core, cut, prices, ref['edited'], record['edit'])
            require(not ref['refusals'] and not direct['refusals'], 'unresolved graph')
            near(ref['delta_pct'], record['stale']['reference_pct'])
            near(direct['delta_pct'], record['stale']['recovery_pct'])
            near(sample.prices['p3'], record['published']['recovery_pct'])
            stale = record['stale']['recovery_pct']
            if report is not None:
                near(report['edits'][sample.label], dict(index=sample.pin, trigger=record['reference'],
                     edit=record['edit'], restored_pct=sample.prices['p3'], cut_pct=stale,
                     measured_delta=sample.observed['delta_pct']))
            if stale != sample.prices['p3']:
                changed.append(sample.label)
            paired.append(replace(sample, prices=sample.prices | {'stale': stale}))
    print('isolated cut changes', changed)
    require(changed == [sample.label for sample in samples if sample.member('under')], 'wrong exposure')
    if report is not None:
        require(changed == report['changed'] and set(PANELS) == report['panels'].keys(), 'cut or panel coverage')
    for name in PANELS:
        rows = [sample for sample in paired if sample.member(name)]
        pins = sorted(rows, key=lambda sample: sample.pin)
        cut_null = scores(rows, 'stale')
        restored = scores(rows, 'p3', 'stale')
        pin_null = scores(pins, 'stale', unit='pin')
        by_pin = scores(pins, 'p3', 'stale', unit='pin')
        if report is not None:
            for unit, base, effect in (('problems', cut_null, restored), ('equal_pin', pin_null, by_pin)):
                near(report['panels'][name][unit], dict(cut_vs_zero=base['gap'], cut_vs_zero_ci=base['interval'],
                     restored_vs_cut=effect['gap'], restored_vs_cut_ci=effect['interval']), name + '.' + unit)
        signs = sum(row.prices['stale'] * row.observed['delta_pct'] > 0 for row in rows)
        print('cut', name, 'correct signs', signs, 'vs zero', formatted(cut_null), 'pin', formatted(pin_null))
        print('restored minus cut', name, formatted(restored), 'pin', formatted(by_pin))
        if by_pin['groups'] <= 10:
            print('exact P3 vs zero', name, 'pin', *(round(value, 7) for value in exact_gap(rows, 'zero', 'pin', 'p3')))


def audit(samples, detail=False, controls=False):
    retained = [sample for sample in samples if sample.observed['retained']]
    require(retained == samples, 'primary and all-valid diverged; report separately')
    print('primary = all-valid, 22 distinct test problems')
    cases(samples, detail)
    cold = pairs(samples)
    panels = {}
    for panel in PANELS:
        cohort = [sample for sample in samples if sample.member(panel)]
        main = scores(cohort)
        check = scores(cohort, independent=True)
        pin = scores(cohort, unit='pin', independent=True)
        omitted = deletions(cohort)
        panels[panel] = (main, pin)
        print(panel, main['rows'], 'pins', pin['groups'], 'rho', round(main['rank'], 6), 'model zero gap CI',
              formatted(main), 'R0 CI', *(round(value, 7) for value in check['interval']))
        print('  pin', formatted(pin), 'without one pin', *(round(value, 7) for value in
              (min(omitted.values()), max(omitted.values()))))
        print('  vs P3', formatted(scores(cohort, comparator='p3')))
        if detail:
            print('  deleted', {key: round(value, 7) for key, value in omitted.items()})
        if controls:
            for alternative in NAMES[2:]:
                print(' ', alternative, 'vs zero', formatted(scores(cohort, model=alternative)),
                      'struct vs control', formatted(scores(cohort, comparator=alternative)))
    combined = panels['pooled'][0]['interval'][1] < 0 and all(panels[group][0]['gap'] <= 0 for group in ('cap', 'under', 'full'))
    print('combined', combined, 'tier', cold)
    for name in ('cap', 'under', 'full'):
        main, pin = panels[name]
        pooled = scores(samples, scope=name)
        under = name != 'under' or (cold and all(panels[grid][0]['gap'] < 0 for grid in ('grid8', 'grid40')))
        admitted = main['interval'][1] < 0 and pin['groups'] >= 2 and pin['gap'] < 0 and pooled['gap'] <= 0 and under
        print('scope', name, 'admitted', admitted, 'pooled vs zero', formatted(pooled),
              'vs P3', formatted(scores(samples, scope=name, comparator='p3')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--detail', action='store_true', help='show acquisition checks, order diagnostics and deletions')
    parser.add_argument('--controls', action='store_true', help='score all cuts, comparator and slot controls')
    parser.add_argument('--exact', action='store_true', help='small-frame exact discrete bootstrap vs draws')
    parser.add_argument('--p3', action='store_true', help='R63: scope of the corrected ungated P3 comparison')
    parser.add_argument('--cut', action='store_true', help='R64: retrospective terminal GRID_FILL attribution')
    options = parser.parse_args()
    target = published('codex-struct', options.revision)
    frame, _ = readout(target, options.detail)
    audit(frame, options.detail, options.controls)
    if options.exact:
        exact_intervals(frame)
    if options.p3:
        predecessor(frame)
    if options.cut:
        fill_cut(target, frame)

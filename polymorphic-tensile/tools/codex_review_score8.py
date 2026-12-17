#!/usr/bin/env python3
"""Usage: OPENBLAS_NUM_THREADS=1 python3 -BO tools/codex_review_score8.py. CPU replay of F7 from Git."""

from collections import Counter
from math import isclose, log, log1p
from statistics import mean, median, stdev

import numpy as np
from scipy.stats import rankdata

from codex_review_score7 import interval, ratio
from codex_review_underfill8 import (ARMS, BOUNDS, FREEZE, IDENTITY, PLAN, PRIMARY, batches, blob, edit, encode,
                                     observations, parse, probe_stats, read, require, sha)


SCORE = '03adceb4c42326369feb11ceb94d05808c6d3de9'
COST = 'ext+cost'
MODELS = ('stock', COST)
DRAWS, SEED = 10000, 7107


def spread(values):
    require(values and all(type(value) in (int, float) and 0 < value < float('inf') for value in values), 'bad sample')
    return dict(minimum=min(values), maximum=max(values), median=median(values))


def rates(record, position, forecast):
    probe = record['hot'] == 24
    blocks, levels = (7, 7) if probe else (8, 2)
    parts = 1 if probe or position == 0 else 2
    require(record['device']['arch'] == PRIMARY and record['device']['clock_khz'] == 2100000
            and record['hot'] in (24, 48) and 0 <= position < levels
            and len(record['blocks']) == len(record['busy']) == blocks
            and len(record['host_slots']) == 2 * levels * blocks
            and (forecast['parts'] == 1 if parts == 1 else forecast['parts'] in (2, 4)), 'not the registered arm')
    limits = [.5 * 2.1, 1.10 * 2.1]
    cycles, counter, event, times = [], [], [], []
    for timed, busy in zip(record['blocks'], record['busy'], strict=True):
        require(len(timed) == len(busy) == levels and len(timed[position]) == 2 and len(busy[position]) == parts,
                'partial block')
        first, last = timed[position]
        require(0 < first < 1e6 and 0 < last < 1e6, 'bad mirror pair')
        event.append(1000 * first)
        times.append(mean((first, last)))
        for dispatch in busy[position]:
            require(dispatch.keys() == {'cycles', 'ns'} and all(isinstance(value, int) and not isinstance(value, bool)
                    and value > 0 for value in dispatch.values()) and dispatch['cycles'] < 10**12, 'malformed dispatch')
        cycles.append([item['cycles'] for item in busy[position]])
        counter.append([item['ns'] for item in busy[position]])

    def quotient(numerators, denominators):
        return [value / length for value, length in zip(numerators, denominators, strict=True)]

    invalid, positions = [], []
    for offset, (counts, durations) in enumerate(zip(zip(*cycles, strict=True), zip(*counter, strict=True), strict=True)):
        measured = spread(quotient(counts, durations))
        passed = limits[0] <= measured['median'] <= limits[1]
        if not passed:
            invalid.append(f'dispatch-{offset}-busy-per-counter-ns')
        positions.append(dict(busy_cycles=spread(counts), counter_ns=spread(durations),
                              busy_per_counter_ns=measured, plausible=passed))
    totals, elapsed = list(map(sum, cycles)), list(map(sum, counter))
    per_event = quotient(totals, event)
    per_counter, scope = quotient(totals, elapsed), quotient(elapsed, event)
    require(all(isclose(rate, duty * replay, rel_tol=1e-12) for rate, duty, replay in
                zip(per_event, per_counter, scope, strict=True)), 'different time windows')
    if not limits[0] <= median(per_event) <= limits[1]:
        invalid.append('busy-per-event-ns')
    models = {}
    for method in MODELS:
        prediction = forecast['cycles'][method]
        require(prediction > 0 and forecast['reference_us'][method] == prediction / 2100, 'reference units')
        time_error = (prediction / 2100) / median(times)
        busy_error = None if invalid else prediction / median(totals)
        models[method] = dict(pred_over_event=time_error, abs_relative_time=abs(time_error - 1),
                              pred_over_busy=busy_error, abs_relative_busy=None if invalid else abs(busy_error - 1))
    return dict(models=models, parts=positions, limits=limits, invalid=invalid, identified=not invalid,
                busy_cycles=spread(totals), counter_ns=spread(elapsed), first_event_ns=spread(event),
                busy_per_counter_ns=spread(per_counter), busy_per_event_ns=spread(per_event),
                counter_over_event=spread(scope), observed_us=median(times), noise_sd_us=stdev(times))


def paired(record, row):
    before, after = [rates(record, arm, row[key]) for arm, key in enumerate(('before', 'after'))]
    contrasts = {method: {} for method in MODELS}
    for method in MODELS:
        left, right = before['models'][method], after['models'][method]
        for kind, unit in [('time', 'event'), ('busy', 'busy')]:
            valid = kind == 'time' or (before['identified'] and after['identified'])
            key = 'abs_relative_' + kind
            contrasts[method][kind] = left[key] - right[key] if valid else None
            key = 'pred_over_' + unit
            contrasts[method][kind + '_quotient'] = left[key] / right[key] if valid else None
    mirrors, ratios, ordered = [[], []], [], []
    for turn, block in enumerate(record['blocks']):
        base, split = map(mean, block)
        ratios.append(split / base)
        for arm, (first, second) in enumerate(block):
            mirrors[arm].append(abs(first - second) / mean((first, second)))
        first, second = block if turn % 2 == 0 else reversed(block)
        ordered.extend([first[0], *second, first[1]])
    noise = [100 * median(values) for values in mirrors]
    host = [elapsed / slot for elapsed, slot in zip(record['host_slots'], ordered, strict=True)]
    multi = any(state['cus'] < state['grid'] <= state['slots'] for state in row['activity'])
    return dict(base_arm=before, split_arm=after, paired_errors=contrasts, multiwave_within_slots=multi,
                measured_delta_pct=100 * (median(ratios) - 1), median_us=[before['observed_us'], after['observed_us']],
                ratios=ratios, noise_sd_pp=100 * stdev(ratios), mirror_pp=noise, floor=max(noise),
                host_over_event_max=max(host), host_at_least_event=sum(value >= 1 for value in host))


def reconstruct():
    raw = blob(FREEZE, 'graph/edits/codex-underfill-arms-freeze.json')
    require(sha(raw) == ARMS, 'forecast not fixed')
    frozen = parse(raw)
    plan = read(PLAN, 'plan')
    frame = [row for row in plan['rows'] if row['arch'] == PRIMARY]
    roster = {row['id']: row for row in frozen['rows']}
    require(len(frame) == len(roster) == len(frozen['rows']) == 120, 'partial or repeated forecast')
    for expected, row in zip(frame, frozen['rows'], strict=True):
        require(encode([row[key] for key in IDENTITY]) == encode([expected[key] for key in IDENTITY])
                and row['measured_delta_pct'] is None and row['predicted_delta_pct']['zero'] == 0, 'F1 identity')
        for method in MODELS:
            prediction = row['after']['cycles'][method] / row['before']['cycles'][method]
            require(row['predicted_delta_pct'][method] == 100 * (prediction - 1), 'wrong forecast sign or units')
    frozen.update(id='codex-underfill-arms', timing={})
    frozen['evidence']['graph/edits/codex-underfill-arms-freeze.json'] = ARMS
    for stage in ('probe', 'panel'):
        records, frozen['timing'][stage] = observations(stage, PRIMARY, SCORE)
        groups = batches(plan, PRIMARY, stage)
        require(not records['refused'] and records['passed'].keys() == groups.keys(), 'missing primary data')
        for batch, group in groups.items():
            record = records['passed'][batch]
            for index, item in enumerate(group):
                row = roster[item['id']]
                require(row['reference'] == group[-1]['id'] and row['level'] == item.get('level'), 'wrong reference')
                if stage == 'probe':
                    require(row['before'] == roster[row['reference']]['after'], 'wrong full control')
                    row.update(probe_stats(record['blocks'], index), base_arm=rates(record, index, row['after']))
                else:
                    row.update(paired(record, row))
    require(frozen['timing']['probe']['device'] == frozen['timing']['panel']['device'], 'device drift')
    return frozen


class Sample:
    """Expand each UID draw directly, preserving repeats and re-ranking ties in that draw."""

    def __init__(self, rows):
        require(rows and len({row['id'] for row in rows}) == len(rows), 'empty or duplicate support')
        self.rows = rows
        uids = sorted({row['uid'] for row in rows})
        self.count = len(uids)
        self.groups = [[index for index, row in enumerate(rows) if row['uid'] == uid] for uid in uids]
        generator = np.random.default_rng(SEED)
        self.indices = np.vstack([np.arange(self.count), generator.integers(self.count, size=(DRAWS, self.count))])

    def expand(self, values):
        require(len(values) == len(self.rows), 'partial vector')
        per_uid = np.array([median(values[index] for index in group) for group in self.groups])
        require(np.isfinite(per_uid).all(), 'nonfinite statistic')
        return per_uid[self.indices]

    def draws(self, values):
        return np.median(self.expand(values), axis=1)

    def stat(self, field):
        return interval(self.draws([field(row) for row in self.rows]))

    def correlation(self, first, second):
        left, right = [rankdata(self.expand(values), axis=1) - (self.count + 1) / 2 for values in (first, second)]
        normalizer = np.sqrt((left ** 2).sum(axis=1) * (right ** 2).sum(axis=1))
        return interval(ratio((left * right).sum(axis=1), normalizer), nullable=True)


def endpoints(rows, field):
    arms = [dict(row[field], uid=row['uid'], id=row['id']) for row in rows]
    all_times = Sample(arms)
    supported = [arm for arm in arms if arm['identified']]
    cycles = Sample(supported)
    result = dict(assigned=len(arms), observed=len(arms), identified=len(supported), time_uids=all_times.count,
                  busy_uids=cycles.count, models={})
    for metric in ('busy_per_event_ns', 'busy_per_counter_ns', 'counter_over_event'):
        result[metric] = all_times.stat(lambda arm: arm[metric]['median'])
    for method in MODELS:
        result['models'][method] = {}
        for key in ('pred_over_event', 'pred_over_busy', 'abs_relative_time', 'abs_relative_busy'):
            sample = cycles if key.endswith('busy') else all_times
            result['models'][method][key] = sample.stat(lambda arm: arm['models'][method][key])
    return result


def difference(rows, kind):
    support = [row for row in rows if kind == 'time' or row['base_arm']['identified'] and row['split_arm']['identified']]
    sample = Sample(support)
    complete = len(support) == len(rows)
    result = dict(complete=complete, pairs=len(support), uids=sample.count, models={})
    for method in MODELS:
        contrast = sample.stat(lambda row: row['paired_errors'][method][kind])
        relation = sample.stat(lambda row: row['paired_errors'][method][kind + '_quotient'])
        low, high = contrast['ci95']
        verdict = 'not identified'
        if complete and sample.count > 1:
            verdict = 'base' if low > 0 else 'split' if high < 0 else 'unresolved'
        result['models'][method] = dict(base_minus_split_abs_relative=contrast, relative_quotient=relation,
                                        larger_error=verdict)
    return result


def accuracy(rows):
    sample = Sample(rows)
    measured = np.array([row['measured_delta_pct'] for row in rows])
    floor = np.array([row['floor'] for row in rows])
    sign, size = abs(measured) > floor, abs(measured) > 2 * floor
    result = dict(assigned=len(rows), observed=len(rows), uids=sample.count, sign_resolved=int(sign.sum()),
                  size_resolved=int(size.sum()), sign_faster=int((measured < -floor).sum()),
                  floor_pp=interval(sample.draws(floor)), noise_sd_pp=sample.stat(lambda row: row['noise_sd_pp']),
                  change_pct=interval(sample.draws(measured)), models={})
    losses = {}
    for method in ('zero', *MODELS):
        predicted = np.array([row['predicted_delta_pct'][method] for row in rows])
        signed, absolute = abs(predicted - measured), abs(abs(predicted) - abs(measured))
        residual = np.array([log1p(price / 100) - log1p(time / 100) for price, time in zip(predicted, measured, strict=True)])
        losses[method] = sample.draws(abs(residual))
        result['models'][method] = dict(loss=interval(losses[method]), vs_zero=interval(losses[method] - losses['zero']),
            bias_log=interval(sample.draws(residual)), change_pct=interval(sample.draws(predicted)),
            spearman=sample.correlation(predicted, measured), signed_error_pp=interval(sample.draws(signed)),
            absolute_size_error_pp=interval(sample.draws(absolute)), sign_hits=int(((predicted * measured > 0) & sign).sum()),
            size_within_floor=int(((absolute <= floor) & size).sum()), size_within_floor_all=int((absolute <= floor).sum()),
            signed_within_floor=int(((signed <= floor) & size).sum()), signed_within_floor_all=int((signed <= floor).sum()))
    return result


def fill_check(probes):
    """Descriptive paired contrast, not a fitted correction or a substitute test."""
    index = {row['id']: row for row in probes}
    result = {}
    for level in range(6):
        sample = Sample([row for row in probes if row['level'] == level])
        active, = {row['activity'][0]['active'] for row in sample.rows}
        comparisons = {}
        for field in ('pred_over_busy', 'pred_over_event'):
            def arm_ratio(row):
                return row['base_arm']['models'][COST][field]

            comparisons[field] = sample.stat(lambda row: log(arm_ratio(row) / arm_ratio(index[row['reference']])))
        result[str(active)] = comparisons
    return result


def replay():
    graph = reconstruct()
    probes = [row for row in graph['rows'] if row['role'] == 'probe']
    pairs = [row for row in graph['rows'] if row['role'] == 'panel']
    require(len(probes) == 84 and len(pairs) == 36 and all(row['base_arm']['identified'] for row in graph['rows']),
            'base support changed')
    summary = dict(schema='underfill/score/1', arch=PRIMARY, descriptive=True, H1=None, H2=None, bounds_sha256=BOUNDS,
                   unit='uid', bootstrap_draws=DRAWS, seed=SEED, timing=graph['timing'], panel={}, probe={})
    for level in [*range(7), 'all']:
        subset = [row for row in probes if level == 'all' or row['level'] == level]
        summary['probe'][str(level)] = endpoints(subset, 'base_arm')
    cuts = {name: [row for row in pairs if row['stratum'] == name] for name in ('long4', 'bridge2', 'near2')}
    cuts.update(all=pairs, multiwave_within_slots=[row for row in pairs if row['multiwave_within_slots']],
                others=[row for row in pairs if not row['multiwave_within_slots']])
    for name, subset in cuts.items():
        measures = {arm: endpoints(subset, arm) for arm in ('base_arm', 'split_arm')}
        measures.update({unit: difference(subset, unit) for unit in ('time', 'busy')})
        summary['panel'][name] = dict(accuracy=accuracy(subset), endpoints=measures)
    graph['evidence']['graph/underfill/gfx942-score.json'] = sha(encode(summary))
    document, digest = edit(SCORE, 'arms')
    require(encode(graph['rows']) == encode(document['rows']), 'per-case observation or prediction mismatch')
    require(encode(summary) == encode(read(SCORE, 'gfx942-score')), 'F7 aggregation mismatch')
    require(encode(graph) == encode(document), 'F7 edit mismatch')
    cuts = {}
    for name, metrics in summary['panel'].items():
        stats, arms = metrics['accuracy'], metrics['endpoints']
        cuts[name] = dict(n=stats['observed'], uids=stats['uids'], complete_busy=arms['busy']['pairs'],
                          measured=stats['change_pct']['estimate'], predicted=stats['models'][COST]['change_pct']['estimate'],
                          loss_vs_zero=stats['models'][COST]['vs_zero'], time=arms['time']['models'][COST])
    return dict(sha256=sha(encode(summary)), graph_sha256=digest, cuts=cuts, paired_fill_logs=fill_check(probes),
                invalid=Counter(reason for row in pairs for reason in row['split_arm']['invalid']),
                host_max=max(row['host_over_event_max'] for row in pairs),
                sd_above_floor=sum(row['noise_sd_pp'] > row['floor'] for row in pairs),
                at_least_one_sd=sum(abs(row['measured_delta_pct']) >= row['noise_sd_pp'] for row in pairs))


if __name__ == '__main__':
    print(encode(replay()).decode(), end='')

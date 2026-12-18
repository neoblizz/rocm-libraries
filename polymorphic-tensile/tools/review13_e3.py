#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_e3.py --self-test (CPU only).

Independent statistics for 1d48cba7d55:E3.md and 82d6a777a24:F1–F7.
No product, scorer or worker imports. Input times are in microseconds.
"""

import argparse
from collections import Counter
from fractions import Fraction
from math import hypot, isfinite, log, sqrt
from random import Random
from statistics import median


def require(condition, message):
    if not condition:
        raise ValueError(message)


def positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def interval(event):
    start, end = event['start_ns'], event['end_ns']
    require(type(start) is type(end) is int and 0 <= start <= end, 'invalid interval')
    return start, end


def lane_cost(status, guard):
    """F7: include idle probes and gaps, not the pre-lane stagger."""
    previous, terminal = interval(status)
    events = list(guard['attempts'])
    require(events, 'missing idle check')
    first = interval(events[0])[0]
    if 'before' in guard:
        events.append(guard['before']['meta'])
    if 'device' in guard:
        events.append(guard['device'])
    events.extend(status['spans'])
    if 'after' in status:
        events.append(status['after']['meta'])
    for event in events:
        start, end = interval(event)
        require(previous <= start and end <= terminal, 'event outside worker or out of order')
        previous = end
    return terminal - first


def observation(times):
    """Reconstruct the 1% decision from STST... log values, not a journal label."""
    require(len(times) == 10 and all(map(positive, times)), 'invalid five-pair observation')
    arms = times[::2], times[1::2]
    baseline, edited = map(median, arms)
    ratio = log(edited / baseline)

    def log_sd(arm):
        values = [Fraction.from_float(log(sample)) for sample in arm]
        variance = (sum(value * value for value in values) - sum(values)**2 / 5) / 4
        return sqrt(float(variance))

    dispersion = hypot(*map(log_sd, arms))
    change = 100 * (edited - baseline)
    decision = 'unresolved'
    if abs(ratio) > dispersion and abs(change) > baseline:
        decision = 'win' if change < 0 else 'loss'
    return dict(ln_ratio=ratio, decision=decision, dispersion_log=dispersion,
                s_median_us=baseline, t_median_us=edited)


def primary(differences):
    """Input in frozen index order. The order statistics in E3.md are one-based."""
    count = len(differences)
    if not count:
        return dict(n=0, median=None, interval=None, verdict=None)
    require(all(map(isfinite, differences)), 'nonfinite error')
    draw = Random(130304).randrange
    distribution = sorted(median([differences[draw(count)] for _ in range(count)])
                          for _ in range(20_000))
    low, high = distribution[499], distribution[19_499]
    return dict(n=count, median=median(differences), interval=[low, high],
                verdict=None if count < 100 else ('pass' if high < 0 else 'fail'))


def wilson(wins, count):
    if not count:
        return None
    critical = 1.959963984540054
    center = wins + critical**2 / 2
    width = critical * sqrt(wins * (count - wins) / count + critical**2 / 4)
    return [max(0., (center - width) / (count + critical**2)),
            min(1., (center + width) / (count + critical**2))]


def queues(rows):
    def structural(index):
        row = rows[index]
        return row['split'], row['key']['m'] * row['key']['n'], row['edit_id']

    def predicted(index):
        score = rows[index]['formocast']
        missing = score['status'] != 'ok'
        delta = 0 if missing else score['predicted_delta_pct']
        require(type(delta) in (int, float) and isfinite(delta), 'bad forecast')
        return missing, delta, structural(index)

    return {name: sorted(range(len(rows)), key=order)
            for name, order in [('structural', structural), ('formocast', predicted)]}


def summarize(rows, observations, lane_ns):
    """Observations maps verified indices to observation() outputs; never fill a missing row."""
    require([row['index'] for row in rows] == list(range(400)) and
            len({row['edit_id'] for row in rows}) == 400, 'invalid frozen order')
    require(set(observations) <= set(range(400)), 'unexpected observation')
    require(len(lane_ns) == 8 and all(type(cost) is int and cost >= 0 for cost in lane_ns),
            'invalid lane costs')
    differences = []
    wins = set()
    statuses = Counter()
    for index in sorted(observations):
        observed = observations[index]
        if observed['decision'] == 'win':
            wins.add(index)
        score = rows[index]['formocast']
        statuses[score['status']] += 1
        if score['status'] == 'ok':
            require(positive(score['edit_us']) and positive(score['base_us']), 'invalid ok endpoints')
            forecast = log(score['edit_us'] / score['base_us'])
            actual = observed['ln_ratio']
            differences.append(abs(actual - forecast) - abs(actual))

    def capture(prefix):
        found = len(wins.intersection(prefix))
        return dict(wins=found, missing=len(set(prefix) - observations.keys()),
                    fraction=found / len(wins) if wins else None)

    verified = len(observations)
    seconds = sum(lane_ns) / 1e9
    return dict(q1=primary(differences), verified_formocast=dict(statuses),
                q2=dict(verified=verified, wins=len(wins), rate=len(wins) / verified if verified else None,
                        interval=wilson(len(wins), verified), seconds=seconds,
                        seconds_per_win=seconds / len(wins) if wins else None),
                q3={name: {limit: capture(order[:limit]) for limit in (40, 80)}
                    for name, order in queues(rows).items()})


def self_test():
    require(observation([100., 99.] * 5)['decision'] == 'unresolved', 'strict floor')
    require(observation([100., 98.] * 4 + [100., 40.])['decision'] == 'unresolved', 'spread')
    require(observation([100., 102.] * 5)['decision'] == 'loss', 'slowdown')
    require(primary([])['interval'] is None and primary([-1.] * 99)['verdict'] is None, 'F2')
    require(primary([0.] * 100)['verdict'] == 'fail', 'strict endpoint')
    score = dict(status='ok', base_us=100., edit_us=90., predicted_delta_pct=-10.)
    rows = [dict(index=index, edit_id=f'{index:03}', split=2, key=dict(m=1, n=2),
                 formocast=score) for index in range(400)]
    rows[0]['formocast'] = dict(status='unsupported')
    observed = {index: observation([100., 90.] * 5) for index in range(102) if index != 1}
    result = summarize(rows, observed, [10**9] * 8)
    require(result['q1']['n'] == 100 and result['q1']['verdict'] == 'pass', 'eligible denominator')
    require(result['q2']['wins'] == 101 and result['q2']['seconds_per_win'] == 8 / 101, 'Q2')
    require(result['q3']['formocast'][40]['wins'] == 39 and queues(rows)['formocast'][-1] == 0,
            'missing position or abstention')
    require(summarize(rows, {}, [0] * 8)['q2']['rate'] is None, 'no verified rows')
    status = dict(start_ns=2, end_ns=10, spans=[])
    require(lane_cost(status, dict(attempts=[dict(start_ns=3, end_ns=7)])) == 7, 'refusal cost')
    for start, end in [(0, 3), (3, 11), (5, 4), (True, 5), (3., 4)]:
        try:
            lane_cost(status, dict(attempts=[dict(start_ns=start, end_ns=end)]))
        except ValueError:
            continue
        raise ValueError('invalid event admitted')
    print('Synthetic Q1–Q3 and event boundaries passed; no campaign results.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true', required=True)
    parser.parse_args()
    self_test()

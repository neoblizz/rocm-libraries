#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/test_struct.py — test the frozen block reduction and three estimators."""

from dataclasses import asdict
import math
from statistics import mean, median, stdev

from model import COHORT, DIVERGENCE, ESCAPE, HOT, IDLE, PASS, Services
from panel import CASES, require


ID_CASES = tuple(case.name for case in CASES if case.role == 'id')
BLOCKS = 7


def reduce_blocks(series):
    require(len(series) == BLOCKS, 'partial series')
    ratios, nulls = [], [[], []]
    for arms in series:
        require(len(arms) == 2 and all(len(slots) == 2 for slots in arms), 'missing mirror')
        for index, slots in enumerate(arms):
            require(all(type(value) is float and value > 0 and math.isfinite(value) for value in slots),
                    'invalid slot')
            nulls[index].append(100 * abs(slots[1] - slots[0]) / mean(slots))
        ratios.append(mean(arms[1]) / mean(arms[0]))
    floors = list(map(median, nulls))
    return dict(ratios=ratios, delta_pct=100 * (median(ratios) - 1), sd_pp=100 * stdev(ratios),
                null_pct=floors, retained=max(floors) <= 5,
                median_us=[median(mean(block[index]) for block in series) for index in (0, 1)])


def solve(name, arms, ratio, post):
    before, after = (arm['units_us'] for arm in arms)
    if name == 'IC':
        numerator = before[COHORT] * (1 - ratio)
        denominator = ratio * before[DIVERGENCE] - after[DIVERGENCE]
    else:
        common = before[HOT] + before[ESCAPE]
        if name == 'IF':
            require(before[IDLE] == after[IDLE] == 0., 'post ID contaminated by idle')
            numerator, denominator = common * (ratio - 1), after[PASS]
        else:
            require(name == 'IU', 'not an ID case')
            numerator = common * (1 - ratio) + post * after[PASS]
            denominator = ratio * before[IDLE] - after[IDLE]
    return numerator / denominator if denominator > 0 else None


def estimate(trials, frozen):
    """No kernel or held-out response is an argument to any estimator."""
    require(set(trials) == set(ID_CASES), 'wrong ID set')
    result = asdict(Services(**frozen['constants']))
    decisions = {}
    for name, parameter, direction in [('IC', 'reuse', -1), ('IF', 'post', 1), ('IU', 'idle', -1)]:
        case = frozen['predictions'][name]
        require(case['role'] == 'id', 'test exposure')
        observed = reduce_blocks(trials[name])
        samples = observed['ratios']
        ratios = [median(samples)] + [median(samples[:skip] + samples[skip + 1:]) for skip in range(BLOCKS)]
        estimates = [solve(name, case['arms'], ratio, result['post']) for ratio in ratios]
        if name == 'IU' and decisions['post']['identified']:
            estimates.extend(solve(name, case['arms'], ratios[0], candidate)
                             for candidate in decisions['post']['leave_one_out'])
        valid = all(value is not None and math.isfinite(value) and value > 0 and
                    (parameter == 'post' or value < 1) for value in estimates)
        resolved = direction * observed['delta_pct'] > max(observed['null_pct'])
        identified = observed['retained'] and resolved and valid
        decisions[parameter] = dict(case=name, observed=observed, prior=result[parameter],
                                    estimated=estimates[0], leave_one_out=estimates[1:],
                                    resolved_in_expected_direction=resolved, physical=valid, identified=identified)
        if identified:
            result[parameter] = estimates[0]
    return Services(**result), decisions

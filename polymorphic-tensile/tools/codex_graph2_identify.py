#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2_identify.py [--check] (CPU only, no scores)."""

import argparse
import json
import math
from dataclasses import asdict
from statistics import mean, median, stdev

from codex_graph2 import (IDENTIFY, PRIOR, address_terms, identify_cdna, identify_rdna,
                          predict, probe_predictions, split_terms)
from codex_graph2_freeze import OUT, ROOT, check, digest, freeze, publish
from codex_graph2_probe import contrast, read_local, read_service


ARTIFACTS = {
    'tools/codex_graph2.py': 'ed2b29409d71880c7b2f526cc918b0f8bcd406f7dd63de4566dd0eb032aa2ac5',
    'tools/codex_graph2_freeze.py': '3fa97a6314994c24454004f5d70e90f3b63ce68a57290b36c0927398061920bd',
    'tools/codex_graph2_device/build.sh': '239bf9d9834d78dad964b364b092e3653481ce65cda86ab2fcca550ee97be5ec',
    'tools/codex_graph2_device/incumbent.cpp': '3cd4ecf4273a07e494bafe44e56de8378c9de90bffd7a2ea668093cf98d1dd42',
    'tools/codex_graph2_device/service.cpp': '386ef8ff42ba5ee89d1f7f1f3364689b670311a75ddd58e5f73e066690cbb331',
    'tools/codex_graph2_device/service.sh': '7e70b105b1170e2c8596b91f8b8afed7392ee9619bd9f63d4739bf46006ee79d',
    'tools/codex_graph2_probe.py': '50fce687253dbd0631f71fab959f1f96553a9ab8c2b9cd45a5aceb8a3258dca9',
    'graph/codex-2/prior.csv': '9560d10e7a24ebd39cb0a100a6fc5a1eef30f451c52744db30788209e5c694bb',
    'graph/codex-2/prior.json': 'bf0f972cd414ee481b40288cefcaa9efcace0e2353353e615cce21baa28fbbd9',
    'graph/codex-2/gate.txt': 'a4012e7ca131a52153ca1ef9df2e42c18f34c2a3c3ae5aa3455da261c3840216',
    'graph/codex-2/measure.txt': '2077b5ef50ddb1a0846e6e2b30714b041e1b25d209a7204ef99a10b2bf437230',
    'graph/codex-2/service.txt': 'ba26d8eb35199299494c3836008c15a09d006c25f825e4251c892529951e7f28',
}
REPLAY_READERS = {
    'tools/codex_graph2_probe.py': '429e5ccfe5e5dcf437019ac39c2be778711a4d21648b05549588c51992b1f0fe',
}


def bound(path, expected):
    raw = (ROOT / path).read_bytes()
    check(digest(raw) == expected, 'changed publication: ' + path)
    return raw


def admitted():
    """Preserve the acquisition manifest; today's stricter reader has a separate digest."""
    data = {path: bound(path, expected) for path, expected in (ARTIFACTS | REPLAY_READERS).items()}
    local = read_local(data['graph/codex-2/measure.txt'], data['graph/codex-2/gate.txt'])
    other = read_service(data['graph/codex-2/service.txt'])
    return local, other


def elasticity(services):
    """d log(ratio) / d log(service) on the active, positive-signal branch."""
    collision, replay = services.collision, services.replay
    first, clamp = IDENTIFY['collision']
    forced = address_terms(first, clamp)[0]
    _, possible, reload, _ = address_terms(first, 'keep')
    second, split = IDENTIFY['replay']
    base = split_terms(second, 'keep')[0]
    debt, risk, extra = split_terms(second, split)
    edited = 1 + collision * debt + replay * risk + extra
    matrix = [[collision * (forced / (1 + collision * forced) - possible / (1 + collision * possible + reload)), 0],
              [collision * (debt / edited - base / (1 + collision * base)), replay * risk / edited]]
    determinant = matrix[0][0] * matrix[1][1]
    check(determinant > 0, 'singular service contrasts')
    return dict(matrix=matrix, determinant=determinant)


def leave_block(values):
    return [median(values[:index] + values[index + 1:]) for index in range(len(values))]


def diagnostics(local, series, averages, fitted):
    dropped = []
    for key, blocks in local.items():
        ratios = [mean(block[1]) / mean(block[0]) for block in blocks]
        for estimate in leave_block(ratios):
            dropped.append(identify_rdna({name: estimate if key == name else median(values)
                                          for name, values in series.items()}))
    choices = {key: [getattr(draw, key) for draw in dropped] for key in local}
    choices['dispatch_us'] = leave_block([block['empty'] for block in averages])
    checks = {}
    for key, field in [('chain', 'dependent_us'), ('pop', 'ticket_us')]:
        short = [block[key + '64'] for block in averages]
        long = [block[key + '128'] for block in averages]
        differences = [(end - start) / 64 for start, end in zip(short, long, strict=True)]
        intercept = median(2 * start - end for start, end in zip(short, long, strict=True))
        choices[field] = leave_block(differences)
        check(getattr(fitted, field) == median(differences), 'service difference drift')
        checks[key] = dict(sd_us_per_step=stdev(differences), implied_intercept_us=intercept,
                           gap_to_zero_step_us=intercept - fitted.dispatch_us)
    return dict(log_jacobian=elasticity(fitted), leave_one_block_range={
        key: [min(values), max(values)] for key, values in choices.items()}, slope_checks=checks)


def estimate(local, other):
    check(set(local) == set(IDENTIFY) and all(len(blocks) == 9 for blocks in local.values())
          and len(other) == 9, 'incomplete experiment')
    costs = {key: contrast(blocks, 0, 1) for key, blocks in local.items()}
    series = {key: [mean(block[1]) / mean(block[0]) for block in blocks] for key, blocks in local.items()}
    averages = [{key: mean(values) for key, values in block.items()} for block in other]
    zero = [block['empty'] for block in averages]
    estimates = PRIOR
    admission = dict(rdna='unresolved; prior retained', cdna='unresolved; prior retained')
    if all(costs[key]['resolved'] for key in local):
        ratios = {key: median(values) for key, values in series.items()}
        try:
            estimates = identify_rdna(ratios)
        except ValueError as reason:
            admission['rdna'] = f'{reason}; prior retained'
        else:
            for key, point in IDENTIFY.items():
                predicted = predict(*point, estimates).pct
                check(math.isclose(predicted, costs[key]['measured_pct'], abs_tol=1e-10), 'inverse miss')
            admission['rdna'] = 'identified'
    for key in ('chain', 'pop'):
        costs[key] = contrast(other, key + '64', key + '128')
    if all(costs[key]['resolved'] and costs[key]['measured_pct'] > 0 for key in ('chain', 'pop')):
        estimates = identify_cdna(averages, estimates)
        admission['cdna'] = 'identified'
    audit = dict(admission=admission, services=asdict(estimates), zero_step_median_us=median(zero),
                 zero_step_sd_us=stdev(zero), contrasts=costs)
    if set(admission.values()) == {'identified'}:
        audit.update(diagnostics(local, series, averages, estimates))
    return estimates, audit


def experiment(verify):
    local, other = admitted()
    freeze(PRIOR, 'prior', True)
    services, audit = estimate(local, other)
    audit.update(sha256=ARTIFACTS, pre_measurement=probe_predictions())
    publish(OUT / 'identification.json', json.dumps(audit, indent=2, allow_nan=False) + '\n', verify)
    freeze(services, 'identified', verify)
    return services


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    print(experiment(parser.parse_args().check))

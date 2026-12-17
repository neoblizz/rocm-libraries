#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py orchestration/gpu-lock.sh python3 -B -m underfill.movement [--write]. CPU only."""

import argparse
from math import log

from graph_origami.evidence import encode, parse, publish, require, sha, verified
from underfill.cap import FLOOR, LOCAL, curves
from underfill.design import EDITS, OUT, edit, identity, plan
from underfill.observations import F3, frozen
from underfill.panel import eligible
from underfill.protocol import BOUNDS


F5 = 'eb0c7ef2f1e46c06e9ffbef41481c4924abb71ef'


def movement(arms, limits, domain, service):
    shifts = []
    for curve, prior in zip(arms, limits['arms'], strict=True):
        require([curve.share, curve.peak] == domain and curve.fair == prior['fair_cycles']
                and curve.fastest == prior['peak_cycles'] and curve.item['activity'] == prior['activity'],
                'not the registered arm')
        price = curve.price(service)
        require(curve.fastest <= price <= curve.fair, 'outside the registered price envelope')
        shifts.append(log(price / curve.fair))
    base, split = shifts
    contrast = split - base
    require(abs(contrast) <= limits['common_max_abs_log'][1] + 1.e-12, 'outside common-service bound')
    return dict(base_abs_log=abs(base), split_abs_log=abs(split), pair_signed_log=contrast)


def diagnostic(write=False):
    raw = verified(OUT / 'constants.json', F5)
    report = parse(raw)
    service = eligible(report)
    bounds = frozen(OUT / 'bounds.json', F3, BOUNDS)
    require(bounds['leverage_floor'] == FLOOR, 'changed leverage floor')
    frame = plan()
    prices = curves(frame, {(LOCAL, 'panel')})
    limits = bounds['arches'][LOCAL]['pairs']
    require(prices.keys() == limits.keys() and len(prices) == 18, 'wrong diagnostic roster')
    result = edit('local-stop')
    result.update(regime='gfx1201 BF16 TT USO1 transfers; CPU sensitivity only',
                  probe_pin=F5, service_or_clock=service, leverage_floor=FLOOR,
                  method='log(price at probe service / fair price); pair = split shift minus base shift',
                  decision='T11: transfer not identifiable at this value; no panel freeze or timing',
                  candidate_price=None, measured_delta_pct=None)
    result['evidence'].update({'graph/underfill/constants.json': sha(raw), 'graph/underfill/bounds.json': BOUNDS})
    for row in frame['rows']:
        key = row['id']
        if key in prices:
            shifts = movement(prices[key], limits[key], report['domain'], service)
            result['rows'].append(identity(row) | shifts)
    rows = result['rows']
    arms = [row[key] for row in rows for key in ('base_abs_log', 'split_abs_log')]
    pairs = [abs(row['pair_signed_log']) for row in rows]
    require(len(pairs) == 18 and max(arms) < FLOOR and max(pairs) < FLOOR, 'revisit T11')
    result['summary'] = dict(max_arm_abs_log=max(arms), max_pair_abs_log=max(pairs),
                             sensitive_arms=sum(value >= FLOOR for value in arms),
                             sensitive_pairs=sum(value >= FLOOR for value in pairs),
                             pairs_ge_001=sum(value >= .01 for value in pairs))
    publish(EDITS / 'codex-underfill-local-stop.json', encode(result), write)
    for row in rows:
        print('| {index} | {stratum} | {base_abs_log:.8f} | {split_abs_log:.8f} | {pair_signed_log:.8f} |'.format(**row))
    print(result['summary'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    diagnostic(parser.parse_args().write)

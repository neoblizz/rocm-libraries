#!/usr/bin/env python3
"""Usage: masked P1 archive: python3 -B -m cov12b.aux_price PLAN KERNELS PACKETS --power-cap-w 750 --cus 304."""

from math import isfinite
import sys
from unittest.mock import patch

from cov12b import charge, side
from graph_origami.evidence import ROOT, parse, require, sha, unique, verified
from model12 import pricing


SERVICE = '2c3954bfe769a2af9202c599d0551596d21ffd17'
RATES = ROOT / 'graph/codex-cov12b/ewriter-rates.json'
DIGEST = 'f47e1a95e1d53e294773416b06146704d77a9e62df4622994531e56f7f799884'
METHOD = 'F0+E'


def rates():
    raw = verified(RATES, SERVICE)
    require(sha(raw) == DIGEST, 'different E charge')
    return parse(raw)['cells']


def extend(row, arms, item, cells):
    require(item['default'] == 'F0' and item['predicted_delta'] == item['delta_pct']['F0']
            and item['delta_pct']['zero'] == 0 and item['path'] and item['uid'] == row['uid'], 'wrong E parent')
    extra = {arm: charge.endpoint(row, arms[arm], cells) for arm in 'ST'}
    costs = {arm: dict(values, **{METHOD: values['F0'] + extra[arm]['cycles']}) for arm, values in item['cycles'].items()}
    delta = 100 * (costs['T'][METHOD] / costs['S'][METHOD] - 1)
    require(isfinite(delta) and delta > -100 and all(costs[arm][METHOD] > costs[arm]['F0'] > 0 for arm in 'ST'),
            'invalid marginal E charge')
    return dict(item, cycles=costs, delta_pct=dict(item['delta_pct'], **{METHOD: delta}), default=METHOD,
                predicted_delta=delta, base_method='F0', e_service=extra, rate_sha256=DIGEST,
                path=item['path'] + '; add GlobalSplitU -> main/PostGSU writer -> Half E + ReLU -> TIME per arm')


def prices(frame, text, *, power_cap_w, cus):
    bound = side.bind(frame, text)
    cells = rates()
    rows = unique((row['id'], row) for row in frame['rows'])
    parent = pricing.calculate(frame, bound, power_cap_w=power_cap_w, cus=cus)
    return unique((case, extend(rows[case], bound[case], item, cells)) for case, item, _, _ in parent)


if __name__ == '__main__':
    require('--screen-s' not in sys.argv, 'no GA3 or S-only E screening')
    with patch.object(pricing, 'prices', prices):
        pricing.main()

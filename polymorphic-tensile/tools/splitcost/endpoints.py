#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.endpoints [--write]. Descriptive only, no new price."""

import argparse
from statistics import median

from graph_origami.evidence import encode, parse, publish, require, sha, verified
from splitcost.inventory import LOCAL, PRIMARY
from splitcost.prepare import published
from splitcost.protocol import FIT, OUT, RATES
from splitcost.register import STRATA
from splitcost.score import FREEZE, FROZEN_SHA
from splitcost.statistics import pair


SCORES = '2fd12d31f983ea421453aad768e7916ecc25f0d2'
SCORES_SHA = 'e1b4bf351f6554e001d0cb3345dae70843d12ae95319fbf52feba4a373ae1433'


def summarize(rows, forecasts, records, cycles_per_us):
    before, after, predicted, observed = [], [], [], []
    signs = hits = faster = 0
    require(rows and len({row['uid'] for row in rows}) == len(rows)
            and len({row['parts'] for row in rows}) == 1, 'missing or repeated transfer body')
    for row in rows:
        case = row['id']
        price, record = forecasts[case], records[case]
        comparison = pair(record)
        require(all(row[key] == price[key] for key in ('uid', 'index', 'symbol', 'body'))
                and row['attempt_sha256'] == record['attempt_sha256'] and row['prices'] == price['delta_pct']
                and all(row[key] == value for key, value in comparison.items()), 'unpaired endpoint evidence')
        direct, split = comparison['median_us']
        before.append(price['before']['cycles']['ext'] / (direct * cycles_per_us))
        after.append(price['after']['cycles']['ext+cost'] / (split * cycles_per_us))
        change = row['prices']['ext+cost']
        predicted.append(change)
        observed.append(row['observed'])
        if abs(row['observed']) > row['floor']:
            signs += 1
            hits += change * row['observed'] > 0
            faster += row['observed'] < 0
    return dict(g=rows[0]['parts'], n=len(rows), sign_resolved=signs, sign_hits=hits,
                resolved_faster=faster, resolved_slower=signs - faster,
                measured_median_pct=round(median(observed), 3), measured_range_pct=[round(min(observed), 3),
                                                                                  round(max(observed), 3)],
                predicted_median_pct=round(median(predicted), 3),
                predicted_range_pct=[round(min(predicted), 3), round(max(predicted), 3)],
                median_predicted_over_observed=dict(ext_before=round(median(before), 6),
                                                     ext_cost_after=round(median(after), 6)))


def document():
    published(SCORES, FREEZE)
    support = {}

    def checked(filename, pin, expected):
        content = verified(OUT / filename, pin)
        require(sha(content) == expected, 'wrong evidence: ' + filename)
        support['graph/splitcost/' + filename] = dict(pin=pin, sha256=expected)
        return parse(content)

    scores = checked('scores.json', SCORES, SCORES_SHA)
    freeze = checked('test-freeze.json', FREEZE, FROZEN_SHA)
    records = checked('test.json', scores['test_pin'], scores['test_sha256'])
    fits = checked('constants.json', FIT, RATES)
    require(scores['freeze'] == FREEZE and scores['freeze_sha256'] == FROZEN_SHA
            and sha(verified(OUT / 'test-raw.json', scores['test_pin'])) == records['attempts_sha256']
            == scores['test_raw_sha256']
            and {row['id'] for row in scores['rows'] if 'observed' in row} == records['passed'].keys(),
            'wrong test population')
    arches = {}
    for arch in (PRIMARY, LOCAL):
        scale = fits['arches'][arch]['reference_cycles_per_us']
        transfer = [row for row in scores['rows'] if row['arch'] == arch and not row['exact'] and 'observed' in row]
        require(len(transfer) == scores['arches'][arch]['groups']['transfer']['complete'], 'missing transfers')
        strata = {}
        for name in STRATA:
            cases = [row for row in transfer if row['stratum'] == name]
            require(len(cases) == scores['arches'][arch]['groups'][name]['complete'], 'missing stratum')
            strata[name] = summarize(cases, freeze['forecasts'], records['passed'], scale)
        arches[arch] = dict(reference_cycles_per_us=scale, transfer=strata)
    return dict(schema='splitcost/endpoints/1', edit='codex-splitcost-test', evidence=support, arches=arches,
                status='post hoc descriptive; no refit, promotion or selection',
                delta='percent latency change vs direct USO1; negative faster; ext+cost; resolved if abs(change)>floor',
                ratio='median over cases of (frozen endpoint cycles / reference cycles per microsecond) / '
                      'median of eight observed arm block means in microseconds; not the paired delta estimator')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(OUT / 'endpoints.json', encode(document()), args.write)

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m detaxis.timing DRIVER RAW_SHA [--write]."""

import argparse
from collections import Counter
from statistics import mean, median, stdev

from detaxis.acquire import checked
from detaxis.forecast import ARMS, METHODS, PAIRS, PRE
from detaxis.frame import ORDER
from detaxis.registry import HOST, OUT
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from usotail.score import DRAWS, SEED, metrics


def observe(slots, forecasts):
    require(len(slots) == 72 and forecasts.keys() == set(PAIRS), 'incomplete timing or forecasts')
    events, enqueues, mirrors = ({name: [] for name in ARMS} for _ in range(3))
    loads = []
    for block in range(12):
        records = slots[6 * block:6 * block + 6]
        order = ORDER[block % 6]
        for position, arm in enumerate(order + order[::-1]):
            slot = records[position]
            require((slot['block'], slot['slot'], slot['arm']) == (block, position, ARMS[arm])
                    and all(type(slot[field]) is float and 0 < slot[field] < 1e6 for field in ('elapsed', 'enqueue')),
                    'invalid slot')
            loads.append(slot['enqueue'] / slot['elapsed'])
        for position, arm in enumerate(order):
            name = ARMS[arm]
            left, right = records[position], records[5 - position]
            elapsed = mean([left['elapsed'], right['elapsed']])
            events[name].append(elapsed)
            enqueues[name].append(mean([left['enqueue'], right['enqueue']]))
            mirrors[name].append(100 * abs(left['elapsed'] - right['elapsed']) / elapsed)
    arms = {name: dict(event_us=median(events[name]), sd_us=stdev(events[name]),
                       enqueue_us=median(enqueues[name]), mirror_pct=median(mirrors[name])) for name in ARMS}
    outcomes = {}
    for pair in PAIRS:
        after, before = pair.split('/')
        ratios = [post / pre for post, pre in zip(events[after], events[before], strict=True)]
        observed = 100 * (median(ratios) - 1)
        noise = 100 * stdev(ratios)
        floor = max(arms[after]['mirror_pct'], arms[before]['mirror_pct'])
        outcomes[pair] = dict(observed=observed, prices=forecasts[pair]['delta_pct'], ratios=ratios,
                              sd_pct=noise, floor=floor, review=abs(observed) >= noise and observed != 0,
                              direction='unresolved' if abs(observed) <= floor else 'faster' if observed < 0 else 'slower',
                              magnitude_resolved=abs(observed) > 2 * floor)
    return dict(arms=arms, contrasts=outcomes, host_at_least_event=sum(value >= 1 for value in loads),
                host_over_event_median=median(loads), host_over_event_max=max(loads))


def summarize(rows, pair):
    accepted = [dict(key=row['key'], **row['contrasts'][pair]) for row in rows if row['refusal'] is None]
    if not accepted:
        return dict(planned=len(rows), complete=0)
    require(all(len({item['key'][field] for item in accepted}) == len(accepted)
                for field in ('uid', 'problem', 'body')), 'not one problem per body and UID')
    result = metrics(accepted, len(rows), 'uid', METHODS)
    groups = {}
    for row in rows:
        if row['refusal'] is None:
            groups.setdefault(row['layout'] + '/' + row['stratum'], []).append(row['contrasts'][pair]['observed'])
    return dict(result, direction=dict(Counter(item['direction'] for item in accepted)),
                review=sum(item['review'] for item in accepted),
                strata={name: dict(count=len(values), median_pct=median(values)) for name, values in groups.items()})


def evaluate(driver, publication):
    plan, receipts = checked('time', driver, publication)
    permits = parse(verified(OUT / 'control-time.json', driver))
    frozen = parse(verified(OUT / 'freeze.json', permits['freeze']))
    raw = verified(OUT / 'time-raw.json', publication)
    rows = []
    for case, price, record in zip(plan['rows'], frozen['rows'], parse(raw)['attempts'], strict=True):
        entry = receipts[case['id']]
        row = dict(key=price['key'], refusal=entry['refusal'], stratum=case['stratum'], layout=case['layout'],
                   receipt_sha256=entry['receipt_sha256'], gate_sha256=price['gate_sha256'], calls=price['calls'],
                   idle_clocks=[record['end'][side] for side in ('before', 'after')])
        if entry['refusal'] is None:
            valid = entry['validation']
            row.update(version=valid['version'], identity=valid['identity'], **observe(valid['slots'], price['contrasts']))
        rows.append(row)
    return dict(schema='codex-detaxis/timing-score/1', descriptive_only=True, approvals=permits,
                publication=publication, raw_sha256=sha(raw), driver=driver,
                forecast_sha256=sha(encode(frozen)), baseline_commit=HOST, candidate_commit=HOST,
                gpu='MI300X gfx942', benchmark_set='D5 FP16 TT/NT, same tuned body and build, hot packet replay',
                repeat_count=12, noise_sd='contrasts.sd_pct: sample SD of the twelve block ratios times 100',
                pattern_check_result='skipped: no database', seed=SEED, draws=DRAWS,
                rows=rows, summary={pair: summarize(rows, pair) for pair in PAIRS})


def projection(report):
    prediction = parse(verified(PRE, report['approvals']['freeze']))
    return dict(prediction, measured_delta=report['summary'],
                evidence=dict(prediction['evidence'], forecast=report['approvals']['freeze'],
                              score='graph/detaxis/score.json', score_sha256=sha(encode(report)),
                              publication=report['publication'], raw_sha256=report['raw_sha256']),
                limits='Descriptive hot replay only. Not the cap versus plain re-aim. No price installed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('driver')
    parser.add_argument('publication')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = evaluate(args.driver, args.publication)
    publish(OUT / 'score.json', encode(result), args.write)
    publish(ROOT / 'graph/edits/codex-detaxis-timing.json', encode(projection(result)), args.write)
    for pair, summary in result['summary'].items():
        print(pair, summary['complete'], summary.get('median_pct'), summary.get('direction'), summary.get('gaps'))

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.capacity [--write] (exposed counts only; no prices)."""

import argparse
from collections import defaultdict
from statistics import median

from add11 import attribution, capture
from graph_origami.evidence import encode, parse, publish, require, sha, unique, verified


ATTR = 'ed26ddb0dcc79cdb0acfd140644fdfd242fd47eb'
OUTPUT = capture.OUT / 'traffic-capacity.json'


def describe(pairs):
    result = {'n': len(pairs)}
    for denominator in ('live', 'reserved', 'active_capacity'):
        result[denominator] = {}
        for index, name in enumerate(('read', 'write')):
            ratios = [pair['partial_bytes'][index] / pair[denominator] for pair in pairs]
            result[denominator][name] = dict(median=median(ratios), exact=ratios.count(1),
                                             within10=sum(abs(value - 1) <= .1 for value in ratios))
    return result


def analyze():
    receipt = parse(verified(attribution.REPORT, ATTR))
    raw = verified(attribution.CASES, ATTR)
    forecast = verified(capture.FROZEN, capture.ORIGINAL)
    require(receipt['predicted_delta']['sha256'] == sha(forecast) and receipt['evidence']['sha256'] == sha(raw),
            'different exposure')
    observations = unique((row['case'], row) for row in map(parse, raw.splitlines()))
    predictions = parse(forecast)['predicted_delta']
    require(observations.keys() == predictions.keys(), 'incomplete P3 attribution')
    groups = defaultdict(list)
    for case, item in predictions.items():
        observed = observations[case]
        if observed['invalid']:
            continue
        reserved = item['arms']['T']['workspace']
        live = item['delta']['write_main']
        planes = 1 if item['ga'] == 3 else 2
        require(live == planes * 4 * item['elements'] and reserved % 2 == 0, 'not an FP32 split')
        capacity = reserved // 2 * planes
        require(capacity >= live, 'insufficient workspace')
        pair = dict(live=live, reserved=reserved, active_capacity=capacity, partial_bytes=observed['partial_bytes'])
        mode = 'GA' + str(item['ga'])
        for key in (mode, mode + '/' + item['stratum'].split('/')[-1],
                    mode + ('/padded' if capacity > live else '/full')):
            groups[key].append(pair)
    return dict(schema='add11/capacity/1', source=ATTR, attribution=sha(raw), prediction=sha(forecast),
                status='post-hoc diagnostic, no time price or change to PA',
                units='TCP to TCC request equivalents divided by bytes per direction',
                definitions='live: unpadded active planes; reserved: both padded planes; active_capacity: '
                            'one padded plane for GA3 or two for GA2',
                groups={key: describe(pairs) for key, pairs in groups.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    publish(OUTPUT, encode(analyze()), parser.parse_args().write)

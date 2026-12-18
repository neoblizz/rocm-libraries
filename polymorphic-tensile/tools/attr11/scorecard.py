#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.scorecard [--write]. Released first passes only."""

import argparse
from collections import Counter

from attr11 import diagnostics, released
from attr11.atlas import save
from graph_origami.evidence import parse, require, sha, verified


def comparison(panel, mode):
    if mode == 'GA2':
        return 'F2+GA3'
    return 'Fp8' if panel == 'L4' else 'Fp'


def counts(rows, method):
    scores = diagnostics.prices(rows)
    billed = scores['methods'][method]
    gains = billed['gains']
    result = Counter(bodies=len(rows), resolved=scores['resolved'], wins=scores['wins'],
                     losses=scores['always_slower'], sign_hits=billed['hits'], predicted_gains=gains['calls'],
                     gain_wins=gains['wins'], gain_losses=gains['losses'], gain_unresolved=gains['unresolved'])
    require(result['wins'] + result['losses'] == result['resolved'] and
            result['predicted_gains'] == sum(result[key] for key in ('gain_wins', 'gain_losses', 'gain_unresolved')),
            'inconsistent score denominators')
    return result


def build(write):
    rows_by_mode, directions, active = {}, {}, {}
    totals = {name: Counter() for name in ('add', 'remove', 'all')}
    identities = []
    for panel in released.PASSES:
        forecast, labels = released.prices(panel)
        identities.extend(row['body'] for row in labels.values())
        rows = diagnostics.bind(panel, forecast, labels)
        for mode in ('GA2', 'GA3'):
            group = [row for row in rows if row['cell'].startswith(mode + '/')]
            method = comparison(panel, mode)
            scores = counts(group, method)
            rows_by_mode[f'{panel}/{mode}'] = dict(method=method, **scores)
            counter = Counter()
            for direction in ('add', 'remove'):
                cell = [row for row in group if row['cell'].endswith('/' + direction)]
                if not cell:
                    continue
                result = counts(cell, method)
                directions[f'{panel}/{mode}/{direction}'] = dict(method=method, **result)
                counter.update(result)
                totals[direction].update(result)
            require(scores == counter, 'direction totals')
            totals['all'].update(scores)
        if panel == 'A':
            from attr11 import mechanisms, traffic

            traffic.bind(panel, rows, forecast)
            mechanisms.bind(panel, rows, forecast)
            for mode in ('GA2', 'GA3'):
                subset = [row for row in rows if row['active'] and row['cell'] == mode + '/add']
                measured = traffic.summary(subset)
                active[mode] = dict(price=diagnostics.prices(subset), requests=measured['requests']['ea_total'],
                                    pressure=measured['pressure'], clock=mechanisms.clocks(subset)['primary'])
    require(len(identities) == len(set(identities)) == totals['all']['bodies'] == 8203 and
            totals['all']['resolved'] == 8064, 'incorrect exposed census')
    save('scorecard.json', dict(forecast=sha(verified(released.FORECAST, released.PIN)),
                                prior={panel: entry['evidence']['reveal'] for panel, entry in
                                       parse(released.FORECAST.read_bytes())['predicted_delta'].items()},
                                scope='T1(d): counts only. GA2 F2+GA3; GA3 Fp, except E29 L4 Fp8. No selector.',
                                by_mode=rows_by_mode, directions=directions, totals=totals,
                                pressure_active_A=active), write)
    print('Count check', dict(totals['all']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)

#!/usr/bin/env python3
"""Usage: codex_review_cap2.py MAG_REV — test both frozen cap folds and a common reuse edge, no fit."""

import argparse
from collections import Counter
import math

from codex_review_archive2 import equal, keyed
from codex_review_corefolds import cell_of, load
from codex_review_corev3 import ARMS, prepare
from codex_review_graphrows import Snapshot, exact
from codex_review_inproc import LIBS, reduce_runs
from codex_review_mag import pair
from codex_review_mag_score import PRICES, freeze
from codex_review_queue import require


GATE, QUERY = 'pin10555-70b-gateup-512', 'pin10555-70b-q-512'
STEM = 'data/uso_col_parity_inproc_{}_gfx1201.csv'


def observations(history, rows):
    ledger = keyed([row for row in rows.values() if row['usable'] and row['edit_id'] in ('ucp_E1', 'ucp_COL')],
                   'source', 'edit_id')
    runs = keyed(history.csv(STEM.format('runs')).values(), 'cell', 'lib', 'rep')
    intervals = keyed(history.csv(STEM.format('intervals')).values(), 'cell')
    path = STEM.format('summary')
    active = {}
    for number, entry in history.csv(path).items():
        name = entry['cell']
        source = f'origin/pt/uso-col-parity@dd1c03e7ec3:polymorphic-tensile/{path}:{number}'
        groups = []
        for lib in LIBS:
            group = []
            for rep in range(1, 10):
                sample = runs.pop((name, lib, str(rep)))
                exact(sample, rounds=15)
                group.append({key: float(value) for key, value in sample.items() if key.endswith(('_us', '_pct'))})
            groups.append(group)
        values, pairs = reduce_runs(groups)
        interval = intervals.pop((name,))
        exact(interval, n=9, ranks='2..8')
        for key in ('e1_vs_off_pct', 'col_vs_off_pct', 'e1_vs_col_pct', 'tol_pct'):
            equal(entry[key], values[key], (name, key), .002)
        for pos, key in ((1, 'lo'), (4, 'median'), (7, 'hi')):
            equal(interval['e1_vs_col_matched_' + key], sorted(pairs)[pos], (name, key), .002)
        column = ledger.pop((source, 'ucp_COL'))
        if entry['word_e1'] == entry['word_col']:
            continue
        cap = ledger.pop((source, 'ucp_E1'))
        require(column['problem'] == cap['problem'] and cell_of(column, False) == cell_of(cap, False), name)
        for arm, record in (('col', column), ('e1', cap)):
            word = int(entry['word_' + arm], 0)
            require(word & 65535 == 1 and not word >> 29 and word >> 24 == int(record['shift']), name)
            operation = 'add_node(USO,mode=2)' + (f';set(StaggerU={word >> 16 & 255})' if arm == 'e1' else '')
            exact(record, selection='pinned', solution=entry['solution'], edit=operation, base_edit='')
            equal(record['meas_pct'], float(entry[arm + '_vs_off_pct']), name)
            equal(record['noise_pct'], float(entry['tol_pct']), name)
        active[name] = column, cap, entry, interval
    require(not ledger and not intervals and not runs and len(active) == 7, 'incomplete contrast set')
    return active


def polynomial(state, params):
    scale = (state['regime']['rho'] / params['rho0']) ** 4
    exposure = state['reuse_excess']
    require(scale > 0 and exposure >= 0, 'invalid roof')
    return [(degree == 0) + scale * math.comb(4, degree) * exposure ** degree for degree in range(5)]


def product(left, right):
    return [math.fsum(left[index] * right[power-index] for index in range(5) if 0 <= power-index < 5)
            for power in range(9)]


def certificate(witnesses):
    gate, first, second, upper = witnesses[GATE]
    query, third, fourth, lower = witnesses[QUERY]
    numerator = product(second, third)
    denominator = product(first, fourth)
    require(min(denominator) > 0, 'degenerate ratio')
    bound = math.exp(gate-query) * min(top/bottom for top, bottom in zip(numerator, denominator, strict=True)) ** .25
    maximum = (100 + upper + .0005) / (100 + lower - .0005)
    print('gate/q E1/COL model lower bound', bound, 'matched upper bound with rounding', maximum)


def assess(model, panel, forecasts, params, arm):
    witnesses, hits = {}, Counter()
    print(arm, 'reuse coefficient', params['kappa_reuse'])
    for name, (column, cap, entry, interval) in panel.items():
        def increment(coefficients):
            return cap['price'](coefficients, arm) - column['price'](coefficients, arm)

        price = 100 * math.expm1(cap['price'](params, arm))
        equal(forecasts[cap['mid'],][f'id_{arm}_pct'], price, name, .00000050001)
        delta = 100 * math.expm1(increment(params))
        cross = float(entry['e1_vs_col_pct'])
        low, center, high = (float(interval['e1_vs_col_matched_' + key]) for key in ('lo', 'median', 'hi'))
        tolerance = float(entry['tol_pct'])
        hits['E1/OFF floor'] += abs(price - float(entry['e1_vs_off_pct'])) <= tolerance
        hits['cross floor'] += abs(delta - cross) <= tolerance
        hits['matched floor'] += abs(delta - center) <= tolerance
        hits['matched range'] += low <= delta <= high
        print(name, 'E1/OFF, E1/COL, cross, matched, tolerance', round(price, 6), round(delta, 6), cross, center, tolerance)
        states = []
        for role, row in (('col', column), ('e1', cap)):
            packet, state = pair(model, cell_of(row, False), change=row['edit'])[1]
            word = int(entry['word_' + role], 0)
            require(packet['uso'] == 2 and packet['mapping'] == 0 and packet['SU'] == word >> 16 & 255 and
                    packet['shift'] == word >> 24 and state['g'] == 1, (name, role, 'wrong action'))
            states.append(state)
        require(states[0]['rho'] == states[1]['rho'], name)
        before, after = [polynomial(state, params) for state in states]
        other = increment(params | {'kappa_reuse': 0.})
        if name in (GATE, QUERY):
            exact(column, solution=10555, K=8192, N=512)
            witnesses[name] = other, before, after, high if name == GATE else low
        if column['dtype'] in ('fp8', 'bf8'):
            hits['eight-bit invariant'] += before == after and other == 0.
    print('hits', dict(hits))
    certificate(witnesses)


def audit(snapshot):
    evaluator, metadata, history = freeze(snapshot)
    forecasts = keyed(snapshot.csv(PRICES).values(), 'mid')
    fold = keyed(metadata['folds'], 'fold')['LOCO:col_stagger_cap',]
    with load(evaluator) as model:
        require(model.SMAX_P == 4 and model.CONCURRENCY == 'window', 'mechanism drift')
        panel = observations(history, prepare(history, model))
        for arm in ARMS:
            assess(model, panel, forecasts, model.load_constants(None) | fold['arms'][arm]['constants'], arm)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    audit(Snapshot(parser.parse_args().revision))

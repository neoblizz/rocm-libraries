#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.pa_audit [--write] (A18 exposed cases, no new price)."""

import argparse
from math import isclose
from statistics import median

from add11 import forecast, l3, price, replay
from eval10.score import gains
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified
from perfwave9.panel import compact


JOIN = '79c1c0fcd9abdfc29fefaeae4ab97b8e2beab908'
REVEAL = '5ec8553579562f15231aded461b031db57b116c9'
RECORD = ROOT / 'graph/edits/codex-add11-pa-diagnosis.json'
CALLS = ROOT / 'graph/add11/pa-gain-calls.jsonl'


def decompose(row, label, bill, rates):
    native = bill['arms']
    paid = bill['PA']
    require(bill['case'] == label['case'] == row['id'] and price.price(row, native, rates) == paid,
            'changed components')
    before, after = [native[arm]['fp'] for arm in 'ST']
    predictions = label['predicted_pct']
    fp, pa = predictions['Fp'], predictions['PA']
    require(fp == 100 * (after / before - 1) and pa == 100 * (paid['T'] / before - 1), 'wrong reference')
    rate = rates['cycles_per_us']
    debit_us = paid['debit_cycles'] / rate
    other_us = (after - before - paid['debit_cycles']) / rate
    transfer_us = paid['read_us'] + paid['write_us']
    charge_us = transfer_us + paid['launch_us']
    cell = row['cell']
    padding = row['tiles'] * cell['MT0'] * cell['MT1'] / (cell['M'] * cell['N'] * cell['batch'])
    require(padding >= 1 and isclose(paid['delta_us'], other_us + charge_us, abs_tol=1.e-10)
            and isclose(pa, fp + (charge_us - debit_us) * rate * 100 / before, abs_tol=1.e-10), 'identity')
    return dict(case=label['case'], ga=label['ga'], observed=label['observed'], resolved=label['resolved'],
                pa=pa, fp=fp, from_native=fp < 0, strong=-pa > 2 * label['between_pp'],
                debit_us=debit_us, other_us=other_us, transfer_us=transfer_us, charge_us=charge_us,
                net_credit_us=debit_us - charge_us, delta_us=paid['delta_us'], area_ratio=padding,
                padding_headroom_us=(padding - 1) * transfer_us, tiles=row['tiles'],
                one_cohort=2 * row['tiles'] <= 304)


def summarize(rows):
    if not rows:
        return {'n': 0}
    fields = ('pa', 'fp', 'observed', 'debit_us', 'other_us', 'transfer_us', 'charge_us', 'net_credit_us',
              'delta_us', 'area_ratio', 'padding_headroom_us', 'tiles')
    return dict(n=len(rows), outcomes=gains(rows), strong=gains([row for row in rows if row['strong']]),
                single_cohort=sum(row['one_cohort'] for row in rows),
                padded_increment_covers_predicted_gain=sum(row['padding_headroom_us'] >= -row['delta_us']
                                                           for row in rows),
                medians={name: median(row[name] for row in rows) for name in fields})


def audit(group, module, components):
    result = parse(verified(module.RECORD.with_name(module.RECORD.stem + '-result.json'), JOIN))
    source = result['evidence']
    raw = verified(module.PRICES, JOIN)
    document = parse(raw)
    decomposition = verified(components, JOIN)
    plan = replay.blob(REVEAL, group, 'plan.json')
    released = replay.blob(REVEAL, group, 'release.json')
    measurements = replay.blob(REVEAL, group, 'labels.jsonl')
    require(source['evaluator'] == REVEAL and sha(raw) == result['predicted_delta']['sha256'] and
            sha(decomposition) == document['components_sha256'] and sha(plan) == document['plan_sha256'] and
            sha(released) == source['receipt'] and sha(measurements) == result['measured_delta']['sha256'],
            'not the exposed join')
    frame = parse(plan)
    labels = replay.additions(frame, list(map(parse, measurements.splitlines())), parse(released), document)
    roster = unique((row['id'], row) for row in frame['rows'] if row['natural'] == 1)
    bills = unique((item['case'], item) for item in map(parse, decomposition.splitlines()))
    require(roster.keys() == bills.keys(), 'unbound bill')
    data = [decompose(roster[row['case']], row, bills[row['case']], document['rates']) for row in labels]
    calls = [dict(row, panel=group) for row in data if row['pa'] < 0]
    summary = {}
    for mode in (2, 3):
        population = [row for row in data if row['ga'] == mode]
        called = [row for row in calls if row['ga'] == mode]
        inherited = [row for row in called if row['from_native']]
        flipped = [row for row in called if not row['from_native']]
        key = f'GA{mode}'
        require(gains(called) == result['measured_delta']['populations'][key]['methods']['PA']['gains'] and
                all(row['other_us'] < -row['charge_us'] and row['delta_us'] < 0 for row in called),
                'different gain calls')
        summary[key] = dict(n=len(population), native_calls=gains([row for row in population if row['fp'] < 0]),
                            pa_calls=summarize(called), inherited=summarize(inherited), introduced=summarize(flipped),
                            available=sum(row['observed'] < 0 and row['resolved'] for row in population),
                            favorable_other_term=sum(row['other_us'] < 0 for row in population))
    return summary, calls


def run(write):
    panels, rows = {}, []
    for group, module, components in [('A', forecast, forecast.BILLS), ('L3', l3, l3.COMPONENTS)]:
        panels[group], calls = audit(group, module, components)
        rows.extend(calls)
    raw = b''.join(map(compact, rows))
    record = dict(schema='add11/pa-diagnosis/1', regime='exposed A and L3 additions only; retrospective',
                  ops=['audit debit of split-only native epilogue and helper, replacement by PA service'],
                  path='GSU -> tile and epilogue work, native helper -> PA live partial traffic + dispatch -> TIME',
                  nodes=['GRID_FILL', 'REDUCTION_TRAFFIC', 'EXTRA_LAUNCH', 'TIME'], deployment=False,
                  predicted_delta='unchanged Fp and PA on protected S->T; fp and pa are percent change in time',
                  measured_delta=panels, evidence=dict(join=JOIN, reveal=REVEAL, rows=str(CALLS.relative_to(ROOT)),
                                                       sha256=sha(raw), n=len(rows), command='add11.pa_audit'),
                  limits='Called = PA < 0. Introduced = Fp >= 0. The debit is accounting, not measured service. '
                         'Padding headroom is arithmetic, not a forecast. No coefficient or scope change.')
    publish(CALLS, raw, write)
    publish(RECORD, encode(record), write)
    for name, groups in panels.items():
        for key, item in groups.items():
            print(name, key, item['available'], item['native_calls'], item['introduced'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    run(parser.parse_args().write)

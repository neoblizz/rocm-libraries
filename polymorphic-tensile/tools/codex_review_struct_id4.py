#!/usr/bin/env python3
"""Usage: codex_review_struct_id4.py STRUCT_REV — replay the ID decision, deletions and held-out freeze."""

import argparse
from collections import Counter
import json
from statistics import median

from codex_review_cross4 import read
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_struct_prices4 import IDLE, LOSS, POST, PRICES, PRIOR, PRIOR_SHA, arms, evidence, price
from codex_review_struct_trials4 import BATCHES, FROZEN, RAW, REPAIRED, clocks, metrics, trials


ID_PUBLISHED = '4973b4d0177'
LOCKED = '219c57353ff'
IDENTIFICATION = 'graph/edits/codex-struct-identification.json'
ID_SHA = '9b60351467372873337c92338a7c9b8d71b1db9f5a40ba795228966459a0ae29'
FREEZE_SHA = 'c6bee3b39cfeb100a9187376e22230486496fdd8c4db855383238e3219dffaf8'
TERMS = {'IC': ('reuse', LOSS, -1), 'IF': ('post', POST, 1), 'IU': ('idle', IDLE, -1)}
WINDOW = {'der:archCaps.FillSlots->CONCURRENCY_WINDOW', 'der:occupancy->CONCURRENCY_WINDOW'}
OLD = 'der:archCaps.CUCount->CONCURRENCY_WINDOW'


def inverse(levels, ratio, unknown):
    fixed = {IDLE: PRICES['idle'], LOSS: PRICES['reuse'], POST: PRICES['post']}
    fixed[unknown] = 0.
    before, after = [arm['units_us'] for arm in levels]
    def cost(bill):
        return sum(value * fixed.get(key, 1.) for key, value in bill.items())
    denominator = after[unknown] - ratio * before[unknown]
    require(denominator > 0 if unknown == POST else denominator < 0, 'singular or inverted service')
    return (ratio * cost(before) - cost(after)) / denominator


def drift(blocks):
    time = metrics(blocks)
    observed = [100 * (ratio - 1) for ratio in time['ratios']]
    return dict(abba=median(observed[::2]), baab=median(observed[1::2]),
                first=median(observed[:3]), last=median(observed[-3:]),
                minimum=min(observed), maximum=max(observed))


def decision(label, levels, blocks):
    parameter, term, direction = TERMS[label]
    estimates, diagnostics = [], []
    for skip in [None, *range(7)]:
        selected = [pair for number, pair in enumerate(blocks) if number != skip]
        item = metrics(selected)
        inferred = inverse(levels, median(item['ratios']), term)
        estimates.append(inferred)
        resolved = direction * item['delta_pct'] > max(item['null_pct'])
        if skip is None:
            full = item
            passed = resolved
        else:
            diagnostics.append(dict(delete_block=skip, null_pct=item['null_pct'], delta_pct=item['delta_pct'],
                                    admitted=item['retained'], resolved=resolved))
    physical = all(value > 0 and (parameter == 'post' or value < 1) for value in estimates)
    keep = passed and physical and full['retained']
    require(not keep and not physical, 'unexpected identification; must account for propagated IF values')
    print(label, 'inferred, deletion range', *(round(item, 7) for item in
          (estimates[0], min(estimates[1:]), max(estimates[1:]))), 'deletion admission/resolution',
          dict(Counter((item['admitted'], item['resolved']) for item in diagnostics)))
    print('block effects %', {key: round(value, 4) for key, value in drift(blocks).items()})
    if label == 'IU':
        for rate in (PRICES['post'], 0.):
            limit = price(levels, dict(PRICES, idle=1., post=rate))['delta_pct']
            print('IU at ideal private exposure and pass price', rate, 'delta %', round(limit, 7))
    return dict(case=label, observed=full, prior=PRICES[parameter], estimated=estimates[0],
                leave_one_out=estimates[1:], resolved_in_expected_direction=passed, physical=physical,
                identified=keep, deletion_diagnostics=diagnostics)


def binding(source):
    timeline(source, ((ID_PUBLISHED, (RAW + 'id-gate.txt', RAW + 'id-measure.txt')),
                      (LOCKED, (IDENTIFICATION, FROZEN))), start=REPAIRED)
    require(max(clocks(ID_PUBLISHED)) < min(clocks(LOCKED)), 'not ordered in both clocks')
    require(digest(source, IDENTIFICATION) == ID_SHA and digest(source, FROZEN) == FREEZE_SHA, 'ID or test drift')
    identified, frozen = [read(source, path) for path in (IDENTIFICATION, FROZEN)]
    near(identified, dict(schema='codex-struct/id/1'))
    near(frozen, dict(schema='codex-struct/forecast/1', id_record_sha256=ID_SHA))
    for document in (identified, frozen):
        near(document, dict(prior_commit=published('codex-struct', PRIOR).rev, prior_sha256=PRIOR_SHA,
                            id_commit=published('codex-struct', ID_PUBLISHED).rev, services=PRICES))
    return identified, frozen


def compare(identified, frozen, prior, cases, pins, data):
    overlay = prior['overlay']
    require(identified['overlay'] == frozen['overlay'] and identified['extended_sha256'] == frozen['extended_sha256'],
            'ID and test topology mismatch')
    old, new = overlay['edges'], frozen['overlay']['edges']
    require(frozen['overlay'] == overlay | {'edges': new} and old == new[:-2] and
            {entry['id'] for entry in new[-2:]} == WINDOW, 'unannounced graph change')
    for edge in new[-2:]:
        near(edge, dict(type='derivation', target='CONCURRENCY_WINDOW', id='der:' + edge['source'] + '->CONCURRENCY_WINDOW'))
    changed = Counter()
    for role, entries in (('id', identified['edits']), ('test', frozen['predictions'])):
        require(list(entries) == [name for name, row in cases.items() if row['role'] == role], 'missing or extra cases')
        for label, entry in entries.items():
            parent = prior['predictions'][label]
            links = parent['edge_ids']
            if parent['family'] == 'cap':
                require(links.count(OLD) == 1 and len(entry['edge_ids']) == len(links) + 1 and
                        set(entry['edge_ids']) == (set(links) - {OLD}) | WINDOW, 'window not corrected')
                changed['paths'] += 1
            else:
                require(entry['edge_ids'] == links, 'changed split path')
            batch, = [key for key, labels in BATCHES.items() if label in labels]
            updated = dict(edge_ids=entry['edge_ids'], trial_batch=batch, symbol_sha256=pins[parent['index']]['symbol_sha256'])
            if role == 'id':
                updated.update(evidence=RAW + 'id-measure.txt', measured_delta=metrics(data[label])['delta_pct'])
            require(set(entry) == parent.keys() | updated.keys(), 'unexpected forecast fields')
            near(entry, parent | updated)
            require(json.dumps(entry['prediction']) == json.dumps(parent['prediction']), 'nonidentical price or control')
            changed[role] += 1
    print('forecast coverage', dict(changed), 'changed prices 0')


def audit(source):
    identified, frozen = binding(source)
    pins, cases, proposal, _ = evidence(source)
    data, reports = trials(source, ('id',))
    near(identified['evidence'], reports['id'])
    require(set(identified['decisions']) == set(PRICES), 'unregistered parameter')
    for label in BATCHES['id']:
        row = cases[label]
        parameter = TERMS[label][0]
        expected = decision(label, arms(row, pins[row['index']]), data[label])
        near(identified['decisions'][parameter], expected, label)
    compare(identified, frozen, proposal, cases, pins, data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    audit(published('codex-struct', parser.parse_args().revision))

#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m gfx1201_10.confirm_score [--write] [--ledger]. S8 resolution only."""

import argparse
from collections import Counter
from statistics import median

from gfx1201_9.panel import json_lines, read_lines
from gfx1201_9.record import gates, witness
from gfx1201_9.score import PRIMARY, measure
from gfx1201_10.acquire import log
from gfx1201_10.confirm import FOLDER, PLAN, prepare
from gfx1201_10.panel import RULE, SESSION
from gfx1201_10.record import TARGET as ORIGINAL_EDIT
from gfx1201_10.score import MEASUREMENTS, SCORES, between_runs, classify, combine, contrasts, process_clocks, recover
from gfx1201_10.worker import FROZEN, RECEIPTS, forecast
from graph_origami.evidence import encode, parse, publish, require, sha, unique, verified


ROWS = FOLDER / 'comparisons.jsonl'
SUMMARY = FOLDER / 'scores.json'
EDIT = RULE.with_name(SESSION + '-confirm.json')


def comparison(first, repeat, released, diagnostic):
    baseline = released['between']
    original = classify(first, None, baseline)
    second = classify(repeat, None, baseline)
    paired = classify(first, repeat, baseline)
    sensitivity = classify(first, repeat, diagnostic)
    require(first['log_ratio'] == released['log_ratio'] and original['floor'] == released['floor'], 'label drift')
    one = abs(original['log_ratio']) > original['floor']
    two = abs(second['log_ratio']) > second['floor']
    return dict(first=original['log_ratio'], second=second['log_ratio'], first_floor=original['floor'],
                second_floor=second['floor'], small=original['small'], first_clear=one, second_clear=two,
                first_s93=original['resolved'], released_s93=released['resolved'], full_s93=paired['resolved'],
                both=one and paired['replica_confirms'], opposite=one and two and not paired['replica_confirms'],
                full_floor_sensitivity=sensitivity['resolved'])


def counts(rows, pair):
    group = [row['deltas'][pair] for row in rows if pair in row['deltas']]
    fields = ('first_clear', 'second_clear', 'first_s93', 'released_s93', 'full_s93', 'both', 'opposite',
              'full_floor_sensitivity')
    result = {field: sum(entry[field] for entry in group) for field in fields}
    result.update(n=len(group), small=sum(entry['small'] for entry in group),
                  small_clear=sum(entry['small'] and entry['first_clear'] for entry in group),
                  small_confirmed=sum(entry['small'] and entry['both'] for entry in group),
                  smaller_in_second=sum(abs(entry['first']) > abs(entry['second']) for entry in group))
    return result


def results():
    batch = prepare(False)
    attempts = batch.audit()
    require(len(attempts) == len(batch.order) == 264, 'incomplete full confirmation')
    items = forecast()
    prices = {key: values[1] for key, values in items.items()}
    primary = unique((row['id'], measure(*items[row['id']][:2], row)) for row in read_lines(RECEIPTS)
                     if row['run'] == 'primary')
    repeat = unique((row['id'], measure(*items[row['id']][:2], row)) for row in attempts)
    released = unique((row['id'], row) for row in read_lines(MEASUREMENTS))
    require(list(primary) == list(repeat) == list(released), 'missing or reordered confirmation')
    original = parse(SCORES.read_bytes())
    fixed = original['between']
    diagnostic = between_runs(primary, repeat)
    paired = list(combine(primary, repeat, fixed))
    rows = []
    for key, entry in primary.items():
        deltas = {pair: comparison(delta, repeat[key]['deltas'][pair], released[key]['deltas'][pair],
                                   diagnostic[pair]['floor']) for pair, delta in entry['deltas'].items()}
        rows.append(dict(id=key, uid=entry['uid'], cohort=entry['cohort'], second_noise_sd=repeat[key]['noise_sd'],
                         second_null_median=repeat[key]['null_median'], deltas=deltas))
    checks, _ = gates(items, attempts)
    summary = dict(contract=witness(PLAN), contract_commit=batch.seal, original=witness(SCORES),
                   device=original['device'], protocol=original['protocol'], original_primary=original['primary'],
                   receipts=witness(FOLDER / 'receipts.jsonl'), chunks=witness(FOLDER / 'chunks.jsonl'),
                   comparisons=sha(json_lines(rows)), statuses=Counter(row['status'] for row in attempts),
                   slots=sum(len(row['event_us']) for row in attempts), gates=checks,
                   process_clocks=process_clocks(batch.chunks, attempts),
                   second_median_noise_sd=median(row['second_noise_sd'] for row in rows),
                   fixed_between=fixed, diagnostic_between=diagnostic,
                   definitions=dict(clear='above max(within, original between), before applying the small-effect rule',
                                    first_s93='first alone, no small effects admitted',
                                    released_s93='unchanged hash-subset confirmation',
                                    full_s93='first labels, confirmation from full repeat only for <3%',
                                    both='same sign and above floor twice, any size',
                                    opposite='above floor twice but signs differ',
                                    full_floor_sensitivity='full_s93 using all 240 pairs to estimate between'))
    for name in ('active', 'controls'):
        group = [row for row in paired if (row['cohort'] == 'control') == (name == 'controls')]
        observed = [row for row in rows if (row['cohort'] == 'control') == (name == 'controls')]
        stats = contrasts(group, prices, fixed)
        for pair, fields in stats.items():
            before = original[name][pair]
            fields['resolution'] = counts(observed, pair)
            require(fields['resolution']['released_s93'] == before['resolved'] and
                    fields['resolution']['full_s93'] == fields['resolved'] and
                    all(result['median_abs_log_error'] == before['methods'][key]['median_abs_log_error']
                        for key, result in fields['methods'].items()), 'wrong confirmation population')
        summary[name] = stats
        if name == 'active':
            summary['recovery'] = recover(group)
    return rows, summary


def record(summary):
    original = parse(PLAN.read_bytes())['original']
    result = parse(verified(RULE, FROZEN))
    verified(ORIGINAL_EDIT, original)
    result['evidence'].update(original=witness(ORIGINAL_EDIT), contract=witness(PLAN),
                              contract_commit=summary['contract_commit'], scores=witness(SUMMARY),
                              comparisons=witness(ROWS), receipts=summary['receipts'], chunks=summary['chunks'])
    result['measured_delta'] = dict(purpose='S8 repeat for sign confirmation only. Original failing primary stands.',
                                    active={key: row['resolution'] for key, row in summary['active'].items()},
                                    controls={key: row['resolution'] for key, row in summary['controls'].items()},
                                    definitions=summary['definitions'], units='ln(after/before) latency, positive slower',
                                    field='comparisons.jsonl -> deltas[contrast].first,second; no pooling',
                                    recovery=summary['recovery'], enable=False)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    rows, summary = results()
    publish(ROWS, json_lines(rows), args.write)
    publish(SUMMARY, encode(summary), args.write)
    publish(EDIT, encode(record(summary)), args.write)
    reading = summary['active'][PRIMARY]['resolution']
    print(reading)
    if args.ledger:
        log('confirm_score', FROZEN, 'Full repeat only; first-pass labels and failed primary unchanged',
            contract_commit=summary['contract_commit'], active_strict=reading, device=summary['device'],
            noise_sd=summary['second_median_noise_sd'], scores=sha(SUMMARY.read_bytes()), edit=sha(EDIT.read_bytes()))

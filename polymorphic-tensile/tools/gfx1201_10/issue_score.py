#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m gfx1201_10.issue_score [--write] [--ledger]."""

import argparse
from collections import Counter
from statistics import median

import numpy as np

from gfx1201_9.panel import json_lines, read_lines
from gfx1201_9.record import witness
from gfx1201_9.score import fraction, spearman
from gfx1201_10.acquire import log
from gfx1201_10.issue_decode import WINDOWS
from gfx1201_10.issue_gate import PROBE
from gfx1201_10.issue_predict import DRAWS, SEED
from gfx1201_10.issue_run import GATE_FILES, JOBS, RELEASE, TIMED, prepare
from gfx1201_10.panel import SESSION
from gfx1201_10.score import between_runs, combine, gains, metrics, process_clocks
from gfx1201_10.single import CASES, COUNT, OUT, PRICES, RULE
from gfx1201_10.traversal_predict import PAIR
from gfx1201_10.traversal_receipt import DEVICE
from gfx1201_10.traversal_score import measure
from graph_origami.evidence import encode, parse, publish, require, sha, unique


ROWS = OUT / 'measurements.jsonl'
SUMMARY = OUT / 'scores.json'
EDIT = RULE.with_name(SESSION + '-single-measured.json')


def comparison(actual, issue, reference, name):
    require(len(actual) == len(issue) == len(reference) == COUNT, 'incomplete test')
    draws = np.random.default_rng(SEED).integers(COUNT, size=(DRAWS, COUNT))
    errors = np.abs(np.subtract(actual, issue))
    baseline = np.abs(np.subtract(actual, reference))
    differences = np.median(errors[draws], axis=1) - np.median(baseline[draws], axis=1)
    limits = np.quantile(differences, [.025, .975]).tolist()
    return dict(n=COUNT, contrast=PAIR, method='issue', reference=name,
                difference_of_medians=float(np.median(errors) - np.median(baseline)),
                paired_gap_ci95=limits, closer=int(sum(errors < baseline)), worse=int(sum(errors > baseline)))


def method(rows, forecasts, between):
    ids = [row['id'] for row in rows]
    deltas = [row['deltas'][PAIR] for row in rows]
    actual = [delta['log_ratio'] for delta in deltas]
    resolved = [index for index, delta in enumerate(deltas) if delta['resolved']]
    hits = sum(actual[index] * forecasts[index] > 0 for index in resolved)
    moved = sum(forecasts[index] != 0 for index in resolved)
    return dict(nonzero=sum(value != 0 for value in forecasts), nonzero_resolved=moved,
                sign_hits=hits, sign=fraction(hits, len(resolved)), sign_if_moved=fraction(hits, moved),
                spearman=spearman(actual, forecasts), median_prediction=median(forecasts),
                median_abs_log_error=median(abs(label - estimate) for label, estimate in
                                            zip(actual, forecasts, strict=True)),
                gain=gains(ids, deltas, forecasts, between))


def score(primary, repeats, prices, contract):
    require(len(primary) == len(repeats) == COUNT and set(prices) == set(primary) == set(repeats),
            'incomplete release')
    support = contract['between_ids']
    require(len(support) == 32 and support == list(repeats)[:32], 'wrong between-run subset')
    between = between_runs(primary, {key: repeats[key] for key in support})
    require(between[PAIR]['n'] == 32, 'missing between pairs')
    floor = between[PAIR]['floor']
    rows = list(combine(primary, repeats, between))
    estimates = [prices[key]['contrasts'][PAIR]['log_ratio']['issue'] for key in primary]
    flat = [contract['secondary']['flat_issue']] * COUNT
    require(median(estimates) == flat[0], 'changed flat comparator')
    actual = [row['deltas'][PAIR]['log_ratio'] for row in rows]
    test = comparison(actual, estimates, [0.0] * COUNT, 'zero')
    test['passed'] = test['paired_gap_ci95'][1] < 0
    alternative = comparison(actual, estimates, flat, 'flat_issue')
    stats = metrics(rows, prices, PAIR, floor)
    for name, series in [('issue', estimates), ('flat_issue', flat)]:
        stats['methods'][name] = method(rows, series, floor)
    losses = {key: value['median_abs_log_error'] for key, value in stats['methods'].items()}
    for result in (test, alternative):
        require(losses['issue'] - losses[result['reference']] == result['difference_of_medians'], 'error drift')
    labels = [row['deltas'][PAIR] for row in rows]
    first = [abs(item['log_ratio']) > item['floor'] for item in labels]
    second = [abs(row['deltas'][PAIR]['log_ratio']) > max(floor, row['deltas'][PAIR]['floor'])
              for row in (repeats[key] for key in primary)]
    both = sum(clear and item['replica_confirms'] for clear, item in zip(first, labels, strict=True))
    paired = sum(left and right for left, right in zip(first, second, strict=True))
    confirmation = dict(first_clear=sum(first), second_clear=sum(second), both=both, opposite=paired - both,
                        first_alone=stats['resolved'] - stats['small_resolved'], full=stats['resolved'])
    return rows, dict(primary=test, vs_flat=alternative, between=between[PAIR], single=stats,
                      confirmation=confirmation, full_between_diagnostic=between_runs(primary, repeats)[PAIR])


def results():
    batch = prepare(False)
    attempts = batch.audit()
    require(len(attempts) == len(batch.order) == 2 * COUNT, 'missing job or postcheck')
    cases = unique((row['id'], row) for row in read_lines(CASES))
    prices = unique((row['id'], row) for row in read_lines(PRICES))
    runs = [unique((entry['id'], measure(cases[entry['id']], entry)) for entry in attempts
                   if entry['run'] == name) for name in ('issue_primary', 'issue_replica')]
    rows, summary = score(*runs, prices, parse(RELEASE.read_bytes()))
    slots = sum(len(entry['event_us']) for entry in attempts)
    summary.update(device={field: attempts[0][field] for field in DEVICE}, protocol=witness(PROBE),
                   forecast_commit=batch.forecast, release_commit=batch.seal, release=witness(RELEASE),
                   receipts=witness(TIMED / 'receipts.jsonl'), chunks=witness(TIMED / 'chunks.jsonl'),
                   measurements=sha(json_lines(rows)), statuses=Counter(row['status'] for row in attempts),
                   runs=Counter(row['run'] for row in attempts), process_clocks=process_clocks(batch.chunks, attempts),
                   slots=slots, checked_replays_including_warmups=slots * 5, equal_fill_pairs=len(attempts) * 4,
                   median_noise_sd=median(row['noise_sd'] for row in rows),
                   median_enqueue_over_event=median(row['enqueue_over_event'] for row in rows))
    return rows, summary


def record(summary):
    result = parse(RULE.read_bytes())
    result['evidence'].update(forecast_commit=summary['forecast_commit'], release_commit=summary['release_commit'],
                              freeze=witness(RULE), jobs=witness(JOBS), release=witness(RELEASE), probe=witness(PROBE),
                              paths=witness(WINDOWS), scores=witness(SUMMARY), gates=[witness(path) for path in GATE_FILES],
                              receipts=summary['receipts'], chunks=summary['chunks'],
                              score_code='tools/gfx1201_10/issue_score.py:score,results')
    result['measured_delta'] = dict(primary=summary['primary'], vs_flat=summary['vs_flat'], rows=witness(ROWS),
                                    field='join id+uid, deltas[wgm1/on].log_ratio; replicas separate',
                                    units='ln(wgm1/on) latency, positive is slower', single=summary['single'],
                                    between=summary['between'], confirmation=summary['confirmation'],
                                    device=summary['device'], runs=summary['runs'], statuses=summary['statuses'],
                                    equal_fill_pairs=summary['equal_fill_pairs'], enable=False,
                                    cost='argument-only; same grid, function, buffer sizes and workspace',
                                    attribution='combined change to setup arithmetic and tile order, not isolated issue')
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
    print(summary['primary'], summary['vs_flat'])
    if args.ledger:
        log('issue_score', summary['forecast_commit'], 'WGM positive-block issue on 96 fresh single-start bodies; '
            f"pass={summary['primary']['passed']}, no enablement", primary=summary['primary'],
            vs_flat=summary['vs_flat'], issue=summary['single']['methods']['issue'], device=summary['device'],
            noise_sd=summary['median_noise_sd'], scores=sha(SUMMARY.read_bytes()), edit=sha(EDIT.read_bytes()),
            release_commit=summary['release_commit'])

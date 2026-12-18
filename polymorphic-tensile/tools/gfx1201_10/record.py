#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.record [--write]."""

import argparse

from gfx1201_9.panel import json_lines
from gfx1201_9.record import witness
from gfx1201_10.panel import RULE, SESSION
from gfx1201_10.release import ADMISSIONS, JOBS, RELEASE
from gfx1201_10.score import MEASUREMENTS, SCORES, results
from gfx1201_10.worker import CHUNKS, FROZEN, PROTOCOL, RECEIPTS
from graph_origami.evidence import encode, git, parse, publish, require, verified


SEALED = '9c353c5bb32918f0b9fce6b1c10dba1a35620392'
TARGET = RULE.with_name(SESSION + '-measured.json')


def measured_record():
    require(git('log', '-1', '--format=%H', '--', str(RELEASE)) == SEALED, 'wrong timing release')
    rows, summary = results()
    require(json_lines(rows) == MEASUREMENTS.read_bytes() and encode(summary) == SCORES.read_bytes(), 'score drift')
    record = parse(verified(RULE, FROZEN))
    record['evidence'].update(freeze_commit=FROZEN, release_commit=SEALED, freeze=witness(RULE),
                              protocol=witness(PROTOCOL), admissions=witness(ADMISSIONS), jobs=witness(JOBS),
                              release=witness(RELEASE), receipts=witness(RECEIPTS), chunks=witness(CHUNKS),
                              scores=witness(SCORES), score_code='tools/gfx1201_10/score.py:results,score,metrics')
    for pattern in record['recovery_patterns']:
        target = pattern['proposal']
        pattern.update(outcome=summary['recovery'][target], cost='packed argument only, same loaded function',
                       contract='columns' if target in ('cap8', 'col') else 'rows' if target == 'row' else 'both')
        if target == 'cap8':
            pattern.update(uncapped_trigger=summary['recovery']['cap8_vs_col'],
                           guard='eight N tiles only; no cap-2 transfer claim')
        if target == 'strip':
            pattern.update(panel_ablation=summary['recovery']['panel_ablation'],
                           cost='same incumbent, distinct remap text and prepared A with gaps; packing not timed')
    passed = summary['primary']['passed']
    record['measured_delta'] = dict(
        primary=summary['primary'], units='paired ln(after/before) latency; positive slower, _pct fields use expm1',
        rows=witness(MEASUREMENTS), field='join id+uid to predictions; deltas[contrast].log_ratio; replica separate',
        active=summary['active'], controls=summary['controls'], stock_exact_zero=summary['stock_exact_zero'],
        device=summary['device'], runs=summary['runs'], statuses=summary['statuses'],
        gates=summary['gates'], replay_checks_including_warmups=summary['replay_checks_including_warmups'],
        prepacked_costs=summary['prepared_cost'], linked_extent='bytes excluding link padding, not library size',
        recovery=summary['recovery']['all'],
        enable='S9.4 candidate IDs under active[contrast].methods[method].gain.s94_ids. Not auto-enabled.',
        attribution='Latency change of the edit, not a measured channel cost. No counters.',
        verdict='Primary beats zero.' if passed else 'Primary does not demonstrate improvement over zero.')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    publish(TARGET, encode(measured_record()), parser.parse_args().write)

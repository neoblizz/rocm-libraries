#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.score [--write]."""

from itertools import combinations
from statistics import mean, median
import sys

import numpy as np

from demand.evaluate import ranks, rate
from graph_origami import score
from graph_origami.evidence import encode, publish, require, sha, verified
from graph_origami.extended_score import floor_and_delta
from usotail import hot, worker
from usotail.registry import EDITS, RESULTS


LOCAL = 'c9a6d5478c46bdb0ef32864b80fbff6bf3c9b00a'
RAW = 'f7e597ac1ccfb4267bb494870492ddcdb974980b'
SEED, DRAWS = 94206, 20000


def observe(item):
    slots = item['slots']
    require(len(slots) == 40 and [slot[0] for slot in slots] == [int(position in (1, 2)) ^ (block % 2)
            for block in range(10) for position in range(4)], 'wrong timing order')
    blocks, enqueue, load = [], [[], []], []
    for start in range(0, len(slots), 4):
        events, host = [[], []], [[], []]
        for arm, event, elapsed in slots[start:start + 4]:
            require(0 < event < 1e6 and 0 < elapsed < 1e6, 'invalid timing')
            events[arm].append(event)
            host[arm].append(elapsed)
            load.append(elapsed / event)
        blocks.append(events)
        for arm in (0, 1):
            enqueue[arm].append(mean(host[arm]))
    result = floor_and_delta(blocks, load)
    actual, floor = result['observed'], result['floor']
    return dict(key=item['key'], prices=item['prices'], **result, enqueue_us=list(map(median, enqueue)),
                signed_error_pp={name: price - actual for name, price in item['prices'].items()},
                direction='not resolved' if abs(actual) <= floor else 'slower' if actual > 0 else 'faster',
                magnitude_resolved=abs(actual) > 2 * floor)


def metrics(rows, planned, unit, methods):
    present = len(rows)
    groups = score.group_indices([row['key'][unit] for row in rows])
    count = len(groups)
    require(0 < count <= planned, 'empty or excess support')
    values = np.asarray([row['observed'] for row in rows])
    floors = np.asarray([row['floor'] for row in rows])
    signs, magnitudes = abs(values) > floors, abs(values) > 2 * floors
    require(np.isfinite(values).all() and (values > -100).all() and np.isfinite(floors).all()
            and (floors >= 0).all(), 'invalid observations')
    draws = np.random.default_rng(SEED).integers(count, size=(DRAWS, count))
    members = np.asarray(groups, dtype=int)
    require(members.ndim == 2 and members.size == present, 'complete equal-size groups required')
    samples = members[draws].reshape(DRAWS, present)
    models, boot, gaps = {}, {}, {}
    for method in methods:
        predicted = np.asarray([row['prices'][method] for row in rows])
        require(np.isfinite(predicted).all() and (predicted > -100).all(), 'invalid prediction')
        error = np.log1p(predicted / 100) - np.log1p(values / 100)
        absolute = score.medians(abs(error), groups)
        signed = score.medians(error, groups)
        boot[method] = np.median(absolute[draws], axis=1)
        models[method] = dict(median_absolute=score.median(absolute), absolute_ci=score.bounds(boot[method]),
                              median_signed=score.median(signed), signed_ci=score.bounds(np.median(signed[draws], axis=1)),
                              rank=ranks(predicted, values, samples), zeros=int((predicted == 0).sum()),
                              correct_sign=rate((predicted[signs] * values[signs] > 0).sum(), signs.sum()),
                              within_floor=rate((abs(predicted - values) <= floors)[magnitudes].sum(), magnitudes.sum()))
    for left, right in combinations(methods, 2):
        gaps[left + '-' + right] = dict(estimate=models[left]['median_absolute'] - models[right]['median_absolute'],
                                        ci=score.bounds(boot[left] - boot[right]))
    return dict(unit=unit, planned=planned, complete=count, paired_rows=present, median_pct=score.median(values),
                median_floor=score.median(floors), sign_resolved=rate(signs.sum(), present),
                magnitude_resolved=rate(magnitudes.sum(), present), models=models, gaps=gaps)


def descriptive():
    cases = hot.controller(LOCAL, 'check', RAW)
    rows = [observe(case) for case in cases]
    require(len(rows) == 6 and len({row['key']['uid'] for row in rows}) == 6, 'local coverage')
    summary = {unit: metrics(rows, 6, unit, ('ext', 'stock', 'zero')) for unit in ('uid', 'problem')}
    return dict(schema='usotail/score/1', cohort='local', descriptive_only=True, exposed=True,
                forecast=worker.PRE, forecast_sha256=sha(verified(hot.PRE, worker.PRE)),
                protocol=LOCAL, raw=RAW, raw_sha256=sha(verified(RESULTS / 'local-hot-raw.json', RAW)),
                seed=SEED, draws=DRAWS, rows=rows, summary=summary)


def projection(result):
    return dict(schema='codex-usotail/replication/1', edit_ops=['add_node(USO,mode=1)'],
                nodes=['USO', 'StaggerU', 'K_START_SPREAD', 'TIME'],
                edges=['clamp:USO1->StaggerU', 'perf:StaggerU->K_START_SPREAD', 'K_START_SPREAD -> TIME'],
                regime='Gated gfx1201 natural FP16 TN g=1 K=2048 only; descriptive, exposed.',
                predicted_delta=dict(path='USO1 -> clamp -> same incumbent analytical Origami(after) - Origami(before)',
                                     percent={item['key']['id']: item['prices'] for item in result['rows']}),
                measured_delta={item['key']['id']: dict(pct=item['observed'], floor=item['floor'],
                                direction=item['direction']) for item in result['rows']},
                evidence=dict(path='graph/origami/usotail/local-score.json', sha256=sha(encode(result))),
                transfer='none; not calibration and not an independent test of a subsequent channel term')


if __name__ == '__main__':
    outcome = descriptive()
    write = sys.argv[1:] == ['--write']
    publish(RESULTS / 'local-score.json', encode(outcome), write)
    publish(EDITS / 'codex-usotail-local-result.json', encode(projection(outcome)), write)
    for row in outcome['rows']:
        print(row['key']['index'], *[round(value, 5) for value in (*row['median_us'], *row['enqueue_us'],
              row['observed'], row['sd_pct'], row['floor'])], row['direction'], row['host_at_least_event'])
    print(outcome['summary']['uid']['gaps']['ext-zero'])

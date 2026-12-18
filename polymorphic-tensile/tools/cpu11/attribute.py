#!/usr/bin/env python3
"""Usage: python3 -B tools/cpu11/attribute.py --check|--write. CPU-only archive join."""

import argparse
from collections import Counter
import math
from pathlib import Path
from statistics import median
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / 'demand'))

from cpu11.panels import ARCHIVE, BASE, OUT, WORK, footprint
from gfx1201_9.score import spearman
from gfx1201_10.score import classify
from gfx1201_10.traversal_receipt import replay
from gfx1201_10.traversal_score import PAIR, measure
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified


SUMMARY = OUT / 'attribution.json'
EDIT = ROOT / 'graph/edits/codex-cpu11-wgm.json'
SIZES = {'multi': 240, 'secondary': 24, 'issue': 96}
SEED = 1217
DRAWS = 10000


def counterfactual(case, price, work):
    """A replay of the one frozen term, not a combined price or a latency bound."""
    require(case['code'] == work['code'] and case['threads'] % 32 == 0 and work['valu_slots'] == 33,
            'unverified vector work')
    require(work['steps'] == (case['grid'] + 63) // 64 and 0 < work['live'] <= case['grid'] and
            (work['live'] % 32 == 0 or work['live'] == case['grid']), 'invalid geometry')
    cycles = -33 * ((case['threads'] // 32 + 1) // 2) * work['steps']
    require(cycles == work['issue_cycles'] < 0, 'wrong issue cost')
    before, after = (price['ends'][arm] for arm in ('on', 'wgm1'))
    for index, (arm, mapping) in enumerate((('on', 8), ('wgm1', 1))):
        result = footprint(case, mapping, work['live'])
        require(result['dispatch'] == price['dispatch_sha256'][index] and result['requested'] == work['requested']
                and result['distinct'] == work['distinct'][arm], 'wrong locality trace')
    stock = before['cycles']['stock']
    require(stock == after['cycles']['stock'] > 0 and before['cycles']['traffic'] == after['cycles']['traffic'],
            'stock or traffic not flat')
    issue = math.log(stock / (stock - cycles))
    contrast = price['contrasts'][PAIR]
    if 'issue' in contrast['log_ratio']:
        require(work['window'] == price['window'] and before['cycles']['issue'] == stock - cycles and
                after['cycles']['issue'] == stock and stock - (stock - cycles) == contrast['delta_cycles']['issue'] and
                math.isclose(issue, contrast['log_ratio']['issue'], abs_tol=1e-14), 'issue freeze mismatch')
    byte_delta = [right - left for left, right in zip(work['distinct']['on'], work['distinct']['wgm1'], strict=True)]
    traffic = {key: after['traffic'][key] - value for key, value in before['traffic'].items()}
    return dict(issue=issue, issue_cycles=cycles, serial=contrast['log_ratio']['serial_l2'],
                serial_cycles=contrast['delta_cycles']['serial_l2'], requested=sum(work['requested']),
                distinct=sum(byte_delta), distinct_a=byte_delta[0], distinct_b=byte_delta[1],
                misses=traffic['l2_miss_bytes'], dram=traffic['dram_read_bytes'], phase=traffic['concentration'])


def inputs():
    """Refuse a different panel, mismatched packet or receipt, missing repeat, or changed classification."""
    evidence = {}

    def lines(path):
        raw = WORK.read_bytes() if path == WORK else verified(path, BASE)
        evidence[str(path.relative_to(ROOT))] = sha(raw)
        return [parse(line) for line in raw.splitlines()]

    work = unique((item['id'], item) for item in lines(WORK))
    require(len(work) == len({item['code'] for item in work.values()}) == sum(SIZES.values()), 'not disjoint')
    groups = {name: [] for name in SIZES}
    for directory, prefix in ((ARCHIVE / 'wgm', 'wgm'), (ARCHIVE / 'single', 'issue')):
        receipts = unique(((item['run'], item['id']), item) for item in lines(directory / 'timed/receipts.jsonl'))
        panels, prices, labels = (lines(directory / f'{name}.jsonl') for name in ('panel', 'predictions', 'measurements'))
        for case, price, label in zip(panels, prices, labels, strict=True):
            key = case['id']
            trace = work.pop(key)
            require(all((item['id'], item['uid']) == (key, case['uid']) for item in (price, label, trace)),
                    'row identity mismatch')
            delta = label['deltas'][PAIR]
            runs = {}
            for run in ('primary', 'replica'):
                reference = label if run == 'primary' else label['replica']
                if reference is None:
                    continue
                receipt = receipts.pop((f'{prefix}_{run}', key))
                replay(case, price, receipt, True)
                measured = measure(case, receipt)
                runs[run] = measured['deltas'][PAIR]
                require(measured['null_median'] == reference['null_median'] and
                        runs[run]['log_ratio'] == reference['deltas'][PAIR]['log_ratio'], 'raw label mismatch')
            require(classify(runs['primary'], runs.get('replica'), delta['between']) == delta, 'changed resolution')
            result = counterfactual(case, price, trace)
            population = 'issue' if prefix == 'issue' else ('multi' if case['starts'] > 1 else 'secondary')
            groups[population].append(dict(**result, actual=delta['log_ratio'], resolved=delta['resolved'],
                                           residual=delta['log_ratio'] - result['issue'], clone=label['null_median'],
                                           repeat=runs.get('replica', {}).get('log_ratio')))
        require(not receipts, 'unexpected receipt')
    require(not work and {key: len(rows) for key, rows in groups.items()} == SIZES, 'incomplete population')
    return groups, evidence


def ranks(values, draws):
    """Twice the centered midranks after resampling. Ties include repeated bodies."""
    codes = np.unique(values, return_inverse=True)[1][draws]
    indices = np.arange(len(draws))[:, None]
    counts = np.zeros(draws.shape, dtype=np.int32)
    np.add.at(counts, (indices, codes), 1)
    centered = 2 * np.cumsum(counts, axis=1) - counts - draws.shape[1]
    return centered[indices, codes].astype(float)


def limits(samples):
    return np.round(np.quantile(samples, [.025, .975]), 9).tolist() if len(samples) else None


def association(predictor, response, draws):
    estimate = spearman(response, predictor)
    if estimate is None:
        return dict(rho=None, ci95=None, valid_draws=0)
    left, right = ranks(predictor, draws), ranks(response, draws)
    scale = np.sqrt((left ** 2).sum(axis=1) * (right ** 2).sum(axis=1))
    valid = scale > 0
    samples = (left * right).sum(axis=1)[valid] / scale[valid]
    return dict(rho=round(estimate, 9), ci95=limits(samples), valid_draws=len(samples))


def describe(rows):
    if not rows:
        return dict(n=0)
    return dict(n=len(rows), resolved=sum(row['resolved'] for row in rows),
                faster=sum(row['actual'] < 0 for row in rows),
                median_log={field: median(row[field] for row in rows) for field in
                            ('actual', 'issue', 'residual', 'clone')})


def summarize(rows):
    draws = np.random.default_rng(SEED).integers(len(rows), size=(DRAWS, len(rows)))
    repeated = [row for row in rows if row['repeat'] is not None]
    result = describe(rows)
    for field in ('actual', 'issue', 'residual', 'clone'):
        values = np.array([row[field] for row in rows])
        result.setdefault('median_log_ci95', {})[field] = limits(np.median(values[draws], axis=1))
    result['repeat'] = dict(n=len(repeated), first_median=median(row['actual'] for row in repeated),
                            second_median=median(row['repeat'] for row in repeated),
                            second_residual=median(row['repeat'] - row['issue'] for row in repeated),
                            faster_both=sum(row['actual'] < 0 and row['repeat'] < 0 for row in repeated))
    result['changed'] = {field: sum(row[field] != 0 for row in rows) for field in
                         ('distinct', 'distinct_a', 'distinct_b', 'misses', 'dram', 'phase', 'serial')}
    result['model_flat'] = describe([row for row in rows if not any(row[key] for key in
                                    ('distinct_a', 'distinct_b', 'misses', 'dram', 'phase'))])
    result['lower_flat'] = describe([row for row in rows if not any(row[key] for key in ('misses', 'dram', 'phase'))])
    for field in ('distinct', 'misses'):
        result[field] = {name: describe([row for row in rows if np.sign(row[field]) == sign])
                         for name, sign in [('less', -1), ('same', 0), ('more', 1)]}
        result[field]['residual_sign_hits'] = sum(row['residual'] * row[field] > 0 for row in rows)
        result[field]['resolved_sign_hits'] = sum(row['resolved'] and row['actual'] * row[field] > 0 for row in rows)
    result['locality_joint'] = dict(Counter(
        f"distinct{int(np.sign(row['distinct'])):+},miss{int(np.sign(row['misses'])):+}" for row in rows))
    for field in ('issue', 'serial'):
        result[field] = dict(median_cycles=median(row[field + '_cycles'] for row in rows),
                             median_log=median(row[field] for row in rows),
                             median_abs_error=median(abs(row['actual'] - row[field]) for row in rows),
                             resolved_sign_hits=sum(row['resolved'] and row['actual'] * row[field] > 0 for row in rows))
    result['zero_median_abs_error'] = median(abs(row['actual']) for row in rows)
    result['associations'] = {}
    for field in ('issue', 'serial', 'distinct', 'misses'):
        def predictor(row):
            return row[field] / row['requested'] if field in ('distinct', 'misses') else row[field]

        response = 'actual' if field == 'issue' else 'residual'
        values = [predictor(row) for row in rows]
        result['associations'][field] = dict(
            response=response, **association(values, [row[response] for row in rows], draws),
            clone_rho=spearman([row['clone'] for row in rows], values),
            repeat_rho=spearman([row['repeat'] - (0 if field == 'issue' else row['issue']) for row in repeated],
                                [predictor(row) for row in repeated]))
    return result


def record(groups, evidence):
    scores = {name: summarize(rows) for name, rows in groups.items()}
    detail = dict(source=BASE, evidence=evidence, cohorts=scores,
                  units='After minus before, paired natural log latency. Signed traffic differences / total '
                        'requested sector bytes for ranks. Medians of per-body quantities, repeats not pooled.',
                  bootstrap=dict(seed=SEED, draws=DRAWS, unit='primary body', interval='percentile; descriptive'))
    edit = dict(session='codex-cpu11', edit_ops=['set(WorkGroupMapping=1)', 'observe(CONCURRENT_PANEL_BYTES)'],
                nodes=['WorkGroupMapping', 'WGM_POSITIVE_VALU', 'SETUP_ISSUE', 'CONCURRENCY_WINDOW',
                       'K_START_SPREAD', 'CONCURRENT_PANEL_BYTES', 'L2_MISS_BYTES', 'TIME'],
                edges=['WorkGroupMapping -> WGM_POSITIVE_VALU -> SETUP_ISSUE -> TIME',
                       'WorkGroupMapping -> CONCURRENCY_WINDOW',
                       'CONCURRENCY_WINDOW,K_START_SPREAD -> CONCURRENT_PANEL_BYTES',
                       'CONCURRENT_PANEL_BYTES -> L2 demand -> TIME (hypothesis; unpriced)',
                       'WorkGroupMapping -> replay order -> L2_MISS_BYTES -> lower service'],
                regime=dict(arch='gfx1201', GSU=1, LSU=1, batch=1, assignment='StaticGrid',
                            traversal='v3 +8 to +1, XCC=1, group=32; natural stagger. NOT a strict-USO test.',
                            n=SIZES, panel='phase-10 exposed; secondary belongs to wgm, issue to single'),
                predicted_delta=dict(path='same incumbent Origami after - before; flat stock and default traffic; '
                                          'diagnostic SETUP_ISSUE = -33 * ceil(waves/2) * timesteps cycles',
                                     stock_cycles=0, traffic_cycles=0, distinct_bytes_price=None,
                                     issue_cycles={key: score['issue']['median_cycles'] for key, score in scores.items()},
                                     issue_log={key: score['issue']['median_log'] for key, score in scores.items()},
                                     prospective='issue only on single; serial_l2 on wgm. No combined forecast.'),
                measured_delta={key: dict(n=score['n'], median_log=score['median_log']['actual'],
                                          resolved=score['resolved']) for key, score in scores.items()},
                costs='One argument edit. No additional launch, tensor storage, packing or workspace.',
                evidence=dict(path=str(SUMMARY.relative_to(ROOT)), sha256=sha(encode(detail)),
                              replay='tools/cpu11/attribute.py:inputs,summarize; tools/cpu11/native.py:trace',
                              freezes=['5549aed7a84', '4e9f0ca677e']),
                disposition='issue and locality co-vary; no causal fraction, coefficient or deployment', enable=False)
    return detail, edit


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    summary, rule = record(*inputs())
    publish(SUMMARY, encode(summary), args.write)
    publish(EDIT, encode(rule), args.write)
    for population, score in summary['cohorts'].items():
        print(population, score['n'], score['median_log'])

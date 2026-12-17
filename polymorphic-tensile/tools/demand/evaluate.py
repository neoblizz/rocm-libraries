#!/usr/bin/env python3
"""Usage: PYTHONPATH=polymorphic-tensile/tools python3 -B tools/demand/evaluate.py FREEZE_SHA DATA_SHA [--write]."""

from math import isfinite, log1p, sqrt
from statistics import NormalDist
import sys

import numpy as np

from attribution import FROZEN, IDENTITY, freeze
from graph_origami import score
from graph_origami.evidence import publish
from graph_origami.extended_score import floor_and_delta
from guard import HERE, check, encode, read, sha
from probe import OUT, ROOT, pinned
from validate import pairs


SCORES = OUT / 'scores.json'
RESULT = ROOT / 'graph/edits/codex-demand-measured.json'
ANALYSIS = ROOT / 'graph/edits/codex-demand-zero.json'
SEED, DRAWS = 94205, 20000


def rate(hits, total):
    hits, total = int(hits), int(total)
    check(0 <= hits <= total, 'invalid count')
    if not total:
        return dict(hits=0, total=0, fraction=None, ci=None)
    z95 = NormalDist().inv_cdf(.975)
    fraction = hits / total
    center = hits + z95**2 / 2
    radius = z95 * sqrt(hits * (1 - fraction) + z95**2 / 4)
    return dict(hits=hits, total=total, fraction=fraction,
                ci=[(center - radius) / (total + z95**2) if hits else 0.,
                    (center + radius) / (total + z95**2) if hits < total else 1.])


def rank_samples(values, draws):
    """Average ranks over ties for each draw, centered at the common mean rank."""
    keys, indices = np.unique(values, return_inverse=True)
    order = indices[draws]
    counts = np.zeros((len(draws), len(keys)), dtype=int)
    np.add.at(counts, (np.arange(len(draws))[:, None], order), 1)
    centered = counts.cumsum(axis=1) - (counts + len(values)) / 2
    return np.take_along_axis(centered, order, axis=1)


def ranks(predicted, observed, draws):
    coefficient = score.spearman(predicted, observed)
    if coefficient is None:
        return dict(spearman=None, ci=None, nonconstant_draws=0)
    left, right = rank_samples(predicted, draws), rank_samples(observed, draws)
    norm = np.sqrt((left * left).sum(axis=1) * (right * right).sum(axis=1))
    valid = norm > 0
    values = (left * right).sum(axis=1)[valid] / norm[valid]
    return dict(spearman=coefficient, ci=score.bounds(values) if len(values) else None, nonconstant_draws=len(values))


def summarize(rows, unit, methods, *, specific=False):
    groups = score.group_indices([row[unit] for row in rows])
    check(len(groups) == len(rows), 'one problem per UID required by A6')
    complete = [row for row in rows if row['refusal'] is None]
    count = len(complete)
    result = dict(planned=len(groups), complete=count, models={}, contrasts={})
    if not count:
        return result
    eligible = score.group_indices([row[unit] for row in complete])
    observed = np.array([row['observed'] for row in complete])
    floors = np.array([row['floor'] for row in complete])
    check(np.isfinite(observed).all() and np.isfinite(floors).all()
          and (observed > -100).all() and (floors >= 0).all(), 'invalid observation')
    sign, magnitude = abs(observed) > floors, abs(observed) > 2 * floors
    for label, mask in [('sign', sign), ('magnitude', magnitude)]:
        result[label] = dict(planned=rate(mask.sum(), len(groups)), complete=rate(mask.sum(), count))
    result.update(floor_median=score.median(floors), observed_median=score.median(observed),
                  observed_positive=int((observed > 0).sum()), resolved_positive=int((observed > floors).sum()))
    draws = np.random.default_rng(SEED).integers(count, size=(DRAWS, count))
    boot = {}
    models = result['models']
    for name in methods:
        predicted = np.array([row['prices'][name] for row in complete])
        check(np.isfinite(predicted).all() and (predicted > -100).all(), 'invalid forecast')
        errors = abs(np.log1p(predicted / 100.) - np.log1p(observed / 100.))
        losses = score.medians(errors, eligible)
        boot[name] = np.median(losses[draws], axis=1)
        correct = ((predicted * observed) > 0)[sign]
        close = (abs(predicted - observed) <= floors)[magnitude]
        models[name] = dict(median_error=score.median(losses), error_ci=score.bounds(boot[name]),
                            rank=ranks(predicted, observed, draws), zeros=int((predicted == 0).sum()),
                            correct_sign=rate(correct.sum(), len(correct)), within_floor=rate(close.sum(), len(close)))
    contrasts = [(method, 'zero') for method in methods if method != 'zero']
    if specific:
        check(all(row['ext_specific'] and row['prices']['ext'] != row['prices']['stock'] for row in complete),
              'ext-stock outside registered stratum')
        contrasts.append(('ext', 'stock'))
    for left, right in contrasts:
        gap = models[left]['median_error'] - models[right]['median_error']
        result['contrasts'][left + '-' + right] = dict(gap=gap, ci=score.bounds(boot[left] - boot[right]))
    return result


def observation(price, sample):
    item = {key: price[key] for key in (*IDENTITY, 'refusal')}
    if price['refusal'] is not None:
        check(sample is None, 'timed refusal')
        return item
    check(sample is not None and sample['refusal'] is None, 'missing timed frame')
    blocks, host = sample['blocks'], sample['host']
    check(all(isfinite(value) and value > 0 for pair in blocks for arm in pair for value in arm)
          and all(isfinite(value) and value > 0 for value in host), 'invalid slot')
    observed = floor_and_delta(blocks, host)
    prices = {name: price['delta_pct'][name] for name in ('stock', 'ext', 'zero')}
    check(prices['zero'] == 0 and prices['ext'] == price['delta_pct']['demand'], 'baseline or identity drift')
    return dict(item, **observed, prices=prices, ext_specific=price['ext_specific'])


def panels(rows, primary):
    for field in ('id', 'uid', 'problem', 'index', 'symbol', 'text'):
        check(all(row[field] is not None for row in rows) and len({row[field] for row in rows}) == len(rows),
              'missing or duplicate ' + field)
    methods = ['zero', 'stock'] + (['ext'] if primary == 'ext' else [])
    strata = dict(pooled=rows, active=[row for row in rows if row['stratum'] != 'inactive'],
                  l2_size=[row for row in rows if row['l2_label']], larger=[row for row in rows if not row['l2_label']])
    for name in ('low', 'high', 'inactive'):
        strata[name] = [row for row in rows if row['stratum'] == name]
    if primary == 'ext':
        strata['ext_specific'] = [row for row in rows if row.get('ext_specific')]
    reports = {unit: {name: summarize(cases, unit, methods, specific=name == 'ext_specific')
                      for name, cases in strata.items()} for unit in ('uid', 'problem')}
    check(encode(reports['uid']) == encode(reports['problem']), 'A6 units must agree one to one')
    gap = reports['uid']['pooled']['contrasts'][primary + '-zero']
    verdict = 'win' if gap['ci'][1] < 0 else 'loss' if gap['ci'][0] > 0 else 'inconclusive'
    if all(row['refusal'] is not None or row['prices'][primary] == 0 for row in rows):
        check(gap == dict(gap=0., ci=[0., 0.]), 'nonzero difference from identical predictions')
        verdict = 'tie_by_construction'
    inactive = strata['inactive']
    check(len(inactive) == 20, 'wrong control count')
    hits = sum(row['refusal'] is None and abs(row['observed']) <= row['floor'] for row in inactive)
    return reports, dict(primary=primary + '-zero', **gap, verdict=verdict, specificity=rate(hits, len(inactive)),
                         specificity_pass=hits >= 15, demand='identity only; no identified increment')


def distribution(rows, rng):
    complete = [row for row in rows if row['refusal'] is None]
    count = len(complete)
    check(count and len({row['uid'] for row in rows}) == len(rows), 'empty or repeated UID')
    logs = np.array([row['log_ratio'] for row in complete])
    deltas = np.array([row['observed'] for row in complete])
    floors = np.array([row['floor'] for row in complete])
    draws = rng.integers(count, size=(DRAWS, count))
    sample = np.median(np.abs(logs)[draws], axis=1)
    first, center, third = np.quantile(logs, [.25, .5, .75], method='linear').tolist()
    resolution = {}
    for threshold in (1, 2):
        faster = (deltas < -threshold * floors).sum()
        slower = (deltas > threshold * floors).sum()
        resolution[str(threshold)] = {
            name: dict(complete=rate(hits, count), planned=rate(hits, len(rows)))
            for name, hits in [('faster', faster), ('slower', slower), ('either', faster + slower)]}
    return dict(planned=len(rows), complete=count, median_log_ratio=center, q25=first, q75=third, iqr=third - first,
                median_abs_log_ratio=score.median(abs(logs)), abs_ci=score.bounds(sample), resolution=resolution), sample


def missed_signal(rows):
    active = [row for row in rows if row['stratum'] != 'inactive']
    inactive = [row for row in rows if row['stratum'] == 'inactive']
    rng = np.random.default_rng(SEED)
    exposed, sample_active = distribution(active, rng)
    controls, sample_inactive = distribution(inactive, rng)
    ci = score.bounds(sample_active - sample_inactive)
    contrast = dict(gap=exposed['median_abs_log_ratio'] - controls['median_abs_log_ratio'], ci=ci,
                    positive_lower_bound=ci[0] > 0)
    detail = dict(active=exposed, inactive=controls)
    for name, cases in [('active_M', [row for row in active if row['axis'] == 'M']),
                        ('active_N', [row for row in active if row['axis'] == 'N']),
                        ('active_l2_size', [row for row in active if row['l2_label']]),
                        ('active_larger', [row for row in active if not row['l2_label']]),
                        ('inactive_l2_size', [row for row in inactive if row['l2_label']]),
                        ('inactive_larger', [row for row in inactive if not row['l2_label']])]:
        detail[name] = distribution(cases, np.random.default_rng(SEED))[0]
    return dict(missed_signal=contrast, strata=detail)


def evaluate(frozen, publication):
    seal = read(FROZEN)
    check(encode(freeze(seal['evidence']['attribution'])) == pinned(FROZEN, frozen), 'wrong graph or forecast')
    tools = [HERE / name for name in ('evaluate.py', 'validate.py', 'attribution.py')]
    tools += [ROOT / 'tools/graph_origami' / name for name in ('score.py', 'extended_score.py')]
    hashes = {str(path.relative_to(ROOT)): sha(pinned(path, frozen)) for path in tools}
    samples = pairs(frozen, publication)
    frame = read(OUT / 'forecast.json')
    panel = read(OUT / 'panel.json')
    check(panel['seed'] == SEED and panel['bootstrap'] == DRAWS, 'wrong bootstrap')
    rows = [observation(price, samples.get(price['id'])) for price in frame['rows']]
    plan = read(ANALYSIS)
    check(pinned(ANALYSIS, frozen) == encode(plan) and plan['evidence']['forecast_sha256'] ==
          sha(pinned(OUT / 'forecast.json', plan['evidence']['price_freeze'])), 'different price or analysis plan')
    check([row['id'] for row in rows if row['refusal'] is not None] == plan['regime']['unpriced']
          and len(samples) == plan['regime']['timed'], 'changed support')
    for row in rows:
        mapping = panel['kernels'][row['uid']]['recipe']['size']['staggerUMapping']
        check(mapping in (0, 1), 'unknown mapping')
        row['axis'] = 'inactive' if row['stratum'] == 'inactive' else ('M' if mapping == 0 else 'N')
        row['log_ratio'] = log1p(row['observed'] / 100.) if row['refusal'] is None else None
    primary = read(OUT / 'attribution.json')['primary']
    reports, decision = panels(rows, primary)
    description = missed_signal(rows)
    receipt = dict(freeze=frozen, measurement=publication, forecast_sha256=seal['evidence']['forecast_sha256'],
                   analysis_sha256=sha(encode(plan)),
                   measure_sha256=sha(pinned(OUT / 'measure.json', publication)),
                   gate_sha256=frame['gate_sha256'], score_code=hashes, draws=DRAWS, seed=SEED,
                   errors='median absolute log ratio error; paired differences of medians',
                   intervals='95% paired percentile in panel order; Wilson for rates; rank conditional on nonconstant')
    return dict(schema='demand/score/1', receipt=receipt, decision=decision, reports=reports,
                descriptive=description, rows=rows)


def graph_record(data):
    seal = read(FROZEN)
    graph = {key: seal[key] for key in ('edit_ops', 'nodes', 'edges', 'regime')}
    measured = []
    for row in data['rows']:
        item = {key: row[key] for key in ('id', 'uid', 'stratum', 'axis', 'l2_label', 'refusal', 'log_ratio')}
        if row['refusal'] is None:
            item.update(delta_pct=row['observed'], floor_pct=row['floor'], sign_resolved=abs(row['observed']) > row['floor'])
        measured.append(item)
    evidence = dict(data['receipt'], scores='graph/origami/demand/scores.json', score_sha256=sha(encode(data)),
                    raw='graph/origami/demand/measure.json', bitwise='graph/origami/demand/bitwise.json')
    return dict(schema='codex-demand/measured/1', **graph,
                predicted_delta=dict(path=seal['predicted_delta']['path'], rows='graph/edits/codex-demand-freeze.json',
                                     key='id', units=seal['predicted_delta']['units']),
                measured_delta=dict(units='100 * (median block USO1/OFF ratio - 1); positive slower', rows=measured),
                decision=data['decision'], missed_signal=data['descriptive']['missed_signal'],
                recovery_pattern=None, evidence=evidence)


if __name__ == '__main__':
    check(len(sys.argv) >= 3 and sys.argv[3:] in ([], ['--write']), __doc__)
    result = evaluate(*sys.argv[1:3])
    print(result['decision'])
    publish(SCORES, encode(result), bool(sys.argv[3:]))
    publish(RESULT, encode(graph_record(result)), bool(sys.argv[3:]))

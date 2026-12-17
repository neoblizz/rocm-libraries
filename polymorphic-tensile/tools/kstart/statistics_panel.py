#!/usr/bin/env python3
"""Usage: imported by kstart.score; paired whole-UID inference on sealed log changes."""

from math import log1p

import numpy as np

from demand.evaluate import ranks, rate
from graph_origami.evidence import encode, require
from graph_origami.score import bounds
from kstart.contrast import DRAWS, MINIMUM


METHODS = ('stock', 'ext', 'kstart', 'zero')
SEED = 94218
TAIL = .10


def paired(left, right, draws):
    return dict(gap=float(np.median(left) - np.median(right)),
                ci=bounds(np.median(left[draws], axis=1) - np.median(right[draws], axis=1)))


def summarize(rows, unit):
    require(unit in ('problem', 'uid') and len(rows) == len({row[unit] for row in rows}), 'repeated unit')
    complete = [row for row in rows if row['refusal'] is None]
    count = len(complete)
    report = dict(planned=len(rows), complete=count, coverage=rate(count, len(rows)))
    if not count:
        return report
    draws = np.random.default_rng(SEED).integers(count, size=(DRAWS, count))
    vectors = {}
    for contrast in ('active', 'sham', 'adjusted'):
        observed = np.array([row[contrast]['log'] for row in complete])
        floors = np.array([row[contrast]['floor'] for row in complete])
        require(np.isfinite(observed).all() and np.isfinite(floors).all() and (floors >= MINIMUM).all(),
                'nonfinite log change or invalid floor')
        levels = {}
        for level in (1, 2):
            resolved = np.abs(observed) > level * floors
            faster, slower = (observed < -level * floors).sum(), (observed > level * floors).sum()
            levels[str(level)] = dict(planned=rate(resolved.sum(), len(rows)), complete=rate(resolved.sum(), count),
                                      faster=rate(faster, count), slower=rate(slower, count),
                                      faster_planned=rate(faster, len(rows)), slower_planned=rate(slower, len(rows)))
        low, high = np.quantile(observed, [.25, .75]).tolist()
        report[contrast] = dict(median=float(np.median(observed)), median_absolute=float(np.median(abs(observed))),
                                quartiles=[low, high], iqr=high - low,
                                median_ci=bounds(np.median(observed[draws], axis=1)),
                                median_absolute_ci=bounds(np.median(abs(observed[draws]), axis=1)),
                                floor_quantiles=np.quantile(floors, [.25, .5, .75]).tolist(), resolution=levels)
        vectors[contrast] = observed, floors
    observed, floors = vectors['active']
    sham, sham_floors = vectors['sham']
    require(all(row['starts'] >= 2 for row in complete), 'nonactive held-out row')
    faster, slower = observed < log1p(-TAIL), observed > log1p(TAIL)
    report['tail'] = dict(threshold_pct=TAIL * 100, planned=rate((faster | slower).sum(), len(rows)),
                          complete=rate((faster | slower).sum(), count), faster=rate(faster.sum(), count),
                          slower=rate(slower.sum(), count))
    report['specificity'] = rate((abs(sham) <= sham_floors).sum(), count)
    report['active_minus_sham'] = paired(abs(observed), abs(sham), draws)
    signs, magnitudes = abs(observed) > floors, abs(observed) > 2 * floors
    models, errors = {}, {}
    for method in METHODS:
        predictions = np.array([log1p(row['prices'][method] / 100) for row in complete])
        require(np.isfinite(predictions).all() and (method != 'zero' or not predictions.any()), 'bad prediction')
        loss = abs(observed - predictions)
        errors[method] = loss
        models[method] = dict(median_error=float(np.median(loss)), ci=bounds(np.median(loss[draws], axis=1)),
                              nonzero=int((predictions != 0).sum()), rank=ranks(predictions, observed, draws),
                              sign_hit=rate(((predictions * observed > 0) & signs).sum(), signs.sum()),
                              magnitude_hit=rate(((loss <= floors) & magnitudes).sum(), magnitudes.sum()))
    report['models'] = models
    report['contrasts'] = {method + '-zero': paired(errors[method], errors['zero'], draws) for method in METHODS[:-1]}
    report['contrasts']['kstart-ext'] = paired(errors['kstart'], errors['ext'], draws)
    return report


def score(rows):
    require(rows and all(all(row[key] is not None for row in rows) and
                         len({row[key] for row in rows}) == len(rows) for key in
                         ('id', 'uid', 'index', 'symbol', 'body', 'problem')), 'held-out collision')
    frames = dict(all=rows, distinct=[row for row in rows if row['refusal'] is None and
                                     row['prices']['kstart'] != row['prices']['ext']])
    for field, labels in [('lane', ('bare', 'scheduled')), ('axis', ('M', 'N'))]:
        for label in labels:
            frames[label] = [row for row in rows if row[field] == label]
        require(sum(len(frames[label]) for label in labels) == len(rows), 'unknown stratum')
    result = {unit: {name: summarize(group, unit) for name, group in frames.items()}
              for unit in ('uid', 'problem')}
    require(encode(result['uid']) == encode(result['problem']), 'unit mismatch')
    primary = result['uid']['all']
    if not primary['complete']:
        return result, dict(verdict='unsupported', supported=False)
    comparisons = primary['contrasts']
    loss = comparisons['kstart-zero']
    outcome = ('tie' if loss['gap'] == 0. and loss['ci'] == [0., 0.] else 'better' if loss['ci'][1] < 0 else
               'worse' if loss['ci'][0] > 0 else 'inconclusive')
    sign_ci = primary['models']['kstart']['sign_hit']['ci']
    supported = (outcome == 'better' and comparisons['kstart-ext']['ci'][1] < 0 and sign_ci is not None
                 and sign_ci[0] > .5 and primary['specificity']['fraction'] >= .75
                 and primary['planned'] == primary['complete'])
    return result, dict(verdict=outcome, supported=supported, primary='uid/all/kstart-zero', **loss)

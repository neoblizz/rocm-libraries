"""Usage: tools/origami_eval.py score [--write]. Paired panel scoring, never model fitting."""

from collections import Counter, defaultdict
import json

import numpy as np

from graph_origami.evidence import OUT, publish, require
from graph_origami.outcomes import rows_and_receipt


SEED, DRAWS = 20261216, 10000
REPEAT = ('repeat', 'repeat_composite')


def group_indices(keys):
    groups = defaultdict(list)
    for index, key in enumerate(keys):
        groups[key].append(index)
    return list(groups.values())


def medians(values, groups):
    return np.array([np.median(values[group]) for group in groups])


def midranks(values):
    _, index, counts = np.unique(values, return_inverse=True, return_counts=True)
    return (counts.cumsum() - (counts - 1) / 2)[index]


def spearman(predicted, observed):
    if len(predicted) < 2 or not np.ptp(predicted) or not np.ptp(observed):
        return None
    return float(np.corrcoef(midranks(predicted), midranks(observed))[0, 1])


def draws(count):
    return np.random.default_rng(SEED).integers(count, size=(DRAWS, count))


def bounds(values):
    return np.quantile(values, [0.025, 0.975], method='linear').tolist()


def median(values):
    return float(np.median(values)) if len(values) else None


def resolution(mask, eligible):
    count = int(mask.sum())
    return dict(count=count, fraction=count / len(mask),
                fraction_with_floor=count / int(eligible.sum()) if eligible.any() else None)


def sign_interval(hits, problems):
    if not len(hits):
        return None
    groups = group_indices(problems)
    selected = draws(len(groups))
    correct = np.array([hits[group].sum() for group in groups])
    totals = np.array(list(map(len, groups)))
    return bounds(correct[selected].sum(axis=1) / totals[selected].sum(axis=1))


def evaluation(rows, models, *, fallback=False, noise=REPEAT):
    """Both the model and zero use the same rows, problems and bootstrap draws."""
    if not rows:
        return dict(rows=0, models={})
    problems = np.array([row['problem'] for row in rows])
    groups = group_indices(problems)
    uids = [row['uid'] for row in rows]
    incumbent_groups = group_indices(uids) if all(uids) else []
    observed = np.array([row['observed'] for row in rows])
    floors = np.array([row['floor'] if row['noise'] in noise else np.nan for row in rows])
    eligible = np.isfinite(floors)
    sign, magnitude = abs(observed) > floors, abs(observed) > 2 * floors
    logged = np.log1p(observed / 100.)
    zero_errors = medians(abs(logged), groups)
    resamples = draws(len(groups))
    zero_medians = np.median(zero_errors[resamples], axis=1)
    stats = {}
    for name in models:
        prices = [row['prices'][name] for row in rows]
        missing = prices.count(None)
        require(fallback or not missing, f'unpaired data for {name}')
        predicted = np.array([0. if price is None else price for price in prices])
        errors = abs(np.log1p(predicted / 100.) - logged)
        clustered = medians(errors, groups)
        correct = (predicted * observed > 0)[sign]
        close = (abs(predicted - observed) <= floors)[magnitude]
        gap_distribution = np.median(clustered[resamples], axis=1) - zero_medians
        stats[name] = dict(
            fallback=missing, ties=int((predicted == 0).sum()) - missing,
            spearman=spearman(predicted, observed), row_error=median(errors),
            problem_error=median(clustered), uid_error=median(medians(errors, incumbent_groups)),
            gap_vs_zero=median(clustered) - median(zero_errors), gap_ci=bounds(gap_distribution),
            correct_sign=int(correct.sum()), sign_accuracy=float(correct.mean()) if len(correct) else None,
            sign_ci=sign_interval(correct, problems[sign]), sign_error=median(errors[sign]),
            within_floor=int(close.sum()), magnitude_accuracy=float(close.mean()) if len(close) else None,
            magnitude_error=median(errors[magnitude]))
    return dict(rows=len(rows), problems=len(groups), known_uids=len(set(uids) - {None}),
                noise=Counter(row['noise'] for row in rows), floors=int(eligible.sum()),
                sign=resolution(sign, eligible), magnitude=resolution(magnitude, eligible), models=stats)


def panels(rows, methods):
    """The ledger is a separate zero-fallback policy, not analytical coverage."""
    result = {}
    for cohort in ('E', 'STRUCT', 'M4'):
        ledger = [row for row in rows if row['cohort'] == cohort]
        models = ['zero', 'p3_structure', *methods]
        controls = [name for name in ledger[0]['prices'] if name not in models]
        paired = [row for row in ledger if all(row['prices'][name] is not None for name in models)]
        result[cohort + '.paired'] = evaluation(paired, models + controls)
        for label in ('grid_match', 'strict_match'):
            result[cohort + '.' + label] = evaluation([row for row in paired if row[label]], models)
        for family in sorted({row['family'] for row in ledger}):
            result[f'{cohort}.paired.{family}'] = evaluation([row for row in paired if row['family'] == family],
                                                             models)
        if cohort == 'STRUCT':
            result['STRUCT.paired.split'] = evaluation([row for row in paired if row['family'] != 'cap'],
                                                        models + controls)
        if cohort != 'E':
            continue
        result['E.ledger'] = evaluation(ledger, models + controls, fallback=True)
        for family in sorted({row['family'] for row in ledger}):
            result['E.ledger.' + family] = evaluation([row for row in ledger if row['family'] == family],
                                                     models, fallback=True)
        for arch in sorted({row['arch'] for row in paired}):
            result['E.paired.' + arch] = evaluation([row for row in paired if row['arch'] == arch], models)
        for study, family in (('USO', False), ('StreamK', True)):
            held = [row for row in paired if (row['family'] == 'streamk+ws') == family]
            result['E.loco.' + study] = evaluation(held, models + controls)
        for label, group in (('pinned', [row for row in paired if row['pinned']]),
                             ('pinned_grid', [row for row in paired if row['pinned'] and row['grid_match']]),
                             ('queue', [row for row in paired if row['edit_id'].startswith('ws_')]),
                             ('static', [row for row in paired if row['edit_id'].startswith('sk_')])):
            result['E.paired.' + label] = evaluation(group, models)
        result['E.pure_repeat'] = evaluation(paired, models, noise=('repeat',))
        result['E.with_qualification'] = evaluation(paired, models, noise=REPEAT + ('qualification_sd',))
    return result


def document(rows, receipt, methods):
    receipt = dict(receipt, seed=SEED, resamples=DRAWS, primary='problem median absolute natural log ratio',
                   bootstrap='problem clusters, paired median gaps; resolved problems for sign rate',
                   eligibility='repeat including composite; sensitivity pure_repeat and with_qualification',
                   methods=methods)
    return dict(schema='graph-origami/score/1', receipt=receipt, panels=panels(rows, methods), rows=rows)


def report(path, data, write):
    def line(value):
        return json.dumps(value, allow_nan=False, sort_keys=True, separators=(',', ':'))

    header = line({key: data[key] for key in ('schema', 'receipt')})[:-1]
    panels = ',\n'.join(line(name) + ':' + line(panel) for name, panel in data['panels'].items())
    rows = ',\n'.join(map(line, data['rows']))
    publish(path, (header + ',\n"panels":{\n' + panels + '\n},\n"rows":[\n' + rows + '\n]}\n').encode(), write)
    for label in ('E.paired', 'E.ledger', 'E.loco.USO', 'E.loco.StreamK', 'STRUCT.paired', 'M4.paired'):
        panel = data['panels'][label]
        print(label, panel['rows'], {name: round(record['problem_error'], 6)
                                     for name, record in panel['models'].items()})


def stock(write):
    rows, receipt = rows_and_receipt()
    report(OUT / 'stock-scores.json', document(rows, receipt, ['stock']), write)

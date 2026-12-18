"""Usage: from add11.g1_score import observations, populations (GF only, after independent disclosure)."""

from collections import defaultdict
from math import copysign, expm1
from statistics import median

from add11 import forecast
from eval10 import score
from graph_origami.evidence import require
from perfwave9.score import log_ratio, measure


METHODS = ['F0', 'zero']
SEED = 11007
MINIMUM_LOG = .035


def resolution(case, first, repeat, drifts):
    between = max(MINIMUM_LOG, median(gap for other, gap in drifts.items() if other != case))

    def check(pair):
        edited, control = pair['ST'], pair['SU']
        change = edited['observed']
        threshold = max(between, abs(log_ratio(control['observed'])))
        mirror = max(edited['floor'], control['floor'])
        floor_pp = max(mirror, 100 * abs(expm1(copysign(threshold, change))))
        return abs(log_ratio(change)) > threshold and abs(change) > mirror, floor_pp

    observed = first['ST']['observed']
    small = abs(observed) < 3
    admissible, floor_pp = check(first)
    replicated, repeat_floor_pp = check(repeat)
    confirmed = observed * repeat['ST']['observed'] > 0 and replicated
    return dict(observed=observed, resolved=admissible and (not small or confirmed), small=small,
                confirmed=confirmed, between_pp=100 * expm1(between), between_log=between,
                floor_pp=floor_pp, repeat_floor_pp=repeat_floor_pp,
                drift_log=drifts[case], aa_log=abs(log_ratio(first['SU']['observed'])))


def measurements(run, gates):
    require(not run['failed'] and run['gates'] == gates and gates.keys() == set('STU') and
            gates['S'] == gates['U'] and gates['S'][0] == gates['T'][0] and
            all(len(entries) == 4 and all(code == 8 for code, _ in entries) for entries in gates.values()) and
            run['pairs'].keys() == {'ST', 'SU'}, 'GF gate or pair drift')
    return {key: measure(slots) for key, slots in run['pairs'].items()}


def observations(plan, document, prices, gates, first, repeat):
    forecast.validate(document)
    cases = [row['id'] for row in plan['rows']]
    require(plan['cohort'] == document['cohort'] == 'GF' and document['methods'] == METHODS and
            cases == plan['replicate'] == sorted(set(cases)) and len(cases) == 229 and
            document['rows'].keys() == prices.keys() == gates.keys() == first.keys() == repeat.keys() == set(cases),
            'incomplete registration or measurements')
    calls = {case: [measurements(batch[case], gates[case]) for batch in (first, repeat)] for case in cases}
    drifts = {case: abs(log_ratio(before['ST']['observed']) - log_ratio(after['ST']['observed']))
              for case, (before, after) in calls.items()}
    results = []
    for row in plan['rows']:
        case = row['id']
        entry = document['rows'][case]
        vector = entry['delta_pct'][forecast.EDIT]['edit']
        fields = ('uid', 'index', 'body', 'code', 'symbol', 'problem', 'ga', 'natural', 'parts', 'tiles')
        require(row['ga'] == 2 and all(row[key] == entry[key] for key in fields) and
                prices[case] == dict(zip(METHODS, vector, strict=True)), 'different GF incumbent or receipt')
        results.append(dict(case=case, predicted_pct=prices[case], direction=score.direction(row),
                            dtype=row['cell']['dtype'], layout=row['layout'], size_class=row['size_class'],
                            **resolution(case, *calls[case], drifts)))
    return results


def populations(rows):
    groups = defaultdict(list)
    for row in rows:
        groups['GA2'].append(row)
        for field in ('direction', 'dtype', 'layout', 'size_class'):
            groups[field + ':' + row[field]].append(row)
    result = {}
    for key, group in groups.items():
        summary = score.describe(group, METHODS, eligible=key.startswith('direction:'))
        summary['contrast'] = score.contrast_test(group, 'F0', 'zero', SEED)
        summary['aa_log_median'] = median(row['aa_log'] for row in group)
        summary['drift_log_median'] = median(row['drift_log'] for row in group)
        summary['between_log_median'] = median(row['between_log'] for row in group)
        result[key] = summary
    return result

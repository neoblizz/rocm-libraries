"""Usage: masked python3 -B -m burst12.transfer_audit seal|reveal. C32 per-stratum inference."""

from collections import Counter
from math import comb
from statistics import median

from burst12.transfer import AXES, SEEDS, STRATA
from eval10 import score as evaluation
from graph_origami.evidence import require
from perfwave9.noise import uid_drifts
from perfwave9.score import fraction, measure


def labels(panel, records):
    """Freeze outcomes without consulting any forecasts. Replicate floors never cross strata."""
    cases, repeats, rows = panel['first'], panel['repeat'], panel['rows']
    require(len(cases) == len(rows) and set(cases) == set(records['gate']) == set(records['first']) == rows.keys()
            and set(repeats) == set(records['repeat']) <= rows.keys() and len(repeats) == len(set(repeats))
            and all(len({row[key] for row in rows.values()}) == len(cases) for key in AXES), 'incomplete panel')
    samples = {}
    for phase in ('first', 'repeat'):
        samples[phase] = {}
        for key, evidence in records[phase].items():
            require(not evidence['failed'] and not records['gate'][key]['failed'] and set(evidence['pairs']) == {'ST'}
                    and evidence['gates'] == records['gate'][key]['gates'], 'failed or changed gate')
            samples[phase][key] = measure(evidence['pairs']['ST'])
    drifts = {kind: uid_drifts(dict(case=key, dp_pct=samples['first'][key]['observed'], repeat_pct=run['observed'])
                               for key, run in samples['repeat'].items() if rows[key]['reduction'] == kind)
              for kind in STRATA}
    result = []
    for key in cases:
        row, first, repeat = rows[key], samples['first'][key], samples['repeat'].get(key)
        gaps = drifts[row['reduction']]
        diagnostic = {name: row[name] for name in (*AXES, 'file', 'assignment', 'parts', 'dtype', 'layout',
                                                  'reduction', 'even', 'hints', 'macro', 'shape', 'tiles')}
        result.append(dict(diagnostic, case=key, observed=first['observed'], first=first, repeat=repeat,
                           drift_log=gaps.get(key), **evaluation.resolve(key, first, repeat, gaps)))
    return result


def sign(rows):
    resolved = [row for row in rows if row['resolved']]
    wins = losses = 0
    for row in resolved:
        hit = row['observed'] * row['predicted_pct']['F0'] > 0
        slower = row['observed'] > 0
        wins += hit and not slower
        losses += slower and not hit
    disagreements = wins + losses
    probability = (sum(comb(disagreements, count) for count in range(wins, disagreements + 1)) / (1 << disagreements)
                   if disagreements else None)
    faster = sum(row['observed'] < 0 for row in resolved)
    return dict(F0_only=wins, always_slower_only=losses, exact_one_sided=probability,
                unresolved=len(rows) - len(resolved), unresolved_fraction=fraction(len(rows) - len(resolved), len(rows)),
                faster=faster, slower=len(resolved) - faster, faster_fraction=fraction(faster, len(resolved)),
                slower_fraction=fraction(len(resolved) - faster, len(resolved)))


def sensitivity(rows):
    methods = {method: evaluation.audit_method(rows, method, False) for method in ('F0', 'zero')}
    return dict(n=len(rows), difference=methods['F0']['median_abs_log_error'] - methods['zero']['median_abs_log_error'],
                spearman=methods['F0']['spearman'], sign=sign(rows), gains=methods['F0']['gains'])


def stratum(rows, kind):
    files = sorted({row['file'] for row in rows})
    eligible = len(rows) >= 32 and len(files) >= 5
    primary = evaluation.contrast_test(rows, 'F0', 'zero', SEEDS[kind])
    repeated = [row for row in rows if row['repeat']]
    require(len(repeated) == (len(rows) + 3) // 4, 'wrong repeat coverage')
    controls = dict(repeats=len(repeated), median_repeat_pct=median(row['repeat']['observed'] for row in repeated),
                    median_first_repeat_gap=median(row['drift_log'] for row in repeated),
                    median_first_mirror_pp=median(row['first']['floor'] for row in rows))
    detail = evaluation.describe(rows, ('F0', 'zero'), eligible=eligible)
    return dict(detail, primary=primary, sign=sign(rows), descriptive_only=not eligible, controls=controls,
                files=Counter(row['file'] for row in rows),
                omit_file={name: sensitivity([row for row in rows if row['file'] != name]) for name in files},
                by_assignment=Counter(row['assignment'] for row in rows), by_p=Counter(row['parts'] for row in rows),
                by_dtype=Counter(row['dtype'] for row in rows), by_layout=Counter(row['layout'] for row in rows),
                even_steps=sum(row['even'] for row in rows), nonzero_hints=sum(any(row['hints']) for row in rows),
                area=Counter(row['macro'][0] * row['macro'][1] for row in rows),
                output_elements_log2_floor=Counter((row['shape'][0] * row['shape'][1]).bit_length() - 1 for row in rows))


def score(panel, prices, rows):
    require([row['case'] for row in rows] == panel['first'] and set(panel['first']) == prices['rows'].keys()
            and {row['case'] for row in rows if row['repeat']} == set(panel['repeat']), 'incomplete registered coverage')
    priced = []
    for row in rows:
        bill = prices['rows'][row['case']]
        require(bill['body'] == row['body'] and bill['reduction'] == row['reduction'] and bill['zero']['delta_pct'] == 0
                and bill['F0'] is not None, 'missing or substituted price')
        priced.append(dict(row, predicted_pct={key: bill[key]['delta_pct'] for key in ('F0', 'zero')}))
    groups = {kind: stratum([row for row in priced if row['reduction'] == kind], kind) for kind in STRATA}
    eligible = all(not result['descriptive_only'] for result in groups.values())
    passed = all(result['primary']['upper_below_zero'] for result in groups.values())
    return dict(strata=groups, joint_eligible=eligible, joint_pass=passed if eligible else None,
                scope='C32 complete priced panel; per-stratum repeat floors, firsts only, no pooled test or tariff')

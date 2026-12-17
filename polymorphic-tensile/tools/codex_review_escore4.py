#!/usr/bin/env python3
"""Usage: codex_review_escore4.py MAG_REV [--sensitivity] [--reliability] [--families] — E scores and R0 checks."""

import argparse
from collections import Counter, defaultdict
from statistics import median

from codex_review_corev3 import identifiers
from codex_review_cross4 import read
from codex_review_efreeze4 import FREEZE, LEDGER, LOCK, MODES, PRICES, SPLIT, audit
from codex_review_graphrows import exact
from codex_review_holdout4 import K12
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap, spearman
from codex_review_support4 import archive, collisions, keys, training


RESULT = '5fa30ac79d8'
SCORE = 'graph/eval/graph-mag2-e-score.json'
CAP = {('gfx1201', *shape, '1') for shape in [('14336', '512', '4096'), ('8192', '512', '8192'),
                                               ('28672', '512', '8192')]}
PREFIXES = ('p1_loco', 'p2_id', 'p2_id_gated', 'p2_sk', 'p3', 'p3_gated', 'p3_gated_priced')
ARMS = ['zero'] + [f'{name}_{mode}' for name in PREFIXES for mode in MODES]
AXES = ('family', 'arch', 'tier', 'rho_band', 'token_band')


def frame(target):
    records, eligible, spill, prices = audit(target)
    base = archive()
    sources = ('eval/predictions', 'eval/graph-mag-predictions', 'eval/graph-mag-sk-predictions')
    for name in sources:
        path = 'graph/' + name + '.csv'
        require(target.text(path) == base.text(path), 'control drift')
    first, second, stream = [identifiers(base, name) for name in sources]
    common = set(stream) & set(prices)
    require(common == {mid for mid in prices if prices[mid]['family'] == 'streamk+ws'}, 'SK coverage')
    universe = Counter(row['problem'] for row in second.values())
    present = Counter(row['problem'] for row in prices.values())
    exposed = set()
    for family, fit in training(base, records).items():
        group = {mid: row for mid, row in eligible.items() if row['family'] == family}
        exposed.update(collisions(group, {row['mid']: keys(row) for row in fit}))
    seen = {eligible[mid]['problem'] for mid in exposed}
    rows = []
    for mid, meta in prices.items():
        label = eligible[mid]
        problem = meta['problem']
        require((universe[problem] != present[problem]) == (label['problem'] in spill), 'partial problem')
        direct = label['noise_kind'].startswith('measured') and bool(label['noise_pct'])
        qualification = label['noise_kind'].startswith('source SD of N/A') and bool(label['noise_pct'])
        reference = label['solution'].isdigit()
        abstained = meta['p3_gated_abstain'] == '1'
        values = {name: meta[name] or '-' for name in AXES}
        exact(first[mid], usable=1)
        exact(second[mid], problem=problem, meas_pct=label['meas_pct'], noise_pct=label['noise_pct'])
        if mid in common:
            exact(stream[mid], problem=problem)
            near(float(stream[mid]['meas_pct']), float(label['meas_pct']))
        values.update(mid=mid, problem=problem, delta=float(label['meas_pct']), zero=0.,
                      whole=label['problem'] not in spill, noncap=label['problem'] not in CAP,
                      peer=keys(label).tile != K12, numeric=reference, indexed=reference and label['solution'] != '10793',
                      measured=direct, floor=direct or qualification, fresh=mid not in exposed,
                      fresh_problem=label['problem'] not in seen, admitted=not abstained)
        for mode in MODES:
            for name, table in [('p1_loco', first), ('p2_id', second), ('p2_id_gated', second), ('p2_sk', stream),
                                ('p3', prices), ('p3_gated', prices)]:
                if name == 'p2_sk' and mid not in common:
                    continue
                prefix = name[3:] if name.startswith(('p1_', 'p2_')) else name
                values[name + '_' + mode] = float(table[mid][prefix + '_' + mode + '_pct'])
            if not abstained:
                values['p3_gated_priced_' + mode] = values['p3_gated_' + mode]
        rows.append(values)
    print('count measured/qualification/proxy or treatment', sum(row['measured'] for row in rows),
          sum(row['floor'] and not row['measured'] for row in rows), sum(not row['floor'] for row in rows))
    return rows


def contrasts(rows, arm):
    return [Contrast(row['mid'], row['problem'], row[arm], row['delta']) for row in rows if arm in row]


def expected(data, intervals):
    grouped = defaultdict(list)
    for item in data:
        grouped[item.problem].append(item.losses())
    centers = [list(map(median, zip(*group))) for group in grouped.values()]
    pooled, null = map(median, zip(*(item.losses() for item in data)))
    typical, zero = map(median, zip(*centers))
    output = dict(rows=len(data), problems=len(grouped), rows_med=pooled, zero_rows_med=null, problems_med=typical,
                  zero_problems_med=zero, spearman=spearman(data) if len(data) >= 5 else None)
    if intervals and len(grouped) > 1:
        result = bootstrap(data, sort=False, seed=20261216, repeats=2000)
        near(result['points'].tolist(), [[pooled, null], [typical, zero]])
        output.update(rows_minus_zero=pooled - null, problems_minus_zero=typical - zero,
                      rows_minus_zero_ci95=result['intervals'][0].tolist(),
                      problems_minus_zero_ci95=result['intervals'][1].tolist())
    return output


def published_panels(rows, receipt):
    groups = dict(E=rows, A1_minus_cap_problems=[row for row in rows if row['noncap']],
                  A4_minus_K12=[row for row in rows if row['peer']],
                  A4_numeric_index=[row for row in rows if row['numeric']],
                  A4_whole_problems=[row for row in rows if row['whole']],
                  R10_indexed_noncustom_floor=[row for row in rows if row['indexed'] and row['floor']])
    require(groups.keys() - {'E'} == receipt['sensitivities'].keys(), 'missing sensitivity')
    for name, group in groups.items():
        yield name, group, receipt['E'] if name == 'E' else receipt['sensitivities'][name], True
    for axis in AXES:
        values = receipt['by_' + axis]
        require({row[axis] for row in rows} == values.keys(), 'incomplete breakdown')
        for label, scores in values.items():
            yield axis + '/' + label, [row for row in rows if row[axis] == label], scores, False


def brief(label, result):
    rho = result['rho']
    print(label, result['rows'], result['problems'], 'rho', '-' if rho is None else f'{rho:.6f}',
          'problem v zero, gap CI', *(f'{value:+.6f}' for value in (*result['points'][1], *result['intervals'][1])))


def verify(target):
    rows = frame(target)
    source = published('graph-mag-2', RESULT)
    timeline(source, ((RESULT, (SCORE,)),), start=FREEZE)
    require(target.text(SCORE) == source.text(SCORE), 'published results amended')
    report = read(source, SCORE)
    near(report, dict(bootstrap=dict(resamples=2000, seed=20261216), inputs=dict(
        E=dict(path=SPLIT, sha256=digest(source, SPLIT)), p3=dict(path=PRICES, sha256=LOCK),
        measurements=digest(source, LEDGER))))
    points = intervals = 0
    for name, group, saved, paired in published_panels(rows, report):
        require(set(saved) == {arm for arm in ARMS if any(arm in row for row in group)}, name)
        for arm in saved:
            result = expected(contrasts(group, arm), paired)
            require(result.keys() == saved[arm].keys(), (name, arm, 'output schema'))
            near(saved[arm], result, name + '/' + arm)
            points += 1
            intervals += 2 * ('rows_minus_zero_ci95' in result)
    print('verified arm panels and CIs:', points, intervals)
    for arm in ['p3_' + prefix + mode for prefix in ('', 'gated_', 'gated_priced_') for mode in MODES]:
        result = report['E'][arm]
        print(arm, result['rows'], result['problems'], 'rho', round(result['spearman'], 6), 'row v zero, problem v zero',
              *(round(result[key], 7) for key in ('rows_med', 'zero_rows_med', 'problems_med', 'zero_problems_med')),
              'CI', *[round(value, 7) for value in result['problems_minus_zero_ci95']])
    return rows


def independent(rows):
    cases = dict(E=rows)
    for name in ('noncap', 'peer', 'indexed', 'measured', 'fresh', 'fresh_problem', 'whole'):
        cases[name] = [row for row in rows if row[name]]
    cases['noncap_peer'] = [row for row in rows if row['noncap'] and row['peer']]
    cases['nonzero'] = [row for row in rows if row['admitted'] and row['p3_gated_structure'] != 0]
    for label, subset in cases.items():
        for prefix in ('p3_', 'p3_gated_priced_'):
            if label == 'nonzero' and prefix == 'p3_':
                continue
            for mode in MODES:
                arm = prefix + mode
                result = bootstrap(contrasts(subset, arm))
                brief(label + '/' + arm, result)


def reliability(rows):
    eligible = [row for row in rows if row['indexed'] and row['floor']]
    priced = [row for row in eligible if row['admitted']]
    require(len(priced) == 40, 'R10 support')
    cuts = dict(all=priced, peer=[row for row in priced if row['peer']],
                nonzero=[row for row in priced if row['p3_gated_structure'] != 0],
                abstained=[row for row in eligible if not row['admitted']])
    for arch in sorted({row['arch'] for row in priced}):
        cuts[arch] = [row for row in priced if row['arch'] == arch]
    for label, subset in cuts.items():
        print('R10', label, 'measured', sum(row['measured'] for row in subset), 'zeros',
              sum(not row['p3_gated_structure'] for row in subset), 'arch', dict(Counter(row['arch'] for row in subset)))
        for mode in MODES:
            arm = ('p3_' if label == 'abstained' else 'p3_gated_priced_') + mode
            brief(label + '/' + arm, bootstrap(contrasts(subset, arm)))


def families(rows):
    priced = [row for row in rows if row['admitted']]
    for panel, group, count in [('E', priced, 102), ('R10', [row for row in priced if row['indexed'] and row['floor']], 40)]:
        require(len(group) == count, 'priced frame changed')
        owners = defaultdict(set)
        for row in group:
            owners[row['problem']].add(row['family'])
        print(panel, 'problem counts by number of families', dict(Counter(map(len, owners.values()))))
        for family in sorted({row['family'] for row in group}):
            inside = [row for row in group if row['family'] == family]
            outside = [row for row in group if row['family'] != family]
            print(panel, family, 'arch/has floor/frozen zero -> rows', dict(Counter(
                (row['arch'], row['floor'], row['p3_gated_structure'] == 0) for row in inside)))
            for mode in MODES:
                arm = 'p3_gated_priced_' + mode
                label = '/'.join((panel, family, mode))
                brief(label + '/only', bootstrap(contrasts(inside, arm)))
                if not outside:
                    continue
                brief(label + '/omit', bootstrap(contrasts(outside, arm)))
                cut = [Contrast(row['mid'], row['problem'], 0. if row['family'] == family else row[arm],
                                row['delta']) for row in group]
                brief(label + '/cut', bootstrap(cut))
                comparison = bootstrap([Contrast(item.label, item.problem, row[arm], item.measured, item.predicted)
                                        for row, item in zip(group, cut, strict=True)])
                print(label, 'full minus cut, problem gap and CI', *(f'{value:+.6f}' for value in (
                    comparison['gaps'][1], *comparison['intervals'][1])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('--sensitivity', action='store_true')
    parser.add_argument('--reliability', action='store_true')
    parser.add_argument('--families', action='store_true')
    options = parser.parse_args()
    table = verify(published('graph-mag-2', options.graph))
    if options.sensitivity:
        independent(table)
    if options.reliability:
        reliability(table)
    if options.families:
        families(table)

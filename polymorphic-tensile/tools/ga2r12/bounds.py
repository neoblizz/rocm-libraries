"""Usage: tools/cover11/cpu.sh python3 -B -m ga2r12.bounds [--write]. Exposed inequalities, not prices."""

import argparse
from statistics import median

from eval10.score import gains as calls
from ga2r12 import exposed, probe
from ga3_10.frontier import CYCLES_PER_US
from graph_origami.evidence import encode, parse, publish, require, sha, verified


def arm_limit(gains, method):
    gaps, correct_target = [], 0
    for row in gains:
        source, target = (value / CYCLES_PER_US for value in row['cycles'][method])
        measured_s, measured_t = row['median_us']
        gaps.append(target - max(source, measured_s))
        correct_target += measured_t < source
    return dict(blocked_even_at_best_S=sum(gap >= 0 for gap in gaps), median_best_gap_us=median(gaps),
                measured_T_below_predicted_S=correct_target)


def envelope(row):
    pairs = list(row['cycles'].values())
    common = min(target - source for source, target in pairs)
    independent = min(target for _, target in pairs) - max(source for source, _ in pairs)
    require(independent <= common, 'invalid envelope')
    return common, independent


def gain(row):
    return row['resolved'] and row['observed'] < 0


def screen(rows, percent, methods=exposed.METHODS):
    size = round(len(rows) * percent / 100)
    require(0 < size <= len(rows), 'empty or invalid budget')
    ordered = sorted(rows, key=lambda row: row['elements'])
    edge = ordered[size - 1]['elements']
    preceding = [row for row in ordered if row['elements'] < edge]
    tied = [row for row in ordered if row['elements'] == edge]
    places = size - len(preceding)
    prior, available = sum(map(gain, preceding)), sum(map(gain, tied))
    prices = {method: sum(map(gain, sorted(rows, key=lambda row: row['predicted_pct'][method])[:size]))
              for method in methods}
    return dict(pairs=size, captures=prices, area=sum(map(gain, ordered[:size])),
                area_tie_range=[prior + max(0, places - len(tied) + available), prior + min(places, available)])


def verification(rows, methods):
    require(all(row['natural'] == 2 for row in rows), 'not GA2 split two')
    queue = sorted(rows, key=lambda row: (row['natural'], row['elements']))
    count = sum(map(gain, rows))
    budgets = {}
    for percent in (5, 10, 20, 30, 50):
        summary = screen(rows, percent, methods)
        size = summary['pairs']
        structural = sum(map(gain, queue[:size]))
        require(structural == summary['area'], 'order drift on fixed split')
        budgets[str(percent)] = dict(**summary, structural=structural, random_expected=size * count / len(rows))
    return dict(n=len(rows), gains=count, target_pct=10, budgets=budgets)


def supplement():
    raw = verified(probe.SOURCE, probe.H0)
    rows = [dict(row, natural=2) for row in map(parse, raw.splitlines())]
    sites = {}
    for name in exposed.SOURCES:
        panel = [row for row in rows if row['site'] == name]
        sensitive = {method: calls([row for row in panel if row['median_us'][1] < row['cycles'][method][0]
                                    / CYCLES_PER_US]) for method in ('P1', 'B')}
        sites[name] = dict(**verification(panel, exposed.METHODS), measured_T_below_predicted_S=sensitive)
    counts_only = verification([row for row in rows if row['site'] != 'SG'], exposed.METHODS)
    return dict(schema='ga2r12/exposed-screen/1', source=probe.SOURCE, sha256=sha(raw),
                structural='All natural GSU=2 per arms.geometry. Sort by (natural, MN, plan position). '
                           'Area drops natural. Random expectation = k*gains/n. Cost is pairs, not seconds.',
                sensitivity='W/L/U conditional on measured T median < predicted S; never a model or an upper bound.',
                sites=sites, pool_then_slurm_counts_only=counts_only)


def limits(rows):
    gains = [row for row in rows if gain(row)]
    require(gains and len({row['site'] for row in rows}) == 1, 'empty or mixed site')
    shared, separate = zip(*(envelope(row) for row in gains), strict=True)
    return dict(n=len(rows), gains=len(gains), needed_for_recall=4 * len(gains) // 25 + 1,
                median_pair_also_faster=sum(row['median_us'][1] < row['median_us'][0] for row in gains),
                arms={method: arm_limit(gains, method) for method in ('P1', 'B')},
                max_wins_shared_weights=sum(gap < 0 for gap in shared),
                max_wins_independent_weights=sum(gap < 0 for gap in separate),
                median_independent_gap_us=median(separate) / CYCLES_PER_US,
                screen={str(percent): screen(rows, percent) for percent in (10, 20, 30, 50)})


def report():
    raw = verified(probe.SOURCE, probe.H0)
    rows = list(map(parse, raw.splitlines()))
    return dict(schema='ga2r12/exposed-bounds/1', source=probe.SOURCE, sha256=sha(raw),
                population='Canonical resolved gains only for inequalities. All rows for screen, stable original order.',
                arms='Gap in us: predicted T minus max(predicted S, first median S); >= 0 precludes a gain '
                     'by moving S toward measured S without overshoot. Endpoint checks, not a deployable rule.',
                envelope='Upper bounds, not predictors: min(T-S) or min(T)-max(S) over P1,A,B,C endpoint bills '
                         'must be negative for any convex mixture with common or independent weights respectively.',
                sites={name: limits([row for row in rows if row['site'] == name]) for name in exposed.SOURCES})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(exposed.OUT / 'limits.json', encode(report()), args.write and not (exposed.OUT / 'limits.json').exists())
    publish(exposed.OUT / 'verification.json', encode(supplement()), args.write)

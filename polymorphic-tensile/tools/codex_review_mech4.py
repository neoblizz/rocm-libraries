#!/usr/bin/env python3
"""Usage: codex_review_mech4.py MECH_REV [--raw] — audit back-test scores; raw split replay is optional."""

import argparse
from collections import defaultdict
import json
from math import log1p
from statistics import median

from codex_review_graphrows import Snapshot
from codex_review_id4 import DIRECTORY, near, timeline
from codex_review_library import unique
from codex_review_model4 import percent
from codex_review_pub4 import BASE, ancestor, published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap, show
from codex_review_support4 import archive
from codex_review_transfer4 import FIELDS, LOCK, PRICES, cite, rebuild


REPORT = '289cdc640bd'
SUMMARY = DIRECTORY + 'scores.json'
EDITS = 'graph/edits/codex-mech-heldout.json'
HISTORICAL = '2692906ac14'
METHODS = (*FIELDS, 'zero')


def classify(rows):
    panels = defaultdict(list)
    for entry in rows:
        family, band = entry['cohort'], entry['regime']['stratum']
        if family == 'stream':
            require(band in ('S', 'P', 'W', 'C'), 'unknown stratum')
            names = ['SP', band] if band in ('S', 'P') else ['WC']
        elif family == 'split':
            names = ['split', 'split-' + band]
        elif family == 'p3':
            names = ['transfer-p3']
        else:
            require(family == 'label' and not entry['admitted'], 'unknown cohort')
            names = ['label-only-' + entry['reference']]
        for name in names:
            panels[name].append(entry)
    return panels


def sample(group, method='pred_pct', against='zero'):
    return [Contrast(item['key'], item['problem'], item[method], item['delta'], item[against]) for item in group]


def check_panel(saved, group):
    members = defaultdict(list)
    for item in group:
        members[item['problem']].append(item)
    require(len(set(saved['keys'])) == len(group) and set(saved['keys']) == {item['key'] for item in group}
            and set(saved['against']) == {'zero', 'off_pct'} and set(saved['problem_errors']) == set(members)
            and set(saved['scores']) == set(METHODS), 'panel identity')
    near(saved, dict(contrasts=len(group), kernels=len({item['kernel'] for item in group}), problems=len(members)))
    for key, rows in members.items():
        expected = {name: median(row['losses'][name] for row in rows) for name in METHODS}
        near(saved['problem_errors'][key], expected)
    for control in ('zero', 'off_pct'):
        comparisons = saved['against'][control]
        require(set(comparisons) == set(METHODS) - {control}, 'unpaired contrasts')
        for method, peer in comparisons.items():
            result = bootstrap(sample(group, method, control), seed=20261216)
            near(saved['scores'], dict(zip((method, control), result['points'][1].tolist(), strict=True)))
            lower, upper = result['intervals'][1].tolist()
            verdict = ('one problem' if len(members) == 1 else 'win' if upper < 0
                       else 'loss' if lower > 0 else 'unresolved')
            near(peer, dict(delta=float(result['gaps'][1]), ci95=[lower, upper], verdict=verdict))


def publication(target, rebuilt):
    timeline(target, ((REPORT, (SUMMARY, EDITS)),), start=PRICES)
    report, edits = [json.loads(target.text(path), object_pairs_hook=unique) for path in (SUMMARY, EDITS)]
    for source in (report, edits):
        near(source, dict(forecast_sha256=LOCK, forecast_commit=Snapshot(PRICES).rev))
    near(report, dict(seed=20261216, draws=10000, primary=['split', 'SP']))
    admitted = [item for edit in edits['edits'] for item in edit['predictions']]
    require(len(admitted) == 43 and all(entry['admitted'] for entry in admitted), 'wrong measured roster')
    joined = {}
    for entry in admitted + report['excluded_catalogue']:
        key = entry['key']
        require(key not in joined, 'duplicate published trial')
        source = rebuilt[key]
        near(entry, {field: value for field, value in source.items() if field not in ('delta', 'noise', 'measured_pct')})
        if source['admitted']:
            near(entry, dict(meas_pct=source['delta'], measured_pct=source['delta'], mid=key,
                             pred_anchored_pct=source['pred_pct']))
        else:
            near(entry, dict(measured_pct=None, catalogue_label_pct=source['delta']))
        values = source | {'zero': 0.}
        losses = {field: abs(log1p(source['delta'] / 100) - log1p(values[field] / 100)) for field in METHODS}
        near(entry, dict(noise_pct=source['noise'], losses=losses))
        joined[key] = values | {'losses': losses}
    groups = classify(joined.values())
    require(set(joined) == set(rebuilt) and groups.keys() == report['panels'].keys(), 'incomplete publication')
    for name, rows in groups.items():
        check_panel(report['panels'][name], rows)
    print('published: panels', len(groups), 'paired 95% intervals verified', 8 * len(groups))
    return groups


def sensitivity(name, group):
    data = sample(group)
    result = bootstrap(data)
    show(name, result)
    dropped = []
    for kernel in sorted({row['kernel'] for row in group}):
        keep = defaultdict(list)
        for item, row in zip(data, group, strict=True):
            if row['kernel'] != kernel:
                keep[item.problem].append(item.losses())
        if keep:
            losses = [tuple(median(column) for column in zip(*values, strict=True)) for values in keep.values()]
            model, zero = (median(column) for column in zip(*losses, strict=True))
            dropped.append(model - zero)
    if dropped:
        print('  kernels', len(dropped), 'leave-one gap range [%.7f,%.7f]' % (min(dropped), max(dropped)))


def repeated(group):
    from codex_review_tier3 import archive as split_plan
    from codex_review_tierraw import RAW, RELEASE, probes_checked, timings
    from codex_review_tierscore import ledger

    require(ancestor(HISTORICAL, BASE), 'unavailable archive')
    source, _, plan, probes = split_plan(Snapshot(HISTORICAL))
    _, records = probes_checked(source, plan, probes, RAW, RELEASE)
    frames = timings(source, plan, probes, RAW, records)
    saved = cite(archive(), 'data/graph_mag_split_cells_gfx1201.csv', 'cell_id', 'arm')
    raw, times = ledger(plan, frames, 'mean_us', False)
    rebuilt = []
    for row in group:
        key = row['cell']
        for arm in ('uso1', row['arm']):
            result = raw[key, arm]
            require(result['retained'] and len(times[key][arm]) == 4, 'wrong repeats')
            for field in ('delta_pct', 'floor_pct', 't_arm_us', 'null_med_pct', 'mad_pct'):
                near(float(saved[key, arm][field]), float(result[field]), field)
        changes = [percent(inc, edit) for inc, edit in zip(times[key]['uso1'], times[key][row['arm']], strict=True)]
        rebuilt.append(row | {'delta': median(changes)})
    print('largest absolute paired label shift %.6f pp' % max(abs(first['delta'] - second['delta'])
          for first, second in zip(group, rebuilt, strict=True)))
    return rebuilt


def audit(target, raw):
    groups = publication(target, rebuild(target))
    for name in ('split', 'split-under', 'split-full', 'SP', 'S', 'P', 'WC', 'transfer-p3'):
        sensitivity(name, groups[name])
    probes = cite(archive(), 'data/graph_mag_sk_cells_gfx942.csv', 'cell')
    keep = {row['cell'] for row in probes.values() if max(float(row[name]) for name in
            ('aa_null_pct', 'sk_null_pct')) <= 5}
    for name in ('SP', 'WC'):
        sensitivity(name + ' both floor checks', [row for row in groups[name] if row['cell'] in keep])
    if raw:
        sensitivity('split repeat ratios', repeated(groups['split']))
    return groups


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--raw', action='store_true', help='verify original split slots, recompute direct pairing')
    args = parser.parse_args()
    audit(published('codex-mech', args.revision), args.raw)

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m underfill.score gfx942|gfx1201 [--write]. No repricing."""

import argparse
from math import isclose

from graph_origami.evidence import encode, publish, require, sha
from splitcost.statistics import pair
from underfill.arms import METHODS, arm, paired_errors
from underfill.cap import LOCAL, PRIMARY
from underfill.design import EDITS, OUT, identity, series
from underfill.observations import evidence, predictions, probe_measurements
from underfill.protocol import ARMS, BOUNDS
from underfill.statistics import DRAWS, SEED, accuracy, arm_summary, endpoint_summary


def add_probe(frame, rows, summary):
    measured = probe_measurements(frame, summary, PRIMARY)
    mapping = {item['id']: item for item in rows if item['role'] == 'probe'}
    require(mapping.keys() == measured.keys(), 'not the registered probe cohort')
    for case, group in series(frame, PRIMARY).items():
        for item in group:
            key = item['id']
            estimate = mapping[key]
            require(estimate['level'] == item['level'] and estimate['reference'] == group[-1]['id']
                    and estimate['before'] == mapping[group[-1]['id']]['after'], 'inconsistent control')
            estimate.update(measured[key])
            if case in summary['passed']:
                estimate['base_arm'] = arm(summary['passed'][case], item['level'], estimate['after'])


def add_pairs(frame, rows, arch, summary):
    roster = {row['id']: row for row in frame['rows'] if row['role'] == 'panel' and row['arch'] == arch}
    pairs = [row for row in rows if row['role'] == 'panel']
    require(len(pairs) == len(roster) and {row['id'] for row in pairs} == roster.keys() and summary['arch'] == arch
            and summary['stage'] == 'panel' and summary['passed'].keys().isdisjoint(summary['refused'])
            and summary['passed'].keys() | summary['refused'].keys() == roster.keys(), 'incomplete paired scope')
    for item in pairs:
        key = item['id']
        row = roster[key]
        require(encode(identity(item)) == encode(identity(row)) and item['reference'] == key
                and item['before']['parts'] == 1 and item['after']['parts'] == row['parts']
                and item['measured_delta_pct'] is None, 'changed panel row')
        for method in METHODS:
            change = 100 * (item['after']['cycles'][method] / item['before']['cycles'][method] - 1)
            require(isclose(item['predicted_delta_pct'][method], change, rel_tol=1.e-13), 'wrong predicted change')
        item['multiwave_within_slots'] = any(state['multiwave_within_slots'] for state in row['activity'])
        if key in summary['refused']:
            item.update(refused=summary['refused'][key])
            continue
        record = summary['passed'][key]
        observation = pair(record)
        item.update(measured_delta_pct=observation.pop('observed'), noise_sd_pp=observation.pop('sd_pp'), **observation)
        if arch == PRIMARY:
            item['base_arm'] = arm(record, 0, item['before'])
            item['split_arm'] = arm(record, 1, item['after'])
            item['paired_errors'] = paired_errors(item['base_arm'], item['split_arm'])
        else:
            require(not record['busy'], 'local counter evidence prohibited')


def summarize(rows, arch):
    probes = [row for row in rows if row['role'] == 'probe']
    pairs = [row for row in rows if row['role'] == 'panel']
    report = dict(schema='underfill/score/1', arch=arch, descriptive=True, H1=None, H2=None,
                  bounds_sha256=BOUNDS, unit='uid', bootstrap_draws=DRAWS, seed=SEED, panel={})
    require(pairs and len(pairs) + len(probes) == len(rows) and len({row['id'] for row in rows}) == len(rows)
            and all(row['arch'] == arch for row in rows), 'invalid score frame')
    if arch == PRIMARY:
        require(probes and {row['level'] for row in probes} == set(range(7)), 'incomplete level coverage')
        report['probe'] = {str(level): arm_summary([row for row in probes if row['level'] == level], 'base_arm')
                           for level in range(7)}
        report['probe']['all'] = arm_summary(probes, 'base_arm')
    cuts = {'all': pairs}
    for stratum in ('long4', 'bridge2', 'near2'):
        cuts[stratum] = [row for row in pairs if row['stratum'] == stratum]
    for flag, name in ((True, 'multiwave_within_slots'), (False, 'others')):
        cuts[name] = [row for row in pairs if row['multiwave_within_slots'] == flag]
    for name, subset in cuts.items():
        require(subset, 'missing registered stratum')
        result = dict(accuracy=accuracy(subset))
        if arch == PRIMARY:
            result.update(endpoints=endpoint_summary(subset))
        report['panel'][name] = result
    return report


def score(arch, write=False):
    frame, pairs, metadata = evidence('panel', arch)
    if arch == PRIMARY:
        _, probes, probe_metadata = evidence('probe', arch)
        require(metadata['device'] == probe_metadata['device'], 'device drift across cohorts')
        record = predictions(frame, arch)
        record.update(id='codex-underfill-arms', timing=dict(probe=probe_metadata, panel=metadata))
        record['evidence']['graph/edits/codex-underfill-arms-freeze.json'] = ARMS
        add_probe(frame, record['rows'], probes)
    else:
        from underfill.panel import frozen_panel
        record = frozen_panel(frame, metadata['forecast_pin'])
        record.update(id='codex-underfill-local-panel', timing=dict(panel=metadata))
    add_pairs(frame, record['rows'], arch, pairs)
    summary = summarize(record['rows'], arch)
    summary['timing'] = record['timing']
    record['evidence'][f'graph/underfill/{arch}-score.json'] = sha(encode(summary))
    publish(OUT / f'{arch}-score.json', encode(summary), write)
    publish(EDITS / (record['id'] + '.json'), encode(record), write)
    print(arch, {name: item['vs_zero'] for name, item in summary['panel']['all']['accuracy']['models'].items()})
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=(PRIMARY, LOCAL))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    score(args.arch, args.write)

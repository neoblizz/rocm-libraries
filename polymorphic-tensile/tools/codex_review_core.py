#!/usr/bin/env python3
"""Usage: codex_review_core.py REV R51 [--peer REV]. Reconcile graph-core estimates to literal source lines."""

import argparse
from collections import Counter, defaultdict
from math import isfinite
from pathlib import Path
from statistics import mean, median

from codex_review_graphrows import Snapshot, delta, exact, groups, positive, unique
from codex_review_queue import require
from codex_review_ring import CASES, contrast, panel, replay


def estimate(rows, field):
    values = [float(row[field]) for row in rows]
    require(all(map(isfinite, values)), field)
    return median(values)


def expected(change, noise, base, count='', minimum=None):
    return dict(meas_pct=change, noise_pct=noise, base_us=positive(base), n=str(count), meas_min_pct=minimum)


def cv_rows(entry, rows, issues):
    by_arm = groups(rows, 'arm')
    require(len(by_arm) == 2, 'not two arms')
    baseline, = set(by_arm) & {('base',), ('shipped',), ('stagger',)}
    modified, = set(by_arm) - {baseline}
    before, after = by_arm[baseline], by_arm[modified]
    for item in rows:
        require(0 <= float(item['cv']) <= .2 and positive(item['min_us']) <= positive(item['mean_us']), 'CV or units')
        require(all(item[key] == entry[key] for key in 'MNK'), (entry['mid'], 'shape'))
    for group in (before, after):
        require(len({row['repeat'] for row in group}) == len(group), (entry['mid'], 'repeat'))
        unique(row['solution_index_used'] for row in group)
        unique(row['solution_name'] for row in group)
    if before[0]['solution_index_used'] != entry['solution']:
        issues['baseline index'].append(entry['mid'])
    if 'pick' in entry['edit_id'] and len({row['solution_name'] for row in rows}) == 1:
        issues['pick with unchanged symbol'].append(entry['mid'])
    if {row['repeat'] for row in before} != {row['repeat'] for row in after}:
        issues['asymmetric repeat IDs'].append(entry['mid'])
    if (before[0]['transA'], before[0]['transB']) != (entry['transA'], entry['transB']):
        issues['wrong transpose'].append(entry['mid'])
    base = estimate(before, 'mean_us')
    change = delta(estimate(after, 'mean_us'), base)
    minimum = None if entry['edit_id'].startswith('v2_') else delta(estimate(after, 'min_us'), estimate(before, 'min_us'))
    return expected(change, .7, base, f'{len(before)}+{len(after)}', minimum)


def remap(entry, rows, issues):
    option = entry['edit_id'].split('_')[-1]
    contrasts, nulls, anchors = [], [], []
    if 'order' in rows[0]:
        frames = []
        for sample in rows:
            frame = defaultdict(list)
            for pos, arm in enumerate(sample['order'].split('/'), 1):
                frame[arm].append(positive(sample[f'slot{pos}_us']))
            require(len(frame['on']) == 2, 'remap null')
            nulls.append(abs(delta(*frame['on'])))
            frames.append(frame)
        if len({sample['launches'] for sample in rows}) > 1:
            issues['mixed remap windows'].append(entry['mid'])
    else:
        frames = []
        for block in groups(rows, 'repeat').values():
            frame = defaultdict(list)
            for sample in block:
                require(sample['stage'] == 'bench' and sample['gate'], 'unverified remap slot')
                frame[sample['arm']].append(median(positive(sample[f'us{idx}']) for idx in range(1, 8)))
            require(all(len(pair) == 2 for pair in frame.values()), 'remap mirrors')
            nulls.append(abs(delta(mean(frame['null']), mean(frame['on']))))
            frames.append(frame)
    for frame in frames:
        anchors.append(mean(frame['on']))
        if option in frame:
            contrasts.append(delta(mean(frame[option]), anchors[-1]))
    if len(contrasts) != len(anchors):
        issues['anchor includes absent arm'].append(entry['mid'])
    return expected(median(contrasts), median(nulls), median(anchors), len(contrasts))


def summary(entry, rows, issues):
    field = entry['edit_id'].split('_')[-1]
    require(len({row['rep'] for row in rows}) == len(rows), 'repeated summary')
    require(all(row['shape'] == entry['shape'] and row['tokens'] == entry['N'] for row in rows), 'shape/tokens')
    if 'strict' in rows[0]:
        strict = sum(int(row['strict']) for row in rows)
        if not strict:
            issues['zero strict'].append(entry['mid'])
        require(strict in (0, len(rows)), 'mixed strict')
        field_nulls = 'null_pct'
    else:
        field_nulls = 'noise_pct'
    nulls = [abs(float(row[field_nulls])) for row in rows if row[field_nulls]]
    return expected(estimate(rows, field + '_mean_pct'), median(nulls) if nulls else None,
                    estimate(rows, 'base_mean_us'), len(rows), estimate(rows, field + '_min_pct'))


def source_row(entry, rows, issues):
    edit, sample = entry['edit_id'], rows[0]
    if edit.startswith(('v1', 'v2_', 'fairpair_')):
        return cv_rows(entry, rows, issues)
    if edit.startswith('remap_'):
        return remap(entry, rows, issues)
    if edit.startswith(('env_', 'uso_col_', 'optb_')):
        return summary(entry, rows, issues)
    if edit.startswith(('e3_', 'e3b_')):
        require(len(rows) == 2, 'E3 arms')
        arms = {row['arm']: row for row in rows}
        adding = edit.startswith('e3_')
        reference = arms['su0' if adding else 'shift1']
        changed = arms[edit.split('_')[-1]]
        require(all(row['n'] == '7' for row in rows), 'E3 repeats')
        base = positive(reference['median_mean_us'])
        amount = delta(changed['median_mean_us'], base)
        if adding:
            exact(entry, base_edit='remove_node(StaggerU)')
            require(abs(float(changed['delta_pct_vs_su0']) - amount) < .01, 'E3 units')
            amount = float(changed['delta_pct_vs_su0'])
        return expected(amount, .7, base, changed['n'])
    if edit == 'uso_q4':
        return expected(estimate(rows, 'delta_pct'), estimate(rows, 'noise_pct'), estimate(rows, 'off_us'), len(rows))
    require(len(rows) == 1, entry['mid'])
    if edit == 'e2_su0':
        require(abs(delta(sample['su0_us'], sample['base_us']) - float(sample['delta_pct'])) < .1, 'E2 units')
        if sample['dtype'] in ('D', 'I8II') and entry['dtype'] == 'f16':
            issues['wrong E2 dtype'].append(entry['mid'])
        require(sample['transpose'] == entry['transA'] + entry['transB'], 'E2 transpose')
        return expected(float(sample['delta_pct']), 4.35, sample['base_us'], sample['n_base'] + '+' + sample['n_su0'])
    if edit in ('uso1', 'uso2_col'):
        exact(sample, N_out=entry['M'], K=entry['K'], tokens=entry['N'], pin=entry['solution'])
        return expected(float(sample['delta_on' if edit == 'uso1' else 'delta_pol']), float(sample['floor']),
                        sample['off_us'])
    if edit.startswith('sk_'):
        exact(sample, M=entry['M'], N=entry['N'], K=entry['K'], B=entry['batch'], arm=edit.removeprefix('sk_'))
        change = 100 * float(sample['meas_delta_mean'])
        require(abs(change - delta(sample['edit_mean_us'], sample['inc_mean_us'])) < .05, 'stream units')
        if sample['sk_grid'] != sample['edit_final']:
            issues['planned grid not final'].append(entry['mid'])
        return expected(change, 100 * float(sample['floor_used']), sample['inc_mean_us'], sample['n_edit'],
                        100 * float(sample['meas_delta_mincall']) if sample['meas_delta_mincall'] else None)
    require(edit.startswith('ws_'), 'unknown contrast ' + edit)
    change = float(sample['mean_pct'])
    require(abs(change - delta(sample['edit_us'], sample['base_us'])) < .05, 'WS units')
    return expected(change, float(sample['floor_pct']), sample['base_us'], '6 blocks x 12 calls', float(sample['min_pct']))


def rings(root):
    revision = 'c6ed3a616b3'
    notes = Snapshot(revision).text('notes/codex-col-parity.md').splitlines()
    items, cells = panel(root, revision, False)
    results = {}
    for name, cell in cells.items():
        item = items[CASES[name][0]]
        _, blocks = replay(root, name, item, cell, False)
        null = contrast(blocks, 'NA')
        clocks = {arm: median(slot[1] for block in blocks for slot in block if slot[0] == arm) for arm in 'AC'}
        print('ring', name, 'A/C slot medians us', *(round(value, 4) for value in clocks.values()),
              'null median abs / SD', round(null[1], 4), round(null[5], 4))
        for pair in ('CA', 'RC', 'RA'):
            results[name, pair] = contrast(blocks, pair)[0], null[1], len(blocks), clocks['A']
    def value(entry):
        tag, location, line = entry['source'].split(':')
        require(tag == 'origin/pt/codex-col-parity@' + revision and
                location == 'polymorphic-tensile/notes/codex-col-parity.md', 'unbound ring note')
        name, baseline = notes[int(line)-1].split('|')[1:3]
        require('cell=' + name in entry['tags'].split(';'), 'ring identity')
        pin, _, height, width, depth, _ = CASES[name]
        exact(entry, M=height, N=width, K=depth, solution=pin)
        pair = entry['edit_id'].removeprefix('ccp_')
        measured, floor, count, incumbent = results[name, pair]
        require(abs(float(baseline) - incumbent) <= .005001, 'incumbent time')
        return expected(measured, floor, baseline, f'{count} blocks')
    return value


def audit(snapshot, root, peer=None):
    records = snapshot.csv('graph/measurements.csv')
    prior = peer.csv('graph/codex/core-replay.csv') if peer else None
    if prior:
        require(len(prior) == len(records), 'replay length')
    issues, failures = defaultdict(list), defaultdict(list)
    noise, observed, fields = Counter(), [], Counter()
    ring_value = rings(root)
    for index, entry in records.items():
        name, edit = entry['mid'], entry['edit_id']
        if edit.startswith('ccp_'):
            result = ring_value(entry)
            if edit == 'ccp_RC':
                issues['A time on C reference'].append(name)
        else:
            result = source_row(entry, list(snapshot.lines(entry['source'])), issues)
        for key, value in result.items():
            if key == 'n':
                agrees = entry[key] == value
            elif value is None:
                agrees = not entry[key]
            else:
                agrees = entry[key] and abs(float(entry[key]) - value) <= .000501
            if agrees:
                fields[key] += 1
            else:
                failures[key].append((name, entry[key], value))
        if prior:
            reference = prior[index]
            exact(reference, mid=name, peer=snapshot.rev[:11], line=index, edit=edit, source=entry['source'])
            require(abs(float(reference['reconstructed_pct']) - result['meas_pct']) < 5.01e-8, name)
        if edit.startswith(('e3', 'v1', 'v2', 'fairpair_')) or edit == 'e2_su0':
            noise['fixed ' + entry['noise_pct']] += 1
        else:
            noise['available' if entry['noise_pct'] else 'absent'] += 1
        observed.append(result['meas_pct'])
    require(len(observed) == len({row['mid'] for row in records.values()}), 'roster')
    print(snapshot.rev[:11], len(records), 'rows; peer checked:', bool(peer), 'fields:', dict(fields))
    print('noise attribution:', dict(noise))
    for label, names in issues.items():
        print('scope:', label, len(names), names[:5])
    for label, values in failures.items():
        print('ERROR', label, len(values), values[:3])
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    parser.add_argument('ring', type=Path)
    parser.add_argument('--peer')
    args = parser.parse_args()
    return audit(Snapshot(args.rev), args.ring, Snapshot(args.peer) if args.peer else None)


if __name__ == '__main__':
    raise SystemExit(main())

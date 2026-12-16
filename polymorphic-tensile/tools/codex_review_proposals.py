#!/usr/bin/env python3
"""Usage: codex_review_proposals.py REV. Check the published v2 success scorecard without choosing new edits."""

import argparse
from collections import Counter
import json
import math

from codex_review_graphrows import Snapshot, groups
from codex_review_library import unique
from codex_review_overlay import PROBLEM, key
from codex_review_phase3 import keyed
from codex_review_queue import require


LOOKUP = ['shape', 'N', 'dtype', 'solution']
CLAMP = 'none(USO only)'
COLUMN = 'add_node(USO,mode=2)'
LAYOUT = {CLAMP: 'remap_strip_off', 'add_node(PanelPitchA)': 'remap_strip_panel',
          'add_node(StripA)': 'remap_strip_strip'}


def equal(left, right):
    return math.isclose(float(left), float(right), abs_tol=1e-10)


def checks(entry, counts):
    measured = entry['measured']
    top = entry['graph_top']
    ranked = entry['ranked']
    require(top == ranked[0][0] and len({arm for arm, _ in ranked}) == len(ranked), 'top field')
    require(all(left[1] <= right[1] for left, right in zip(ranked, ranked[1:])), 'list order')
    best = entry['measured_best']
    require(measured[best] == min(value for value in measured.values() if value is not None), 'measured best')
    tie = sum(equal(value, ranked[0][1]) for _, value in ranked) > 1
    counts['listed'] += 1
    counts['unmeasured top'] += top not in measured
    counts['tied top'] += tie
    counts['credited'] += entry['top_is_measured_best']
    counts['literal exact'] += best == top
    counts['unique exact'] += best == top and not tie
    counts['credit without exact'] += entry['top_is_measured_best'] and best != top
    counts['worse than trigger'] += ranked[0][1] > entry['trigger_pred'] + 1e-10
    return best == top and not tie


def columns(rows, report, case):
    by_cell = groups(rows, *LOOKUP)
    counts = Counter()
    for entry in report:
        identity = tuple(entry['cell'].split('/'))
        candidates = {row['edit_id']: row for row in by_cell[identity]}
        column = next(candidates[edit] for edit in ('uso_col_col', 'uso2_col', 'ccp_CA') if edit in candidates)
        clamp = next(candidates[edit] for edit in ('uso_col_uso1', 'uso1') if edit in candidates)
        require(equal(entry['measured'][CLAMP], clamp['meas_pct']) and
                equal(entry['measured'][COLUMN], column['meas_pct']), 'reported comparison')
        require(key(column, PROBLEM) == key(clamp, PROBLEM), 'recorded geometry')
        paired = column['source'] == clamp['source']
        floor = max(float(row['noise_pct'] or 1) for row in (column, clamp))
        resolved = abs(float(column['meas_pct']) - float(clamp['meas_pct'])) > max(1., 3 * floor)
        require(resolved == entry['resolved'], identity)
        hit = checks(entry, counts)
        counts['paired'] += paired
        counts['has floor'] += bool(column['noise_pct'] and clamp['noise_pct'])
        counts['has pin'] += bool(column['solution'])
        if not paired:
            print('different acquisition', case, column['mid'], clamp['mid'], entry['cell'])
        counts['resolved'] += resolved
        counts['resolved exact'] += resolved and hit
        if hit:
            gap = abs(float(column['meas_pct']) - entry['ranked'][0][1])
            direct = bool(column['noise_pct']) and gap <= float(column['noise_pct'])
            if direct:
                print('exact in one', case, column['mid'], entry['cell'], 'gap', round(gap, 4))
            counts['exact and within one'] += direct
            counts['resolved exact and within one'] += direct and resolved
            counts['paired pinned resolved exact within one'] += bool(direct and paired and column['solution'] and resolved)
    print(case, dict(counts))
    return counts


def layout(rows, report):
    counts = Counter()
    for entry in report:
        match = [row for row in rows if row['edit_id'] in LAYOUT.values() and
                 '/'.join(key(row, ('shape', 'N'))) == entry['cell']]
        by_arm = keyed(match, 'edit_id')
        require(len({row['source'] for row in match}) == 1 and len(by_arm) == 3, 'layout frames')
        for arm, edit in LAYOUT.items():
            require(equal(entry['measured'][arm], by_arm[edit,]['meas_pct']), arm)
        checks(entry, counts)
        winner = by_arm[LAYOUT[entry['measured_best']],]
        error = abs(float(winner['meas_pct']) - entry['pred_best'])
        counts['measured best within one'] += error <= float(winner['noise_pct'])
        print('layout', entry['cell'], 'pairs tied', [term[0] for term in entry['ranked'][:2]],
              'best gap pp', round(error, 3), 'floor', winner['noise_pct'])
    print('layout score', dict(counts))
    return counts


def stream(snapshot, rows, report):
    data = keyed([row for row in rows if row['case'] == 'streamk'], 'shape', 'edit_id')
    stats, review = Counter(), Counter()
    for entry in report['cells']:
        row = data.pop((entry['cell'], entry['edit']))
        band = max(1., 3 * float(row['noise_pct'] or 1))
        measured = float(row['meas_pct'])
        require(equal(entry['meas'], measured) and entry['measured_gain'] == (measured < -band) and
                entry['measured_loss'] == (measured > band) and entry['graph_enables'] == (entry['pred'] < -band),
                row['mid'])
        enabled = entry['graph_enables']
        stats['enable_tp'] += enabled and measured < -band
        stats['enable_fp'] += enabled and measured >= -band
        stats['missed_gains'] += not enabled and measured < -band
        stats['enabled_but_slower'] += enabled and measured > band
        review['unvalidated'] += row['valid'] != 'yes'
        review['unvalidated proposed'] += enabled and row['valid'] != 'yes'
        if enabled and row['valid'] != 'yes':
            print('unvalidated proposal', row['mid'], row['shape'], row['edit_id'])
        review['proposals'] += enabled
        review['proposed within one'] += enabled and abs(entry['pred'] - measured) <= float(row['noise_pct'])
        review['proposed static hybrid'] += enabled and row['edit_id'] == 'sk_sk5_ws'
        if row['edit_id'].startswith('sk_'):
            source, = snapshot.lines(row['source'])
            review['proposed wrong grid'] += enabled and source['sk_grid'] != source['edit_final']
            review['proposed with original guard'] += enabled and source['guard'] == 'enable'
    require(not data and all(report[field] == count for field, count in stats.items()), 'streamk arithmetic')
    print('streamk', dict(stats), dict(review))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    snapshot = Snapshot(parser.parse_args().revision)
    report = json.loads(snapshot.text('graph/eval/success.json'), object_pairs_hook=unique)
    rows = [row for row in snapshot.csv('graph/measurements.csv').values() if row['valid'] != 'FAIL']
    by_key = groups(rows, *LOOKUP, 'edit_id')
    duplicate = Counter(label[-1] for label, values in by_key.items() if len(values) > 1)
    print('overwritten keys:', dict(duplicate))
    for case in ('column_mode', 'su_removal'):
        columns(rows, report[case]['result'], case)
    layout(rows, report['layout_remap']['result'])
    stream(snapshot, rows, report['streamk']['result'])
    for entry in report['option_b']['result']:
        values = [by_key[key_value][-1] for key_value in by_key if '/'.join(key_value[:2]) == entry['cell'] and
                  key_value[-1] in ('optb_run_uso1', 'optb_b4', 'optb_b8', 'optb_b16')]
        require(len(values) == 4, 'option B frame')
        print('option B', entry['cell'], 'different source frames', len({row['source'] for row in values}))
    return int(bool(duplicate))


if __name__ == '__main__':
    raise SystemExit(main())

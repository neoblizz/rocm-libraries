#!/usr/bin/env python3
"""Usage: codex_review_bridge4.py MAG_REV MECH_REV [--diagnose] — cuts, P3 anti-join and bridge faults."""

import argparse
from copy import deepcopy

from codex_review_cross4 import read
from codex_review_fanin4 import modules
from codex_review_holdout4 import holdout
from codex_review_id4 import near, timeline
from codex_review_limits4 import GUARD, PIN
from codex_review_mech4 import EDITS
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_transfer4 import FROZEN


BRIDGE = 'graph/codex-mech/bridge.json'
REVISION = 'b279c6bc647'
MEAS = 'graph/measurements.csv'
FILES = (EDITS, FROZEN, GUARD, MEAS, 'bench/remote/fe2_run.py')


def support(mag, target, rows, report):
    _, eligible, _ = holdout(mag)
    candidates = {row['key']: row for row in rows.values() if row['cohort'] == 'p3'}
    lines = target.csv(MEAS)
    matches = set()
    require(len(candidates) == 7 and candidates.keys() == report['p3_mid'].keys(), 'P3 roster')
    for key, entry in candidates.items():
        binding = report['p3_mid'][key]
        path, number = binding['source'].rsplit(':', 1)
        row = lines[int(number)]
        require(path == MEAS and row['mid'] == binding['mid'] and row['source'] == '; '.join(entry['evidence'][::-1])
                and row['mid'] not in eligible and row['exclude'].startswith('held-out only')
                and row['edit_id'] == 'p3_sk3' and row['case'] == 'streamk' and row['base_ref'] == 'incumbent'
                and float(row['base_us']) == entry['regime']['anchor_us'], 'P3 join')
        matches.add(binding['mid'])
    require(len(matches) == 7, 'duplicate historical MID')
    print('7 P3 direct citations; no exact E hits')


def faults(tool, view, row):
    original = view.v2['edges']
    unit, = [item for item in original if item['id'] == tool.UNIT]
    require(unit in original and tool.UNIT in row['paths'] and row['details']['transfers'] > 0, 'fault target')
    changed = {'unpriced': dict(magnitude=dict(form='unpriced', params=[])),
               'wrong sign': dict(sign='-' if unit['sign'] == '+' else '+'), 'wrong endpoint': dict(dst='TIME')}
    for label, delta in changed.items():
        require(any(unit[name] != value for name, value in delta.items()), 'ineffective mutation')
        yield label, [item if item is not unit else unit | delta for item in original], row
    for edge in (tool.UNIT, 'req:StreamK->WORKSPACE'):
        removed = [item for item in original if item['id'] != edge]
        require(len(removed) + 1 == len(original), 'missing fault edge')
        yield 'delete ' + edge, removed, row
    for field in ('inc_uid', 'sk3_index'):
        modified = deepcopy(row)
        del modified['identity'][field]
        yield 'missing ' + field, original, modified


def audit(mag, target, diagnose):
    timeline(target, ((REVISION, (BRIDGE,)),), start=PIN)
    report = read(target, BRIDGE)
    observed = read(target, EDITS)
    rows = {row['key']: row for group in observed['edits'] for row in group['predictions']}
    require(len(rows) == report['canonical_closures'] == 43, 'admitted trial count')
    support(mag, target, rows, report)
    with modules(target, 'codex_mech_bridge', FILES) as (tool, _):
        require(tool.check() == report, 'bridge reproduction')
        params = tool.Services(**observed['constants'])
        normal, idle, guard = tool.projection(), tool.projection(cut=True), tool.projection(guard=True)
        changed, abstentions = [], []
        for key, row in rows.items():
            near(tool.price(normal, row, params), row['pred_pct'])
            expected = row['pred_pct']
            missing = False
            if row['route'] == 'split':
                before, after = (row['details'][side] for side in ('base', 'edit'))
                expected = 100 * (after['serial'] / before['serial'] - 1)
                if abs(expected - row['pred_pct']) > 1e-10:
                    changed.append(key)
            else:
                missing = row['details']['transfers'] > 0
                if missing:
                    abstentions.append(key)
            near(tool.price(idle, row, params), expected)
            near(tool.price(guard, row, params), None if missing else row['pred_pct'])
        near(report, dict(changed_on_idle_cut=changed, unpriced_after_partial_guard=abstentions))
        print('changed/rejected', len(changed), len(abstentions))
        row = rows[abstentions[0]]
        accepted, attempts = [], 0
        original = normal.v2['edges']
        for label, edges, trial in faults(tool, normal, row):
            attempts += 1
            normal.v2['edges'] = edges
            try:
                value = tool.price(normal, trial, params)
            except (ValueError, KeyError, TypeError):
                continue
            finally:
                normal.v2['edges'] = original
            if value is not None:
                near(value, row['pred_pct'])
                accepted.append(label)
        print('bridge.price', row['key'], 'faults still priced at original value', len(accepted), '/', attempts, accepted)
        require(diagnose or not accepted, 'unverified reusable bridge inputs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('mech')
    parser.add_argument('--diagnose', action='store_true', help='report but allow known fault acceptances')
    options = parser.parse_args()
    audit(published('graph-mag-2', options.graph), published('codex-mech', options.mech), options.diagnose)

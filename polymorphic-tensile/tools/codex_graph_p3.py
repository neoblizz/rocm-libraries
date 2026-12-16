#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_p3.py [--check] (fetch origin pt/feature-enable-p3 first).

Transfer the unchanged CDNA paths to a separately archived acquisition.
This is neither a new GPU run nor an independent set of problem shapes.
"""

import argparse
import csv
import io
import json
import subprocess
from collections import Counter
from dataclasses import replace

from codex_graph_evidence import OUT, ROOT, Observation, check, cite, groups, percent, publish, stream_regime, table, unique
from codex_graph_model import SUBSTITUTIONS, metrics, pattern, trace


SOURCE = '772a96a6b385a36534504ca772dbd50192683713'
ARMS = {'sk3': 'sk3', 'sk4': 'queue', 'sk4_ws': 'steal'}


def read(arch, name):
    path = f'data/feature_enable_p3_{name}_{arch}.csv'
    data = subprocess.check_output(['git', 'show', f'{SOURCE}:polymorphic-tensile/{path}'], cwd=ROOT, text=True)
    reader = csv.DictReader(io.StringIO(data))
    for row in reader:
        check(None not in row and None not in row.values(), f'bad {path} record')
        yield dict(row, _path=path, _line=reader.line_num)


def predict(probe, arch):
    """Use the proposed static or dynamic grid, not the final summary."""
    static = stream_regime(probe, arch)
    check(probe['sk4_dyn_grid'] == probe['sk4_ws_dyn_grid'], 'queue grid changes on steal')
    dynamic = replace(static, grid=int(probe['sk4_dyn_grid']))
    regimes = dict(sk3=static, queue=dynamic, steal=dynamic, steal_increment=dynamic)
    prices = {edit: trace(regime, edit).delta() for edit, regime in regimes.items()}
    actions = [edit for edit in SUBSTITUTIONS['optional'] if edit in prices or edit == 'keep']
    choice = min(actions, key=lambda edit: prices.get(edit, 0.0))
    return regimes, prices, choice


def transfer(arch):
    plans = unique(read(arch, 'frozen'), 'cell')
    predictions = {key: predict(probe, arch) for key, probe in plans.items()}
    frames = groups(read(arch, 'measured'), 'cell')
    check(plans.keys() == frames.keys(), 'incomplete P3 join')
    for key, frame in frames.items():
        cell, = key
        probe = plans[key]
        inputs, prices, choice = predictions[key]
        if not frame[0]['arm']:
            check((arch, cell) == ('gfx942', '20') and len(frame) == 1 and not frame[0]['meas_delta_mean'],
                  'unexpected missing arm')
            continue
        arms = {row['arm']: row for row in frame}
        check(arms.keys() == ARMS.keys() and len(frame) == len(arms), 'not a complete P3 frame')
        check(len({row['cell_enable'] for row in frame}) == 1, 'inconsistent guard winner')
        for arm, action in ARMS.items():
            row = arms[arm]
            check(all(row[field] == probe[field] for field in ('M', 'N', 'B', 'K', 'solution', 'gsu_eff',
                                                               'file', 'tiles', 'iters', 'sk_grid')), 'plan mismatch')
            check(row['inc_valid'] == row['edit_valid'] == 'pass' and row['edit_launched_ok'] == '1',
                  'unverified arm')
            check(row['edit_effective'] == ('StaticGrid' if arm == 'sk3' else 'DynamicWorkQueue'),
                  'wrong effective mode')
            for edit in ([action, 'steal_increment'] if action == 'steal' else [action]):
                increment = edit == 'steal_increment'
                ref = 'queue' if increment else 'incumbent'
                delta = 100 * float(row['ws_vs_q_mean' if increment else 'meas_delta_mean'])
                floor = 100 * float(row['ws_vs_q_floor' if increment else 'guard_floor'])
                base = arms['sk4']['edit_mean_us'] if increment else row['inc_mean_us']
                check(abs(delta - percent(float(row['edit_mean_us']), float(base))) < 0.05, 'P3 ratio mismatch')
                source = cite(arms['sk4'], row) if increment else cite(row)
                pin = row['solution']
                observation = Observation('stream', 'p3-' + arch, cell, edit, inputs[edit], delta, floor,
                                          'source_guard', int(row['blocks']), source, cite(probe), pin,
                                          reference=ref, realized_grid=row['edit_final'])
                edit_id = 'cx.' + edit + '.' + pattern(observation).replace(' ', '-')
                if observation.realized_grid != str(observation.regime.grid):
                    observation = replace(observation, scope='intent', detail='grid mismatch')
                decision = 'keep' if row['cell_enable'] == 'inc' else ARMS[row['cell_enable']]
                yield observation, dict(edit_id=edit_id,
                                        predicted_pct=prices[edit], proposed=choice, enabled=decision,
                                        increment_guard=row['ws_increment'] if increment else '')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    rows = [entry for arch in ('gfx942', 'gfx950') for entry in transfer(arch)]
    check(len(rows) == 92, 'expected 23 menus, four comparisons each')
    graph = json.loads((ROOT / 'graph/edits/codex-graph-recovery.json').read_text())
    check({result['edit_id'] for _, result in rows} <= {edit['id'] for edit in graph['edits']}, 'unlinked path')
    content = [dict(revision=SOURCE[:11], **item.record(), **result) for item, result in rows]
    publish(OUT / 'p3-replay.csv', table(content), args.check)
    print('cell choices (proposal, guarded):', Counter(result['proposed'] + '/' + result['enabled']
                                                       for item, result in rows if item.edit == 'sk3'))
    for edit in (*ARMS.values(), 'steal_increment'):
        samples, prices = zip(*[(item, result['predicted_pct']) for item, result in rows if item.edit == edit])
        print(edit, metrics(samples, prices))


if __name__ == '__main__':
    main()

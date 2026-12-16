#!/usr/bin/env python3
"""Usage: codex_review_graphp3.py GRAPH_REV [--production P3_REV]. Reconcile the frozen transfer, CPU only."""

import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from codex_review_folds import contrast, indexed, metrics, predict, shape
from codex_review_graphrows import Snapshot, delta, exact, identity, match
from codex_review_phase3 import CELLS, keyed
from codex_review_queue import require


NAMES = {'inc': 'keep', 'sk3': 'sk3', 'sk4': 'queue', 'sk4_ws': 'steal'}
ARMS = {**{value: key for key, value in NAMES.items()}, 'steal_increment': 'sk4_ws'}
COMPARISONS = ['sk3', 'queue', 'steal', 'steal_increment']


@cache
def source(revision):
    return Snapshot(revision)


def replay(target, production):
    prices, measured = {}, {}
    cases = defaultdict(list)
    menus = defaultdict(dict)
    bindings = {}
    for arch in CELLS:
        data = production.csv(f'data/feature_enable_p3_measured_gfx{arch}.csv')
        bindings[f'gfx{arch}'] = keyed(data.values(), 'cell', 'arm')
    rows = indexed(target, 'p3-replay', 'study cell edit')
    primary = indexed(target, 'measurements', 'study cell edit')
    problems = {shape(item) for item in primary.values() if item['case'] == 'stream' and item['scope'] == 'test'}
    graph = json.loads(target.text('graph/edits/codex-graph-recovery.json'))
    edits = {record['id']: record for record in graph['edits']}
    for key, item in rows.items():
        archive = source(item['revision'])
        frozen, = archive.lines(item['geometry'])
        records = list(archive.lines(item['source']))
        arch, cell, edit = item['arch'], item['cell'], item['edit']
        arm = ARMS[edit]
        incremental = edit == 'steal_increment'
        require([record['arm'] for record in records] == (['sk4', 'sk4_ws'] if incremental else [arm]), key)
        for record in records:
            bound = bindings[arch][cell, record['arm']]
            exact(bound, identity_binding='compiled', edit_probe_ok=1, edit_launched_ok=1, inc_valid='pass',
                  edit_valid='pass', blocks=6, edit_effective='StaticGrid' if record['arm'] == 'sk3' else 'DynamicWorkQueue')
            for field in ('cell', 'arm', 'edit_uid', 'solution', 'file', 'inc_kernel', 'edit_kernel', 'edit_final',
                          'edit_effective', 'inc_mean_us', 'edit_mean_us', 'guard_floor', 'meas_delta_mean',
                          'cell_enable', 'ws_vs_q_mean', 'ws_vs_q_floor', 'ws_increment'):
                require(bound[field] == record[field], (key, field))
            exact(record, cell=cell, file=frozen['file'], solution=item['pin'], B=item['batch'], K=item['depth'])
        identity(item, [frozen, *records], 'MNK')
        exact(frozen, cell=cell, solution=item['pin'], B=item['batch'], cu=item['cu'],
              gsu_eff=item['gsu'], ws_bpe=item['ws_bytes'])
        last = records[-1]
        planned = frozen['sk_grid' if arm == 'sk3' else arm + '_dyn_grid']
        exact(item, study='p3-' + arch, grid=planned, realized_grid=last['edit_final'], count=6,
              scope='test' if planned == last['edit_final'] else 'intent', reference='queue' if incremental else 'incumbent',
              enabled=NAMES[last['cell_enable']], increment_guard=last['ws_increment'] if incremental else '',
              mt='x'.join(frozen[name] for name in ('mt0', 'mt1', 'depthu')))
        exact(edits[item['edit_id']], edit=edit)
        if incremental:
            require(records[0]['edit_final'] == records[1]['edit_final'], key)
        base = records[0]['edit_mean_us'] if incremental else last['inc_mean_us']
        observed = 100 * float(last['ws_vs_q_mean' if incremental else 'meas_delta_mean'])
        require(abs(observed - delta(last['edit_mean_us'], base)) < .05, key)
        floor = 100 * float(last['ws_vs_q_floor' if incremental else 'guard_floor'])
        prices[key], measured[key] = predict(contrast(item), .5), observed
        match(item, delta_pct=observed, noise_pct=floor, predicted_pct=prices[key])
        cases[edit].append(key)
        menus[arch, cell][edit] = key
    expected = {(f'gfx{arch}', str(cell)) for arch, cells in CELLS.items() for cell in cells if cell != 20}
    require(expected == menus.keys() and len(rows) == 92, 'P3 frame')
    new = {shape(item) for item in rows.values()}
    print('shapes and repeated primary shapes:', len(new), len(new & problems), 'scope:',
          dict(Counter(row['scope'] for row in rows.values())))
    decisions = Counter()
    for frame in menus.values():
        require(set(frame) == set(COMPARISONS), frame)
        submitted = rows[frame['sk3']]['proposed']
        ordered = {'keep': 0, **{name: prices[frame[name]] for name in COMPARISONS[:-1]}}
        require(submitted == min(ordered, key=ordered.get), 'incorrect frozen proposal')
        choices = {(rows[key]['proposed'], rows[key]['enabled']) for key in frame.values()}
        require(len(choices) == 1, frame)
        decisions.update(choices)
    print('predicted vs enabled', dict(decisions))
    for edit, panel in cases.items():
        for variant, keys in [('intent included', panel), ('matched', [key for key in panel if rows[key]['scope'] == 'test'])]:
            if variant == 'matched' and len(keys) == len(panel):
                continue
            result = metrics(keys, rows, measured, [prices[key] for key in keys])
            print(edit, variant, len(keys), 'rho, median log, guard, 1pp:',
                  *(round(result[name], 5) for name in ('rho', 'med_abs_log', 'within_noise', 'within_1pp')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--production', default='0bd57ba523e')
    args = parser.parse_args()
    replay(Snapshot(args.revision), Snapshot(args.production))

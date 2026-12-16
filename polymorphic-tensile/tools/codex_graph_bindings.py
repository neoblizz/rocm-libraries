#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_bindings.py [--check] after fetching pt/graph-core.

Bind the retrospective edit and its denominator to each ledger row. A group is
a display index, never a source of launch parameters. No optimizer or timing.
"""

import argparse
import json
import subprocess
from collections import Counter

from codex_graph_audit import records, text
from codex_graph_compare import DECISIONS
from codex_graph_evidence import OUT, ROOT, check, csv_rows, publish


def bind(revision, ledger):
    prices = {row['mid']: row for row in records(revision, 'graph/eval/predictions.csv').values()
              if row['usable'] == '1'}
    items = {row['mid']: (line, row) for line, row in ledger.items()}
    check(len(ledger) == len(items), 'ambiguous ledger ID')
    paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', revision, '--', 'graph/edits'],
                                    cwd=ROOT, text=True).splitlines()
    counts, corrections, bound = Counter(), [], {}
    for path in paths:
        if not path.startswith('graph/edits/graph-core-retro-'):
            continue
        record = json.loads(text(revision, path))
        for group in record['edits']:
            for point in group['predictions']:
                key = point['mid']
                line, row = items[key]
                price = prices.pop(key)
                check(group['edit_id'] == row['edit_id'] == price['edit_id'] and
                      record['fold'] == 'LOCO:' + price['family'], 'wrong role ' + key)
                check(float(row['meas_pct']) == point['meas_pct'] and
                      all(float(price[f'loco_{arm}_pct']) == point[f'pred_{arm}_pct']
                          for arm in ('anchored', 'structure')), 'wrong estimate ' + key)
                bound[key] = (row['edit_id'], row['base_edit'], row['edit'])
                if 'edit' in point or 'base_edit' in point:
                    check((point['base_edit'], point['edit']) == bound[key][1:], 'misbound price ' + key)
                if (group['base_edit'], group['edit']) == bound[key][1:]:
                    continue
                counts[row['edit_id']] += 1
                corrections.append(dict(mid=key, edit_id=row['edit_id'], old=[group['base_edit'], group['edit']],
                                        base_edit=row['base_edit'], ops=row['edit'].split(';'),
                                        node_ids=sorted(set(group['base_node_ids'] + group['node_ids'])),
                                        edge_ids=sorted(set(group['base_edge_ids'] + group['edge_ids'])),
                                        regime=row['problem_key'], solution=row['solution'],
                                        predicted_pct=point['pred_structure_pct'], measured_pct=point['meas_pct'],
                                        evidence=[path + '#' + key, f'graph/measurements.csv:{line}', row['source']]))
    check(not prices, 'incomplete retrospective predictions')
    if revision == DECISIONS:
        check(len(bound) == 893 and counts == dict(ccp_band_FA=4, ucp_E1=4, ws_QA=3, ws_SA=3, ws_SQ=3,
                                                   v2_su0_pick1=2, v2_su0_pick3=5), 'binding drift')
    return bound, corrections


def local_keys():
    def rows(name):
        return csv_rows(name, (OUT / name).read_bytes())

    model = json.loads((ROOT / 'graph/edits/codex-graph-recovery.json').read_text())
    ledger = {row['study'] + '/' + row['cell'] + '/' + row['edit']: row for row in rows('measurements.csv')}
    prices = {row['key'] for row in rows('predictions.csv')}
    check(len(ledger) == 1394 and len(prices) == 745, 'independent coverage')
    for group in model['edits']:
        for key in group['row_keys']:
            row = ledger[key]
            check(group['edit'] == row['edit'] and group['scope'] == row['scope'], 'wrong template ' + key)
            prices.remove(key)
    check(not prices, 'incomplete independent projection')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    local_keys()
    bound, repairs = bind(DECISIONS, records(DECISIONS, 'graph/measurements.csv'))
    report = dict(schema_version='codex.graph-binding/1', id='cx.binding', session='codex-graph',
                  peer_revision=DECISIONS, graph='graph/graph-v2.json',
                  scope='retrospective display repair only; no change to graph prices or measured times',
                  graph_path='ledger mid -> base_edit -> edit -> graph/eval/predictions.csv:loco_structure_pct',
                  unit='latency percent vs base_edit, positive slower', bound=len(bound), repairs=repairs)
    publish(ROOT / 'graph/edits/codex-graph-bindings.json', json.dumps(report, indent=2) + '\n', args.check)
    print(len(bound), 'peer actions bound;', len(repairs), 'repaired; independent templates agree')


if __name__ == '__main__':
    main()

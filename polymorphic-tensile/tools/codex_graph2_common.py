#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2_common.py [--check] (base roster only, no peer prices)."""

import argparse
import json
import math
import re
from collections import Counter
from statistics import median

from codex_graph2 import SPLITS
from codex_graph2_archive import joined
from codex_graph2_freeze import OUT, check, publish, records, snapshot, table
from codex_graph2_identify import bound
from codex_graph_evidence import cite, geo, read
from codex_graph_model import widths
from codex_graph_revised import geometry, stream_geometry
from graph_core import regime
from graph_core_ingest import row_cell


LINKS = 'a783f029d0fd3693300401a41d2ef0ab3194cef6587c34f30b460ced4da39994'
CATALOG = 'graph/patterns/graph-core-uso1-split.json'
CATALOG_SHA = '54d204d317868544d5b1b72712be7a4c58d7ad30f3c7ef8a6d0f10aa7233c104'
SPLIT_TRIALS = ('uso_col_optb_ab', 'uso_col_optb4c_ab')
SK = dict(sk3='sk_sk3', hybrid_static='sk_sk5_ws', queue='ws_QA', steal='ws_SA', steal_increment='ws_SQ')


def verify_pair(row, item, point):
    cell = item.regime
    geometry(row, cell)
    physical = regime(row_cell(row))
    check(tuple(physical[key] for key in ('bpe', 'bpe_b', 'bpe_d')) == widths(cell.dtype), 'different widths')
    check(row['valid'] == 'yes' and not row['exclude'] and row['source'].split('; ')[0] == item.source,
          'invalid, excluded or different evidence')
    if item.study == 'ws':
        check(row['solution'] == 'ws-cell' + item.cell, 'WS plan index')
    elif item.study in SPLIT_TRIALS:
        check(row['solution'] == '10613' and item.pin == '729', 'scoped option-B pin')
    elif item.pin == '-1':
        check(row['selection'] == 'heuristic' and not row['solution'], 'heuristic mislabelled as pinned')
    else:
        check(row['solution'] == item.pin, 'incumbent binding')
    check(bool(row['base_edit']) == (item.reference == 'queue'), 'wrong denominator')
    if point.family == 'stream':
        stream_geometry(row, cell)
        check(row['edit_id'] == SK[item.edit] and row['source'].split('; ')[1] in item.geometry.split(';'),
              'stream intervention')
        if item.study == 'ws':
            queue = f'add_node(StreamK,WA=queue,grid={cell.grid},parts={point.parts})'
            steal = 'add_node(WorkQueueStealing)'
            ref, edit = {'queue': ('', queue), 'steal': ('', queue + ';' + steal),
                         'steal_increment': (queue, steal)}[item.edit]
            check((row['base_edit'], row['edit']) == (ref, edit), 'queue launch or reference drift')
        else:
            check(row['edit'] == 'add_node(StreamK)' and f'planned_grid={cell.grid}' in row['tags'].split(';'),
                  'static launch drift')
    else:
        check(tuple(int(row[key] or 1) for key in ('SU', 'shift', 'mapping', 'GSU_inc')) ==
              (cell.stagger, cell.shift, cell.mapping, cell.gsu), 'stagger state')
        if item.study not in SPLIT_TRIALS:
            options = dict(clamp=('add_node(USO,mode=1)', 'remove_node(StaggerU)'),
                           map0=('rewire_edge(StaggerUMapping,wg0)',), map1=('rewire_edge(StaggerUMapping,wg1)',),
                           column=('add_node(USO,mode=2)',), panel=('add_node(USO,mode=1);add_node(PanelPitchA)',),
                           strip=('add_node(USO,mode=1);add_node(StripA)',),
                           pitch=('add_node(USO,mode=1);add_node(PanelPitchA);add_node(PanelPitchB)',))
            check(row['edit'] in options[item.edit], 'wrong address edit')


def verify_split(row, item):
    edit = 'add_node(USO,mode=1)'
    if item.edit in SPLITS:
        edit += f';add_node(SummationSplit,g={SPLITS[item.edit]},GSUC={int(item.edit == "b4c")},GA=2)'
    check(row['edit'] == edit and row['n'] == '2' and 'strict' in row['tags'].split(';')
          and ('runtime_gsu' in row['tags'].split(';')) == (item.edit == 'b8rt'), 'wrong split route')
    source = item.source.split(':')[0]
    strict = [entry for entry in read(source) if entry['strict'] == '1' and
              (entry['shape'], entry['tokens']) == (row['shape'], row['N'])]
    check(len(strict) == len({entry['rep'] for entry in strict}) == 2 and cite(*strict) == item.source
          and all(entry['solution_index'] == '729' for entry in strict), 'wrong split repetitions')
    field = ('uso1' if item.edit == 'clamp' else item.edit) + '_mean_pct'
    values = [float(entry[field]) for entry in strict]
    check(abs(geo(values) - item.delta_pct) < 1e-8 and round(median(values), 3) == float(row['meas_pct']),
          'different split reductions')


def roster():
    base = {row['mid']: (line, row) for line, row in records(snapshot('graph/measurements.csv'))}
    links = {row['key']: row for _, row in records(bound('graph/codex/v3-prices.csv', LINKS))}
    check(len(links) == 334 and len(base) == 1026, 'archive cardinality')
    options = {(row['source'], row['edit_id']): (line, row) for line, row in base.values()
               if row['edit_id'].startswith('optb_')}
    check(len(options) == 16, 'split coverage')
    pairs, retired = [], []
    for local_line, (point, item, _, prices) in enumerate(joined(), 2):
        if point.key in links:
            link = links.pop(point.key)
            line, row = base[link['mid']]
            if row['exclude']:
                check(row['exclude'].startswith('singleton arm'), 'unexpected retirement')
                retired.append(point.key)
                continue
            check(link['prior_mid'] == row['mid_a5dd3377f7b'] and link['family'] == item.case
                  and link['evidence'] == item.source and link['reference'] == item.reference
                  and abs(float(row['meas_pct']) - item.delta_pct) <= .00051, 'legacy link')
            panel = 'historical'
        elif item.study in SPLIT_TRIALS:
            action = 'optb_run_uso1' if item.edit == 'clamp' else 'optb_' + item.edit
            line, row = options.pop((item.source, action))
            verify_split(row, item)
            panel = 'option-B'
        else:
            continue
        verify_pair(row, item, point)
        check(re.fullmatch('m[0-9a-f]{10}', row['mid']), 'bad canonical ID')
        roster_row = dict(panel=panel, mid=row['mid'], canonical_line=line, key=point.key, scored_line=local_line,
                          family=item.case, scope=point.scope, reference=item.reference, solution=row['solution'],
                          edit_id=row['edit_id'], canonical_pct=float(row['meas_pct']), local_pct=item.delta_pct,
                          local_prediction=prices['identified'], evidence=item.source)
        pairs.append((roster_row, item, prices))
    check(not links and not options and retired == ['graph_edit_v1/v1_K14336_N8192_HHS/clamp'], 'coverage drift')
    check(len(pairs) == len({entry['mid'] for entry, _, _ in pairs}) == 349, 'duplicate matched row')
    return pairs


def locked_roster(verify):
    pairs = roster()
    publish(OUT / 'common-roster.csv', table([row for row, _, _ in pairs]), verify)
    print(Counter((row['panel'], row['scope']) for row, _, _ in pairs))
    return pairs


def recoveries(pairs, catalog):
    """Score measured actions against the clamp from those very same repeats."""
    def ratio(after, before):
        return 100 * (after - before) / (100 + before)

    panel = [entry for entry in pairs if entry[0]['panel'] == 'option-B']
    splits = {row['mid']: (row, item, prices) for row, item, prices in panel if item.case == 'split'}
    clamps = {row['mid']: (row, item, prices) for row, item, prices in panel if item.edit == 'clamp'}
    check(len(panel) == 16 and len(splits) == 12 and len(clamps) == 4, 'recovery panel')
    contrasts = []
    for group in catalog['measured_recovery']:
        check(group['n'] == len(group['pairs']) > 0 and group['n_direct'] == 0, 'split group coverage')
        for pair in group['pairs']:
            check(pair['compensation_mid'] in splits and pair['trigger_mid'] in clamps, 'unmatched recovery')
            row, item, prices = splits.pop(pair['compensation_mid'])
            base, clamp, reference = clamps[pair['trigger_mid']]
            check(group['trigger'] == base['edit_id'] and group['compensation'] == row['edit_id']
                  and item.regime == clamp.regime and item.source == clamp.source and item.study == clamp.study
                  and pair['solution'] == row['solution'] == base['solution'] == '10613'
                  and pair['problem'] == '|'.join(map(str, item.regime.problem)), 'different action or repeats')
            measured = pair['recovery_vs_trigger_pct']
            check(pair['paired_vs_trigger_pct'] is None and pair['derived_vs_trigger_pct'] == measured
                  and pair['compensation_vs_base_pct'] == row['canonical_pct']
                  and pair['trigger_vs_base_pct'] == base['canonical_pct']
                  and abs(ratio(row['canonical_pct'], base['canonical_pct']) - measured) < .00050001
                  and abs(ratio(item.delta_pct, clamp.delta_pct) - item.vs_clamp_pct) < 1e-8, 'recovery label')
            contrasts.append(dict(trigger_mid=base['mid'], compensation_mid=row['mid'], action=row['edit_id'],
                                  problem=pair['problem'], canonical_pct=measured, within_repeat_pct=item.vs_clamp_pct,
                                  prior_pct=ratio(prices['prior'], reference['prior']),
                                  identified_pct=ratio(prices['identified'], reference['identified']),
                                  trigger_line=base['scored_line'], split_line=row['scored_line'], source=item.source))
    check(not splits and {row['trigger_mid'] for row in contrasts} == clamps.keys(), 'incomplete recovery set')
    return contrasts


def recovery_errors(contrasts):
    def error(row, label, model):
        price = 0.0 if model == 'zero' else row[model]
        return abs(math.log1p(row[label] / 100) - math.log1p(price / 100))

    return {label: {model: round(median(error(row, label, model) for row in contrasts), 8)
                    for model in ('zero', 'prior_pct', 'identified_pct')}
            for label in ('canonical_pct', 'within_repeat_pct')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    recovery = recoveries(locked_roster(args.check), json.loads(bound(CATALOG, CATALOG_SHA)))
    publish(OUT / 'recovery.csv', table(recovery), args.check)
    print('vs clamp, median absolute log errors:', recovery_errors(recovery))

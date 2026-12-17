#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.patterns [--write]  # measured edges, never repricing"""

import argparse
from collections import defaultdict
from statistics import median

import numpy as np

from graph_origami.evidence import GRAPH, ROOT, encode, parse, require, sha, verified
from perfwave9.panel import save
from perfwave9.protocol import plan
from perfwave9.repeat import SOURCE


EDITS = ROOT / 'graph/edits'
BASE = EDITS / 'codex-perfwave9-dp.json'


def support():
    record = parse(verified(BASE, SOURCE))
    pairs = defaultdict(dict)
    for name in record['measured_delta']['files']:
        for value in map(parse, verified(name, SOURCE).splitlines()):
            for label in value['labels']:
                require(label not in pairs[value['case']], 'repeated physical alias')
                pairs[value['case']][label] = value
    frame = plan()
    require(pairs.keys() == {row['id'] for row in frame['rows']}, 'incomplete panel')
    jobs = parse(verified('graph/perfwave9/jobs.json', SOURCE))['jobs']
    return record, [(row, pairs[row['id']], jobs[row['id']]['action']) for row in frame['rows']]


def cuts(rows):
    groups = defaultdict(list)
    for row, measurements, decisions in rows:
        split = 'g1' if row['natural'] == 1 else 'g>1'
        for key in ('all', 'new' if row['novel_macro'] else 'seen', f"GA{row['ga']}/{split}",
                    'multi_start' if row['starts'] > 1 else 'one_start'):
            groups[key].append((measurements, decisions))
    return groups


def distribution(values):
    if not values:
        return dict(n=0)
    observed = np.array([item['observed'] for item in values])
    floor = np.array([item['floor'] for item in values])
    return dict(n=len(values), median_pct=float(np.median(observed)), median_abs_pct=float(np.median(abs(observed))),
                p90_abs_pct=float(np.quantile(abs(observed), .9, method='linear')), median_floor_pp=float(np.median(floor)),
                resolved=int((abs(observed) > floor).sum()), slower=int((observed > floor).sum()),
                faster=int((observed < -floor).sum()), median_predicted_pct=median(item['prices'][1] for item in values))


def recovery(edit, group):
    selected = [data for data, action in group if action[edit] == 'propose']
    actual = [data for data in selected if data[edit + '.edit']['observed'] > data[edit + '.edit']['floor']]

    def hits(records):
        return sum(data[edit + '.repaired']['observed'] <= data[edit + '.repaired']['floor'] for data in records)

    return dict(submitted=len(group), proposed=len(selected), hits=hits(selected), actual_losses=len(actual),
                rescued=hits(actual), incremental=distribution([data[edit + '.incremental'] for data in selected]),
                repaired=distribution([data[edit + '.repaired'] for data in selected]))


def queue_negative():
    revision = 'c278defccdd'
    record = parse(verified(EDITS / 'codex-perfwave9-queue.json', revision))
    data = record['measured_delta']
    costs = parse(verified(record['predicted_delta']['file'], revision))['rows']
    groups = defaultdict(lambda: defaultdict(list))
    for path in data['files']:
        for item in map(parse, verified(path, revision).splitlines()):
            split = 'split' if costs[item['case']]['split']['Q'] > 1 else 'whole'
            novelty = 'new' if item['novel_macro'] else 'seen'
            for edit in record['ops']:
                if edit + '.edit' in item['labels']:
                    for regime in ('all', split, novelty, split + '/' + novelty):
                        groups[edit][regime].append(item)
    require(all(len(groups[edit]['all']) == data['coverage']['timed'] for edit in record['ops']), 'queue sample')
    data.update(source_commit=revision, by_regime={edit: {key: distribution(rows) for key, rows in group.items()}
                                                 for edit, group in groups.items()},
                verdict='Negative enablement pattern: Q/A and W/Q median slowdowns. Do not enable by default. '
                        'Whole and split tiles occur in different problem regimes; this is not a causal contrast.')
    record.update(regime='gfx942, 771 measured / 778 attempted (279 / 286 new typed macro); same panel as DP. '
                         'New dynamic arrival-fixup kernels from the corresponding GridBased v3 incumbent.',
                  nodes=['StreamK', 'GlobalSplitU', 'WorkQueueStealing', 'WORKSPACE', 'PARTIAL_TILE_FIXUP',
                         'QUEUE_ATOMIC', 'STEAL_BOUND', 'TIME'],
                  edges=['perf:StreamK->PARTIAL_TILE_FIXUP', 'perf:PARTIAL_TILE_FIXUP->TIME',
                         'req:WorkQueueStealing->StreamK', 'perf:WorkQueueStealing->QUEUE_ATOMIC',
                         'perf:WorkQueueStealing->STEAL_BOUND', 'perf:QUEUE_ATOMIC->TIME'])
    record['evidence'].extend(['tools/perfwave9/patterns.py:queue_negative', 'notes/codex-perfwave9.md#P8'])
    return record


def records():
    source, rows = support()
    groups = cuts(rows)
    measured = dict(files=source['measured_delta']['files'], key=source['measured_delta']['key'],
                    units=source['measured_delta']['units'], source_commit=SOURCE)
    evidence = ['graph/perfwave9/freeze.json', 'graph/perfwave9/jobs.json', 'graph/perfwave9/dp-both-score.json',
                'tools/perfwave9/patterns.py:records', 'notes/codex-perfwave9.md#P8']
    split = ('gsu', 'gsu_strict')
    clamp = ('su0', 'uso1', 'uso2')
    negative = dict(source, regime=source['regime'] + '; automatic g to (2 if g=1 else 1); resident-band candidate',
                    nodes=['GlobalSplitU', 'SU_eff', 'WorkGroupMapping', 'SHARED_OPERAND_REUSE', 'TIME'],
                    edges=['der:GlobalSplitU->SU_eff', 'perf:WorkGroupMapping->SHARED_OPERAND_REUSE',
                           'perf:SHARED_OPERAND_REUSE->TIME'], ops={key: source['ops'][key] for key in split},
                    recovery=dict(source['recovery'], decision='negative pattern: do not propose as proven recovery'),
                    measured_delta=dict(**measured, verdict='No actual loss rescued. Not a test of arbitrary WGM.',
                        by_regime={edit: {name: recovery(edit, group) for name, group in groups.items()} for edit in split}),
                    evidence=evidence)
    effect = dict(source, regime=source['regime'] + '; positive packed stagger, changed packet only; runtime controls',
                  nodes=['StaggerU', 'StaggerUMapping', 'USO', 'SU_eff', 'K_START_SPREAD', 'TIME'],
                  edges=['clamp:USO1->StaggerU', 'clamp:USO2->StaggerUMapping', 'der:StaggerU->SU_eff',
                         'der:SU_eff->K_START_SPREAD', 'perf:StaggerU->K_START_SPREAD'],
                  ops={key: source['ops'][key] for key in clamp},
                  recovery=dict(operation='none', when='no forecast above +1.83 pp', cost='runtime controls only',
                                decision='no recovery needed by the forecast; not a guarantee of measured parity'),
                  measured_delta=dict(**measured,
                      verdict='Weak empirical elapsed-time edge, not a fitted coefficient or universal parity claim. '
                              'SU0 and USO1 are aliases. The p90 includes measurement noise.',
                      by_regime={edit: {name: distribution([data[edit + '.edit'] for data, _ in group
                                                           if edit + '.edit' in data])
                                        for name, group in groups.items()} for edit in clamp}), evidence=evidence)
    graph = parse((ROOT / GRAPH).read_bytes())
    underlying = (ROOT / graph['overlay_of']['path']).read_bytes()
    require(sha(underlying)[:16] == graph['overlay_of']['sha256_16'], 'parameter graph drift')
    nodes = set(parse(underlying)['nodes']) | {entry['id'] for entry in graph['nodes']}
    edges = {entry['id'] for entry in graph['edges']}
    patterns = {'wgm-negative': negative, 'su-uso-weight': effect, 'sk-negative': queue_negative()}
    for result in patterns.values():
        require(source.keys() == result.keys() and result['schema'] == 'perfwave9/edit/1', 'record schema')
        require(set(result['nodes']) <= nodes and set(result['edges']) <= edges, 'unknown graph reference')
    return patterns


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for name, record in records().items():
        raw = encode(record)
        path = EDITS / ('codex-perfwave9-' + name + '.json')
        save(path, raw, args.write and not path.exists())
        print(name, sha(raw))

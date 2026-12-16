#!/usr/bin/env python3
"""Usage: codex_review_common.py 33466f469a0 11692bb7c61 [--locked] — fixed priors on archived joins."""

import argparse
from collections import Counter, defaultdict
from math import isfinite
import re

from codex_review_corefolds import cell_of, load
from codex_review_folds import bytes_per, contrast, indexed, metrics, predict, shape
from codex_review_graphrows import Snapshot, audit, exact, match, unique
from codex_review_overlay import cited
from codex_review_paired import ALIAS, aligned
from codex_review_queue import require
from codex_review_streamrows import NAMES


def cohort(core, peer, rows, observed):
    selected = aligned(core, rows, observed)
    streams = {row['source']: key for key, row in rows.items() if row['case'] == 'stream'}
    require(len(streams) == 71, 'stream intake')
    for item in core.csv('graph/measurements.csv').values():
        if item['case'] not in ('work_stealing', 'streamk') or item['edit_id'].startswith('p3_'):
            continue
        citation = item['source'].split(';')[0]
        name = streams.pop(citation)
        row = rows[name]
        require(core.text(citation.split(':')[0]) == peer.text(citation.split(':')[0]), citation)
        require((item['valid'] == 'yes' and not item['exclude']) == (row['scope'] == 'test'), name)
        if row['scope'] != 'test':
            continue
        exact(row, edit=ALIAS[item['edit_id']], mt='x'.join(item[key] for key in ('MT0', 'MT1', 'DU')),
              layout=item['transA'] + item['transB'], gsu=item['GSU_inc'] or 1,
              reference='queue' if item['base_edit'] else 'incumbent')
        exact(item, solution='ws-cell' + row['cell'] if row['study'] == 'ws' else row['pin'])
        require(shape(row) == tuple(item[field] for field in ('arch', 'M', 'N', 'K', 'batch')), name)
        require(abs(observed[name] - float(item['meas_pct'])) <= .00051, name)
        require(name not in selected, name)
        selected[name] = item
    require(not streams, 'missing stream entries')
    for name, item in selected.items():
        require(not item['exclude'], name)
        for segment in rows[name]['source'].split(';'):
            path = segment.split(':')[0]
            require(core.text(path) == peer.text(path), path)
    return selected


def locked(peer, records, data, observed):
    original = indexed(peer, 'paired-priors', 'key')
    require(len(original) == 334 and original.keys() <= records.keys(), 'legacy lock incomplete')
    for name, saved in original.items():
        exact(records[name], mid_a5dd3377f7b=saved['mid'])
        match(saved, observed_pct=observed[name], noise_pct=float(data[name]['noise_pct']))
    counts = Counter((data[name]['study'], data[name]['edit']) for name in records.keys() - original.keys())
    print('outside locked frame', dict(counts))
    return {name: records[name] for name in original}


def prior_sources(core, records):
    population = list(core.csv('graph/measurements.csv').values())
    task = [row for row in population if row['edit_id'].startswith('fairpair_')]
    lines = {source for row in task for source in cited(row['source'])}
    problems = {row['problem_key'] for row in task}
    matched = [row for row in records.values() if row['problem_key'] in problems]
    direct = [row for row in records.values() if lines.intersection(cited(row['source']))]
    print('Task 4b rows, problems, matched citations, matched problems, matched rows:', len(task), len(problems),
          len(direct), len({row['problem_key'] for row in matched}), len(matched))
    issues = Counter()
    for edit, suffix, arm in [('fairpair_lib', '', 'su0lib'), ('fairpair_env', '_envctl', 'su0env')]:
        path = f'bench/gfx1201/results/fairpair_llm{suffix}_gfx1201.csv'
        raw = core.csv(path)
        groups = defaultdict(dict)
        for line, row in raw.items():
            group = groups[row['group']]
            index = row['arm'], row['repeat']
            require(index not in group and row['solution_index_used'].isdigit() and row['solution_name'], line)
            group[index] = line
        expected = {(label, str(repeat)) for label in ['base', arm] for repeat in range(3)}
        require(len(groups) == 70 and all(group.keys() == expected for group in groups.values()), edit)
        retained = {}
        for name, group in groups.items():
            eligible = {index: line for index, line in group.items() if 0 <= float(raw[line]['cv']) <= .2
                        and raw[line]['status'] in ('converged', 'stable')}
            if {label for label, repeat in eligible} == {'base', arm}:
                retained[name] = eligible
        summary = Counter()
        for row in task:
            if row['edit_id'] != edit:
                continue
            sources = cited(row['source'])
            require(unique(file for file, line in sources) == path, row['mid'])
            samples = [raw[line] for file, line in sources]
            group = retained.pop(unique(sample['group'] for sample in samples))
            require({line for file, line in sources} == set(group.values()), row['mid'])
            require(unique(sample['solution_index_used'] for sample in samples) == row['solution'], row['mid'])
            counts = Counter(label for label, repeat in group)
            exact(row, n=f"{counts['base']}+{counts[arm]}")
            depth = min(counts.values())
            summary['rows'] += 1
            summary['at least 2 each'] += depth >= 2
            summary['intact'] += depth == 3
            if ('incomplete' in row['coverage']) != (depth < 3):
                issues['wrong coverage'] += 1
            if depth < 2 and row['valid'] == 'yes' and not row['exclude']:
                issues['retained singletons'] += 1
        require(not retained, edit)
        print(edit, dict(summary))
    print('Task 4b diagnostics', dict(issues))
    return int(bool(issues))


def priors(core, records, data, observed):
    results = {'core': {}, 'independent': {}, 'zero': {}}
    mismatches = Counter()
    exact_labels = []
    with load(core) as model:
        prior = model.load_constants(None)
        for name, item in records.items():
            row = data[name]
            cell = cell_of(item, False)
            require('base_us' not in cell, name)
            src, _, errors = model.apply_edit(cell, model.parse_edit(item['base_edit']))
            price = model.predict(src, model.parse_edit(item['edit']), prior)
            require(not errors and not price['refusals'] and isfinite(price['delta_pct']), name)
            environment = model.regime(cell)
            require([environment[key] for key in ('bpe', 'bpe_b', 'bpe_d')] == bytes_per(row), name)
            labels = re.split('/|->', row['dtype'])
            expected = tuple(NAMES.get(label, label) for label in (labels * 2)[:2])
            actual = item['dtype'], item['dtypeB'] or item['dtype']
            if actual == expected:
                exact_labels.append(name)
            else:
                mismatches[row['study'], expected, actual] += 1
            if row['case'] == 'stream':
                edited = price['edited']
                structure = model.streamk_structure(edited)
                require(structure['grid_used'] == int(row['grid']) and structure['gsu_eff'] == int(row['gsu']), name)
                require(structure['ws_bpe'] == int(row['ws_bytes']), name)
                require((edited.get('WA') == 'queue') == (row['study'] == 'ws'), name)
                require(bool(edited.get('WQS')) == (row['edit'] in ('steal', 'steal_increment')), name)
            results['core'][name] = price['delta_pct']
            results['independent'][name] = predict(contrast(row), .5)
            results['zero'][name] = 0.
    print('A/B type label mismatches', sum(mismatches.values()), dict(mismatches))
    for label, members in [('widths', list(records)), ('labels', exact_labels)]:
        for family in ['all', 'removal', 'column', 'remap', 'stream']:
            keys = [key for key in members if family == 'all' or data[key]['case'] == family]
            values = []
            for model, prices in results.items():
                scores = metrics(keys, data, observed, [prices[key] for key in keys])
                rank = scores['rho']
                values.append((model, round(rank, 5) if rank is not None else None, round(scores['med_abs_log'], 5),
                               round(scores['within_1pp'] * len(keys)), round(scores['within_noise'] * scores['n_noise'])))
            print(label, family, len(keys), scores['groups'], scores['n_noise'], values)
    return int(bool(mismatches))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('peer')
    parser.add_argument('--locked', action='store_true')
    parser.add_argument('--prior-sources', action='store_true', help='verify Task 4b repeats and overlap')
    args = parser.parse_args()
    primary = Snapshot(args.core)
    secondary = Snapshot(args.peer)
    outcomes = audit(secondary)
    ledger = indexed(secondary, 'measurements', 'study cell edit')
    pairs = cohort(primary, secondary, ledger, outcomes)
    if args.locked:
        pairs = locked(secondary, pairs, ledger, outcomes)
    if args.prior_sources:
        raise SystemExit(prior_sources(primary, pairs))
    raise SystemExit(priors(primary, pairs, ledger, outcomes))

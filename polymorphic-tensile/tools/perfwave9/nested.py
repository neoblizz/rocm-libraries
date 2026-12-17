#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.nested [--write]  # audit both peer projections against Git"""

import argparse
import subprocess

import numpy as np

from graph_origami.evidence import ROOT, parse, require, sha, unique, verified
from perfwave9.cohort_c import check_transfer, validate_nested
from perfwave9.gains import diagnostic
from perfwave9.inventory import OUT
from perfwave9.panel import compact, save
from perfwave9.protocol import PANELS, plan
from perfwave9.score import evaluation, recovery
from perfwave9.worker import validate_peer


SOURCES = {'C': '44ed41626d4', 'D': 'ad88035f208'}
PROJECTIONS = {'C': 'b0d14431176cfc47799935285542e3f7a9aaf265793b738ea6b8b175cb6abf39',
               'D': 'b57989be64dcf1b6a6bafc56e0df11f4dfd3b522da0dd43dfb3e32afda7442c1'}
SEEDS = {'C': 9315, 'D': 9327}
METHODS = ('stock', 'ext', 'F0', 'F1', 'F2', 'zero')
EDIT = 'gsu_strict'
NODES = ['USO', 'GlobalSplitU', 'SummationSplit', 'WORKSPACE', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'TIME']
EDGES = ['req:SummationSplit->WORKSPACE', 'perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME',
         'perf:SummationSplit->REDUCTION_TRAFFIC', 'perf:REDUCTION_TRAFFIC->TIME']


def projection(group):
    return OUT / f'{group.lower()}-strict-projection.json'


def source(group):
    return parse(verified(OUT / f'release-{group.lower()}.json', SOURCES[group]))


def extract(group):
    receipt = source(group)
    raw = subprocess.check_output(['git', 'show', receipt['revision'] + ':' + receipt['path']], cwd=ROOT)
    validate_peer(group, receipt, raw, plan(group))
    require(validate_nested(raw, group) == receipt['nested_contrasts'], 'incomplete peer contrasts')
    held = parse(raw)
    primary = held['primary']
    require((primary['edit'], primary['contrast'], primary['method'], primary['comparator']) == (EDIT, 'edit', 'F2', 'F0')
            and primary['inference'] == dict(seed=SEEDS[group], draws=10000), 'different primary')
    data = dict(schema='perfwave9/strict-projection/1', group=group, plan_sha256=PANELS[group],
                peer_commit=receipt['revision'], peer_sha256=sha(raw), primary=primary, ordered_methods=held['methods'],
                graph_paths={key: held['graph_paths'][key] for key in (EDIT, 'F0', 'F1', 'F2')},
                rows={case: item['delta_pct'][EDIT]['edit'] for case, item in held['rows'].items()})
    return held, compact(data)


def observations(group, record, projected):
    receipt = source(group)
    require(sha(compact(projected)) == PROJECTIONS[group] and projected['group'] == group
            and projected['plan_sha256'] == PANELS[group]
            and projected['peer_sha256'] == receipt['forecast_sha256'] and projected['peer_commit'] == receipt['revision']
            and projected['primary']['inference'] == dict(seed=SEEDS[group], draws=10000)
            and tuple(projected['ordered_methods']) == METHODS, 'wrong projection')
    frame = plan(group)['rows']
    jobs = parse(verified(OUT / f'{group.lower()}-jobs.json', SOURCES[group]))['jobs']
    path, = record['measured_delta']['files']
    pairs = unique(((item['case'], label), item) for item in map(parse, verified(path, SOURCES[group]).splitlines())
                   for label in item['labels'] if label.startswith(EDIT + '.'))
    expected = {(case, EDIT + '.' + name) for case, job in jobs.items() for name in job['pairs'][EDIT]}
    require({row['id'] for row in frame} == projected['rows'].keys() == jobs.keys() and pairs.keys() == expected,
            'not complete body support')
    result = []
    for row in frame:
        case = row['id']
        job = jobs[case]
        values = {name: pairs[case, EDIT + '.' + name] for name in job['pairs'][EDIT]}
        require(all(item['pair'] == job['pairs'][EDIT][name] and item['uid'] == row['uid'] and item['ga'] == row['ga']
                    for name, item in values.items()), 'unmatched strict comparison')
        prices = projected['rows'][case]
        require(len(prices) == len(METHODS) and [prices[0], prices[1], prices[5]] == values['edit']['prices']
                and values['edit']['g'] == [row['natural'], row['parts']], 'nested baseline drift')
        values['edit'] = dict(values['edit'], prices=prices)
        result.append(dict(row=row, action=job['action'][EDIT], **values))
    return result


def primary(rows, seed):
    observed = np.array([item['edit']['observed'] for item in rows])
    prices = np.array([item['edit']['prices'] for item in rows])
    losses = np.abs(np.log1p(observed[:, None] / 100) - np.log1p(prices / 100))
    estimates = dict(zip(METHODS, np.median(losses, axis=0).tolist()))
    candidate, comparator = (losses[:, METHODS.index(name)] for name in ('F2', 'F0'))
    generator = np.random.default_rng(seed)
    differences = []
    for _ in range(40):
        draws = generator.integers(len(rows), size=(250, len(rows)))
        differences.append(np.median(candidate[draws], axis=1) - np.median(comparator[draws], axis=1))
    interval = np.quantile(np.concatenate(differences), [.025, .975]).tolist()
    return dict(n=len(rows), metric='median absolute log error; paired body draws in plan order, no repeats',
                seed=seed, draws=10000, errors=estimates, F2_minus_F0=estimates['F2'] - estimates['F0'],
                interval95=interval, passed=interval[1] < 0)


def describe(rows):
    if not rows:
        return dict(n=0)
    metrics = evaluation(rows, 'edit', methods=METHODS)
    return dict(n=len(rows), observed_pct=metrics['observed_pct'], mirror_pp=metrics['floor_pp'],
                resolved=metrics['resolved'], always_slower_hits=metrics['actual_losses'],
                F2_gains=diagnostic([item['edit'] for item in rows], index=METHODS.index('F2')), WGM=recovery(rows),
                methods={method: {name: metrics[method][name] for name in ('predicted_pct', 'error', 'spearman',
                                                                          'hits', 'within')} for method in METHODS})


def pattern(group):
    original = parse(verified(f'graph/edits/codex-perfwave9-{group.lower()}.json', SOURCES[group]))
    path = projection(group)
    raw = path.read_bytes()
    projected = parse(raw)
    rows = observations(group, original, projected)
    full = primary(rows, SEEDS[group])
    confirm = group == 'D'
    selected = [item for item in rows if item['row']['ga'] == (2 if confirm else 3)]
    require(full['passed'] == confirm and len(selected) == (186 if confirm else 256), 'changed challenge verdict')
    by_regime = dict(all=describe(selected), new=describe([item for item in selected if item['row']['novel_macro']]),
                     add=describe([item for item in selected if item['row']['natural'] == 1]),
                     remove=describe([item for item in selected if item['row']['natural'] > 1]))
    if confirm:
        regime = 'D GA2 PostGSU, 186 fresh bodies, no new typed macros. Strict GSU confirmatory challenge.'
        verdict = ('F2 beats F0 on GA2 magnitude here, not enablement. All changes lose. '
                   'Do not transfer to unseen geometries, GA3 or other architectures. C still failed.')
    else:
        regime = ('C GA3 inline, 256 of 512 first-pass bodies (72 on new typed macros). '
                  'Descriptive cut, not a primary.')
        verdict = ('C failed its full primary. GA3 F1 and F2 both worsen median absolute log error vs F0 '
                   'in the add and remove strata. No promotion, fitted correction or enablement.')
    extra = ['perf:SummationSplit->EXTRA_LAUNCH', 'perf:EXTRA_LAUNCH->TIME'] if confirm else []
    return dict(original, regime=regime, nodes=NODES + (['EXTRA_LAUNCH'] if confirm else []), edges=EDGES + extra,
                ops={EDIT: original['ops'][EDIT]}, recovery=dict(original['recovery'], decision='No losses rescued.'),
                predicted_delta=dict(file=str(path.relative_to(ROOT)), sha256=sha(raw), key='rows[case]; ordered_methods',
                                     path='graph_paths', units='% elapsed time: (after-before)/before',
                                     original_commit=projected['peer_commit'], original_sha256=projected['peer_sha256']),
                measured_delta=dict(files=original['measured_delta']['files'], key='gsu_strict.edit once per case; '
                                    + ('all D' if confirm else 'GA3 only for by_regime; full C for primary'),
                                    units=original['measured_delta']['units'], source_commit=SOURCES[group],
                                    full_panel_primary=full, by_regime=by_regime, verdict=verdict),
                evidence=original['evidence'] + ['tools/perfwave9/nested.py:pattern', 'notes/codex-perfwave9.md#P22'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    original, first = extract('C')
    transfer, second = extract('D')
    require(check_transfer(original, transfer) == source('D')['unchanged_sources'], 'source transfer changed')
    for group, data in [('C', first), ('D', second)]:
        require(sha(data) == PROJECTIONS[group], 'peer projection drift')
        save(projection(group), data, args.write)
        print(group, sha(data), len(data))

#!/usr/bin/env python3
"""Usage: codex_review_routing.py TRUSTED_CORE_REV [--bound 79c8c8c60de]. Resolve patterns without outcomes."""

import argparse
from collections import Counter
import json
from math import isclose
from pathlib import Path
import subprocess

from codex_review_cap import EVENT, RUNS, process
from codex_review_coreclosure import COLUMN, GATE, TRIGGER, assignments
from codex_review_corefolds import cell_of, load
from codex_review_e1raw import planned
from codex_review_graphrows import Snapshot
from codex_review_library import unique
from codex_review_phase3 import keyed
from codex_review_queue import require


def verify_bound(peer):
    report = json.loads(peer.text('graph/edits/codex-graph-window.json'), object_pairs_hook=unique)
    frozen = Snapshot(report['peer_revision'])
    rows = frozen.csv('graph/measurements.csv')
    evidence = peer.csv('graph/codex/external-results.csv')
    citations = keyed(list(evidence.values()), 'forecast_line')
    plan = planned()
    cells = keyed(report['cells'], 'id')
    require(len(cells) == 23 and frozen.rev.startswith('33466f469a0'), 'prior witness frame')
    with load(frozen) as model:
        prior = model.load_constants(None)
        require(prior['kappa_reuse'] == 0 and model.SMAX_P == 4, 'prior prerequisites')
        for item in cells.values():
            row = rows[item['peer_line']]
            origin = citations[str(item['forecast_line']),]
            require(item['cell'] == origin['cell'] and item['reference'] == origin['reference'] and
                    row['solution'] == origin['pin'] == item['pin'], item['id'])
            for field, name in [('independent', 'predicted_pct'), ('guard_pct', 'noise_pct'),
                                ('observed_pct', 'observed_pct')]:
                require(abs(item[field] - float(origin[name])) <= 5.1e-9, (item['id'], name))
            native = cell_of(row, False)
            column = assignments(model, native, COLUMN)
            cap = assignments(model, native, row['edit'])
            states = [model.mechanism_state(cell) for cell in (native, column, cap)]
            require(item['diversity'] == [[state['D_g'], state['D_g_B']] for state in states] and
                    item['reuse'] == [state['reuse_excess'] for state in states] and
                    isclose(item['scaled_rho'], states[0]['rho'] / prior['rho0']), item['id'])
            base = column if item['reference'] == 'column' else native
            change = row['edit'].split(';')[-1] if item['reference'] == 'column' else row['edit']
            output = model.predict(base, model.parse_edit(change), prior)
            require(isclose(output['delta_pct'], item['core'], abs_tol=1e-10), item['id'])
            if item['reference'] == 'column':
                first = min(line for line, run in EVENT.csv(RUNS).items() if run['cell'] == item['cell'])
                values = process(plan[item['cell']], first)
                require(item['matched_interval_pct'] == [values['e1_vs_col_matched_' + side] for side in ('lo', 'hi')],
                        item['id'])
    bound = report['bound']
    gate, query = (cells[name,] for name in bound['pair'])
    require(gate['scaled_rho'] < query['scaled_rho'] and gate['reuse'] == query['reuse'] and
            gate['reuse'][2] < gate['reuse'][1], 'monotonicity conditions')
    minimum = (100 + gate['core']) / (100 + query['core'])
    maximum = (100 + gate['matched_interval_pct'][1]) / (100 + query['matched_interval_pct'][0])
    require(isclose(minimum, bound['predicted_gate_over_q_min']) and isclose(maximum, bound['interval_gate_over_q_max'])
            and minimum > maximum, 'cross-shape bound')
    for name in bound['fixed_zero_outside_interval']:
        item = cells[name,]
        require(item['core'] == 0 and item['matched_interval_pct'][1] < 0 and item['reuse'][1] == item['reuse'][2], name)
    print('historical prior bound:', len(cells), 'rows, predicted >=', minimum, 'required <=', maximum)


def patterns(snapshot, model):
    prefix = 'polymorphic-tensile/graph/patterns/'
    files = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', snapshot.rev, '--', prefix],
                                    text=True).splitlines()
    for path in files:
        if path.endswith('.json'):
            destination = Path(model.PATTERN_DIR) / path.removeprefix(prefix)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(snapshot.text(path.removeprefix('polymorphic-tensile/')))
    return model.load_patterns()


def match(item):
    labels = {'handoff_guard_qualified', 'handoff_guard_shape_match'} & item.keys()
    require(len(labels) == 1, (item['pattern'], labels))
    label, = labels
    ternary = 'handoff_guard_unknown' in item
    if ternary:
        expected = False if item['handoff_guard_fails'] else 'unknown' if item['handoff_guard_unknown'] else True
        require(item[label] == expected, (item['pattern'], expected))
    require(isinstance(item[label], bool) or (ternary and item[label] == 'unknown'), item['pattern'])
    if label == 'handoff_guard_shape_match':
        details = ' '.join(item['handoff_guard_unverified']).lower()
        clauses = ('override',) if ternary else ('fused', 'summation', 'persistent', 'override')
        if item['pattern'].endswith('band-cap'):
            clauses = ('uid', 'beta', 'bias', 'leading dimensions', 'override')
        require(all(term in details for term in clauses), (item['pattern'], details))
    return item[label] is True


def handoff(model, eligibility, prior):
    narrow = 'graph-core-col-band-cap'
    global_rule = 'graph-core-uso2-keep-start-count'

    def check(cell):
        result = model.pattern_lookup(cell, COLUMN, 'col', k=prior, available=())
        found = {item['pattern']: item for item in result}
        require(len(result) == len(found) and {narrow, global_rule} <= found.keys(), 'route coverage')
        return found

    for rows, depth in [(14336, 4096), (8192, 8192), (28672, 8192)]:
        case = dict(eligibility, M=rows, K=depth, lda=depth, ldb=depth, ldd=rows, dtypeB='f16', dtypeD='f16',
                    grouped=False, stridedBatched=True, useBias=False, activation='none', fusedA2A=False,
                    n_sum_idx=1, persistent=False, TPS='DP')
        found = check(case)
        qualified = [found[name] for name in (narrow, global_rule)]
        require(all(match(item) for item in qualified), (rows, depth))
        require(all(item['handoff_final_action'][:3] == [2, 2, 0] for item in qualified), (rows, depth))
        require(sum(item['handoff_same_final_action_as'] is not None for item in qualified) == 1, (rows, depth))
    missing = dict(case)
    missing.pop('solution_uid')
    malformed = {'missing-uid': missing, 'inconsistent-index': dict(case, solution=10132)}
    changes = {'solution_uid': '366143595390346781', 'beta': 1, 'useBias': True, 'lda': 8193, 'batch': 2,
               'GSU': 2, 'arch': 'gfx942', 'transA': 'N', 'dtypeB': 'bf16', 'DU': 64, 'WGM': 1, 'grouped': True}
    partial = 'handoff_guard_shape_match' in qualified[0]
    invalid = [key for key, value in changes.items() if match(check(dict(case, **{key: value}))[narrow])]
    unresolved = [name for name, cell in malformed.items() if match(check(cell)[narrow])]
    exceptions = {'grouped': True, 'fusedA2A': True, 'GSU': 2}
    ternary = 'handoff_guard_unknown' in qualified[1]
    if ternary:
        exceptions.update(persistent=True, n_sum_idx=2, mapping=0, SU=1)
    if hasattr(model, '_host_int'):
        for field, value in [('persistent', True), ('fusedA2A', True), ('batch', True), ('mapping', True),
                             ('GSU', 1.5), ('SU', 32.5), ('shift', 2.5), ('M', 28672.5), ('WGM', -8)]:
            require(not match(check(dict(case, **{field: value}))[narrow]), ('contradictory cap', field))
    broad = [key for key, value in exceptions.items()
             if match(check(dict(case, **{key: value}))[global_rule])]
    print('3 paired cell controls same action; shape only', partial, 'host negatives matched', len(invalid), invalid)
    print('narrow insufficient identity', unresolved, 'broad host exceptions', broad)
    if partial:
        return int(bool(set(invalid) - {'solution_uid', 'beta', 'useBias', 'lda'} or
                        set(broad) - (set() if ternary else {'fusedA2A'})))
    return int(bool(invalid or unresolved or broad))


def derived(model, eligibility, prior):
    anchor = dict(eligibility, grouped=False, TPS='DP', persistent=False, fusedA2A=False, n_sum_idx=1)
    name = 'graph-core-uso2-keep-start-count'

    def check(cell):
        matches = keyed(model.pattern_lookup(cell, COLUMN, 'col', k=prior, available=()), 'pattern')
        return matches[name,]

    positive = check(anchor)
    require(model.e1_start_count(anchor) == 2 and match(positive)
            and positive['handoff_final_action'][:3] == [2, 2, 0], 'positive E1g control')
    blocked = {'stale': dict(anchor, E1_SU=8), 'same-driver': dict(anchor, mapping=0),
               'stale-same-driver': dict(anchor, mapping=0, E1_SU=2),
               'batch-driver': dict(anchor, mapping=2, batch=2), 'grouped': dict(anchor, grouped=True),
               'exchange': dict(anchor, fusedA2A=True), 'two-sums': dict(anchor, n_sum_idx=2),
               'persistent': dict(anchor, persistent=True, TPS='Persistent')}
    ternary = 'handoff_guard_unknown' in positive
    fields = ('grouped', 'GSU')
    if ternary:
        fields += ('fusedA2A', 'persistent', 'TPS', 'n_sum_idx')
        blocked.update({'zero-sums': dict(anchor, n_sum_idx=0), 'fractional-sums': dict(anchor, n_sum_idx=1.5),
                        'empty-batch': dict(anchor, batch=0)})
    uncertain = {f'no-{key}': {field: value for field, value in anchor.items() if field != key}
                 for key in fields}
    uncertain['auto'] = dict(anchor, GSU=0)
    if hasattr(model, '_host_int'):
        for field in ('GSU', 'batch', 'n_sum_idx', 'mapping'):
            blocked['bool-' + field] = dict(anchor, **{field: True})
        uncertain['space-sums'] = dict(anchor, n_sum_idx=' ')
        uncertain['space-gsu'] = dict(anchor, GSU=' ')
        uncertain['space-batch'] = dict(anchor, batch=' ')
    failures = Counter()
    for label, case in {**blocked, **uncertain}.items():
        try:
            result = check(case)
        except ValueError as error:
            print(label, 'refused', str(error)[:90])
            continue
        action = result.get('handoff_final_action')
        qualified = match(result)
        incorrect = bool(qualified and not (label == 'stale' and action == positive['handoff_final_action']))
        partial = 'handoff_guard_shape_match' in result and not ternary
        if ternary and label.startswith('no-'):
            require(result['handoff_guard_shape_match'] == 'unknown', (label, result['handoff_guard_shape_match']))
        if partial and label in ('exchange', 'two-sums', 'persistent'):
            failures['disclosed assumptions'] += incorrect
        elif partial and label in uncertain:
            failures['implicit defaults'] += incorrect
        else:
            failures['unresolved' if label in uncertain else 'contradiction'] += incorrect
        if partial and label == 'stale':
            require(qualified and action == positive['handoff_final_action'], 'derived override')
        try:
            derived_count = model.e1_start_count(case)
        except ValueError:
            require(not qualified, (label, 'malformed input qualified'))
            derived_count = 'refused'
        print(label, 'derived', derived_count, 'qualified', qualified,
              'host word', action and action[:3], 'quoted', result['compensation'])
    print('remaining host negatives matched', dict(failures))
    return int(bool(failures['unresolved'] or failures['contradiction']))


def routing(snapshot, model, guards, binding=False):
    catalog = patterns(snapshot, model)
    require(len(keyed(catalog, 'id')) > 0, 'catalog')
    print('loaded', len(catalog), 'trigger forms', dict(Counter(tuple(sorted(item.get('trigger', {}))) for item in catalog)))
    prior = model.load_constants(None)
    eligibility = dict(GATE, M=14336, N=512, K=4096, MT0=128, MT1=256, DU=32, shift=2, mapping=1, PGR=1,
                       solution=10555, solution_uid='366143595390346780', beta=0)
    if guards:
        return handoff(model, eligibility, prior)
    if binding:
        return derived(model, eligibility, prior)
    reports = []
    for name, cell, requirement in [('gate512', eligibility, 'col'),
                                    ('unseen', dict(eligibility, M=24576, K=8192), 'col'),
                                    ('strict', eligibility, 'both'), ('other arch', dict(eligibility, arch='gfx942'), 'col')]:
        try:
            result = model.pattern_lookup(cell, COLUMN, requirement, k=prior, available=())
            menu = model.compensate(cell, COLUMN, requirement, k=prior, available=())
        except (KeyError, ValueError, TypeError) as error:
            print(name, 'rejected', error)
            if name in ('gate512', 'unseen'):
                reports.append('no route: ' + name)
            continue
        offered = [entry['pattern'] for entry in result if entry['proposable']]
        print(name, 'lookup', len(result), 'proposable', offered, 'without contracts',
              [(entry['edit'], entry['pred_delta_vs_base_pct']) for entry in menu['ranked']])
        if name == 'gate512' and not result:
            reports.append('no eligible lookup')
        if name in ('strict', 'other arch') and any(pattern.endswith('col-band-cap') for pattern in offered):
            reports.append('unsafe cap: ' + name)
    refused = model.compensate(dict(GATE, handwritten=True), TRIGGER, 'both', k=prior, available=())
    if any(not entry['admissible'] for entry in refused['ranked']):
        reports.append('refused keep returned')
    try:
        json.dumps(refused, allow_nan=False)
    except ValueError:
        reports.append('nonfinite result')
    print('routing issues', reports)
    return int(bool(reports))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('--bound')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--handoff', action='store_true')
    mode.add_argument('--derived', action='store_true', help='test E1g derived bindings and host predicates')
    args = parser.parse_args()
    if args.bound:
        verify_bound(Snapshot(args.bound))
    revision = Snapshot(args.core)
    with load(revision) as exported:
        raise SystemExit(routing(revision, exported, args.handoff, args.derived))

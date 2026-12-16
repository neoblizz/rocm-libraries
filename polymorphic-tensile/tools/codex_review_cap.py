#!/usr/bin/env python3
"""Usage: codex_review_cap.py ac5559ce58d [--challenge]. Reprice the ten fixed E1 contrasts; CPU only."""

import argparse
from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import replace
from importlib import import_module
from io import StringIO
import json
from math import log1p
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from codex_review_baselines import spearman
from codex_review_e1raw import dtypes, pin_of, planned, request
from codex_review_folds import indexed, predict, rdna, starts
from codex_review_graphrows import Snapshot, exact
from codex_review_inproc import LIBS, reduce_runs
from codex_review_library import unique
from codex_review_queue import require


BASE = 'graph/edits/codex-graph-recovery.json'
CAP = 'graph/edits/codex-graph-cap.json'
EVENT = Snapshot('dd1c03e7ec3')
PLAN = 'bench/gfx1201/results/uso_col_parity_cells_gfx1201.csv'
RUNS, SUMMARY, INTERVALS = [f'data/uso_col_parity_inproc_{stem}_gfx1201.csv' for stem in ('runs', 'summary', 'intervals')]


def deltas(left, right):
    return tuple(end - start for start, end in zip(left, right, strict=True))


def trajectory(cell):
    states, counts = [], []
    for mode in ('off', 'col', 'e1'):
        word = int(cell['word_' + mode], 0)
        driver, stagger, shift = word >> 29, word >> 16 & 255, word >> 24 & 31
        require((word & 65535) == 1 and (not driver or mode == 'off'), cell['cell'])
        row = dict(arch='gfx1201', cu='64', rows=cell['M'], cols=cell['N'], depth=cell['K'],
                   dtype=cell['dtype'], mt=cell['mt'], stagger=stagger, mapping=driver, shift=shift,
                   layout='TN', gsu=1, batch='1', ws_bytes=4)
        counts.append(starts(row, driver, shift))
        states.append(rdna(row, 'original'))
    require(counts == [cell['S_ship'], cell['S_col'], cell['S_e1']], cell['cell'])
    native, column, edited = states
    change = deltas(column, edited)
    effects = dict(col_off=deltas(native, column), e1_off=deltas(native, edited), e1_col=change)
    require(not any(change[2:]), 'unexpected active cost terms')
    return {'starts': counts, 'fires': cell['word_col'] != cell['word_e1'],
            'log_pressure': round(.5 * change[0], 9), 'log_reuse': round(change[1], 9),
            'predicted_pct': {name: round(predict(terms, .5), 6) for name, terms in effects.items()},
            'e1_col_envelope_pct': sorted(round(predict(change, weight), 6) for weight in (0., 1.)),
            'propose': 'cap' if predict(change, .5) < 0 else 'keep_column'}


def process(cell, start):
    groups = []
    for position, lib in enumerate(LIBS):
        group = []
        for rep in range(1, 10):
            raw = EVENT.csv(RUNS)[start + 9 * position + rep - 1]
            exact(raw, cell=cell['cell'], lib=lib, rep=rep, rounds=15)
            group.append({key: float(value) for key, value in raw.items() if key.endswith(('_pct', '_us'))})
        groups.append(group)
    values, pairs = reduce_runs(groups)
    values = {key: values[key] for key in ('e1_vs_col_pct', 'col_vs_off_pct', 'e1_vs_off_pct', 'tol_pct')}
    for position, field in zip((1, 4, 7), ('lo', 'median', 'hi'), strict=True):
        values['e1_vs_col_matched_' + field] = sorted(pairs)[position]
    return {key: round(value, 6) for key, value in values.items()}


def replay(snapshot, roster):
    record = json.loads(snapshot.text(CAP), object_pairs_hook=unique)
    base = json.loads(snapshot.text(BASE), object_pairs_hook=unique)
    edges = {edge['id']: edge for edge in base['edges']}
    require(len(edges) == len(base['edges']) and len(set(record['edge_ids'])) == len(record['edge_ids']), 'edge IDs')
    graph = {label: edges[label] for label in record['edge_ids']}
    nodes = {edge[key] for edge in graph.values() for key in ('source', 'target')}
    require(sorted(nodes) == record['node_ids'] and record['source_revision'] == EVENT.rev, 'graph provenance')
    require(graph['driver']['source'] == 'StaggerUMapping' and graph['mask']['source'] == 'StaggerU', 'role')
    require(record['alpha'] == .5 and record['base'] == BASE and len(record['cells']) == 10, 'comparison frame')
    plan = planned()
    scores, errors, outside, within = [], [], [], []
    for line, item in enumerate(record['cells'], 2):
        case = EVENT.csv(PLAN)[line]
        name = case['name']
        cell = plan.pop(name)
        if name == 'gate128':
            require(cell['mt'] == '(heuristic)' and pin_of(cell) == 10475 and
                    all(cell[key] is None for key in ('S_ship', 'S_col', 'S_e1')), 'heuristic null')
            cell = dict(cell, mt='64x128x64', S_ship=32, S_col=32, S_e1=32)
        left, right, output = dtypes(cell)
        exact(case, a_type=left, b_type=right, d_type=output, N_out=cell['M'], tokens=cell['N'], K=cell['K'],
              solution_index=request(cell))
        summary = EVENT.csv(SUMMARY)[line]
        exact(summary, cell=name, solution=pin_of(cell), runs_e1=9, runs_col=9, cls=cell['cls'],
              **{key: cell[key] for key in ('word_off', 'word_col', 'word_e1')})
        exact(EVENT.csv(INTERVALS)[line], cell=name, n=9, ranks='2..8')
        exact(item, id='cx.cap.' + name, pin=pin_of(cell), dtype=cell['dtype'], tile=cell['mt'])
        require(item['shape'] == [cell[axis] for axis in 'MNK'] and item['shift'] == (int(cell['word_off'], 0) >> 24 & 31), name)
        geometries = [row for row in roster.values() if row['scope'] == 'test' and row['arch'] == 'gfx1201'
                      and row['pin'] == item['pin'] and row['geometry'] == item['evidence'][1]]
        require(geometries and all(row['mt'] == item['tile'] for row in geometries), name)
        first = 2 + 18 * (line - 2)
        require(item['evidence'] == [f'{PLAN}:{line}', geometries[0]['geometry'], f'{RUNS}:{first}-{first + 17}',
                                     f'{SUMMARY}:{line}', f'{INTERVALS}:{line}'], name)
        expected = trajectory(cell)
        require(all(item[key] == value for key, value in expected.items()), (name, expected))
        actual = process(cell, first)
        require(actual == item['measured_pct'], (name, actual))
        lower, upper = item['e1_col_envelope_pct']
        missed = lower > actual['e1_vs_col_matched_hi'] or upper < actual['e1_vs_col_matched_lo']
        require(missed == item['disjoint_matched_interval'], name)
        if expected['fires']:
            observed, price = actual['e1_vs_col_pct'], item['predicted_pct']['e1_col']
            errors.append(abs(log1p(observed / 100) - log1p(price / 100)))
            scores.append((observed, price))
            if missed:
                outside.append(name)
            if abs(price - observed) <= actual['tol_pct']:
                within.append(name)
    require(not plan and len(scores) == 7, 'coverage')
    print('10 contrasts and 30 words; changed', len(scores), 'correct signs',
          sum(actual * forecast > 0 for actual, forecast in scores), 'in tolerance', len(within),
          'rho', round(spearman(scores), 5), 'median log error', round(median(errors), 5))
    print('entire exposure range disjoint:', len(outside), outside)


def host(engine, evidence):
    common = dict(uso=2, grouped=False, persistent=False, fusedA2A=False, summations=1, defaultControls=True)
    narrow = dict(common, uid=366143595390346780, WGM=8, WGMXCC=1, internalStagger=True, strided=True,
                  dense=True, betaZero=True, noEpilogue=True, deviceScalarAlpha=False)
    for rows, depth in ((14336, 4096), (8192, 8192), (28672, 8192)):
        base = evidence.Regime(rows, 512, depth, 'f16', '128x256x32', mapping=1, shift=2)
        for rule, proof in [('band', narrow), ('E1g', common)]:
            require(engine.handoff_cap(base, rule, proof) == 2, (rule, rows, depth))
    print('three qualified pairs agree on cap 2')
    failures = []
    for rule, proof in [('band', narrow), ('E1g', common)]:
        trials = {'missing': None, 'extra': dict(proof, E1_SU=8)}
        for field, value in proof.items():
            trials[field + ' removed'] = {name: entry for name, entry in proof.items() if name != field}
            wrong = not value if isinstance(value, bool) else value + 1
            trials[field + ' changed'] = proof | {field: wrong}
            trials[field + ' wrong type'] = proof | {field: int(value) if isinstance(value, bool) else str(value)}
        admitted = [label for label, bad in trials.items() if engine.handoff_cap(base, rule, bad) is not None]
        require(not admitted, (rule, admitted))
        invalid = dict(gsu=2, rows=128, depth=8191, mapping=0, stagger=0, batch=2, layout='NT', arch='gfx950')
        if rule == 'band':
            invalid.update(dtype='f16/bf16->f16', mt='128x256x64', cols=256, rows=24576, shift=3)
        for field, value in invalid.items():
            require(engine.handoff_cap(replace(base, **{field: value}), rule, proof) is None, (rule, field))
        print(rule, 'host negatives', len(trials), 'well-typed shape negatives', len(invalid))
        malformed = dict(gsu=True, batch=True, mapping=True, rows=28672.0, mt='128x256x32x1')
        for field, value in malformed.items():
            try:
                response = engine.handoff_cap(replace(base, **{field: value}), rule, proof)
            except ValueError:
                continue
            if response is not None:
                failures.append((rule, field, response))
    print('malformed in-memory shapes admitted', failures)
    return bool(failures)


def challenge(snapshot, roster, directory, handoff=False):
    known = ('ac5559ce58d', '9e95e691a6b', '81863bdcd2f', 'c68ae250183', '9a1870ef82a', 'a539657d4cf')
    require(snapshot.rev in {Snapshot(rev).rev for rev in known}, 'unreviewed code')
    for module in ('model', 'schema', 'audit', 'evidence', 'cap'):
        filename = 'codex_graph_' + module + '.py'
        (directory / filename).write_text(snapshot.text('tools/' + filename))
    sys.path.insert(0, str(directory))
    engine = import_module('codex_graph_cap')
    evidence = import_module('codex_graph_evidence')
    if handoff:
        return host(engine, evidence)
    samples = []
    for row in roster.values():
        if row['scope'] != 'test' or row['arch'] != 'gfx1201':
            continue
        fields = {key: value if key in ('mt', 'dtype', 'layout', 'arch', 'alternative_mt') else int(value)
                  for key, value in row.items() if key in evidence.Regime.__annotations__ and key != 'auto_gsu'}
        regime = evidence.Regime(**fields, auto_gsu=row['auto_gsu'] == 'True')
        samples.append(SimpleNamespace(scope='test', regime=regime, pin=row['pin'], geometry=row['geometry']))
    (directory / BASE).parent.mkdir(parents=True)
    (directory / CAP).write_text(snapshot.text(CAP))
    damaged = []
    trials = [('positive', PLAN, 2, {}), ('unpin', PLAN, 2, dict(solution_index='-1')),
              ('wrong-index', SUMMARY, 2, dict(solution='1514')), ('wrong-word', SUMMARY, 2, dict(word_e1='0x1')),
              ('wrong-M', PLAN, 2, dict(N_out='1025')), ('wrong-count', SUMMARY, 2, dict(runs_e1='8')),
              ('duplicate-rep', RUNS, 2, dict(rep='2')), ('unknown-arm', RUNS, 2, dict(lib='other')),
              ('wrong-rounds', RUNS, 2, dict(rounds='14')), ('missing', RUNS, 2, None),
              ('bad-ranks', INTERVALS, 2, dict(ranks='1..9')), ('negative-off-us', RUNS, 2, dict(off_us='-1')),
              ('driver-mask-swap', BASE, 2, {}), ('missing-link', BASE, 2, {}), ('wrong-citation', CAP, 2, {})]
    for label, path, line, updates in trials:
        tables = {key: deepcopy(EVENT.csv(key)) for key in (PLAN, RUNS, SUMMARY, INTERVALS)}
        base = json.loads(snapshot.text(BASE))
        graph = {edge['id']: edge for edge in base['edges']}
        record = json.loads(snapshot.text(CAP))
        if label == 'driver-mask-swap':
            graph['mask']['source'], graph['driver']['source'] = graph['driver']['source'], graph['mask']['source']
        elif label == 'missing-link':
            base['edges'].remove(graph['driver'])
        elif label == 'wrong-citation':
            record['cells'][0]['evidence'][0] = PLAN + ':3'
        elif updates is None:
            del tables[path][line]
        else:
            tables[path][line].update(updates)
        (directory / BASE).write_text(json.dumps(base))
        (directory / CAP).write_text(json.dumps(record, indent=2) + '\n')
        with patch.object(engine, 'ROOT', directory), patch.object(engine, 'collect', return_value=samples), \
                patch.object(engine, 'records', side_effect=lambda revision, key: tables[key]), \
                patch.object(sys, 'argv', ['codex_graph_cap.py', '--check']), redirect_stdout(StringIO()):
            try:
                engine.main()
            except (ValueError, KeyError, IndexError):
                require(label != 'positive', 'intact snapshot rejected')
                continue
            if label != 'positive':
                damaged.append(label)
    print('intact passed;', len(damaged), '/', len(trials) - 1, 'corruptions survived --check:', damaged)
    return bool(damaged)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--challenge', action='store_true')
    mode.add_argument('--handoff', action='store_true', help='separate host proofs from structural inputs')
    args = parser.parse_args()
    snapshot = Snapshot(args.revision)
    roster = indexed(snapshot, 'measurements', 'study cell edit')
    replay(snapshot, roster)
    if args.challenge or args.handoff:
        with TemporaryDirectory() as directory:
            return challenge(snapshot, roster, Path(directory), args.handoff)
    return False


if __name__ == '__main__':
    raise SystemExit(main())

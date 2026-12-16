#!/usr/bin/env python3
"""Usage: codex_review_real3.py R22 RUN950 IDS950.csv | R22 REMOTE942 --arch 942 [--previous V3] [--peer REV]."""

import argparse
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from math import isclose
from pathlib import Path
from statistics import geometric_mean, mean, median
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from codex_review_forecast import FREEZE, table
from codex_review_guard import csv_rows, load, write_rows
from codex_review_library import digest
from codex_review_panel3 import (COMMON, TIME_KEYS, aligned, check_fields, contrasts, discovery, incumbent_code, inputs,
                                 read, receipts, replay, slots)
from codex_review_phase3 import ARMS, CELLS, keyed
from codex_review_queue import require
from codex_review_records import LISTING, call, problem, schedule
from codex_review_ws_panel import ITERS, panel


BUILD = {942: '1ee5c677d0973bbb1dd1441639548cddde846b3b0c14086dcc41304f1348055d',
         950: 'dd2a44d8bd8606d296fdea99a9f2a88f10fd9beb8ab045324824c6ab9d7660cc'}
RUN950 = 'e6fc99c30f2938bbee0ea17eb147f456cb82d3cee5ed228b0e6206801b4a40aa'
RUN950V5 = '99311c8c92f142d18c93e6915e47dda1e62fe1d7b28891fefaf86ad8f735f7ce'
RUN942 = '45e82f00d96098657bc0f83ee4e07ba0f314eab720888f4e512ea9d0cd220ff6'
RUN942V5 = '9787e6e5458a92d15938246ee5c85d96531a49f0dc388b47de26d0484496ed1f'
PARTS = {'run942a': (3, 6, 8, 11, 12, 14, 15), 'run942b': (19, 20, 22, 26, 38, 41, 42), 'run942c': (6, 20)}
PARTS_V5 = {'v5a': (3, 8, 11, 12), 'v5b': (14, 15, 19, 22), 'v5c': (26, 38, 41, 42), 'v5d': (6,)}
LISTED = {950: {5: (8, 5), 8: (8, 5), 10: (28, 10), 28: (28, 10)}, 942: {26: (11, 26)}}


def build(path, arch):
    require(sha256(path.read_bytes()).hexdigest() == BUILD[arch], 'unverified binding table')
    records = read(path)
    require({row['arch'] for row in records} == {str(arch)}, 'wrong architecture')
    require(all(len({row[field] for row in records}) == len(records) for field in ('index', 'uid', 'kernel', 'name')),
            'reused build identity')
    indexed = keyed(records, 'cell', 'arm')
    require(set(indexed) == {(str(cell), arm) for cell in CELLS[arch] for arm in ARMS}, 'build coverage')
    return {cell: {arm: {field: indexed[str(cell), arm][field] for field in ('index', 'uid', 'name', 'kernel')}
                   for arm in ARMS} for cell in CELLS[arch]}


def check_cell(directory, arch, cell, data, pins, meta, slots):
    listed = [pins[index]['inc'] for index in LISTED[arch].get(cell, (cell,))]
    text = (directory / f'logs/cell{cell}.log').read_text()
    try:
        if meta['guard'] == 'fail-closed-v5':
            text = receipts(text, slots)
        return replay(meta, slots, text, arch, cell, data, pins[cell], 6, listed=listed)
    except (ValueError, KeyError) as error:
        raise ValueError((arch, cell, error)) from error


def check950(directory, data, pins):
    version = {RUN950: 'fail-closed-v4', RUN950V5: 'fail-closed-v5'}.get(digest(directory))
    require(version is not None, 'changed gfx950 recording')
    meta = read(directory / 'meta.csv')
    slots = read(directory / 'timing.csv', TIME_KEYS)
    cells = CELLS[950]
    require(tuple(int(row['cell']) for row in meta) == cells and all(row['guard'] == version for row in meta),
            'wrong frame or protocol')
    require([int(row['cell']) for row in slots] == [cell for cell in cells for offset in range(48)], 'slot sequence')
    print('gfx950', version, 'compiled UIDs, timing receipts' if version.endswith('5') else 'compiled UIDs only')
    return {cell: check_cell(directory, 950, cell, data, pins, record, slots[48 * pos:48 * (pos + 1)])
            for pos, (cell, record) in enumerate(zip(cells, meta, strict=True))}


def observed(root, text, data, cell):
    pins = {}
    for arm in ARMS:
        prefix, suffix = text.split(f'## summary {arm} rc=0\n')
        require(prefix, 'summary before discovery')
        entries = LISTING.findall(suffix.split('## ')[0])
        record = dict(zip(('index', 'uid', 'name', 'kernel'), [value for key, value in entries], strict=True))
        item = data[0][str(cell), arm]
        require(record['name'].replace('_K1_', '_') == item['name'].replace('_K1_', '_') and
                record['kernel'] == item['symbol'], (cell, arm, 'observed vs generated'))
        pins[arm] = record
    require(incumbent_code(root, 942, cell) == pins['inc']['uid'], (cell, 'source UID'))
    return pins


def check_complex(text, meta, cell, data, pins, refused):
    require(cell in (6, 20) and (refused or cell == 20), 'unexpected exception')
    check_fields(meta, dict(cell=cell, parser='paren-aware-v2', common=COMMON, env=''), 'complex metadata')
    explanation = "compute_type='f64_r' but the call asked 'f64_c'"
    stages = ['discover'] + [f'summary {arm}' for arm in ARMS]
    if cell == 6:
        stages += [f'validate {arm}' for arm in ARMS]
    if refused:
        require(meta['status'] == f'not run: probe failed ({explanation})' and not meta['arms'], 'alias refusal')
        stages += ['probe', 'refusal']
    prefix, *sections = text.split('## ')
    require(not prefix, 'leading garbage')
    request = problem(data[2][cell])
    for stage, section in zip(stages, sections, strict=True):
        head, body = section.split('\n', 1)
        if stage == 'refusal':
            require(head == meta['status'] and not body.strip(), 'failure reason')
            continue
        expected = f'probe rc=0 ({explanation})' if stage == 'probe' else f'{stage} rc=0'
        require(head == expected, (cell, 'status'))
        if stage == 'discover':
            discovery(body, meta, 942, request, pins['inc'], [pins['inc']])
            continue
        arm = 'inc' if stage == 'probe' else stage.split()[1]
        pin = pins[arm]
        item = data[0][str(cell), arm]
        checked = {key.removeprefix(arm + '_'): value for key, value in meta.items() if key.startswith(arm + '_')}
        validation = 'skipped(size)' if cell == 20 else f'invalid output ({explanation})'
        check_fields(checked, dict(index=pin['index'], uid=pin['uid'], kernel=item['name'], symbol=pin['kernel'],
                                   probe_ok=int(not refused), rc=0, valid=validation), (cell, arm))
        fields = None
        if stage.startswith('summary') and arm != 'inc':
            fields = schedule(data[1][str(cell),], 942, arm, int(item['occupancy']))
            check_fields(checked, {key.split('(')[0]: val for key, val in fields.items()}, (cell, arm))
        call(body, 942, pin, request, stage.startswith('validate'), fields)


def check942(root, archive, data, compiled):
    require(digest(archive) == RUN942, 'changed gfx942 recording')
    pins, samples = {}, {}
    for name, cells in PARTS.items():
        folder = archive / name
        meta = read(folder / 'meta.csv')
        records = read(folder / 'timing.csv', TIME_KEYS)
        refused = {6, 20} if name != 'run942c' else set()
        version = 'fail-closed-v4' if name == 'run942c' else 'fail-closed-v3'
        require([int(row['cell']) for row in records] ==
                [cell for cell in cells if cell not in refused for offset in range(48)], 'slot order, total or retry')
        for cell, record in zip(cells, meta, strict=True):
            require(record['cell'] == str(cell) and record['guard'] == version, 'wrong cell or producer')
            text = (folder / f'logs/cell{cell}.log').read_text()
            actual = observed(root, text, data, cell)
            if compiled is not None:
                require(compiled[cell] == actual, (cell, 'built pin mismatch'))
            require((cell in pins) == (name == 'run942c') and actual == pins.get(cell, actual), 'retry binding')
            pins[cell] = actual
            times = [row for row in records if row['cell'] == str(cell)]
            if cell in refused or cell == 20:
                check_complex(text, record, cell, data, actual, cell in refused)
            if cell in refused:
                require(not times, 'duplicate initial times')
                continue
            require(cell not in samples, 'multiple runs')
            if cell == 20:
                samples[cell] = slots(record, times, ARMS, actual, 6)
            else:
                samples[cell] = check_cell(folder, 942, cell, data, pins, record, times)
    bindings = [pin for group in pins.values() for pin in group.values()]
    require(sorted(int(pin['index']) for pin in bindings) == list(range(56)) and
            all(len({pin[key] for pin in bindings}) == 56 for key in ('uid', 'name', 'kernel')), 'incomplete bindings')
    require(set(samples) == set(CELLS[942]), 'panel changed')
    print('gfx942: 6 and 20 no initial slots; four missing validations on 20. Binding:',
          'compiled' if compiled else 'logged IDs, emitted names and original UIDs only; no compiled ID attestation')
    return {cell: samples[cell] for cell in CELLS[942]}


def check942v5(root, archive, previous, data, compiled):
    require(digest(archive) == RUN942V5, 'changed gfx942 v5 recording')
    check942(root, previous, data, compiled)
    earlier = {cell: previous / part / f'logs/cell{cell}.log' for part, cells in PARTS.items() for cell in cells}
    pins = {cell: observed(root, log.read_text(), data, cell) for cell, log in earlier.items()}
    samples = {}
    for part, cells in PARTS_V5.items():
        folder = archive / part
        meta = read(folder / 'meta.csv')
        records = read(folder / 'timing.csv', TIME_KEYS)
        require([int(row['cell']) for row in records] == [cell for cell in cells for offset in range(48)], 'slots')
        for cell, record in zip(cells, meta, strict=True):
            require(cell not in samples and record['guard'] == 'fail-closed-v5', 'duplicate or wrong version')
            times = [row for row in records if row['cell'] == str(cell)]
            samples[cell] = check_cell(folder, 942, cell, data, pins, record, times)
    require(set(samples) == set(CELLS[942]) - {20}, 'changed v5 partition')
    print('gfx942 v5: cell 20 absent, all remaining bindings match the previous frame')
    return {cell: samples[cell] for cell in sorted(samples)}


def analyze(samples):
    ordered = {}
    for reference, edit, stats, blocks in contrasts(samples):
        def pooled(indices):
            slots = [2 * index + position for index in indices for position in range(2)]
            return mean(samples[edit][slot] for slot in slots) / mean(samples[reference][slot] for slot in slots) - 1

        size = len(blocks)
        require(size == 6, 'repeat count')
        loo = [pooled([index for index in range(size) if index != drop]) for drop in range(size)]
        parity = [pooled(range(start, size, 2)) for start in (0, 1)]
        floor = stats['both_floor']
        require((max([*blocks, *loo, *parity]) < -floor) == (max(blocks) < -floor), 'pool consistency')
        stats.update(blocks=blocks, loo_worst=max(loo), delta_even_blocks=parity[0], delta_odd_blocks=parity[1],
                     robust=stats['direction'] == 'win' and max(blocks) < -floor)
        ordered[reference, edit] = stats
    matched_queue, matched_inc = aligned(samples)
    ordered['sk4', 'sk4_ws']['matched'] = matched_queue
    ordered['inc', 'sk4_ws']['matched'] = matched_inc
    ordered['inc', 'sk4']['matched'] = (1 + matched_inc) / (1 + matched_queue) - 1
    levels = [[value for arm in samples.values() for index, value in enumerate(arm) if index // 2 % 2 == parity]
              for parity in (0, 1)]
    trend = geometric_mean(levels[1]) / geometric_mean(levels[0])
    baseline = geometric_mean(value for index, value in enumerate(samples['inc']) if index % 4 < 2)
    static = geometric_mean(value for index, value in enumerate(samples['sk3']) if index % 4 >= 2)
    ordered['inc', 'sk3']['matched'] = static / baseline / trend - 1
    return ordered


def display(results):
    print('cell  B/A Q/A S/A S/Q (mean/min-call/both-floor %, faster blocks); S/Q aligned %, Q/A aligned %')
    counts = Counter()
    for cell, contrasts_for_cell in results.items():
        values = []
        for pair, stats in contrasts_for_cell.items():
            values.append('/'.join(f'{100*stats[key]:+.3f}' for key in ('meas_delta_mean', 'meas_delta_min', 'both_floor'))
                          + f" {stats['faster']}/6")
            counts[pair, stats['direction']] += 1
            if stats['robust']:
                counts[pair, 'robust'] += 1
        print(cell, *values, *[round(100 * contrasts_for_cell[pair]['matched'], 3)
                               for pair in [('sk4', 'sk4_ws'), ('inc', 'sk4')]])
    for pair in next(iter(results.values())):
        print(pair, 'wins/losses/unclear; all-block wins',
              *[counts[pair, outcome] for outcome in ('win', 'loss', 'unclear', 'robust')])


def calibration(results, predictions):
    for reference, edit in next(iter(results.values())):
        counts = Counter()
        misses, errors, both, consistent, sensitive = [], [], [], [], []
        for cell, entries in results.items():
            record = predictions[str(cell),]
            stats = entries[reference, edit]
            delta = stats['meas_delta_mean']
            fields = ('delta_best_', 'predicted_delta_', 'delta_worst_')
            lower, center, upper = (float(record[key + edit]) for key in fields)
            limit = stats['both_floor']
            if reference == 'sk4':
                require(all(record[key + edit] == record[key + reference] for key in fields), 'different forecasts')
                lower = center = upper = 0.0
                floor = limit
            else:
                floor = stats['floor_used']
                counts['candidate'] += record['decision_' + edit] == 'candidate'
            require(lower <= center <= upper, 'malformed forecast')
            counts['inside'] += lower <= delta <= upper
            counts['point'] += lower - floor <= delta <= upper + floor
            errors.append(abs(delta - center))
            if not lower - floor <= delta <= upper + floor:
                misses.append(f'{cell}{"+" if delta > upper else "-"}')
            if stats['direction'] != 'unclear':
                both.append(cell)
                if min(stats['blocks']) > limit or max(stats['blocks']) < -limit:
                    consistent.append(cell)
            even, odd = stats['delta_even_blocks'], stats['delta_odd_blocks']
            if abs(even - odd) > 2 * limit or (even < -limit) != (odd < -limit):
                sensitive.append(cell)
        print('calibration', edit, '/', reference, 'n, candidate, exact, expanded, medAE pp', len(errors),
              counts['candidate'], counts['inside'], counts['point'], round(100 * median(errors), 4),
              'miss', ','.join(misses), 'resolved/all-block', len(both), len(consistent), 'orders', sensitive)


def compare_row(row, stats, incremental):
    if incremental:
        mapping = {'ws_vs_q_mean': 'meas_delta_mean', 'ws_vs_q_mincall': 'meas_delta_min',
                   'ws_vs_q_floor': 'both_floor'}
        field = 'ws_vs_q_blocks'
        shown = stats['robust']
        if 'ws_vs_q_matched' in row:
            mapping['ws_vs_q_matched'] = 'matched'
            limit = stats['both_floor']
            shown = shown and stats['matched'] < -limit
            slower = stats['direction'] == 'loss' and min(stats['blocks']) > limit and stats['matched'] > limit
            expected = ('S faster' if shown else 'S slower' if slower else
                        'as predicted' if abs(stats['meas_delta_mean']) <= limit else 'unresolved')
            require(row['ws_vs_q_verdict'].startswith(expected), (row['cell'], 'increment label'))
        require(row['ws_increment'] == ('shown' if shown else 'not shown'), 'increment verdict')
    else:
        mapping = {key: key for key in ('inc_mean_us', 'edit_mean_us', 'meas_delta_mean', 'block_ratio_sd',
                                        'aa_noise_maxabs', 'floor_used', 'loo_worst', 'delta_even_blocks',
                                        'delta_odd_blocks')}
        mapping.update(inc_mincall_us='inc_min_us', edit_mincall_us='edit_min_us', meas_delta_mincall='meas_delta_min',
                       guard_floor='both_floor', edit_null_maxabs='edit_noise')
        if 'matched_delta' in row:
            mapping['matched_delta'] = 'matched'
        field = 'block_deltas'
    for column, key in mapping.items():
        require(float(row[column]) == round(stats[key], 3 if column.endswith('_us') else 4),
                (row['cell'], row['arm'], column, row[column], stats[key]))
    require(row[field].split() == [f'{value:+.4f}' for value in stats['blocks']], (row['cell'], row['arm'], field))


def compare(results, predictions, rows):
    if ('20',) in predictions and 20 not in results:
        missing = rows.pop(('20', ''))
        require(missing['verdict'] == 'not measured' and not any(missing[key] for key in
                ('guard', 'cell_enable', 'meas_delta_mean', 'ws_increment')), 'phantom measurement or enable')
        print('20 explicitly not measured, no peer recommendation')
    require(set(rows) == {(str(cell), arm) for cell in results for arm in ARMS[1:]}, 'peer coverage')
    verified = Counter()
    decisions = {}
    for cell, measured in results.items():
        forecast = predictions[str(cell),]
        decision, = {rows[str(cell), arm]['cell_enable'] for arm in ARMS[1:]}
        if decision != 'inc':
            require(decision in ARMS[1:] and rows[str(cell), decision]['guard'] == 'enable', 'ungated decision')
            require(decision != 'sk4_ws' or measured['sk4', decision]['robust'], 'no independent increment')
            decisions[cell] = decision
        for arm in ARMS[1:]:
            row = rows[str(cell), arm]
            status = 'skipped(size)' if cell == 20 else 'pass'
            require(row['inc_valid'] == row['edit_valid'] == status and row['blocks'] == '6', (cell, arm, 'status'))
            stats = measured['inc', arm]
            compare_row(row, stats, False)
            for observed, key in [('pred_lo', 'delta_best'), ('pred_mid', 'predicted_delta'), ('pred_hi', 'delta_worst')]:
                require(isclose(float(row[observed]), float(forecast[key + '_' + arm])), (cell, arm, key))
            candidate = forecast['decision_' + arm] == 'candidate'
            require(row['pred_decision'] == forecast['decision_' + arm] and float(row['pred_error_mid']) ==
                    round(stats['meas_delta_mean'] - float(row['pred_mid']), 4), (cell, arm, 'prediction error'))
            whole = (arm == 'sk3' and int(forecast['tiles']) % int(forecast['sk_grid']) == 0)
            eligible = status == 'pass' and candidate and not whole and stats['robust']
            if 'matched_delta' in row:
                eligible = eligible and stats['matched'] < stats['both_floor'] * -1
            require((row['guard'] == 'enable') == eligible, (cell, arm, 'guard'))
            if status != 'pass':
                require(row['cell_enable'] == 'inc' and row['verdict'].startswith('UNVALIDATED'), 'size skip accepted')
            if arm == 'sk4_ws':
                compare_row(row, measured['sk4', arm], True)
            if row['guard'] == 'enable':
                verified[arm] += 1
    print('peer rows reconciled', len(rows), 'S/Q contrasts', len(results), 'row guard counts', dict(verified))
    print('reported peer cell decisions other than inc', decisions)


def peer(root, revision, directories, arch, results, predictions, ids=None):
    with TemporaryDirectory() as temporary:
        folder = Path(temporary)
        load(folder, revision, 'bench/remote/fe2_run.py')
        analyzer = load(folder, revision, 'tools/feature_enable_p2.py')
        write_rows(folder / 'frozen.csv', table(FREEZE, f'data/feature_enable_p3_frozen_gfx{arch}.csv'))
        options = SimpleNamespace(frozen=folder / 'frozen.csv', run=directories, validate=[], out=folder / 'result.csv',
                                  names=root / f'panel/names{arch}.csv', logic_dir=root / f'panel/logic{arch}',
                                  cells=[root / f'panel/cells{arch}.txt'], min_floor=.01, min_blocks=4,
                                  ids=[ids] if ids else [])
        with redirect_stdout(StringIO()):
            analyzer.cmd_analyze(options)
        records = keyed(csv_rows(options.out), 'cell', 'arm')
        if ids:
            require(all(row['identity_binding'] == 'compiled' for row in records.values()
                        if row['arm'] and row['cell_enable'] != 'inc'), 'unbound enable')
        compare(results, predictions, records)


def overlap(path, directory, commands, results):
    with redirect_stdout(StringIO()):
        plan, pins, event = panel(path, '5b6c9dda049')
    summarized = keyed(event, 'cell', 'pair')
    metadata = keyed(read(directory / 'meta.csv'), 'cell')
    labels = {'A': 'inc', 'Q': 'sk4', 'S': 'sk4_ws'}
    require(set(map(int, plan)).intersection(results) == {3, 8, 12}, 'changed overlap')
    for cell in ('3', '8', '12'):
        record = metadata[cell,]
        require(commands[int(cell)].split() == plan[cell]['args'], 'different base requests')
        hot = int(record['iters'])
        print(cell, 'host hot/cold', hot, max(5, hot // 10), 'event hot/cold', ITERS[cell], 10)
        for label, arm in labels.items():
            expected = plan[cell]['arms'][label]
            require(record[arm + '_symbol'] == expected['kernel'], 'different symbol')
            require((record[arm + '_uid'] == expected['uid']) == (label == 'A'), 'unexpected UID identity')
            if label != 'A':
                require(int(record[arm + '_final']) == expected['grid'] and
                        int(record[arm + '_required'].split()[0]) == expected['workspace'], 'grid or partial bytes')
            print(' ', label, 'index host/event', record[arm + '_index'], pins[cell + label]['index'],
                  'UID host/event', record[arm + '_uid'], expected['uid'])
        for pair in ('QA', 'SA', 'SQ'):
            item = summarized[cell, pair]
            host = results[int(cell)][labels[pair[1]], labels[pair[0]]]
            print(' ', pair, 'mean/min/floor %, host',
                  *(round(100 * host[key], 3) for key in ('meas_delta_mean', 'meas_delta_min', 'both_floor')),
                  host['direction'], 'event', *(round(item[key], 3) for key in ('mean_pct', 'min_pct', 'floor_pct')),
                  item['result'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('ids', type=Path, nargs='?')
    parser.add_argument('--arch', type=int, choices=(942, 950), default=950)
    parser.add_argument('--peer')
    parser.add_argument('--compiled', action='store_true', help='require compiled bindings in the peer replay')
    parser.add_argument('--overlap', type=Path)
    parser.add_argument('--previous', type=Path, help='required identity anchor for the separate v5 gfx942 panel')
    args = parser.parse_args()
    arch = args.arch
    data = inputs(args.root, arch)
    pins = build(args.ids, arch) if args.ids else None
    if args.previous:
        require(arch == 942, 'v3/v4 identity anchor applies only to gfx942')
        verified = check942v5(args.root, args.run, args.previous, data, pins)
        directories = [args.run / part for part in PARTS_V5]
    elif arch == 942:
        verified = check942(args.root, args.run, data, pins)
        directories = [args.run / part for part in PARTS]
    else:
        require(pins is not None, 'gfx950 requires the pinned compiled IDs')
        verified = check950(args.run, data, pins)
        directories = [args.run]
    results = {cell: analyze(frame) for cell, frame in verified.items()}
    validated = {cell: frame for cell, frame in results.items() if cell != 20}
    display(validated)
    calibration(validated, data[1])
    if 20 in results:
        print('20 UNVALIDATED: diagnostic mean ratios only, no gate or win count',
              [round(100 * entry['meas_delta_mean'], 4) for entry in results[20].values()])
    if args.peer:
        require(not args.compiled or args.ids, 'compiled mode requires IDs')
        peer(args.root, args.peer, directories, arch, results, data[1], args.ids if args.compiled else None)
    if args.overlap:
        require(arch == 942, 'clock comparison requires gfx942')
        overlap(args.overlap, directories[0], data[2], results)


if __name__ == '__main__':
    main()

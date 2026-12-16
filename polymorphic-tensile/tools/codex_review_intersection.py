#!/usr/bin/env python3
"""Usage: codex_review_intersection.py R67 R63 R57/square [--event REV] [--band REV] (saved traces)."""

import argparse
import json
from math import comb, sqrt
from pathlib import Path
import re
from statistics import median

from codex_review_e1raw import PANEL, RECORD, pin_of, planned, read
from codex_review_evidence import geo
from codex_review_graphrows import Snapshot
from codex_review_inproc import DIAG, LIBS, PREFIX, reduce_runs, rounded, timing
from codex_review_library import encoded, unique
from codex_review_queue import require
from codex_review_ring import CASES, panel, replay, sha


MATCH = {'bb512': 'fp8-kv512-bf8bf8', 'fb512': 'fp8-kv512-f8bf8', 'ff512': 'fp8-kv512-f8f8',
         'kv2048': DIAG, 'kv8192': 'h10132-kv8192', 'q512': 'pin10555-8b-q-512',
         'bigq512': 'pin10555-70b-q-512', 'biggate512': 'pin10555-70b-gateup-512'}
FILES = {'inproc_9rep': 'inproc_summary', 'inproc_3rep': 'inproc_n3_summary', 'process_per_slot': 'ab_summary',
         'inproc_diagnostic_9rep': 'diag_kv2048_summary'}


def published(snapshot, key):
    return snapshot.csv(f'data/uso_col_parity_{key}_gfx1201.csv')


def table_check(snapshot, root, gates):
    files = {'inproc_summary': 'summary_n9', 'inproc_n3_summary': 'summary', 'inproc_runs': 'runs_n9'}
    for target, source in files.items():
        expected = read(root / 'inproc' / (PREFIX + source + '.csv'))
        require(list(published(snapshot, target).values()) == expected, 'changed public CSV: ' + target)
    require(list(published(snapshot, 'ab_summary').values()) == read(gates / 'uso_col_parity_ab_summary.csv'),
            'host ABBA CSV')
    print('frozen and published rows match: 180 event runs + 10 extended, 10 initial, 10 host summaries')


def intervals(snapshot, root, plan):
    order = [row['name'] for row in read(root / 'inproc' / 'cells.csv')]
    require(set(order) == set(plan) and len(order) == len(plan), 'runner cells')
    reps = range(1, 10)
    runs = list(published(snapshot, 'inproc_runs').values())
    lookup = {(row['cell'], row['lib'], int(row['rep'])): float(row['x_vs_off_pct']) for row in runs}
    expected = {(name, lib, rep) for name in order for lib in LIBS for rep in reps}
    require(lookup.keys() == expected and len(runs) == len(expected), 'event roster')
    recorded = list(published(snapshot, 'inproc_intervals').values())
    require([row['cell'] for row in recorded] == order, 'interval roster')
    coverage = sum(comb(9, count) for count in range(2, 8)) / 512
    for number, row in enumerate(recorded):
        name = row['cell']
        require((row['n'], row['ranks']) == ('9', '2..8'), name)
        values = {lib: [lookup[name, lib, rep] for rep in reps] for lib in LIBS}
        changes = [100 * (left - right) / (100 + right) for left, right in
                   zip(values['e1'], values['col'], strict=True)]
        fields = {'nominal_coverage': round(coverage, 4), 'e1_vs_col_matched_median': round(median(changes), 3)}
        for label, samples in [('e1_vs_off', values['e1']), ('col_vs_off', values['col']),
                               ('e1_vs_col_matched', changes)]:
            ordered = sorted(samples)
            fields.update({label + '_lo': ordered[1], label + '_hi': ordered[-2]})
        for parity, lib in enumerate(('e1', 'col')):
            subset = [changes[rep - 1] for rep in reps if (rep + number) % 2 == parity]
            fields['e1_vs_col_' + lib + '_first'] = median(subset)
        require(set(row) == set(fields) | {'cell', 'n', 'ranks'}, name)
        require(all(float(row[key]) == round(value, 3 if key != 'nominal_coverage' else 4)
                    for key, value in fields.items()), (name, fields))
    print('10 intervals from rounded process summaries; nominal iid coverage', coverage)


def diagnostic(snapshot, directory, solution, cell):
    reports = list(published(snapshot, 'diag_kv2048_runs').values())
    require(len(reports) == 18, 'diagnostic count')
    references = {(row['lib'], int(row['rep'])): row for row in reports}
    seen, groups = set(), []
    for lib in LIBS:
        probe = (directory / f'probe_{DIAG}_{lib}.txt').read_text().splitlines()
        valid = [line for line in probe if line.startswith('VALID ')]
        records = []
        for rep in range(1, 10):
            path = directory / f'time_{DIAG}_{lib}_r{rep}.txt'
            row = timing(path, cell, solution, lib, rep, valid, seen)
            saved = references[lib, rep]
            require((saved['cell'], saved['rounds']) == (DIAG, '15') and
                    all(float(saved[key]) == value for key, value in rounded(row).items()), 'diagnostic run')
            records.append(row)
        groups.append(records)
    fields, pairs = reduce_runs(groups)
    saved, = published(snapshot, 'diag_kv2048_summary').values()
    require(all(float(saved[key]) == value for key, value in rounded(fields).items()), 'diagnostic summary')
    rank_sum = sum((left['x_vs_off_pct'] > right['x_vs_off_pct']) +
                   .5 * (left['x_vs_off_pct'] == right['x_vs_off_pct']) for left in groups[0] for right in groups[1])
    print('diagnostic U', rank_sum, 'z uncorrected', round((rank_sum - 40.5) / sqrt(81 * 19 / 12), 4),
          'matched E1 faster', sum(value < 0 for value in pairs), 'of 9')


def edits(snapshot, plan):
    document = json.loads(snapshot.text(RECORD), object_pairs_hook=unique)
    pattern = json.loads(snapshot.text('graph/patterns/uso2-keep-start-count.json'), object_pairs_hook=unique)
    forecasts = document['predicted']['cells']
    measured = document['measured']['cells']
    pattern_rows = pattern['measured_recovery']['cells']
    require(len(forecasts) == len(plan) and measured.keys() == pattern_rows.keys() == plan.keys(), 'edit roster')
    table = {}
    count = 0
    for forecast in forecasts:
        name = forecast['cell']
        require(name not in table and all(forecast[key] == value for key, value in plan[name].items()),
                (name, 'prediction drift'))
        rows = measured[name]
        require(set(rows) == (set(FILES) if name == DIAG else set(FILES) - {'inproc_diagnostic_9rep'}), name)
        for method, fields in rows.items():
            path, line = fields['evidence'].split(':')
            require(path == f'polymorphic-tensile/data/uso_col_parity_{FILES[method]}_gfx1201.csv', method)
            data = published(snapshot, FILES[method])[int(line)]
            require(data['cell'] == name, (name, 'misattribution'))
            for field, value in fields.items():
                if field in ('note', 'evidence'):
                    continue
                if field == 'digests':
                    require(value == {arm: data['digest_' + arm.lower()] for arm in ('OFF', 'COL', 'E1')}, name)
                elif field == 'noise_floor_pct' and isinstance(value, dict):
                    require(value == {part: float(data[part + '_pct']) for part in ('f_in', 'f_rep', 'f_x')}, name)
                else:
                    source = data['floor_pct' if field == 'noise_floor_pct' else field]
                    require(value == source or float(value) == float(source), (name, field))
            count += 1
        event = rows['inproc_9rep']
        table[name] = event
        item = pattern_rows[name]
        col, edited = event['col_vs_off_pct'], event['e1_vs_off_pct']
        require(item['evidence'] == event['evidence'] and item['tol_pct'] == event['tol_pct'] and
                item['cost_of_trigger_col_vs_off_pct'] == col and item['after_compensation_e1_vs_off_pct'] == edited
                and abs(item['recovered_pp'] - col + edited) <= .005001, (name, 'pattern units'))
    aggregate = document['measured']['aggregates_inproc_9rep_gm_pct']
    for cohort, members in [('over_class_7', [name for name in table if plan[name]['cls'] == 'over']),
                            ('five_active_repairs', [name for name in table if name.startswith(('fp8-', 'h10132'))])]:
        for field in ('col_vs_off', 'e1_vs_off'):
            expected = geo([table[name][field + '_pct'] for name in members])
            require(round(expected, 2) == aggregate[cohort][field], (cohort, field, expected))
    print(count, 'method records and', len(table), 'pattern records; forecast fields preserved')
    return table


def masked(frame):
    packet = bytearray()
    addresses = {}
    for line in frame.splitlines():
        if not line.startswith('['):
            continue
        field = re.fullmatch(r'\[(\d+)\.\.(\d+)\] (\w+): ((?:[0-9a-f]{2} )+)\(([^()]+)\)', line)
        require(field and int(field[1]) == len(packet), 'field order')
        data = bytes.fromhex(field[4])
        number = int.from_bytes(data, 'little')
        if len(packet) in (32, 40, 72, 80):
            require(field[3] == {32: 'a', 40: 'b', 72: 'd', 80: 'c'}[len(packet)] and number > 0
                    and len(data) == 8 and field[5] == hex(number), 'address field')
            addresses[field[3]] = number
            data = bytes(8)
        else:
            require(field[5] == ('0.000976562' if len(packet) == 64 else str(number)), 'byte/decimal conflict')
        packet.extend(data)
        require(len(packet) == int(field[2]) + 1, 'field size')
    require(addresses['c'] == addresses['d'] and len(set(addresses.values())) == 3, 'aliases')
    return bytes(packet)


def compare(root, square, band, plan, estimates, event):
    items, cells = panel(square, band.rev, True)
    document = json.loads(band.text('graph/edits/codex-col-parity-band.json'), object_pairs_hook=unique)
    rows = {row['cell']: row for row in document['measurements']}
    require(set(rows) == set(cells) == set(MATCH) | {'gate512'}, 'band roster')
    require(set(plan) == set(MATCH.values()) | {'gate128', 'pin10614-kv512'}, 'E1 roster')
    for key, name in MATCH.items():
        row, cell = rows[key], plan[name]
        pin = pin_of(cell)
        item = items[pin]
        require(pin == row['index'] == CASES[key][0] and encoded(int(row['uid'])) == PANEL[pin][2]
                and str(item['uid']) == row['uid'] and sha(item['symbol'].encode()).startswith(PANEL[pin][3]), 'UID')
        require(all(cell[dim] == row[dim] for dim in 'MNK') and cell['dtype'].replace('->', '/') == row['dtype']
                and row['edited_column_errors'] == 0, 'geometry or gate')
        bad, _ = replay(square, key, item, cells[key], True)
        require(bad > 0, 'baseline did not break column gate')
        raw = (root / 'inproc' / f'probe_{name}_e1.txt').read_text()
        frames = re.split(r'(?m)^Kernel ', raw)[1:]
        require(len(frames) == 6 and all(frame.splitlines()[0] == item['symbol'] for frame in frames), 'kernel')
        for arm, mode in [('A', 0), ('C', 2)]:
            expected = bytes.fromhex(cells[key]['probes'][arm]['packet'])
            observed = masked(frames[mode])
            require(observed == masked(frames[mode + 3]), 'inconsistent probe vs validation')
            differences = [pos for pos, pair in enumerate(zip(expected, observed, strict=True)) if pair[0] != pair[1]]
            require(differences == ([6] if mode == 2 and pin == 10132 else []), (key, 'masked packet', differences))
            require(int.from_bytes(observed[4:8], 'little') == int(cell['word_e1' if mode else 'word_off'], 0), name)
            if mode == 2:
                require(expected[6] == row['b'] and (pin != 10132 or observed[6] == 32 and row['X'] == 8), 'cap')
                driver = range(row['X'])
                require(all((tile & (expected[6] - 1)) == (tile & (observed[6] - 1)) for tile in driver), 'phase')
        if name == DIAG:
            diagnostic(event, root / 'inproc_diag_kv2048', {'kernelName': item['symbol']}, cell)
        observed = estimates[name]
        print(f"{key:12s} E1/OFF {observed['e1_vs_off_pct']:+.3f} tol {observed['tol_pct']:.3f}",
              f"F/A {row['measured_delta_pct']:+.3f} sd {row['noise_floor_pp']:.3f} {row['verdict']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('archive', 'gates', 'square'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--event', default='dd1c03e7ec3')
    parser.add_argument('--band', default='c6ed3a616b3')
    args = parser.parse_args()
    event, band = Snapshot(args.event), Snapshot(args.band)
    plan = planned()
    table_check(event, args.archive, args.gates)
    if event.rev != Snapshot('07e43a36c33').rev:
        intervals(event, args.archive, plan)
    estimates = edits(event, plan)
    compare(args.archive, args.square, band, plan, estimates, event)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Usage: codex_review_cardguard.py b9b1a2ab44a [--selective] [--binding]. Offline damage checks."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import csv
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from codex_review_corefolds import load
from codex_review_graphrows import ROOT, Snapshot
from codex_review_queue import require


def faults(records, selective):
    first, second = [index for index, row in enumerate(records) if row['usable'] == '1'][:2]
    rejected = next(index for index, row in enumerate(records) if row['usable'] == '0')
    require(records[first]['mid'] == 'm8919c08dd6', 'control MID')
    yield 'deleted-row', records[:first] + records[first + 1:]
    yield 'duplicate-overwrite', [records[second] if pos == first else row for pos, row in enumerate(records)]
    yield 'missing-gated-column', [{key: value for key, value in row.items() if key != 'loco_gated_structure_pct'}
                                   for row in records]
    swapped = list(records)
    for source, target in [(first, second), (second, first)]:
        swapped[source] = dict(records[source], mid=records[target]['mid'])
    yield 'swapped-mids', swapped
    for label, position, field, value in [
        ('missing-quote', first, 'loco_structure_pct', ''), ('inactive', first, 'usable', '0'),
        ('reactivated', rejected, 'usable', '1'), ('bad-number', first, 'loco_structure_pct', 'nan'),
        ('zero-time', first, 'loco_structure_pct', '-100'), ('wrong-outcome', first, 'meas_pct', '92'),
        ('wrong-edit', first, 'edit_id', 'sk_sk3'), ('wrong-source', first, 'source', 'other.csv:4'),
        ('wrong-family', first, 'family', 'streamk+ws'), ('wrong-N', first, 'N', '8192'),
    ]:
        require(records[position][field] != value, label)
        changed = list(records)
        changed[position] = records[position] | {field: value}
        yield label, changed
    if selective:
        flag = 'loco_gated_anchored_active'
        live = next(index for index, row in enumerate(records) if row['usable'] == row[flag] == '1')
        silent = next(index for index, row in enumerate(records) if row['usable'] == '1' and row[flag] == '0')
        for label, position, field, value in [
            ('empty-flag', live, flag, ''), ('bad-flag', live, flag, '2'), ('loose-flag', live, flag, '01'),
            ('discard-live', live, flag, '0'), ('promote-silent', silent, flag, '1'),
            ('bad-live-price', live, 'loco_gated_anchored_pct', 'nan'),
            ('empty-live-price', live, 'loco_gated_anchored_pct', ''),
            ('bad-live-time', live, 'loco_gated_anchored_pct', '-100'),
            ('bad-live-outcome', live, 'meas_pct', 'inf'),
        ]:
            require(records[position][field] != value, label)
            changed = list(records)
            changed[position] = records[position] | {field: value}
            yield label, changed


def bindings(records):
    flag, price = 'loco_gated_anchored_active', 'loco_gated_anchored_pct'
    live = [index for index, row in enumerate(records) if row['usable'] == row[flag] == '1']
    first = live[0]
    other = next(index for index in live if records[index][price] != records[first][price])
    swapped = list(records)
    for source, target in ((first, other), (other, first)):
        swapped[source] = records[source] | {price: records[target][price]}
    yield 'price-swap', swapped
    for field, value in [('kind', 'unknown'), ('shape', 'changed'), ('noise_is_floor', '2')]:
        require(records[first][field] != value, field)
        changed = list(records)
        changed[first] = records[first] | {field: value}
        yield 'wrong-' + field, changed
    yield 'duplicate-header', records
    yield 'extra-column', records


def run(snapshot, core, selective, binding):
    graph = Path(core.GRAPH_DIR)
    graph.mkdir(parents=True, exist_ok=True)
    measurements = graph / 'measurements.csv'
    measurements.write_text(snapshot.text('graph/measurements.csv'))
    file = graph / 'eval/predictions.csv'
    file.parent.mkdir(exist_ok=True)
    script = Path(core.HERE) / 'graph_core_scoreboard.py'
    script.write_text(snapshot.text('tools/graph_core_scoreboard.py'))
    for module in ('graph_core_ingest', 'graph_core_eval'):
        if 'import ' + module in script.read_text():
            require(module not in sys.modules, module)
            (script.parent / (module + '.py')).write_text(snapshot.text('tools/' + module + '.py'))
    spec = spec_from_file_location('checked_scoreboard', script)
    reader = module_from_spec(spec)
    spec.loader.exec_module(reader)
    blob = subprocess.check_output(['git', 'show', f'{snapshot.rev}:polymorphic-tensile/graph/eval/predictions.csv'],
                                   cwd=ROOT)
    sidecar = file.with_suffix('.csv.sha256')
    if hasattr(reader, 'verify_digest'):
        sealed = snapshot.text('graph/eval/predictions.csv.sha256')
        require(sealed == sha256(blob).hexdigest() + '  predictions.csv\n', 'published digest')
        sidecar.write_text(sealed)

    def write(rows, damage):
        with file.open('w', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\r\n' if b'\r\n' in blob else '\n')
            columns = list(rows[0])
            duplicate = damage == 'duplicate-header'
            writer.writerow(columns + (['loco_gated_anchored_pct'] if duplicate else []))
            for index, row in enumerate(rows):
                suffix = ['12.345678'] if duplicate or damage == 'extra-column' else []
                fields = columns[:-1] if damage == 'short-row' and index == 0 else columns
                writer.writerow([row[key] for key in fields] + suffix)
        require((file.read_bytes() == blob) == (not damage), ('control bytes', damage))

    def call(rows, damage=''):
        write(rows, damage)
        output = StringIO()
        arguments = [str(script), '--pred', str(file)] + (['--selective'] if selective else [])
        with patch.object(sys, 'argv', arguments), redirect_stdout(output), redirect_stderr(StringIO()):
            try:
                status = reader.main()
            except SystemExit as error:
                status = error.code
            except (ValueError, KeyError, ArithmeticError):
                return None
        return output.getvalue() if status == 0 else None

    records = list(snapshot.csv('graph/eval/predictions.csv').values())
    positive = call(records)
    markers = ('136', '118', '647', '757') if selective else ('893', '208')
    require(positive and all(marker in positive for marker in markers), 'intact control')
    if hasattr(reader, 'verify_digest'):
        sidecar.unlink()
        require(call(records) is None, 'missing digest')
        sidecar.write_text('0' * 64 + '  predictions.csv\n')
        require(call(records) is None, 'incorrect digest')
        sidecar.write_text(sealed)
        print('correct digest; missing and incorrect digests rejected')
    accepted = []
    altered = []
    cases = bindings(records) if binding else faults(records, selective)
    for count, (label, damaged) in enumerate(cases, 1):
        result = call(damaged, label)
        if result is not None:
            accepted.append(label)
            if result != positive:
                altered.append(label)
    if binding and hasattr(reader, 'verify_digest'):
        frames = reader.FRAMES if selective else ('loco',)
        write(records, '')
        require(len(reader.load_validated(file, frames)[1]) == 893, 'loader control')
        for label in ('duplicate-header', 'extra-column', 'short-row'):
            write(records, label)
            try:
                reader.load_validated(file, frames)
            except reader.Invalid:
                continue
            accepted.append('loader:' + label)
        print('direct schema checks, accepted', [label for label in accepted if label.startswith('loader:')])
    require(call(records) == positive, 'restored control')
    print('intact/restored pass; accepted', len(accepted), '/', count, accepted)
    print('changed output', len(altered), altered)
    return int(bool(accepted))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--selective', action='store_true')
    parser.add_argument('--binding', action='store_true')
    args = parser.parse_args()
    source = Snapshot(args.revision)
    with load(source) as model:
        raise SystemExit(run(source, model, args.selective, args.binding))

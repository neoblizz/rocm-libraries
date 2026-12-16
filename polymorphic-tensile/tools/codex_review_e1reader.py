#!/usr/bin/env python3
"""Usage: codex_review_e1reader.py REV ARCHIVE. Challenge the E1 report on disposable copies."""

import argparse
import csv
from io import StringIO
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_e1raw import BASE, RECORD, Snapshot, require


CELL = 'pin10555-70b-q-512'
GATE = 'gate/gate_col_' + CELL + '_E1.txt'
TIMES = BASE + 'ab.csv'
KERNEL = BASE + 'ab.kernels.csv'
PROBES = BASE + 'args.csv'


def table(text, field, replacement, count=1):
    reader = csv.DictReader(StringIO(text))
    headers = reader.fieldnames
    entries = list(reader)
    target = [row for row in entries if row['cell'] == CELL and row['arm'] == 'E1']
    for row in target[:count]:
        row[field] = replacement
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=headers, lineterminator='\n')
    writer.writeheader()
    writer.writerows(entries)
    return output.getvalue()


def corruptions(texts):
    lines = texts[GATE].splitlines(keepends=True)
    require(len(lines) == 8, 'wrong gate fixture')
    for name, bad in {
        'one of three gate repeats': lines[:3] + lines[-1:],
        'two of three gate repeats': lines[:5] + lines[-1:],
        'missing NONFINITE': lines[:1] + lines[2:],
        'duplicate gate pair': lines[:3] + lines[1:],
        'wrong gate pin': [line.replace('10555 ', '10554 ') for line in lines],
        'wrong gate mode': [line.replace('uso=2', 'uso=0') for line in lines],
        'wrong gate N': [line.replace('N=512 ', 'N=513 ') for line in lines],
        'wrong gate width': [line.replace('of 512 ', 'of 128 ') for line in lines],
        'nonuniform first_diff': [line.replace('first_diff=-1', 'first_diff=256') for line in lines],
        'wrong gate name': [line.replace('name=Cijk', 'name=other') for line in lines],
        'gate failed suffix': [*lines, 'FAIL validation\n'],
        'NONFINITE positive': [lines[0], 'NONFINITE 10555 1\n', *lines[2:]],
        'malformed digest': [line.replace(' hash=', ' hash=xyz') for line in lines],
    }.items():
        yield name, {GATE: ''.join(bad)}
    for path, field, bad in [(KERNEL, 'uid', ''), (KERNEL, 'uid', '0uR2wNK8IT1a'),
                             (KERNEL, 'solution_index', '10475'), (KERNEL, 'slot_pos', '99'),
                             (KERNEL, 'kernel', 'other'), (PROBES, 'solution_index', '10475'),
                             (PROBES, 'StaggerU', '32'), (PROBES, 'internalArg0', '0x02200001'),
                             (TIMES, 'status', 'failed'), (TIMES, 'min_us', '0'), (TIMES, 'mean_us', 'nan')]:
        yield f'{path} {field}={bad}', {path: table(texts[path], field, bad)}
    for label, field, new in [('shape', 'N_out', '8193'), ('index', 'solution_index', '10475'),
                              ('dtype', 'd_type', 'bf16_r')]:
        changed = []
        lines = texts[TIMES].splitlines()
        position = lines[0].split(',').index(field)
        for line in lines:
            parts = line.split(',')
            if parts[0] == CELL:
                parts[position] = new
            changed.append(','.join(parts))
        yield 'all timing ' + label, {TIMES: '\n'.join(changed) + '\n'}
    for label, value in [('noncanonical rep', '007'), ('missing fourth rep', None)]:
        changed = {}
        for path in (KERNEL, TIMES):
            lines = texts[path].splitlines()
            keep = [lines[0]]
            field = lines[0].split(',').index('rep')
            for line in lines[1:]:
                parts = line.split(',')
                if parts[0] == CELL and parts[field] == '4':
                    if value is None:
                        continue
                    parts[field] = value
                keep.append(','.join(parts))
            changed[path] = '\n'.join(keep) + '\n'
        yield label, changed
    yield 'extra sidecar cell', {KERNEL: texts[KERNEL] + texts[KERNEL].splitlines()[1].replace('fp8-', 'extra-') + '\n'}


def challenge(folder, snapshot, archive):
    for name in ['uso_col_parity.py', 'staggeru_effective.py']:
        (folder / name).write_text(snapshot.text('tools/' + name))
    (folder / 'plan.json').write_text(snapshot.text(RECORD))
    shutil.copytree(archive / 'gate', folder / 'gate')
    paths = [GATE, TIMES, KERNEL, PROBES]
    inputs = {path: (archive / path).read_text() for path in paths}
    for path in paths:
        (folder / path).write_text(inputs[path])
    output = folder / 'report.csv'
    command = [sys.executable, '-I', '-B', 'uso_col_parity.py', 'report', '--ab', TIMES, '--kernels', KERNEL,
               '--args', PROBES, '--gate-dir', 'gate', '--record', 'plan.json', '--out', output.name]
    def run():
        output.unlink(missing_ok=True)
        proc = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=15)
        require(proc.returncode in (0, 1) and 'Traceback' not in proc.stderr, proc.stderr[:400])
        return proc.returncode == 0 or output.exists()
    require(run() and output.exists() and len(output.read_text().splitlines()) == 11, 'valid E1 archive refused')
    accepted = []
    probes = list(corruptions(inputs))
    for label, changes in probes:
        for path, text in changes.items():
            require(text != inputs[path], 'no-op: ' + label)
            (folder / path).write_text(text)
        if run():
            accepted.append(label)
        for path in changes:
            (folder / path).write_text(inputs[path])
    print(snapshot.rev[:11], 'positive passed;', len(accepted), '/', len(probes), 'damaged reports accepted')
    for label in accepted:
        print('accepted:', label)
    return int(bool(accepted))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        return challenge(Path(folder), Snapshot(args.rev), args.archive)


if __name__ == '__main__':
    raise SystemExit(main())

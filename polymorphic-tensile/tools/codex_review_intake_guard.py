#!/usr/bin/env python3
"""Usage: codex_review_intake_guard.py 99d7b4a2e30 — public CPU CLI of a trusted historical importer, isolated inputs."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_graphrows import ROOT, Snapshot
from codex_review_queue import require


IMPORTER = 'tools/codex_graph_evidence.py'
RESULT = 'graph/codex/measurements.csv'
P2 = 'data/feature_enable_p2_measured_gfx942.csv'
REMAP = 'data/codex_remap_r2_gfx1201.csv'
GATES = REMAP.replace('.csv', '_gates.json')
CHANGES = {
    'inc_valid': 'FAIL', 'edit_launched_ok': '0', 'edit_effective': 'DynamicWorkQueue',
    'solution': '185', 'edit_final': '1', 'arm': 'unknown', 'blocks': '5', 'n_edit': '11',
    'edit_kernel': '', 'edit_dpOnly': 'yes', 'edit_given': '0', 'inc_mincall_us': 'nan', 'floor_used': 'inf',
}


def fixture(snapshot, root, inputs=(IMPORTER, RESULT)):
    files = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', snapshot.rev, '--',
                                     'polymorphic-tensile/data', 'polymorphic-tensile/bench/gfx1201/results'],
                                    cwd=ROOT, text=True).splitlines()
    paths = [name.removeprefix('polymorphic-tensile/') for name in files if name.endswith(('.csv', '.json'))]
    for name in paths + [*inputs, 'bench/gfx1201/solution_summary_gfx1201.csv']:
        dest = root / name
        require(dest.resolve().is_relative_to(root), name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(subprocess.check_output(['git', 'show', f'{snapshot.rev}:polymorphic-tensile/{name}'], cwd=ROOT))


def encode(rows):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def faults(snapshot):
    for column, bad in CHANGES.items():
        rows = [row.copy() for row in snapshot.csv(P2).values()]
        target, = [row for row in rows if row['cell'] == '42' and row['arm'] == 'sk3']
        require(target[column] != bad, column)
        target[column] = bad
        yield 'p2:' + column, {P2: encode(rows)}
    for name in ['stale', 'uid', 'index', 'mismatches', 'truncated', 'nonfinite']:
        rows = [row.copy() for row in snapshot.csv(REMAP).values()]
        target = [row for row in rows if row['case'] == 'gate128' and row['stage'] == 'bench']
        gates = json.loads(snapshot.text(GATES))
        entry = gates['gate128']
        panel = entry['arms']['panel']
        if name in ('stale', 'uid'):
            panel['config']['uid'] = '0'
        elif name == 'index':
            panel['config']['solution'] = '999'
        elif name == 'mismatches':
            panel['mismatches']['col'][0] = 1
        elif name == 'truncated':
            rows = [row for row in rows if not (row in target and row['repeat'] == '30')]
        elif name == 'nonfinite':
            next(row for row in target if row['arm'] == 'panel')['us1'] = 'nan'
        if name not in ('stale', 'truncated', 'nonfinite'):
            digest = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:20]
            for row in rows:
                if row['case'] == 'gate128':
                    require(digest != row['gate'], name)
                    row['gate'] = digest
        patch = {GATES: json.dumps(gates).encode(), REMAP: encode(rows)}
        yield 'pitch:' + name, patch


def invoke(root, verify):
    run = subprocess.run([sys.executable, '-IB', IMPORTER, *(['--check'] if verify else [])], cwd=root,
                         capture_output=True, text=True, timeout=30)
    require(run.returncode in (0, 1), run.returncode)
    if run.returncode:
        require('ValueError:' in run.stderr or 'AssertionError:' in run.stderr, run.stderr[-250:])
    return run.returncode == 0


def check(snapshot, root):
    fixture(snapshot, root)
    original = {name: (root / name).read_bytes() for name in (P2, REMAP, GATES, RESULT)}
    require(invoke(root, True) and invoke(root, False) and (root / RESULT).read_bytes() == original[RESULT],
            'intact control failed')
    accepted, verified, count = [], [], 0
    for name, patch in faults(snapshot):
        count += 1
        for path, content in patch.items():
            (root / path).write_bytes(content)
        if invoke(root, True):
            verified.append(name)
        if invoke(root, False):
            with (root / RESULT).open(newline='') as stream:
                rows = list(csv.DictReader(stream, strict=True))
            target = ('p2-gfx942', '42') if name.startswith('p2:') else ('pitch-bench', 'gate128')
            hits = [row for row in rows if (row['study'], row['cell']) == target and row['scope'] == 'test']
            if hits:
                accepted.append(name)
        for path, content in original.items():
            (root / path).write_bytes(content)
    require(invoke(root, True), 'restored control failed')
    print(snapshot.rev[:11], 'intact/restored pass;', count, 'fixed negatives')
    print('eligible on regenerate:', len(accepted), *accepted)
    print('still verifies against original:', len(verified), *verified)
    return int(bool(verified or accepted))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    scratch = Path.home() / 'pt-data/codex-review-2'
    scratch.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=scratch) as folder:
        sys.exit(check(Snapshot(parser.parse_args().rev), Path(folder)))

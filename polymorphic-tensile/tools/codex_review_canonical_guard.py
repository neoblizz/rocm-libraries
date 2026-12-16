#!/usr/bin/env python3
"""Usage: codex_review_canonical_guard.py 33466f469a0 — trusted core ingestion CLI, scratch data, CPU only."""

import argparse
from collections import defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_graphrows import ROOT, Snapshot
from codex_review_intake_guard import GATES, encode, faults, fixture
from codex_review_library import unique
from codex_review_queue import require


IMPORTER = 'tools/graph_core_ingest.py'
LEDGER = 'graph/measurements.csv'
MANIFEST = 'graph/measurements.sources.json'
PLAN = 'data/codex_ws_plan.json'
P3 = 'data/feature_enable_p3_measured_gfx942.csv'
INPUTS = (IMPORTER, LEDGER, 'graph/kernels_gfx1201.csv', 'tools/graph_core.py', 'tools/feature_enable.py',
          'tools/streamk_corpus.py', 'tools/logic_param_stats.py', 'notes/codex-remap-r2.md')


def cases(snapshot):
    yield from faults(snapshot)
    for field, value in [('uid', ''), ('grid', 1), ('kernel', 'unrelated')]:
        plan = json.loads(snapshot.text(PLAN))
        require(plan['3']['arms']['S'][field] != value, field)
        plan['3']['arms']['S'][field] = value
        yield 'ws:' + field, {PLAN: json.dumps(plan).encode()}
    for field, value in [('edit_uid', ''), ('edit_valid', 'FAIL'), ('edit_final', '1'), ('n_edit', '11'),
                         ('edit_effective', 'DynamicWorkQueue'), ('solution', '9999'), ('floor_used', 'nan')]:
        rows = [row.copy() for row in snapshot.csv(P3).values()]
        item, = [row for row in rows if row['cell'] == '11' and row['arm'] == 'sk3']
        require(item[field] != value, field)
        item[field] = value
        yield 'p3:' + field, {P3: encode(rows)}


def invoke(root, environment, missing_gate=False):
    output = root / 'replay.csv'
    output.unlink(missing_ok=True)
    result = subprocess.run([sys.executable, '-IB', IMPORTER, '--out', str(output),
                             '--candidates', str(root / 'not-used.csv')], cwd=root, env=environment,
                            timeout=45, capture_output=True, text=True)
    require(result.returncode in (0, 1), result.returncode)
    if result.returncode:
        require(not output.exists(), 'failed importer left a new ledger')
        if missing_gate and 'FileNotFoundError:' in result.stderr and GATES in result.stderr:
            print('missing gate: I/O error, no ledger; not a structured rejection')
            return None
        expected = ('source bytes differ from', 'source manifest', 'manifest missing',
                    'measurements.sources.json is absent or empty')
        validation = ('ValueError:', 'AssertionError:', 'KeyError:', 'RuntimeError:')
        if 'Traceback' in result.stderr:
            require(any(term in result.stderr for term in validation), result.stderr[-280:])
            print('validation exception, no ledger; not a structured rejection', result.stderr.splitlines()[-1][:90])
        else:
            require(any(reason in result.stderr for reason in expected), result.stderr[-280:])
        return None
    return output


def targets(path):
    result = defaultdict(list)
    with path.open(newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        for row in reader:
            require(None not in row and None not in row.values(), reader.line_num)
            if row['shape'] == 'gfx942-cell42' and row['edit_id'].startswith('sk_'):
                result['p2'].append(row)
            elif row['shape'] == 'gfx942-ws-cell3' and row['edit_id'] == 'ws_SA':
                result['ws'].append(row)
            elif row['edit_id'] == 'remap_r2_panel' and row['solution'] == '10475':
                result['pitch'].append(row)
            elif row['edit_id'] == 'p3_sk3' and f'{P3}:' in row['source'] and row['shape'].endswith('cell11'):
                result['p3'].append(row)
    return result


def verify_manifest(snapshot, root):
    manifest = (root / MANIFEST).read_bytes()
    parsed = json.loads(manifest, object_pairs_hook=unique)
    require(parsed['schema'] == 'polymorphic-tensile/graph-v2-sources/1', 'manifest schema')
    entries = parsed['sources']
    require(entries and PLAN in entries and P3 in entries, 'manifest scope')
    for key, stated in entries.items():
        require(re.fullmatch(r'(?:[a-f0-9]{11,40}:polymorphic-tensile/)?[\w./-]+', key) and '..' not in key, key)
        blob = key if ':' in key else f'{snapshot.rev}:polymorphic-tensile/{key}'
        raw = subprocess.check_output(['git', 'show', blob], cwd=ROOT)
        require(stated == dict(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw)), key)
        if ':' not in key:
            require((root / key).read_bytes() == raw, key)
    print('bytes and sha256 verified', len(entries), 'including git objects', sum(':' in key for key in entries))
    return manifest


def binding(snapshot, root, environment, manifest):
    path = root / MANIFEST
    original = (root / PLAN).read_bytes()
    changed, = [patch[PLAN] for name, patch in cases(snapshot) if name == 'ws:uid']
    accepted = []
    for fault in ('absent', 'empty', 'digest', 'length'):
        data = json.loads(manifest, object_pairs_hook=unique)
        if fault == 'absent':
            path.unlink()
        else:
            if fault == 'empty':
                data['sources'] = {}
            elif fault == 'digest':
                data['sources'][PLAN]['sha256'] = '0' * 64
            else:
                data['sources'][PLAN]['bytes'] += 1
            path.write_text(json.dumps(data))
        if fault in ('absent', 'empty'):
            (root / PLAN).write_bytes(changed)
        result = invoke(root, environment)
        if result:
            accepted.append(fault)
            row, = targets(result)['ws']
            print('accepted', fault, 'ws_SA', row['mid'], row['valid'], repr(row['exclude']),
                  'replaced with original manifest', path.exists() and path.read_bytes() == manifest)
        (root / PLAN).write_bytes(original)
        path.write_bytes(manifest)
    print('binding negatives accepted', accepted)
    return accepted


def sidecar(snapshot, root, environment, manifest):
    gate = root / GATES
    contents = gate.read_bytes()
    print('bitwise gate pinned', GATES in json.loads(manifest)['sources'])
    altered = {case: patch[GATES] for case, patch in faults(snapshot)
               if case in ('pitch:uid', 'pitch:index', 'pitch:mismatches')}
    require(len(altered) == 3, 'sidecar controls')
    accepted = []
    for fault, data in {**altered, 'missing': None}.items():
        if data:
            gate.write_bytes(data)
        else:
            gate.unlink()
        result = invoke(root, environment, missing_gate=data is None)
        if result:
            row, = targets(result)['pitch']
            if row['valid'] == 'yes' and not row['exclude']:
                accepted.append(fault)
                print('gate-only', fault, 'valid', row['mid'], 'identical',
                      result.read_bytes() == (root / LEDGER).read_bytes())
        gate.write_bytes(contents)
    return accepted


def check(snapshot, root, pinned):
    fixture(snapshot, root, (*INPUTS, MANIFEST) if pinned else INPUTS)
    manifest = verify_manifest(snapshot, root) if pinned else None
    git_dir = subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True).strip()
    environment = dict(os.environ, GIT_DIR=git_dir, GIT_WORK_TREE=str(root), GIT_OPTIONAL_LOCKS='0')
    initial = invoke(root, environment)
    expected = (root / LEDGER).read_bytes()
    require(initial and initial.read_bytes() == expected, 'clean CLI does not reproduce ledger bytes')
    require(not pinned or (root / MANIFEST).read_bytes() == manifest, 'manifest drift')
    control = targets(initial)
    require({key: len(value) for key, value in control.items()} == dict(p2=1, ws=1, pitch=1, p3=1),
            {key: len(value) for key, value in control.items()})
    print('intact', len(expected.splitlines()) - 1,
          {name: (row['mid'], row['valid'], row['exclude'][:16]) for name, (row,) in control.items()}, flush=True)
    accepted, unchanged, held = [], [], []
    tested = 0
    for case, patch in cases(snapshot):
        tested += 1
        before = {name: (root / name).read_bytes() for name in patch}
        for name, data in patch.items():
            (root / name).write_bytes(data)
        produced = invoke(root, environment)
        if produced:
            for row in targets(produced)[case.split(':')[0]]:
                if row['valid'] == 'yes':
                    (held if row['exclude'] else accepted).append(case)
            if produced.read_bytes() == expected:
                unchanged.append(case)
        for name, data in before.items():
            (root / name).write_bytes(data)
    require(not pinned or (root / MANIFEST).read_bytes() == manifest, 'manifest changed after controls')
    weaknesses = binding(snapshot, root, environment, manifest) if pinned else []
    if pinned:
        weaknesses.extend(sidecar(snapshot, root, environment, manifest))
    final = invoke(root, environment)
    require(final and final.read_bytes() == expected, 'restored control failed')
    require(not pinned or (root / MANIFEST).read_bytes() == manifest, 'restored manifest failed')
    print(snapshot.rev[:11], 'restored;', tested, 'fixed negatives')
    print('valid, not excluded', len(accepted), *accepted)
    print('valid but excluded', len(held), *held)
    print('same bytes', len(unchanged), *unchanged)
    return int(bool(weaknesses or accepted or any(name.startswith('p3:') for name in held)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    parser.add_argument('--manifest', action='store_true', help='require and probe the committed source manifest')
    args = parser.parse_args()
    scratch = Path.home() / 'pt-data/codex-review-2'
    scratch.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=scratch) as folder:
        sys.exit(check(Snapshot(args.rev), Path(folder), args.manifest))

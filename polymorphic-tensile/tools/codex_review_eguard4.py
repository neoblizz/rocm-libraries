#!/usr/bin/env python3
"""Usage: codex_review_eguard4.py MAG_REV [--diagnose] — positive and single-fault E score/freeze copies."""

import argparse
from contextlib import contextmanager
import csv
from hashlib import sha256
from io import StringIO
import json
import subprocess
import sys

from codex_review_efreeze4 import CORE, LEDGER, LOCK, MODEL, PRICES, RECEIPT, SPLIT, STREAM, provenance
from codex_review_fill_guard4 import snapshot
from codex_review_holdout4 import SOURCES
from codex_review_pub4 import published
from codex_review_queue import require


LEGACY = 'graph/eval/predictions.csv'
SECOND = 'graph/eval/graph-mag-predictions.csv'
SK = 'graph/eval/graph-mag-sk-predictions.csv'
MODULES = ('graph_core', 'graph_core_ingest', 'graph_core_eval', 'graph_mag_eval', 'graph_mag_id', 'graph_mag_split',
           'graph_mag2_split', 'graph_mag2_p3', 'graph_mag2_id', 'graph_mag2_fill', 'streamk_corpus',
           'feature_enable', 'logic_param_stats')
FILES = (*SOURCES, SPLIT, PRICES, RECEIPT, STREAM, SK, LEGACY, MODEL, 'graph/edits/graph-mag-heldout-frozen.json',
         *(path + '.sha256' for path in (PRICES, LEGACY, SECOND, STREAM)))


def replace(raw, field, value, mid=None):
    lines = raw.splitlines(keepends=True)
    header = next(csv.reader([lines[0].decode()]))
    index = next(pos for pos, line in enumerate(lines[1:], 1) if mid is None or line.startswith(mid.encode() + b','))
    entry = next(csv.DictReader([lines[0].decode(), lines[index].decode()], strict=True))
    require(entry[field] != value, 'inert fault ' + field)
    stream = StringIO()
    csv.DictWriter(stream, fieldnames=header, lineterminator='\n').writerow(entry | {field: value})
    lines[index] = stream.getvalue().encode()
    return b''.join(lines)


def changes(root):
    raw = {path: (root / path).read_bytes() for path in FILES}
    mid = raw[PRICES].splitlines()[1].split(b',')[0].decode()
    for field, value in [('base_us', '-2'), ('meas_pct', 'nan'), ('noise_pct', '-1'), ('valid', 'no'),
                         ('source', 'wrong'), ('solution', '999999')]:
        yield 'score', 'data', 'measurement-' + field, {LEDGER: replace(raw[LEDGER], field, value, mid)}
    for name, path in [('E', SPLIT), ('p1', LEGACY), ('p2', SECOND), ('legacy-sk', SK), ('p3', PRICES)]:
        yield 'score', 'data', 'duplicate-' + name, {path: raw[path] + raw[path].splitlines(keepends=True)[1]}
    for field, value in [('p3_structure_pct', 'nan'), ('p3_gated_abstain', '3'), ('solution', '999999')]:
        edited = replace(raw[PRICES], field, value)
        yield 'score', 'data', 'forged-' + field, {PRICES: edited,
                                                   PRICES + '.sha256': sha256(edited).hexdigest().encode() + b'\n'}
    yield 'score', 'data', 'digest', {PRICES + '.sha256': b'wrong\n'}
    yield 'score', 'metadata', 'filename', {PRICES + '.sha256': (LOCK + '  other.csv\n').encode()}
    yield 'score', 'metadata', 'receipt', {RECEIPT: b'{}\n'}
    yield 'freeze', 'data', 'split', {SPLIT: raw[SPLIT].splitlines(keepends=True)[0]}
    yield 'freeze', 'data', 'measurement', {LEDGER: replace(raw[LEDGER], 'meas_pct', '55', mid)}
    yield 'freeze', 'data', 'SK', {STREAM: replace(raw[STREAM], 'p3_anchored_pct', '40')}
    yield 'freeze', 'data', 'SK-digest', {STREAM + '.sha256': b'wrong\n'}
    model = json.loads(raw[MODEL])
    model['p3_constants']['kappa_camp'] = 0.
    yield 'freeze', 'data', 'constants', {MODEL: json.dumps(model).encode()}
    core = (root / CORE).read_bytes()
    old = b'k["kappa_camp"] * sg * hg'
    require(core.count(old) == 1, 'camp implementation drift')
    yield 'freeze', 'generator', 'core-drift', {CORE: core.replace(old, b'0.0 * sg * hg')}


@contextmanager
def damaged(root, edits):
    originals = {root / path: (root / path).read_bytes() for path in edits}
    try:
        for path, payload in edits.items():
            require(payload != originals[root / path], 'same input')
            (root / path).write_bytes(payload)
        yield
    finally:
        for path, payload in originals.items():
            path.write_bytes(payload)


def execute(root, env, command, positive=False):
    output = root / ('test.csv' if command == 'freeze' else 'test.json')
    for path in (output, output.with_suffix('.csv.sha256'), output.with_suffix('.json')):
        path.unlink(missing_ok=True)
    args = [sys.executable, 'tools/graph_mag2_p3.py', command, '--out', str(output)]
    if command == 'score':
        args.extend(['--boot', '2'])
    proc = subprocess.run(args, env=env, cwd=root, capture_output=True, timeout=40)
    if proc.returncode:
        require(not output.exists(), 'partial output on refusal')
        if positive:
            print('control failed', command, proc.stderr.splitlines()[-1][:150])
        return None
    data = output.read_bytes()
    if command == 'score':
        require(json.loads(data)['E']['p3_anchored']['rows'] == 305, 'partial score')
    else:
        require(len(data.splitlines()) == 306, 'partial freeze')
    return sha256(data).hexdigest()


def check(target, diagnose):
    provenance(target)
    with snapshot(target, FILES, MODULES) as (root, env):
        controls = {name: execute(root, env, name, True) for name in ('score', 'freeze')}
        require(controls['score'] and controls['freeze'] == LOCK, 'control failed')
        print('positive controls OK; repeated freeze exact')
        rejected, accepted = [], []
        for command, category, label, edits in changes(root):
            with damaged(root, edits):
                value = execute(root, env, command)
                if value is None:
                    rejected.append((command, category, label))
                else:
                    accepted.append((command, category, label, 'same' if value == controls[command] else 'changed'))
        for name, value in controls.items():
            require(execute(root, env, name, True) == value, 'control drift')
        print('refused', len(rejected), 'accepted', len(accepted), accepted)
        require(not any(item[1] == 'data' for item in accepted), 'scored altered evidence')
        require(diagnose or not accepted, 'incomplete provenance gate')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('--diagnose', action='store_true', help='permit metadata or generator drift, never altered data')
    options = parser.parse_args()
    check(published('graph-mag-2', options.graph), options.diagnose)

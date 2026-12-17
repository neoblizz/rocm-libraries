#!/usr/bin/env python3
"""Usage: codex_review_vizfaults.py TRUSTED_VIEWER_REV [--strict] — temporary preflight and document controls."""

import argparse
from contextlib import contextmanager
import csv
from importlib import import_module
from io import StringIO
import json
import sys
from unittest.mock import patch

from codex_review_graphrows import Snapshot
from codex_review_offline3 import inspect
from codex_review_queue import require
from codex_review_viz3 import END, MODULES, START, VIEWER, generate, workspace


RETRO = 'edits/graph-core-retro-su-removal.json'
PATTERN = 'patterns/graph-core-uso1-split.json'
P3 = 'eval/p3_heldout.json'
FOLDS = 'eval/folds.json'


@contextmanager
def viewer(root):
    names = (*MODULES, 'generate', 'replay', 'p3_record')
    originals = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    path = sys.path.copy()
    sys.path.insert(0, str(root / VIEWER))
    try:
        yield import_module('generate')
    finally:
        sys.path[:] = path
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(originals)


@contextmanager
def replace(path, content):
    original = path.read_bytes()
    require(content != original, 'unchanged fault')
    try:
        path.write_bytes(content)
        yield
    finally:
        path.write_bytes(original)


def faults(folder):
    def change(path, label, modify):
        data = json.loads((folder / path).read_bytes())
        initial = json.dumps(data)
        modify(data)
        changed = json.dumps(data)
        require(changed != initial, label)
        return path, label, changed.encode()

    for name in ('graph-v2.json', 'param-graph.json', 'constants-v2.json', PATTERN, RETRO, P3,
                 'edits/codex-graph-recovery.json', 'edits/graph-core-p3-frozen.json'):
        yield change(name, 'schema:' + name, lambda data: data.update(schema='unsupported-version'))
    yield change('edits/codex-graph-recovery.json', 'codex-version', lambda data: data.update(schema_version='invalid'))
    yield change('graph-v2.json', 'duplicate-node', lambda data: data['nodes'].append(data['nodes'][0]))
    yield change('graph-v2.json', 'duplicate-edge', lambda data: data['edges'].append(data['edges'][0]))
    yield change('graph-v2.json', 'dangling-edge', lambda data: data['edges'][0].update(target='missing-node'))
    yield change(RETRO, 'missing-prediction', lambda data: data['edits'][0]['predictions'].pop())
    yield change(RETRO, 'duplicate-edit', lambda data: data['edits'].append(data['edits'][0]))
    for field, value in [('mid', 'missing-mid'), ('meas_pct', 42.125), ('pred_anchored_pct', 999.125),
                         ('pred_structure_pct', None)]:
        yield change(RETRO, 'retro:' + field, lambda data: data['edits'][0]['predictions'][0].update({field: value}))
    yield change(FOLDS, 'duplicate-fold', lambda data: data.append(data[0]))
    yield change(FOLDS, 'fold-metric', lambda data: next(entry for entry in data if entry['fold'] == 'LOCO:su_removal')
                 ['arms']['anchored']['model'].update(med_abs_log=13.))
    yield change(P3, 'p3-frozen-price', lambda data: data['rows'][0].update(pred_anchored_pct=7.125))
    yield change(P3, 'p3-validation', lambda data: data['rows'][0].update(valid=not data['rows'][0]['valid']))
    yield change(P3, 'p3-grid', lambda data: data['rows'][0].update(launched_grid=-1, intent_miss=True))
    for key, value in [('compensation_mid', 'missing-mid'), ('recovery_vs_trigger_pct', -95.), ('floor_pct', 91.)]:
        yield change(PATTERN, 'support:' + key, lambda data: data['measured_recovery'][0]['pairs'][0].update({key: value}))
    for field, value in [('solution', '999999'), ('base_us', '999999.125'), ('noise_pct', '98.25'), ('mid', '')]:
        rows = list(csv.DictReader(StringIO((folder / 'measurements.csv').read_text())))
        target = next(row for row in rows if row['mid'] == 'mf202b41990')
        require(target[field] != value, field)
        target[field] = value
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
        yield 'measurements.csv', 'ledger:' + field, stream.getvalue().encode()


def preflight(peer, folder):
    class ReachedExport(Exception):
        pass

    with patch.object(peer, 'export_cases', side_effect=ReachedExport):
        try:
            peer.build_payload(folder)
        except ReachedExport:
            return True
        except (ValueError, KeyError, TypeError, OSError):
            return False
    raise RuntimeError('unexpected generator control flow')


def envelope(peer):
    suffix = '/' * 2 + 'invalid'
    for value in ('https:' + suffix, suffix, 'file:' + suffix):
        try:
            peer.render({'text': value})
        except ValueError:
            continue
        raise RuntimeError('literal external address admitted')
    marker = END + '<script>throw new Error()</script>'
    html = peer.render({'text': marker})
    require(html.count(END) == 2 and marker not in html and not inspect(html).issues and
            json.loads(html.split(START)[1].split(END)[0]) == {'text': marker}, 'markup escape')
    print('literal external refusals 3/3, embedded closing tag safely round-tripped')


def audit(snapshot):
    with workspace(snapshot) as root, viewer(root) as peer:
        folder = root / 'graph'
        envelope(peer)
        require(preflight(peer, folder), 'initial positive control')
        admitted, total = [], 0
        for name, label, data in faults(folder):
            total += 1
            with replace(folder / name, data):
                if preflight(peer, folder):
                    admitted.append(label)
                    if label == 'retro:pred_anchored_pct':
                        document = generate(root).decode()
                        report = json.loads(document.split(START)[1].split(END)[0])['held']['mf202b41990']
                        print('R62 full generator anchored pct / error pp', report['anchored'], report['anchored_error_pp'])
        require(preflight(peer, folder), 'final positive control')
        print('reached live export', len(admitted), '/', total, ', '.join(admitted))
        return admitted


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('viewer')
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args()
    missed = audit(Snapshot(args.viewer))
    require(not args.strict or not missed, 'viewer substitutions admitted')

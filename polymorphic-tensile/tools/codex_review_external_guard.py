#!/usr/bin/env python3
"""Usage: codex_review_external_guard.py TRUSTED_SCORE_REV [--peer]. Isolated P3 score inputs, CPU only."""

import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import csv
from importlib import import_module
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from codex_review_corefolds import load
from codex_review_external import BASE, FROZEN, PEER, SCORES
from codex_review_graphrows import Snapshot
from codex_review_queue import require


MEASURED = 'data/feature_enable_p3_measured_gfx{}.csv'
CHANGES = [
    ('missing-uid', 'edit_uid', ''), ('wrong-uid', 'edit_uid', 'AAAAAAAAAAAA'),
    ('other-index', 'solution', '999'), ('wrong-k', 'K', '64'), ('wrong-grid', 'edit_final', '1'),
    ('wrong-path', 'edit_effective', 'DynamicWorkQueue'), ('not-run', 'edit_launched_ok', '0'),
    ('bad-binding', 'identity_binding', 'failed'), ('one-block', 'blocks', '1'), ('missing-call', 'n_edit', '11'),
    ('no-list', 'block_deltas', ''), ('failed-validation', 'edit_valid', 'fail'),
    ('negative-clock', 'edit_mean_us', '-1.0'), ('ratio', 'meas_delta_mean', '.999'),
    ('negative-floor', 'floor_used', '-1'), ('nonfinite-floor', 'floor_used', 'nan'),
    ('drop-row', None, None), ('duplicate-row', None, None), ('bad-plan-link', None, None),
    ('failed-Q-in-S/Q', None, None), ('missing-Q-in-S/Q', None, None)]


def damaged(case, source, plan):
    name, field, value = case
    rows, experiment = deepcopy(source), deepcopy(plan)
    slot, = [row for row in rows if row['cell'] == '11' and row['arm'] == 'sk3']
    queue, = [row for row in rows if row['cell'] == '11' and row['arm'] == 'sk4']
    if field:
        require(slot[field] != value, case)
        slot[field] = value
    elif name == 'drop-row':
        rows.remove(slot)
    elif name == 'duplicate-row':
        rows.append(dict(slot, meas_delta_mean='.999'))
    elif name == 'bad-plan-link':
        prediction, = [entry for entry in experiment['predictions']
                       if (entry['arch'], entry['cell'], entry['arm']) == ('gfx942', '11', 'sk3')]
        prediction['source'] = 'missing.csv:42'
    elif name == 'failed-Q-in-S/Q':
        queue['edit_valid'] = 'fail'
    elif name == 'missing-Q-in-S/Q':
        rows.remove(queue)
    else:
        require(name == 'control', case)
    return rows, experiment


def challenge(snapshot, folder, module):
    source = list(snapshot.csv(MEASURED.format(942)).values())
    frozen = json.loads(snapshot.text(FROZEN))
    expected = json.loads(snapshot.text(SCORES))
    args = SimpleNamespace(frozen=str(folder / FROZEN), out=str(folder / SCORES))
    accepted, disclosed = [], []
    trusted = hasattr(module, 'verify_trusted')
    original = raw(snapshot, MEASURED.format(942))
    terminator = '\r\n' if b'\r\n' in original else '\n'

    def encode(rows):
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(source[0]), lineterminator=terminator)
        writer.writeheader()
        writer.writerows(rows)
        return buffer.getvalue().encode()

    require(encode(source) == original, 'lossy CSV round trip')
    control = ('control', None, None)
    for case in [control, *CHANGES, control]:
        name = case[0]
        rows, plan = damaged(case, source, frozen)
        (folder / MEASURED.format(942)).write_bytes(encode(rows))
        Path(args.frozen).write_bytes(raw(snapshot, FROZEN) if plan == frozen else json.dumps(plan).encode())
        Path(args.out).unlink(missing_ok=True)
        try:
            with redirect_stdout(io.StringIO()) as log:
                status = module.cmd_score_p3(args)
        except (ValueError, AssertionError, RuntimeError, SystemExit) as exc:
            require(not trusted and name != 'control' and not Path(args.out).exists(), ('unexpected exception', name, exc))
            print(name, 'rejected', type(exc).__name__)
            continue
        if status:
            require(name != 'control' and not Path(args.out).exists(), ('failure or stale score', log.getvalue()[:240]))
            if trusted:
                altered = FROZEN if name == 'bad-plan-link' else MEASURED.format(942)
                require(status == 1 and 'UNTRUSTED ' + altered in log.getvalue() and
                        'nothing scored' in log.getvalue(), (name, log.getvalue()[:240]))
            continue
        result = json.loads(Path(args.out).read_text())
        if name == 'control':
            require(result['rows'] == expected['rows'] and result['by'] == expected['by'], 'control mismatch')
            require(result.get('input_sha256') == expected.get('input_sha256'), 'control digests')
            print('intact', len(result['rows']), 'records and published groups match')
            continue
        target = 'S/Q' if name.endswith('in-S/Q') else 'sk3'
        chosen = [item for item in result['rows'] if (item['arch'], item['cell'], item['arm']) ==
                  ('gfx942', '11', target)]
        if not chosen and name == 'drop-row' and 'gfx942:11:sk3' in result.get('absent', []):
            disclosed.append(name)
        elif not chosen and name == 'drop-row' and not result.get('rejected'):
            accepted.append(name)
            print(name, 'silent reduction to', result['by'][target]['n'])
        elif any(item['valid'] and item.get('intent_miss') for item in chosen):
            disclosed.append(name)
        elif any(item['valid'] for item in chosen):
            accepted.append(name)
            print(name, 'retained valid', target)
        else:
            print(name, 'not retained valid')
    print('disclosed absences or intent misses, CLI still succeeded', disclosed)
    print('silent or scored as matched', len(accepted), '/', len(CHANGES), accepted)
    return int(bool(accepted or disclosed))


def raw(snapshot, path):
    return subprocess.check_output(['git', 'show', f'{snapshot.rev}:polymorphic-tensile/{path}'])


def detached(snapshot, folder, module):
    manifest = 'graph/measurements.sources.json'
    (folder / manifest).write_bytes(raw(snapshot, manifest))
    common = subprocess.check_output(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], text=True)
    objects = Path(common.strip()) / 'objects'
    require(objects.is_dir() and folder.name == 'polymorphic-tensile', 'scratch repository')
    with patch.dict(os.environ, GIT_ALTERNATE_OBJECT_DIRECTORIES=str(objects), GIT_OPTIONAL_LOCKS='0'):
        subprocess.run(['git', 'init', '-q', '--template=', str(folder.parent)], check=True)
        subprocess.run(['git', '-C', str(folder.parent), 'update-ref', '--no-deref', 'HEAD', snapshot.rev], check=True)
        require(module.git('rev-parse', 'HEAD').strip() == snapshot.rev, 'tested ancestry')
        return challenge(snapshot, folder, module)


def frozen_log(snapshot, folder, *args):
    prefix = ('log', '-1', '--format=%h')
    require(args == (*prefix, '--', str(folder / FROZEN)), args)
    return subprocess.check_output(['git', *prefix, snapshot.rev, '--', 'polymorphic-tensile/' + FROZEN], text=True)


def independent(snapshot, folder):
    trusted = [Snapshot(rev) for rev in ('7161a530afa', '11692bb7c61', '5e91e25c6a3')]
    modules = {}
    for tag in ('audit', 'cap', 'model', 'schema', 'evidence', 'p3', 'external', 'external_score'):
        name = 'codex_graph_' + tag + '.py'
        modules[name] = raw(snapshot, 'tools/' + name)
    require(any(all(content == raw(version, 'tools/' + name) for name, content in modules.items())
                for version in trusted), 'review new module set before import')
    for name, content in modules.items():
        (folder / name).write_bytes(content)
    sys.path.insert(0, str(folder))
    module = import_module('codex_graph_external_score')
    registry = import_module('codex_graph_audit')
    require(module.BASE == BASE and module.FREEZE == Snapshot(PEER).rev, 'wrong public guard commit')
    project = Path(__file__).resolve().parents[1]
    source = list(Snapshot(BASE).csv(MEASURED.format(942)).values())
    original = (project / MEASURED.format(942)).read_bytes()
    forecast = folder / 'prices.csv'
    forecast.write_text(snapshot.text(module.PLAN))
    caps = json.loads(snapshot.text('graph/edits/codex-graph-cap.json'))['cells']
    failures, diagnostic = [], []
    with patch.object(module, 'ROOT', project), patch.object(registry, 'ROOT', project), \
            patch.object(module, 'FORECAST', forecast), patch.object(module, 'replay', return_value=caps):
        module.validate_snapshot(MEASURED.format(942), original)
        positive = list(module.score_rows())
        require(len(positive) == 179 and sum(row['primary'] for row in positive) == 105, 'positive')
        print('intact peer control', len(positive), 'including', sum(row['panel'] == 'p3' for row in positive), 'P3')
        for case in CHANGES:
            name, field, value = case
            if name == 'bad-plan-link':
                forecast.write_text(snapshot.text(module.PLAN).replace('frozen_gfx942.csv:2,', 'missing.csv:2,', 1))
                try:
                    list(module.score_rows())
                    failures.append(name)
                except ValueError:
                    pass
                finally:
                    forecast.write_text(snapshot.text(module.PLAN))
                continue
            if field == 'floor_used':
                case = name, 'guard_floor', value
            rows, _ = damaged(case, source, {})
            buffer = io.StringIO()
            writer = csv.DictWriter(buffer, fieldnames=list(source[0]), lineterminator='\r\n' if b'\r\n' in original else '\n')
            writer.writeheader()
            writer.writerows(rows)
            altered = buffer.getvalue().encode()
            require(altered != original, name)
            try:
                module.validate_snapshot(MEASURED.format(942), altered)
                failures.append(name)
            except ValueError:
                pass
            def decoded(revision, path):
                return dict(enumerate(rows, 2)) if path == MEASURED.format(942) else registry.records(revision, path)
            with patch.object(module, 'records', side_effect=decoded):
                try:
                    output = list(module.score_rows())
                except (ValueError, KeyError):
                    continue
                target = 'steal_increment' if name.endswith('in-S/Q') else 'sk3'
                if any((row['arch'], row['cell'], row['option'], row['scope']) == ('gfx942', '11', target, 'matched')
                       for row in output):
                    diagnostic.append(name)
        module.validate_snapshot(MEASURED.format(942), original)
        require(list(module.score_rows()) == positive, 'peer control after restoration')
    print('restored peer control matches')
    print('mutated public inputs accepted', len(failures), '/', len(CHANGES), failures)
    print('post-resolution in-memory diagnostic only:', diagnostic)
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--peer', action='store_true')
    args = parser.parse_args()
    snapshot = Snapshot(args.revision)
    if args.peer:
        with TemporaryDirectory() as scratch:
            return independent(snapshot, Path(scratch))
    with TemporaryDirectory() as scratch, load(snapshot) as model:
        folder = Path(scratch) / 'polymorphic-tensile'
        model.PT = str(folder)
        model.GRAPH_DIR = str(folder / 'graph')
        for path in (SCORES, FROZEN, MEASURED.format(950), *(MEASURED.format(arch).replace('measured', 'frozen')
                                                          for arch in (942, 950))):
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_bytes(raw(snapshot, path))
        for tag in ('graph_core_ingest', 'graph_core_freeze'):
            (folder / (tag + '.py')).write_text(snapshot.text('tools/' + tag + '.py'))
        sys.path.insert(0, str(folder))
        module = import_module('graph_core_freeze')
        if hasattr(module, 'verify_trusted'):
            return detached(snapshot, folder, module)
        with patch.object(module, 'git', lambda *args: frozen_log(snapshot, folder, *args)):
            return challenge(snapshot, folder, module)


if __name__ == '__main__':
    raise SystemExit(main())

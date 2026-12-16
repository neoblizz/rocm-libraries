#!/usr/bin/env python3
"""Usage: codex_review_external_guard.py TRUSTED_SCORE_REV. Challenge score-p3 on isolated copies only."""

import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import csv
from importlib import import_module
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from codex_review_corefolds import load
from codex_review_external import FROZEN, SCORES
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
    accepted = []
    for case in [('control', None, None), *CHANGES]:
        name = case[0]
        rows, plan = damaged(case, source, frozen)
        with (folder / MEASURED.format(942)).open('w', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(source[0]))
            writer.writeheader()
            writer.writerows(rows)
        Path(args.frozen).write_text(json.dumps(plan))
        Path(args.out).unlink(missing_ok=True)
        try:
            with redirect_stdout(io.StringIO()):
                status = module.cmd_score_p3(args)
        except (ValueError, AssertionError, RuntimeError, SystemExit) as exc:
            require(name != 'control', ('control rejected', exc))
            print(name, 'rejected', type(exc).__name__)
            continue
        if status:
            require(name != 'control', 'baseline failure')
            continue
        result = json.loads(Path(args.out).read_text())
        if name == 'control':
            require(result['rows'] == expected['rows'] and result['by'] == expected['by'], 'control mismatch')
            print('intact', len(result['rows']), 'records and published groups match')
            continue
        target = 'S/Q' if name.endswith('in-S/Q') else 'sk3'
        chosen = [item for item in result['rows'] if (item['arch'], item['cell'], item['arm']) ==
                  ('gfx942', '11', target)]
        if not chosen and name == 'drop-row' and not result.get('rejected'):
            accepted.append(name)
            print(name, 'silent reduction to', result['by'][target]['n'])
        elif any(item['valid'] for item in chosen):
            accepted.append(name)
            print(name, 'retained valid', target, result['by'][target]['n'])
        else:
            print(name, 'not retained valid')
    print('silent or scored', len(accepted), '/', len(CHANGES), accepted)
    return int(bool(accepted))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    snapshot = Snapshot(parser.parse_args().revision)
    with TemporaryDirectory() as scratch, load(snapshot) as model:
        folder = Path(scratch)
        model.PT = str(folder)
        for path in (SCORES, FROZEN, MEASURED.format(950)):
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_text(snapshot.text(path))
        for tag in ('graph_core_ingest', 'graph_core_freeze'):
            (folder / (tag + '.py')).write_text(snapshot.text('tools/' + tag + '.py'))
        sys.path.insert(0, str(folder))
        return challenge(snapshot, folder, import_module('graph_core_freeze'))


if __name__ == '__main__':
    raise SystemExit(main())

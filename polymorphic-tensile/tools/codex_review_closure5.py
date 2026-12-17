#!/usr/bin/env python3
"""Usage: codex_review_closure5.py STEERING_REV [--witness | --projection-witness] — CPU only."""

import argparse
from collections import Counter
import csv
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_corefolds import cell_of, load
from codex_review_frame5 import structure
from codex_review_freeze5 import BASE, FRAME
from codex_review_graphrows import Snapshot
from codex_review_pub4 import published
from codex_review_queue import require


LEDGER = 'graph/measurements.csv'
TOOL = 'tools/graph_reuse/closure_fields.py'
OUTCOMES = {'meas_pct', 'meas_min_pct', 'noise_pct', 'base_us'}
INITIAL = 'd10234493ee'


def reference(base, frame, rows):
    keys = [item['mid'] for item in frame]
    index = {row['mid']: row for row in rows}
    require(len(index) == len(rows) and len(keys) == len(set(keys)) == 305, 'registration')
    result = Counter()
    with load(base) as core:
        for key in keys:
            row = index[key]
            cell = cell_of(structure(row), False)
            before, _, gates = core.apply_edit(cell, core.parse_edit(row['base_edit']))
            after, _, refused = core.apply_edit(before, core.parse_edit(row['edit']))
            require(not gates and not refused, key)
            fields = (before.keys() | after.keys()) - {'_req', 'features', 'note'}
            diff = tuple(sorted(field for field in fields if before.get(field) != after.get(field)))
            if row['arch'] == 'gfx1201' and row['case'] != 'kernel_substitution':
                require(set(diff) <= {'SU', 'shift', 'mapping', 'uso', 'kring'}, 'new stock coordinate')
            result[row['case'], row['arch'], ','.join(diff) or '(none)'] += 1
    print('independent closures', sum(result.values()), 'unchanged', sum(
        count for (_, _, fields), count in result.items() if fields == '(none)'))
    return result


def render(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def challenge(snapshot, base, frame, rows, reference_counts, witness, projection_witness):
    files = ['graph_core', 'graph_core_ingest', 'graph_core_eval', 'feature_enable', 'streamk_corpus',
             'logic_param_stats']
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / TOOL).parent.mkdir(parents=True)
        (root / TOOL).write_text(snapshot.text(TOOL))
        for name in files:
            path = f'tools/{name}.py'
            require(base.text(path) == snapshot.text(path), 'dependency changed')
            (root / path).write_text(base.text(path))
        ledger, manifest = root / LEDGER, root / FRAME
        manifest.parent.mkdir(parents=True)

        def run(cases, measurements):
            render(ledger, measurements)
            render(manifest, cases)
            process = subprocess.run([sys.executable, '-IB', TOOL, '--set', manifest, '--measurements', ledger],
                                     capture_output=True, cwd=root, text=True, check=False)
            counts = Counter()
            for line in process.stdout.splitlines():
                parts = line.split('\t')
                if parts[0].isdigit() and len(parts) == 4:
                    counts[tuple(parts[1:])] += int(parts[0])
            return process.returncode, counts, (process.stdout + process.stderr)[-240:]

        code, counts, error = run(frame, rows)
        require(code == 0 and counts == reference_counts, ('positive control', error))
        empty = [dict(row, meas_pct='', meas_min_pct='', noise_pct='', base_us='') for row in rows]
        projected = [{key: value for key, value in row.items() if key not in OUTCOMES} for row in rows]
        empty_code, masked, _ = run(frame, empty)
        project_code, reduced, _ = run(frame, projected)
        first = next(row for row in rows if row['mid'] == frame[0]['mid'])
        accepted = []
        faults = [('duplicate manifest', [*frame, frame[0]], rows), ('duplicate ledger', frame, [*rows, first]),
                  ('missing ledger', frame, [row for row in rows if row != first]),
                  ('malformed edit', frame, [dict(row, edit='??') if row == first else row for row in rows])]
        for name, cases, measurements in faults:
            if run(cases, measurements)[0] == 0:
                accepted.append(name)
        print('blank/omitted outcome columns (exit, rows)', (empty_code, sum(masked.values())),
              (project_code, sum(reduced.values())), 'accepted faults', accepted)
        if witness:
            require(snapshot.rev.startswith(INITIAL) and empty_code == 0 and not masked and len(accepted) == 4,
                    'initial witness')
        else:
            require(not accepted and empty_code == project_code == 0 and reference_counts == masked == reduced,
                    'incomplete support, outcome dependence or invalid admission')
            bypass = []
            for field, value in [('MT0', '128.5'), ('MT0', 'bogus'), ('arch', 'noarch'), ('case', 'noise'),
                                 ('edit', '')]:
                altered = [dict(row, **{field: value}) if row == first else row for row in rows]
                require(altered != rows, 'inactive structural corruption')
                if run(frame, altered)[0] == 0:
                    bypass.append((field, value))
            print('claimed valid with corrupt structure', bypass)
            if projection_witness:
                require(snapshot.rev.startswith('f2a1f3d4c7c') and len(bypass) == 5, 'R96 witness')
            else:
                require(not bypass, 'malformed structural input accepted')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--witness', action='store_true')
    group.add_argument('--projection-witness', action='store_true')
    args = parser.parse_args()
    base = Snapshot(BASE)
    target = published('graph-reuse', args.revision)
    for path in (FRAME, LEDGER):
        require(base.text(path) == target.text(path), 'frame drift')
    frame, rows = (list(base.csv(path).values()) for path in (FRAME, LEDGER))
    challenge(target, base, frame, rows, reference(base, frame, rows), args.witness, args.projection_witness)


if __name__ == '__main__':
    main()

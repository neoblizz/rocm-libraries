#!/usr/bin/env python3
"""Usage: codex_review_fill_guard4.py MAG_REV [--diagnose] — M2 score faults in a detached scratch snapshot."""

import argparse
from contextlib import contextmanager
import csv
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_fill4 import CONSTANTS, FROZEN, PLAN, PROBE, stage
from codex_review_fill_trials4 import CELLS, MANIFEST, SCORE
from codex_review_holdout4 import SOURCES, SPLIT
from codex_review_pub4 import PREFIX, git, published
from codex_review_queue import require


@contextmanager
def snapshot(target, files, modules):
    """Private index and HEAD reading existing objects only. No branch, worktree registration or commit."""
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        objects = git('rev-parse', '--path-format=absolute', '--git-path', 'objects').decode().strip()
        env = dict(os.environ, GIT_ALTERNATE_OBJECT_DIRECTORIES=objects, PYTHONDONTWRITEBYTECODE='1',
                   OPENBLAS_NUM_THREADS='1', GIT_OPTIONAL_LOCKS='0')
        for command in (('init', '-q', '--template='), ('update-ref', '--no-deref', 'HEAD', target.rev),
                        ('read-tree', target.rev)):
            subprocess.run(['git', *command], cwd=folder, env=env, capture_output=True, check=True)
        root = folder / PREFIX
        for path in set(files) | {'tools/' + name + '.py' for name in modules}:
            file = root / path
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(git('show', target.rev + ':' + PREFIX + path))
        yield root, env


def faults(raw):
    lines = raw.splitlines(keepends=True)
    records = list(csv.DictReader(StringIO(raw), strict=True))
    index = next(pos for pos, entry in enumerate(records) if entry['retained'] == '1' and entry['arm'] == 's2')
    require(len(records) + 1 == len(lines) == 45, 'not the expected M2 frame')
    yield 'empty', lines[0]
    yield 'omit', ''.join(lines[:index+1] + lines[index+2:])
    yield 'duplicate', raw + lines[index+1]
    yield 'reorder', ''.join(lines[:1] + lines[1:][::-1])
    for field, value in [('M', '1'), ('G', '8'), ('arm', 's4'), ('retained', 'bad'), ('why', 'failed validation'),
                         ('reps_used', '0 1 3'), ('d_rep2', ''), ('t_rep0', '0'), ('t_base_us', '-1'),
                         ('delta_pct', 'NaN'), ('floor_pct', '-1'), ('prov', 'wrong')]:
        require(records[index][field] != value, 'no change')
        stream = StringIO()
        csv.DictWriter(stream, fieldnames=list(records[index]), lineterminator='\n').writerow(records[index] | {field: value})
        yield field, ''.join(lines[:index+1]) + stream.getvalue() + ''.join(lines[index+2:])


def check(target, diagnose):
    stage(target)
    modules = ('graph_core', 'graph_core_eval', 'graph_core_ingest', 'graph_mag_eval', 'graph_mag_split',
               'graph_mag2_split', 'graph_mag2_fill', 'graph_mag_id', 'graph_mag2_id')
    files = (*SOURCES, SPLIT, CONSTANTS, FROZEN, PLAN, PROBE, MANIFEST, CELLS, CELLS + '.json')
    with snapshot(target, files, modules) as (root, env):
        path = root / CELLS
        expected = target.text(CELLS)
        output = root / SCORE

        def run():
            output.unlink(missing_ok=True)
            process = subprocess.run([sys.executable, 'tools/graph_mag2_fill.py', 'score'], cwd=root, env=env,
                                     capture_output=True, timeout=30)
            if process.returncode:
                require(not output.exists(), 'failure still published score')
                return False
            require(output.is_file(), 'successful score missing output')
            json.loads(output.read_text())
            return True

        require(run(), 'undamaged ledger did not score in isolated checkout')
        accepted = []
        attempts = 0
        for label, contents in faults(expected):
            path.write_text(contents)
            attempts += 1
            if run():
                accepted.append(label)
        path.write_text(expected)
        require(run(), 'positive control drift')
        print('damaged M2 ledgers still scored', len(accepted), 'of', attempts, accepted)
        require(diagnose or not accepted, 'invalid ledgers scored')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--diagnose', action='store_true', help='report rather than fail on known admissions')
    options = parser.parse_args()
    check(published('graph-mag-2', options.revision), options.diagnose)

#!/usr/bin/env python3
"""Usage: codex_review_mag_guard.py TRUSTED_REV [--raw DIR] [--strict]

Run a reader, not a GPU driver. Change only copies of a terminal v2 timing/probe
frame. Report synthetic false accepts separately from the original control.
"""

import argparse
from contextlib import contextmanager, redirect_stdout
from importlib import import_module
from io import StringIO
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codex_review_graphrows import ROOT, Snapshot
from codex_review_mag import DESIGN, FREEZE, PROBES, by_id
from codex_review_queue import require


RAW = Path.home() / 'pt-data/graph-mag/raw2'
CELL = 'id-f16-8960x16x1536'
TOOLS = ('graph_core', 'graph_core_ingest', 'graph_core_eval', 'graph_mag_id')


@contextmanager
def reader(snapshot, modules, files):
    with TemporaryDirectory() as name:
        root = Path(name)
        for path in (*files, *(f'tools/{module}.py' for module in modules)):
            target = root / path
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(subprocess.check_output(
                ['git', 'show', f'{snapshot.rev}:polymorphic-tensile/{path}'], cwd=ROOT))
        saved = sys.path.copy()
        originals = {key: sys.modules.pop(key) for key in modules if key in sys.modules}
        sys.path.insert(0, str(root / 'tools'))
        try:
            yield import_module(modules[-1]), root
        finally:
            sys.path[:] = saved
            for key in modules:
                sys.modules.pop(key, None)
            sys.modules.update(originals)


def sub(original, match, replacement, count=1):
    result, hits = re.subn(match, replacement, original, flags=re.M)
    require(hits == count and result != original, ('mutation not exercised', match, hits))
    return result


def faults(time, probe):
    for name, match, replacement in (
        ('cal-zero', r'CAL iters=\d+', 'CAL iters=0'),
        ('cal-grammar', r'est_us=\S+', 'est_us=..'),
        ('cal-conflict', r'est_us=\S+', 'est_us=1.000'),
        ('nonfinite-error', r'VALID uso=1 maxerr_rel=\S+', 'VALID uso=1 maxerr_rel=nan'),
        ('impossible-error', r'VALID uso=1 maxerr_rel=\S+', 'VALID uso=1 maxerr_rel=9.000e+02'),
        ('failed', 'VALID uso=1 .*', 'VALID uso=1 maxerr_rel=1 pass=0'),
        ('wrong-index', 'PIN idx=10447', 'PIN idx=10448'),
        ('workspace', 'PIN idx=10447 ws=0', 'PIN idx=10447 ws=4096'),
        ('heuristic', r'on=10447 same=1', 'on=10447 same=0'),
        ('wrong-order', 'BLK 0 0 OFF', 'BLK 0 0 POL'),
        ('partial', r'^BLK 14 7 OFF .*\n', ''),
        ('exit', r'^EXIT 0$', 'EXIT 1'),
    ):
        yield name, sub(time, match, replacement), probe
    for name, match, replacement, count in (
        ('probe-false-pass', r'^VALID uso=1 .*', 'VALID uso=1 maxerr_rel=1 pass=10', 1),
        ('probe-duplicate-axis', r'^VALID uso=1', 'VALID uso=0', 1),
        ('probe-failed', r'^VALID uso=1 .*', 'VALID uso=1 launch_failed pass=0', 1),
        ('probe-contradiction', r'^SUPPORTED ', 'SUPPORTED off=1 on=1 pol=1 nul=1\nSUPPORTED ', 1),
        ('probe-spare-pin', r'^PIN ', 'PIN idx=1 ws=0 name=wrong\nPIN ', 1),
        ('probe-split-bytes', r'internalArgs: 01 ', 'internalArgs: 08 ', 4),
        ('probe-clamp-word', r'internalArgs: 01 00 00 00 \(1\)', 'internalArgs: 01 00 20 01 (18874369)', 2),
        ('probe-other-k', r'size_3: 00 06 00 00 \(1536\)', 'size_3: 00 08 00 00 (2048)', 4),
        ('probe-symbol', r'^Kernel Cijk_', 'Kernel wrong_', 4),
        ('probe-path', r'^PROBE_OFF$', 'Kernel wrong\nPROBE_OFF', 1),
        ('probe-missing-packets', r'^\[28\.\.31\] size_3: .*\n', '', 4),
        ('probe-grid', r'x g\(140, 1, 1\)', 'x g(1, 140, 1)', 4),
        ('probe-geometry', r'x g\(140, 1, 1\)', 'x g(141, 1, 1)', 4),
        ('probe-stride', r'strideA1: 00 06 00 00 \(1536\)', 'strideA1: 00 08 00 00 (2048)', 4),
        ('probe-wrong-validation', r'\A([\s\S]*?)StaggerU: 32,', r'\1StaggerU: 0,', 1),
        ('probe-stale', r' ts=\S+', ' ts=2000-01-01T00:00:00-08:00', 1),
        ('probe-exit', r'^EXIT 0$', 'EXIT 1', 1),
        ('probe-build', r'devlib=[0-9a-f]{16}', 'devlib=1000000000000000', 1),
    ):
        yield name, time, sub(probe, match, replacement, count)


def audit(snapshot, raw, strict):
    prefix = f'time_{CELL}_rep0'
    original, dump, stderr = [(raw / (prefix + suffix)).read_text() for suffix in ('.txt', '.probe.txt', '.txt.err')]
    require(all(text.endswith('DONE\nEXIT 0\n') for text in (original, dump)), 'not terminal')
    descriptor = by_id(snapshot.csv(DESIGN).values())[CELL]
    frozen = by_id(snapshot.csv(PROBES).values())[CELL]
    with reader(snapshot, TOOLS, (DESIGN, PROBES, FREEZE)) as (module, root):
        name = str(root / prefix)
        Path(name + '.txt.err').write_text(stderr)

        def parse(timing, probe):
            Path(name + '.txt').write_text(timing)
            Path(name + '.probe.txt').write_text(probe)
            return module.parse_time(name + '.txt', descriptor, 0, frozen)

        result = parse(original, dump)
        require(result['rounds'] == 15 and result['pin'] == 10447, 'bad positive control')
        cases = list(faults(original, dump))
        accepted = []
        for label, time, probe in cases:
            try:
                parse(time, probe)
            except module.Refused:
                continue
            accepted.append(label)
        require(parse(original, dump) == result, 'control drift')
        print('original ok; accepted', len(accepted), 'of', len(cases), ', '.join(accepted))
        require(not strict or not accepted, 'false accepts remain')


def amendments(snapshot, strict):
    amend = 'data/graph_mag_idset_amendments.csv'
    with reader(snapshot, ('graph_core', 'graph_mag_design'), (DESIGN, amend)) as (module, root):
        module.PT = str(ROOT / 'polymorphic-tensile')
        path = root / amend
        original = path.read_text()
        rows = original.splitlines(keepends=True)
        cases = {'original': original, 'missing': None, 'partial': ''.join(rows[:-1]),
                 'duplicate': original + rows[1], 'extra': original + f'{CELL},A1,now,exclude\n',
                 'wrong-id': original + 'other,A1,now,exclude\n', 'wrong-reason': original.replace('weight', 'noise')}
        files = module.pinned_csvs()
        print('baseline files', len(files), 'manifest', module.manifest_sha(files))
        require(len(files) == 185 and module.manifest_sha(files) == module.MANIFEST_SHA, 'history drift')
        with patch.object(module, 'pinned_csvs', return_value=files), patch.object(sys, 'argv', ['design', '--check']):
            for name, method in [('amendment reader', module.amendments), ('full design', module.main)]:
                accepted = []
                for label, payload in cases.items():
                    if payload is None:
                        path.unlink()
                    else:
                        path.write_text(payload)
                    try:
                        with redirect_stdout(StringIO()):
                            method()
                    except (SystemExit, module.NotDisjoint, ValueError):
                        require(label != 'original', 'positive control failed')
                        continue
                    accepted.append(label)
                print(name, 'accepted', accepted)
                require('original' in accepted and (not strict or len(accepted) == 1), name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--amendments', action='store_true')
    options = parser.parse_args()
    if options.amendments:
        amendments(Snapshot(options.revision), options.strict)
    else:
        audit(Snapshot(options.revision), options.raw, options.strict)

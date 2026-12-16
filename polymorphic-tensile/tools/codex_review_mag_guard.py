#!/usr/bin/env python3
"""Usage: codex_review_mag_guard.py TRUSTED_REV [--strict] [--amendments | --aggregates | --comparison PEER_REV]

Run a reader, not a GPU driver. Change only copies of a terminal v2 timing/probe
frame. Report synthetic false accepts separately from the original control.
"""

import argparse
from contextlib import contextmanager, redirect_stdout
import csv
from hashlib import sha256
from importlib import import_module
from io import StringIO
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codex_review_disjoint import HISTORY
from codex_review_graphrows import ROOT, Snapshot
from codex_review_mag import DESIGN, FREEZE, PROBES, by_id
from codex_review_queue import require


RAW = Path.home() / 'pt-data/graph-mag/raw2'
CELL = 'id-f16-8960x16x1536'
TOOLS = ('graph_core', 'graph_core_ingest', 'graph_core_eval', 'graph_mag_id')
MANIFEST = '53a310956a8a906631e5b21690451c69332dccb5de296f2944231bfc259c4d77'


def baseline_csvs(design):
    design.PT = str(ROOT / 'polymorphic-tensile')
    if design.BASE_REF == '6b6fb711d5e985ab14e7c54e0b82518558bfdc0a':
        design.BASE_REF = HISTORY
    files = design.pinned_csvs()
    require(len(files) == 185 and design.manifest_sha(files) == design.MANIFEST_SHA == MANIFEST, 'history drift')
    print('baseline', design.BASE_REF[:11], 'files', len(files), 'manifest', MANIFEST)
    return files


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
        path = root / amend
        original = path.read_text()
        rows = original.splitlines(keepends=True)
        cases = {'original': original, 'missing': None, 'partial': ''.join(rows[:-1]),
                 'duplicate': original + rows[1], 'extra': original + f'{CELL},A1,now,exclude\n',
                 'wrong-id': original + 'other,A1,now,exclude\n', 'wrong-reason': original.replace('weight', 'noise')}
        files = baseline_csvs(module)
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


def variants(text, cells):
    records = list(csv.DictReader(StringIO(text), strict=True))
    first = records[0]

    def serialize(rows):
        buffer = StringIO()
        writer = csv.DictWriter(buffer, first.keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        return buffer.getvalue()

    require(serialize(records) == text, 'positive control serialization')
    yield 'duplicate', serialize([*records, first])
    yield 'missing', serialize(records[1:])
    if cells:
        require(first['cell_id'] == CELL and first['retained'] == '1', 'unexpected first cell')
        bad = dict(M='8192', rho_band='compute', token_band='t128', dtype='bf16', pin='10613', retained='0',
                   prov='other', rounds0='14', floor_pct='0', nul0_pct='4', d1_pct='1', delta_pct='-5', host_ratio='1')
        lost = next(row for row in records if row['retained'] == '0' and row['delta_pct'])
        yield 'reinstate-null-failure', serialize([row | {'retained': '1'} if row == lost else row for row in records])
        yield 'omit-amendments', serialize([row for row in records if row['delta_pct']])
        yield 'nonfinite', serialize([first | {'delta_pct': 'nan'}, *records[1:]])
    else:
        other = next(row for row in records if row['kind'] == 'sk')
        bad = dict(problem=other['problem'], family=other['family'], kind=other['kind'], noise_is_floor='0',
                   id_anchored_pct='-5', id_gated_anchored_abstain='1', meas_pct='0', rho_band='compute')
    for field, value in bad.items():
        require(first[field] != value, ('ineffective mutation', field))
        yield field, serialize([first | {field: value}, *records[1:]])


def aggregates(snapshot, strict):
    cells = 'data/graph_mag_id_cells_gfx1201.csv'
    prices = 'graph/eval/graph-mag-predictions.csv'
    inputs = (DESIGN, PROBES, FREEZE, cells, 'data/graph_mag_idset_amendments.csv', 'graph/graph-mag-constants.json',
              'graph/measurements.csv', 'graph/eval/predictions.csv', 'graph/eval/predictions.csv.sha256',
              'graph/edits/graph-mag-heldout-frozen.json', prices, prices + '.sha256', 'graph/eval/graph-mag-predictions.json')
    modules = (*TOOLS[:-1], 'graph_mag_design', 'graph_mag_id', 'graph_mag_eval')
    with reader(snapshot, modules, inputs) as (evaluation, root):
        identification = import_module('graph_mag_id')
        original = (root / prices).read_bytes()
        stamp = root / (prices + '.sha256')
        exceptions = (identification.Refused, evaluation.Invalid, ValueError)

        def id_check():
            return len(identification.load_rows())

        def score_check():
            return len(evaluation.load(str(root / prices)))

        require(id_check() == 92 and score_check() == 893, 'positive controls')
        failures = 0
        for label, path, method, rehash in [('ID', cells, id_check, False), ('freeze', prices, score_check, False),
                                            ('freeze+sidecar', prices, score_check, True)]:
            copy = root / path
            control = copy.read_text()
            checksum = stamp.read_bytes()
            cases = list(variants(control, path == cells))
            accepted = []
            for fault, damaged in cases:
                copy.write_text(damaged)
                if rehash:
                    stamp.write_text(f'{sha256(damaged.encode()).hexdigest()}  {copy.name}\n')
                try:
                    method()
                except exceptions:
                    continue
                accepted.append(fault)
            copy.write_text(control)
            stamp.write_bytes(checksum)
            require(id_check() == 92 and score_check() == 893 and (root / prices).read_bytes() == original, 'control drift')
            print(label, 'original ok; accepted', len(accepted), 'of', len(cases), ', '.join(accepted))
            failures += len(accepted)
        require(not strict or not failures, 'false accepts remain')


def comparison(snapshot, peer, strict):
    scored = 'polymorphic-tensile/graph/codex-2/scored.csv'
    roster = 'polymorphic-tensile/graph/codex-2/common-roster.csv'
    live = 'graph/eval/graph-mag-predictions.csv'
    prior = 'graph/eval/predictions.csv'
    inputs = (live, live + '.sha256', prior, prior + '.sha256', 'graph/measurements.csv',
              'graph/edits/graph-mag-heldout-frozen.json', 'graph/eval/graph-mag-predictions.json')
    remote = {path: subprocess.check_output(['git', 'show', f'{peer.rev}:{path}'], cwd=ROOT) for path in (scored, roster)}
    first = next(csv.DictReader(StringIO(remote[roster].decode())))

    def alter(payload, where, field, value):
        rows = list(csv.DictReader(StringIO(payload.decode())))
        target, = [row for row in rows if row[where] == first[where]]
        require(target[field] != value, field)
        target[field] = value
        out = StringIO()
        writer = csv.DictWriter(out, target.keys(), lineterminator='\r\n' if b'\r\n' in payload else '\n')
        writer.writeheader()
        writer.writerows(rows)
        damaged = out.getvalue().encode()
        require(len(damaged.splitlines()) == len(payload.splitlines()) and
                sum(left != right for left, right in zip(damaged.splitlines(), payload.splitlines(), strict=True)) == 1,
                'extraneous changes')
        return damaged

    with reader(snapshot, ('graph_core', 'graph_mag_compare'), inputs) as (compare, root):
        original = compare.git_blob

        def read(revision, path):
            if path in remote:
                return remote[path]
            return original(revision, path)

        with patch.object(compare, 'git_blob', side_effect=read):
            baseline = compare.load(peer.rev)
            require(len(baseline) == 349 and baseline[0]['mid'] == first['mid'], 'unmatched control')
            accepted = []
            cases = ((roster, 'local_prediction', '9'), (scored, 'key', 'other'), (scored, 'identified_pct', '9'),
                     (scored, 'prior_pct', '9'), (scored, 'interval_pct', '9'), (prior, 'loco_anchored_pct', '9'),
                     (live, 'id_anchored_pct', '9'))
            for path, field, replacement in cases:
                saved = remote.get(path) if path in remote else (root / path).read_bytes()
                damaged = alter(saved, 'key' if path == scored else 'mid', field, replacement)
                if path in remote:
                    remote[path] = damaged
                else:
                    (root / path).write_bytes(damaged)
                try:
                    results = compare.load(peer.rev)
                except (compare.Invalid, ValueError):
                    pass
                else:
                    accepted.append((field, 'scores can change' if results != baseline else 'unchanged'))
                finally:
                    if path in remote:
                        remote[path] = saved
                    else:
                        (root / path).write_bytes(saved)
            require(compare.load(peer.rev) == baseline, 'control drift')
            print('matched original ok; accepted', len(accepted), 'of', len(cases), accepted)
            require(not strict or not accepted, 'false accepts remain')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--strict', action='store_true')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--amendments', action='store_true')
    mode.add_argument('--aggregates', action='store_true')
    mode.add_argument('--comparison', metavar='PEER_REV')
    options = parser.parse_args()
    if options.amendments:
        amendments(Snapshot(options.revision), options.strict)
    elif options.aggregates:
        aggregates(Snapshot(options.revision), options.strict)
    elif options.comparison:
        comparison(Snapshot(options.revision), Snapshot(options.comparison), options.strict)
    else:
        audit(Snapshot(options.revision), options.raw, options.strict)

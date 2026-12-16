#!/usr/bin/env python3
"""Usage: codex_review_inreader.py REV ARCHIVE GATES (test the saved in-process run in isolation)."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_e1raw import RECORD, Snapshot, require


CELL = 'fp8-kv512-f8f8'
TIME = f'time_{CELL}_e1_r1.txt'
NEXT = f'time_{CELL}_e1_r2.txt'
PROBE = f'probe_{CELL}_e1.txt'
OTHER = f'probe_{CELL}_col.txt'
GATE = f'gate/gate_col_{CELL}_E1.txt'


def replace_line(original, number, value):
    lines = original.splitlines(keepends=True)
    lines[number] = value
    return ''.join(lines)


def mutations(source):
    raw = source[TIME]
    lines = raw.splitlines(keepends=True)
    for label, before, after in [
            ('failed numeric check', 'pass=1', 'pass=0'), ('missing pin', 'PIN idx=9468', 'PIN idx='),
            ('wrong pin', 'PIN idx=9468', 'PIN idx=1514'), ('unknown kernel', 'name=Cijk', 'name=wrong'),
            ('wrong workspace', ' ws=0 ', ' ws=1 '), ('missing workspace', ' ws=0 ', ' '),
            ('wrong heuristic', 'off=9468 on=9468', 'off=9468 on=1111'),
            ('contradictory policy', 'mt_n_min=16 N=512', 'mt_n_min=16 N=4096'),
            ('failed validation suffix', 'DONE\n', 'FAIL validation\nDONE\n'),
            ('second identity', 'DONE\n', 'Solution UID: 0uR2wNK8IT1a\nDONE\n'),
            ('unsupported arm', 'nul=0', 'nul=1'), ('duplicate done', 'DONE\n', 'DONE\nDONE\n'),
            ('zero iters', lines[9], 'CAL iters=0 est_us=0.000\n'), ('missing calibration', lines[9], ''),
            ('partial block', lines[10], ''), ('duplicated slot', lines[10], lines[10] * 2),
            ('reordered slots', ''.join(lines[10:12]), lines[11] + lines[10]),
            ('reordered rounds', ''.join(lines[10:26]), ''.join(lines[18:26] + lines[10:18]))]:
        yield label, {TIME: raw.replace(before, after, 1)}
    for value in ('nan', 'not-a-number', '1.000e+01', '-1.000e-01'):
        yield 'maxerr ' + value, {TIME: re.sub(r'maxerr_rel=\S+', 'maxerr_rel=' + value, raw, count=1)}
    yield 'stale process as repeat', {NEXT: replace_line(raw, 0, source[NEXT].splitlines(keepends=True)[0])}
    yield 'failed stderr', {TIME + '.err': source[TIME + '.err'] + 'ERROR failed launch\n'}
    probe = source[PROBE]
    first, marked = probe.split('PROBE_OFF\n')
    grid = ' x g(128, 1, 1) = (16384, 1, 1)'
    marker = '[4..7] internalArgs: 01 00 20 21 (555745281)\n'
    for label, before, after in [
            ('wrong physical grid', grid, ' x g(64, 1, 1) = (8192, 1, 1)'),
            ('contradictory word hex', '01 00 20 21', '01 00 00 00'),
            ('contradictory word decimal', '(555745281)', '(1)'),
            ('duplicate word', marker, marker * 2), ('missing word', marker, ''),
            ('duplicate packet', marked.split('PROBE_ON')[0], marked.split('PROBE_ON')[0] * 2),
            ('wrong numWorkGroups', 'numWorkGroups: 80 00 00 00 (128)', 'numWorkGroups: 40 00 00 00 (64)'),
            ('wrong launch K', 'size_3: 00 10 00 00 (4096)', 'size_3: 00 20 00 00 (8192)'),
            ('wrong alpha', 'alpha: 00 00 80 3a (0.000976562)', 'alpha: 00 00 80 3f (1)')]:
        yield label, {PROBE: first + 'PROBE_OFF\n' + marked.replace(before, after, 1)}
    launch = first[first.index('Running kernel: '):first.index('VALID uso=0')]
    yield 'missing validation dispatch', {PROBE: probe.replace(launch, '', 1)}
    yield 'changed validation word', {PROBE: probe.replace(marker, marker.replace('20 21 (555745281)', '00 00 (1)'), 1)}
    yield 'wrong ON word in both probes', {key: source[key].replace('internalArgs: 01 00 00 00 (1)',
                                                                  'internalArgs: 01 00 20 21 (555745281)')
                                             for key in (PROBE, OTHER)}
    yield 'partial gate', {GATE: ''.join(source[GATE].splitlines(keepends=True)[:3] + ['DONE\n'])}


def challenge(folder, snapshot, archive, gates):
    for name in ('uso_col_parity.py', 'staggeru_effective.py'):
        (folder / name).write_text(snapshot.text('tools/' + name))
    (folder / 'plan.json').write_text(snapshot.text(RECORD))
    fixture = folder / 'fixture'
    shutil.copytree(archive / 'inproc', fixture)
    shutil.copytree(gates / 'gate', fixture / 'gate')
    sources = {key: (fixture / key).read_text() for key in (TIME, TIME + '.err', NEXT, PROBE, OTHER, GATE)}
    command = [sys.executable, '-I', '-B', 'uso_col_parity.py', 'inproc', '--dir', 'fixture', '--gate-dir',
               'fixture/gate', '--record', 'plan.json', '--reps', '9', '--rounds', '15', '--out', 'summary.csv',
               '--runs-out', 'runs.csv']
    outputs = [folder / path for path in ('summary.csv', 'runs.csv')]
    def run():
        for path in outputs:
            path.unlink(missing_ok=True)
        process = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=20)
        require(process.returncode in (0, 1) and 'Traceback' not in process.stderr, process.stderr[:300])
        if process.returncode == 0:
            require([len(path.read_text().splitlines()) for path in outputs] == [11, 181], 'output size')
        return process.returncode == 0 or any(path.exists() for path in outputs)
    require(run(), 'positive rejected')
    trials = list(mutations(sources))
    accepted = []
    for label, altered in trials:
        for path, text in altered.items():
            require(text != sources[path], 'empty mutation: ' + label)
            (fixture / path).write_text(text)
        if run():
            accepted.append(label)
        for path in altered:
            (fixture / path).write_text(sources[path])
    print(snapshot.rev[:11], 'positive passed;', len(accepted), '/', len(trials), 'adverse reports accepted')
    for label in accepted:
        print('accepted:', label)
    return int(bool(accepted))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    parser.add_argument('archive', type=Path)
    parser.add_argument('gates', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        return challenge(Path(folder), Snapshot(args.rev), args.archive, args.gates)


if __name__ == '__main__':
    raise SystemExit(main())

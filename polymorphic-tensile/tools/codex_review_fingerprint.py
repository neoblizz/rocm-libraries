#!/usr/bin/env python3
"""Usage: codex_review_fingerprint.py TRUSTED_REV R22 R27/cells942_fp.txt (mock discovery, CPU only)."""

import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
import shlex
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import yaml

from codex_review_guard import csv_rows, load, table
from codex_review_phase3 import ARMS, check_snapshot
from codex_review_queue import BASE, ceildiv, require
from codex_review_sk4 import LOGIC, show


FINGERPRINT = '5ef4c165812fbce767c27365173ff754ffadca74c558800c59351bc4a97c28f3'


def provenance(original, variant):
    require(sha256(variant.read_bytes()).hexdigest() == FINGERPRINT, 'unknown fingerprint command')
    control, = [line.split('|') for line in original.read_text().splitlines() if line.startswith('11|')]
    altered, = [line.split('|') for line in variant.read_text().splitlines()]
    command = shlex.split(control[1])
    for field, value in [('-m', '304'), ('-n', '1024'), ('-k', '16384')]:
        command[command.index(field) + 1] = value
    control[0], control[1], control[5] = '111', ' '.join(command), ''
    require(control == altered, 'other changes')
    row, = [record for record in table(BASE, 'data/feature_enable_p2_frozen_gfx942.csv') if record['cell'] == '11']
    source = f"{LOGIC}/{row['arch']}/{row['group']}/{row['file']}"
    library = yaml.load(show(BASE, source), Loader=yaml.CSafeLoader)
    keys = [shape[:4] for shape, score in library['ExactLogic'] if score[0] == int(row['solution'])]
    require([2, 512, 1, 25600] in keys, 'incumbent exact match missing')
    tiles = ceildiv(304, int(row['mt0'])) * ceildiv(1024, int(row['mt1']))
    iters = ceildiv(16384, int(row['depthu']))
    require((tiles, iters) == (304, 64), 'fingerprint geometry')
    print('source', row['solution'], '111 assigned to same solution by exact key:', [304, 1024, 1, 16384] in keys,
          'tiles', tiles, 'iters', iters)


def probe(driver, pins, cell, command, directory):
    attempted = []

    def mock(cmd, env=None, timeout=None):
        offset = 0 if 'all' in cmd else int(cmd[cmd.index('--solution_index') + 1]) - 37
        require(cmd[0] == 'mock' and 0 <= offset <= 3, 'unexpected call')
        if not env and '--verify_strict' not in cmd:
            attempted.append(offset)
        row = pins[ARMS[offset]]
        result = (f"[0]:us,norm_error\n    1,0\n    --Solution index: {37 + offset}\n"
                  f"    --Solution UID:   0u{offset + 1}\n    --Solution name:  {row['name']}\n"
                  f"    --kernel name:    {row['symbol']}\n")
        return 0, result, '', 0

    out = directory / cell
    argv = ['test', '--bench', 'mock', '--cells', str(command), '--out-dir', str(out), '--only', cell, '--no-time']
    with patch.object(driver, 'run', side_effect=mock), patch.object(sys, 'argv', argv), redirect_stdout(StringIO()):
        driver.main()
    meta, = csv_rows(out / 'meta.csv')
    indices = [meta.get(arm + '_index') for arm in ARMS]
    print('cell', cell, 'discovery offsets', attempted, 'mock indices', indices, meta.get('sk4_ws_missing', ''))
    return indices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('command', type=Path)
    args = parser.parse_args()
    panel, report = args.snapshot / 'panel', args.snapshot / 'replay/report.csv'
    check_snapshot(panel, report)
    original = panel / 'cells942.txt'
    provenance(original, args.command)
    pins = {row['arm']: row for row in csv_rows(report) if row['arch'] == '942' and row['cell'] == '11'}
    with TemporaryDirectory() as scratch:
        directory = Path(scratch)
        driver = load(directory, args.revision, 'bench/remote/fe2_run.py')
        full = probe(driver, pins, '11', original, directory)
        require(full == ['37', '38', '39', '40'], 'positive failed')
        reduced = probe(driver, pins, '111', args.command, directory)
        return int(reduced != ['37', None, '39', '40'])


if __name__ == '__main__':
    sys.exit(main())

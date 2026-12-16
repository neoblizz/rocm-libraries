#!/usr/bin/env python3
"""Usage: codex_review_images.py PANEL EMITTED_DIR CODEX_WS_CPU1 (local link, CPU only)."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory

import yaml

from codex_review_guard import csv_rows
from codex_review_phase3 import ARMS, CELLS, check_snapshot, keyed
from codex_review_queue import ceildiv, require
from codex_review_sk4 import LLVM, inspect, link, normalize, show, value


def resources(image, arch, arm, text, row):
    notes = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', image], text=True)
    _, body = notes.split('AMDGPU Metadata:\n')
    kernel, = yaml.load(body.lstrip(), Loader=yaml.CSafeLoader)['amdhsa.kernels']
    require(kernel['.name'] == row['symbol'] and kernel['.symbol'] == row['symbol'] + '.kd', 'kernel identity')
    fields = {'threads': 'max_flat_workgroup_size', 'lds': 'group_segment_fixed_size',
              'sgpr': 'sgpr_count', 'vgpr': 'vgpr_count'}
    require(all(kernel['.' + name] == int(row[key]) for key, name in fields.items()), 'resources')
    require(kernel['.wavefront_size'] == 64 and kernel['.sgpr_spill_count'] == kernel['.vgpr_spill_count'] == 0,
            'wavefront or spills')
    combined = value(text, r'^\s*\.amdhsa_next_free_vgpr')
    waves = ceildiv(int(row['threads']), 256)
    occupancy = min(8 // waves, 512 // (8 * ceildiv(combined, 8) * waves), 800 // int(row['sgpr']),
                    (256 if arch == 942 else 640) // max(1, ceildiv(int(row['lds']), 256)))
    require(occupancy == int(row['occupancy']) > 0, ('occupancy', occupancy, row['occupancy']))
    args = {field['.name']: (field['.offset'], field['.size']) for field in kernel['.args']}
    require(len(args) == len(kernel['.args']), 'duplicate arguments')
    dims = ('SizesFree0', 'SizesFree1', 'SizesFree2', 'SizesSum0')
    require(all(args[name] == (16 + 4 * pos, 4) for pos, name in enumerate(dims)), 'dimensions ABI')
    dynamic = arm.startswith('sk4')
    require(('SKSplit' in args) == dynamic and ('AddressFlags' in args) == (arm != 'inc'), 'dispatch ABI')
    if dynamic:
        names = ('ItersPerTile', 'TotalItems', 'SKTiles', 'SKSplit', 'SKItersPerWI', 'SKGrid')
        require(args['AddressFlags'] == (64, 8) and args['AddressWS'][1] == 8, 'workspace ABI')
        require(all(args[name] == (72 + 4 * pos, 4) for pos, name in enumerate(names)), 'queue ABI')


def panel(args, work):
    check_snapshot(args.panel, args.emitted / 'report.csv')
    reports = keyed(csv_rows(args.emitted / 'report.csv'), 'arch', 'cell', 'arm')
    plan = json.loads(show('5b6c9dda049', 'polymorphic-tensile/data/codex_ws_plan.json'))
    require(plan == json.loads((args.other / 'plan.json').read_bytes()), 'other plan')
    shared = 0
    for arch, cells in CELLS.items():
        commands = (args.panel / f'cells{arch}.txt').read_text().splitlines()
        bench = {int(line.split('|')[0]): shlex.split(line.split('|')[1]) for line in commands}
        require(len(bench) == len(commands) and set(bench) == set(cells), 'bench cells')
        for cell in cells:
            lengths = {}
            for arm, reference in zip(ARMS, ('A', None, 'Q', 'S'), strict=True):
                row = reports.pop((str(arch), str(cell), arm))
                source = args.emitted / f'{arch}_{cell}_{arm}.s'
                text = source.read_text()
                body = normalize(text)
                require(sha256(body.encode()).hexdigest() == row['sha256'], (source, 'hash'))
                image = link(source, work, arch)
                resources(image, arch, arm, text, row)
                lengths[arm] = inspect(image, text, reference or 'A', {'kernel': row['symbol']}, arch)
                if arch == 942 and cell in (3, 8, 12) and reference:
                    other = plan[str(cell)]
                    info = other['arms'][reference]
                    require(other['args'] == bench[cell] and row['symbol'] == info['kernel'], 'shared pin')
                    require(all(int(row[key]) == info[key] for key in ('threads', 'sgpr', 'vgpr', 'lds', 'occupancy')),
                            'shared resources')
                    require(body == normalize((args.other / reference / f'{cell}.s').read_text()), 'shared assembly')
                    shared += 1
            print(arch, cell, 'linked lines', *lengths.values(), 'S-Q', lengths['sk4_ws'] - lengths['sk4'], flush=True)
    require(not reports and shared == 9, 'coverage')
    print('verified linked images', sum(map(len, CELLS.values())) * len(ARMS), 'shared', shared)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('panel', 'emitted', 'other'):
        parser.add_argument(name, type=Path)
    with TemporaryDirectory() as folder:
        panel(parser.parse_args(), Path(folder))


if __name__ == '__main__':
    main()

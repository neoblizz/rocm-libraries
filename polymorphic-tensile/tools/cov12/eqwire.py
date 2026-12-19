#!/usr/bin/env python3
"""Usage: masked python3 -B -m cov12.eqwire PLAN KERNELS PACKETS --power-cap-w 750 --cus 304 (after live gate)."""

import argparse
from math import isfinite
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from detaxis.registry import HOST, LIBRARIES
from eval10 import panel
from graph_origami.evidence import ROOT, parse, require, sha, unique
from model12 import pricing
from perfwave9 import protocol, schedule
from perfwave9.panel import compact
from xcov11 import releases, swizzle, wire


ABIS = {'x3f': 'abi3f', 'x3s': 'abi3s'}
OWNER = 'codex-cov12'
DATA = Path.home() / 'pt-data' / OWNER
command = wire.command


def identity(row, kernel):
    wire.identity(row, kernel)
    extension = row['wire']
    name = row['release']
    require(extension in ABIS and row['logic_file'] == 'gfx942/Equality/' + kernel['filename']
            and name == 'X3Eq' + sha(kernel['filename'].split('_', 4)[4].encode())[:10]
            and row['layout'] == 'TN' and (row['ga'], row['natural'], row['parts']) == (2, 1, 2),
            'not a C15 Equality addition')
    types = row['cell']['dtype'], row['out'], row['swizzle'], row['scale_ab']
    if extension == 'x3f':
        require(types == ('f32', 'f32', '', '') and row['bias'] == 1, 'unproved native Float ABI')
    else:
        require(types in (('bf16', 'bf16', 'A', ''), ('fp8', 'bf16', 'A', 'Scalar'),
                          ('fp8', 'bf16', 'A', 'Vector')), 'unproved packed A ABI')
    epilogue = kernel['recipe']['epilogue']
    require(kernel['bias'] == row['bias'] and (epilogue['activation'] == 'Hipblaslt_all'
            and 'Float' in epilogue['bias_types'] if row['bias'] else epilogue['activation'] == 'None'),
            'wrong bias or activation ABI')
    require(pricing.default(row, kernel, abi=ABIS[extension], power_cap_w=750, cus=304) == 'F0', 'not GA2-other')


def check(frame):
    name = frame['extension']
    require(name in ABIS and frame['abi'] == ABIS[name] and frame['rows'], 'wrong or empty Equality carrier')
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        identity(row, kernel)
        table = frame['releases'][row['release']]['tables'][kernel['table']]
        require(row['wire'] == name == table['class_name'] and row['release'] == table['release']
                and row['logic_file'] == table['path'] and table['family'] == 'Equality', 'wrong serialized table')


def extension(frame):
    check(frame)
    return frame['extension']


def pack_input(frame):
    check(frame)
    packed = dict(frame, rows=[wire.transport(row) for row in frame['rows']])
    return ('\n'.join(protocol.inputs(packed, resolve=panel.strict, strided=True)) + '\n').encode()


def plain(row, kernel, item, main, post):
    """Packed A GA2 split with no bias, alpha vector, activation or bias stride."""
    cell = row['cell']
    rows, cols, depth = (cell[key] for key in 'MNK')
    require(row['swizzle'] == 'A' and not row['bias'] and item['gsu'] == 2 and post
            and swizzle.offset(cell['dtype'], rows, depth, rows - 1, depth - 1) == rows * depth - 1,
            'wrong plain packed split')
    tiles = row['tiles']
    space = 8 * tiles * cell['MT0'] * cell['MT1']
    require(all(packet['natural'] == 1 and packet['gsu'] == 2 and packet['space'] == space for packet in (main, post))
            and main['width'] == kernel['threads'] and main['symbol'] == row['symbol'] and main['groups'] == 2 * tiles,
            'plain split geometry or workspace')
    strides = [rows, rows * cols]
    scales = [7, 0, 8, 0] if row['scale_ab'] else []
    words = [1, item['control'], item['traversal'], 2 * tiles, rows, cols, 1, depth, 1, 0, 2, 0,
             depth, rows * depth, depth, cols * depth, 0x3f800000, 0, 4, 0, 4, 0] + strides * 2 + scales + [0] * 8
    require(main['raw'] == words and kernel['abi']['packed'] == 4 * len(words), 'plain split main')
    helper = [3, 0, 4, 0, 3, 0] + scales + [0x3f800000, 0] + strides * 3 + [rows, cols, 1, 2] + [0] * 6
    span = 256 * (4 if rows * cols > 2048 else 1)
    require(post['raw'] == helper and post['width'] == 256 and post['groups'] == -(-rows * cols // span),
            'plain PostGSU words or geometry')


def bind(frame, text):
    check(frame)
    launches = protocol.packets(text)
    bound = {}
    for row in frame['rows']:
        case = row['id']
        require(case not in bound, 'duplicate Equality case')
        kernel = frame['kernels'][row['uid']]
        bound[case] = arms = panel.strict(row, kernel)
        for arm, item in arms.items():
            main = launches.pop((case, arm, 0))
            post = launches.pop((case, arm, 1), None)
            if not row['bias'] and item['gsu'] == 2:
                plain(row, kernel, item, main, post)
            else:
                wire.validate(row, kernel, arm, item, main, post)
            item['launches'] = [main, post] if post else [main]
    require(not launches, 'unplanned launch')
    return bound


def receipt(frame, text, log):
    hashes = Path(log).read_text().splitlines()
    require(len(hashes) == 6 and all(len(bytes.fromhex(key)) == 32 for key in hashes), 'wrong pool build receipt')
    with TemporaryDirectory() as directory:
        target = Path(directory) / 'proof'
        subprocess.run([ROOT / 'tools/cov12/prepare.sh', target, frame['abi']], check=True, stdout=subprocess.DEVNULL)
        require(sha((target / 'pack.cpp').read_bytes()) == hashes[0]
                and sha((target / 'probe.cpp').read_bytes()) == hashes[3]
                and hashes[2] == LIBRARIES['tensilelite/libtensilelite-host.so'], 'changed packer, probe or host')
    selected = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    folders = {name: releases.folder(name) for name in selected}
    require(selected == {name: images(folder) for name, folder in folders.items()}, 'different device images')
    return dict(host=HOST, libraries=LIBRARIES, hip=hashes[5], pack=hashes[1], pack_source=hashes[0],
                probe=hashes[4], probe_source=hashes[3], packets_sha256=sha(text.encode()), releases=selected,
                helpers=schedule.helpers(frame, text, releases=folders), input_sha256=sha(pack_input(frame)),
                probe_inputs=True)


def images(folder):
    return {file.name: sha(file.read_bytes()) for file in sorted(folder.iterdir())}


def serialize(frame, remote=False):
    from eval12 import plan, preflight

    extension = frame['extension']
    with (patch.dict(preflight.WIRES, {extension: sys.modules[__name__]}),
          patch.dict(plan.PROBES, {extension: (OWNER, ABIS[extension])})):
        return plan.serialize(frame, extension, remote)


def prices(frame, text, *, power_cap_w, cus):
    packets = bind(frame, text)
    rows = unique((case, result) for case, result, _, _ in
                  pricing.calculate(frame, packets, power_cap_w=power_cap_w, cus=cus))
    require(rows.keys() == packets.keys() and all(item['default'] == 'F0' and isfinite(item['predicted_delta'])
            and item['delta_pct']['F0'] == item['predicted_delta'] and item['delta_pct']['zero'] == 0
            for item in rows.values()), 'missing P1 F0 or zero')
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('plan', 'kernels', 'packets'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--power-cap-w', required=True, type=int)
    parser.add_argument('--cus', required=True, type=int)
    args = parser.parse_args()
    raw, stream = args.plan.read_bytes(), args.packets.read_bytes()
    frame = parse(raw)
    panel.attach_kernels(frame, args.kernels.read_bytes())
    rows = prices(frame, stream.decode('ascii'), power_cap_w=args.power_cap_w, cus=args.cus)
    sys.stdout.buffer.write(compact(dict(schema='model12/prices/1', plan_sha256=sha(raw), packets_sha256=sha(stream),
                                         policy_sha256=sha(pricing.CONFIG.read_bytes()), deployment=False, rows=rows)))

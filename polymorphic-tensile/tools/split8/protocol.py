#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m split8.protocol > panel.in; add PACKED_TSV to compare."""

import argparse
from pathlib import Path
import struct
import sys

from detaxis.packet import controls, uid_number
from graph_origami.evidence import ROOT, encode, parse, require, sha
from splitx.protocol import allocation


PANEL = '78df517cb6aebcf6978e4e8d7574c653e629a47d'
PLAN = '0d57e01b7504d7d50aba864630cda2ecc51ee51d16c5348cb912b43aa8e467a0'
OUT = ROOT / 'graph/split8'
FREEZE = OUT / 'freeze.json'
DISPATCHES = ((0, 0), (1, 0), (1, 1))
GPUS = tuple(range(8))


def plan():
    raw = (OUT / 'plan.json').read_bytes()
    require(sha(raw) == PLAN, 'unregistered panel')
    return parse(raw)


def command_inputs(frame, row):
    kernel = frame['kernels'][row['uid']]
    release = kernel['release']
    table = frame['releases'][release]['sources'][kernel['filename']]['prefix']
    cell = row['cell']
    return [row['id'], release, table, cell['M'], cell['N'], cell['K'], row['layout'], cell['dtype'],
            row['index'], uid_number(row['uid']), row['symbol'], row['tiles'], kernel['threads'],
            row['parts'], int(release != 'Equality')]


def helper(row):
    token = {'f16': 'H', 'bf16': 'B'}[row['cell']['dtype']]
    bias = '' if row['release'] == 'Equality' else f'_Bias{token}_HAS_ScaleAlphaVec'
    return f"Cijk_S{token}{bias}_PostGSU{row['parts']}_VW4"


def packet(frame, row, edit, post):
    """Generate every little-endian word independently of pack.cpp and the GPU."""
    require((edit, post) in DISPATCHES, 'wrong arm')
    kernel = frame['kernels'][row['uid']]
    cell, size = row['cell'], kernel['recipe']['size']
    rows, cols, depth = cell['M'], cell['N'], cell['K']
    parts = row['parts'] if edit else 1
    bias = row['release'] != 'Equality'
    require(rows * cols > 2048 and rows % 4 == 0 and row['layout'] in ('NT', 'TT')
            and row['release'] == kernel['release'] and row['body'] == kernel['abi']['body']
            and row['padded'] == allocation(row) <= 256 << 20, 'invalid geometry')
    strides = [rows, rows * cols]
    if post:
        groups, threads = (rows * cols + 1023) // 1024, 256
        words = [3, 0, 4, 0, 3, 0] + ([5, 0, 0, 0] if bias else [])
        words += [0x3f800000, 0] + [0] * (3 if bias else 0)
        words += strides * 3 + [0] * int(bias) + [rows, cols, 1, parts] + [0] * 6
        symbol = helper(row)
    else:
        groups, threads = row['tiles'] * parts, kernel['threads']
        _, strict, mapping = controls(size)
        require(strict == 0xc001, 'GSUC or round robin missing')
        lda = depth if row['layout'] == 'TT' else rows
        words = [1, strict - 1 + parts, mapping, groups, rows, cols, 1, depth, 1, 0, 2, 0,
                 lda, rows * depth, cols, cols * depth, 0x3f800000, 0] + [3 + edit, 0] * 2 + strides * 2
        if bias:
            words += [0, 0, 5, 0, 7 if cell['dtype'] == 'bf16' else 4] + [0] * 4
        words += [0] * 8
        require(len(words) * 4 == kernel['abi']['packed'], 'ABI mismatch')
        symbol = row['symbol']
    return symbol, groups, threads, struct.pack(f'<{len(words)}I', *words)


def packets(frame, row):
    return [sha(packet(frame, row, *dispatch)[3]) for dispatch in DISPATCHES]


def command(frame, row, mode):
    kernel = frame['kernels'][row['uid']]
    cell = row['cell']
    mapping = controls(kernel['recipe']['size'])[2]
    require(mode in ('gate', 'measure'), 'invalid stage')
    return list(map(str, [mode, 'gfx942', cell['M'], cell['N'], cell['K'], row['index'], uid_number(row['uid']),
                          row['symbol'], helper(row), row['parts'], row['tiles'], kernel['threads'],
                          kernel['abi']['packed'], mapping, *packets(frame, row), row['padded'],
                          row['layout'], cell['dtype']]))


def table(frame, output=False):
    lines = []
    for row in frame['rows']:
        if not output:
            lines.append(command_inputs(frame, row))
            continue
        for edit, post in DISPATCHES:
            symbol, _, _, raw = packet(frame, row, edit, post)
            lines.append([row['id'], row['natural'], row['parts'] if edit else 1, post, edit * row['padded'],
                          symbol, raw.hex()])
    return ''.join(' '.join(map(str, line)) + '\n' for line in lines).encode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packed', type=Path, nargs='?')
    args = parser.parse_args()
    frame = plan()
    if args.packed:
        expected = table(frame, output=True)
        require(expected == args.packed.read_bytes(), 'CPU launch transcript mismatch')
        print(len(expected.splitlines()), 'packets; verified', sha(expected))
    else:
        sys.stdout.buffer.write(table(frame))

#!/usr/bin/env python3
"""Usage: from xcov11.swizzle import offset, validate_packet (TN, one pre-packed operand)."""

from graph_origami.evidence import require


def offset(dtype, extent, depth, tile, inner):
    lanes = {'fp8': 16, 'bf16': 8, 'f16': 8}[dtype]
    require(extent % 16 == depth % (4 * lanes) == 0 and 0 <= tile < extent and 0 <= inner < depth,
            'unbound swizzle padding')
    return ((tile // 16 * (depth // lanes) + inner // lanes) * 16 + tile % 16) * lanes + inner % lanes


def validate_packet(row, kernel, arm, item, main, post):
    cell = row['cell']
    rows, cols, depth = (cell[field] for field in 'MNK')
    extent = rows if row['swizzle'] == 'A' else cols
    require(offset(cell['dtype'], extent, depth, extent - 1, depth - 1) == extent * depth - 1,
            'different storage size')
    parts = item['gsu']
    space = 4 * row['tiles'] * cell['MT0'] * cell['MT1'] * parts if parts > 1 else 0
    require(main['natural'] == row['natural'] and main['gsu'] == parts and main['space'] == space
            and main['width'] == kernel['threads'] and main['groups'] == row['tiles'] * parts
            and main['symbol'] == row['symbol'] and bool(post) == (parts > 1 and row['ga'] == 2),
            f"{row['id']} {arm} geometry or allocation")
    strides = [rows, rows * cols]
    destinations = [4 if parts > 1 else 3, 0, 4 if post else 3, 0]
    scales = [7, 0, 8, 0] if row['scale_ab'] else []
    epilogue = [0, 0, 5, 0, 0] + [0] * 4 if row['bias'] else []
    tail = [3, 0, 6, 0, 0] if row['ga'] == 3 else []
    words = [1, item['control'], item['traversal'], main['groups'], rows, cols, 1, depth, 1, 0, 2, 0,
             depth, rows * depth, depth, cols * depth, 0x3f800000, 0]
    words += destinations + strides * 2 + scales + epilogue + tail + [0] * 8
    require(main['raw'] == words and len(words) * 4 == kernel['abi']['packed'], f"{row['id']} {arm} TN main")
    if post:
        expected = [3, 0, 4, 0, 3, 0, 5, 0] + scales + [0, 0, 0x3f800000, 0, 0, 0, 0] + strides * 3
        expected += [0, rows, cols, 1, parts] + [0] * 6
        require(row['bias'] and post['natural'] == row['natural'] and post['gsu'] == parts
                and post['space'] == space and post['raw'] == expected, f"{row['id']} {arm} TN PostGSU")

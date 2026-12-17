#!/usr/bin/env python3
"""Usage: python3 -B tools/handoff_grouped.py RUN [--rejected]

Check the two focused gfx942 tests from grouped.{out,err,rc}. In particular,
never count discrimination when the reference had no valid launch.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from handoff_columns import require
from uso_col_parity import _ARG


CACHE = 'GroupedMatmul.smoke_UsoModeChangeRebuildsCachedLaunch'
CUSTOM = 'ClientUniformSummationOrderGrouped.smoke_GroupedSizesAndStridesAdmitCustomKernel'
TRANSITIONS = ('2 -> 1', '0 -> 2', '1 -> 2', '1 -> 0')


def check(root, rejected):
    raw = (root / 'grouped.out').read_bytes()
    require((root / 'grouped.err').read_bytes() == b'' and
            (root / 'grouped.rc').read_text().strip() == str(int(rejected)), 'unexpected client exit')
    mixed, body = raw.decode().split('[ RUN      ] ' + CACHE)
    require('[       OK ] ' + CUSTOM in mixed, 'missing mixed custom OFF pass')
    counts = re.findall(r'^\[ USO cache \] (\d+)/8 transitions discriminate', body, re.M)
    require(len(counts) == 1 and 0 <= int(counts[0]) <= 8, 'missing transition count')
    if rejected:
        traces = re.findall(r'grouped_matmul_gtest.cpp:2508: (descriptor|handle) (\d -> \d)', body)
        require(traces == [(route, pair) for route in ('descriptor', 'handle') for pair in TRANSITIONS
                           for _ in range(2)], 'unexpected failure traces')
        require(body.count(': Failure\n') == 16 and body.count('Which is: 3\n') == 8 and
                body.count('Value of: after == reference\n  Actual: false') == 8, 'different failure')
    else:
        require('[       OK ] ' + CACHE in body and ': Failure\n' not in body, 'failed or skipped cache test')

    calls = 16 if rejected else 24
    require(body.count('Grouped gemm argsPtr kernels:') == calls and
            body.count('   m: 512\n   n: 512\n   batch: 1\n   k: 4096\n') == calls * 2, 'wrong group shapes')
    grids = [line for line in body.splitlines() if line.startswith(' l(')]
    require(grids == [' l(64, 1, 1) x g(32, 32, 1) = (131072, 1, 1)'] * calls, 'wrong launch grid')
    fields = [line for line in body.splitlines() if re.match(r'^\[\d+\.\.', line)]
    layout = [('gemm_count', 4), ('internalArgs', 4), ('internalArgs1', 4), ('numWorkGroups', 4),
              ('argsPtr', 8), ('Synchronizer', 8), ('Workspace', 8)]
    require(len(fields) == calls * len(layout), 'missing packet')
    expected = bytes.fromhex('02000080 01000000 0100084c 00080000') + bytes(24)
    for start in range(0, len(fields), len(layout)):
        packet = bytearray()
        for index, (name, width) in enumerate(layout):
            field = _ARG.fullmatch(fields[start + index])
            require(field and field[3] == name and int(field[1]) == len(packet) and
                    int(field[2]) + 1 == len(packet) + width, 'wrong packet layout')
            value = bytes.fromhex(field[4])
            require(len(value) == width, 'wrong argument width')
            serialized = int.from_bytes(value, 'little')
            displayed = int(field[5], 0)
            if name == 'gemm_count':
                require(displayed == 0x40000002, 'wrong original argument type')
            elif name == 'argsPtr':
                require(displayed == serialized + 512, 'wrong grouped record offset')
            else:
                require(displayed == serialized, 'unexpected repacking')
            if width == 8:
                require(serialized != 0, 'null pointer')
                value = bytes(width)
            packet.extend(value)
        require(packet == expected, 'changed grouped launch controls')
    return dict(stdout_sha256=sha256(raw).hexdigest(), normalized_packet_sha256=sha256(expected).hexdigest(),
                successful_grouped_packets=calls, valid_fresh_comparisons=0 if rejected else 8,
                discriminating_transitions=None if rejected else int(counts[0]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--rejected', action='store_true', help='expect eight rejected fresh descriptors')
    args = parser.parse_args()
    print(json.dumps(check(args.root, args.rejected), sort_keys=True))

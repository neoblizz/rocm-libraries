#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2_probe.py local gate|measure; or verify local|service FILE.

The machine-independent reader admits a complete, ordered acquisition only.
Service records come from tools/codex_graph2_device/service.sh on an idle MI300X.
"""

import argparse
import hashlib
import math
import os
import re
import struct
import subprocess
from collections import defaultdict
from functools import cache
from pathlib import Path
from statistics import mean, median, stdev

from codex_graph2 import IDENTIFY
from codex_graph2_freeze import ROOT, check, digest


HERE = ROOT / 'tools/codex_graph2_device'
DATA = Path.home() / 'pt-data/codex-graph-2'
HOST = DATA / 'host/library'
BUILD = Path.home() / 'pt-build/uso-column-mode'
SCOPED = BUILD / 'optb/control/library/gfx1201'
UID = '366143595342083825'
SYMBOL = '72f43b314e54497ca083294d65ae45aaac90b5ad7e3cf2309df2f4007d795e18'
POST = 'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU8_VW4'
OBJECTS = {
    'TensileLibrary_lazy_gfx1201.dat.zlib': '82f88c1a6c7fa08536dc6272c214faab908b94d7f344d3bbaf3d08caf97688e0',
    'Kernels.so-000-gfx1201.hsaco': '4dbeba446a813bc987e0ee3d4319146f5636617f54c95b8b1b2be040137d6e07',
    '*Alik_Bljk*.dat.zlib': '34acbde35025b44f9af585d0a537abac451737510a77a3be3171788439f89181',
    '*Alik_Bljk*.co': 'a286063879b591c1c37663c1fc8cc9b3df67226da1cd3cd58cb5ce98b967d435',
}
PROBES = dict(empty=(1, 0), chain64=(1, 64), chain128=(1, 128), pop64=(304, 64), pop128=(304, 128))


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def integer(text):
    check(re.fullmatch(r'(0|[1-9][0-9]*)', text), 'malformed unsigned integer')
    return int(text)


def duration(text, launches):
    check(re.fullmatch(r'(0|[1-9][0-9]*)\.[0-9]{9}', text), 'malformed time')
    value = float(text)
    check(math.isfinite(value) and value > 0, 'nonpositive time')
    milliseconds, = struct.unpack('<f', struct.pack('<f', value * launches / 1000))
    check(f'{1000 * milliseconds / launches:.9f}' == text, 'not a float event duration')
    return value


class Trace:
    def __init__(self, raw):
        check(raw.endswith(b'\n') and b'\r' not in raw, 'bad record terminator')
        self.lines = iter(raw.decode('ascii')[:-1].split('\n'))

    def take(self, fields, *prefix):
        tokens = next(self.lines, '').split(' ')
        check(len(tokens) == fields + len(prefix) and tokens[:len(prefix)] == list(map(str, prefix))
              and all(tokens), 'unexpected record: ' + str(prefix))
        return tokens[len(prefix):]

    def end(self):
        check(next(self.lines, None) is None, 'trailing records')

    def digest(self, field):
        value, = self.take(1, field)
        check(re.fullmatch('[0-9a-f]{64}', value), 'malformed digest')
        return value

    def device(self, arch, cu):
        values = list(map(integer, self.take(3, 'DEVICE', arch, cu)))
        check(min(values) > 0, 'runtime, driver or clock missing')
        return values

    def idle(self):
        check(all(integer(value) > 0 for value in self.take(2, 'IDLE', '0x74a9', 0, 0)), 'idle check failed')


@cache
def exact_digest(rows, columns, depth):
    period = [b''.join(struct.pack('<e', (1 + row % 7) * (1 + column) * depth / 1024)
                       for row in range(rows)) for column in range(5)]
    return digest(b''.join(period[column % 5] for column in range(columns)))


def read_local(raw, gate_trace=None):
    measure = gate_trace is not None
    if measure:
        read_local(gate_trace)
        def binding(trace):
            return [line for line in trace.splitlines() if not line.startswith((b'SLOT ', b'END '))]
        check(binding(raw) == binding(gate_trace), 'gate and acquisition do not match')
    trace = Trace(raw)
    trace.take(0, 'SOURCE', sha(HERE / 'incumbent.cpp'))
    trace.digest('BINARY')
    trace.digest('HOST')
    for pattern, expected in OBJECTS.items():
        trace.take(0, 'OBJECT', pattern, expected)
    trace.take(0, 'IDLE', 'dxg', 0)
    trace.device('gfx1201', 32)
    blocks = {}
    for key, (cell, _) in IDENTIFY.items():
        split = 8 if key == 'replay' else 1
        for mode, parts in [(0, 1), (1, split)]:
            workspace = 4 * cell.rows * cell.cols * parts if parts > 1 else 0
            trace.take(0, 'BIND', key, mode, cell.rows, cell.cols, cell.depth, 729, UID, SYMBOL, parts,
                       parts if mode else 0x01200001, cell.tiles * parts, workspace, POST if workspace else 'direct')
        for pattern in ('exact', 'rows', 'cols'):
            gate = {}
            for mode in (0, 1):
                for trial in (0, 1):
                    valid, errors, result = trace.take(3, 'GATE', key, mode, pattern, trial)
                    total = cell.rows * cell.cols
                    nonzero, differences = integer(valid), integer(errors)
                    check(0 < nonzero <= total and re.fullmatch('[0-9a-f]{64}', result), 'bad result')
                    check(differences == 0 or (mode == 0 and pattern == 'rows' and differences <= total - cell.cols),
                          'reference or bitwise failure')
                    if pattern == 'exact':
                        check(result == exact_digest(cell.rows, cell.cols, cell.depth), 'wrong exact output')
                    elif not differences:
                        extent = cell.rows if pattern == 'rows' else cell.cols
                        check(nonzero % extent == 0, 'nonzero count violates replicated extent')
                    check(gate.setdefault(mode, (valid, errors, result)) == (valid, errors, result), 'prefill')
            if pattern == 'exact':
                check(gate[0] == gate[1] and int(gate[0][0]) == total, 'exact validation failed')
        counts = [6, 6]
        blocks[key] = []
        if measure:
            for block in range(9):
                pair = {0: [], 1: []}
                for position in range(4):
                    mode = int(position in (1, 2)) ^ (block % 2)
                    counts[mode] += 52
                    post = counts[mode] if mode and split > 1 else 0
                    value, = trace.take(1, 'SLOT', key, block, position, mode, 48, counts[mode], post)
                    pair[mode].append(duration(value, 48))
                blocks[key].append(pair)
        trace.take(0, 'END', key, counts[0], 0, counts[1], counts[1] if split > 1 else 0)
    trace.end()
    return blocks


def signature(grid, steps, repeats):
    if grid == 1:
        position = 1
        for _ in range(steps):
            position = (1664525 * position + 1013904223) % 8192
        return position
    jobs = steps * 38
    return 8 * jobs * ((2 * repeats - 1) * jobs - 1) // 2


def read_service(raw):
    trace = Trace(raw)
    trace.take(0, 'SOURCE', sha(HERE / 'service.cpp'))
    trace.digest('BINARY')
    trace.digest('ASSEMBLY')
    trace.idle()
    check(trace.device('gfx942', 304)[2] == 2100000, 'wrong nominal clock')
    memory, = trace.take(1, 'CAPACITY', 64)
    check(191 << 30 <= integer(memory) <= 192 << 30, 'wrong capacity')
    for key, (grid, steps) in PROBES.items():
        trace.take(0, 'GATE', key, grid, steps, signature(grid, steps, 1))
    blocks = []
    for block in range(9):
        pair = defaultdict(list)
        for slot in range(10):
            key = list(PROBES)[(block + min(slot, 9 - slot)) % 5]
            grid, steps = PROBES[key]
            value, = trace.take(1, 'SLOT', block, slot, key, grid, steps, 64, signature(grid, steps, 64))
            pair[key].append(duration(value, 64))
        blocks.append(dict(pair))
    trace.take(0, 'END', 90)
    trace.idle()
    trace.end()
    return blocks


def contrast(blocks, base, edit):
    reference = [mean(block[base]) for block in blocks]
    candidate = [mean(block[edit]) for block in blocks]
    ratios = [post / pre for post, pre in zip(candidate, reference, strict=True)]
    noise = [abs(block[base][1] / block[base][0] - 1) for block in blocks]
    floor = max(median(noise), stdev(ratios))
    effect = median(ratios) - 1
    return dict(blocks=len(blocks), base_us=median(reference), edit_us=median(candidate),
                base_sd_us=stdev(reference), edit_sd_us=stdev(candidate), median_null_pct=100 * median(noise),
                paired_sd_pct=100 * stdev(ratios), floor_pct=100 * floor, measured_pct=100 * effect,
                resolved=abs(effect) > floor)


def locked_run(stage):
    check(stage in ('gate', 'measure'), 'wrong stage')
    binary = DATA / 'incumbent'
    host = HOST / 'libhipblaslt.so'
    header = [f'SOURCE {sha(HERE / "incumbent.cpp")}', f'BINARY {sha(binary)}', f'HOST {sha(host)}']
    for pattern, expected in OBJECTS.items():
        path, = SCOPED.glob(pattern)
        check(sha(path) == expected, 'unknown device library')
        header.append(f'OBJECT {pattern} {expected}')
    gate = None
    if stage == 'measure':
        gate = (DATA / 'gate.txt').read_bytes()
        read_local(gate)
        check(gate.startswith(('\n'.join(header) + '\n').encode()), 'different gate binaries')
    command = r'''
set -eu
rocm-smi --showuse >&2 || test -e /dev/dxg
test -e /dev/dxg
command -v fuser >/dev/null
if fuser -s /dev/dxg; then echo 'GPU device is in use' >&2; exit 3; fi
source "$1/bench/gfx1201/gpu_busy_check.sh"
gpu_busy_check 2>/dev/null || { echo 'GPU busy' >&2; exit 3; }
echo 'IDLE dxg 0'
sleep 1
exec "$2" "$3"
'''
    env = dict(PATH='/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin', HOME=os.environ['HOME'],
               HIPBLASLT_TENSILE_LIBPATH=str(SCOPED), LD_LIBRARY_PATH=str(HOST) + ':/opt/rocm/lib')
    path = DATA / (stage + '.txt')
    check(not path.exists(), 'refuse to overwrite an acquisition')
    result = subprocess.run([ROOT / 'orchestration/gpu-lock.sh', '-w', '5', 'bash', '-c', command,
                             'probe', ROOT, binary, stage], env=env, stdout=subprocess.PIPE, check=True)
    raw = ('\n'.join(header) + '\n').encode() + result.stdout
    read_local(raw, gate)
    with path.open('xb') as stream:
        stream.write(raw)
    print(stage, digest(raw))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest='command', required=True)
    local = subcommands.add_parser('local')
    local.add_argument('stage', choices=('gate', 'measure'))
    verify = subcommands.add_parser('verify')
    verify.add_argument('kind', choices=('local', 'service'))
    verify.add_argument('path', type=Path)
    args = parser.parse_args()
    if args.command == 'local':
        locked_run(args.stage)
    elif args.kind == 'local':
        gate = args.path.with_name('gate.txt').read_bytes()
        for key, blocks in read_local(args.path.read_bytes(), gate).items():
            print(key, contrast(blocks, 0, 1))
    else:
        blocks = read_service(args.path.read_bytes())
        for key in ('chain', 'pop'):
            print(key, contrast(blocks, key + '64', key + '128'))


if __name__ == '__main__':
    main()

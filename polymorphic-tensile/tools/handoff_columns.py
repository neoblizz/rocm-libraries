#!/usr/bin/env python3
"""Usage: python3 tools/handoff_columns.py [--logs LOG_DIR DEVICE_DIR] [--export]

Verify the committed E1g column receipts, optionally re-reading the private
TENSILE_DB=0x8040 logs. The immutable references are the ten original problems,
E1 launch words, full D digests and the seven index/UID/symbol triples from
the original AB kernel sidecar. Never treat the heuristic sentinel as an ID.
"""

import argparse
import csv
import hashlib
import io
from pathlib import Path
import re
import subprocess
import sys

from uso_col_parity import _ARG, _packet


PROJECT = Path(__file__).resolve().parents[1]
RECEIPTS = PROJECT / 'data/codex_handoff_columns_gfx1201.csv'
HEADER = 'cell,repeat,index,uid,word0,word1,groups,unequal_columns,nonfinite,d_hash,kernel_sha256'.split(',')
IDENTITIES = {
    '9468': ('497459868911618024', '9da55dc095a93497a347fbf890685daa082f1aa04c64de2d54b0d7b4017fb35e'),
    '1514': ('497460179227107863', 'bb5c56f54b50e0f5c7980be48ad0ff2425081a833515258185424f6315084445'),
    '7886': ('497459763579087223', '07c7bdc7cc8549fecf99c8ce7e4070a53e8c62b7eded622c3e3a34857bdec9b0'),
    '10132': ('366143595750346751', 'f54a9d29e400c28619b7af73f075d7f6f93e43dce639e805c331948ba7fa34b0'),
    '10475': ('366143595458132998', 'c5473801e001671914e287744b3d5bec5ebcb941e47068e19eb77c7e48d87314'),
    '10555': ('366143595390346780', 'ab463087cc2ddf1ea05045d7e27a6178fe164c73cf559fa0eefb5f256f7d0403'),
    '10614': ('366143595353297052', '15c54f54754d4b41f1a4cbc2017cc29a34337c542733642942aca03b43b7e3f6'),
}
IMAGES = {
    '9468': 'F8F8_SF8_HA_Bias_SAB_SCD_SAV_UA_Type_F8S',
    '1514': 'B8B8_SB8_HA_Bias_SAB_SCD_SAV_UA_Type_B8S',
    '7886': 'F8B8_SF8B8_HA_Bias_SAB_SCD_SAV_UA_Type_F8S',
}


def source(path):
    text = subprocess.check_output(['git', 'show', f'db6dd744142:polymorphic-tensile/{path}'],
                                   cwd=PROJECT, text=True)
    return list(csv.DictReader(io.StringIO(text), strict=True))


def require(ok, label):
    if not ok:
        raise ValueError(label)


def reference():
    cells = source('bench/gfx1201/results/uso_col_parity_cells_gfx1201.csv')
    times = source('data/uso_col_parity_inproc_summary_gfx1201.csv')
    records = source('data/uso_col_parity_ab_summary_gfx1201.csv')
    gates = {record['cell']: record for record in records}
    require(len(cells) == len(gates) == len(records) == 10, 'wrong plan or duplicate gate')
    for cell, timing in zip(cells, times, strict=True):
        name = cell['name']
        gate = gates.pop(name)
        require(name == timing['cell'] and gate['gate_e1'] == '1/1'
                and gate['word_e1'] == timing['word_e1'], name)
        index = timing['solution']
        require(cell['solution_index'] == ('-1' if name == 'gate128' else index), name)
        uid, symbol = IDENTITIES[index]
        tiles = {'9468': 128, '1514': 128, '7886': 128, '10132': int(cell['tokens']) // 16,
                 '10475': 224, '10555': int(cell['N_out']) // 64, '10614': 32}[index]
        for repeat in range(1, 4):
            yield cell, [name, str(repeat), index, uid, timing['word_e1'], '0x08010008',
                         str(tiles), '0', '0', gate['digest_e1'], symbol]


def check_objects(lines, device, index):
    loads = [line.removeprefix('loaded code object ') for line in lines
             if line.startswith('loaded code object ')]
    family = IMAGES.get(index, 'HH_HH_HA_Bias_SAB_SCD_SAV_UA_Type_HH')
    require(loads == [str(device / 'Kernels.so-000-gfx1201.hsaco'),
                      str(device / f'TensileLibrary_{family}_HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx1201.co')],
            f'{index}: unexpected code objects')


def check_layout(packet, index, rows, depth):
    local = 256 if index == '10555' else 128
    fixed = ['OCCUPANCY: 2', 'WGM: 8, WGMXCC: 1, WGMXCCCHUNK: 0, WGMXCCSPLITK: 0',
             'PureGemmArgBit: 0 (capability 0)']
    require([line for line in packet if line.startswith(('OCCUPANCY:', 'WGM:', 'PureGemmArgBit:'))] == fixed
            and any(line.startswith(f' l({local},') for line in packet), f'{index}: launch layout')
    names = ('gemm_count internalArgs internalArgs1 numWorkGroups size_0 size_1 size_2 size_3 '
             'a b strideA1 strideA2 strideB1 strideB2 alpha beta d c strideD1 strideD2 strideC1 strideC2 ').split()
    has_esm = index not in ('10555', '10614')
    if has_esm:
        names.append('ESMRuntimeSupported')
    names.extend(('scaleA scaleB scaleC scaleD scaleAlphaVec bias bias_type strideBias activation_0 '
                  'activation_1 activationType batchOffsetD batchOffsetC batchOffsetA batchOffsetB').split())
    args = [_ARG.fullmatch(line) for line in packet if line.startswith('[')]
    require(all(args) and [arg[3] for arg in args] == names, f'{index}: wrong argument list')
    offset = 0
    values = {'strideA1': depth, 'strideB1': depth, 'strideD1': rows, 'strideC1': rows,
              'internalArgs1': '134283272'}
    addresses = {}
    for arg in args:
        name = arg[3]
        width = 8 if name in ('a', 'b', 'c', 'd', 'bias') or name.startswith(('scale', 'batchOffset')) else 4
        payload = bytes.fromhex(arg[4])
        require((arg[1], arg[2], len(payload)) == (str(offset), str(offset + width - 1), width),
                f'{index}: wrong ABI extent for {name}')
        offset += width
        raw = int.from_bytes(payload, 'little')
        if name in ('a', 'b', 'c', 'd'):
            require(raw and arg[5] == hex(raw), f'{index}: invalid pointer')
            addresses[name] = raw
        elif name == 'alpha':
            require(arg[5] == '0.000976562', f'{index}: alpha')
        elif name in values or int(arg[1]) >= 32:
            require(arg[5] == str(raw) == values.get(name, '0'), f'{index}: wrong {name}')
    require(offset == (208 if has_esm else 204), f'{index}: wrong packet length')
    require(addresses['c'] == addresses['d'] and len(set(addresses.values())) == 3, f'{index}: pointer alias')


def log_rows(directory, device):
    for cell, expected in reference():
        name, repeat, index = expected[:3]
        if repeat == '1':
            path = directory / name
            require(path.with_suffix('.err').read_text().splitlines() in (
                [], ['Warning: Resource leak detected by SharedSignalPool, 2 Signals leaked.']), name)
            lines = path.read_text().splitlines()
            check_objects(lines, device, index)
            cursor = 0
        end = next((pos for pos in range(cursor, len(lines)) if lines[pos].startswith('COLUMNS ')), len(lines))
        require(end + 3 <= len(lines), f'{name}: missing repeat {repeat}')
        packet = lines[cursor:end]
        identity, finite, result = lines[end:end + 3]
        cursor = end + 3
        match = re.fullmatch(r'COLUMNS index=(\d+) uid=(\d+) repeat=(\d+) unequal=(\d+)', identity)
        require(match and match[1] == index and match[3] == repeat, f'{name}: launch identity')
        require(finite == f'NONFINITE {index} 0', f'{name}: nonfinite')
        rows, cols, depth = cell['N_out'], cell['tokens'], cell['K']
        algo = re.fullmatch(rf'ALGO {index} 1 of {cols} first_diff=-1 hash=([0-9a-f]{{16}}) name=(\S+)', result)
        require(algo, f'{name}: invalid column gate')
        symbol = hashlib.sha256(algo[2].encode()).hexdigest()
        word, errors = _packet(packet, name, dict(M=rows, N=cols, K=depth), algo[2], int(expected[6]))
        require(not errors, errors)
        check_layout(packet, index, rows, depth)
        if repeat == '3':
            dtype = '/'.join(cell[key].removesuffix('_r') for key in ('a_type', 'b_type', 'd_type'))
            require(lines[cursor:] == [f'SUMMARY mode=col dtype={dtype} layout=TN uso=2 fill=wide '
                    f'M={rows} K={depth} N={cols} ran=1 uniform=1 nonuniform=0 refused=0 alpha=0.0009765625'],
                    f'{name}: wrong problem or incomplete run')
        yield [name, match[3], match[1], match[2], word, '0x08010008', expected[6], match[4], '0', algo[1], symbol]


def verify(rows):
    for row, (_, expected) in zip(rows, reference(), strict=True):
        require(row == expected, f'{expected[0]}: incorrect receipt for repeat {expected[1]}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--logs', nargs=2, type=Path, metavar=('LOG_DIR', 'DEVICE_DIR'))
    parser.add_argument('--export', action='store_true', help='emit checked raw log receipts as CSV')
    options = parser.parse_args()
    if options.export and not options.logs:
        parser.error('--export requires --logs')
    if options.logs:
        rows = list(log_rows(*options.logs))
        verify(rows)
        if options.export:
            csv.writer(sys.stdout, lineterminator='\n').writerows([HEADER, *rows])
            return
    with RECEIPTS.open(newline='') as stream:
        table = csv.reader(stream, strict=True)
        require(next(table) == HEADER, 'wrong receipt schema')
        verify(table)
    print('10/10 E1g cells, 30/30 receipts: exact columns, finite, expected pin, words and full D digest')


if __name__ == '__main__':
    main()

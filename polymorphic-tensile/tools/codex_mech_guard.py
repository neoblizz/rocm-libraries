#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_guard.py  # CPU only; review R8 supplemental checks."""

from math import isfinite

from codex_mech import require
from codex_mech_graph import OUT
import codex_mech_remote as acquisition


DEVICE = [
    'hipBLASLt version: 100501', 'hipBLASLt git version: ',
    'Query device success: there are 1 devices. (Target device ID is 0)',
    'Device ID 0 : AMD Radeon Graphics gfx942:sramecc+:xnack- (PCI Chip ID: (not available))',
    'with 206.1 GB memory, max. SCLK 2100 MHz, max. MCLK 1300 MHz, compute capability 9.4',
    'maxGridDimX 2147483647, sharedMemPerBlock 65.5 KB, maxThreadsPerBlock 1024, warpSize 64', '',
]
HEADER = ('transA,transB,grouped_gemm,batch_count,m,n,k,alpha,lda,stride_a,beta,ldb,stride_b,ldc,'
          'stride_c,ldd,stride_d,a_type,b_type,c_type,d_type,compute_type,scaleA,scaleB,scaleC,scaleD,'
          'amaxD,swizzle_a,swizzle_b,activation_type,bias_vector,bias_type,aux_type,rotating_buffer,'
          'flush,use_gpu_timer,hipblaslt-Gflops,hipblaslt-GB/s,us')
VALIDATION = ',CPU-Gflops,CPU-us,norm_error,atol,rtol'


def extra(raw, validation):
    head, *calls, _ = [acquisition.decode(line) for line in raw.decode('ascii').splitlines()]
    require(acquisition.encode(head['context']) == acquisition.encode(acquisition.context()), 'typed context')
    header = HEADER + (VALIDATION if validation else '')
    for slot, call in zip(acquisition.slots(validation), calls, strict=True):
        lines = call['stdout'].splitlines()
        size, blocks = (161, 4) if slot[0] == 'W' else (80, 7)
        count = '1 (Capped to max iters: 1)' if validation else str(blocks)
        rotation = f'Rotating buffer 512 MiB. Needed Size: {size} MiB. Needed block count: {count}'
        require(len(lines) == 15 and lines[:10] == DEVICE + [rotation, 'Is supported 1 / Total solutions: 1',
                                                              '[0]:' + header], 'device, support, rotation or schema')
        row = dict(zip(header.split(','), lines[10].strip().split(','), strict=True))
        require(all(row[key] == '0' for key in ('scaleA', 'scaleB', 'scaleC', 'scaleD', 'amaxD', 'bias_vector'))
                and row['bias_type'] == row['aux_type'] == 'f8_fnuz_r', 'unexpected epilogue')
        bandwidth = float(row['hipblaslt-GB/s'])
        require(isfinite(bandwidth) and bandwidth > 0, 'invalid bandwidth')


def read(raw, gate=None):
    data = acquisition.read(raw, gate)
    if gate is not None:
        extra(gate, True)
    extra(raw, gate is None)
    return data


if __name__ == '__main__':
    read((OUT / 'sk-measure.jsonl').read_bytes(), (OUT / 'sk-gate.jsonl').read_bytes())
    print('supplemental validation passed')

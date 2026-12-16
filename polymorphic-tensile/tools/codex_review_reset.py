#!/usr/bin/env python3
"""Usage: codex_review_reset.py BEFORE_DIR AFTER_DIR (CPU, compares saved preference replays)."""

import argparse
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import re

import numpy as np

from codex_review_queue import require


SYMBOL = '72f43b314e54497ca083294d65ae45aaac90b5ad7e3cf2309df2f4007d795e18'
INPUTS = {'row': 'd9042ec0addc4383 49ead623d178b77a', 'col': '6367869ea0d027eb 56eadfd0356efd83'}
ARGS = ('gemm_count internalArgs internalArgs1 numWorkGroups size_0 size_1 size_2 size_3 a b strideA1 strideA2 '
        'strideB1 strideB2 alpha beta d c strideD1 strideD2 strideC1 strideC2 ESMRuntimeSupported scaleA scaleB '
        'scaleC scaleD scaleAlphaVec bias bias_type strideBias activation_0 activation_1 activationType batchOffsetD '
        'batchOffsetC batchOffsetA batchOffsetB').split()
POINTERS = {'a', 'b', 'c', 'd'}
WIDE = POINTERS | {'scaleA', 'scaleB', 'scaleC', 'scaleD', 'scaleAlphaVec', 'bias',
                   'batchOffsetA', 'batchOffsetB', 'batchOffsetC', 'batchOffsetD'}


@lru_cache(maxsize=16)
def fnv(buffer):
    result = 1469598103934665603
    for byte in buffer:
        result = ((result ^ byte) * 1099511628211) & 0xffffffffffffffff
    return f'{result:016x}'


def arguments(frame, word):
    require(frame.count(' l(128, 1, 1) x g(128, 1, 1) = (16384, 1, 1)') == 1, 'grid')
    expected = dict(gemm_count=1, internalArgs=word, internalArgs1=0x08010008, numWorkGroups=128, size_0=4096,
                    size_1=128, size_2=1, size_3=4096, strideA1=4096, strideB1=4096, strideC1=4096,
                    strideD1=4096, alpha=0x3f800000)
    offset = 0
    addresses = {}
    lines = [line for line in frame.splitlines() if line.startswith('[')]
    for key, line in zip(ARGS, lines, strict=True):
        width = 8 if key in WIDE else 4
        prefix = f'[{offset}..{offset + width - 1}] {key}: '
        require(line.startswith(prefix), key)
        raw, _ = line.removeprefix(prefix).split(' (', 1)
        data = bytes.fromhex(raw)
        value = int.from_bytes(data, 'little')
        require(len(data) == width, key)
        if key in POINTERS:
            addresses[key] = value
        else:
            require(value == expected.get(key, 0), (key, value))
        offset += width
    require(offset == 208 and all(addresses.values()) and len(set(addresses.values())) == 3 and
            addresses['c'] == addresses['d'], 'argument frame')
    return addresses


def verify(stem, mode, axis, fixed):
    log = stem.with_suffix('.log').read_text()
    require(re.findall(r'^INPUT (.*)$', log, re.M) == [INPUTS[axis]], 'input')
    require(re.findall(r'^SUMMARY .*$', log, re.M) == [
        f'SUMMARY mode={axis} dtype=f16/f16/f16 layout=TN uso=1 fill=narrow M=4096 K=4096 N=128 '
        'ran=1 uniform=1 nonuniform=0 refused=0'], 'first repeat summary')
    kernel = re.search(r'^Kernel (\S+)$', log, re.M)[1]
    require(sha256(kernel.encode()).hexdigest() == SYMBOL, 'wrong emitted kernel')
    stages = log.split('\nLOOKUP ')[1:]
    require(len(stages) == 4 and log.count('\nKernel ') == 12 and log.count('\nALGO') == 12, 'count')
    outputs = np.fromfile(stem.with_suffix('.bin'), dtype='<u2').reshape(4, 3, 128, 4096)
    require(np.isfinite(outputs.view('<f2')).all() and (outputs == outputs[:, :1]).all(), 'finite prefills')
    pinned = None
    for stage, (section, preference) in enumerate(zip(stages, (-1, mode, -1, 1), strict=True)):
        require(section.startswith(f'pref={preference} pick=10613 pin=10613 uid=366143595342083825 ws=0\n'), 'lookup')
        require(re.findall(r'^Running kernel: (\S+)', section, re.M) == [kernel], 'initialization')
        override = stage == 1 or (stage == 2 and not fixed)
        stagger, shift = (32, 1) if override else (0, 0)
        require(re.findall(r'^StaggerUMapping: .*$', section, re.M) ==
                [f'StaggerUMapping: 0, StaggerU: {stagger}, StaggerUStrideShift: {shift}'], 'stagger')
        output = outputs[stage, 0]
        vectors = output.T if axis == 'row' else output
        require(np.any(output & 0x7fff), 'zero output')
        unequal = vectors != vectors[0]
        count = int(np.count_nonzero(unequal))
        require(count == (384 if override and axis == 'row' else 0), (stem.name, stage, count))
        first = int(np.where(unequal.any(axis=1))[0][0]) if count else -1
        distinct = len({vector.tobytes() for vector in vectors})
        line = (f'ALGO 10613 {distinct} of {len(vectors)} first_diff={first} hash={fnv(output.tobytes())} '
                f'col0={fnv(vectors[0].tobytes())} name={kernel}')
        frames = section.split('\nKernel ')[1:]
        require(len(frames) == 3, 'missing or extra launch')
        for frame in frames:
            require(frame.startswith(kernel + '\n') and re.findall(r'^ALGO .*$', frame, re.M) == [line], 'ALGO vs D')
            pointers = arguments(frame, 0x01200001 if override else 1)
            if pinned is None:
                pinned = pointers
            require(pointers == pinned, 'unexpected pointer change')
    data = [stage[0].tobytes() for stage in outputs]
    require(data[0] == data[3] != data[1] and data[2] == data[0 if fixed else 1], 'stage identity')
    return data[0], data[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    args = parser.parse_args()
    fingerprints = [(path / 'host.sha256').read_text().strip() for path in (args.before, args.after)]
    require(len(set(fingerprints)) == 2 and all(re.fullmatch('[0-9a-f]{64}', value) for value in fingerprints), 'hosts')
    for axis in ('row', 'col'):
        baseline = None
        for mode in (0, 2):
            for fixed, root in enumerate((args.before, args.after)):
                controls = verify(root / f'{mode}_{axis}', mode, axis, fixed)
                if baseline is None:
                    baseline = controls
                require(baseline == controls, 'change outside reset')
        print(axis, '48 frames; unchanged fresh and override D:', *map(fnv, baseline), 'both resets restored')


if __name__ == '__main__':
    main()

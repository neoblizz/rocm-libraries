#!/usr/bin/env python3
"""Usage: from polymorphic-tensile, PYTHONPATH=tools:tools/demand python3 -B -m chanphase.build DIR (CPU only)."""

import os
from pathlib import Path
import subprocess
import sys

from graph_origami.evidence import ROOT, require, sha, verified


PRIOR = 'f3f0086ffe6d62b6e04576328a3266cfc38f5f80'
KERNEL = 'tools/usotail/reader.cpp'
HOST = ('tools/chanphase/operands.hpp', 'tools/chanphase/driver.cpp')


def source(previous):
    prefix, _ = previous.split(b'int main(int argc, char** argv)\n')
    return prefix + b'\n'.join((ROOT / name).read_bytes() for name in HOST)


def build(target):
    target.mkdir(parents=True)
    prior = verified(KERNEL, PRIOR)
    code = source(prior)
    compile_args = ['/opt/rocm/bin/hipcc', '--offload-arch=gfx942', '-std=c++17', '-O3']
    env = dict(os.environ, HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='-1')
    assembly = []
    for name, data in [('prior', prior), ('frame', code)]:
        (target / f'{name}.cpp').write_bytes(data)
        subprocess.run([*compile_args, '--cuda-device-only', '-S', f'{name}.cpp', '-o', f'{name}.s'],
                       check=True, cwd=target, env=env)
        lines = (target / f'{name}.s').read_bytes().splitlines(keepends=True)
        start = next(index for index, line in enumerate(lines) if line.startswith(b'usotail_map:'))
        end = next(index for index, line in enumerate(lines[start:], start) if b's_endpgm' in line)
        assembly.append(b''.join(lines[start:end + 1]))
    require(assembly[0] == assembly[1] and b'global_load_dword' in assembly[0] and b's_waitcnt' in assembly[0],
            'reader assembly changed')
    subprocess.run([*compile_args, 'frame.cpp', '-lrocprofiler-sdk', '-o', 'frame'], check=True, cwd=target, env=env)
    print('source', sha(code), 'kernel', sha(assembly[0]), 'frame', sha((target / 'frame').read_bytes()))


if __name__ == '__main__':
    build(Path(sys.argv[1]))

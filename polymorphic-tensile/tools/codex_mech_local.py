#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_local.py build|gate|measure|check.

Specialize the existing packet-level probe without modifying its frozen source.
Only gate and measure launch kernels; they hold the workstation lock.
"""

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess

from codex_graph2_probe import Trace, duration, exact_digest, integer
from codex_mech import LOCAL, require


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'graph/codex-mech'
DATA = Path.home() / 'pt-data/codex-mech'
BUILD = Path.home() / 'pt-build/gfx1201/release'
LIB = BUILD / 'Tensile/library/gfx1201'
SOLUTION = 'TensileLibrary_HH_HH_HA_Bias_SAB_SCD_SAV_UA_Type_HH_HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx1201'
PIN = 10424
UID = 366143595504560442
SYMBOL = 'd382d4ae0ed98c354156735b62b3af48ec33cd68c65efc0469a0ae9ac30270d2'
POST = 'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU2_VW4'
LIBRARIES = {
    'library/libhipblaslt.so': 'f6710f9044e502b846c8d9061785e512b24d100dd4e8c957cf36ebe63f2730df',
    'tensilelite/libtensilelite-host.so': '83b9879ee66a53d831866deb9bd9e7e8417e0e985dfb1ccf68e6b9bb75c4afed',
}
OBJECTS = {
    SOLUTION + '.dat.zlib': '7593553bb5c5bb531f8ee070618b51bc84565165f3e5b5b265fd3e6ee9a06dbb',
    SOLUTION + '.co': 'a286063879b591c1c37663c1fc8cc9b3df67226da1cd3cd58cb5ce98b967d435',
    'Kernels.so-000-gfx1201.hsaco': 'baed2782f4945b78113c1f387f2107910a4b2bf3aca1bfad73692bfed51f8b6b',
    'TensileLibrary_lazy_gfx1201.dat.zlib': '5a4ad2a0db31033402c8156cd9284db576708b4a9dd3a9e97a147492ea6d9795',
    'TensileLiteLibrary_lazy_gfx1201_Mapping.dat.zlib': 'bb1725dec4575599258e7cfa6b4cc63bc5475c020c615aed3399b9f0bc98db4a',
    'TensileLiteLibrary_lazy_gfx1201_UidMapping.dat.zlib': '5fdbcf83938a2ec4ace2225df24918aac374948c9ebadb01f027a9553db87c72',
}
SOURCE = ROOT / 'tools/codex_graph2_device/incumbent.cpp'
PATCH = ROOT / 'tools/codex_mech_incumbent.patch'
PROGRAM = DATA / 'local.cpp'
BINARY = DATA / 'local'
ENV = dict(HOME=os.environ['HOME'], PATH='/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin',
           HIPBLASLT_TENSILE_LIBPATH=str(LIB),
           LD_LIBRARY_PATH=f'{BUILD}/library:{BUILD}/tensilelite:/opt/rocm/lib')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def specialize():
    require(sha(SOURCE.read_bytes()) == '3cd4ecf4273a07e494bafe44e56de8378c9de90bffd7a2ea668093cf98d1dd42',
            'unrecognized parent probe')
    return subprocess.check_output(['patch', '--batch', '--silent', '--fuzz=0', '-o', '-', SOURCE, PATCH])


def build():
    DATA.mkdir(parents=True, exist_ok=True)
    PROGRAM.write_bytes(specialize())
    subprocess.run(['hipcc', '--offload-arch=gfx1201', '-O3', '-std=c++20', '-Wl,--export-dynamic',
                    '-I', ROOT.parent / 'projects/hipblaslt/library/include', '-I', '/opt/rocm/include',
                    PROGRAM, '-L', BUILD / 'library', '-lhipblaslt', '-ldl', '-lcrypto', '-o', BINARY],
                   env=ENV, check=True)
    print('SOURCE', sha(PROGRAM.read_bytes()), 'BINARY', sha(BINARY.read_bytes()))


def read(raw, gate=None):
    trace = Trace(raw)
    trace.take(0, 'SOURCE', sha(specialize()))
    trace.digest('BINARY')
    for name, digest in (LIBRARIES | OBJECTS).items():
        trace.take(0, 'OBJECT', name, digest)
    trace.take(0, 'IDLE', 'dxg', 0)
    trace.take(0, 'DEVICE', 'gfx1201', 32, 70226015, 70226015, 2520000)
    for arm, parts in enumerate((1, 2)):
        trace.take(0, 'BIND', 'R', arm, LOCAL.rows, LOCAL.cols, LOCAL.depth, PIN, UID, SYMBOL,
                   parts, parts, LOCAL.tiles * parts, 8 * LOCAL.rows * LOCAL.cols if arm else 0,
                   POST if arm else 'direct')
    total = LOCAL.rows * LOCAL.cols
    reference = exact_digest(LOCAL.rows, LOCAL.cols, LOCAL.depth)
    zero = sha(bytes(2 * total))
    for pattern in ('exact', 'rows', 'cols'):
        for arm in (0, 1):
            extent = total if pattern == 'exact' else LOCAL.rows if pattern == 'rows' else LOCAL.cols
            before = None
            for trial in (0, 1):
                fields = trace.take(3, 'GATE', 'R', arm, pattern, trial)
                valid, errors, digest = fields
                require(0 < integer(valid) <= total and not integer(valid) % extent and errors == '0',
                        'incorrect or unwritten output')
                require(re.fullmatch('[0-9a-f]{64}', digest), 'malformed validation digest')
                require(digest != zero and (digest == reference) == (pattern == 'exact'),
                        'digest contradicts nonzero count or reference pattern')
                if trial:
                    require(fields == before, 'changing output')
                before = fields
    counts = [6, 6]
    data = []
    if gate is not None:
        read(gate)
        require(raw.split(b'SLOT ', 1)[0] == gate.split(b'END R ', 1)[0], 'gate/timing mismatch')
        for block in range(7):
            slots = [[], []]
            for position in range(4):
                arm = int(position in (1, 2)) ^ (block % 2)
                counts[arm] += 52
                value, = trace.take(1, 'SLOT', 'R', block, position, arm, 48, counts[arm], arm * counts[arm])
                slots[arm].append(duration(value, 48))
            data.append(slots)
    trace.take(0, 'END', 'R', counts[0], 0, counts[1], counts[1])
    trace.take(0, 'IDLE', 'dxg', 0)
    trace.end()
    return data


def run(stage):
    require(stage in ('gate', 'measure'), 'unknown stage')
    require(specialize() == PROGRAM.read_bytes(), 'stale probe')
    headers = [f'SOURCE {sha(PROGRAM.read_bytes())}', f'BINARY {sha(BINARY.read_bytes())}']
    links = subprocess.check_output(['ldd', BINARY], env=ENV, text=True)
    for directory, files in ((BUILD, LIBRARIES), (LIB, OBJECTS)):
        for name, digest in files.items():
            path = directory / name
            if directory == BUILD:
                targets = [row.split()[2] for row in links.splitlines() if row.strip().startswith(path.name + '.')]
                require(len(targets) == 1 and Path(targets[0]).samefile(path), 'wrong linked library')
            require(sha(path.read_bytes()) == digest, 'object provenance: ' + name)
            headers.append(f'OBJECT {name} {digest}')
    prefix = ('\n'.join(headers) + '\n').encode()
    gate = None
    if stage == 'measure':
        gate = (DATA / 'gate.txt').read_bytes()
        read(gate)
        require(gate.startswith(prefix), 'changed build after gate')
    target = DATA / f'{stage}.txt'
    require(not target.exists(), 'do not overwrite evidence')
    command = r'''
set -eu
rocm-smi --showuse >&2 || test -e /dev/dxg
test -e /dev/dxg
command -v fuser >/dev/null
source "$1/bench/gfx1201/gpu_busy_check.sh"
idle() {
    if fuser -s /dev/dxg; then echo 'device busy' >&2; exit 3; fi
    gpu_busy_check 2>/dev/null || { echo 'GPU workload running' >&2; exit 3; }
    echo 'IDLE dxg 0'
}
idle
sleep 1
"$2" "$3"
sleep 1
idle
'''
    result = subprocess.run([ROOT / 'orchestration/gpu-lock.sh', '-w', '5', 'bash', '-c', command,
                             'local', ROOT, BINARY, stage], env=ENV, check=True, stdout=subprocess.PIPE)
    raw = prefix + result.stdout
    with target.open('xb') as stream:
        stream.write(raw)
    read(raw, gate)
    print(stage, sha(raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['build', 'gate', 'measure', 'check'])
    action = parser.parse_args().stage
    if action == 'build':
        build()
    elif action == 'check':
        print('validated blocks:', len(read((OUT / 'measure.txt').read_bytes(), (OUT / 'gate.txt').read_bytes())))
    else:
        run(action)

#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/device.py build | gate|measure|check id|cap|pairs|under|full.

Only gate and measure touch the GPU, once per short batch under the workstation lock.
"""

import argparse
from datetime import datetime, timezone
from functools import cache
import re
import subprocess

from panel import (CASES, DATA, EDITS, HERE, OUT, ROOT, blob, digest, document, encode, load,
                   publish, release_pins, require)
from identify import BLOCKS, ID_CASES
from model import PRIORS
from topology import binding
from abi import ABI, read_abi

from codex_graph2_probe import Trace, duration, exact_digest, integer
from codex_mech_local import BUILD, ENV, LIB, LIBRARIES, OBJECTS, SOURCE


PRIOR_COMMIT = '00d4a3b0861a891f022141c8b7192545ef886eb8'
FROZEN = EDITS / 'codex-struct-frozen.json'
RAW = OUT / 'raw'
BUILD_RECORD = OUT / 'build.json'
PROGRAM = DATA / 'probe.cpp'
BINARY = DATA / 'probe'
PATCH = HERE / 'probe.patch'
BATCHES = {'id': ID_CASES, 'cap': ('C1', 'C2', 'C3', 'C4', 'C5', 'C6'),
           'pairs': ('K1s', 'K1l', 'K2l', 'K2s', 'K3s', 'K3l'),
           'under': ('U1', 'U2', 'U3', 'U4'), 'full': ('F1', 'F2', 'F3', 'F4', 'F5', 'F6')}
HOST = 'gfx1201'
DEVICE = (32, 70226015, 70226015, 2520000)


def committed(path, revision):
    raw = path.read_bytes()
    require(raw == blob(revision, path.relative_to(ROOT)), 'changed ' + path.name)
    return raw


def priors():
    for name in ('model.py', 'identify.py'):
        committed(HERE / name, PRIOR_COMMIT)
    return load(committed(PRIORS, PRIOR_COMMIT))


def post_name(parts):
    if parts == 1:
        return 'direct'
    return f'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU{parts}_VW4'


def plan():
    pins = binding()
    sizes = load(ABI.read_bytes())['sizes']
    forecasts = priors()['predictions']
    names = [name for batch in BATCHES.values() for name in batch]
    require(names == [case.name for case in CASES if case.role != 'design'], 'batch mismatch')
    records = []
    for case in CASES:
        if case.role == 'design':
            continue
        batch, = [label for label, members in BATCHES.items() if case.name in members]
        pin = pins[case.index]
        layout = sizes[str(pin.index)]
        require(layout['symbol_sha256'] == pin.symbol_sha256 and layout['packed'] in (204, 208), 'packet ABI')
        tiles = (case.rows // pin.height) * (case.cols // pin.width)
        words = tuple(arm['word'] for arm in forecasts[case.name]['arms'])
        require(words == ((0x02200001, 0x02020001) if case.cap else (1, case.parts)), 'forecast packet')
        records.append(f'{{"{batch}", "{case.name}", {case.rows}, {case.cols}, {case.depth}, {case.parts}, '
                       f'{tiles}, {32 * pin.waves}, {layout["packed"]}, {case.index}, {pin.uid}ULL, "{pin.symbol_sha256}", '
                       f'"{post_name(case.parts)}", {{{words[0]}, {words[1]}}}}},')
    return '\n    '.join(records).encode()


def specialize():
    require(digest(SOURCE.read_bytes()) == '3cd4ecf4273a07e494bafe44e56de8378c9de90bffd7a2ea668093cf98d1dd42',
            'changed parent probe')
    source = subprocess.check_output(['patch', '--batch', '--silent', '--fuzz=0', '-o', '-', SOURCE, PATCH])
    require(source.count(b'@PANEL@') == 1, 'probe template')
    return source.replace(b'@PANEL@', plan())


def runtime():
    require(PROGRAM.read_bytes() == specialize(), 'stale probe source')
    links = subprocess.check_output(['ldd', BINARY], env=ENV, text=True)
    for directory, files in ((BUILD, LIBRARIES), (LIB, OBJECTS)):
        for name, expected in files.items():
            path = directory / name
            if directory == BUILD:
                target, = [line.split()[2] for line in links.splitlines() if line.strip().startswith(path.name + '.')]
                require(path.samefile(target), 'wrong library path')
            require(digest(path.read_bytes()) == expected, 'wrong binary: ' + name)
    return dict(probe=digest(PROGRAM.read_bytes()), binary=digest(BINARY.read_bytes()),
                objects=LIBRARIES | OBJECTS, plan=digest(plan()), parent=digest(SOURCE.read_bytes()),
                patch=digest(PATCH.read_bytes()), abi=digest(ABI.read_bytes()), prior_commit=PRIOR_COMMIT)


def build():
    publish(ABI, read_abi(), False)
    require(document(release_pins(), release=True)['pins'] == [vars(pin) for pin in binding().values()],
            'wrong release')
    DATA.mkdir(parents=True, exist_ok=True)
    PROGRAM.write_bytes(specialize())
    subprocess.run(['hipcc', '--offload-arch=gfx1201', '-O3', '-std=c++20', '-Wl,--export-dynamic',
                    '-I', ROOT.parent / 'projects/hipblaslt/library/include', '-I', '/opt/rocm/include',
                    PROGRAM, '-L', BUILD / 'library', '-lhipblaslt', '-ldl', '-lcrypto', '-o', BINARY],
                   env=ENV, check=True)
    unlaunched = not any(RAW.glob('*.txt')) and not any(DATA.glob('*-gate.txt'))
    publish(BUILD_RECORD, runtime(), unlaunched)


@cache
def reference(rows, cols, depth):
    total = sum((1 + int(inner % 101 < 33)) * (1 + int(inner % 103 < 29)) for inner in range(depth))
    require(35 * total < 2**24, 'unrepresentable exact accumulation')
    return exact_digest(rows, cols, total)


def gate_rows(trace, case):
    total = case.rows * case.cols
    exact = reference(case.rows, case.cols, case.depth)
    forbidden = {digest(bytes(2 * total)), digest(b'\x55' * (2 * total))}
    patterns = ('exact', 'cols') if case.cap else ('exact', 'rows', 'cols')
    for pattern in patterns:
        extent = {'exact': total, 'rows': case.rows, 'cols': case.cols}[pattern]
        for arm in (0, 1):
            trials = [trace.take(3, 'GATE', case.name, arm, pattern, trial) for trial in (0, 1)]
            require(trials[0] == trials[1], 'changing gate')
            valid, errors, checksum = trials[0]
            require(0 < integer(valid) <= total and not integer(valid) % extent and errors == '0', 'invalid output')
            require(re.fullmatch('[0-9a-f]{64}', checksum) and checksum not in forbidden and
                    (checksum == exact) == (pattern == 'exact'), 'bad reference, prefill or digest')
    return len(patterns) * 2


def fixed_records(raw):
    return [line for line in raw.splitlines()[1:] if not line.startswith((b'SLOT ', b'END '))]


def read(raw, batch, build_info, gate=None):
    require(batch in BATCHES, 'unknown batch')
    require(encode(build_info) == BUILD_RECORD.read_bytes(), 'build manifest mismatch')
    trace = Trace(raw)
    stage = 'gate' if gate is None else 'measure'
    commit, stamp = trace.take(2, 'RUN', batch, stage)
    require(re.fullmatch('[a-f0-9]{40}', commit) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00', stamp),
            'missing acquisition provenance')
    start = datetime.fromisoformat(stamp)
    if gate is not None:
        validation = read(gate, batch, build_info)
        require(validation['commit'] == commit and start > datetime.fromisoformat(validation['start']) and
                fixed_records(raw) == fixed_records(gate), 'gate/timing mismatch')
    trace.take(0, 'BUILD', digest(encode(build_info)), build_info['probe'], build_info['binary'])
    trace.take(0, 'IDLE', 'dxg', 0)
    trace.take(0, 'DEVICE', HOST, *DEVICE)
    pins, series = binding(), {}
    packed = load(ABI.read_bytes())['sizes']
    cases = {case.name: case for case in CASES}
    for name in BATCHES[batch]:
        case = cases[name]
        pin = pins[case.index]
        tiles = (case.rows // pin.height) * (case.cols // pin.width)
        for arm, parts in enumerate((1, case.parts)):
            storage = 4 * case.rows * case.cols * parts if parts > 1 else 0
            native = 0x22200001 if case.cap else parts
            word = (0x02200001, 0x02020001)[arm] if case.cap else parts
            trace.take(0, 'BIND', name, arm, case.rows, case.cols, case.depth, pin.index, pin.uid,
                       pin.symbol_sha256, parts, native, word, tiles * parts, 32 * pin.waves,
                       packed[str(pin.index)]['packed'], storage, post_name(parts))
        initial = gate_rows(trace, case)
        counts = [initial, initial]
        series[name] = []
        if gate is not None:
            for block in range(BLOCKS):
                slots = [[], []]
                for position in range(4):
                    arm = int(position in (1, 2)) ^ (block % 2)
                    counts[arm] += 52
                    post = counts[arm] if arm and not case.cap else 0
                    value, = trace.take(1, 'SLOT', name, block, position, arm, 48, counts[arm], post)
                    slots[arm].append(duration(value, 48))
                series[name].append(slots)
        trace.take(0, 'END', name, counts[0], 0, counts[1], 0 if case.cap else counts[1])
    trace.take(0, 'IDLE', 'dxg', 0)
    trace.end()
    return dict(commit=commit, start=stamp, series=series)


def archived(batch, revision):
    gate, timed = [committed(RAW / f'{batch}-{stage}.txt', revision) for stage in ('gate', 'measure')]
    build_info = load(committed(BUILD_RECORD, revision))
    require(build_info['probe'] == digest(specialize()) and build_info['plan'] == digest(plan()) and
            build_info['objects'] == LIBRARIES | OBJECTS, 'inconsistent binary manifest')
    receipt = read(timed, batch, build_info, gate)
    for path in (BUILD_RECORD, ABI, PATCH, HERE / 'device.py', PRIORS if batch == 'id' else FROZEN):
        committed(path, receipt['commit'])
    return dict(gate_sha256=digest(gate), timed_sha256=digest(timed), **receipt)


def run(stage, batch):
    require(stage in ('gate', 'measure') and batch in BATCHES, 'bad command')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True, cwd=ROOT).strip()
    subprocess.run(['git', 'merge-base', '--is-ancestor', commit, 'origin/pt/codex-struct'], cwd=ROOT, check=True)
    for path in (BUILD_RECORD, ABI, PATCH, HERE / 'device.py', PRIORS if batch == 'id' else FROZEN):
        committed(path, commit)
    build_info = runtime()
    require(encode(build_info) == BUILD_RECORD.read_bytes(), 'build mismatch')
    RAW.mkdir(exist_ok=True)
    target = RAW / f'{batch}-{stage}.txt'
    require(not target.exists(), 'will not overwrite evidence')
    gate = None
    if stage == 'measure':
        gate = (RAW / f'{batch}-gate.txt').read_bytes()
        require(read(gate, batch, build_info)['commit'] == commit, 'gate build mismatch')
    require(not (DATA / target.name).exists(), 'previous private acquisition present')
    command = r'''
set -eu
rocm-smi --showuse >&2 || test -e /dev/dxg
test -e /dev/dxg
command -v fuser >/dev/null
source "$1/bench/gfx1201/gpu_busy_check.sh"
idle() {
    if fuser -s /dev/dxg; then echo 'Device in use' >&2; exit 3; fi
    gpu_busy_check 2>/dev/null || { echo 'Workload running' >&2; exit 3; }
    echo 'IDLE dxg 0'
}
idle
sleep 1
"$2" "$3" "$4"
sleep 1
idle
'''
    start = datetime.now(timezone.utc).isoformat(timespec='seconds')
    header = (f'RUN {batch} {stage} {commit} {start}\n'
              f'BUILD {digest(encode(build_info))} {build_info["probe"]} {build_info["binary"]}\n')
    result = subprocess.run([ROOT / 'orchestration/gpu-lock.sh', '-w', '5', 'bash', '-c', command,
                             'local', ROOT, BINARY, stage, batch], env=ENV, check=True, stdout=subprocess.PIPE)
    raw = header.encode() + result.stdout
    with (DATA / target.name).open('xb') as stream:
        stream.write(raw)
    read(raw, batch, build_info, gate)
    with target.open('xb') as stream:
        stream.write(raw)
    print(target.name, digest(raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['build', 'gate', 'measure', 'check'])
    parser.add_argument('batch', nargs='?', choices=BATCHES.keys())
    args = parser.parse_args()
    require((args.stage == 'build') == (args.batch is None), 'supply a batch except for build')
    if args.stage == 'build':
        build()
    elif args.stage == 'check':
        print(archived(args.batch, 'HEAD')['timed_sha256'])
    else:
        run(args.stage, args.batch)

"""Usage: tools/origami_eval.py device build|gate|measure [--freeze SHA] [--gate SHA]."""

from datetime import datetime, timezone
import hashlib
import math
from pathlib import Path
import re
import struct
import subprocess

from graph_origami.evidence import OUT, ROOT, encode, git, parse, publish, require, sha, verified
from graph_origami.fresh import FRESH, numeric


REGISTRATION = '36de97491cc444a858c6fcd90376560d4ff2643d'
PROBE = 'tools/graph_origami/fresh_probe.cpp'
DRIVER = 'tools/graph_origami/device.py'
BUILD = OUT / 'fresh-build.json'
PREDICTIONS = OUT / 'fresh-predictions.json'
GATE, MEASURE = (OUT / f'fresh-{stage}.json' for stage in ('gate', 'measure'))
DATA = Path.home() / 'pt-data/codex-origami/f'
BINARY = DATA / 'fresh-probe'


def frame():
    return parse(verified(FRESH, REGISTRATION))


def command(case, kernel):
    cell, size = case['cell'], kernel['size']
    rows, cols, depth = (cell[field] for field in ('M', 'N', 'K'))
    require(cell['dtype'] == cell['dtypeB'] == 'f16' and cell['transA'] in ('T', 'N') and cell['transB'] == 'N'
            and cell['batch'] == cell['GSU'] == size['globalSplitU'] == 1 and case['uid'] == kernel['uid']
            and size['WavefrontSize'] * size['waveNum'] == 128 and size['workGroupMapping'] == 8
            and size['workGroupMappingXCC'] == 1 and not size['globalSplitUCoalesced']
            and not size['globalSplitUWorkGroupMappingRoundRobin'], 'probe not defined for this configuration')
    groups = math.ceil(rows / cell['MT0']) * math.ceil(cols / cell['MT1'])
    word = 1 | (size['staggerU'] << 16) | (size['staggerStrideShift'] << 24) | (size['staggerUMapping'] << 29)
    calls = max(4, min(128, math.ceil(2**36 / (2 * rows * cols * depth))))
    return [rows, cols, depth, cell['transA'], kernel['index'], numeric(case['uid']),
            kernel['symbol_sha256'], groups, word, calls]


def plan(panel):
    return {case['id']: command(case, panel['kernels'][case['uid']]) for case in panel['rows']}


def manifest():
    from codex_mech_local import BUILD as release, ENV, LIB, LIBRARIES, OBJECTS
    from codex_review_library import read

    panel = frame()
    linked = subprocess.check_output(['ldd', BINARY], env=ENV, text=True)
    for name, digest in LIBRARIES.items():
        path = release / name
        require(sha(path.read_bytes()) == digest and str(path) in linked, 'wrong baseline library')
    required = {name for name in OBJECTS if name.startswith(('Kernels.', 'TensileLibrary_lazy', 'TensileLite'))}
    lookup = read(LIB / 'TensileLiteLibrary_lazy_gfx1201_Mapping.dat.zlib')
    for kernel in panel['kernels'].values():
        table = lookup[max(index for index in lookup if index <= kernel['index'])]
        required.update({table + '.dat.zlib', table + '.co'})
    objects = {name: sha((LIB / name).read_bytes()) for name in required}
    require(all(objects[name] == OBJECTS[name] for name in required if name in OBJECTS), 'changed release table')
    return dict(schema='graph-origami/probe/1', panel_commit=REGISTRATION, panel_sha256=sha(encode(panel)),
                source=PROBE, source_sha256=sha((ROOT / PROBE).read_bytes()), binary_sha256=sha(BINARY.read_bytes()),
                libraries=LIBRARIES, objects=objects, plan=plan(panel), baseline='0fa366b43fb',
                clock_policy='shared unmodified baseline, not pinned; device clockRate is nominal')


def build():
    from codex_mech_local import BUILD as release, ENV

    DATA.mkdir(exist_ok=True, parents=True)
    subprocess.run(['hipcc', '-O2', '-std=c++17', '--offload-arch=gfx1201', '-DROCM_USE_FLOAT16',
                    '-I', ROOT.parent / 'projects/hipblaslt/library/include', '-I', '/opt/rocm/include',
                    ROOT / PROBE, '-L', release / 'library', '-lhipblaslt', '-ldl', '-lcrypto', '-o', BINARY],
                   env=ENV, check=True)
    publish(BUILD, encode(manifest()), not BUILD.exists())


def exact_digest(rows, cols, depth):
    value = struct.pack('<e', depth / 1024)
    require(struct.unpack('<e', value)[0] == depth / 1024, 'not representable in half')
    digest = hashlib.sha256()
    blocks, rest = divmod(rows * cols, 65536)
    chunk = value * 65536
    for _ in range(blocks):
        digest.update(chunk)
    digest.update(value * rest)
    return digest.hexdigest()


def verify(lines, spec, measure):
    """Complete, ordered transcript. No duplicate, missing, nonpositive or malformed slots."""
    rows, cols, depth, _, index, uid, symbol, groups, word, calls = spec
    iterator = iter(lines)

    def take(pattern):
        matched = re.fullmatch(pattern, next(iterator, ''))
        require(matched, 'unexpected or incomplete probe transcript: ' + pattern[:36])
        return matched.groups()

    take(r'DEVICE gfx1201 32 [1-9]\d* [1-9]\d* [1-9]\d*')
    take(f'PICK {index} {uid} {symbol}')
    reference = exact_digest(rows, cols, depth)
    bindings = []
    for pattern in ('exact', 'rows', 'cols', 'general'):
        for arm in (0, 1):
            if pattern == 'exact':
                packed, wgm, global_x, global_y, global_z = map(int, take(
                    rf'BIND {arm} (\d+) {1 if arm else word} (\d+) {groups} (\d+) (\d+) (\d+) 128 1 1'))
                require(104 <= packed <= 1024 and global_x * global_y * global_z == groups * 128
                        and wgm & 0xffff == 8, 'launch binding')
                bindings.append((packed, wgm, global_x, global_y, global_z))
            diff, nonzero, checksum = take(rf'GATE {pattern} {arm} (\d+) (\d+) ([0-9a-f]{{64}})')
            require(0 < int(nonzero) <= rows * cols and 0 <= int(diff) <= rows * cols,
                    'gate counts')
            require((not arm and pattern in ('rows', 'cols')) or diff == '0', 'nonuniform or invalid gate')
            if pattern == 'exact':
                require(checksum == reference and int(nonzero) == rows * cols, 'exact gate')
    require(bindings[0] == bindings[1], 'changed geometry')
    blocks, host = [], []
    if measure:
        for block in range(10):
            arms = [[], []]
            for slot in range(4):
                arm = int(slot in (1, 2)) ^ (block % 2)
                event_us, host_us = map(float, take(
                    rf'SLOT {block} {slot} {arm} {calls} (\d+\.\d{{9}}) (\d+\.\d{{9}})'))
                require(0 < event_us < 1.e6 and 0 < host_us < 1.e6, 'invalid duration')
                arms[arm].append(event_us)
                host.append(host_us / event_us)
            blocks.append(arms)
    take('END')
    require(next(iterator, None) is None, 'trailing probe data')
    return blocks, host


def published(revision):
    require(revision and re.fullmatch('[0-9a-f]{40}', revision)
            and git('merge-base', revision, 'HEAD') == revision
            and git('merge-base', revision, 'origin/pt/codex-origami') == revision, 'need published commit')


def locked(stage, spec):
    from codex_mech_local import ENV

    script = r'''
set -eu
rocm-smi --showuse >&2 || test -e /dev/dxg
test -e /dev/dxg
command -v fuser >/dev/null
source "$1/bench/gfx1201/gpu_busy_check.sh"
shift
idle() {
    if fuser -s /dev/dxg; then echo 'device busy' >&2; exit 3; fi
    gpu_busy_check 2>/dev/null || { echo 'GPU workload running' >&2; exit 3; }
}
idle
sleep 1
idle
result=0
PT_F_LOCKED=1 "$@" || result=$?
sleep 1
idle
exit "$result"
'''
    result = subprocess.run([ROOT / 'orchestration/gpu-lock.sh', '-w', '15', 'bash', '-c', script,
                             'fresh', ROOT, BINARY, stage, *map(str, spec)], env=ENV,
                            stdout=subprocess.PIPE, text=True)
    lines = result.stdout.splitlines()
    if result.returncode:
        if not lines or result.returncode != 1 or not lines[-1].startswith('REJECT '):
            raise RuntimeError(f'failed idle or launch check (exit {result.returncode})')
        require(all(re.fullmatch(r'(DEVICE|PICK|BIND|GATE|REJECT) [A-Za-z0-9 _-]+', line) for line in lines),
                'unrecognized failed gate')
    else:
        verify(lines, spec, stage == 'measure')
    return dict(passed=not result.returncode, lines=lines)


def run(stage, freeze, gate):
    if stage == 'build':
        return build()
    published(freeze)
    for name in (DRIVER, PROBE, 'tools/codex_mech_local.py', 'bench/gfx1201/gpu_busy_check.sh',
                 'orchestration/gpu-lock.sh'):
        verified(name, freeze)
    predictions = parse(verified(PREDICTIONS, freeze))
    build_record = verified(BUILD, freeze)
    require(predictions['receipt']['build_sha256'] == sha(build_record) and encode(manifest()) == build_record,
            'forecast/build mismatch')
    panel = frame()
    specs = plan(panel)
    require(list(specs) == [row['id'] for row in predictions['rows']], 'changed support')
    target = GATE if stage == 'gate' else MEASURE
    require(not target.exists(), 'do not replace evidence')
    if stage == 'measure':
        published(gate)
        require(gate != freeze and git('merge-base', gate, freeze) == freeze, 'gate predates forecast')
        readiness = parse(verified(GATE, gate))
        require(readiness['freeze'] == freeze and readiness['stage'] == 'gate', 'unbound gate')
    else:
        require(not gate, 'unexpected gate')
    directory = DATA / freeze / stage
    directory.mkdir(exist_ok=True, parents=True)
    cases = {}
    for key, spec in specs.items():
        path = directory / f'{key}.json'
        if stage == 'measure':
            first = readiness['cases'][key]
            if not first['passed']:
                cases[key] = dict(passed=False, lines=[], reason='gate failed')
                continue
            verify(first['lines'], spec, False)
        if path.exists():
            case = parse(path.read_bytes())
        else:
            stamp = datetime.now(timezone.utc).isoformat()
            case = dict(id=key, start=stamp, stage=stage, freeze=freeze, **locked(stage, spec))
            with path.open('xb') as stream:
                stream.write(encode(case))
        require((case['id'], case['stage'], case['freeze']) == (key, stage, freeze), 'unbound attempt')
        if case['passed']:
            verify(case['lines'], spec, stage == 'measure')
            if stage == 'measure':
                fixed = [line for line in case['lines'] if not line.startswith('SLOT ')]
                require(fixed == first['lines'], 'gate and measured launch differ')
        print(stage, key, case['lines'][-1], flush=True)
        cases[key] = case
    require(encode(manifest()) == build_record, 'release changed during acquisition')
    record = dict(schema='graph-origami/acquisition/1', stage=stage, freeze=freeze, gate=gate,
                  probe_sha256=sha(build_record), cases=cases)
    publish(target, encode(record), True)

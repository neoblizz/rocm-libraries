"""Usage: tools/origami_eval.py device build|gate|measure [--freeze SHA] [--gate SHA]."""

from datetime import datetime, timezone
import hashlib
import math
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory

import yaml

from graph_origami.evidence import OUT, ROOT, encode, git, parse, publish, require, sha, verified
from graph_origami.fresh import FRESH, numeric


REGISTRATION = '36de97491cc444a858c6fcd90376560d4ff2643d'
PROBE = 'tools/graph_origami/fresh_probe.cpp'
DRIVER = 'tools/graph_origami/device.py'
BUILD = OUT / 'fresh-build-v2.json'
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


def packet_abi(panel, files):
    from codex_review_library import LLVM, unbundle

    symbols = {kernel['symbol_sha256']: kernel['uid'] for kernel in panel['kernels'].values()}
    expected = {'Gemm info': 0, 'kernel info0': 4, 'kernel info1': 8, 'numWG': 12,
                'SizesFree0': 16, 'SizesFree1': 20, 'SizesFree2': 24, 'SizesSum0': 28,
                'A': 32, 'B': 40, 'strideA0': 48, 'strideB0': 56, 'alpha': 64, 'beta': 68,
                'D': 72, 'C': 80, 'strideD0': 88, 'strideC0': 96}
    evidence = {}
    for path in files:
        with TemporaryDirectory() as directory:
            unbundle(path, 1201, Path(directory))
            raw = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', Path(directory) / 'bundle.hsaco'],
                                          text=True)
        for note in raw.split('AMDGPU Metadata:\n')[1:]:
            document = yaml.load(note.lstrip().split('\n...')[0], Loader=yaml.CSafeLoader)
            for entry in document['amdhsa.kernels']:
                symbol = sha(entry['.name'].encode())
                if symbol not in symbols:
                    continue
                uid = symbols[symbol]
                fields = entry['.args']
                offsets = {item['.name']: item['.offset'] for item in fields}
                packed = max(item['.offset'] + item['.size'] for item in fields)
                require(uid not in evidence and packed == entry['.kernarg_segment_size'] == 152
                        and fields[-1]['.name'] == 'batchOffsetB' and expected.items() <= offsets.items(),
                        'unexpected compiled packet ABI')
                evidence[uid] = dict(packed=packed, symbol_sha256=symbol, args_sha256=sha(encode(fields)),
                                     object=path.name)
    require(set(evidence) == set(panel['kernels']), 'missing compiled symbol')
    return evidence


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
    return dict(schema='graph-origami/probe/2', panel_commit=REGISTRATION, panel_sha256=sha(encode(panel)),
                abi=packet_abi(panel, [LIB / name for name in objects if name.endswith('.co')]),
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
        matched = re.fullmatch(pattern, next(iterator, ''), flags=re.ASCII)
        require(matched, 'unexpected or incomplete probe transcript: ' + pattern[:36])
        return matched.groups()

    take(r'DEVICE gfx1201 32 [1-9]\d* [1-9]\d* [1-9]\d*')
    take(f'PICK {index} {uid} {symbol}')
    reference = exact_digest(rows, cols, depth)
    for pattern in ('exact', 'rows', 'cols', 'general'):
        for arm in (0, 1):
            if pattern == 'exact':
                take(f'BIND {arm} 152 {1 if arm else word} {0x08010008} {groups} {groups * 128} 1 1 128 1 1')
            diff, nonzero, checksum = take(rf'GATE {pattern} {arm} (0|[1-9]\d*) ([1-9]\d*) ([0-9a-f]{{64}})')
            extent = {'rows': rows, 'cols': cols}.get(pattern, 1)
            require(int(nonzero) <= rows * cols and int(diff) <= rows * cols - rows * cols // extent,
                    'gate counts')
            require((not arm and pattern in ('rows', 'cols')) or diff == '0', 'nonuniform or invalid gate')
            require(int(diff) > 0 or int(nonzero) % extent == 0, 'impossible uniform output')
            if pattern == 'exact':
                require(checksum == reference and int(nonzero) == rows * cols, 'exact gate')
    blocks, host = [], []
    if measure:
        for block in range(10):
            arms = [[], []]
            for slot in range(4):
                arm = int(slot in (1, 2)) ^ (block % 2)
                event_us, host_us = map(float, take(
                    rf'SLOT {block} {slot} {arm} {calls} ((?:0|[1-9]\d*)\.\d{{9}}) ((?:0|[1-9]\d*)\.\d{{9}})'))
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


def commit_time(revision):
    return datetime.fromisoformat(git('show', '-s', '--format=%cI', revision))


def receipt(stage, freeze, gate):
    return dict(schema='graph-origami/acquisition/1', stage=stage, freeze=freeze, gate=gate,
                probe_sha256=sha(verified(BUILD, freeze)), plan_sha256=sha(encode(plan(frame()))),
                predictions_sha256=sha(verified(PREDICTIONS, freeze)),
                gate_sha256=sha(verified(GATE, gate)) if gate else None)


def verify_plan(predictions, panel, build_record):
    require(predictions['receipt']['build_sha256'] == sha(build_record)
            and predictions['receipt']['frame_sha256'] == sha(encode(panel))
            and predictions['receipt']['plan_sha256'] == sha(encode(plan(panel)))
            and parse(build_record)['plan'] == plan(panel), 'unbound plan or release')
    expected = [(case['id'], case['uid'], case['source_index'], case['edit'], case['family'])
                for case in panel['rows']]
    actual = [(case['id'], case['uid'], case['source_index'], case['edit'], case['family'])
              for case in predictions['rows']]
    require(expected == actual, 'wrong case identity or edit')


def validate(record, stage, freeze, gate=None, publication=None):
    cases = record['cases']
    provenance = receipt(stage, freeze, gate)
    require(record == dict(provenance, cases=cases), 'acquisition receipt mismatch')
    specs = plan(frame())
    require(list(cases) == list(specs), 'different attempt list')
    if gate:
        previous = parse(verified(GATE, gate))
        validate(previous, 'gate', freeze, publication=gate)
    after = commit_time(gate or freeze)
    for key, spec in specs.items():
        item = cases[key]
        if gate and not previous['cases'][key]['passed']:
            require(item == dict(passed=False, lines=[], reason='gate failed'), 'replaced failed gate')
            continue
        require((item['id'], item['freeze'], item['stage']) == (key, freeze, stage)
                and item['receipt_sha256'] == sha(encode(provenance))
                and type(item['passed']) is bool and item['transcript_sha256'] == sha(encode(item['lines'])),
                'changed trace or binding')
        begin, end = (datetime.fromisoformat(item[name]) for name in ('start', 'end'))
        require(begin.tzinfo == end.tzinfo == timezone.utc and begin.isoformat() == item['start']
                and end.isoformat() == item['end'] and after < begin < end, 'acquisition chronology')
        after = end
        if not item['passed']:
            require(item['lines'][-1].startswith('REJECT ') and not any(line.startswith('SLOT ')
                    for line in item['lines']), 'incomplete acquisition')
            continue
        verify(item['lines'], spec, stage == 'measure')
        if gate:
            fixed = [line for line in item['lines'] if not line.startswith('SLOT ')]
            require(fixed == previous['cases'][key]['lines'], 'gate and timing mismatch')
    if publication:
        target = GATE if stage == 'gate' else MEASURE
        require(verified(target, publication) == encode(record)
                and git('merge-base', publication, gate or freeze) == (gate or freeze)
                and after < commit_time(publication), 'publication chronology')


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
    require(encode(manifest()) == build_record, 'forecast/build mismatch')
    panel = frame()
    verify_plan(predictions, panel, build_record)
    specs = plan(panel)
    require(list(specs) == [row['id'] for row in predictions['rows']], 'changed support')
    target = GATE if stage == 'gate' else MEASURE
    require(not target.exists(), 'do not replace evidence')
    if stage == 'measure':
        published(gate)
        require(gate != freeze and git('merge-base', gate, freeze) == freeze, 'gate predates forecast')
        readiness = parse(verified(GATE, gate))
        validate(readiness, 'gate', freeze, publication=gate)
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
            case.update(end=datetime.now(timezone.utc).isoformat(), transcript_sha256=sha(encode(case['lines'])),
                        receipt_sha256=sha(encode(receipt(stage, freeze, gate))))
            with path.open('xb') as stream:
                stream.write(encode(case))
        require((case['id'], case['stage'], case['freeze']) == (key, stage, freeze)
                and type(case['passed']) is bool and case['receipt_sha256'] == sha(encode(receipt(stage, freeze, gate)))
                and case['transcript_sha256'] == sha(encode(case['lines'])), 'unbound attempt')
        if case['passed']:
            verify(case['lines'], spec, stage == 'measure')
            if stage == 'measure':
                fixed = [line for line in case['lines'] if not line.startswith('SLOT ')]
                require(fixed == first['lines'], 'gate and measured launch differ')
        print(stage, key, case['lines'][-1], flush=True)
        cases[key] = case
    require(encode(manifest()) == build_record, 'release changed during acquisition')
    record = dict(receipt(stage, freeze, gate), cases=cases)
    validate(record, stage, freeze, gate)
    publish(target, encode(record), True)

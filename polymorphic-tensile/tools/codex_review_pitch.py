#!/usr/bin/env python3
"""Usage: codex_review_pitch.py ~/pt-build/codex-remap-r2 ~/pt-data/codex-remap-r2 [--strip|--replay]

Check the paired pitch experiment against saved binaries, launch dumps and D,
independently of the experiment's gate. CPU only; needs ROCm LLVM, msgpack and NumPy.
--strip also checks the second weight permutation, assembly and linked bodies.
--replay adds the strip API logs, module gate, packets and byte comparisons.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import zlib

import msgpack
import numpy as np

from codex_review_remap import CASES, integer_reference, require


LLVM = Path('/opt/rocm/llvm/bin')
UIDS = {739: 366143595342083825, 601: 366143595458132998, 784: 366143595311864168}
ARMS = ('on', 'null', 'off', 'panel', 'pitch')
MODES = ('integer', 'row', 'col', 'general')
REPLAY = (*ARMS[:-1], 'strip')


def functions(bundle, target):
    subprocess.run([LLVM / 'clang-offload-bundler', '--unbundle', '--type=o', f'--input={bundle}',
                    '--targets=hipv4-amdgcn-amd-amdhsa--gfx1201', f'--output={target}'], check=True)
    listing = subprocess.check_output([LLVM / 'llvm-readelf', '-SW', '--dyn-syms', target], text=True)
    section, = re.findall(r'\.text +PROGBITS +([0-9a-f]+) +([0-9a-f]+) +([0-9a-f]+)', listing)
    start, offset, length = (int(field, 16) for field in section)
    code = target.read_bytes()[offset:offset + length]
    matches = re.findall(r'\d+: +([0-9a-f]+) +0 FUNC +GLOBAL +PROTECTED +\d+ (\S+)', listing)
    entries = sorted((int(address, 16) - start, symbol) for address, symbol in matches)
    require(len(entries) == 718 and entries[0][0] == 0 and len(code) == length, 'ELF frame')
    bounds = [position for position, _ in entries[1:]] + [length]
    bodies = {name: code[position:end] for (position, name), end in zip(entries, bounds, strict=True)}
    require(len(bodies) == len(entries) and all(bodies.values()), 'overlapping or duplicate symbols')
    return bodies


def build_check(build):
    roots = (build / 'release/Tensile', build / 'control', build / 'panel')
    libs = [path / 'library/gfx1201' for path in roots]
    contents = [{path.name: path.read_bytes() for path in lib.iterdir()} for lib in libs]
    dense, control, packed = contents
    require(dense == control and dense.keys() == packed.keys(), 'library set or control changed')
    bundle, = [name for name in dense if dense[name] != packed[name]]
    require('SAB' in bundle and bundle.endswith('.co'), bundle)
    index = msgpack.unpackb(zlib.decompress(dense[bundle[:-3] + '.dat.zlib']), strict_map_key=False)
    solutions = {item['index']: item for item in index['solutions']}
    require(len(solutions) == len(index['solutions']), 'duplicate index')
    expected = set()
    for case in CASES.values():
        item = solutions[case.pin]
        symbol = item['kernelName']
        match = dict(macroTile=[case.height, case.width, 1], depthU=case.unroll, globalSplitU=1,
                     staggerUMapping=0, staggerU=32, staggerStrideShift=64 // case.unroll,
                     workGroupMapping=8, workGroupMappingXCC=1, PrefetchGlobalRead=2)
        require(sha256(symbol.encode()).hexdigest().startswith(case.symbol) and
                item['solutionUid'] == UIDS[case.pin] and match.items() <= item['sizeMapping'].items(), case.pin)
        expected.add(symbol)
    dirs = [path / 'build_tmp' / path.name.upper() / 'assembly' for path in roots]
    files = [{path.name for path in folder.glob('*.s')} for folder in dirs]
    require(len(files[0]) == 732 and files[0] == files[1] == files[2], 'assembly set')
    changed = []
    for name in files[0]:
        before, again, after = [(folder / name).read_bytes() for folder in dirs]
        require(before == again, (name, 'control'))
        if before == after:
            continue
        symbol, = re.findall(rb'^\.globl (\S+)', before, re.M)
        changed.append(symbol.decode())
        first = after.index(b's_lshl_b32 s16, s[sgprWorkGroup0], 8\n')
        stop = first + len(after) - len(before)
        extra = [line.partition(b'//')[0].strip() for line in after[first:stop].splitlines()]
        require(after[:first] + after[stop:] == before and stop < after.index(b'label_LoopBeginL:') and
                extra[1:] == [b's_wait_alu depctr_sa_sdst(0)', b's_delay_alu instid0(SALU_CYCLE_1)',
                              b's_add_u32 s[sgprSrdA+0], s[sgprSrdA+0], s16',
                              b's_addc_u32 s[sgprSrdA+1], s[sgprSrdA+1], 0'], name)
    require(sorted(changed) == sorted(expected), 'unexpected source change')
    scratch = Path.home() / 'pt-data/codex-review'
    scratch.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=scratch) as temp:
        original, edit = [functions(lib / bundle, Path(temp) / f'{slot}.hsaco')
                          for slot, lib in enumerate((libs[0], libs[2]))]
    require(original.keys() == edit.keys() and {key for key in edit if original[key] != edit[key]} == expected,
            'changed linked symbol set')
    print('identical control, assembly and linked symbols changed', len(changed), '/', len(files[0]),
          'and', len(expected), '/', len(edit))
    return bundle, solutions


def build_id(build, case):
    header = (f'Case(rows={case.rows}, tokens={case.tokens}, depth={case.depth}, index={case.pin}, '
              f'height={case.height}, width={case.width}, unroll={case.unroll}, symbol_hash={case.symbol!r})')
    digest = sha256(header.encode())
    paths = [build / entry for entry in ('validate_remap', 'release/library/libhipblaslt.so',
                                        'release/tensilelite/libtensilelite-host.so')]
    for folder in ('release/Tensile/library', 'panel/library'):
        paths.extend(sorted(path for path in (build / folder).rglob('*') if path.is_file()))
    for path in paths:
        digest.update(str(path.relative_to(build)).encode() + b'\0' + sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def strip_layout(case, mapping):
    require(case.depth % case.unroll == case.rows % case.height == 0 and mapping['grvwA'] == 8, case)
    threads = int(np.prod(mapping['workGroup']))
    vectors = case.height * case.unroll // 8
    require(vectors % threads == 0 and mapping['WavefrontSize'] == 32 and threads % 32 == 0, case.pin)
    lanes = np.arange(threads)
    rows, inner = np.divmod(lanes, case.unroll // 8)
    fetched = np.concatenate([(rows + load * threads // (case.unroll // 8)) * case.unroll + inner * 8
                              for load in range(vectors // threads)])
    require(np.array_equal(fetched, np.arange(vectors) * 8), (case.pin, 'lane coverage'))
    steps = np.arange(case.depth // case.unroll)
    storage = fetched[None, :] + steps[:, None] * case.height * case.unroll
    require(np.array_equal(storage.ravel(), np.arange(case.depth * case.height, step=8)), 'strip allocation')
    dense = (rows[:32] * case.depth + inner[:32] * 8) * 2
    strip = fetched[:32] * 2
    chunks = [(size, len(np.unique(dense // size)), len(np.unique(strip // size))) for size in (64, 128, 256)]
    stride = 2 * case.depth * case.height + 256
    for panel in range(case.rows // case.height):
        origin = panel * stride
        first = origin + 2 * storage[0, 0]
        last = origin + 2 * storage[-1, -1] + 16
        require(first == origin and last == (panel + 1) * stride - 256, (case.pin, 'hole touched'))
    return chunks


def strip_check(build, bundle, solutions):
    roots = (build / 'panel', build / 'strip')
    libs = [root / 'library/gfx1201' for root in roots]
    panel, strip = [{path.name: path.read_bytes() for path in lib.iterdir()} for lib in libs]
    require(panel.keys() == strip.keys() and [key for key in panel if panel[key] != strip[key]] == [bundle],
            'strip metadata or non-target code changed')
    expected = {solutions[case.pin]['kernelName']: case for case in CASES.values()}
    folders = [root / 'build_tmp' / root.name.upper() / 'assembly' for root in roots]
    sources, candidate = [{path.name for path in folder.glob('*.s')} for folder in folders]
    require(sources == candidate and len(sources) == 732, 'strip sources')
    changed = []
    layouts = {}
    for name in sources:
        before, after = [(folder / name).read_bytes() for folder in folders]
        if before == after:
            continue
        symbol, = re.findall(rb'^\.globl (\S+)', after, re.M)
        changed.append(symbol.decode())
        case = expected[changed[-1]]
        stride = f's_mov_b32 s[sgprStrideA0I], {case.unroll}\n'.encode()
        advance = f's_mov_b32 s[sgprGlobalReadIncsA+0], {2 * case.height * case.unroll}\n'.encode()
        require(after.count(stride) == after.count(advance) == 1 and
                after.replace(stride, b'').replace(advance, b'') == before and
                after.index(b'// stride x (size-1)') < after.index(stride) < after.index(advance) <
                after.index(b'label_LoopBeginL:'), (case.pin, 'unexpected generator diff'))
        last, = re.findall(rb'\.name:\s+batchOffsetB\s+\.size:\s+8\s+\.offset:\s+(\d+)', after)
        require(int(last) == (196 if case.pin == 784 else 200) and
                re.search(rb'\.kernarg_segment_size:\s+208\b', after), (case.pin, 'kernarg size'))
        fields = re.findall(rb'\.name:\s+([^\n]+)\s+\.size:\s+(\d+)\s+\.offset:\s+(\d+)', after)
        layouts[case.pin] = [(int(offset), int(size)) for _, size, offset in fields]
    with TemporaryDirectory(dir=Path.home() / 'pt-data/codex-review') as temp:
        modules = []
        for root in (*roots, build / 'release/Tensile'):
            target = Path(temp) / f'{root.name}.hsaco'
            modules.append(functions(root / 'library/gfx1201' / bundle, target))
            require(target.read_bytes() == (root / 'selected.hsaco').read_bytes(), 'stale selected module')
    original, packed, dense = modules
    require(dense.keys() == original.keys(), 'base module exports')
    require(original.keys() == packed.keys() and sorted(changed) == sorted(expected) ==
            sorted(key for key in packed if original[key] != packed[key]), 'unexpected strip bodies')
    print('strip vs panel: raw assembly and exported body changes', len(changed))
    for name, case in CASES.items():
        print(name, 'wave spans (bytes, before, after)', strip_layout(case, solutions[case.pin]['sizeMapping']))
    return layouts


def check_log(log, case, arm, symbol, bundle, gate, layout=None, packet=None):
    stagger = arm in ('on', 'null')
    leading = case.depth + 128 * (arm == 'pitch')
    library = '/panel/' if arm in ('panel', 'pitch') else '/release/Tensile/'
    if arm == 'strip':
        library = '/strip/'
    loaded = re.findall(r'^loaded code object (.*\.co)$', log, re.M)
    require(len(loaded) == 1 and loaded[0].endswith(library + 'library/gfx1201/' + bundle), arm)
    config, = re.findall(r'^CONFIG (.+)$', log, re.M)
    expected = dict(arm=arm, solution=case.pin, uid=UIDS[case.pin], heuristic=case.pin, uso=int(not stagger),
                    ldb=leading, gpu='gfx1201', units=32, reported=32, runtime=70226015, driver=70226015,
                    lds=65536, maxClockKHz=2520000)
    require({key: str(value) for key, value in expected.items()} == gate['config'] ==
            dict(field.split('=') for field in config.split()), (arm, 'configuration'))
    require(sha256(symbol.encode()).hexdigest() == gate['symbol_sha256'] and
            re.findall(r'^Running kernel: (\S+)', log, re.M) == [symbol] * 8, (arm, 'identity'))
    grid = case.rows // case.height * (case.tokens // case.width)
    local = 512 if case.pin == 784 else 128
    args = dict(gemm_count=1, internalArgs=1 + (stagger * ((32 << 16) + ((64 // case.unroll) << 24))),
                internalArgs1=0x08010008, size_0=case.rows, size_1=case.tokens, size_2=1, size_3=case.depth,
                strideA1=case.depth, strideB1=leading, strideC1=case.rows, strideD1=case.rows,
                alpha=0x3f800000, beta=0, numWorkGroups=grid)
    require(gate['args'] == dict(args, alpha=1), (arm, 'reported args'))
    frames = log.split('\nKernel ')[1:]
    require(len(frames) == 8, (arm, 'launch count'))
    for frame in frames:
        require(frame.startswith(f'{symbol}\n l({local}, 1, 1) x g({grid}, 1, 1) = ({grid * local}, 1, 1)\n'),
                (arm, 'wrong symbol or geometry'))
        words = {}
        payload = bytearray()
        offsets = []
        for first, last, key, hexes in re.findall(r'^\[(\d+)\.\.(\d+)\] (\w+): ([0-9a-f ]+) \(', frame, re.M):
            raw = bytes.fromhex(hexes)
            cursor = len(payload)
            require(cursor == int(first) and cursor + len(raw) == int(last) + 1 and key not in words, (arm, key))
            words[key] = int.from_bytes(raw, 'little')
            offsets.append((cursor, len(raw)))
            if key in ('a', 'b', 'd', 'c'):
                require(cursor == {'a': 32, 'b': 40, 'd': 72, 'c': 80}[key] and len(raw) == 8, (arm, key))
                payload.extend(bytes(8))
            else:
                payload.extend(raw)
        if layout is not None:
            require(offsets == layout and payload.hex() == packet, (arm, 'ABI or relocated packet'))
        addresses = [words.pop(key) for key in ('a', 'b', 'c', 'd')]
        require(len(set(addresses)) == 3 and addresses[2] == addresses[3] and
                all(value and not value % 8192 for value in addresses), (arm, 'alignment'))
        has_esm = case.pin != 784
        require(('ESMRuntimeSupported' in words) == has_esm and len(payload) == 204 + 4 * has_esm and
                args.items() <= words.items() and
                all(value == args.get(key, 0) for key, value in words.items()), (arm, 'argument bytes'))


def check_case(root, case, gate, symbol, bundle, layout=None):
    arms = ARMS if layout is None else REPLAY
    require(set(gate['arms']) == set(arms), root.name)
    outputs = {}
    for arm in arms:
        item = gate['arms'][arm]
        source = root if layout is None or arm == 'strip' else root.parent.parent / root.name
        log = (source / f'{arm}.log').read_text()
        packet = gate['packets']['on' if arm in ('on', 'null') else 'off'] if layout is not None else None
        check_log(log, case, arm, symbol, bundle, item, layout, packet)
        if source != root:
            require((root / f'{arm}.bin').samefile(source / f'{arm}.bin'), (arm, 'wrong reference buffer'))
        data = np.memmap(root / f'{arm}.bin', dtype='<u2', mode='r').reshape(4, 2, case.tokens, case.rows)
        require(np.isfinite(data.view('<f2')).all() and np.array_equal(data[:, 0], data[:, 1]), (arm, 'repeat'))
        outputs[arm] = data
        errors = [0, int(np.count_nonzero(data[1, 0] != data[1, 0, :, :1])),
                  int(np.count_nonzero(data[2, 0] != data[2, 0, :1])), 0]
        require(errors[2] == 0 and (errors[1] > 0) == (arm in ('on', 'null')), (arm, 'axes'))
        require(item['outputs'] == {mode: sha256(data[index, 0]).hexdigest() for index, mode in enumerate(MODES)}
                and item['mismatches'] == {mode: [count] * 2 for mode, count in zip(MODES, errors)}, (arm, 'gate'))
        checks = [f'CHECK mode={mode} mismatches={bad} trial={trial}'
                  for mode, bad in zip(MODES, errors) for trial in range(2)]
        require(re.findall(r'^CHECK .+$', log, re.M) == checks, (arm, 'log'))
    for arm, control in (('panel', 'off'), (arms[-1], 'off'), ('null', 'on')):
        require(np.array_equal(outputs[arm], outputs[control]), (root.name, arm, 'D changed'))
    if layout is None:
        for first, oracle in integer_reference(case):
            for arm in arms:
                require(np.array_equal(oracle, outputs[arm][0, 0, :, first:first + 256]), (arm, first))
    print(root.name, arms[-1], 'on row mismatches', gate['arms']['on']['mismatches']['row'], 'words per arm', data.size,
          'on/off general differences', np.count_nonzero(outputs['on'][3, 0] != outputs['off'][3, 0]))
    return data.size


def replay_gate(build, root, previous):
    gate = json.loads((root / 'gate.json').read_text())
    witness = [f'MATCH {arm} {mode} {trial}' for mode in MODES for arm in REPLAY for trial in (0, 1)]
    require(gate['matches'] == witness and set(gate['packets']) == {'on', 'off'}, 'module checks')
    images = {name: sha256((build / tree / 'selected.hsaco').read_bytes()).hexdigest()
              for name, tree in [('dense', 'release/Tensile'), ('panel', 'panel'), ('strip', 'strip')]}
    require(gate['images'] == images and gate['original'] == previous['build'], 'wrong gate provenance')
    digest = sha256(previous['build'].encode())
    files = sorted(path for path in (build / 'strip/library').rglob('*') if path.is_file())
    for path in [build / 'validate_strip', *files]:
        digest.update(str(path.relative_to(build)).encode() + b'\0' + sha256(path.read_bytes()).digest())
    digest.update(json.dumps(images, sort_keys=True).encode())
    require(digest.hexdigest() == gate['build'], 'wrong replay build')
    for arm in REPLAY[:-1]:
        require(gate['arms'][arm] == previous['arms'][arm], (arm, 'modified reference'))
    return gate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('raw', type=Path)
    parser.add_argument('--strip', action='store_true')
    parser.add_argument('--replay', action='store_true')
    args = parser.parse_args()
    bundle, solutions = build_check(args.build)
    if args.strip or args.replay:
        layouts = strip_check(args.build, bundle, solutions)
    count = 0
    for name, case in CASES.items():
        gate = json.loads((args.raw / name / 'gate.json').read_text())
        require(gate['build'] == build_id(args.build, case), (name, 'stale binaries'))
        symbol = solutions[case.pin]['kernelName']
        words = check_case(args.raw / name, case, gate, symbol, bundle)
        if args.replay:
            root = args.raw / 'strip' / name
            replay = replay_gate(args.build, root, gate)
            require(words == check_case(root, case, replay, symbol, bundle, layouts[case.pin]), name)
        count += words
    print('equal words per contrast', count)


if __name__ == '__main__':
    main()

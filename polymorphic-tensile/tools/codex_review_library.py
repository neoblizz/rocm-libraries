#!/usr/bin/env python3
"""Usage: codex_review_library.py R22 GFX_DIR --arch {942,950} [--output NEW_CSV] (offline phase 3 binding)."""

import argparse
from collections import Counter
from hashlib import sha256
from math import prod
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import zlib

import msgpack
import yaml

from codex_review_guard import csv_rows, table, write_rows
from codex_review_phase3 import ARMS, CELLS, check_snapshot, keyed
from codex_review_queue import BASE, require
from codex_review_sk4 import ALPHABET, LLVM, link, uid


SNAPSHOTS = {942: '490255e9efcb114f3796ef8daa10e5f786fa4fc0f0527215fceda50a550c882e',
             950: 'ab5a1b3b1d06794bedb97b01b6dea77c0e68f74b4e656805bbd114cbb24f3dd8'}


def encoded(number):
    require(isinstance(number, int) and not isinstance(number, bool) and 0 < number < 2**64, 'UID outside range')
    digits = ''
    while number:
        number, remainder = divmod(number, 62)
        digits = ALPHABET[remainder] + digits
    return '0u' + digits


def digest(folder):
    hashes = sha256()
    for path in sorted(folder.rglob('*'), key=lambda path: path.as_posix()):
        if path.is_file():
            hashes.update(f'{sha256(path.read_bytes()).hexdigest()}  {path.relative_to(folder)}\n'.encode())
    return hashes.hexdigest()


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate msgpack key')
    return result


def read(path):
    return msgpack.unpackb(zlib.decompress(path.read_bytes()), strict_map_key=False, object_pairs_hook=unique)


def bodies(image):
    listing = subprocess.check_output([LLVM / 'llvm-readelf', '-SW', '--dyn-syms', image], text=True)
    section, = re.findall(r'\.text +PROGBITS +([0-9a-f]+) +([0-9a-f]+) +([0-9a-f]+)', listing)
    start, offset, size = (int(field, 16) for field in section)
    code = image.read_bytes()[offset:offset + size]
    symbols = re.findall(r'\d+: +([0-9a-f]+) +0 FUNC +GLOBAL +PROTECTED +\d+ (\S+)', listing)
    ordered = sorted((int(base, 16) - start, name) for base, name in symbols)
    require(len(code) == size and ordered[0][0] == 0, 'ELF section')
    ends = [pos for pos, _ in ordered[1:]] + [size]
    result = {name: code[pos:end] for (pos, name), end in zip(ordered, ends, strict=True)}
    require(len(result) == len(ordered) and all(result.values()), 'symbol repetition or overlap')
    return result


def unbundle(path, arch, work):
    bundler = LLVM / 'clang-offload-bundler'
    targets = subprocess.check_output([bundler, '--type=o', '--list', f'--input={path}'], text=True).splitlines()
    target, = [name for name in targets if name.startswith('hip')]
    require(target.split(':')[0] == f'hipv4-amdgcn-amd-amdhsa--gfx{arch}', 'wrong GPU object')
    image = work / 'bundle.hsaco'
    subprocess.run([bundler, '--unbundle', '--type=o', f'--input={path}', f'--targets={target}',
                    f'--output={image}'], check=True)
    return bodies(image)


def validate_solution(arch, root, work, raw, pin, frozen, binding, actual):
    cell, arm = pin['cell'], pin['arm']
    tag = (arch, cell, arm)
    require(raw['customKernel']['name'] == raw['kernelName'], (tag, 'custom kernel identity'))
    local = int(binding[arm + '_built_index'])
    require(raw['libraryLogicIndex'] == local and raw['name'].replace('_K1_', '_') == pin['name'].replace('_K1_', '_'),
            (tag, 'solution identity'))
    is_dynamic = arm.startswith('sk4')
    info = raw['sizeMapping']
    expected = dict(macroTile=[int(frozen['mt0']), int(frozen['mt1']), 1], depthU=int(frozen['depthu']),
                    globalSplitU=int(frozen['gsu']) if arm == 'inc' else 0, streamKAtomic=0,
                    CUOccupancy=int(pin['occupancy']), tileProcessingStrategy='None' if arm == 'inc' else 'StreamK',
                    workAssignment='DynamicWorkQueue' if is_dynamic else 'StaticGrid')
    require(expected.items() <= info.items() and prod(info['workGroup']) == int(pin['threads']), (tag, 'mapping'))
    support = raw['internalArgsSupport']
    require(support.get('arrivalFixup', False) == is_dynamic and support.get('dynamicUnevenParts', False) == is_dynamic
            and not support.get('dynamicParallel', False), (tag, 'internal support'))
    if arm == 'inc':
        src = root / f'panel/logic{arch}' / binding['out_file']
        original = yaml.load(src.read_bytes(), Loader=yaml.CSafeLoader)['Solutions'][local]
        require(uid(original['SolutionUID']) == raw['solutionUid'], (tag, 'changed incumbent UID'))
    else:
        require(info['workspaceSizePerElemC'] == int(frozen['ws_bpe']), (tag, 'workspace bytes'))
    source = root / 'replay' / f'{arch}_{cell}_{arm}.s'
    reference = bodies(link(source, work, arch))[pin['symbol']]
    require(actual.startswith(reference) and len(actual) - len(reference) < 256 and not any(actual[len(reference):]),
            (tag, 'machine code or padding changed'))
    return dict(arch=arch, cell=cell, arm=arm, index=raw['index'], uid=encoded(raw['solutionUid']),
                source_index=binding['src_solution'], local=local, name=raw['name'], kernel=raw['kernelName'],
                occupancy=info['CUOccupancy'], code_sha=sha256(reference).hexdigest())


def changed(left, right):
    return (left.keys() ^ right.keys()) | {key for key in left.keys() & right.keys() if left[key] != right[key]}


def arguments(before, after, removed, added, tag):
    left, right = (row['customKernel']['args'] for row in (before, after))
    require([arg['semantic'] for arg in left if arg not in right] == removed and
            [arg['semantic'] for arg in right if arg not in left] == added, (tag, 'argument delta'))
    require([arg for arg in left if arg in right] == [arg for arg in right if arg in left], (tag, 'argument order'))


def closure(arch, cell, entries):
    tag = (arch, cell)
    incumbent, static, queue, steal = (entries[str(cell), arm] for arm in ARMS)
    identity = {'index', 'solutionUid', 'libraryLogicIndex', 'name', 'kernelName', 'customKernel'}
    schedule = identity | {'internalArgsSupport', 'sizeMapping'}
    require(changed(queue, steal) == identity and changed(queue['customKernel'], steal['customKernel']) == {'name'},
            (tag, 'queue vs stealing'))
    require(changed(static, queue) == schedule and changed(static['sizeMapping'], queue['sizeMapping']) ==
            {'workAssignment'} and changed(static['internalArgsSupport'], queue['internalArgsSupport']) ==
            {'arrivalFixup', 'dynamicUnevenParts', 'perTileExtraIters'} and
            changed(static['customKernel'], queue['customKernel']) == {'name', 'args'}, (tag, 'static vs dynamic'))
    arguments(static, queue, ['MagicNumberItersPerTile', 'MagicShiftItersPerTile', 'SKItersPerWG', 'SKTilesAndSplit'],
              ['TotalItems', 'SKTiles', 'SKSplit', 'SKItersPerWI'], tag)
    require(incumbent['hardwarePredicate'] == static['hardwarePredicate'], (tag, 'hardware'))
    if arch in (942, 950):
        sync = arch == 942 and cell in (38, 41, 42)
        require(changed(incumbent, static) == schedule | {'taskPredicate', 'problemPredicate'} and
                changed(incumbent['internalArgsSupport'], static['internalArgsSupport']) == {'gsu', 'perTileExtraIters'}
                and changed(incumbent['sizeMapping'], static['sizeMapping']) ==
                {'globalAccumulation', 'globalSplitU', 'tileProcessingStrategy'}, (tag, 'incumbent vs static'))
        require([entry['sizeMapping']['globalAccumulation'] for entry in (incumbent, static)] ==
                [3 if sync else 2, 4], tag)
        require(incumbent['taskPredicate'] == dict(type='And', value=[dict(type='WorkspaceCheck'),
                                                                      dict(type='LaunchLimits')]) and
                static['taskPredicate'] == dict(type='WorkspaceCheck'), (tag, 'task'))
        previous = incumbent['problemPredicate']['value']
        drops = ['WorkgroupNumberCheck', 'GlobalSplitUCheckMinK']
        if sync:
            drops.insert(1, 'DeterministicMode')
            require(dict(type='DeterministicMode', value=False) in previous, (tag, 'deterministic predicate'))
        if sync or (arch == 942 and cell == 22):
            check, = [item for item in previous if item['type'] == 'SynchronizerSizeCheck']
            require(check['value'][-1] == -1, (tag, 'incumbent GSU'))
            replacement = dict(check, value=check['value'][:-1] + [0])
            previous = [replacement if item == check else item for item in previous]
        require([item['type'] for item in previous if item['type'] in drops] == drops and
                static['problemPredicate'] == dict(type='And', value=[item for item in previous
                                                                      if item['type'] not in drops]), (tag, 'problem'))
        require(changed(incumbent['customKernel'], static['customKernel']) == {'name', 'args', 'grid'} and
                incumbent['customKernel']['grid'] == ['TilesXYBatchGSU', 'One', 'One'] and
                static['customKernel']['grid'] == ['PersistentWithBatch', 'One', 'One'], (tag, 'grid'))
        removed = ['AddressTD', 'Synchronizer', 'GSUSync'] if sync else []
        arguments(incumbent, static, removed, ['AddressWorkspace', 'AddressFlags', 'ItersPerTile',
                                              'MagicNumberItersPerTile', 'MagicShiftItersPerTile', 'SKItersPerWG',
                                              'SKGrid', 'SKTilesAndSplit'], tag)


def verify(root, folder, arch, work):
    report = root / 'replay/report.csv'
    check_snapshot(root / 'panel', report)
    require(digest(folder) == SNAPSHOTS[arch], 'library snapshot changed')
    total = len(CELLS[arch]) * len(ARMS)
    pins = {row['symbol']: row for row in csv_rows(report) if int(row['arch']) == arch}
    require(len(pins) == total, 'reused symbol')
    frozen = keyed(table(BASE, f'data/feature_enable_p2_frozen_gfx{arch}.csv'), 'cell')
    bindings = keyed(csv_rows(root / f'panel/logic{arch}/manifest.csv'), 'cell')
    uid_map = read(folder / f'TensileLiteLibrary_lazy_gfx{arch}_UidMapping.dat.zlib')
    index_map = read(folder / f'TensileLiteLibrary_lazy_gfx{arch}_Mapping.dat.zlib')
    require(set(uid_map.values()) == set(range(total)) and len(uid_map) == total, 'UID map coverage')
    require({name + '.co' for name in index_map.values()} == {path.name for path in folder.glob('TensileLibrary_*.co')},
            'code object coverage')
    results, entries = [], {}
    for base, bundle in sorted(index_map.items()):
        library = read(folder / (bundle + '.dat.zlib'))
        raw_rows = library['solutions']
        require([entry['index'] for entry in raw_rows] == list(range(base, base + len(raw_rows))), 'index range')
        actual = unbundle(folder / (bundle + '.co'), arch, work)
        require(set(actual) == {entry['kernelName'] for entry in raw_rows}, 'unaccounted exports')
        dimensions = [dict(type=field, index=0) for field in ('FreeSizeA', 'FreeSizeB', 'BatchSize', 'BoundSize')]
        require(all(section['library']['properties'] == dimensions for section in library['library']['rows']),
                'unexpected matching key')
        exact = Counter((tuple(item['key']), item['index']) for section in library['library']['rows']
                        for item in section['library']['table'])
        required = Counter()
        for raw in raw_rows:
            pin = pins.pop(raw['kernelName'])
            binding = bindings[pin['cell'],]
            if pin['arm'] == 'inc':
                required[tuple(map(int, binding['size'].split()[:4])), raw['index']] += 1
            require(uid_map.pop(raw['solutionUid']) == raw['index'], 'UID map mismatch')
            result = validate_solution(arch, root, work, raw, pin, frozen[pin['cell'],], binding, actual[pin['symbol']])
            results.append(result)
            entries[pin['cell'], pin['arm']] = raw
        require(exact == required, ('unexpected dispatch', exact, required))
    require(not pins and not uid_map and len(results) == total, 'incomplete bindings')
    print(arch, 'bundles', len(index_map), 'UID/index and machine-code matches', total)
    by_arm = keyed(results, 'cell', 'arm')
    for cell in CELLS[arch]:
        closure(arch, cell, entries)
        print(arch, cell, 'indices', *(by_arm[str(cell), arm]['index'] for arm in ARMS))
    print(arch, 'verified static-to-queue ABI and queue-to-steal identity-only host changes', len(CELLS[arch]))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--arch', type=int, required=True, choices=SNAPSHOTS)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        bindings = verify(args.root, args.folder, args.arch, Path(folder))
    if args.output:
        require(not args.output.exists(), 'output already exists')
        write_rows(args.output, bindings)


if __name__ == '__main__':
    main()

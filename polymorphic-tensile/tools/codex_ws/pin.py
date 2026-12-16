#!/usr/bin/env python3
"""Usage: pin.py PREPARED_DIR BUILT_GFX942_DIR > pins.json  (CPU, scoped library only)."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import zlib
from pathlib import Path

import msgpack


def sha(data):
    return hashlib.sha256(data).hexdigest()


def uid_value(uid):
    if not re.fullmatch('0u[1-9A-Za-z][0-9A-Za-z]{0,10}', uid):
        raise ValueError('noncanonical UID')
    value = 0
    for digit in uid[2:]:
        value = value * 62 + '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'.index(digit)
    if value >= 2**64:
        raise ValueError('overflow UID')
    return value


def text(image):
    table = subprocess.check_output(['readelf', '-SW', image], text=True)
    section, = re.findall(r'\[\s*\d+\]\s+\.text\s+PROGBITS\s+(\w+)\s+(\w+)\s+(\w+)', table)
    address, offset, size = [int(value, 16) for value in section]
    return address, image.read_bytes()[offset:offset + size]


def compare(bundle, records, root, temp):
    linked = temp / 'linked.co'
    subprocess.run(['/opt/rocm/llvm/bin/clang-offload-bundler', '-type=o', f'-input={bundle}',
                    '-unbundle', '-targets=hipv4-amdgcn-amd-amdhsa--gfx942', f'-output={linked}'], check=True)
    address, code = text(linked)
    symbols = subprocess.check_output(['readelf', '--dyn-syms', '--wide', linked], text=True)
    functions = re.findall(r'\d+:\s+(\w+)\s+\d+ FUNC\s+GLOBAL PROTECTED\s+\d+ (\S+)', symbols)
    if len(functions) != len(records) or {name for _, name in functions} != set(records):
        raise ValueError('code object symbol set mismatch')
    for value, name in functions:
        cell, arm = records[name]
        obj = temp / 'check.o'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-x', 'assembler', '--target=amdgcn-amd-amdhsa',
                        '-mcode-object-version=4', '-c', '-mcpu=gfx942', '-mwavefrontsize64',
                        root / arm / f'{cell}.s', '-o', obj], check=True)
        _, expected = text(obj)
        start = int(value, 16) - address
        if not expected or start < 0 or code[start:start + len(expected)] != expected:
            raise ValueError((cell, arm, 'body is not the CPU-gated assembly'))


def pin(root, library):
    plan = json.loads((root / 'plan.json').read_text())
    lookup = {variant['kernel']: (cell, arm, variant) for cell, row in plan.items()
              for arm, variant in row['arms'].items()}
    pins = {}
    indices = set()
    for path in sorted(library.glob('TensileLibrary_*_Contraction_*.dat.zlib')):
        data = msgpack.unpackb(zlib.decompress(path.read_bytes()), strict_map_key=False)
        bundle = path.with_suffix('').with_suffix('.co')
        records = {}
        for entry in data['solutions']:
            name = entry['kernelName']
            cell, arm, variant = lookup.pop(name)
            records[name] = cell, arm
            mapping = entry['sizeMapping']
            support = entry['internalArgsSupport']
            dynamic = arm != 'A'
            expected = dict(workAssignment='DynamicWorkQueue' if dynamic else 'StaticGrid',
                            tileProcessingStrategy='StreamK' if dynamic else 'None',
                            streamKAtomic=0, CUOccupancy=variant['occupancy'])
            if dynamic:
                expected.update(globalSplitU=0, workspaceSizePerElemC=4)
                if not support['arrivalFixup'] or not support['dynamicUnevenParts'] or support['gsu']:
                    raise ValueError('unexpected queue capability')
            uid = entry['solutionUid']
            if (not expected.items() <= mapping.items() or not isinstance(uid, int)
                    or isinstance(uid, bool) or uid != uid_value(variant['uid'])):
                raise ValueError((cell, arm, 'metadata mismatch'))
            index = entry['index']
            if not isinstance(index, int) or isinstance(index, bool) or index < 0 or index in indices:
                raise ValueError('invalid or duplicate index')
            indices.add(index)
            pins[cell + arm] = dict(index=index, solution=sha(entry['name'].encode()),
                                    bundle=sha(bundle.read_bytes()), metadata=sha(path.read_bytes()))
        with tempfile.TemporaryDirectory() as directory:
            compare(bundle, records, root, Path(directory))
    if lookup or len(pins) != 12:
        raise ValueError('not all 12 arms bound')
    probes = {cell: sha((root / 'witness' / f'{cell}.co').read_bytes()) for cell in plan}
    if probes != json.loads((root / 'witness/hashes.json').read_text()):
        raise ValueError('probe image mismatch')
    return dict(pins=pins, probes=probes, plan=sha((root / 'plan.json').read_bytes()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prepared', type=Path)
    parser.add_argument('library', type=Path)
    args = parser.parse_args()
    print(json.dumps(pin(args.prepared, args.library), indent=2, sort_keys=True))

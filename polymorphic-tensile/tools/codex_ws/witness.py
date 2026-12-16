#!/usr/bin/env python3
"""Usage: witness.py PREPARED_DIR  (CPU-only, builds separate, never-timed probe objects)."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

import yaml


def packet(text, arm, record):
    metadata = yaml.safe_load(text.split('.amdgpu_metadata\n')[1].split('.end_amdgpu_metadata')[0])
    kernel, = metadata['amdhsa.kernels']
    fields = {argument['.name']: (argument['.offset'], argument['.size']) for argument in kernel['.args']}
    shape = ['SizesFree0', 'SizesFree1', 'SizesFree2', 'SizesSum0']
    expected = {name: (16 + 4 * index, 4) for index, name in enumerate(shape)}
    if arm != 'A':
        dynamic = ['ItersPerTile', 'TotalItems', 'SKTiles', 'SKSplit', 'SKItersPerWI', 'SKGrid']
        expected.update({name: (72 + 4 * index, 4) for index, name in enumerate(dynamic)})
        expected.update(AddressFlags=(64, 8), AddressWS=(104, 8))
    if kernel['.name'] != record['kernel'] or not expected.items() <= fields.items():
        raise ValueError('wrong symbol or argument ABI')
    if text.count('Fetch stolen work item index') != int(arm == 'S'):
        raise ValueError('wrong number of steal sites')
    if text.count('Fetch next work item index') != int(arm != 'A'):
        raise ValueError('wrong number of home sites')


def instrument(text):
    """Count valid tickets and misses separately at the two pops, before either rejoins."""
    for kind, offset, following in [('next', 8, 's_cmp_ge_u32'), ('stolen', 4, 'label_SK_FetchDone:')]:
        site = re.compile(
            rf'^s_atomic_inc (s17|s49), (s\[14:15\]), 0 glc +// Fetch {kind} work item index\n'
            r's_waitcnt lgkmcnt\(0\) +// Wait for scalar memory op\n'
            rf's_lshl_b32 \1, \1, 3\ns_add_u32 \1, \1, s12\n(?={following})', re.M)
        match, = site.finditer(text)
        ticket, address = match.groups()
        payload = (f's_cmp_lt_u32 {ticket}, s[sgprTotalItems]\n'
                   's_cselect_b32 s13, 1, 0x10000\n'
                   f's_atomic_add s13, {address}, {offset}\n'
                   's_waitcnt lgkmcnt(0)\n')
        text = text[:match.end()] + payload + text[match.end():]
    return text


def build(root):
    plan = json.loads((root / 'plan.json').read_text())
    output = root / 'witness'
    output.mkdir(exist_ok=True)
    hashes = {}
    for cell, study in plan.items():
        for arm in ('A', 'Q', 'S'):
            assembly = (root / arm / f'{cell}.s').read_text()
            packet(assembly, arm, study['arms'][arm])
        source, obj, image = (output / f'{cell}.{extension}' for extension in ('s', 'o', 'co'))
        source.write_text(instrument(assembly))
        subprocess.run(['/opt/rocm/bin/amdclang++', '-x', 'assembler', '--target=amdgcn-amd-amdhsa',
                        '-mcode-object-version=4', '-c', '-mcpu=gfx942', '-mwavefrontsize64',
                        source, '-o', obj], check=True)
        subprocess.run(['/opt/rocm/llvm/bin/ld.lld', '-shared', obj, '-o', image], check=True)
        hashes[cell] = hashlib.sha256(image.read_bytes()).hexdigest()
    (output / 'hashes.json').write_text(json.dumps(hashes, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    build(parser.parse_args().root)

#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/abi.py [--write] — CPU-only packed launch sizes."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import yaml

from panel import ID, OUT, TEST, digest, publish, require
from topology import binding

from codex_mech_local import LIB, OBJECTS, SOLUTION
from codex_review_library import LLVM, unbundle


ABI = OUT / 'abi.json'


def read_abi():
    path = LIB / (SOLUTION + '.co')
    require(digest(path.read_bytes()) == OBJECTS[path.name], 'object changed')
    with TemporaryDirectory() as directory:
        unbundle(path, 1201, Path(directory))
        text = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', Path(directory) / 'bundle.hsaco'], text=True)
    entries = {}
    pending = {pin.symbol_sha256: index for index, pin in binding().items() if index in ID + TEST}
    for note in text.split('AMDGPU Metadata:\n')[1:]:
        kernel, = yaml.load(note.lstrip().split('\n...')[0], Loader=yaml.CSafeLoader)['amdhsa.kernels']
        symbol = digest(kernel['.name'].encode())
        if symbol not in pending:
            continue
        index = str(pending[symbol])
        fields = kernel['.args']
        last = fields[-1]
        size = last['.size'] + last['.offset']
        require(index not in entries and kernel['.kernarg_segment_size'] == 208 and last['.name'] == 'batchOffsetB'
                and size in (204, 208) and size == max(item['.offset'] + item['.size'] for item in fields),
                'unexpected packet ABI')
        entries[index] = dict(symbol_sha256=symbol, segment=208, packed=size, last_offset=last['.offset'])
    require(set(map(int, entries)) == set(ID + TEST), 'missing symbol')
    return dict(code_object=OBJECTS[path.name], sizes=dict(sorted(entries.items())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    publish(ABI, read_abi(), options.write)

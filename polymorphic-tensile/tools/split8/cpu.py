#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m split8.cpu PACKED_TSV BUILD_AND_IMAGE_HASHES [--write]."""

import argparse
from collections import Counter
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from codex_review_library import LLVM
from graph_origami.evidence import ROOT, encode, publish, require, sha, unique
from split8.protocol import OUT, PLAN, helper, plan, table
from split8.screen import ROOTS


def receipt(packed, manifest):
    frame = plan()
    require(packed == table(frame, output=True), 'mismatched CPU argument bytes or workspace')
    fields = ['pack.cpp', 'pack', 'tensilelite/libtensilelite-host.so', 'probe.cpp', 'probe', 'hip']
    targets = dict(zip(fields, manifest[:6], strict=True))
    require(all(len(value) == 64 and int(value, 16) for value in targets.values()), 'build hash')
    require(manifest[6] == sha(packed) + '  packed.tsv' and targets[fields[2]] == frame['libraries'][fields[2]],
            'wrong packer or transcript')
    with TemporaryDirectory() as temp:
        folder = Path(temp) / 'build'
        subprocess.run([ROOT / 'tools/split8/build.sh', 'prepare', folder], check=True)
        for name in ('probe.cpp', 'pack.cpp'):
            require(sha((folder / name).read_bytes()) == targets[name], 'wrong compiled source')
    images = unique((path, digest) for digest, path in (line.split() for line in manifest[7:]))
    expected = {kind + '/' + name: digest for kind, info in frame['releases'].items()
                for name, digest in info['images'].items()}
    require(images == expected, 'image drift')
    symbols = {}
    for kind, root in ROOTS.items():
        image = root / 'Kernels.so-000-gfx942.hsaco'
        require(sha(image.read_bytes()) == images[kind + '/' + image.name], 'helper changed')
        notes = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', image], text=True)
        names = Counter(helper(row) for row in frame['rows'] if row['release'] == kind)
        for name in names:
            require(sum(line.split() == ['.name:', name] for line in notes.splitlines()) == 1, 'helper symbol')
        symbols[kind] = names
    return dict(plan_sha256=PLAN, packed_sha256=sha(packed), packets=len(packed.splitlines()),
                inputs_sha256=sha(table(frame)), build=targets, device_images=len(images), helpers=symbols)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packed', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = receipt(args.packed.read_bytes(), args.manifest.read_text().splitlines())
    publish(OUT / 'cpu.json', encode(result), args.write)

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.extract (CPU, immutable release to private scratch)."""

from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory

import msgpack

from codex_review_library import LLVM, unbundle
from ga3_10.frame import DATA, exposed
from graph_origami.evidence import encode, require, sha, unique
from perfwave9.inventory import RELEASES


ORIGINAL = DATA / 'original'


def notes(raw):
    while raw:
        names, size, kind = struct.unpack_from('<III', raw)
        start = 12 + ((names + 3) & ~3)
        require(kind == 32 and raw[12:12 + names] == b'AMDGPU\0', 'unexpected AMDGPU ELF note')
        note = raw[start:start + size]
        kernel, = msgpack.unpackb(note)['amdhsa.kernels']
        yield kernel['.name'], note
        raw = raw[start + ((size + 3) & ~3):]


def disassembly(image, ranges):
    intervals = iter(sorted(ranges))
    start, stop, folder = next(intervals)
    lines = []
    with subprocess.Popen([LLVM / 'llvm-objdump', '-d', '--mcpu=gfx942', f'--start-address={start}',
                           f'--stop-address={max(ranges)[1]}', image], stdout=subprocess.PIPE) as process:
        current = 0
        for line in process.stdout:
            if line.startswith(b'\t'):
                if b'// ' not in line:
                    continue
                current = int(line.rsplit(b'// ', 1)[1].split(b':', 1)[0], 16)
            elif line[:1] == b'0':
                current = int(line[:16], 16)
            else:
                continue
            if current >= stop:
                (folder / 'isa').write_bytes(b''.join(lines))
                start, stop, folder = next(intervals)
                lines = []
            if start <= current < stop:
                lines.append(line)
        require(process.wait() == 0 and lines and next(intervals, None) is None, 'incomplete disassembly')
        (folder / 'isa').write_bytes(b''.join(lines))


def extract(job):
    image, digest, rows = job
    require(sha(image.read_bytes()) == digest, 'different code object')
    with TemporaryDirectory(dir=DATA) as temp:
        folder = Path(temp)
        bodies = unbundle(image, 942, folder)
        names = unique((sha(name.encode()), name) for name in bodies)
        code = folder / 'bundle.hsaco'
        listing = subprocess.check_output([LLVM / 'llvm-readelf', '-SW', '--dyn-syms', code], text=True)
        symbols = unique((name, int(value, 16)) for value, name in re.findall(
            r'\d+: +([0-9a-f]+) +\d+ (?:FUNC|OBJECT) +GLOBAL +PROTECTED +\d+ (\S+)', listing))
        sections = unique((section, tuple(int(field, 16) for field in values)) for section, *values in re.findall(
            r'\] (\.note|\.rodata) +\S+ +([0-9a-f]+) +([0-9a-f]+) +([0-9a-f]+)', listing))
        raw = code.read_bytes()
        _, offset, size = sections['.note']
        metadata = unique(notes(raw[offset:offset + size]))
        base, offset, size = sections['.rodata']
        ranges = []
        for row in rows:
            name = names[row['symbol']]
            entry = symbols[name]
            kd = symbols[name + '.kd']
            start = offset + kd - base
            descriptor = raw[start:start + 64]
            body = bodies[name]
            require(sha(body) == row['body'] and 0 <= kd - base <= size - 64
                    and struct.unpack_from('<q', descriptor, 16)[0] + kd == entry, 'descriptor or body drift')
            target = ORIGINAL / row['id']
            target.mkdir(parents=True, exist_ok=True)
            (target / 'body').write_bytes(body)
            (target / 'descriptor').write_bytes(descriptor)
            (target / 'note').write_bytes(metadata[name])
            (target / 'identity.json').write_bytes(encode(dict(entry=entry, kd=kd, body=row['body'],
                                                              descriptor=sha(descriptor), note=sha(metadata[name]))))
            ranges.append((entry, entry + len(body), target))
        disassembly(code, ranges)
    return len(rows)


def main():
    rows, build = exposed()
    by_file = defaultdict(list)
    for row, kernel, *_ in rows.values():
        release = row['release']
        filename = kernel['table'] + '.co'
        by_file[RELEASES[release] / filename, build['releases'][release][filename]].append(row)
    jobs = [(image, digest, group) for (image, digest), group in sorted(by_file.items())]
    with ProcessPoolExecutor(2) as pool:
        print('Verified bodies per release object:', list(pool.map(extract, jobs)))


if __name__ == '__main__':
    main()

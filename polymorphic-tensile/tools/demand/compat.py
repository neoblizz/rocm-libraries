#!/usr/bin/env python3
"""Usage: python3 -B tools/demand/compat.py [--write] (CPU only, compares both private builds)."""

import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from guard import DATA, capture, check, digest, encode, sha, stamp
from probe import OUT, PLAN, pins, revision_time


ORIGINAL = '59a2510d33042dc1050509354b05b1d2b773279f'
LLVM = Path('/opt/rocm/llvm/bin')


def inspect(binary):
    with TemporaryDirectory() as temp:
        (Path(temp) / 'reader').write_bytes(binary.read_bytes())
        subprocess.run([LLVM / 'llvm-objdump', '--offloading', 'reader'], cwd=temp, check=True,
                       stdout=subprocess.DEVNULL)
        image, = Path(temp).glob('*.hipv4-amdgcn-amd-amdhsa--gfx942')
        isa = subprocess.check_output([LLVM / 'llvm-objdump', '-d', image.name], cwd=temp)
        sections = {}
        for name in ('.note', '.rodata', '.text'):
            subprocess.run([LLVM / 'llvm-objcopy', '--dump-section', f'{name}=section', image, '/dev/null'],
                           cwd=temp, check=True)
            sections[name] = digest(Path(temp) / 'section')
        symbols = subprocess.check_output(['readelf', '-Ws', binary], text=True)
        return dict(reader=digest(binary), image=digest(image), isa=sha(isa), sections=sections,
                    requires_c23='__isoc23_strtoul@GLIBC_2.38' in symbols)


def evidence():
    raw = subprocess.check_output(['git', 'show', f'{ORIGINAL}:polymorphic-tensile/graph/origami/demand/{PLAN}'])
    plan = json.loads(raw)
    refusal = DATA / 'acquisition/00'
    receipt = capture(refusal)
    check(receipt['pins'] == pins(plan, ORIGINAL, 0) and receipt['rc'] == 1 and receipt['outcome'] == 'failed'
          and receipt['stdout_sha256'] == sha(b'') and revision_time(ORIGINAL) < stamp(receipt['started'])
          < stamp(receipt['ended']), 'not the archived failure')
    message = (refusal / 'stderr').read_bytes()
    pattern = rb"([^\n]+/reader): /lib/x86_64-linux-gnu/libc.so.6: version `GLIBC_2.38' not found \(required by \1\)\n"
    match = re.fullmatch(pattern, message)
    check(match, 'not a loader refusal')
    original = inspect(DATA / 'mi/reader')
    replacement = inspect(DATA / 'compat/reader')
    check(all(original[key] == plan[key] for key in ('image', 'reader', 'isa'))
          and original['requires_c23'] and not replacement['requires_c23']
          and original['sections'] == replacement['sections'] and original['isa'] == replacement['isa'],
          'changed device code or host dependency')
    record = dict(environment='MI300X bare node', receipt=receipt, original=original,
                  replacement=replacement, host_glibc='2.35', classification='loader_refusal_before_main',
                  stderr_redacted=message.replace(match[1], b'READER').decode('ascii'))
    return record, dict(plan, reader=replacement['reader'], image=replacement['image'])


if __name__ == '__main__':
    failed, latest = evidence()
    for file, value in [('refused.json', failed), (PLAN, latest)]:
        if sys.argv[1:] == ['--write']:
            (OUT / file).write_bytes(encode(value))
        check((OUT / file).read_bytes() == encode(value), 'registration mismatch')
        print(file, digest(OUT / file))

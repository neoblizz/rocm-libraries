#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m gfx1201_10.issue_decode [--write]. Offline WGM branch proof."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from codex_review_library import LLVM, read, unbundle
from gfx1201_9.panel import LIB, json_lines, read_lines
from gfx1201_10.single import CASES, INVENTORY, OUT
from graph_origami.evidence import parse, publish, require, sha, unique


WINDOWS = OUT / 'paths.jsonl'
INSTRUCTION = re.compile(r'^\s*(\S+)\s*(.*?)\s+// ([0-9A-F]+): ((?:[0-9A-F]{8} ?)+)\s*$', re.M)
VALU = {'v_cvt_f64_u32_e32': 6, 'v_rcp_f64_e32': 3, 'v_mul_f64_e32': 3, 'v_cvt_u32_f64_e32': 3,
        'v_mul_lo_u32': 4, 'v_sub_nc_u32_e32': 4, 'v_cmp_ge_u32_e64': 3, 'v_add_nc_u32_e64': 3,
        'v_readfirstlane_b32': 4}
SCALAR = {'s_delay_alu', 's_mov_b32', 's_mul_i32', 's_wait_alu', 's_sub_co_u32', 's_add_co_u32',
          's_cmp_eq_u32', 's_cmov_b32', 's_cmp_ge_u32', 's_cselect_b32'}


def target(offset, instruction):
    opcode, _, raw = instruction
    displacement = int.from_bytes(raw[:2], 'little', signed=True)
    require(opcode == 's_cbranch_scc1' and len(raw) == 4 and raw[2:] == b'\xa2\xbf' and displacement > 0,
            'not a direct forward SCC1 branch')
    return offset + 4 * (1 + displacement)


def window(code, start, instructions):
    def take(offset):
        require(offset in instructions, 'missing instruction in WGM window')
        opcode, operands, raw = instructions[offset]
        require(code[offset:offset + len(raw)] == raw, 'different dispatch text')
        return opcode, operands, raw

    decoded = take(start)
    match = re.fullmatch(r'(s\d+), s\d+', decoded[1])
    require(decoded[0] == 's_sext_i32_i16' and match, 'not the signed 16-bit layout')
    register = match[1]
    offset = start + len(decoded[2])
    destinations = []
    for compare, value in [('s_cmp_gt_i32', 1), ('s_cmp_ge_i32', 0)]:
        while take(offset)[0] in ('s_wait_alu', 's_delay_alu'):
            offset += len(take(offset)[2])
        opcode, operands, raw = take(offset)
        require((opcode, operands) == (compare, f'{register}, {value}'), 'different WGM predicate')
        offset += len(raw)
        destinations.append(target(offset, take(offset)))
        offset += 4
    positive, join = destinations
    require(offset < positive < join < len(code) and take(offset)[0] == 's_abs_i32', 'invalid WGM targets')
    take(join)
    offset = positive
    vector, scalar = Counter(), Counter()
    while offset < join:
        opcode, _, raw = take(offset)
        require(opcode in VALU or opcode in SCALAR, 'unmodeled positive instruction: ' + opcode)
        counts = vector if opcode in VALU else scalar
        counts[opcode] += 1
        offset += len(raw)
    require(offset == join and vector == VALU, 'unexpected vector work in the WGM path')
    return dict(decode=start, positive=positive, join=join, window=sha(code[start:join]),
                positive_bytes=sha(code[positive:join]), vector=vector, scalar=scalar, valu_slots=sum(vector.values()))


def decode(image, address, body):
    text = subprocess.check_output([LLVM / 'llvm-objdump', '-d', '--mcpu=gfx1201', f'--start-address={address}',
                                    f'--stop-address={address + min(8192, len(body))}', image], text=True)
    instructions = unique((int(offset, 16) - address, (opcode, operands,
                           b''.join(int(word, 16).to_bytes(4, 'little') for word in words.split())))
                          for opcode, operands, offset, words in INSTRUCTION.findall(text))
    starts = [offset for offset, value in instructions.items() if value[0] == 's_sext_i32_i16']
    require(len(starts) == 1, 'ambiguous WGM predicate')
    return window(body, starts[0], instructions)


def proofs():
    rows = read_lines(CASES)
    tables = parse(INVENTORY.read_bytes())['tables']
    groups = defaultdict(list)
    for row in rows:
        groups[row['file']].append(row)
    results = {}
    for name, entries in groups.items():
        info = tables[name]
        library = LIB / info['release']
        bundled = LIB / (library.name.removesuffix('.dat.zlib') + '.co')
        require(sha(library.read_bytes()) == info['release_sha256'] and
                sha(bundled.read_bytes()) == info['co_sha256'], 'changed library')
        records = unique((item['index'], item) for item in read(library)['solutions'])
        with TemporaryDirectory() as temporary:
            bodies = unbundle(bundled, 1201, Path(temporary))
            image = Path(temporary) / 'bundle.hsaco'
            listing = subprocess.check_output([LLVM / 'llvm-readelf', '-W', '--dyn-syms', image], text=True)
            addresses = unique((fields[-1], int(fields[1], 16)) for line in listing.splitlines()
                               if ' FUNC ' in line for fields in [line.split()])
            for row in entries:
                symbol = records[row['solution_index']]['kernelName']
                body = bodies[symbol]
                require(sha(body) == row['body'] and sha(body.rstrip(b'\0')) == row['code'] and
                        sha(symbol.encode()) == row['symbol'], 'wrong body')
                proof = decode(image, addresses[symbol], body)
                results[row['id']] = dict(id=row['id'], uid=row['uid'], code=row['code'], **proof)
    return [results[row['id']] for row in rows]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    rows = proofs()
    publish(WINDOWS, json_lines(rows), args.write)
    print('WGM vector slots:', Counter(row['valu_slots'] for row in rows))

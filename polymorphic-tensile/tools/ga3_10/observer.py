#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.observer [--case ID] [--write]. CPU only, never installed."""

import argparse
from bisect import bisect_left
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import re
import struct
import subprocess

import msgpack

from codex_review_library import LLVM
from ga3_10.extract import ORIGINAL
from ga3_10.frame import DATA, OUT, exposed
from graph_origami.evidence import parse, publish, require, sha, unique
from perfwave9.panel import compact


COPIES = DATA / 'copies'
MANIFEST = OUT / 'observers.json'
POINTER = (0xaa4337cc, 0xbbfedc21)


def decode(folder):
    identity = parse((folder / 'identity.json').read_bytes())
    entry = identity['entry']
    data = (folder / 'isa').read_text()
    labels = unique((name, int(address, 16) - entry) for address, name in
                    re.findall(r'^([a-f0-9]+) <label_(\S+)>:', data, re.M))
    code = (folder / 'body').read_bytes()
    instructions = {}
    for text, address, words in re.findall(r'^\t(.+?)\s*// ([0-9A-Fa-f]+): ([A-F0-9a-f ]+)$', data, re.M):
        offset = int(address, 16) - entry
        raw = b''.join(struct.pack('<I', int(word, 16)) for word in words.split())
        require(code[offset:offset + len(raw)] == raw and offset not in instructions, 'disassembly drift')
        instructions[offset] = text.strip(), len(raw)
    require(sha(code) == identity['body'] and min(instructions) == 0, 'wrong entry')
    return identity, labels, instructions, code


def stamp(register):
    return f's_memrealtime s[100:101]\ns_waitcnt lgkmcnt(0)\ns_mov_b32 s{register}, s100'


def marks(labels, instructions):
    offsets = sorted(instructions)
    operations = {offset: instructions[offset][0] for offset in offsets}
    entry = labels['common_kernel_entry']
    require(operations[entry] == 's_mov_b32 s2, s13', 'different preload')
    require(not any(re.search(r'\bs(?:\[\d+:)?(?:9[2-9]|10[01])\b', text) for text in operations.values()),
            'observer SGPR not free')
    wait = labels['last_gsu_wg_busy_waiting']
    partial = labels['partial_write']
    reducer = labels['reduction_body']
    stop = labels['Reduction_End']
    skip = labels['reduction_skip']
    atomic, = (offset for offset in offsets if operations[offset].startswith('s_atomic_dec '))
    fence, ticket, decrement = offsets[bisect_left(offsets, atomic) - 3:bisect_left(offsets, atomic)]
    require(labels['Reduction_Start'] < wait < partial < fence < atomic < skip < reducer < stop
            and operations[fence].startswith('s_waitcnt vmcnt(0)') and operations[ticket].startswith('s_and_b32 ')
            and operations[decrement].startswith('s_sub_u32 '), 'unknown election')
    index = bisect_left(offsets, wait)
    shift, low, high, ready, compare, branch, minus, test, choose = offsets[index - 9:index]
    key = re.fullmatch(r's_lshl_b32 (s\d+), s\d+, 2', operations[shift])
    require(key and operations[low].startswith('s_add_u32 ') and operations[low].endswith(', ' + key[1])
            and operations[high].startswith('s_addc_u32 ') and operations[ready].startswith('s_and_b32 ')
            and operations[compare].endswith(', 2') and operations[branch].endswith('label_partial_write')
            and operations[minus].startswith('s_sub_u32 ') and operations[test].startswith('s_cmp_eq_u32 ')
            and operations[choose].endswith('label_partial_write'), 'unknown wave-indexed sync')
    common = [location for index, location in enumerate(offsets[:-2]) if location < ready
              and operations[location].startswith('s_and_b32 ') and operations[location].endswith(', 0xfff')
              and operations[offsets[index + 1]].startswith('s_cmp_eq_u32 ')
              and operations[offsets[index + 1]].endswith(', 1')
              and operations[offsets[index + 2]].endswith(', s5, 0xff')]
    require(len(common) == 1, f'no unique summation cut: {common}')
    start = f'''{stamp(92)}
v_readfirstlane_b32 s98, v0
s_lshl_b32 s93, s13, 2
s_lshr_b32 s98, s98, 6
s_add_u32 s98, s93, s98
s_mov_b32 s93, 0
s_mov_b64 s[94:95], 0
s_mov_b64 s[96:97], 0
s_mov_b32 s99, 0'''
    finish = f'''s_waitcnt vmcnt(0) lgkmcnt(0)
s_mov_b32 s2, s98
{stamp(98)}
s_and_b32 s2, s2, 0x3fff
s_lshl_b32 s2, s2, 5
s_mov_b32 s4, {POINTER[0]:#x}
s_mov_b32 s5, {POINTER[1]:#x}
s_add_u32 s4, s4, s2
s_addc_u32 s5, s5, 0
s_store_dwordx4 s[92:95], s[4:5], 0 glc
s_store_dwordx4 s[96:99], s[4:5], 16 glc
s_waitcnt lgkmcnt(0)'''
    points = [(entry, 'start', start), (common[0], 'main', stamp(93)),
              (ready, 'ready', f's_mov_b32 s99, {key[1]}\n{stamp(94)}'), (ticket, 'fenced', stamp(95)),
              (reducer, 'winner', stamp(96)), (stop, 'reduced', stamp(97)), (labels['GW_B0_GSU1'], 'direct', stamp(97)),
              (skip, 'skip', finish), (labels['KernelEnd'], 'exit', finish)]
    if 'GW_B0_OptNLL_MBSK' in labels:
        fast = labels['GW_B0_OptNLL_MBSK']
        done = labels['OptNLL_End'] - 4
        require(fast < done < common[0] and operations[done] == 's_endpgm', 'unknown direct exit')
        points.extend([(fast, 'fast', stamp(93) + '\ns_mov_b32 s97, s93'), (done, 'fast_exit', finish)])
    require(len(set(point[0] for point in points)) == len(points), 'site collision')
    regions = dict(loop=[labels['LoopBeginL'], labels['LoopEndL']], main=[0, common[0]],
                   setup=[common[0], ready], poll=[wait, partial], partial=[partial, fence],
                   election=[fence, reducer], read_add=[reducer, stop],
                   output=[labels['GW_B0_MBSK'], labels['GW_B1_MBSK']],
                   direct=[labels['GW_B0_GSU1'], labels['GW_B1_GSU1']])
    if 'GW_B0_OptNLL_MBSK' in labels:
        regions['fast'] = [fast, done]
    return sorted(points), regions


def assemble(folder, code, points, instructions, descriptor, note):
    before, after, body = [], [], []
    cursor = 0
    for offset, name, text in points:
        op, width = instructions[offset]
        require(op.startswith(('s_mov_b32 ', 's_and_b32 ', 's_cmpk_eq_u32 ', 's_mul_', 's_endpgm'))
                and width in (4, 8) and cursor <= offset, 'not a relocatable instruction: ' + op)
        target = before if offset < len(code) // 2 else after
        target.extend([f'probe_{name}:', text, f'displaced_{name}:', f'.incbin "body", {offset}, {width}'])
        if op != 's_endpgm':
            target.append(f's_branch resume_{name}')
        body.extend([f'.incbin "body", {cursor}, {offset - cursor}', f's_branch probe_{name}'])
        if width > 4:
            body.append(f'.incbin "body", {offset + 4}, {width - 4}')
        body.append(f'resume_{name}:')
        cursor = offset + width
    body.append(f'.incbin "body", {cursor}, {len(code) - cursor}')
    modified = bytearray(descriptor)
    resource, = struct.unpack_from('<I', descriptor, 48)
    struct.pack_into('<I', modified, 48, (resource & ~0x3c0) | (12 << 6))
    kernel, = note['amdhsa.kernels']
    require(kernel['.sgpr_count'] <= 92 and kernel['.wavefront_size'] == 64
            and kernel['.kernarg_segment_size'] == 192, 'incompatible metadata')
    kernel.update({'.name': 'observer', '.symbol': 'observer.kd', '.sgpr_count': 104})
    metadata = msgpack.packb(note)
    (folder / 'observed.meta').write_bytes(metadata)
    (folder / 'observed.kd').write_bytes(modified)
    text = '\n'.join(['.text', *before, '.p2align 8', '.globl observer', '.protected observer',
                      '.type observer,@function', 'observer:', *body, *after, '.p2align 8',
                      '.section .rodata,"a",@progbits', '.p2align 6', '.globl observer.kd', '.protected observer.kd',
                      '.type observer.kd,@object', 'observer.kd:', '.incbin "observed.kd", 0, 16',
                      '.quad observer - observer.kd', '.incbin "observed.kd", 24, 40', '.size observer.kd,64',
                      '.section .note,"a",@note', '.p2align 2', f'.long 7, {len(metadata)}, 32',
                      '.asciz "AMDGPU"', '.p2align 2', '.incbin "observed.meta"', '.p2align 2', ''])
    (folder / 'observer.s').write_text(text)
    subprocess.run([LLVM / 'llvm-mc', '-triple=amdgcn-amd-amdhsa', '-mcpu=gfx942', '--amdhsa-code-object-version=4',
                    '-filetype=obj', 'observer.s', '-o', 'observer.o'], cwd=folder, check=True)
    subprocess.run([LLVM / 'ld.lld', '-shared', 'observer.o', '-o', 'observer.hsaco'], cwd=folder, check=True)
    image = (folder / 'observer.hsaco').read_bytes()
    require(image[8] == 2 and struct.unpack_from('<I', image, 48)[0] == 0x54c, 'different HSA target')
    return image


def verify_code(folder, image, code, points, instructions):
    listing = subprocess.check_output([LLVM / 'llvm-readelf', '-SW', '--symbols', 'observer.hsaco'],
                                      text=True, cwd=folder)
    address, offset, size = re.search(r'\.text +PROGBITS +([0-9a-f]+) +([0-9a-f]+) +([0-9a-f]+)', listing).groups()
    text = image[int(offset, 16):int(offset, 16) + int(size, 16)]
    names = {name: int(value, 16) - int(address, 16) for value, name in re.findall(
        r'\d+: +([0-9a-f]+) +\d+ +(?:NOTYPE|FUNC) +\S+ +\S+ +\d+ (\S+)', listing)}
    entry = names['observer']
    restored = bytearray(text[entry:entry + len(code)])

    def branch(start, target):
        delta, opcode = struct.unpack_from('<hH', text, start)
        require(opcode == 0xbf82 and start + 4 + 4 * delta == target, 'branch range/target')

    for site, name, _ in points:
        op, width = instructions[site]
        begin = names['probe_' + name]
        branch(entry + site, begin)
        end = names['displaced_' + name]
        require(end > begin and text[entry + site + 4:entry + site + width] == code[site + 4:site + width],
                'descriptor or instruction extension changed')
        if op != 's_endpgm':
            branch(end + width, entry + site + width)
        restored[site:site + width] = text[end:end + width]
    require(restored == code, 'more than observer branches differ')


def build(row):
    case = row['id']
    folder = ORIGINAL / case
    identity, labels, instructions, code = decode(folder)
    points, regions = marks(labels, instructions)
    descriptor = (folder / 'descriptor').read_bytes()
    metadata = (folder / 'note').read_bytes()
    note = msgpack.unpackb(metadata)
    kernel, = note['amdhsa.kernels']
    sgprs = kernel['.sgpr_count']
    require(identity['body'] == row['body'] and sha(kernel['.name'].encode()) == row['symbol']
            and identity['descriptor'] == sha(descriptor) and identity['note'] == sha(metadata), 'changed original')
    image = assemble(folder, code, points, instructions, descriptor, note)
    verify_code(folder, image, code, points, instructions)
    (COPIES / f'{case}.hsaco').write_bytes(image)
    return case, dict(**identity, symbol=row['symbol'], sgprs=sgprs, copy=sha(image), regions=regions,
                      sites={name: site for site, name, _ in points}, bytes=len(code), observer_bytes=len(image))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    COPIES.mkdir(exist_ok=True)
    rows, _ = exposed()
    if args.case:
        print(build(rows[args.case][0]))
    else:
        with ProcessPoolExecutor(3) as pool:
            records = unique(pool.map(build, [row for row, *_ in rows.values()]))
        print(len(records), Counter(len(record['sites']) for record in records.values()))
        publish(MANIFEST, compact(records), args.write)

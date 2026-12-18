#!/usr/bin/env python3
"""Usage: from gfx1201_10.slices import windows; evaluate just the generated index arithmetic on CPU.

The divisions broadcast scalar operands. Evaluate one representative lane using host reciprocals,
including the emitted integer corrections. No scheduling, address translation or hardware claims.
"""

import re
import struct

from graph_core import effective_su, resident_pairs, split_starts_k, stagger_j
from graph_origami.evidence import encode, require, sha, unique


MASK = 2**32 - 1


def assembly_id(source):
    labels = {}

    def rename(match):
        number = labels.setdefault(match[0], len(labels))
        return f'{match[1]}ID_{number}'

    text = re.sub(r'\b(label_skipCBPreSignal_(?:LCL_)?)[A-Za-z0-9]{16}\b', rename, source)
    return dict(sha256=sha(text.encode()), renamed_barrier_labels=len(labels))


def signed(value, width=32):
    half = 1 << (width - 1)
    return (value + half) % (2 * half) - half


def single(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def reg(token):
    return re.sub(r'^s\[sgpr(\w+)(?:\+0)?\]$', r'\1', token)


class Window:
    def __init__(self, lines):
        tokens = [line.split('//')[0].strip() for line in lines]
        self.code = [tuple(map(reg, line.replace(',', ' ').split())) for line in tokens
                     if line and not line.startswith(('/*', 's_delay_alu ', 's_wait_alu ', 's_nop '))]
        self.labels = unique((row[0][:-1], index) for index, row in enumerate(self.code) if row[0].endswith(':'))
        self.digest = sha(encode(self.code))

    def run(self, **inputs):
        state = dict(exec_lo=MASK, **inputs)
        branch = False
        position = 0
        for _ in range(512):
            if position == len(self.code):
                return state
            opcode, *args = self.code[position]
            position += 1
            if opcode.endswith(':'):
                continue
            if opcode.startswith('v_') and not state['exec_lo']:
                continue
            if opcode == 's_set_vgpr_msb':
                require(args == ['0'], 'unsupported VGPR bank')
                continue
            if opcode in ('s_branch', 's_cbranch_scc1', 's_cbranch_scc0'):
                if opcode == 's_branch' or branch == opcode.endswith('1'):
                    position = self.labels[args[0]]
                continue
            if opcode == 's_mov_b64':
                require(args == ['s[sgprGSUSumIdx:sgprGSUSumIdx+1]', '0'], 'unexpected wide move')
                state['GSUSumIdx'] = state['s[sgprGSUSumIdx+1]'] = 0
                continue
            if opcode == 's_cmov_b32' and not branch:
                continue
            flag_only = opcode.startswith(('s_cmp_', 's_bitcmp'))
            dest = None if flag_only else args.pop(0)
            values = [state[arg] if arg in state else int(arg, 0) & MASK for arg in args]
            left, right = values[0], values[1] if len(values) > 1 else None
            if flag_only:
                if opcode.endswith('_i32'):
                    left, right = signed(left), signed(right)
                branch = {'s_cmp_eq_u32': left == right, 's_cmp_lt_u32': left < right,
                          's_cmp_ge_u32': left >= right, 's_cmp_gt_i32': left > right,
                          's_cmp_ge_i32': left >= right, 's_bitcmp1_b32': bool((left >> (right & 31)) & 1)}[opcode]
                continue
            if opcode in ('s_mov_b32', 's_cmov_b32', 'v_readfirstlane_b32'):
                value = left
            elif opcode == 's_sext_i32_i16':
                value = signed(left, 16)
            elif opcode == 's_abs_i32':
                value = abs(signed(left))
            elif opcode in ('s_add_u32', 's_addc_u32', 'v_add_nc_u32'):
                value = left + right + int(opcode == 's_addc_u32' and branch)
                if opcode.startswith('s_'):
                    branch = value > MASK
            elif opcode in ('s_sub_u32', 'v_sub_nc_u32'):
                value = left - right
                if opcode == 's_sub_u32':
                    branch = value >= 0
            elif opcode in ('s_mul_i32', 'v_mul_lo_u32'):
                value = left * right
            elif opcode in ('s_mul_hi_u32', 'v_mul_hi_u32'):
                value = (left * right) >> 32
            elif opcode == 's_cselect_b32':
                value = left if branch else right
            elif opcode in ('s_and_b32', 's_lshr_b32', 's_lshl_b32'):
                value = {'s_and_b32': left & right, 's_lshr_b32': left >> (right & 31),
                         's_lshl_b32': left << (right & 31)}[opcode]
                branch = bool(value & MASK)
            elif opcode == 'v_cmp_ge_u32':
                value = MASK if left >= right else 0
            elif opcode == 'v_mov_b32':
                require(left == 0x4f7ffffe, 'unknown reciprocal constant')
                value = struct.unpack('<f', struct.pack('<I', left))[0]
            elif opcode in ('v_cvt_f32_u32', 'v_cvt_f64_u32'):
                value = float(left) if 'f64' in opcode else single(left)
            elif opcode in ('v_rcp_iflag_f32', 'v_rcp_f64'):
                value = 1 / left if 'f64' in opcode else single(1 / left)
            elif opcode in ('v_mul_f32', 'v_mul_f64'):
                value = left * right if 'f64' in opcode else single(left * right)
            elif opcode in ('v_cvt_u32_f32', 'v_cvt_u32_f64'):
                value = int(left)
            else:
                raise ValueError('unsupported index instruction: ' + opcode)
            state[dest] = value & MASK if isinstance(value, int) else value
        raise ValueError('unbounded control flow')


def windows(source):
    lines = source.splitlines()

    def one(pattern):
        index, = [index for index, line in enumerate(lines) if re.search(pattern, line)]
        return index

    order = Window(lines[one(r'^/\* graWorkGroup mapping'):one(r'^label_WGM:') + 1])
    origin = one(r'^/\* global read addresses: increments a')
    start = one(r'^s_and_b32 .*s\[sgprStaggerU\], 0x1f00')
    last = one(r'^s_lshl_b32 s\[sgprStaggerUIter\], s\[sgprStaggerUIter\]')
    loop = Window(lines[origin:start])
    stagger = Window(lines[start:last + 1])
    offsets = {}
    for operand in ('A', 'B'):
        base = r'label_(?:TDM_)?GSUC_' + operand
        begin = one(r'^s_cbranch_scc1 ' + base + r'\b') - 1
        end = one('^' + base + '_End:')
        tdm = 'TDM_' in lines[end]
        if tdm:
            end += 1
        dest = re.match(r's_mul_i32 (s\d+),', lines[end if tdm else end - 1])[1]
        offsets[operand] = Window(lines[begin:end + 1]), dest, tdm
    return order, loop, stagger, offsets


def index_checks(source, depth, element_bytes, prefetch):
    order, loop, stagger, offsets = windows(source)
    require(prefetch == 2, 'unqualified prefetch path')
    pieces = dict(order=order.digest, steps=loop.digest, stagger=stagger.digest,
                  offsets={key: window.digest for key, (window, _, _) in offsets.items()})
    tested = dict(dispatch=0, start=0, increment=0, local_loops=0, stagger=0)
    for groups, rr in ((1, 0), (4, 0), (4, 1)):
        for mapping in (1, 8, -4):
            expected = resident_pairs(5, 9, groups, mapping, 45 * groups, rr)
            require(len(set(expected)) == 45 * groups, 'not a permutation')
            for serial, target in enumerate(expected):
                actual = order.run(WorkGroup0=serial % 5, WorkGroup1=serial // 5, NumWorkGroups0=5,
                                   NumWorkGroups1=9, WGM=mapping, GSU=groups | (rr << 14), ArgType=0)
                require(tuple(actual[key] for key in ('WorkGroup0', 'WorkGroup1', 'GSUSumIdx')) == target,
                        'split decode or WGM order differs')
                tested['dispatch'] += 1

    def geometry(size, groups, coalesced):
        counts, starts = [], []
        for split in range(groups):
            params = dict(GSU=groups | (coalesced << 15), GSUSumIdx=split, SizesSum=size, WaveIdx=0)
            result = loop.run(**params)
            counts.append(result['OrigLoopCounter'])
            positions = []
            for operand, (window, dest, tdm) in offsets.items():
                increment = result['GlobalReadIncs' + operand]
                require(increment == depth * element_bytes * (1 if coalesced else groups), 'split stride differs')
                address = window.run(**params)[dest]
                scale = element_bytes if tdm else 1
                require(address % scale == 0, 'misaligned split')
                positions.append(address // scale)
            require(len(set(positions)) == 1, 'A/B split disagreement')
            starts.append(positions[0])
        return counts, starts

    for groups in (1, 4):
        for coalesced in (0, 1):
            for iterations in (4, 7, 12, 13, 15, 16, 64):
                counts, starts = geometry(depth * iterations, groups, coalesced)
                require(starts == split_starts_k(depth * iterations, depth, groups, coalesced), 'split origin differs')
                require(counts == [len(range(split, iterations, groups)) for split in range(groups)],
                        'q + remainder differs')
                tested['start'] += 2 * groups
                tested['increment'] += 2 * groups
                tested['local_loops'] += groups

    def start(count, requested, shift, mapping, tile, batch=0):
        word = requested | shift << 8 | mapping << 13
        result = stagger.run(StaggerU=word, OrigLoopCounter=count, WorkGroup0=tile[0], WorkGroup1=tile[1],
                             NumWorkGroups0=5, NumWorkGroups1=9, WorkGroup2=batch)
        return result['StaggerUIter']

    for count in (0, 1, 2, 3, 4, 7, 8, 15, 16, 31, 32, 128):
        for requested, shift in ((0, 0), (32, 0), (16, 2)):
            effective = effective_su(requested, shift, count * depth, depth, 1, prefetch)
            for mapping in (0, 1, 3, 4):
                for tile in ((0, 0), (1, 3), (4, 8)):
                    graph = stagger_j(*tile, mapping, effective - 1, 5, 0, 9) << shift
                    require(start(count, requested, shift, mapping, tile) == graph, 'stagger differs')
                    tested['stagger'] += 1

    def compare_splits(size):
        counts, starts = geometry(size, 4, 1)
        graph_starts = split_starts_k(size, depth, 4, 1)
        mask = effective_su(32, 0, size, depth, 4, prefetch) - 1
        observed = [start(count, 32, 0, 0, (3, 0)) for count in counts]
        expected = stagger_j(3, 0, 0, mask, 5)
        return dict(K=size, GSU=4, GSUC=1, loop_counts=counts, generated_starts=starts, graph_starts=graph_starts,
                    generated_rotations=observed, graph_rotation=expected,
                    matches=starts == graph_starts and observed == [expected] * 4)

    drivers = []
    for mapping, batch in ((2, 0), (3, 1)):
        generated = start(8, 32, 0, mapping, (0, 0), batch)
        expected = stagger_j(0, 0, mapping, 7, 5, batch, 9)
        drivers.append(dict(loops=8, mapping=mapping, batch_index=batch, generated=generated,
                            graph=expected, matches=generated == expected))
    return dict(slices=pieces, checked=tested, partial_K=compare_splits(12 * depth + depth // 2),
                unequal_splits=compare_splits(13 * depth), batch_drivers=drivers)

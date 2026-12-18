"""Usage: tools/cpu11/shadow.sh support --check. In-place WGM experiment on private gfx1201 images."""

from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from codex_review_library import LLVM, read, unbundle
from gfx1201_9.panel import LIB
from gfx1201_10.issue_decode import target, window
from graph_origami.evidence import require, sha, unique


WINDOW = 'f784f9019cff9e8a2f64ffff24c5bba24cf9c4050fd1e4ff27b21a283c7e908f'
POSITIVE = '81545a8e1419feecab520a853663a827d86c8eb6a017203e9c63ca9a96be0ace'
INSTRUCTION = re.compile(r'^[ \t]*(\S+)[ \t]*(.*?)// ([0-9A-F]+): ((?:[0-9A-F]{8} ?)+)(?:<[^>]+>)?[ \t]*$', re.M)
REGISTER = re.compile(r'\bs(?:\[(\d+):(\d+)\]|(\d+)\b)')
WORK = 352
MERGE = WORK + 356
PREFIX = ('s_sext_i32_i16 s16, s16', 's_wait_alu depctr_sa_sdst(0)', 's_mov_b64 s[22:23], s[2:3]',
          's_and_b32 s16, s16, 15', 's_wait_alu depctr_sa_sdst(0)', 's_cmp_gt_i32 s16, 1',
          f's_cbranch_scc1 {(WORK - 28) // 4}', 's_cmp_ge_i32 s16, 0', f's_cbranch_scc1 {(MERGE - 36) // 4}',
          's_endpgm')
SELECT = ('s_wait_alu depctr_sa_sdst(0)', 's_bitcmp1_b32 s11, 4',
          's_cselect_b64 s[2:3], s[22:23], s[2:3]', 's_bitset0_b32 s11, 4', 's_wait_alu depctr_sa_sdst(0)')


@lru_cache(maxsize=1)
def assembler():
    source = '\n'.join((*PREFIX, 's_nop 0', *SELECT)) + '\n'
    text = subprocess.check_output([LLVM / 'llvm-mc', '-triple=amdgcn-amd-amdhsa', '-mcpu=gfx1201',
                                    '-show-encoding'], input=source, text=True)
    code = [bytes(int(byte, 16) for byte in words.split(',')) for words in re.findall(r'encoding: \[(.*?)\]', text)]
    require(len(code) == len(PREFIX) + 1 + len(SELECT) and all(len(word) == 4 for word in code), 'scalar encoding')
    return b''.join(code[:len(PREFIX)]), code[len(PREFIX)], b''.join(code[-len(SELECT):])


def disassemble(image, address, body):
    result = subprocess.run([LLVM / 'llvm-objdump', '-d', '-z', '--mcpu=gfx1201', f'--start-address={address}',
                             f'--stop-address={address + len(body)}', image], capture_output=True, text=True, check=True)
    decoded = unique((int(offset, 16) - address, (opcode, operands.rstrip(),
                      b''.join(int(word, 16).to_bytes(4, 'little') for word in words.split())))
                     for opcode, operands, offset, words in INSTRUCTION.findall(result.stdout))
    cursor = 0
    for offset, (opcode, _, raw) in decoded.items():
        require(offset == cursor and body[offset:offset + len(raw)] == raw and opcode != '<unknown>',
                'disassembly gap or unknown')
        cursor += len(raw)
    require(cursor and not any(body[cursor:]), 'incomplete function')
    return decoded


def registers(operands):
    result = set()
    for first, last, single in REGISTER.findall(operands):
        if single:
            result.add(int(single))
        else:
            result.update(range(int(first), int(last) + 1))
    return result


def branch(offset, raw):
    require(len(raw) == 4 and raw[3] == 0xbf, 'nonlocal branch')
    return offset + 4 * (1 + int.from_bytes(raw[:2], 'little', signed=True))


def liveness(instructions, join):
    """Reach a fixed point over (PC, remaining saves, incoming SCC) before any live read."""
    setters = {'s_and_b32', 's_lshl_b32', 's_lshr_b32', 's_add_co_u32', 's_sub_co_u32'}
    neutral = {'s_wait_alu', 's_delay_alu', 's_mul_i32', 's_mul_hi_u32', 's_mov_b32',
               'v_mov_b32_e32', 'v_add_co_u32'}
    pending = [(join, frozenset((22, 23)), True)]
    seen, kills = set(), set()
    while pending:
        state = pending.pop()
        offset, live, condition = state
        if state in seen or not (live or condition):
            continue
        seen.add(state)
        require(offset in instructions, 'ran out of code with live saves')
        opcode, operands, raw = instructions[offset]
        if opcode == 's_endpgm':
            continue
        if condition:
            require(opcode in setters | neutral, 'unproved SCC use: ' + opcode)
            if opcode in setters:
                condition = False
                kills.add(offset)
        if registers(operands) & live:
            dest, _, sources = operands.partition(', ')
            require(opcode in ('s_mov_b32', 's_mov_b64') and not registers(sources) & live,
                    'save aliases live scalar input')
            live = live - registers(dest)
            kills.add(offset)
        require('pc_' not in opcode and 'call' not in opcode and not opcode.startswith(('s_set_gpr_idx', 's_movrel')),
                'unproved control or register indirection')
        if 'branch' in opcode:
            dest = branch(offset, raw)
            require(dest >= join, 'back edge into setup')
            pending.append((dest, live, condition))
        if opcode != 's_branch':
            pending.append((offset + len(raw), live, condition))
    return sorted(kills)


def original(body, instructions):
    starts = [offset for offset, value in instructions.items() if value[0] == 's_sext_i32_i16']
    require(len(starts) == 1, 'ambiguous decoder')
    start = starts[0]
    proof = window(body, start, instructions)
    join = proof['join']
    require(proof['window'] == WINDOW and proof['positive_bytes'] == POSITIVE and
            proof['positive'] - start == 372 and join - start == 728, 'unregistered WGM window')
    require(instructions[start - 8][:2] == ('s_wait_alu', 'depctr_sa_sdst(0)') and
            instructions[start - 4][:2] == ('s_delay_alu', 'instid0(SALU_CYCLE_1)'), 'decoder dependency')
    uses = []
    for offset, (opcode, operands, raw) in instructions.items():
        if offset < start:
            require('pc_' not in opcode and 'call' not in opcode, 'indirect entry')
            if 11 in registers(operands):
                uses.append((offset, opcode, operands))
        if 'branch' in opcode and not start <= offset < join:
            dest = branch(offset, raw)
            require(dest in instructions and (dest <= start - 12 if offset < start else dest >= join),
                    'external entry')
    require(len(uses) == 4 and uses[0] == (16, 's_load_b32', 's11, s[0:1], 0x8')
            and instructions[32][:2] == ('s_wait_kmcnt', '0x0')
            and all(opcode == 's_lshr_b32' and re.fullmatch(fr's(?!11,)\d+, s11, {shift}', operands)
                    for (_, opcode, operands), shift in zip(uses[1:3], (16, 22), strict=True))
            and uses[3] == (start - 12, 's_mov_b32', 's16, s11'), 'traversal field has other uses')
    return dict(decode=start, join=join, deaths=liveness(instructions, join),
                uses=[offset for offset, _, _ in uses], valu_slots=proof['valu_slots'])


def replace(body, start):
    require(sha(body[start:start + 728]) == WINDOW, 'wrong original')
    prologue, padding, epilogue = assembler()
    positive = body[start + 372:start + 728]
    gap = 728 - len(prologue + positive + epilogue)
    patch = prologue + padding * (gap // 4) + positive + epilogue
    require(len(patch) == 728 and patch[WORK:MERGE] == positive, 'moved or changed positive block')
    return patch


def confirm(instructions, start, patch):
    """Check both signed direct branch destinations in the *linked* copy, independent of label spelling."""
    require(sha(patch[WORK:MERGE]) == POSITIVE, 'different arithmetic')
    for offset, expected in [(0, PREFIX), (MERGE, SELECT)]:
        for index, text in enumerate(expected):
            where = start + offset + 4 * index
            opcode, operands, raw = instructions[where]
            require(raw == patch[where - start:where - start + 4], 'different linked encoding')
            if opcode == 's_cbranch_scc1':
                require(where - start in (24, 32) and target(where, instructions[where]) ==
                        start + {24: WORK, 32: MERGE}[where - start], 'wrong control flow')
            else:
                require((opcode + ' ' + operands).strip() == text, 'different shadow instruction')
    require(instructions[start + WORK][:2] == ('s_mov_b32', 's16, s16'), 'different arithmetic boundary')


def offsets(image):
    listing = subprocess.check_output([LLVM / 'llvm-readelf', '-SW', '--dyn-syms', image], text=True)
    (base, offset), = re.findall(r'\.text +PROGBITS +([0-9a-f]+) +([0-9a-f]+)', listing)
    addresses = unique((fields[-1], int(fields[1], 16)) for line in listing.splitlines()
                       if ' FUNC ' in line for fields in [line.split()])
    return int(base, 16) - int(offset, 16), addresses


def link(info, rows, work, modules):
    library = LIB / info['release']
    bundled = LIB / (library.name.removesuffix('.dat.zlib') + '.co')
    require(sha(library.read_bytes()) == info['release_sha256'] and sha(bundled.read_bytes()) == info['co_sha256'],
            'release change')
    records = unique((item['index'], item) for item in read(library)['solutions'])
    bodies = unbundle(bundled, 1201, work)
    image = work / 'bundle.hsaco'
    bias, addresses = offsets(image)
    native = image.read_bytes()
    require(len(native) <= 128 << 20, 'image over probe budget')
    edited = bytearray(native)
    accepted, refused, sites = {}, {}, {}
    for index, row in rows.items():
        symbol = records[index]['kernelName']
        address, body = addresses[symbol], bodies[symbol]
        offset = address - bias
        require(sha(body) == row['body'] and sha(body.rstrip(b'\0')) == row['code'] and
                sha(symbol.encode()) == row['symbol'] and native[offset:offset + len(body)] == body, 'not incumbent')
        try:
            proof = original(body, disassemble(image, address, body))
        except ValueError as error:
            refused[index] = str(error)
            continue
        patch = replace(body, proof['decode'])
        location = offset + proof['decode']
        require(edited[location:location + len(patch)] == native[location:location + len(patch)], 'aliased code')
        edited[location:location + len(patch)] = patch
        sites[index] = address, offset, len(body), patch, proof
    if not sites:
        return {}, refused, None
    copy = work / 'shadow.hsaco'
    copy.write_bytes(edited)
    digest = sha(edited)
    require(offsets(copy) == (bias, addresses) and len(edited) == len(native) and digest != sha(native), 'ELF change')
    for index, (address, offset, length, patch, proof) in sites.items():
        body = bytes(edited[offset:offset + length])
        start = proof['decode']
        confirm(disassemble(copy, address + start, body[start:start + 728]), 0, patch)
        accepted[index] = dict(**proof, offset=offset, address=address, length=length, image=digest,
                               code=rows[index]['code'], instrumented=sha(body), window=sha(patch))
        edited[offset + start:offset + start + 728] = native[offset + start:offset + start + 728]
    require(edited == native, 'edits outside proved windows')
    if modules is not None:
        path = modules / (digest + '.hsaco')
        if not path.exists():
            with path.open('xb') as stream:
                stream.write(copy.read_bytes())
        require(sha(path.read_bytes()) == digest, 'private module mismatch')
    return accepted, refused, dict(native=sha(native), shadow=digest, bytes=len(native), sites=len(sites))


def instrument(tables, cases, modules=None):
    groups = defaultdict(dict)
    if modules is not None:
        modules.mkdir(parents=True, exist_ok=True, mode=0o700)
    for case in cases:
        groups[case['file']][case['solution_index']] = case
    proofs, failures, images = {}, {}, {}
    for name, rows in sorted(groups.items()):
        with TemporaryDirectory() as directory:
            accepted, refused, image = link(tables[name], rows, Path(directory), modules)
        proofs.update(accepted)
        failures.update(refused)
        if image:
            images[name] = image
    require(len(proofs) + len(failures) == sum(map(len, groups.values())), 'ambiguous release index')
    return proofs, failures, images

#!/usr/bin/env python3
"""Usage: codex_review_sk4.py PREPARED_DIR [--revision 75bfec10ad8] (CPU-only, gfx942)."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import yaml

from codex_review_queue import BASE, ROOT, ceildiv, panels, read_table, require

LOGIC = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full'
LLVM = Path('/opt/rocm/llvm/bin')
ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'


def show(revision, name):
    return subprocess.check_output(['git', 'show', f'{revision}:{name}'], cwd=ROOT)


def uid(encoded):
    require(re.fullmatch(r'0u[1-9A-Za-z][0-9A-Za-z]{0,10}', encoded), 'UID syntax')
    result = 0
    for digit in encoded[2:]:
        result = result * 62 + ALPHABET.index(digit)
    require(0 < result < 2**64, 'UID range')
    return result


def verify_logic(root, row, study):
    source = f"{LOGIC}/{row['arch']}/{row['group']}/{row['file']}"
    full = yaml.load(show(BASE, source), Loader=yaml.CSafeLoader)
    scoped = yaml.load((root / 'logic' / ('PTFE_' + row['file'])).read_bytes(), Loader=yaml.CSafeLoader)
    require(full['ProblemType'] == scoped['ProblemType'], 'problem type changed')
    shape = [int(row[key]) for key in ('M', 'N', 'B', 'K')]
    index = int(row['solution'])
    original, = [state for state in full['Solutions'] if state['SolutionIndex'] == index]
    (size, score), = scoped['ExactLogic']
    require(size[:4] == shape and score[0] == 0, 'scoped dispatch')
    require(any(size == dims and ident[0] == index for dims, ident in full['ExactLogic']), 'no pinned source')
    args = study['args']
    require(len(args) % 2 == 0 and len(set(args[::2])) * 2 == len(args), 'duplicate option')
    config = dict(zip(args[::2], args[1::2], strict=True))
    require([int(config[key]) for key in ('-m', '-n', '--batch_count', '-k')] == shape, 'command shape')
    require(study['arms'].keys() == set('AQS'), 'arm set')
    for local, (arm, actual) in enumerate(zip('AQS', scoped['Solutions'], strict=True)):
        expected = dict(original, SolutionIndex=local)
        encoded = study['arms'][arm]['uid']
        if arm != 'A':
            key = f"codex-ws/{original['SolutionUID']}/{arm}"
            require(uid(encoded) == int.from_bytes(sha256(key.encode()).digest()[:8], 'big'), 'scoped UID')
            expected.update(SolutionUID=encoded, TileProcessingStrategy='StreamK', WorkAssignment='DynamicWorkQueue',
                            AssignedDerivedParameters=False, AssignedProblemIndependentDerivedParameters=False)
            if arm == 'S':
                expected['WorkQueueStealing'] = 1
        require(actual == expected and actual['SolutionUID'] == encoded, (arm, 'non-policy edit or UID'))
    return index


def normalize(text):
    labels = {}
    return re.sub(r'\blabel_\w+\b', lambda match: f"local{labels.setdefault(match[0], len(labels))}", text)


def value(text, pattern):
    number, = re.findall(pattern + r'\s+(\d+)\b', text, re.M)
    return int(number)


def descriptor(text, arm, info):
    metadata = text.split('.amdgpu_metadata\n')[1].split('.end_amdgpu_metadata')[0]
    kernel, = yaml.safe_load(metadata)['amdhsa.kernels']
    require(kernel['.name'] == info['kernel'], 'metadata symbol')
    actual = {field['.name']: (field['.offset'], field['.size']) for field in kernel['.args']}
    names = 'SizesFree0 SizesFree1 SizesFree2 SizesSum0'.split()
    fields = {name: (16 + pos * 4, 4) for pos, name in enumerate(names)}
    if arm != 'A':
        names = 'ItersPerTile TotalItems SKTiles SKSplit SKItersPerWI SKGrid'.split()
        fields.update({name: (72 + pos * 4, 4) for pos, name in enumerate(names)})
        fields.update(AddressFlags=(64, 8), AddressWS=(104, 8))
    require(fields.items() <= actual.items() and ('SKSplit' in actual) == (arm != 'A'), 'argument ABI')
    combined = value(text, r'^\s*\.amdhsa_next_free_vgpr')
    require(kernel['.max_flat_workgroup_size'] == info['threads'] <= 256, 'workgroup')
    require(kernel['.vgpr_count'] == info['vgpr'] and kernel['.sgpr_count'] == info['sgpr'], 'registers')
    require(kernel['.group_segment_fixed_size'] == info['lds'], 'LDS')
    occupancy = min(8, 512 // (8 * ceildiv(combined, 8)), 800 // info['sgpr'], 256 // ceildiv(info['lds'], 256))
    require(info['occupancy'] == occupancy, (arm, occupancy, info['occupancy']))


def link(source, work, arch=942):
    obj, image = work / 'check.o', work / 'check.co'
    subprocess.run(['/opt/rocm/bin/amdclang++', '-x', 'assembler', '--target=amdgcn-amd-amdhsa',
                    '-mcode-object-version=4', '-c', f'-mcpu=gfx{arch}', '-mwavefrontsize64', source, '-o', obj], check=True)
    subprocess.run([LLVM / 'ld.lld', '-shared', obj, '-o', image], check=True)
    return image


def inspect(image, text, arm, info, arch=942):
    symbols = subprocess.check_output(['readelf', '--dyn-syms', '-W', image], text=True)
    exports = {line.split()[-1] for line in symbols.splitlines() if 'GLOBAL' in line and ' UND ' not in line}
    require(exports == {info['kernel'], info['kernel'] + '.kd'}, 'ELF exports')
    disasm = subprocess.check_output([LLVM / 'llvm-objdump', f'--mcpu=gfx{arch}', '-d', image], text=True)
    ops = [line.split('//')[0].strip() for line in disasm.splitlines() if line.startswith('\t')]
    fetches = [pos for pos, op in enumerate(ops) if op.startswith('s_atomic_inc ')]
    require(len(fetches) == {'A': 0, 'Q': 2, 'S': 3, 'probe': 3}[arm], (arm, 'fetch and arrival sites'))
    if fetches:
        arrival = fetches.pop()
        flags = value(text, r'^\.set sgprAddressFlags,')
        split = value(text, r'^\.set sgprSKSplit,')
        ticket, low, high = map(int, re.fullmatch(r's_atomic_inc s(\d+), s\[(\d+):(\d+)\], 0x0 glc',
                                                   ops[arrival]).groups())
        tmp = ticket + 1
        require(high == low + 1 and ops[arrival - 5:arrival] == [f's_lshl_b32 s{tmp}, s{tmp}, 2',
                f's_add_u32 s{tmp}, s{tmp}, 0x400', f's_add_u32 s{low}, s{flags}, s{tmp}',
                f's_addc_u32 s{high}, s{flags + 1}, 0', f's_sub_u32 s{ticket}, s{split}, 1'], 'arrival offset')
    adds = [op for op in ops if op.startswith('s_atomic_add s13, s[14:15]')]
    require(len(adds) == (2 if arm == 'probe' else 0), 'probe leakage')
    previous = -1
    for pos, offset in zip(fetches, (8, 4)):
        items = value(text, r'^\.set sgprTotalItems,')
        ticket, low, high = re.fullmatch(r's_atomic_inc (s\d+), s\[(\d+):(\d+)\], 0x0 glc', ops[pos]).groups()
        queue = {('14', '15'): 's12', ('48', '49'): 's14'}[low, high]
        address = [f's_lshl_b32 s{low}, {queue}, 7', f's_add_u32 s{low}, s{low}, s{flags}',
                   f's_addc_u32 s{high}, 0, s{flags + 1}']
        start = max((idx for idx in range(previous + 1, pos) if ops[idx] == address[0]), default=-1)
        previous = pos
        require(start >= 0 and ops[start:start + 3] == address, 'counter address')
        expected = ['s_waitcnt lgkmcnt(0)', f's_lshl_b32 {ticket}, {ticket}, 3', f's_add_u32 {ticket}, {ticket}, {queue}']
        if arm == 'probe':
            expected += [f's_cmp_lt_u32 {ticket}, s{items}', 's_cselect_b32 s13, 1, 0x10000',
                         f's_atomic_add s13, s[14:15], 0x{offset:x}', 's_waitcnt lgkmcnt(0)']
        require(ops[pos + 1:pos + 1 + len(expected)] == expected, (arm, 'ticket decoding'))
    return len(ops)


def validate(root, work, cell, study, panel, hashes):
    costs = {}
    bodies = {}
    counts = {}
    for arm in ('A', 'repeat', 'Q', 'S', 'probe'):
        source = root / ('witness' if arm == 'probe' else arm) / f'{cell}.s'
        text = source.read_text()
        bodies[arm] = normalize(text)
        info = study['arms'][{'probe': 'S', 'repeat': 'A'}.get(arm, arm)]
        descriptor(text, arm if arm != 'repeat' else 'A', info)
        if arm == 'repeat':
            continue
        image = link(source, work)
        counts[arm] = inspect(image, text, arm, info)
        if arm == 'probe':
            saved = root / 'witness' / f'{cell}.co'
            require(sha256(image.read_bytes()).hexdigest() == hashes[str(cell)] == sha256(saved.read_bytes()).hexdigest(),
                    'linked witness digest')
            continue
        factor = 1 if arm == 'A' else panel.factor
        items = factor * panel.tiles
        grid = items if arm == 'A' else min(items, info['occupancy'] * 304)
        ws = items * panel.partial * 128 if factor > 1 else 0
        expected = dict(parts=factor, tiles=panel.tiles, items=items, grid=grid, workspace=ws, iters=panel.iterations)
        require(expected.items() <= info.items(), 'wrong split, iteration count, grid or workspace')
        costs[arm] = panel.cost(info['occupancy'], arm)
    require(bodies['A'] == bodies['repeat'] and len(set(bodies.values())) == 4, 'assembly deltas')
    predictions = {pair: round(100 * (costs[pair[0]] / costs[pair[1]] - 1), 5) for pair in ('QA', 'SA', 'SQ')}
    require(predictions == study['prediction'], 'wrong prediction')
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--revision', default='75bfec10ad8')
    args = parser.parse_args()
    frozen = {int(row['cell']): row for row in read_table('p2_frozen')}
    plan = json.loads(show(args.revision, 'polymorphic-tensile/data/codex_ws_plan.json'))
    require(plan == json.loads((args.root / 'plan.json').read_bytes()), 'plan mismatch')
    hashes = json.loads((args.root / 'witness/hashes.json').read_bytes())
    require(plan.keys() == hashes.keys() == {'3', '8', '12', '24'}, 'study frame')
    for identity in ('uid', 'kernel'):
        require(len({info[identity] for study in plan.values() for info in study['arms'].values()}) == 12, identity)
    with TemporaryDirectory() as folder:
        for cell, panel in panels():
            study = plan[str(cell)]
            index = verify_logic(args.root, frozen[cell], study)
            counts = validate(args.root, Path(folder), cell, study, panel, hashes)
            print(cell, 'source', index, 'AQS identities', *(uid(study['arms'][arm]['uid']) for arm in 'AQS'),
                  'linked disassembly lines', counts, flush=True)


if __name__ == '__main__':
    main()

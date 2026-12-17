#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.regions [--write]  # CPU replay of S6.1, no timing"""

import argparse
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from codex_review_library import LLVM, unbundle
from graph_origami.evidence import encode, parse, require, sha, unique, verified
from perfwave9 import inline, inline_score
from perfwave9.inventory import DATA, OUT, RELEASES
from perfwave9.panel import save
from perfwave9.stage import HISTORICAL
from perfwave9.trace import decode, validate


ARCHIVE = DATA / 's61'
RECEIPT = OUT / 'pc-feasibility.json'
PIN = HISTORICAL['inline']


def selection(frame, jobs):
    groups = {'one': [], 'split': []}
    for row in frame['rows']:
        case, arms, _ = decode(jobs[row['id']]['command'])
        require(case == row['id'] and row['ga'] == 3, 'not exposed GA3')
        if row['natural'] in inline.TARGETS and set('248') <= arms.keys():
            work = math.prod(row['cell'][key] for key in 'MNK')
            groups['one' if row['natural'] == 1 else 'split'].append((-work, case, row))
    return {band: min(group)[2] for band, group in groups.items()}


def canonical(op, word):
    branch = re.fullmatch(r'(s_c?branch\w*) \S+', op)
    return f'{branch[1]} {int(word, 16) & 0xffff}' if branch else op


def disassemble(image, row):
    with TemporaryDirectory() as scratch:
        directory = Path(scratch)
        bodies = unbundle(image, 942, directory)
        name, = (name for name in bodies if sha(name.encode()) == row['symbol'])
        require(sha(bodies[name]) == row['body'], 'ELF body mismatch')
        code = directory / 'bundle.hsaco'
        listing = subprocess.check_output([LLVM / 'llvm-readelf', '-W', '--dyn-syms', code], text=True)
        entry, = (int(line.split()[1], 16) for line in listing.splitlines() if line.split() and line.split()[-1] == name)
        text = subprocess.check_output([LLVM / 'llvm-objdump', '-d', '--mcpu=gfx942', f'--start-address={entry}',
                                        f'--stop-address={entry + len(bodies[name])}', code], text=True)
    labels = unique((label, int(addr, 16)) for addr, label in re.findall(r'^([0-9a-f]+) <(\S+)>:', text, re.M))
    instructions = unique((int(addr, 16), canonical(op.strip(), word)) for op, addr, word in
                          re.findall(r'^\t([^\n]+?)\s*// ([0-9A-Fa-f]+): ([0-9A-Fa-f]{8})', text, re.M))
    require(min(instructions) == entry, 'wrong disassembly')
    return name, labels, instructions


def sites(data, name, instructions):
    symbol, = (item for item in data['kernel_symbols'] if item['kernel_name'] == name + '.kd')
    image, = (item for item in data['code_objects'] if item['code_object_id'] == symbol['code_object_id'])
    agent, = (item for item in data['agents'] if item['id'] == image['agent_id'])
    entry = symbol['kernel_address']['handle']
    require(agent['name'] == 'gfx942' and entry - image['load_delta'] == min(instructions)
            and symbol['kernel_object'] + symbol['kernel_code_entry_byte_offset'] == entry, 'wrong loaded entry')
    require({key for key, items in data['buffer_records'].items() if items} == {'pc_sample_stochastic'},
            'not a PC-only capture')
    sampled = set()
    for item in data['buffer_records']['pc_sample_stochastic']:
        point = item['record']['pc']
        if point['code_object_id'] != image['code_object_id']:
            continue
        offset = point['code_object_offset']
        require(offset in instructions, 'PC outside incumbent instructions')
        decoded = data['strings']['pc_sample_instructions']
        index = item['inst_index']
        require(0 <= index < len(decoded) and instructions[offset] == decoded[index], 'PC instruction mismatch')
        sampled.add(offset)
    require(sampled, 'no incumbent PC')
    return sampled


def regions(sampled, labels, instructions):
    atomic, = (addr for addr, op in instructions.items() if op.startswith('s_atomic_dec '))
    fence, mask, decrement = sorted(addr for addr in instructions if addr < atomic)[-3:]
    require(instructions[fence].startswith('s_waitcnt ') and instructions[mask].startswith('s_and_b32 ')
            and instructions[decrement].startswith('s_sub_u32 '), 'unknown election preamble')
    wait, partial, reduce, end = (labels['label_' + key] for key in
                                  ('last_gsu_wg_busy_waiting', 'partial_write', 'reduction_body', 'Reduction_End'))
    require(wait < partial < fence < atomic < reduce < end <= labels['label_GW_B0_MBSK'], 'unknown region order')

    def coverage(begin, limit, *prefixes):
        observed = sorted(addr for addr in sampled if begin <= addr < limit)
        witnesses = {prefix: next((hex(addr) for addr in observed if instructions[addr].startswith(prefix)), None)
                     for prefix in prefixes}
        return dict(start=hex(begin), stop_exclusive=hex(limit), distinct_pcs=len(observed), witnesses=witnesses)

    return dict(main_loop=coverage(labels['label_LoopBeginL'], labels['label_LoopEndL'], 'v_mfma_'),
                sync_wait=coverage(wait, partial, 's_waitcnt'),
                partial_write=coverage(partial, fence, 'buffer_store_', 's_waitcnt'),
                election=coverage(fence, reduce, 's_atomic_dec', 's_waitcnt'),
                read_add=coverage(reduce, end, 'buffer_load_', 'v_add_f32', 'v_pk_add_f32'),
                D_epilogue=coverage(labels['label_GW_B0_MBSK'], labels['label_GW_B1_MBSK'], 'buffer_store_'))


def gate(folder, job):
    raw = (folder / 'gate.log').read_bytes()
    lines = iter(raw.decode().splitlines())
    require(next(lines) == 'DEVICE gfx942 304 70226015 70226015 2100000', 'wrong device')
    result = validate(lines, job, False)
    require(not result['failed'] and not result['pairs'] and next(lines, None) is None, 'failed or timed probe')
    return sha(raw)


def report():
    run = parse(verified(inline.RUN, PIN))
    freeze = sha(verified(inline_score.FREEZE, PIN))
    frame = inline.population()
    selected = selection(frame, run['jobs'])
    clocks = {}
    for source in ('pc-meta', 'pc-after', 'dense-meta', 'att-meta', 'att-after'):
        meta = parse((ARCHIVE / (source + '.json')).read_bytes())
        if 'before' in meta:
            require(meta['stage'].startswith(PIN) and meta['gpu'] == 0 and meta['freeze'] == freeze, 'not P20')
            meta = meta['before']
        require(meta['power_cap_w'][0] == 750 and meta['skus'][0] == 'M3000100', 'wrong pool')
        clocks[source] = [item for item in meta['clocks'].split(';') if item.startswith('GPU[0]')]
        require(len(clocks[source]) == 2, 'missing clocks')
    cases = {}
    for band, row in selected.items():
        case = row['id']
        job = run['jobs'][case]
        folder = ARCHIVE / ('stochastic-' + case)
        check = gate(folder, job)
        require(gate(ARCHIVE / ('baseline-' + case), job) == check, 'changed bitwise gate')
        image = RELEASES[row['release']] / (frame['kernels'][row['uid']]['table'] + '.co')
        require(sha(image.read_bytes()) == run['build']['releases'][row['release']][image.name], 'wrong image')
        name, labels, instructions = disassemble(image, row)
        raw = (folder / 'pc_results.json').read_bytes()
        trace, = parse(raw)['rocprofiler-sdk-tool']
        sampled = sites(trace, name, instructions)
        cases[band] = dict(case=case, natural=row['natural'], body=row['body'], symbol=row['symbol'],
                           gate_sha256=check, pc_sha256=sha(raw), distinct_pcs=len(sampled),
                           regions=regions(sampled, labels, instructions))
    first = selected['one']['id']
    dense = ARCHIVE / ('dense-' + first)
    require(gate(dense, run['jobs'][first]) == cases['one']['gate_sha256'] and not (dense / 'pc_results.json').exists()
            and parse((dense / 'capture.json').read_bytes())['exit'] == 0, 'wrong dense-attempt record')
    att = ARCHIVE / ('att-' + first)
    require(parse((att / 'capture.json').read_bytes())['exit'] == 1 and not (att / 'gate.log').read_bytes()
            and b'rocprof-trace-decoder library path not found' in (att / 'result.log').read_bytes(), 'ATT receipt')
    return dict(schema='perfwave9/pc-feasibility/1', stage=PIN, freeze=freeze, arch='gfx942', rocm='7.2.0',
                gpu=0, sku='M3000100', power_cap_w=750, clocks=clocks, cases=cases, parts=[1, 2, 4, 8],
                method='rocprofv3 stochastic, 8192 cycles; unique instruction addresses, not event durations',
                unit='Code object offsets across all untimed gates of one case, not per arm. Null = not sampled.',
                dense='256 cycles: first case passed gates, no PC output, stopped.',
                att='One CU: decoder unavailable before first gate. Stopped; no trace.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = report()
    save(RECEIPT, encode(result), args.write)
    for band, case in result['cases'].items():
        print(band, case['distinct_pcs'], {key: item['distinct_pcs'] for key, item in case['regions'].items()})

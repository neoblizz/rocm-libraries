"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.scratch --write|--check. W1 post-join explicit operands only."""

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import re

from cpu11 import forecast, instrument, supply, support, w2
from graph_origami.evidence import encode, parse, publish, require, sha, verified


OUT = supply.OUT / 'w-scratch.json'
TRACK = frozenset('s11 s16 s17 s18 s19 s20 v6 v7 v8 v9 vcc_lo'.split())
REG = re.compile(r'\b([vs])(?:\[(\d+):(\d+)\]|(\d+)\b)')
DEST = {'s_mov_b32', 's_mov_b64', 's_and_b32', 's_lshr_b32', 's_mul_i32', 's_mul_hi_u32',
        'v_cvt_f32_u32_e32', 'v_mov_b32_e32', 'v_mul_lo_u32', 'v_cmp_ge_u32_e64'}


@lru_cache(maxsize=32768)
def operands(text):
    found = {'vcc_lo'} if 'vcc' in text else set()
    for bank, lower, upper, single in REG.findall(text):
        if single:
            found.add(bank + single)
        else:
            found.update(bank + str(index) for index in range(int(lower), int(upper) + 1))
    return TRACK.intersection(found)


def first(code):
    """Follow both direct successors to first explicit mention or end. Not an EXEC/lane simulation."""
    pending = [(0, TRACK)]
    seen, touches, frontier = set(), set(), set()
    while pending:
        offset, live = pending.pop()
        if not live or (offset, live) in seen:
            continue
        seen.add((offset, live))
        require(offset in code, 'outside linked body')
        opcode, text, raw = code[offset]
        if opcode == 's_endpgm':
            continue
        if any(token in opcode for token in ('pc_', 'call', 'movrel', 'gpr_idx')):
            frontier.update((offset, name, opcode) for name in live)
            continue
        used = operands(text) & live
        if 'vcc' in opcode and 'vcc_lo' in live:
            used = used | {'vcc_lo'}
        if used:
            count = 2 if opcode == 'v_add_co_u32' else int(opcode in DEST)
            fields = text.split(', ')
            destination = operands(', '.join(fields[:count])) - operands(', '.join(fields[count:]))
            touches.update((offset, name, opcode, name in destination) for name in used)
            live = live - used
        if 'branch' in opcode:
            pending.append((instrument.branch(offset, raw), live))
        if opcode != 's_branch':
            pending.append((offset + len(raw), live))
    return sorted(touches), sorted(frontier)


def linked(proofs):
    images = defaultdict(list)
    for proof in proofs:
        images[proof['image']].append(proof)
    for digest, sites in sorted(images.items()):
        path = support.MODULES / (digest + '.hsaco')
        image = path.read_bytes()
        require(sha(image) == digest, 'different linked image')
        for site in sites:
            offset, join = site['offset'], site['join']
            body = image[offset:offset + site['length']]
            require(sha(body) == site['instrumented'] and sha(body[site['decode']:join]) == site['window'],
                    'different linked site')
            yield site['instrumented'], instrument.disassemble(path, site['address'] + join, body[join:])


def inspect(proofs):
    evidence = []
    counts, unknown = defaultdict(Counter), []
    mentioned, incomplete = Counter(), Counter()
    for body, code in linked(proofs):
        touches, frontier = first(code)
        mentioned.update({name for _, name, _, _ in touches})
        incomplete.update({name for _, name, _ in frontier})
        evidence.append([body, touches, frontier])
        for where, register, opcode, write_only in touches:
            counts[register][opcode] += 1
            if not write_only:
                unknown.append([body, where, register, opcode])
    return dict(sites=len(evidence), counts=counts, unclassified=unknown, sites_with_mentions=mentioned,
                sites_open_at_indirection=incomplete, sha256=sha(encode(evidence)))


def report():
    raw = verified(support.PROOFS, forecast.WIRE)
    manifest = parse(verified(support.SUPPORT, forecast.WIRE))
    require(sha(raw) == manifest['paths_sha256'], 'wrong path registry')
    _, _, pilot = w2.inputs()
    return dict(controls=inspect(pilot.values()), roster=inspect(map(parse, raw.splitlines())),
                controls_pin=w2.FREEZE, support_pin=forecast.WIRE, paths_sha256=sha(raw),
                scope='First explicit register touches on direct paths only. No implicit effects, EXEC, lane or timing '
                      'claim. Diagnostic on the complete roster, never a selection or an exclusion.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    write = parser.parse_args().write
    result = report()
    for key in ('controls', 'roster'):
        print(key, result[key]['sites'], 'unclassified:', len(result[key]['unclassified']),
              'open at indirection:', result[key]['sites_open_at_indirection'])
    publish(OUT, encode(result), write)

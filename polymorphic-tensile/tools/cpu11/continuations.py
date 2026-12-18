"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.continuations --write|--check. Conditional s11 use check."""

import argparse
from collections import Counter
from functools import lru_cache
import runpy
from types import SimpleNamespace

from cpu11 import forecast, instrument, scratch, supply, support, w2
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


OUT = supply.OUT / 'w-continuations.json'
HAZARDS = ROOT.parent / 'projects/hipblaslt/tensilelite/tensilelite/SgprHazards.py'


@lru_cache(maxsize=1)
def resolver():
    verified(HAZARDS, supply.BASE)
    return runpy.run_path(str(HAZARDS))['_objdumpIndirectTargets']


def entries(code):
    """Overapproximate transfers to generated PC literals and call continuations, not arbitrary indirect targets."""
    targets, returns, unknown = {}, [], []
    offsets = sorted(code)
    for index, offset in enumerate(offsets):
        opcode, _, raw = code[offset]
        if opcode == 's_getpc_b64':
            window = []
            for where in offsets[index:index + 4]:
                mnemonic, text, _ = code[where]
                if where != offset and ('pc_' in mnemonic or 'branch' in mnemonic):
                    break
                window.append(SimpleNamespace(addr=where, mnemonic=mnemonic, raw=mnemonic + ' ' + text))
            addresses = resolver()(window)
            if len(addresses) == 1 and addresses <= code.keys():
                targets[offset], = addresses
            else:
                unknown.append((offset, opcode))
        elif opcode == 's_swappc_b64':
            returns.append(offset + len(raw))
        elif opcode != 's_setpc_b64' and any(token in opcode for token in ('pc_', 'call', 'rfe', 'movrel', 'gpr_idx')):
            unknown.append((offset, opcode))
    return targets, returns, unknown


def first(code, starts):
    pending = list(starts)
    visited, touches = set(), []
    while pending:
        offset = pending.pop()
        if offset in visited:
            continue
        visited.add(offset)
        require(offset in code, 'entry or branch outside linked tail')
        opcode, text, raw = code[offset]
        if 's11' in scratch.operands(text):
            destination, _, sources = text.partition(', ')
            writes = opcode in ('s_mov_b32', 's_mov_b64', 'v_cmp_u_f32_e64')
            touches.append((offset, opcode, writes and 's11' in scratch.operands(destination)
                            and 's11' not in scratch.operands(sources)))
            continue
        if opcode in ('s_setpc_b64', 's_swappc_b64', 's_endpgm'):
            continue
        if 'branch' in opcode:
            pending.append(instrument.branch(offset, raw))
        if opcode != 's_branch':
            pending.append(offset + len(raw))
    return sorted(touches)


def inspect(proofs):
    evidence, open_sites = [], {}
    writes, possible = Counter(), Counter()
    for digest, code in scratch.linked(proofs):
        targets, returns, unknown = entries(code)
        touches = first(code, {0, *targets.values(), *returns})
        evidence.append((digest, targets, returns, unknown, touches))
        unresolved = [(where, opcode) for where, opcode, write in touches if not write]
        if unresolved or unknown:
            open_sites[digest] = dict(possible_uses=unresolved, unknown_targets=unknown)
        writes.update(opcode for _, opcode, write in touches if write)
        possible.update(opcode for _, opcode in unresolved)
    return dict(sites=len(evidence), literal_sites=sum(len(row[1]) for row in evidence),
                returns=sum(len(row[2]) for row in evidence), unknown_targets=sum(len(row[3]) for row in evidence),
                sites_with_touches=sum(bool(row[4]) for row in evidence), first_destinations=writes,
                possible_uses=possible, open_sites=open_sites, sha256=sha(encode(evidence)))


def report():
    paths = verified(support.PROOFS, forecast.WIRE)
    require(sha(paths) == parse(verified(support.SUPPORT, forecast.WIRE))['paths_sha256'], 'different W1 paths')
    return dict(controls=inspect(w2.inputs()[2].values()), roster=inspect(map(parse, paths.splitlines())),
                controls_pin=w2.FREEZE, support_pin=forecast.WIRE, paths_sha256=sha(paths),
                resolver_sha256=sha(verified(HAZARDS, supply.BASE)),
                scope='First explicit s11 mention from join, all recognized PC targets and every return. '
                      'Assumes this target set; not a proof of runtime PCs, implicit uses or retirement. No exclusions.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    write = parser.parse_args().write
    publish(OUT, encode(report()), write)

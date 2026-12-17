#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_id.py gate|identify [--check]. Offline only."""

import argparse
from dataclasses import asdict, replace
from math import isfinite
from statistics import mean, median, stdev

from codex_mech import LOCAL, PRIOR, SKINNY, Services, require, split_terms, stream_ratio
from codex_mech_graph import EDITS, MODEL, OUT, admitted_work, prior, publish
from codex_mech_local import read as read_local, sha
from codex_mech_remote import read as read_remote


GATES = {
    'gate.txt': 'd6c2aeea2a5d81bf6c76cf6a26d15d52775078c7b0a1519c47928c26e7b101cf',
    'sk-gate.jsonl': 'cd2afe71b47624a4bc566d67af28da270adacf866e3109142b208b3d05efdb28',
}


def locked(name, digest):
    raw = (OUT / name).read_bytes()
    require(sha(raw) == digest, 'changed evidence: ' + name)
    return raw


def gates():
    publish(EDITS / 'codex-mech-prior.json', prior(), True)
    inputs = [locked(name, digest) for name, digest in GATES.items()]
    read_local(inputs[0])
    read_remote(inputs[1])
    return inputs


def contrast(blocks):
    require(len(blocks) == 7 and all(len(block) == 2 for block in blocks), 'missing repeat')
    require(all(len(slots) == 2 and all(type(value) in (float, int) and isfinite(value) and value > 0
                                       for value in slots) for block in blocks for slots in block), 'bad slot')
    times = [[mean(slots) for slots in block] for block in blocks]
    ratios = [after / before for before, after in times]
    null = [[abs(left - right) for left, right in block] for block in blocks]
    relative = [[abs(left - right) / mean([left, right]) for left, right in block] for block in blocks]
    noise = max(median(arm) for arm in zip(*relative, strict=True))
    return dict(blocks=times, base_edit_us=[median(arm) for arm in zip(*times, strict=True)],
                arm_sd_us=[stdev(arm) for arm in zip(*times, strict=True)],
                null_us=max(median(arm) for arm in zip(*null, strict=True)), null_pct=100 * noise,
                null_ok=noise <= .05, delta_pct=100 * (median(ratios) - 1), sd_pct=100 * stdev(ratios))


def exposure(estimates, admissible):
    require(len(estimates) == 7, 'incomplete identification')
    if None in estimates:
        return dict(status='unidentified: no positive work or singular', values=estimates, estimate=None)
    value = median(estimates)
    limits = [median(estimates[:index] + estimates[index + 1:]) for index in range(7)]
    low, high = min(limits), max(limits)
    status = ('unidentified: null' if not admissible else
              'identified' if 0 < low <= value <= high < 1 else 'unidentified: physical bounds')
    return dict(values=estimates, estimate=value, leave_block=[low, high], status=status)


def estimate(series):
    require(set(series) == {'R', 'W', 'S'}, 'identification support')
    summary = {key: contrast(blocks) for key, blocks in series.items()}
    local, whole, skinny = (summary[key] for key in ('R', 'W', 'S'))
    base, edit = (split_terms(LOCAL, 2, parts) for parts in (1, 2))
    values = []
    for before, after in local['blocks']:
        ratio = after / before
        denominator = ratio * base['idle'] - edit['idle']
        values.append((edit['serial'] - ratio * base['serial']) / denominator if denominator else None)
    rdna = exposure(values, local['null_ok'] and local['delta_pct'] < -local['null_pct'])
    dispatch = PRIOR.dispatch_us
    values = [2 * (sparse - dispatch) / (full - dispatch) - 1 if min(full, sparse) > dispatch else None
              for (full, _), (sparse, _) in zip(whole['blocks'], skinny['blocks'], strict=True)]
    cdna = exposure(values, whole['null_ok'] and skinny['null_ok'])
    setup = median(after - before for before, after in whole['blocks'])
    setup_ok = whole['null_ok'] and setup > whole['null_us']
    params = Services(rdna_private=rdna['estimate'] if rdna['status'] == 'identified' else PRIOR.rdna_private,
                      cdna_private=cdna['estimate'] if cdna['status'] == 'identified' else PRIOR.cdna_private,
                      setup_us=setup if setup_ok else PRIOR.setup_us, peer_us=0)
    work = admitted_work(SKINNY, 304, 152, 1, 'tree')
    require(work['rounds'] == 1, 'one peer needed')
    peer = None
    if cdna['status'] == 'identified':
        peer = median(after - before * stream_ratio(work, before, params) for before, after in skinny['blocks'])
    peer_ok = peer is not None and peer > skinny['null_us']
    params = replace(params, peer_us=peer if peer_ok else PRIOR.peer_us)
    return dict(model_commit=MODEL, contrasts=summary, parameters=asdict(params),
                identification=dict(rdna_private=rdna, cdna_private=cdna,
                                    setup_us=dict(estimate=setup, identified=setup_ok),
                                    peer_us=dict(estimate=peer, identified=peer_ok)),
                fallback='Unidentified services keep the committed prior, not the diagnostic estimate.')


def identify():
    local, remote = gates()
    from codex_mech_pins import TIMES
    timed = {name: locked(name, digest) for name, digest in TIMES.items()}
    data = {'R': read_local(timed['measure.txt'], local), **read_remote(timed['sk-measure.jsonl'], remote)}
    return dict(**estimate(data), evidence=GATES | TIMES)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['gate', 'identify'])
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.stage == 'gate':
        gates()
        print('local and remote gates accepted')
    else:
        publish(OUT / 'id.json', identify(), args.check)

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.readout [--write] (no device or release needed)."""

import argparse
from itertools import combinations

from graph_origami.evidence import encode, git, parse, publish, require, sha, verified
from usotail import address, channel, reader, ticket
from usotail.registry import EDITS, RESULTS


REGISTRATION = 'f3f0086ffe6d62b6e04576328a3266cfc38f5f80'
PERMIT = 'ea59a4ce365da3062bd736d41ab6ed779122d06a'
PUBLICATION = '31d4b6c271bc8a6fd3f86e1bb782c2f72d8d17b9'
PROSPECTIVE = 'graph/edits/codex-usotail-reader.json'
ARTIFACT = 'graph/origami/usotail/reader-result.json'


def diagnostics(records, result):
    require(result['dominance_failures'] == 0 and not result['identified'] and result['columns'] is None,
            'not the observed map rejection')
    columns = result['diagnostics']['xor_hypothesis']
    peaks = [[hist.index(max(hist)) for hist in fields[0]] for _, fields in records]
    order = reader.offsets()
    size = len(order)
    rates = {metric: min(max(hist) / sum(hist) for _, fields in records for hist in fields[index])
             for index, metric in enumerate(reader.design()['metrics'])}
    summaries = []
    for pool in range(2):
        observations = peaks[pool * size:(pool + 1) * size]
        errors = [[peak ^ origin ^ address.channel(columns, offset)
                   for peak, origin in zip(row, observations[0], strict=True)]
                  for offset, row in zip(order, observations, strict=True)]
        parts = {}
        for label, first, last in [('zero_and_single', 0, 27), ('double', 27, 352), ('random', 352, 480)]:
            group = errors[first:last]
            parts[label] = dict(offsets=len(group), offsets_wrong=sum(any(row) for row in group),
                                xcd_wrong=sum(bool(value) for row in group for value in row),
                                first_wrong=next((order[index] for index in range(first, last) if any(errors[index])), None))
        require(sum(part['xcd_wrong'] for part in parts.values()) == result['diagnostics']['errors'][pool],
                'stratified count differs from preregistered rule')
        summaries.append(dict(region=pool, origin=observations[0], errors=parts,
                              differing_relative_labels_across_xcd=sum(len(set(row)) > 1 for row in errors),
                              one_hot_miss_bits=[bit for bit in reader.BITS if any(errors[bit - 1])]))
    changed, witness = [0] * 8, None
    for left, right in combinations(range(size), 2):
        same = [[peaks[pool * size + left][domain] == peaks[pool * size + right][domain]
                 for domain in range(8)] for pool in range(2)]
        if same[0] != same[1]:
            for domain in range(8):
                changed[domain] += same[0][domain] != same[1][domain]
            if witness is None:
                witness = dict(offsets=[order[left], order[right]], same_channel=same,
                               labels=[[peaks[pool * size + index] for index in (left, right)] for pool in range(2)],
                               dispatch_ordinals=[[pool * size + index + 1 for index in (left, right)] for pool in range(2)])
    return dict(min_dominance=rates, per_region=summaries, unordered_pairs_per_xcd=size * (size - 1) // 2,
                collision_status_changes_per_xcd=changed, first_changed_pair=witness)


def report():
    for earlier, later in ((REGISTRATION, PERMIT), (PERMIT, PUBLICATION)):
        git('merge-base', '--is-ancestor', earlier, later)
    files = [(reader.PLAN, REGISTRATION), (PROSPECTIVE, REGISTRATION),
             ('graph/origami/usotail/tagged-permit.json', PERMIT), ('graph/origami/usotail/reader-raw.json', PUBLICATION)]
    pins = {name: dict(commit=pin, sha256=sha(verified(name, pin))) for name, pin in files}
    forecast = parse(verified(PROSPECTIVE, REGISTRATION))
    require(forecast['evidence'] == dict(path=reader.PLAN, sha256=pins[reader.PLAN]['sha256']), 'wrong reader forecast')
    records = ticket.controller(reader.STEP, REGISTRATION, 'check', PUBLICATION)
    result = channel.recover(records)
    detail = diagnostics(records, result)
    return dict(schema='usotail/channel-readout/1', evidence=pins, arch='gfx942', dispatches=len(records),
                xcd_observations=8 * len(records), rule=result, descriptive=detail,
                decision='unpriced: mechanism inputs unidentified')


def projection(document):
    prior = parse(verified(PROSPECTIVE, REGISTRATION))
    detail = document['descriptive']
    return prior | dict(schema='codex-usotail/channel-result/1',
                        measured_delta=dict(time=None, wrong_xcd_labels=document['rule']['diagnostics']['errors'],
                                            xcd_observations=document['xcd_observations'],
                                            min_share=detail['min_dominance'], witness=detail['first_changed_pair']),
                        status=document['decision'], constants=None, eligible_for_pricing=False,
                        consequence='Stop before GEMM probe and panel. No time delta, not a prediction of zero.',
                        scope='This relative offset law failed; channel contention itself was not tested.',
                        recovery='No change to incumbent, existing graph weights, or product patterns.',
                        evidence=dict(path=ARTIFACT, sha256=sha(encode(document)), sources=document['evidence']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    writing = parser.parse_args().write
    data = report()
    publish(RESULTS / 'reader-result.json', encode(data), writing)
    publish(EDITS / 'codex-usotail-channel-result.json', encode(projection(data)), writing)
    print(data['decision'], data['rule']['diagnostics']['errors'], data['descriptive']['min_dominance'])

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.post POST_FREEZE [--write]."""

import argparse
from collections import defaultdict
import math
from statistics import median
import struct

from busyrate9 import meter, traffic
from busyrate9.score import EDITS
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha


PROFILE = meter.OUT / 'post-rates.json'
MIB = (1, 4, 16, 32, 64, 128)
PARTS = range(2, 9)
TYPES = ('bf16', 'f16', 'f32')
IMAGE = 'Kernels.so-000-gfx942.hsaco'


def knot(out, parts, level, samples):
    columns = (level << 20) // (4 * parts * 1024)
    elements = columns * 1024
    packet = [3, 0, 4, 0, 3, 0, 5, 0, 0, 0, 0x3f800000, 0, 0, 0, 0] + [1024, elements] * 3
    packet += [0, 1024, columns, 1, parts] + [0] * 6
    size = elements * (4 * parts + (4 if out == 'f32' else 2))
    price = traffic.interpolate(samples, 'consecutive', size / 1.25) - traffic.interpolate(samples, 'write', size / 1.25)
    return dict(elements=elements, groups=columns, sha256=sha(struct.pack('<32I', *packet)),
                bytes=size, incremental_us=price)


def registration(files):
    from busyrate9 import peer, service
    from perfwave9 import forecast

    rows, images, _, _, build = service.panel()
    raw = (forecast.DATA / 'packed.tsv').read_bytes()
    require(sha(raw) == build['packets_sha256'] and sha(traffic.TRAFFIC.read_bytes()) == service.PROFILE,
            'unbound packet or profile')
    cohort = {row['id']: row for row in rows}
    lookup = defaultdict(set)
    for line in raw.decode('ascii').splitlines():
        case, arm, _, _, post, _, _, _, name, _ = line.split()
        if post == '1':
            row = cohort[case]
            main, helper = images[case][arm]['launches']
            parts = main['raw'][1] & 0x3fff
            require(2 <= parts == helper['raw'][25] <= 8 and helper['width'] == 256
                    and helper['symbol'] == sha(name.encode()) and name in build['helpers'][row['release']],
                    'not an observed helper')
            lookup[row['out'], (parts - 1).bit_length()].add((row['release'], name))
    control = parse(traffic.TRAFFIC.read_bytes())['stream_us']
    expected = {'post.cpp': sha((ROOT / 'tools/busyrate9/post.cpp').read_bytes()),
                '/opt/rocm/lib/libamdhip64.so': build['hip']}
    cases, cells = [], {}
    for out in TYPES:
        require(all(len(lookup[out, bucket]) == 1 for bucket in (1, 2, 3)), 'ambiguous helper')
        keys = [next(iter(lookup[out, bucket])) for bucket in (1, 2, 3)]
        releases = {release for release, _ in keys}
        require(len(releases) == 1, 'different images')
        release = next(iter(releases))
        expected[f'inputs/{release}/{IMAGE}'] = build['releases'][release][IMAGE]
        cases.append(dict(id=out, release=release, argv=[out] + [name for _, name in keys]))
        cells[out] = {str(parts): dict(symbol=sha(keys[(parts - 1).bit_length() - 1][1].encode()),
                                     levels=[knot(out, parts, level, control) for level in MIB]) for parts in PARTS}
    require('probe' in files and expected == {key: value for key, value in files.items() if key != 'probe'},
            'helper source, ABI or object drift')
    shards = {str(gpu): [cases[(gpu + index) % 3] for index in range(3)] for gpu in range(8)}
    design = dict(program='probe', slots=cells, peer=peer.PEER, peer_packets=build['packets_sha256'],
                  profile_sha256=service.PROFILE, blocks=7, warm=8, hot=32, width=256,
                  path='GA2 -> 4*g*M*N partial bytes + D -> PostGSU, R10 consecutive less write null',
                  rule='Wide, dense, batch one, zero bias, alpha 1 beta 0. Median of card medians of '
                       'helper events following synthetic writes; by actual g and D, linear in elements. '
                       'No fit. Replace native parallel post only, not an additional charge. No extrapolation.')
    return design, shards


def replay(pin):
    frozen, captures, receipt = meter.archive('post', pin)
    design = frozen['design']
    slots = design['slots']
    ordered = defaultdict(list)
    for capture in captures:
        out = capture['id']
        lines = iter(capture['stdout'])
        require(next(lines) == meter.DEVICE, 'wrong post device')
        for parts in PARTS:
            control = slots[out][str(parts)]
            require(next(lines) == f"BIND {parts} {out} " + control['symbol'], 'helper identity drift')
            events = defaultdict(list)
            for block in range(7):
                for step in range(len(MIB)):
                    position = (step + block) % len(MIB)
                    level = control['levels'][position]
                    expected = ['POST', block, MIB[position], parts, level['groups'], level['sha256']]
                    *tokens, time = next(lines).split()
                    require(tokens == list(map(str, expected)) and 0. < float(time) < 1.e6, 'post count or event')
                    events[position].append(float(time))
            for index, samples in events.items():
                ordered[out, parts, index].append(median(samples))
        require(next(lines) == 'END' and next(lines, None) is None, 'trailing post data')
    require(len(ordered) == 126 and all(len(values) == 8 for values in ordered.values()), 'incomplete grid')
    for (out, parts, index), values in ordered.items():
        slots[out][str(parts)]['levels'][index]['event_us'] = meter.summary(values)
    return dict(schema='busyrate9/post/1', slots=slots, receipt=receipt, rule=design['rule'])


def estimate(slots, out, parts, elements, symbol):
    require(out in TYPES and parts in PARTS, 'untested post type')
    control = slots[out][str(parts)]
    require(control['symbol'] == symbol, 'unrecognized helper')
    for left, right in zip(control['levels'], control['levels'][1:]):
        if left['elements'] <= elements <= right['elements']:
            weight = (elements - left['elements']) / (right['elements'] - left['elements'])
            cost = (1 - weight) * left['event_us']['median'] + weight * right['event_us']['median']
            require(math.isfinite(cost) and cost > 0, 'invalid interpolation')
            return cost
    raise ValueError('outside helper support')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = replay(args.pin)
    publish(PROFILE, encode(result), args.write)
    errors = [item['incremental_us'] - item['event_us']['median'] for slots in result['slots'].values()
              for control in slots.values() for item in control['levels']]
    edit = dict(schema='busyrate9/post-edit/1', nodes=['GlobalSplitU', 'GlobalAccumulation', 'POSTGSU', 'TIME'],
                edges=['perf:GlobalAccumulation->POSTGSU', 'perf:POSTGSU->TIME'], ops=[result['rule']],
                regime='Synthetic MI300X GA2 parallel post only; 2-8 FP32 planes, 3 D types, 6 lengths',
                path='GA2 -> partial bytes -> PostGSU -> TIME', predicted_delta='post.json:design.slots levels.incremental_us',
                measured_delta='post-rates.json:slots levels.event_us.median', signed_error_us=median(errors),
                median_abs_us=median(map(abs, errors)), evidence=dict(profile=sha(encode(result)), receipt=result['receipt']))
    publish(EDITS / 'codex-busyrate9-post.json', encode(edit), args.write)
    print(result['receipt'], edit['signed_error_us'], edit['median_abs_us'])

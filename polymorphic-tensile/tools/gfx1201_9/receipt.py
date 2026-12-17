#!/usr/bin/env python3
"""Usage: from gfx1201_9.worker import decode; read a complete axis + detaxis transcript."""

import math
import re
import struct

from detaxis.packet import uid_number
from gfx1201_axis.worker import HEX, termination
from graph_origami.evidence import require, sha


PATTERNS = ('exact', 'rows', 'cols', 'mixed')


def schedule(width):
    for block in range(2 * width):
        direction = 1 if block < width else -1
        for slot in range(2 * width):
            offset = min(slot, 2 * width - 1 - slot)
            yield block, slot, (block + direction * offset) % width


def packet(case, price, tag, payload):
    rows, cols, depth = (case[key] for key in ('M', 'N', 'K'))
    layout = case['layout']
    fields = [1, price['ends'][tag]['word'], price['traversal'], case['grid'], rows, cols, 1, depth,
              0, 0, 0, 0, depth if layout[0] == 'T' else rows, rows * depth,
              cols if layout[1] == 'T' else depth, cols * depth, 0x3a800000, 0, 0, 0, 0, 0,
              rows, rows * cols, rows, rows * cols]
    data = bytes.fromhex(payload)
    require(len(data) in (172, 176, 204, 208) and data[:104] == struct.pack('<26I', *fields) and not any(data[104:]),
            'serialized v3 launch mismatch')
    return data[:6] + bytes(2) + data[8:]


def decode(case, price, proof, stdout, stderr, timed):
    diagnostic = termination(stderr)
    lines = iter(stdout.decode().splitlines())

    def take(pattern):
        match = re.fullmatch(pattern, next(lines, ''))
        require(match is not None, 'unexpected receipt line: ' + pattern.split(' ', 1)[0])
        return match.groups()

    runtime, driver, clock, sku = take(r'DEVICE gfx1201 32 (\d+) (\d+) (\d+) ([A-Za-z0-9 ()_-]+)')
    require('9070 XT' in sku and int(clock) > 0, 'unexpected device')
    take(f"PICK {case['solution_index']} {uid_number(case['uid'])} {case['symbol']}")
    gates, images, identity, normalized = {}, {}, '', None
    rows, cols = case['M'], case['N']
    count = rows * cols
    for pattern in PATTERNS:
        results = {}
        for arm, tag in enumerate(price['arms']):
            endpoint = price['ends'][tag]
            if pattern == 'exact':
                threads = case['threads']
                image, payload = take(fr"BIND {arm} {threads * case['grid']} {threads} (-|{HEX}) ([a-f0-9]+)")
                require(image == (proof[tag]['image'] if tag in ('panel', 'strip') else '-'), 'module mismatch')
                if image != '-':
                    images[tag] = image
                body = packet(case, price, tag, payload)
                require(not normalized or body == normalized, 'non-stagger change')
                normalized = body
                identity += str(endpoint['word'])
            mismatches, nonzero, digest = take(fr'GATE {pattern} {arm} (\d+) ([1-9]\d*) ({HEX})')
            identity += digest
            different, filled = int(mismatches), int(nonzero)
            require(filled <= count and different < count, 'out-of-range counts')
            if pattern not in ('rows', 'cols') or pattern in endpoint['axes']:
                require(different == 0, 'protected axis')
            if pattern == 'exact':
                require(filled == count, 'unit reference missing')
            if tag in ('remove', 'panel', 'strip'):
                require(digest == results['strict'][2], 'not bitwise strict')
            results[tag] = [different, filled, digest]
        gates[pattern] = results
    signature = sha(identity.encode())
    take('IDENTITY ' + signature)
    events, enqueue = [], []
    if timed:
        calls = price['calls']
        for block, slot, arm in schedule(len(price['arms']) + 1):
            duration, host = map(float, take(fr'SLOT {block} {slot} {arm} {calls} (\d+\.\d{{9}}) (\d+\.\d{{9}})'))
            require(math.isfinite(duration) and duration > 0 and math.isfinite(host) and host > 0, 'bad time')
            events.append(duration)
            enqueue.append(host)
    take('END')
    require(next(lines, None) is None, 'trailing output')
    return dict(status='ok', stderr=diagnostic, runtime=int(runtime), driver=int(driver), gpu=sku,
                arch='gfx1201', wgp=32, clock_khz=int(clock), normalized=normalized.hex(), images=images,
                identity=signature, gates=gates, event_us=events, enqueue_us=enqueue)

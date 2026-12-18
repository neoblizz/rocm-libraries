#!/usr/bin/env python3
"""Usage: from gfx1201_10.traversal_receipt import run, replay. Only the two WGM words are supported."""

import re
import subprocess
import time

from gfx1201_axis.worker import ENV, WARNING
from gfx1201_9.receipt import decode, packet, schedule
from gfx1201_9.worker import launch
from gfx1201_10.traversal import DATA
from gfx1201_10.traversal_predict import CYCLES, EDITED, ORIGINAL
from graph_origami.evidence import require, sha


SLOTS = tuple(schedule(3))
DEVICE = ('gpu', 'arch', 'wgp', 'clock_khz', 'driver', 'runtime')


def bindings(case, price, header):
    require(price['arms'] == ['on', 'wgm1'] and price['calls'] == 1 and price['cycles'] == CYCLES
            and price['traversal'] == ORIGINAL, 'unknown WGM probe')
    payloads = re.findall(rb'^BIND (\d+) \d+ \d+ - ([a-f0-9]+)$', header, re.M)
    require([arm for arm, _ in payloads] == [b'0', b'1'], 'expected two packed bindings')
    natural, edited = [bytes.fromhex(payload.decode()) for _, payload in payloads]
    for tag, word, raw in [('on', ORIGINAL, natural), ('wgm1', EDITED, edited)]:
        require(price['ends'][tag]['traversal'] == word and price['ends'][tag]['word'] == case['words'][0],
                'unregistered word')
        packet(case, dict(price, traversal=word), tag, raw.hex())
    require(edited == natural[:8] + b'\x01' + natural[9:] and natural[8] == 8, 'non-WGM edit')
    require(header.count(payloads[1][1]) == 1, 'ambiguous binding')
    canonical = header.replace(payloads[1][1], payloads[0][1])
    return canonical, {'on': sha(natural), 'wgm1': sha(edited)}


def parse_output(case, price, stdout, stderr, timed):
    require(stdout.endswith(b'\nEND\n'), 'truncated probe')
    header, marker, tail = stdout[:-4].partition(b'SLOT ')
    canonical, digests = bindings(case, price, header)
    gates = decode(case, price, None, canonical + b'END\n', stderr, False)
    require(all(values['on'] == values['wgm1'] for values in gates['gates'].values()), 'traversal changed output')
    slots = (marker + tail).splitlines(keepends=True)
    require(len(slots) == (CYCLES * len(SLOTS) if timed else 0), 'incomplete schedule')
    for start in range(0, len(slots), len(SLOTS)):
        block = canonical + b''.join(slots[start:start + len(SLOTS)]) + b'END\n'
        cycle = decode(case, price, None, block, stderr, True)
        for field in ('event_us', 'enqueue_us'):
            gates[field].extend(cycle[field])
    return dict(id=case['id'], uid=case['uid'], index=case['solution_index'], packets=digests,
                transcript=sha(stdout + b'\nSTDERR\n' + stderr), header=header.decode(),
                **{key: gates[key] for key in (*DEVICE, 'identity', 'status', 'stderr', 'event_us', 'enqueue_us')})


def replay(case, price, row, timed):
    slots = SLOTS * (CYCLES if timed else 0)
    text = [row['header']]
    for (block, slot, arm), event, host in zip(slots, row['event_us'], row['enqueue_us'], strict=True):
        text.append(f'SLOT {block} {slot} {arm} 1 {event:.9f} {host:.9f}\n')
    stdout = (''.join(text) + 'END\n').encode()
    stderr = WARNING if row['stderr'] == 'two_signals' else b''
    decoded = parse_output(case, price, stdout, stderr, timed)
    require(all(row[key] == value for key, value in decoded.items()), 'WGM transcript drift')


def run(directory, case, price, timed):
    raw = directory / case['id']
    require(not raw.exists(), 'duplicate attempt')
    args, stream = launch(case, price, None, timed, DATA)
    env = dict(ENV, PT_AXIS_LOCKED='1')
    if timed:
        env['PT9_EVENTS'] = '1'
    with raw.open('xb') as output:
        started = time.time()
        result = subprocess.run(args, env=env, capture_output=True, input=stream, timeout=90)
        output.write(result.stdout + b'\nSTDERR\n' + result.stderr)
    require(result.returncode == 0, f"review WGM refusal {case['id']}")
    return dict(rc=result.returncode, t0=round(started, 6), dt=round(time.time() - started, 6),
                **parse_output(case, price, result.stdout, result.stderr, timed))

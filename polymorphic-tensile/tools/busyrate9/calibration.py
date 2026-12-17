#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.calibration > panel.in; then acquire gemm freeze MANIFEST."""

from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from busyrate9.acquire import DEFINITIONS, HIP, OUT, SDK
from detaxis.packet import controls
from graph_origami.evidence import ROOT, parse, require, sha, unique, verified
from split8.protocol import PLAN, command, packet, plan, table


EXPOSED = (742, 2080, 823, 1461, 249, 2447, 268, 1520, 418, 2574, 1608, 394, 411, 1867, 1125, 1124)
ORDER = ((0, 1, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0), (0, 2, 1), (1, 0, 2))
ARMS = ('uso1', 'uso1_edit', 'off')
PIN = '301c0b838cf'


def panel():
    frame = plan()
    prices = parse(verified(OUT / 'calibration.json', PIN))
    selected = unique((row['index'], row) for row in frame['rows'] if row['id'] in prices['rows'])
    frame['rows'] = [selected[index] for index in EXPOSED]
    require(len({row['body'] for row in frame['rows']}) == 16, 'repeated calibration kernel')
    return frame


def off_packet(frame, row):
    _, _, _, raw = packet(frame, row, 0, 0)
    size = frame['kernels'][row['uid']]['recipe']['size']
    word, strict, _ = controls(size)
    require(word != strict == 0xc001 and size['staggerUMapping'] == 1, 'expected column-varying stagger')
    return raw[:4] + struct.pack('<I', word) + raw[8:]


def launches(frame, row):
    normalized = table(dict(frame, rows=[row]), output=True)
    prefix = normalized.splitlines()[0].rsplit(b' ', 1)[0]
    return normalized + prefix + b' ' + off_packet(frame, row).hex().encode() + b'\n'


def registration(files, build):
    frame = panel()
    expected = {'../host/build-gfx942/' + name: digest for name, digest in frame['libraries'].items()}
    expected.update({f'inputs/{release}/{name}': digest for release, info in frame['releases'].items()
                     for name, digest in info['images'].items()})
    with TemporaryDirectory() as scratch:
        generated = Path(scratch) / 'src'
        subprocess.run([ROOT / 'tools/busyrate9/build.sh', 'prepare', generated], stdout=subprocess.DEVNULL, check=True)
        expected.update({name: sha((generated / name).read_bytes()) for name in ('pack.cpp', 'probe.cpp')})
    inputs = table(frame)
    packed = b''.join(launches(frame, row) for row in frame['rows'])
    require((build / 'panel.in').read_bytes() == inputs and (build / 'packed.tsv').read_bytes() == packed,
            'serialized incumbent or intervention mismatch')
    expected.update({'panel.in': sha(inputs), 'packed.tsv': sha(packed)})
    require(set(files) == set(expected) | {SDK, HIP, DEFINITIONS, 'counters.hpp', 'probe', 'pack'}
            and all(files[name] == digest for name, digest in expected.items()), 'build or input drift')
    prior = verified(OUT / 'calibration.json', PIN)
    prices = parse(prior)
    require(prices['panel_sha256'] == PLAN and sha(verified(OUT / 'clocks.json', PIN)) == prices['clocks_sha256'],
            'instrument or forecast drift')
    rows = {}
    shards = {str(gpu): [] for gpu in range(4, 8)}
    for number, row in enumerate(frame['rows']):
        case = row['id']
        price = prices['rows'][case]
        require(price['uid'] == row['uid'] and price['body'] == row['body'] and price['arms']['off']['su'] > 1,
                'wrong stagger control')
        for role, name in enumerate(ARMS):
            endpoint = price['arms'][name]
            raw = off_packet(frame, row) if role == 2 else packet(frame, row, role, 0)[3]
            require(struct.unpack_from('<3I', raw, 4) == (endpoint['word'], endpoint['mapping'], endpoint['grid']),
                    'graph to packet mismatch')
        rows[case] = dict(uid=row['uid'], body=row['body'], split=price['deltas']['strict'],
                          stagger=price['deltas']['stagger'],
                          main={key: dict(clock_ghz=price['arms'][key]['clock_ghz'],
                                          nominal_fill=min(1., price['arms'][key]['grid'] / 304)) for key in ARMS})
        argv = command(frame, row, 'measure') + [sha(off_packet(frame, row))]
        shards[str(4 + number % 4)].append(dict(id=case, release=row['release'], argv=argv))
    design = dict(program='probe', scope='exposed split8 only; not latency labels', roles=ARMS, order=ORDER, warm=32,
                  gates='exact + protected axes and bitwise replay for every arm; OFF cols observed only',
                  split='uso1 to uso1_edit including PostGSU', stagger='off to uso1', units=prices['units'],
                  prices_sha256=sha(prior), clocks_sha256=prices['clocks_sha256'], path=prices['path'],
                  rule='R1 duration, positivity, clock, duty and C/E gates; all six passes for paired summaries',
                  prediction=rows)
    return design, shards, ['tools/busyrate9/calibration.py']


if __name__ == '__main__':
    sys.stdout.buffer.write(table(panel()))

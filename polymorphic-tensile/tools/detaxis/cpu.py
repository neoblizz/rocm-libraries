#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m detaxis.cpu axis|column [--scratch] [--write]."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from detaxis.packet import NAMES
from detaxis.register import candidates, cpu_lines
from detaxis.registry import DATA, HOST, LIBRARIES, OUT
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha


SHIPPED = '9adc6cf75025dfc31a29d9a20cd549ba87c15ea9'
TARGET = dict(hip='36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d',
              compiled='9bf86dce01f2236a948da1b3bc21ab947c7d13d8faced6b1d0194e5153b016f8',
              binary='b6c9d6f7f1c27705fb62c65ca2d4f2cfdded6e65c2e108a20011bbef8afc33a1')
PACK = '67de3da666ff7246af5f110a2c4b5c7c4882b9bc888038935d38c19158fd40df'
BUILDS = dict(baseline=(SHIPPED, '49d30dcb78f18b2b1567519e31fab78ad4743f4939c67cdddb26c6f3756ddfe8',
                       'f3619c1840419c3b0c22a4dfaf0ed5567017861fa65897f43748a943fb30930c'),
              pack=(HOST, '59837f04cdb81848998ce9e34f9ce0697adcb2f22e8f8c83c85b56d00064985b',
                    'baf7572d071dc300aac1378754b1fc2b03a64a27db3d5e99afbf3414c9154857'),
              cpu=(HOST, 'e37dc8b275ee51a7b11ae2154d75defebdf0fdfbff8c500a812b14f31041a888',
                   LIBRARIES['tensilelite/libtensilelite-host.so']))


def expected(plan, modes):
    lines = []
    for row in plan['rows']:
        args = row['launch']
        for mode in range(modes):
            lines.append(' '.join(map(str, ['PACK', row['id'], mode, *args[5:10], args[12 + mode]])))
    return ('\n'.join(lines) + '\n').encode('ascii')


def check_packets(plan):
    candidates(plan)
    require(plan['host'] == HOST and plan['libraries'] == LIBRARIES, 'wrong host')
    for row in plan['rows']:
        original, strict, *third = map(bytes.fromhex, row['launch'][12:])
        require(original[:6] + bytes(2) + original[8:] == strict, 'bad USO1 clamp')
        if plan['cohort'] == 'axis' and third:
            flipped = bytearray(original)
            flipped[7] ^= 0x20
            require(third == [flipped], 'non-driver change')
        if plan['cohort'] == 'column':
            require(third[0][:6] == original[:6] and third[0][8:] == original[8:]
                    and third[0][7] == original[7] ^ 0x20, 'non-E1 change')


def report(plan, scratch):
    check_packets(plan)
    with TemporaryDirectory() as directory:
        frame = Path(directory) / 'frame.cpp'
        subprocess.run(['bash', ROOT / 'tools/detaxis/assemble.sh', frame], check=True)
        require(sha(frame.read_bytes()) == TARGET['compiled'] and sha((ROOT / 'tools/detaxis/pack.cpp').read_bytes())
                == PACK, 'source drift')
    cohort = plan['cohort']
    inputs = cpu_lines(plan)
    if scratch:
        require((DATA / f'{cohort}.in').read_bytes() == inputs, 'input drift')
    outputs = {}
    for name, (pin, binary, host) in BUILDS.items():
        modes = 3 if cohort == 'column' and name != 'baseline' else 2
        transcript = expected(plan, modes)
        if scratch:
            require((DATA / name / f'{cohort}.out').read_bytes() == transcript, 'CPU pack failure: ' + name)
            path = DATA / name / {'baseline': 'pack.out', 'pack': 'build.out', 'cpu': 'result'}[name]
            lines = path.read_text().splitlines()
            if name == 'cpu':
                require(lines[4:9] == [TARGET['compiled'], TARGET['binary'], TARGET['hip'], *LIBRARIES.values()],
                        'wrong target build')
                lines = lines[1:4]
            require(lines == [PACK, binary, host], 'wrong packing harness')
        outputs[name] = dict(pin=pin, pack=binary, tensile=host, modes=modes, packets=transcript.count(b'\n'),
                             stdout_sha256=sha(transcript))
    return dict(schema='codex-detaxis/cpu/1', cohort=cohort, plan_sha256=sha(encode(plan)),
                input_sha256=sha(inputs), pack_cpp=PACK, bindings=outputs, target=TARGET, libraries=LIBRARIES,
                arms=sum(len(row['predictions']) for row in plan['rows']),
                order=NAMES[cohort], result='byte match; OFF and USO1 common to all three builds',
                normalization='null pointers, all other bytes retained; images in rows[].launch[12:]')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort', choices=NAMES)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--scratch', action='store_true')
    args = parser.parse_args()
    require(not args.write or args.scratch, 'publication needs observed transcripts')
    plan = parse((OUT / f'{args.cohort}.json').read_bytes())
    publish(OUT / f'cpu-{args.cohort}.json', encode(report(plan, args.scratch)), args.write)

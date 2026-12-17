#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m splitcost.replay probe|test FREEZE_PIN [--write]."""

import argparse
import os
import subprocess
import sys

from graph_origami import extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, verified
from splitcost.forecast import STOCK, projection, runtime, verify_gates
from splitcost.inventory import BASE, EDITS
from splitcost.model import build, price
from splitcost.prepare import published
from splitcost.protocol import DATA, OUT, stage_frame
from splitcost.screen import blob
from splitcost.validate import forecast_set


def compare_build(historical, observed):
    artifact_keys = {'binding_sha256', 'static_sha256'}
    require(historical.keys() == observed.keys() and historical['revision'] == observed['revision']
            and historical['trees'] == observed['trees'], 'different Origami source inputs')
    return {key: historical[key] == observed[key] for key in sorted(artifact_keys & historical.keys())}


def numerical(role, pin, write=False):
    path = OUT / (role + '-freeze.json')
    freeze = parse(verified(path, pin))
    published(pin, freeze['model_pin'])
    frame = stage_frame(role)
    gate = verify_gates(role, freeze['gate_pin'])
    forecast_set(frame, role, gate, freeze)
    for name, digest in freeze['sources'].items():
        source = 'tools/splitcost/' + name
        require(sha(blob(freeze['model_pin'], source)) == digest, 'wrong original source')
        if name in ('model.py', 'service.hpp', 'native.cpp', 'trace.py'):
            require(sha((ROOT / source).read_bytes()) == digest, 'model source drift')
    for name, digest in freeze['inputs'].items():
        require(sha(verified(name, BASE)) == digest, 'backend input changed')
    structure = parse(verified(GRAPH, BASE))
    constants = None
    if role == 'test':
        data = verified(OUT / 'constants.json', freeze['constants_pin'])
        require(sha(data) == freeze['constants_sha256'], 'wrong fit')
        constants = parse(data)
    env = dict(os.environ, PYTHONPATH=f'{ROOT}/tools:{DATA}/stock/py')
    stock = parse(subprocess.check_output([sys.executable, '-B', '-m', 'splitcost.forecast', role,
                                        freeze['gate_pin'], '--stock'], cwd=ROOT, env=env))
    native = runtime(extensions.NATIVE) | dict(static_sha256=sha((build() / 'install/lib/liborigami.a').read_bytes()))
    binaries = dict(native=compare_build(freeze['native'], native), stock=compare_build(freeze['stock'], stock['build']))
    require(stock['build']['revision'] == STOCK and extensions.constants()[1] == freeze['native_constants_sha256'],
            'unregistered control model')
    selected = [row for row in frame['rows'] if row['role'] == role]
    rebuilt = {}
    refused = dict(gate['refused'])
    for row in selected:
        case = row['id']
        if case in refused:
            continue
        control = stock['estimates'][case]
        rates = constants['arches'][row['arch']]['rates'] if constants else None
        if control['refusal'] or (constants and rates is None):
            refused[case] = control['refusal'] or 'no-admitted-probe-fit'
            continue
        rebuilt[case] = price(frame, row, gate['passed'][case], control, structure, rates)
    require(encode(rebuilt) == encode(freeze['forecasts']) and encode(refused) == encode(freeze['refused']),
            'numerical forecast or refusal drift')
    edit = projection(role, selected, freeze)
    require(verified(EDITS / f'codex-splitcost-{role}-freeze.json', pin) == encode(edit), 'graph projection drift')
    report = dict(schema='splitcost/numerical-audit/1', role=role, freeze_sha256=sha(encode(freeze)),
                  pin=pin, forecast_records_sha256=sha(encode(rebuilt)), estimates=len(rebuilt), refusals=len(refused),
                  graph_sha256=sha(encode(edit)), original_builds={key: freeze[key] for key in ('stock', 'native')})
    print('byte-equal numerical records:', len(rebuilt), 'refused:', len(refused), 'artifact equality:', binaries)
    publish(OUT / f'{role}-numerical.json', encode(report), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role', choices=('probe', 'test'))
    parser.add_argument('pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    numerical(args.role, args.pin, args.write)

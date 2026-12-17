#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m splitcost.forecast probe|test GATE_PIN [--constants PIN] [--write]."""

import argparse
from collections import Counter
import os
import subprocess
import sys

from graph_origami import backend, extensions
from graph_origami.evidence import BASE as STOCK, GRAPH, ROOT, encode, git, parse, publish, require, sha, verified
from splitcost.audit import audit
from splitcost.inventory import BASE, EDITS
from splitcost.model import build, price
from splitcost.prepare import published
from splitcost.protocol import DATA, DESIGN, EXTRA, FIT, MOVE, OUT, PLAN, RATES, SUPPLEMENT, gates, read, stage_frame
from splitcost.register import graph
from splitcost.validate import forecast_set
from splitx.forecast import runtime


BACKEND = (GRAPH, 'tools/graph_core.py', 'graph/origami/constants.json', 'tools/splitx/forecast.py',
           *('tools/graph_origami/' + name + '.py' for name in ('evidence', 'backend', 'extensions', 'panel')))
SOURCES = ('service.hpp', 'native.cpp', 'model.py', 'forecast.py', 'register.py', 'trace.py', 'protocol.py',
           'prepare.py', 'screen.py', 'supplement.py', 'audit.py', 'validate.py', 'placement.py', 'statistics.py')


def stock(role):
    frame, gate = stage_frame(role), gates(role)
    structure = parse(verified(GRAPH, BASE))
    estimates = {}
    for row in frame['rows']:
        if row['role'] == role and row['id'] in gate['passed']:
            kernel = frame['panels'][row['arch']]['kernels'][row['uid']]['recipe']
            estimates[row['id']] = backend.predict(row['edit'], kernel, row['cell'], base_edit=row['base'], graph=structure)
    return dict(build=runtime(STOCK), estimates=estimates)


def verify_gates(role, pin):
    def check(stage, revision):
        result = read(OUT / f'{stage}.json')
        audit(stage, result['permit_pin'], at=revision)

    if role == 'probe':
        check('probe-gate', SUPPLEMENT)
        check('s1-gate', pin)
        published(pin, SUPPLEMENT)
    else:
        check('test-gate', pin)
        check('moved-gate', pin)
    return gates(role)


def projection(role, rows, freeze):
    result = []
    for row in rows:
        case = row['id']
        estimate = freeze['forecasts'].get(case)
        entry = {name: row[name] for name in ('id', 'arch', 'uid', 'index', 'body', 'source', 'problem', 'exact',
                                             'lane', 'stratum', 'tiles', 'slots', 'parts', 'workspace', 'padded', 'edit')}
        if role == 'test':
            entry.update(freeze['support'][case])
        result.append(entry | dict(predicted_delta_pct=estimate['delta_pct'] if estimate else None,
                                   predicted_components_cycles=estimate.get('component_cycles') if estimate else None,
                                   measured_delta_pct=None, refusal=freeze['refused'].get(case)))
    path = 'graph/splitcost/'
    evidence = {path + 'plan.json': PLAN, path + 'supplement.json': EXTRA,
                path + role + '-freeze.json': sha(encode(freeze))}
    if role == 'test':
        evidence[path + 'constants.json'] = freeze['constants_sha256']
        evidence[path + 'placement.json'] = freeze['placement_sha256']
    return graph(role + '-freeze', evidence, result)


def document(role, gate_pin, model_pin, constants_pin=None):
    require((role == 'test') == bool(constants_pin), 'probe must not read fitted prices; test must bind a fit')
    published(model_pin, gate_pin)
    gate = verify_gates(role, gate_pin)
    frame = stage_frame(role)
    inputs = {key: sha(verified(key, BASE)) for key in BACKEND}
    sources = {name: sha(verified('tools/splitcost/' + name, model_pin)) for name in SOURCES}
    constants = None
    if constants_pin:
        published(model_pin, constants_pin)
        constants = parse(verified(OUT / 'constants.json', constants_pin))
        require(constants_pin == FIT and sha(encode(constants)) == RATES and constants['plan_sha256'] == PLAN
                and constants['supplement_sha256'] == EXTRA and sha(verified(OUT / 'placement.json', model_pin)) == MOVE,
                'constants not from the registered probe')
    env = dict(os.environ, PYTHONPATH=f'{ROOT}/tools:{DATA}/stock/py')
    controls = parse(subprocess.check_output([sys.executable, '-B', '-m', 'splitcost.forecast', role,
                                              gate_pin, '--stock'], cwd=ROOT, env=env))
    require(controls['estimates'].keys() == gate['passed'].keys(), 'inconsistent stock support')
    structure = parse(verified(GRAPH, BASE))
    selected = [row for row in frame['rows'] if row['role'] == role]
    estimates, refused = {}, dict(gate['refused'])
    for row in selected:
        case = row['id']
        if case in refused:
            continue
        control = controls['estimates'][case]
        if control['refusal']:
            refused[case] = control['refusal']
            continue
        rates = constants['arches'][row['arch']]['rates'] if constants else None
        if constants and rates is None:
            refused[case] = 'no-admitted-probe-fit'
            continue
        record = price(frame, row, gate['passed'][case], control, structure, rates)
        needed = set(frame['methods']) if role == 'test' else {'ext', 'stock', 'zero'}
        require(needed <= record['delta_pct'].keys(), 'missing forecast arm')
        estimates[case] = record
    require(estimates.keys().isdisjoint(refused) and len(estimates) + len(refused) == len(selected)
            and estimates.keys() | refused.keys() == {row['id'] for row in selected}, 'incomplete freeze')
    native = runtime(extensions.NATIVE) | dict(static_sha256=sha((build() / 'install/lib/liborigami.a').read_bytes()))
    result = dict(schema='splitcost/freeze/1', role=role, design=DESIGN, plan_sha256=PLAN,
                  supplement=SUPPLEMENT, supplement_sha256=EXTRA, gate_pin=gate_pin, gate_sha256=sha(encode(gate)),
                  model_pin=model_pin, inputs=inputs, sources=sources, stock=controls['build'], native=native,
                  native_constants_sha256=extensions.constants()[1], constants_pin=constants_pin,
                  constants_sha256=sha(encode(constants)) if constants else None,
                  forecasts=estimates, refused=refused, units='reference cycles and latency percent, negative faster',
                  regime='warm fixed buffers; USO1 on both arms; dense BF16; incumbent UID and main text fixed',
                  path='SummationSplit -> GRID_FILL + REDUCTION_TRAFFIC + EXTRA_LAUNCH + SPLIT_OVERHEAD -> TIME')
    if role == 'probe':
        result.update(roles=dict(D='direct', M='split main only', C='split main + PostGSU'),
                      prior='D=ext(before), M=ext(after)-native_post, C=ext(after); no fitted constants')
    else:
        support = {}
        for row in selected:
            arch = constants['arches'][row['arch']]
            population = 'exact' if row['exact'] else 'transfer'
            reason = arch['coverage']['admitted'][population]['reasons'].get(row['id'], [])
            require(row['layout'] in arch['layouts'], 'layout outside calibrated regime')
            support[row['id']] = dict(extrapolated=bool(reason), outside=reason, layout=row['layout'],
                                      K=row['cell']['K'], macro=row['macro'])
        result.update(primary=frame['primary'], secondary='ext+cost minus ext only after primary passes',
                      support=support, placement_sha256=MOVE, timing_lanes=read(OUT / 'placement.json')['timed_lanes'],
                      controls=frame['methods'], comparator='ext+round descriptive only',
                      resamples=frame['resamples'], seed=frame['seed'])
    forecast_set(frame, role, gate, result)
    return result, projection(role, selected, result)


def request(role, arch, write):
    freeze = read(OUT / f'{role}-freeze.json')
    require(freeze['role'] == role and any(case.startswith(arch + '-') for case in freeze['forecasts']),
            'no frozen support for this request')
    item = dict(stage=role, arch=arch, plan_sha256=PLAN, supplement_sha256=EXTRA, freeze_sha256=sha(encode(freeze)))
    publish(OUT / f'{role}-{arch}-request.json', encode(item), write)


def main(args):
    role = args.role
    if args.stock:
        sys.stdout.buffer.write(encode(stock(role)))
        return
    path = OUT / (role + '-freeze.json')
    model = git('rev-parse', 'HEAD') if args.write else read(path)['model_pin']
    freeze, edit = document(role, args.gate_pin, model, args.constants)
    publish(path, encode(freeze), args.write)
    publish(EDITS / ('codex-splitcost-' + role + '-freeze.json'), encode(edit), args.write)
    print(Counter(case.split('-')[0] for case in freeze['forecasts']), 'refused', len(freeze['refused']))
    for arch in args.request:
        request(role, arch, args.write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role', choices=('probe', 'test'))
    parser.add_argument('gate_pin')
    parser.add_argument('--constants')
    parser.add_argument('--request', choices=('gfx1201', 'gfx942'), action='append', default=[])
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--stock', action='store_true', help=argparse.SUPPRESS)
    group.add_argument('--write', action='store_true')
    main(parser.parse_args())

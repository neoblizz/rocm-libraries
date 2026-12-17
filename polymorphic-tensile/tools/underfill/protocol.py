"""Usage: shared by underfill.prepare, underfill.collect and underfill.audit (no GPU imports)."""

from pathlib import Path
import re

from graph_origami.evidence import ROOT, encode, require, sha
from splitcost.protocol import approval
from splitx.protocol import approval_time, read, timestamp
from underfill.design import EDITS, OUT, PLAN, ROOFS, series
from underfill.trace import arguments, roles, validate_gate


REGISTRATION = 'ba0e51b3f138cc642c39656fae5872a5964f22c6'
PRIOR = '62c91001258945856c6e91e56b25132c95ce3f7a9b62cd88d4ccf0f07d87508e'
BOUNDS = '0abfda9523c68cbbb434db64a0525ee584c60246f297bcab5eb87c6fe687881e'
ARMS = '8e67a5c9339e75155b3cd428ca2586d2712ac0f09a2eaf5dc9814d8393cc2b5b'
DATA = Path.home() / 'pt-data/codex-underfill'
ARCH = {'local': 'gfx1201', 'bare': 'gfx942'}
GATES = ('probe-gate', 'panel-gate')
STAGES = (*GATES, 'probe', 'panel')
SOURCES = ('orchestration/gpu-lock.sh', 'bench/gfx1201/gpu_busy_check.sh', 'tools/graph_origami/evidence.py',
           *('tools/splitx/' + name for name in ('probe.cpp', 'protocol.py', 'collect.py', 'clock.py', 'trace.py')),
           *('tools/splitcost/' + name for name in ('collect.py', 'trace.py', 'protocol.py', 'validate.py')),
           *('tools/underfill/' + name for name in ('batch.cpp', 'busy.hpp', 'driver.patch', 'build.sh', 'remote.sh',
                                                    'design.py', 'trace.py', 'protocol.py', 'collect.py', 'prepare.py')))


def locked_plan():
    frame = read(OUT / 'plan.json')
    require(sha(encode(frame)) == PLAN, 'wrong F1 plan')
    return frame


def batches(frame, role, arch):
    if role == 'probe':
        return series(frame, arch)
    require(role == 'panel', 'unknown cohort')
    return {row['id']: [row] for row in frame['rows'] if row['arch'] == arch and row['role'] == role}


def path(stage, arch, suffix='permit'):
    require(stage in STAGES and arch in ARCH.values(), 'unknown stage or architecture')
    return OUT / f'{stage}-{arch}-{suffix}.json'


def inputs(stage, arch):
    prior = EDITS / 'codex-underfill-probe-freeze.json'
    files = [OUT / 'runtime.json', OUT / 'screen.json', OUT / 'plan.json', OUT / 'roofs.json', prior,
             OUT / f'CANDIDATES-{arch}.json']
    if stage not in GATES:
        files.extend([path(stage + '-gate', arch, 'summary'), path(stage, arch, 'request'), OUT / 'bounds.json',
                      EDITS / 'codex-underfill-arms-freeze.json'])
        if stage == 'panel' and arch == 'gfx1201':
            files.extend([OUT / 'constants.json', OUT / 'panel-freeze.json'])
    result = {file.relative_to(ROOT).as_posix(): sha(file.read_bytes()) for file in files}
    require(result['graph/underfill/plan.json'] == PLAN and result['graph/underfill/roofs.json'] == ROOFS
            and result[prior.relative_to(ROOT).as_posix()] == PRIOR, 'wrong design or prior')
    if stage not in GATES:
        require(result['graph/underfill/bounds.json'] == BOUNDS
                and result['graph/edits/codex-underfill-arms-freeze.json'] == ARMS, 'wrong F3 freeze')
    return result


def gate_set(frame, role, arch):
    gate = read(path(role + '-gate', arch, 'summary'))
    cases = batches(frame, role, arch)
    require(gate['stage'] == role + '-gate' and gate['arch'] == arch and gate['plan_sha256'] == PLAN
            and gate['passed'].keys().isdisjoint(gate['refused'])
            and gate['passed'].keys() | gate['refused'].keys() == cases.keys(), 'incomplete gate set')
    for case, receipts in gate['passed'].items():
        require(receipts.keys() == {row['id'] for row in cases[case]}, 'wrong gate keys')
        for row in cases[case]:
            validate_gate(frame, row, receipts[row['id']])
    return gate


def request(stage, arch, gate):
    require(stage in ('probe', 'panel') and arch in ARCH.values(), 'wrong request')
    require(gate['arch'] == arch and gate['stage'] == stage + '-gate' and gate['plan_sha256'] == PLAN,
            'wrong gate scope')
    primary = arch == 'gfx942'
    result = dict(stage=stage, arch=arch, plan_sha256=PLAN, gate_sha256=sha(encode(gate)),
                  cases=sorted(gate['passed']), forecast_sha256=ARMS if primary else PRIOR, bounds_sha256=BOUNDS,
                  study='item2-descriptive-busy-and-event' if primary else 'item1-descriptive-service-or-clock')
    if not primary and stage == 'panel':
        constants = read(OUT / 'constants.json')
        frozen = read(OUT / 'panel-freeze.json')
        require(constants['stop'] == [] and constants['service'] is not None
                and frozen['constants_sha256'] == sha(encode(constants)) and frozen['gate_sha256'] == result['gate_sha256']
                and sorted(frozen['forecasts']) == result['cases'], 'no eligible local freeze')
        result.update(forecast_sha256=sha(encode(frozen)), constants_pin=frozen['constants_pin'])
    return result


def selection(frame, stage, arch):
    role = stage.split('-')[0]
    cases = batches(frame, role, arch)
    captures = None
    if stage not in GATES:
        gate = gate_set(frame, role, arch)
        require(encode(read(path(stage, arch, 'request'))) == encode(request(stage, arch, gate)), 'wrong timed scope')
        captures = gate['passed']
    for case, rows in cases.items():
        if captures is not None and case not in captures:
            continue
        roles(rows)
        gates = captures[case] if captures is not None else None
        args = [value for row in rows for value in arguments(frame, row, gates[row['id']] if gates else None)]
        require(len(args) == 23 * len(rows), 'wrong launch length')
        yield case, rows, args, gates


def approvals(stage, arch, pin, decision, constants=None):
    role = stage.split('-')[0]
    chain = [(role, REGISTRATION)]
    if stage == 'panel' and arch == 'gfx1201':
        chain.append(('constants', constants))
        chain.append(('freeze', pin))
    elif stage not in GATES:
        chain.append(('acquisition', pin))
    lines = decision.splitlines()
    result = []
    for key, commit in chain:
        require(lines.count(f'APPROVED {key} {commit}') == 1, 'missing or ambiguous approval: ' + key)
        grant = approval(decision, key, commit)
        require(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', grant['issued_utc']), 'not strict UTC')
        result.append(grant)
    return result


def validate_permit(permit, stage, arch, *, archive=False):
    pin = permit['code_pin']
    require(re.fullmatch(r'[0-9a-f]{40}', pin) and stage in STAGES and arch in ARCH.values(), 'bad permit key')
    grants = permit['approvals']
    lines = ''.join(f"APPROVED {item['step']} {item['pin']}\nissued {item['issued_utc']}\n" for item in grants)
    constants = read(path(stage, arch, 'request')).get('constants_pin') if stage not in GATES else None
    require(encode(grants) == encode(approvals(stage, arch, pin, lines, constants)), 'approval digest or scope drift')
    dates = [approval_time(item['issued_utc']) for item in grants]
    require(dates == sorted(dates) and dates[-1] < timestamp(permit['created_utc']), 'grant ordering')
    sources = permit['sources'] if archive else {name: sha((ROOT / name).read_bytes()) for name in SOURCES}
    require(set(sources) == set(SOURCES) and all(re.fullmatch('[0-9a-f]{64}', value) for value in sources.values()),
            'incomplete source identity')
    expected = dict(schema='underfill/permit/1', stage=stage, arch=arch, code_pin=pin, approvals=grants,
                    created_utc=permit['created_utc'], sources=sources, inputs=inputs(stage, arch))
    require(encode(permit) == encode(expected), 'permit or source drift')


def bound(permit, case, args):
    arch = permit['arch']
    runtime = read(OUT / 'runtime.json')
    require(runtime['plan_sha256'] == PLAN, 'wrong runtime')
    return dict(permit_sha256=sha(encode(permit)), created_utc=permit['created_utc'], stage=permit['stage'],
                id=case, lane='local' if arch == 'gfx1201' else 'bare', args=args, plan_sha256=PLAN,
                code_pin=permit['code_pin'], sources_sha256=sha(encode(permit['sources'])),
                inputs_sha256=sha(encode(permit['inputs'])), image_sha256=runtime['executables'][arch])

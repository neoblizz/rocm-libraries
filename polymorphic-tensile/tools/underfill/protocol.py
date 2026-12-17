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
        files.extend([path(stage + '-gate', arch, 'summary'), path(stage, arch, 'request')])
        if stage == 'panel':
            files.extend([OUT / 'constants.json', OUT / 'panel-freeze.json'])
    result = {file.relative_to(ROOT).as_posix(): sha(file.read_bytes()) for file in files}
    require(result['graph/underfill/plan.json'] == PLAN and result['graph/underfill/roofs.json'] == ROOFS
            and result[prior.relative_to(ROOT).as_posix()] == PRIOR, 'wrong design or prior')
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


def selection(frame, stage, arch):
    role = stage.split('-')[0]
    cases = batches(frame, role, arch)
    captures = None
    if stage not in GATES:
        gate = gate_set(frame, role, arch)
        request = read(path(stage, arch, 'request'))
        require(request['stage'] == stage and request['arch'] == arch and request['plan_sha256'] == PLAN
                and request['gate_sha256'] == sha(encode(gate)) and request['cases'] == list(gate['passed'])
                and request['forecast_sha256'] == (PRIOR if stage == 'probe' else
                                                   sha((OUT / 'panel-freeze.json').read_bytes())), 'wrong timed scope')
        captures = gate['passed']
    for case, rows in cases.items():
        if captures is not None and case not in captures:
            continue
        roles(rows)
        gates = captures[case] if captures is not None else None
        args = [value for row in rows for value in arguments(frame, row, gates[row['id']] if gates else None)]
        require(len(args) == 23 * len(rows), 'wrong launch length')
        yield case, rows, args, gates


def approvals(stage, pin, decision, constants=None):
    role = stage.split('-')[0]
    chain = [(role, REGISTRATION)]
    if stage == 'panel':
        chain.append(('constants', constants))
    if stage not in GATES:
        chain.append(('acquisition' if stage == 'probe' else 'freeze', pin))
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
    constants = read(path(stage, arch, 'request'))['constants_pin'] if stage == 'panel' else None
    require(encode(grants) == encode(approvals(stage, pin, lines, constants)), 'approval digest or scope drift')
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

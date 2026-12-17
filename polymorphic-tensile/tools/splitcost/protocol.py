"""Usage: shared by splitcost.prepare, splitcost.collect and splitcost.audit."""

from pathlib import Path
import re

from graph_origami.evidence import ROOT, encode, require, sha
from splitcost.trace import arguments
from splitx.protocol import ARCH, WARNING, approval_time, canonical, read, timestamp


DATA = Path.home() / 'pt-data/codex-splitcost'
OUT = ROOT / 'graph/splitcost'
PLAN = 'eaabfc7b3b0391545655e51c6650c40085b0b80efafeebaa72ca4f9b9253e37a'
DESIGN = 'd6719b7c22e9f6301c204bff254338840666afd1'
STAGES = ('probe-gate', 'test-gate', 'probe', 'test')
TERMINAL = {'probe-gate': 'probe', 'test-gate': 'panel', 'probe': 'acquisition', 'test': 'freeze'}
SOURCES = ('tools/graph_origami/evidence.py', 'tools/splitx/protocol.py', 'tools/splitx/collect.py',
           'tools/splitx/clock.py', 'tools/splitx/trace.py', 'tools/splitx/probe.cpp', 'tools/splitcost/build.sh',
           'tools/splitcost/probe.patch', 'tools/splitcost/trace.py', 'tools/splitcost/protocol.py',
           'tools/splitcost/collect.py', 'orchestration/gpu-lock.sh', 'bench/gfx1201/gpu_busy_check.sh')


def plan():
    raw = (OUT / 'plan.json').read_bytes()
    require(sha(raw) == PLAN, 'not the C2 plan')
    return canonical(raw)


def sources():
    return {name: sha((ROOT / name).read_bytes()) for name in SOURCES}


def inputs(stage):
    require(stage in STAGES, 'wrong acquisition step')
    files = [OUT / 'runtime.json', OUT / 'screen.json']
    if not stage.endswith('-gate'):
        files.extend([OUT / f'{stage}-gate.json', OUT / f'{stage}-freeze.json'])
    return {path.name: sha(path.read_bytes()) for path in files}


def approval(steering, name, pin):
    require(re.fullmatch(r'[a-z0-9-]+', name) and re.fullmatch('[a-f0-9]{40}', pin), 'approval key')
    key = f'APPROVED {name} {pin}'
    matches = list(re.finditer(rf'^{key}(?:[ \t][^\n]*)?\nissued (\S+)[^\n]*$', steering, re.M))
    require(len(matches) == 1, 'need one dated approval: ' + key)
    issued = matches[0][1]
    approval_time(issued)
    return dict(step=name, pin=pin, issued_utc=issued, approval_sha256=sha(key.encode()),
                lines_sha256=sha(matches[0][0].encode()))


def permit_path(stage, arch):
    require(stage in STAGES and arch in ARCH.values(), 'unregistered authorization')
    return OUT / f'{stage}-{arch}-permit.json'


def validate_permit(permit, stage, arch):
    require(set(permit) == {'schema', 'stage', 'arch', 'design', 'plan_sha256', 'sources', 'inputs', 'code_pin',
                            'approvals', 'created_utc'} and permit['stage'] == stage and permit['design'] == DESIGN
            and permit['schema'] == 'splitcost/permit/1' and permit['plan_sha256'] == PLAN and permit['arch'] == arch
            and permit['inputs'] == inputs(stage) and permit['sources'] == sources()
            and re.fullmatch('[a-f0-9]{40}', permit['code_pin']), 'permit or artifacts changed')
    created = timestamp(permit['created_utc'])
    require(permit['approvals'] and len({item['step'] for item in permit['approvals']}) == len(permit['approvals']),
            'missing or duplicate approvals')
    for item in permit['approvals']:
        key = f"APPROVED {item['step']} {item['pin']}"
        require(set(item) == {'step', 'pin', 'issued_utc', 'approval_sha256', 'lines_sha256'}
                and re.fullmatch('APPROVED [a-z0-9-]+ [a-f0-9]{40}', key)
                and re.fullmatch('[a-f0-9]{64}', item['lines_sha256'])
                and sha(key.encode()) == item['approval_sha256'] and approval_time(item['issued_utc']) < created,
                'invalid approval')
    steps = {item['step']: item['pin'] for item in permit['approvals']}
    if stage.endswith('-gate'):
        require(steps.get(TERMINAL[stage]) == DESIGN, 'gate not approved for this design')
    else:
        require(steps.get(TERMINAL[stage]) == permit['code_pin'], 'timing approval must bind the freeze')
        require(steps.get(TERMINAL[stage + '-gate']) == DESIGN, 'missing design approval')
        if stage == 'test':
            require('constants' in steps and steps['constants'] == read(OUT / 'test-freeze.json')['constants_pin'],
                    'missing constants approval')


def selection(frame, stage, lane):
    require(lane in ARCH and stage in STAGES, 'invalid step')
    role = stage.split('-')[0]
    gate = freeze = None
    if stage == role:
        gate = read(OUT / (role + '-gate.json'))
        freeze = read(OUT / (role + '-freeze.json'))
        require(freeze['role'] == gate['role'] == role and freeze['gate_sha256'] == sha(encode(gate))
                and freeze['plan_sha256'] == gate['plan_sha256'] == PLAN, 'gate/forecast identity')
    for row in frame['rows']:
        if row['lane'] != lane or row['role'] != role:
            continue
        captures = None
        if gate is not None:
            if row['id'] not in freeze['forecasts']:
                require(row['id'] in freeze['refused'], 'unexplained absence')
                continue
            capture = gate['passed'][row['id']]
            require(freeze['forecasts'][row['id']]['capture_sha256'] == sha(encode(capture)), 'unregistered capture')
            captures = capture['packets']
        yield row, arguments(frame, row, captures)


def bound(permit, frame, row, args):
    arch = row['arch']
    runtime = read(OUT / 'runtime.json')
    require(runtime['plan_sha256'] == PLAN and ARCH[row['lane']] == arch == permit['arch'], 'lane/build mismatch')
    return dict(permit_sha256=sha(encode(permit)), created_utc=permit['created_utc'], stage=permit['stage'],
                id=row['id'], lane=row['lane'], args=args, plan_sha256=PLAN, code_pin=permit['code_pin'],
                inputs=permit['inputs'], sources_sha256=sha(encode(permit['sources'])),
                image_sha256=runtime['executables'][arch], libraries_sha256=sha(encode(runtime['libraries'][arch])),
                objects_sha256=sha(encode(frame['panels'][arch]['images'])))


def clocks(entry, previous=None, until=float('inf')):
    head, end = entry['begin'], entry['end']
    bounds = end['clock_brackets']
    require(isinstance(bounds, list) and len(bounds) == 2, 'missing brackets')
    lower = timestamp(head['created_utc'])
    if previous:
        lower = max(lower, timestamp(previous['workstation_end']))
    samples = []
    for sample in bounds:
        require(set(sample) == {'workstation_start', 'device_node', 'workstation_end'}, 'bracket fields')
        left, clock, right = [timestamp(sample[key]) for key in ('workstation_start', 'device_node', 'workstation_end')]
        require(lower < left <= right < until and right - left < 15, 'unordered workstation bounds')
        if head['lane'] == 'local':
            require(left == clock == right, 'local bounds differ')
        samples.append(clock)
        lower = right
    require((not previous or timestamp(previous['device_node']) < samples[0])
            and samples[0] <= timestamp(head['started_utc']) < timestamp(end['ended_utc']) <= samples[1],
            'unordered compute bounds')
    return bounds[-1]


def idle_sample(lane, sample):
    if lane == 'local':
        require(set(sample) == {'check', 'smi_rc', 'fallback'} and sample['check'] == 'smi+dxg+workloads'
                and isinstance(sample['fallback'], bool) and isinstance(sample['smi_rc'], int)
                and not isinstance(sample['smi_rc'], bool) and (sample['smi_rc'] == 0 or sample['fallback']),
                'bad local preflight')
    else:
        require(set(sample) == {'check', 'sclk', 'mclk', 'model'} and sample['check'] == 'smi+kfd'
                and sample['model'] in ('0x74a9', '0x74a1') and all(re.fullmatch('[0-9]+Mhz', sample[key])
                for key in ('sclk', 'mclk')), 'bad MI300X preflight')


def validate_pair(entry, expected, ordinal, previous=None, until=float('inf')):
    require(set(entry) == {'begin', 'end', 'stderr'}, 'attempt fields')
    head, end, error = entry['begin'], entry['end'], entry['stderr']
    require(encode(head) == encode(expected | dict(attempt=ordinal, started_utc=head['started_utc'])),
            'attempt number, stage or identity')
    require(set(end) == {'state', 'launched_utc', 'ended_utc', 'begin_sha256', 'rc', 'before', 'after',
                        'stdout', 'stdout_sha256', 'stderr_sha256', 'clock_brackets'}
            and end['begin_sha256'] == sha(encode(head)), 'end fields or pairing')
    last = clocks(entry, previous, until)
    lines = end['stdout']
    require(isinstance(lines, list) and all(isinstance(line, str) and '\r' not in line and '\n' not in line
                                          for line in lines) and isinstance(error, str), 'malformed transcript')
    require(sha(''.join(line + '\n' for line in lines).encode('ascii')) == end['stdout_sha256']
            and sha(error.encode('ascii')) == end['stderr_sha256'], 'wrong output digests')
    if end['state'] == 'busy':
        require(not lines and not error and all(end[key] is None for key in ('rc', 'launched_utc', 'before', 'after')),
                'not a prelaunch busy')
        return last
    require(timestamp(head['started_utc']) < timestamp(end['launched_utc']) < timestamp(end['ended_utc']),
            'unbracketed launch')
    idle_sample(head['lane'], end['before'])
    require(isinstance(end['rc'], int) and not isinstance(end['rc'], bool), 'invalid exit')
    if end['state'] == 'interfered':
        require(end['after'] is None, 'interference with completed postflight')
        return last
    idle_sample(head['lane'], end['after'])
    warning = head['lane'] == 'local' and error == WARNING
    expected = 'rejected' if end['rc'] or (error and not warning) else 'warning' if warning else 'complete'
    require(end['state'] == expected, 'inconsistent error/exit')
    return last

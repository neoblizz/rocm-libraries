"""Usage: shared by splitcost.prepare, splitcost.collect and splitcost.audit."""

from pathlib import Path
import re

from graph_origami.evidence import ROOT, encode, require, sha
from splitcost.trace import arguments
from splitcost.validate import forecast_set
from splitx.protocol import ARCH, WARNING, approval_time, canonical, read, timestamp


DATA = Path.home() / 'pt-data/codex-splitcost'
OUT = ROOT / 'graph/splitcost'
PLAN = 'eaabfc7b3b0391545655e51c6650c40085b0b80efafeebaa72ca4f9b9253e37a'
DESIGN = 'd6719b7c22e9f6301c204bff254338840666afd1'
ORIGINAL = ('probe-gate', 'test-gate')
ORIGINAL_DRIVER = 'ca23f0d1bdbd136e910230214b37ca37dcdf5692'
ORIGINAL_SOURCES = 'b539c9bbf4177e8782a25506c6015ce8ee944e8c1dc042fc8e4401b869e06c15'
ARCHIVED = (*ORIGINAL, 's1-gate', 'moved-gate', 'probe')
PROBE_SOURCES = '0da78ea054eee6d32afe857a740345e51009da574d64bbca068ef0b2592df1ec'
TIMING_PINS = {'gfx1201': '0da9213644b1d0dc4ad06d936e0edbddf0c687e2',
               'gfx942': 'bb6f1d2afab128dac2ee72571dec445a5f881496'}
SUPPLEMENT = 'f15c794dc0a9bd2e99f49aeb1aaf4ae40eacfd1e'
EXTRA = '0e1343c5e7be3e61fd487e9f4416cb24752939a2f3c12a6ed3cdc367b774aff8'
MOVE = '1a8212192b897698ec058ce5e506e5bd913462095ae4d7282c3edf8abdd2fb4e'
FIT = 'b04e7717bee83b9e641a08ae41ea64ae15e22614'
RATES = '820e374f7307418b2faf398c4ec3ef4c2ee22b25e90acf4fa4df98ecd1b5612f'
STAGES = (*ORIGINAL, 's1-gate', 'moved-gate', 'probe', 'test')
TERMINAL = {'probe-gate': 'probe', 'test-gate': 'panel', 'moved-gate': 'panel', 's1-gate': 'supplement',
            'probe': 'acquisition', 'test': 'freeze'}
SOURCES = ('tools/graph_origami/evidence.py', 'tools/splitx/protocol.py', 'tools/splitx/collect.py',
           'tools/splitx/clock.py', 'tools/splitx/trace.py', 'tools/splitx/probe.cpp', 'tools/splitcost/build.sh',
           'tools/splitcost/probe.patch', 'tools/splitcost/trace.py', 'tools/splitcost/protocol.py',
           'tools/splitcost/collect.py', 'tools/splitcost/validate.py', 'orchestration/gpu-lock.sh',
           'bench/gfx1201/gpu_busy_check.sh')


def plan():
    raw = (OUT / 'plan.json').read_bytes()
    require(sha(raw) == PLAN, 'not the C2 plan')
    return canonical(raw)


def stage_frame(stage):
    frame = plan()
    if stage in ('s1-gate', 'probe'):
        raw = (OUT / 'supplement.json').read_bytes()
        require(sha(raw) == EXTRA, 'wrong S1 registration')
        rows = canonical(raw)['rows']
        frame['rows'] = rows if stage == 's1-gate' else frame['rows'] + rows
    if stage in ('test-gate', 'moved-gate', 'test'):
        raw = (OUT / 'placement.json').read_bytes()
        require(sha(raw) == MOVE, 'wrong T6 amendment')
        decision = canonical(raw)
        stop = read(OUT / 'scheduled-stop.json')
        require(sha(encode(stop)) == decision['stop_sha256'] and not stop['attempt_files'] and not stop['device_dispatches'],
                'not an unstarted scheduled set')
        untouched, moved, expected, active = [], [], [], []
        for row in frame['rows']:
            if row['role'] != 'test':
                continue
            final = row | dict(lane=decision['timed_lanes'][row['arch']])
            active.append(final)
            if row['lane'] == 'scheduled':
                expected.append(dict(id=row['id'], original_sha256=sha(encode(row)), lane='bare',
                                     amended_sha256=sha(encode(final))))
                moved.append(final)
            else:
                require(final == row, 'moved a previously attempted gate')
                untouched.append(row)
        require(expected == decision['remainder'] and sorted(row['id'] for row in untouched) == decision['original_gate_ids']
                and len(moved) == 40 and len(untouched) == 111, 'wrong pre-begin remainder')
        frame['rows'] = {'test': active, 'test-gate': untouched, 'moved-gate': moved}[stage]
    return frame


def gates(role):
    first = read(OUT / (role + '-gate.json'))
    extra_stage = 's1-gate' if role == 'probe' else 'moved-gate'
    extra = read(OUT / (extra_stage + '.json'))
    require(first['plan_sha256'] == extra['plan_sha256'] == PLAN and role == first['role'] == extra['role']
            and first['stage'] == role + '-gate' and extra['stage'] == extra_stage, 'wrong gate receipts')
    result = dict(role=role, plan_sha256=PLAN, supplement_sha256=EXTRA,
                  archives={item['stage']: sha(encode(item)) for item in (first, extra)})
    for key in ('passed', 'refused'):
        require(first[key].keys().isdisjoint(extra[key]), 'duplicate admission')
        result[key] = first[key] | extra[key]
    expected = {row['id'] for row in stage_frame(role)['rows'] if row['role'] == role}
    require(result['passed'].keys().isdisjoint(result['refused']) and
            result['passed'].keys() | result['refused'].keys() == expected, 'incomplete union')
    return result


def sources():
    return {name: sha((ROOT / name).read_bytes()) for name in SOURCES}


def inputs(stage, arch):
    require(stage in STAGES, 'wrong acquisition step')
    files = [OUT / 'runtime.json', OUT / 'screen.json']
    if stage not in ORIGINAL:
        files.append(OUT / 'supplement.json')
    if stage in ('moved-gate', 'test'):
        files.extend([OUT / 'placement.json', OUT / 'scheduled-stop.json'])
    if not stage.endswith('-gate'):
        files.extend([OUT / f'{stage}-gate.json', OUT / f'{stage}-freeze.json', OUT / f'{stage}-{arch}-request.json'])
        if stage == 'probe':
            files.append(OUT / 's1-gate.json')
        else:
            files.extend([OUT / 'moved-gate.json', OUT / 'constants.json'])
    return {path.name: sha(path.read_bytes()) for path in files}


def approval(steering, name, pin):
    require(re.fullmatch(r'[a-z0-9-]+', name) and re.fullmatch('[a-f0-9]{40}', pin), 'approval key')
    key = f'APPROVED {name} {pin}'
    matches = list(re.finditer(rf'^{key}\nissued (\S+)$', steering, re.M))
    require(len(matches) == 1, 'need one dated approval: ' + key)
    issued = matches[0][1]
    approval_time(issued)
    return dict(step=name, pin=pin, issued_utc=issued, approval_sha256=sha(key.encode()),
                lines_sha256=sha(matches[0][0].encode()))


def permit_path(stage, arch):
    require(stage in STAGES and arch in ARCH.values(), 'unregistered authorization')
    return OUT / f'{stage}-{arch}-permit.json'


def validate_permit(permit, stage, arch):
    if stage in ORIGINAL:
        require(permit['code_pin'] == ORIGINAL_DRIVER and sha(encode(permit['sources'])) == ORIGINAL_SOURCES,
                'original C2 collector drift')
    elif stage == 'moved-gate':
        require(permit['code_pin'] == 'cb8283f643886a8cd21cc0585a3e4cfcd0320ed9' and
                sha(encode(permit['sources'])) == 'cd196b8d6e978ce379d4424ead07d0dde9da6c1077518f5a66a033658973cf11',
                'wrong T6 amendment collector')
    elif stage in ARCHIVED:
        pin = 'a12f5b10ab5d9c6e32f021c6658cd6464b626aff' if stage == 's1-gate' else TIMING_PINS[arch]
        require(permit['code_pin'] == pin and sha(encode(permit['sources'])) == PROBE_SOURCES, 'C6 collector drift')
    else:
        require(permit['sources'] == sources(), 'acquisition source drift')
    require(set(permit) == {'schema', 'stage', 'arch', 'design', 'plan_sha256', 'sources', 'inputs', 'code_pin',
                            'approvals', 'created_utc'} and permit['stage'] == stage and permit['design'] == DESIGN
            and permit['schema'] == 'splitcost/permit/1' and permit['plan_sha256'] == PLAN and permit['arch'] == arch
            and permit['inputs'] == inputs(stage, arch)
            and re.fullmatch('[a-f0-9]{40}', permit['code_pin']), 'permit or artifacts changed')
    created = timestamp(permit['created_utc'])
    require(permit['approvals'] and len({item['step'] for item in permit['approvals']}) == len(permit['approvals']),
            'missing or duplicate approvals')
    for item in permit['approvals']:
        key = f"APPROVED {item['step']} {item['pin']}"
        require(set(item) == {'step', 'pin', 'issued_utc', 'approval_sha256', 'lines_sha256'}
                and re.fullmatch('APPROVED [a-z0-9-]+ [a-f0-9]{40}', key)
                and sha(f"{key}\nissued {item['issued_utc']}".encode()) == item['lines_sha256']
                and sha(key.encode()) == item['approval_sha256'] and approval_time(item['issued_utc']) < created,
                'invalid approval')
    steps = {item['step']: item['pin'] for item in permit['approvals']}
    if stage in ORIGINAL or stage == 'moved-gate':
        require(steps.get(TERMINAL[stage]) == DESIGN, 'gate not approved for this design')
        if stage == 'moved-gate':
            require(arch == 'gfx942' and permit['inputs']['placement.json'] == MOVE, 'not the approved T6 scope')
    elif stage == 's1-gate':
        require(steps.get('supplement') == SUPPLEMENT, 'S1 gate not approved')
    else:
        request = read(OUT / f'{stage}-{arch}-request.json')
        freeze = read(OUT / f'{stage}-freeze.json')
        forecast_set(stage_frame(stage), stage, gates(stage), freeze)
        require(freeze['design'] == DESIGN and freeze['plan_sha256'] == PLAN and freeze['supplement'] == SUPPLEMENT
                and freeze['supplement_sha256'] == EXTRA and sha(encode(freeze)) == request['freeze_sha256'],
                'wrong design or scope')
        require(request == dict(stage=stage, arch=arch, plan_sha256=PLAN, supplement_sha256=EXTRA,
                                freeze_sha256=permit['inputs'][f'{stage}-freeze.json']), 'not requested in this scope')
        require(steps.get(TERMINAL[stage]) == permit['code_pin'], 'timing approval must bind the freeze')
        require(steps.get(TERMINAL[stage + '-gate']) == DESIGN, 'missing design approval')
        require(steps.get('supplement') == SUPPLEMENT, 'S1 design approval missing')
        if stage == 'test':
            require(steps.get('constants') == FIT == freeze['constants_pin']
                    and permit['inputs']['constants.json'] == RATES == freeze['constants_sha256']
                    and permit['inputs']['placement.json'] == MOVE == freeze['placement_sha256'],
                    'missing constants approval')


def selection(frame, stage, lane):
    require(lane in ARCH and stage in STAGES, 'invalid step')
    role = {'s1-gate': 'probe', 'moved-gate': 'test'}.get(stage, stage.split('-')[0])
    gate = freeze = None
    if stage == role:
        gate = gates(role)
        freeze = read(OUT / (role + '-freeze.json'))
        forecast_set(frame, role, gate, freeze)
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
                and sample['model'] in ('0x74a9', '0x74a1') and all(re.fullmatch('[1-9][0-9]*Mhz', sample[key])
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
    require(end['before'].get('model') == end['after'].get('model'), 'model changed within attempt')
    warning = head['lane'] == 'local' and error == WARNING
    expected = 'rejected' if end['rc'] or (error and not warning) else 'warning' if warning else 'complete'
    require(end['state'] == expected, 'inconsistent error/exit')
    return last

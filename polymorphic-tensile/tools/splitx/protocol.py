"""Usage: shared contract for splitx.prepare, splitx.collect and splitx.audit."""

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import re

from graph_origami.evidence import ROOT, encode, parse, require, sha


PANEL = '5ecb01fd1f70909cb81dbd74ced6631c74df19a6'
FIRST = '2e5294b14f53838212f6df6cdb2334a0ccee27e2'
AMENDMENT = '1d8c067bffab8e82bdadf1a42483eff0c6009cdd'
INITIAL = '3eeaf2c81b94660127b4e5ae55538d4668a469b26ed1847b3d3f2c030b32b7a7'
WARNING = 'Warning: Resource leak detected by SharedSignalPool, 2 Signals leaked.\n'
PLAN = 'b730e78f39c8106989d5b6ef851de0c91112c3e27fb806167236802d41bc5af2'
OUT = ROOT / 'graph/splitx'
DATA = Path.home() / 'pt-data/codex-splitx'
ARCH = {'local': 'gfx1201', 'bare': 'gfx942', 'scheduled': 'gfx942'}
SOURCE = ('tools/splitx/probe.cpp', 'tools/splitx/protocol.py', 'tools/splitx/collect.py',
          'tools/graph_origami/evidence.py', 'orchestration/gpu-lock.sh', 'bench/gfx1201/gpu_busy_check.sh')
ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def timestamp(value):
    require(isinstance(value, str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}\+00:00', value,
                                                   re.ASCII), 'UTC timestamp')
    return datetime.fromisoformat(value).timestamp()


def canonical(raw):
    value = parse(raw)
    require(encode(value) == raw, 'noncanonical bytes or types')
    return value


def read(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1, 'irregular file ' + path.name)
    return canonical(path.read_bytes())


def plan():
    raw = (OUT / 'plan.json').read_bytes()
    require(sha(raw) == PLAN, 'not the approved plan')
    return canonical(raw)


def source():
    return {name: sha((ROOT / name).read_bytes()) for name in SOURCE}


def uid_number(uid):
    require(re.fullmatch('0u[1-9A-Za-z][0-9A-Za-z]{0,10}', uid), 'base62 UID')
    number = 0
    for digit in uid[2:]:
        number = number * 62 + ALPHABET.index(digit)
    require(0 < number < 2**64, 'UID range')
    return number


def placement(frame):
    counts = Counter()
    known = {}
    for row in frame['rows']:
        if row['arch'] == 'gfx1201':
            known[row['uid']] = 'local'
        elif row['uid'] not in known:
            family = row['stratum']
            known[row['uid']] = ('bare', 'scheduled')[counts[family] % 2]
            counts[family] += 1
    return {row['id']: known[row['uid']] for row in frame['rows']}


def allocation(row):
    cell = row['cell']
    return 4 * row['parts'] * row['tiles'] * cell['MT0'] * cell['MT1']


def remaining(frame):
    raw = (OUT / 'initial.json').read_bytes()
    require(sha(raw) == INITIAL, 'prior attempt log changed')
    prior = {entry['begin']['id']: entry['end'] for entry in canonical(raw)['attempts']}
    allowed = set()
    for row in frame['rows']:
        key = row['id']
        if key not in prior:
            require(row['arch'] == 'gfx1201', 'missing prior remote case')
            allowed.add(key)
        else:
            result = prior[key]
            if result['stdout'][-1] != 'REJECT workspace':
                continue
            require(result['stdout'][-2] == f'SPACE 1 {allocation(row)}' and result['rc'] == 1
                    and result['state'] == 'rejected' and not any(
                        line.startswith(('KERNEL', 'PACK', 'GATE', 'SLOT')) for line in result['stdout']),
                    'not a host-only workspace stop')
            allowed.add(key)
        require(row['workspace'] <= allocation(row) <= frame['limit'], 'over workspace cap')
    require(len(allowed) == 42, 'unexpected amendment frame')
    return allowed


def command(frame, row, captures=None, *, initial=False):
    cell, arch = row['cell'], row['arch']
    panel = frame['panels'][arch]
    pin = panel['kernels'][row['uid']]
    recipe = pin['recipe']
    require(recipe['index'] == row['index'] and recipe['uid'] == row['uid'] and recipe['arch'] == arch
            and recipe['symbol_sha256'] == row['symbol'], 'not the compiled recipe')
    size = recipe['size']
    group = size['workGroupMappingXCCGroup']
    if group == -1:
        group = 32 if arch == 'gfx1201' else 304
    word = (group << 22) | (size['workGroupMappingXCC'] << 16) | size['workGroupMapping']
    post = panel['post'].replace('PostGSU2_', f"PostGSU{row['parts']}_")
    if captures is not None:
        require(len(captures) == 3 and all(re.fullmatch('[a-f0-9]{64}', value) for value in captures),
                'missing normalized packets')
    return list(map(str, ['measure' if captures else 'gate', arch, cell['M'], cell['N'], cell['K'],
                          row['index'], uid_number(row['uid']), row['symbol'], post, row['parts'], row['tiles'],
                          pin['threads'], pin['abi']['packed'], word, *(captures or ['-', '-', '-']),
                          *([] if initial else [allocation(row)])]))


def approval_time(value):
    require(isinstance(value, str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)',
                                                  value, re.ASCII), 'approval UTC')
    return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()


def check_authorization(stamp, pin):
    require(isinstance(stamp, dict) and set(stamp) == {'issued_utc', 'created_utc', 'clock', 'approval_sha256', 'lines_sha256'}
            and re.fullmatch('[0-9a-f]{64}', stamp['lines_sha256'])
            and stamp['clock'] == 'workstation' and stamp['approval_sha256'] == sha(f'APPROVED freeze {pin}'.encode())
            and approval_time(stamp['issued_utc']) < timestamp(stamp['created_utc']), 'missing or invalid approval')


def envelope(stage, build, pin, freeze=None, capture=None, authorization=None):
    require(stage in ('gate', 'measure') and (stage == 'gate') == (freeze is None and capture is None)
            and (stage == 'gate' or (freeze and capture)), 'stage evidence')
    require(re.fullmatch('[a-f0-9]{40}', pin), 'published stage pin')
    approvals = {'panel': PANEL}
    if pin != FIRST:
        approvals['workspace'] = AMENDMENT
    if stage == 'measure':
        approvals['freeze'] = pin
        check_authorization(authorization, pin)
        require(freeze['gate_sha256'] == sha(encode(capture)) and freeze['plan_sha256'] == PLAN
                and freeze['forecasts'].keys() == capture['passed'].keys()
                and freeze['devices_sha256'] == sha(encode(build)), 'unbound timing frame')
    else:
        require(authorization is None, 'unexpected timing approval')
    return dict(stage=stage, panel=PANEL, plan_sha256=PLAN, code_pin=pin, build_sha256=sha(encode(build)),
                approved=approvals,
                freeze_sha256=sha(encode(freeze)) if freeze else None,
                gate_sha256=sha(encode(capture)) if capture else None,
                **(dict(authorization=authorization) if authorization else {}))


def binding(permit, build, lane, row, args):
    arch = ARCH[lane]
    require(row['arch'] == arch, 'wrong device lane')
    return dict(permit=permit, lane=lane, id=row['id'], args=args, sources=build['sources'],
                image_sha256=build['executables'][arch], library_manifest_sha256=build['artifacts'][arch],
                **(dict(clock='workstation' if lane == 'local' else 'compute') if permit['stage'] == 'measure' else {}))


def validate_clock(brackets, head, ended, previous=0, until=float('inf')):
    require(isinstance(brackets, list) and len(brackets) == 2, 'need both clock brackets')
    lower = max(previous, timestamp(head['permit']['authorization']['created_utc']))
    samples = []
    for sample in brackets:
        require(set(sample) == {'workstation_start', 'device_node', 'workstation_end'}, 'clock fields')
        left, clock, right = [timestamp(sample[key]) for key in ('workstation_start', 'device_node', 'workstation_end')]
        require(lower < left <= right < until and right - left < 15, 'unbounded or unordered clock exchange')
        if head['lane'] == 'local':
            require(left == clock == right, 'local clock mismatch')
        lower = right
        samples.append(clock)
    require(timestamp(head['permit']['authorization']['created_utc']) < samples[0]
            <= timestamp(head['started_utc']) < ended <= samples[1], 'unbracketed acquisition')
    return lower


def validate_pair(entry, bound, number, previous=0):
    require(set(entry) == {'begin', 'end', 'stderr'}, 'attempt fields')
    head, end, error = entry['begin'], entry['end'], entry['stderr']
    started = timestamp(head['started_utc'])
    ended = timestamp(end['ended_utc'])
    require(previous < started < ended and encode(head) == encode(bound | dict(
        attempt=number, started_utc=head['started_utc'])), 'attempt ordinal, identity or UTC')
    fields = {'state', 'launched_utc', 'ended_utc', 'begin_sha256', 'rc', 'before', 'after',
              'stdout', 'stdout_sha256', 'stderr_sha256'}
    if head['permit']['stage'] == 'measure':
        fields.add('clock_brackets')
        validate_clock(end['clock_brackets'], head, ended)
    require(set(end) == fields and end['begin_sha256'] == sha(encode(head)),
            'attempt pairing')
    lines = end['stdout']
    require(isinstance(lines, list) and all(isinstance(line, str) and '\r' not in line and '\n' not in line
                                          for line in lines) and isinstance(error, str), 'transcript format')
    output = ''.join(line + '\n' for line in lines).encode('ascii')
    require(sha(output) == end['stdout_sha256'] and sha(error.encode('ascii')) == end['stderr_sha256'],
            'acquisition digest')
    if end['state'] == 'busy':
        require(not output and not error and all(end[key] is None for key in ('launched_utc', 'rc', 'before', 'after')),
                'busy must be prelaunch and empty')
    else:
        require(end['state'] in ('complete', 'warning', 'rejected', 'interfered', 'interrupted', 'preflight-failed'),
                'unknown state')
        if end['state'] == 'preflight-failed':
            require(not output and not error and all(end[key] is None for key in ('launched_utc', 'rc', 'before', 'after')),
                    'preflight failure must be prelaunch')
        else:
            require(started < timestamp(end['launched_utc']) < ended, 'launch timestamp')
            require(end['before'], 'missing idle check')
        if end['state'] in ('interrupted', 'interfered'):
            require(end['after'] is None, 'unexpected final idle sample')
        if end['state'] in ('complete', 'warning', 'rejected'):
            require(isinstance(end['rc'], int) and not isinstance(end['rc'], bool)
                    and end['before'] and end['after'], 'incomplete end record')
            warning = head['lane'] == 'local' and error == WARNING and head['permit']['code_pin'] != FIRST
            expected = 'rejected' if end['rc'] or (error and not warning) else 'warning' if warning else 'complete'
            require(end['state'] == expected, 'inconsistent exit and error classification')
    return ended

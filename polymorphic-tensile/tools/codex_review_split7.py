#!/usr/bin/env python3
"""Usage: tools/codex_review_split7.py [--probe-gate SHA] [--s1-gate SHA] [--test-gate SHA] [--moved-gate SHA]."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import re
from struct import pack

from codex_review_exposure7 import LOCAL, PRIMARY, blob, encode, git, inverse, parse, pin, require, sha, unique
from codex_review_plan7 import bound, service, steering
from codex_review_split6 import WARNING, WORKERS, commit_time, numeric, packets, stamp


DESIGN = 'd6719b7c22e9f6301c204bff254338840666afd1'
PERMIT = '16df4231cf0'
S1 = 'f15c794dc0a'
PLACEMENT = 'cb8283f6438'
T0 = '2026-12-17T12:16:03Z'
ROOT = 'graph/splitcost/'
LANES = {'local': LOCAL, 'bare': PRIMARY, 'scheduled': PRIMARY}


def revision(value):
    return pin(value, 'pt/codex-splitcost')


def document(rev, name):
    raw = blob(rev, ROOT + name + '.json')
    value = parse(raw)
    require(encode(value) == raw, 'not canonical ' + name)
    return value


def supplement():
    source = revision(S1)
    frame, amendment = document(DESIGN, 'plan'), document(source, 'supplement')
    graph = parse(blob(source, 'graph/edits/codex-splitcost-s1.json'))
    require(graph['evidence'] == {ROOT + 'plan.json': sha(encode(frame)), ROOT + 'supplement.json': sha(encode(amendment))}
            and len(amendment['rows']) == len(graph['rows']) == 12, 'changed or partial S1')
    inventory = document(revision(frame['inventory']), 'inventory')
    release = document(source, 'runtime')
    exposed = set(steering('d9871fcac46')['problem'])
    require(all(f'gfx1201|64|{width}|512|1' in exposed for width in (256, 384)), 'not an excluded grid')
    for name in ('local', 'probe', 'panel'):
        peer = parse(blob(pin('619fe78f46d', 'pt/codex-usotail'), 'graph/origami/usotail/' + name + '.json'))
        exposed.update(row['problem'] for row in peer['rows'])
    exposed.update(row[field] for row in frame['rows'] for field in ('source', 'problem'))
    for row, linked in zip(amendment['rows'], graph['rows'], strict=True):
        arch = row['arch']
        pool = inventory['panels'][arch]
        bound(row, pool['kernels'][row['uid']], inverse(arch, pool['images']))
        original = next(item for item in frame['rows'] if item['arch'] == arch and item['index'] == row['index'])
        require(row['role'] == original['role'] == 'probe' and row['source'] == original['source']
                and row['lane'] == original['lane'] and row['problem'] not in exposed
                and row['padded'] == row['workspace'] and row['level'] in (-1, 3), 'S1 reuse or collision')
        exposed.add(row['problem'])
        if row['level'] == 3:
            limit = (128 << 20) // (8 * row['cell']['MT0'] * row['cell']['MT1'])
            require(arch == PRIMARY and row['parts'] == 2 and row['tiles'] == limit, 'wrong large grid')
        else:
            require(row['parts'] == 6 - original['parts'] and row['tiles'] == (6 if row['index'] == 4115 else 4),
                    'wrong small grid')
        require(encode(linked) == encode({field: row.get(field) for field in linked}), 'S1 graph projection')
    result = {}
    for arch in (PRIMARY, LOCAL):
        rows = [row for row in frame['rows'] + amendment['rows'] if row['arch'] == arch]
        probes = [row for row in rows if row['role'] == 'probe']
        counts = Counter((row['body'], row['level'], row['cell']['K']) for row in probes)
        require(len(counts) == len(probes) == (20 if arch == PRIMARY else 16), 'incomplete S1')
        export = document(source, 'CANDIDATES-union-' + arch)
        fields = ('arch', 'uid', 'index', 'symbol', 'body', 'macro')
        expected = {tuple(row[key] for key in fields) + (row[shape],) for row in rows for shape in ('problem', 'source')}
        require(len(expected) == len(export) and expected == {tuple(row[key] for key in fields) + (row['problem'],)
                for row in export} and all(not row['declared_soft'] and row['build'] == release['libraries'][arch][
                    'library/libhipblaslt.so'] for row in export), 'union export')
        keep = {row['id'] for row in probes}
        outside = set()
        for offset in (-2, 0, 2):
            sizes = {row['id']: row['cell']['M'] * row['cell']['N'] * (4 * row['parts'] + offset) for row in rows}
            support = [sizes[key] for key in keep]
            outside.update(row['id'] for row in rows if not row['exact'] and not min(support) <= sizes[row['id']] <= max(support))
        result[arch] = dict(count=len(export), outside=len(outside), post=service(rows, True, keep),
                            main=service(rows, False, keep))
    return result


def authorization(stage, arch, publication, decisions, plan_sha):
    permit = document(publication, stage + '-' + arch + '-permit')
    code = revision(permit['code_pin'])
    git('merge-base', '--is-ancestor', code, publication)
    require(permit['stage'] == stage and permit['arch'] == arch and permit['design'] == DESIGN
            and permit['plan_sha256'] == plan_sha and permit['schema'] == 'splitcost/permit/1', 'permit identity')
    issued = 0
    for record, (step, target, date) in zip(permit['approvals'], decisions, strict=True):
        key = f'APPROVED {step} {target}'
        expected = dict(step=step, pin=target, issued_utc=date, approval_sha256=sha(key.encode()),
                        lines_sha256=sha((key + '\nissued ' + date).encode()))
        require(record == expected, 'missing or qualified approval')
        when = datetime.fromisoformat(date.replace('Z', '+00:00')).timestamp()
        git('merge-base', '--is-ancestor', revision(target), code)
        require(max(issued, commit_time(target)) <= when, 'approval order')
        issued = when
    require(max(issued, commit_time(code)) < stamp(permit['created_utc']) < commit_time(publication) + 1,
            'permit order')
    for field, directory in [('sources', ''), ('inputs', ROOT)]:
        require(permit[field], 'empty ' + field)
        for name, digest in permit[field].items():
            require(sha(blob(code, directory + name)) == digest == sha(blob(publication, directory + name)),
                    'source or artifact changed: ' + name)
    return permit


def images(panel, row):
    output = []
    for (arm, post), (symbol, groups, threads, words) in packets(panel, row).items():
        if not post and row['layout'] == 'NN':
            words[12] = row['cell']['M']
        digest = sha(pack(f'<{len(words)}I', *words))
        kernel = f'KERNEL {arm} {post} {symbol} {4 * len(words)} {groups} {threads}'
        payload = f'PACK {arm} {post} {digest} ' + ' '.join(map(str, words))
        output.append((digest, kernel, payload))
    return output


def arguments(panel, row, timed):
    kernel = panel['kernels'][row['uid']]
    height, width, batch, inner = row['anchor']
    cell = row['cell']
    post = panel['post'].replace('PostGSU2_', f"PostGSU{row['parts']}_")
    mapping = packets(panel, row)[0, 0][3][2]
    hashes = [item[0] for item in images(panel, row)] if timed else ['-'] * 3
    require(batch == 1 and row['layout'] in ('NN', 'TN') and kernel['abi']['text_sha256'] == row['body'], 'binding')
    return list(map(str, ['measure' if timed else 'gate', row['arch'], cell['M'], cell['N'], cell['K'], row['index'],
                          numeric(row['uid']), row['symbol'], post, row['parts'], row['tiles'], kernel['threads'],
                          kernel['abi']['packed'], mapping, *hashes, row['padded'], row['role'], row['layout'],
                          height, width, inner]))


def check_sample(sample, local):
    if local:
        require(set(sample) == {'check', 'fallback', 'smi_rc'} and sample['check'] == 'smi+dxg+workloads'
                and type(sample['smi_rc']) is int and type(sample['fallback']) is bool
                and (not sample['smi_rc'] or sample['fallback']), 'no local idle check')
    else:
        require(set(sample) == {'check', 'model', 'sclk', 'mclk'} and sample['check'] == 'smi+kfd'
                and sample['model'] in ('0x74a9', '0x74a1') and all(re.fullmatch('[1-9][0-9]*Mhz', sample[field])
                for field in ('mclk', 'sclk')), 'invalid remote sample')


def brackets(bounds, local, previous, start, finish, until):
    lower, device = previous
    require(len(bounds) == 2, 'missing clock bracket')
    for index, bound in enumerate(bounds):
        require(set(bound) == {'workstation_start', 'device_node', 'workstation_end'}, 'wrong clock fields')
        left, clock, right = (stamp(bound[field]) for field in ('workstation_start', 'device_node', 'workstation_end'))
        require(lower < left <= right < until and right - left < 15 and (not local or left == clock == right),
                'workstation order')
        require(device < clock and (finish <= clock if index else clock <= start) and start < finish, 'device order')
        lower, device = right, clock
    return lower, device


def envelope(item, previous, until, panel, row, permit, runtime, attempt):
    head, end, stderr = item['begin'], item['end'], item['stderr']
    arch = row['arch']
    timed = permit['stage'] == row['role']
    expected = dict(attempt=attempt, started_utc=head['started_utc'], permit_sha256=sha(encode(permit)),
                    created_utc=permit['created_utc'], stage=permit['stage'], id=row['id'], lane=row['lane'],
                    args=arguments(panel, row, timed), plan_sha256=permit['plan_sha256'], code_pin=permit['code_pin'],
                    inputs=permit['inputs'], sources_sha256=sha(encode(permit['sources'])),
                    image_sha256=runtime['executables'][arch], libraries_sha256=sha(encode(runtime['libraries'][arch])),
                    objects_sha256=sha(encode(panel['images'])))
    require(set(item) == {'begin', 'end', 'stderr'} and encode(expected) == encode(head), 'wrong driver invocation')
    require(set(end) == {'begin_sha256', 'state', 'rc', 'launched_utc', 'ended_utc', 'before', 'after', 'stdout',
                         'stderr_sha256', 'stdout_sha256', 'clock_brackets'}, 'end fields')
    lines = end['stdout']
    require(isinstance(lines, list) and all(line.isascii() and line.isprintable() for line in lines)
            and sha(''.join(line + '\n' for line in lines).encode()) == end['stdout_sha256']
            and sha(stderr.encode()) == end['stderr_sha256'] and sha(encode(head)) == end['begin_sha256'], 'hash')
    start, finish = stamp(head['started_utc']), stamp(end['ended_utc'])
    local = arch == LOCAL
    last = brackets(end['clock_brackets'], local, previous, start, finish, until)
    if end['state'] == 'busy':
        require(not lines and not stderr and all(end[field] is None for field in ('before', 'after', 'rc', 'launched_utc')),
                'retry after dispatch')
        return last
    require(start < stamp(end['launched_utc']) < finish and type(end['rc']) is int, 'not launched')
    check_sample(end['before'], local)
    if end['state'] == 'interfered':
        require(end['after'] is None, 'unexpected postflight')
        return last
    check_sample(end['after'], local)
    require(end['before'].get('model') == end['after'].get('model') and (not stderr or (local and stderr == WARNING)),
            'changed model or unexpected diagnostic')
    require(end['state'] == ('rejected' if end['rc'] else 'warning' if stderr else 'complete'), 'inconsistent state')
    return last


def product(rows, cols, depth, parts=1):
    """Hash dense BF16 D or the probe's g identical FP32 partial matrices, using the input's 7 by 5 period."""
    active = 1 << (depth.bit_length() - 1)
    require(parts == 1 or (depth == active and parts in (2, 4)), 'unexpected partial')
    width = 2 if parts == 1 else 4
    column = []
    for factor in range(1, 6):
        pattern = b''.join(pack('<f', index * factor * active / (512 * parts))[-width:] for index in range(1, 8))
        column.append((pattern * ((rows + 6) // 7))[:width * rows])
    digest = sha256()
    for _ in range(parts):
        for index in range(cols):
            digest.update(column[index % 5])
    return digest.hexdigest()


def prefix(panel, row, end):
    arch = row['arch']
    lines = iter(end['stdout'])
    device = re.fullmatch(rf'DEVICE {arch} {WORKERS[arch]}' + r' ([1-9][0-9]*)' * 3, next(lines))
    require(device, 'invalid device')
    runtime, driver, clock = map(int, device.groups())
    args = arguments(panel, row, False)
    for arm in (0, 1):
        info = ' '.join([row['layout'], *args[-3:], *args[2:5]])
        identity = ' '.join(args[5:8])
        require(next(lines) == f'SOURCE {arm} {info}' and next(lines) == f'PICK {arm} {identity}', 'wrong incumbent')
        binding = next(lines)
        if binding == 'STATUS 3':
            require(end['rc'] == 1 and end['state'] == 'rejected' and list(lines) == ['REJECT hipBLASLt'], 'bad refusal')
            return dict(refused='status-3', arm=arm), []
        require(binding == f'BIND {arm} {identity}' and next(lines) == f"SPACE {arm} {arm * row['padded']}", 'binding')
    require(end['rc'] == 0 and end['state'] in ('complete', 'warning'), 'failed acquisition')
    identity = {field: row[field] for field in ('body', 'id', 'index', 'lane', 'padded', 'problem', 'source', 'symbol', 'uid')}
    identity['device'] = dict(arch=arch, clock_khz=clock, runtime=runtime, driver=driver, workers=WORKERS[arch])
    identity['packets'] = [item[0] for item in images(panel, row)]
    return identity, lines


def validate_gate(panel, row, end):
    result, lines = prefix(panel, row, end)
    if 'refused' in result:
        return result
    rows, cols, depth = (row['cell'][field] for field in ('M', 'N', 'K'))
    require(min(rows, cols) > 1, 'singleton axis')
    result['exact_sha256'] = product(rows, cols, depth)
    probe = row['role'] == 'probe'
    launches = iter(images(panel, row))
    for pattern, divisor in [('exact', rows * cols), ('rows', rows), ('cols', cols)]:
        for arm in (0, 1):
            if pattern == 'exact':
                for _ in range(1 + arm):
                    _, kernel, payload = next(launches)
                    require(next(lines) == kernel and next(lines) == payload, 'packet mismatch')
            for trial in (0, 1):
                matched = re.fullmatch(rf'GATE {pattern} {arm} {trial} ([1-9][0-9]*) 0 ([0-9a-f]{{64}})', next(lines))
                require(matched and int(matched[1]) <= rows * cols and not int(matched[1]) % divisor, 'axis or poison')
                if trial:
                    require(matched.groups() == first, 'poison dependency')
                first = matched.groups()
                if pattern == 'exact':
                    require(matched[2] == result['exact_sha256'], 'wrong product')
        if pattern == 'exact' and probe:
            digest = product(rows, cols, depth, row['parts'])
            for omit in (0, 1):
                require(next(lines) == f"PARTIAL {omit} {rows * cols * row['parts']} {digest}", 'wrong partial')
            result['partial_sha256'] = digest
    require(list(lines) == ['END 6 0 8 7 1' if probe else 'END 6 0 6 6 0'], 'missing or extra dispatch')
    return result


def placement():
    at = revision(PLACEMENT)
    placement = document(at, 'placement')
    stop = document(at, 'scheduled-stop')
    original = document(DESIGN, 'plan')
    require(placement['plan_sha256'] == sha(encode(original)) and placement['stop_sha256'] == sha(encode(stop))
            and stop == document('5386f4c5dca', 'scheduled-stop')
            and all(type(stop[field]) is int and stop[field] == 0 for field in ('attempt_files', 'device_dispatches'))
            and placement['timed_lanes'] == {PRIMARY: 'bare', LOCAL: 'local'},
            'unsupported lane amendment')
    active, moved, started = [], [], []
    for row in original['rows']:
        if row['role'] != 'test':
            continue
        if row['lane'] == 'scheduled':
            require(row['arch'] == PRIMARY, 'unexpected moved architecture')
            final = row | dict(lane='bare')
            moved.append(dict(id=row['id'], lane='bare', original_sha256=sha(encode(row)), amended_sha256=sha(encode(final))))
        else:
            final = row
            started.append(row['id'])
        active.append(final)
    attempts = document(at, 'test-gate-raw')
    require(len(active) == len({row['id'] for row in active}) == 151 and len(moved) == 40 and moved == placement['remainder']
            and sorted(started) == placement['original_gate_ids'] == sorted({item['begin']['id'] for item in attempts})
            and all(item['begin']['lane'] != 'scheduled' for item in attempts), 'wrong remainder')
    return active, {item['id'] for item in moved}


def gate(name, at=None):
    plan = document(revision(DESIGN), 'plan')
    plan_sha = sha(encode(plan))
    publication = revision({'s1': 'fc46ed19498', 'moved': '9c6717b57ec'}.get(name, PERMIT))
    stage = name + '-gate'
    role = 'test' if name in ('test', 'moved') else 'probe'
    if name == 's1':
        decisions = [('supplement', revision(S1), '2026-12-17T12:23:27Z')]
        plan['rows'] = document(revision(S1), 'supplement')['rows']
    else:
        decisions = [('probe' if role == 'probe' else 'panel', DESIGN, T0)]
    if role == 'test':
        active, moved = placement()
        plan['rows'] = [row for row in active if (row['id'] in moved) == (name == 'moved')]
    architectures = (PRIMARY,) if name == 'moved' else (LOCAL, PRIMARY)
    permits = {arch: authorization(stage, arch, publication, decisions, plan_sha) for arch in architectures}
    runtime = document(publication, 'runtime')
    rows = [row for row in plan['rows'] if row['role'] == role]
    require(len(unique((row['id'], row) for row in rows)) == {'s1': 12, 'probe': 24, 'test': 111, 'moved': 40}[name],
            'gate population')
    if not at:
        return dict(authorized=len(rows), normalized_packets=sum(len(images(plan['panels'][row['arch']], row)) for row in rows))
    at = revision(at)
    git('merge-base', '--is-ancestor', publication, at)
    raw = document(at, stage + '-raw')
    attempts = iter(raw)
    passed, refused = {}, {}
    for lane, arch in LANES.items():
        previous = commit_time(publication), 0
        for row in (item for item in rows if item['lane'] == lane):
            case, number = row['id'], 0
            while True:
                item = next(attempts)
                previous = envelope(item, previous, commit_time(at) + 1, plan['panels'][arch], row, permits[arch], runtime, number)
                if item['end']['state'] != 'busy':
                    break
                number += 1
            if item['end']['state'] == 'interfered':
                refused[case] = 'post-dispatch-interference'
                continue
            result = validate_gate(plan['panels'][arch], row, item['end'])
            if 'refused' in result:
                refused[case] = result
            else:
                passed[case] = result | dict(attempt_sha256=sha(encode(item)))
    expected = dict(passed=passed, refused=refused, plan_sha256=plan_sha, stage=stage, role=role,
                    attempts_sha256=sha(encode(raw)), permit_pin=publication,
                    permit_sha256={arch: sha(encode(value)) for arch, value in permits.items()})
    require(not list(attempts) and passed and encode(expected) == encode(document(at, stage)), 'gate summary mismatch')
    return dict(passed=len(passed), refused=len(refused), states=Counter(item['end']['state'] for item in raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe-gate')
    parser.add_argument('--s1-gate')
    parser.add_argument('--test-gate')
    parser.add_argument('--moved-gate')
    args = parser.parse_args()
    print(encode(dict(probe=gate('probe', args.probe_gate), test=gate('test', args.test_gate), s1=gate('s1', args.s1_gate),
                      moved=gate('moved', args.moved_gate), supplement=supplement())).decode(), end='')

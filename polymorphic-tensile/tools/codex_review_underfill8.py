#!/usr/bin/env python3
"""Usage: tools/codex_review_underfill8.py STAGE ARCH [RAW_SHA [SUMMARY_SHA]]. Omit RAW_SHA for permits only."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
from math import fsum
import re
from statistics import mean, median, stdev
from struct import pack

from codex_review_exposure8 import BASE, git
from codex_review_plan8 import DESIGN, FOLDER, LOCAL, PLAN, PRIMARY, TARGET, blob, encode, parse, pin, require, sha
from codex_review_split7 import WARNING, brackets, check_sample, commit_time, numeric, packets, product, stamp


GATE_CODE = '85d65394f146b4bbdb63096dcf987eff533e35e2'
GATE_TICKETS = '4c2592899343f08aec0268b73e4e56a5aaaa4aa0'
ISSUE = '2026-12-17T14:38:54Z'
FREEZE = 'fb82822d48b6891a309772a83accf9f5cc748b2d'
AUTHORITY = 'de76881a8f77b127389abd9b95941adeff2e9b69'
APPROVED = '2026-12-17T16:15:28Z'
TIMED_TICKETS = 'aefc741301bf6cf07f6f3655ccb4b9f5393d14ed'
CONTACT = '08c2b88392cec847ccfa9d8f9acf4f85e367ff56'
LOCAL_SUMMARY = '2aff9f23e7283464b26708b08c6c0326523cbc0d'
PRIMARY_SUMMARY = '92ecae5324d5fea93b289e05bbf859887707d202'
ACQUISITIONS = {('probe', LOCAL): ('1831aa94710947d67a9bf4d955ea68d107e8ce69', LOCAL_SUMMARY),
                ('probe', PRIMARY): ('2b9f0f108db5e0425115d98ed27c8a9cb4b69aee', PRIMARY_SUMMARY),
                ('panel', PRIMARY): ('c40e184692a1e80c13a22dcdd62e56cc7fb00724', PRIMARY_SUMMARY)}
CONTROL = {('probe', LOCAL): ('f655102b883', '797651a72e6'), ('panel', LOCAL): ('797651a72e6', '9ab6e43c5e3'),
           ('probe', PRIMARY): ('9ab6e43c5e3', '37a5738d57e'), ('panel', PRIMARY): ('37a5738d57e', FREEZE)}
PRIOR = '62c91001258945856c6e91e56b25132c95ce3f7a9b62cd88d4ccf0f07d87508e'
ARMS = '8e67a5c9339e75155b3cd428ca2586d2712ac0f09a2eaf5dc9814d8393cc2b5b'
BOUNDS = '0abfda9523c68cbbb434db64a0525ee584c60246f297bcab5eb87c6fe687881e'
PLAN_SHA = '9183cf421ba7941ab1e7960c03a615d7584e41a7505e138f882aa97ddd0f4793'
IDENTITY = ('id', 'arch', 'role', 'uid', 'index', 'body', 'symbol', 'source', 'problem', 'stratum', 'workspace',
            'padded', 'parts', 'activity')
SOURCES = {'orchestration/gpu-lock.sh', 'bench/gfx1201/gpu_busy_check.sh', 'tools/graph_origami/evidence.py',
           *('tools/splitx/' + name for name in ('probe.cpp', 'protocol.py', 'collect.py', 'clock.py', 'trace.py')),
           *('tools/splitcost/' + name for name in ('collect.py', 'trace.py', 'protocol.py', 'validate.py')),
           *('tools/underfill/' + name for name in ('batch.cpp', 'busy.hpp', 'driver.patch', 'build.sh', 'remote.sh',
                                                    'design.py', 'trace.py', 'protocol.py', 'collect.py', 'prepare.py'))}


def read(revision, filename):
    raw = blob(revision, FOLDER + filename + '.json')
    value = parse(raw)
    require(encode(value) == raw, 'noncanonical ' + filename)
    return value


def introduced(sha1, filename, since):
    git('merge-base', '--is-ancestor', since, sha1)
    path = ':/polymorphic-tensile/' + FOLDER + filename + '.json'
    require(git('log', '--format=%H', '--diff-filter=A', since + '..' + sha1, '--', path) == sha1,
            'not original publication: ' + filename)


def ticket(stage, arch, published, code, grants, extra=()):
    permit = read(published, stage + '-' + arch + '-permit')
    introduced(pin(published, TARGET), stage + '-' + arch + '-permit', pin(code, TARGET))
    inputs = {FOLDER + name + '.json' for name in ('runtime', 'screen', 'plan', 'roofs', 'CANDIDATES-' + arch)}
    inputs.add('graph/edits/codex-underfill-probe-freeze.json')
    inputs.update(extra)
    require(permit.keys() == {'arch', 'stage', 'code_pin', 'created_utc', 'schema', 'approvals', 'inputs', 'sources'}
            and permit['schema'] == 'underfill/permit/1' and permit['arch'] == arch and permit['stage'] == stage
            and permit['code_pin'] == code and permit['inputs'].keys() == inputs and permit['sources'].keys() == SOURCES,
            'incomplete or different permit')
    previous = 0
    for record, (step, target, issue) in zip(permit['approvals'], grants, strict=True):
        git('merge-base', '--is-ancestor', pin(target, TARGET), code)
        line = f'APPROVED {step} {target}'
        require(record == dict(step=step, pin=target, issued_utc=issue, approval_sha256=sha(line.encode()),
                lines_sha256=sha((line + '\nissued ' + issue).encode())), 'unbound decision')
        instant = datetime.fromisoformat(issue.replace('Z', '+00:00')).timestamp()
        require(max(previous, commit_time(target)) <= instant, 'premature authorization')
        previous = instant
    require(max(previous, commit_time(code)) < stamp(permit['created_utc']) < commit_time(published) + 1,
            'permit chronology')
    for path, digest in (permit['sources'] | permit['inputs']).items():
        require(sha(blob(code, path)) == digest == sha(blob(published, path)), 'pin drift ' + path)
    return permit


def batches(plan, arch, role):
    grouped = defaultdict(list)
    for row in plan['rows']:
        if (row['arch'], row['role']) == (arch, role):
            grouped[row['series'] if role == 'probe' else row['id']].append(row)
    require(len(grouped) == (12 if role == 'probe' else 18 if arch == LOCAL else 36), 'wrong cohort')
    for group in grouped.values():
        require(len({(row['body'], row['uid'], row['cell']['K']) for row in group}) == 1
                and ([row['level'] for row in group] == list(range(7)) if role == 'probe' else len(group) == 1),
                'broken constant-body and K series')
    return grouped


def images(panel, row):
    result = {}
    for (arm, post), (symbol, groups, threads, words) in packets(panel, row).items():
        if arm and row['role'] == 'probe':
            continue
        if not post:
            if row['layout'] == 'NN':
                words[12] = row['cell']['M']
            else:
                require(row['layout'] == 'TT', 'unexpected transfer')
                words[14] = row['cell']['N']
        digest = sha(pack(f'<{len(words)}I', *words))
        kernel = f'KERNEL {arm} {post} {symbol} {4 * len(words)} {groups} {threads}'
        packet = f'PACK {arm} {post} {digest} ' + ' '.join(map(str, words))
        result[arm, post] = digest, kernel, packet
    return result


def arguments(panel, row, timed):
    cell = row['cell']
    source_m, source_n, batch, source_k = row['anchor']
    kernel = panel['kernels'][row['uid']]
    recipe = kernel['recipe']
    require(encode(row['index']) == encode(recipe['index']) and row['uid'] == recipe['uid']
            and row['arch'] == recipe['arch'] and row['symbol'] == recipe['symbol_sha256']
            and row['body'] == kernel['abi']['text_sha256'] and batch == 1
            and row['layout'] == recipe['transA'] + recipe['transB'] == ('TT' if row['arch'] == LOCAL else 'NN')
            and row['padded'] == row['workspace'] == (0 if row['role'] == 'probe' else
                4 * cell['M'] * cell['N'] * row['parts']), 'not the same incumbent or allocation')
    helper = panel['post'].replace('PostGSU2_', f"PostGSU{row['parts']}_")
    hashes = ['-'] * 3
    if timed:
        for index, (digest, _, _) in enumerate(images(panel, row).values()):
            hashes[index] = digest
    traversal = packets(panel, row)[0, 0][3][2]
    return list(map(str, ['measure' if timed else 'gate', row['arch'], cell['M'], cell['N'], cell['K'], row['index'],
                          numeric(row['uid']), row['symbol'], helper, row['parts'], row['tiles'], kernel['threads'],
                          kernel['abi']['packed'], traversal, *hashes, row['padded'], row['role'], row['layout'],
                          source_m, source_n, source_k]))


def envelope(item, permit, binary, case, args, ordinal, prior, until):
    head, end, stderr = item['begin'], item['end'], item['stderr']
    local = permit['arch'] == LOCAL
    expected = dict(args=args, attempt=ordinal, started_utc=head['started_utc'], permit_sha256=sha(encode(permit)),
                    created_utc=permit['created_utc'], stage=permit['stage'], id=case, lane='local' if local else 'bare',
                    plan_sha256=PLAN_SHA, code_pin=permit['code_pin'], inputs_sha256=sha(encode(permit['inputs'])),
                    sources_sha256=sha(encode(permit['sources'])), image_sha256=binary)
    require(item.keys() == {'begin', 'end', 'stderr'} and encode(head) == encode(expected), 'unexpected invocation')
    require(end.keys() == {'begin_sha256', 'state', 'rc', 'launched_utc', 'ended_utc', 'before', 'after', 'stdout',
                           'stderr_sha256', 'stdout_sha256', 'clock_brackets'}, 'end fields')
    lines = end['stdout']
    require(isinstance(lines, list) and all(line.isascii() and line.isprintable() for line in lines)
            and sha(''.join(line + '\n' for line in lines).encode()) == end['stdout_sha256']
            and sha(stderr.encode()) == end['stderr_sha256'] and sha(encode(head)) == end['begin_sha256'], 'digest')
    start, finish = stamp(head['started_utc']), stamp(end['ended_utc'])
    last = brackets(end['clock_brackets'], local, prior, start, finish, until)
    if end['state'] == 'busy':
        require(not lines and not stderr and all(end[field] is None for field in ('before', 'after', 'rc', 'launched_utc')),
                'retry after dispatch')
        return last
    require(start < stamp(end['launched_utc']) < finish and encode(end['rc']) == encode(0)
            and (not stderr or local and stderr == WARNING), 'not a clean launch')
    check_sample(end['before'], local)
    if end['state'] == 'interfered':
        require(end['after'] is None, 'invalid interference')
        return last
    check_sample(end['after'], local)
    require(end['before'].get('model') == end['after'].get('model') and end['state'] == ('warning' if stderr else 'complete'),
            'device changed or failed attempt')
    return last


def expected_product(row):
    rows, cols, depth = (row['cell'][field] for field in ('M', 'N', 'K'))
    if row['arch'] == LOCAL:
        return product(rows, cols, depth)
    scale = (1 << (depth.bit_length() - 1)) / 512
    columns = []
    for multiplier in range(1, 6):
        pattern = b''.join(pack('<e', index * multiplier * scale) for index in range(1, 8))
        columns.append((pattern * ((rows + 6) // 7))[:rows * 2])
    digest = sha256()
    for index in range(cols):
        digest.update(columns[index % 5])
    return digest.hexdigest()


def prefix(panel, rows, lines):
    arch = rows[0]['arch']
    if arch == PRIMARY:
        require(next(lines) == 'SINGLE 1 BUS_MATCH 1', 'device selection')
    workers, clock = (32, 2520000) if arch == LOCAL else (304, 2100000)
    require(next(lines) == f'DEVICE {arch} {workers} 70226015 70226015 {clock}', 'unregistered runtime or device')
    device = dict(arch=arch, workers=workers, clock_khz=clock, runtime=70226015, driver=70226015)
    arms, bindings = [], {}
    for row in rows:
        packets_by_arm = images(panel, row)
        source_m, source_n, _, source_k = row['anchor']
        height, width, depth = (row['cell'][key] for key in ('M', 'N', 'K'))
        for arm in range(1 if row['role'] == 'probe' else 2):
            source = f"SOURCE {arm} {row['layout']} {source_m} {source_n} {source_k} {height} {width} {depth}"
            key = f"{arm} {row['index']} {numeric(row['uid'])} {row['symbol']}"
            require(next(lines) == source and next(lines) == 'PICK ' + key and next(lines) == 'BIND ' + key
                    and next(lines) == f"SPACE {arm} {arm * row['padded']}", 'binding or footprint')
            arms.append((row, arm, [packets_by_arm[arm, part] for part in range(arm + 1)]))
        bindings[row['id']] = dict({key: row[key] for key in IDENTITY}, device=device, exact_sha256=expected_product(row),
                                   packets=[value[0] for value in packets_by_arm.values()])
    return arms, bindings


def gates(panel, rows, lines):
    arms, bindings = prefix(panel, rows, lines)
    sizes = {}
    for pattern in ('exact', 'rows', 'cols'):
        for row, arm, packets_by_arm in arms:
            height, width = row['cell']['M'], row['cell']['N']
            if pattern == 'exact':
                for _, kernel, payload in packets_by_arm:
                    require(next(lines) == kernel and next(lines) == payload, 'wrong dispatch')
            first = None
            for trial in (0, 1):
                match = re.fullmatch(rf'GATE {pattern} {arm} {trial} ([1-9]\d*) 0 ([a-f0-9]{{64}})', next(lines), re.ASCII)
                require(match, 'failed or missing gate')
                count, digest = int(match[1]), match[2]
                size = height * width, count
                require(count <= height * width and not count % {'exact': 1, 'rows': height, 'cols': width}[pattern]
                        and sizes.setdefault(digest, size) == size, 'impossible count')
                if pattern == 'exact':
                    require(count == height * width and digest == bindings[row['id']]['exact_sha256'], 'wrong product')
                if trial:
                    require((count, digest) == first, 'poison dependence')
                first = count, digest
    require(list(lines) == [f'END 6 {6 * arm}' for _, arm, _ in arms], 'missing dispatches or trailing output')
    return bindings


def authorized(stage, arch):
    role = stage.split('-')[0]
    grants = [(role, DESIGN, ISSUE)]
    if stage == role + '-gate':
        return GATE_TICKETS, ticket(stage, arch, GATE_TICKETS, GATE_CODE, grants), None
    require(stage == 'probe' or stage == 'panel' and arch == PRIMARY, 'not approved by F3')
    note = blob(pin(AUTHORITY, 'graph-steer-7'), 'notes/claude-steer-7.md').decode()
    require(note.count(f'`APPROVED acquisition {FREEZE}`, issued {APPROVED}') == 1, 'no recorded grant')
    grants.append(('acquisition', FREEZE, APPROVED))
    path = stage + '-' + arch + '-request'
    capture = stage + '-gate-' + arch + '-summary'
    forecast = 'graph/edits/codex-underfill-arms-freeze.json'
    extra = [forecast, FOLDER + 'bounds.json', FOLDER + path + '.json', FOLDER + capture + '.json']
    permit = ticket(stage, arch, TIMED_TICKETS, FREEZE, grants, extra)
    hashes = permit['inputs']
    gateset, _ = decode(stage + '-gate', arch, *CONTROL[stage, arch])
    request = dict(stage=stage, arch=arch, plan_sha256=PLAN_SHA, gate_sha256=sha(encode(gateset)),
                   cases=sorted(gateset['passed']), forecast_sha256=ARMS if arch == PRIMARY else PRIOR,
                   bounds_sha256=BOUNDS, study='item2-descriptive-busy-and-event' if arch == PRIMARY
                   else 'item1-descriptive-service-or-clock')
    require(hashes[forecast] == ARMS and hashes[FOLDER + 'bounds.json'] == BOUNDS
            and hashes['graph/edits/codex-underfill-probe-freeze.json'] == PRIOR and not gateset['refused']
            and hashes[FOLDER + capture + '.json'] == request['gate_sha256']
            and encode(request) == encode(read(FREEZE, path)), 'different cohort or forecast')
    return TIMED_TICKETS, permit, gateset['passed']


def counters(lines, state, packets_by_arm, block, slot, position):
    result = []
    for part, (_, kernel, _) in enumerate(packets_by_arm):
        header = f'BUSY {block} {slot} {position} {part} {state["ordinal"]}'
        match = re.fullmatch(header + r' (0|[1-9]\d*)' * 16, next(lines), re.ASCII)
        require(match, 'missing or malformed counter group')
        dispatch, agent, queue, function, start, finish, groups, width, *samples = map(int, match.groups())
        _, _, _, symbol, _, grid, threads = kernel.split()
        require(dispatch > state['last'] and state['end'] <= start < finish and min(agent, queue, function) > 0
                and agent == state.setdefault('agent', agent) and (grid, threads) == (str(groups), str(width))
                and state.setdefault(('queue', position), queue) == queue
                and state.setdefault(('symbol', function), symbol) == symbol
                and state.setdefault(('function', symbol), function) == function
                and state.setdefault(('kernel', position, part), function) == function
                and 0 < max(samples) < 10**12, 'counter identity, order, geometry or value')
        state.setdefault('start', start)
        state.update(last=dispatch, end=finish, ordinal=state['ordinal'] + 1)
        result.append(dict(cycles=max(samples), ns=finish - start))
    return result


def timing(panel, rows, end, gate):
    lines = iter(end['stdout'])
    arms, bindings = prefix(panel, rows, lines)
    require(encode(bindings) == encode(gate), 'not the gated launch')
    for _, _, packets_by_arm in arms:
        for _, kernel, payload in packets_by_arm:
            require(next(lines) == kernel and next(lines) == payload, 'timed dispatch drift')
    levels = len(arms)
    blocks, hot = {2: (8, 48), 7: (7, 24)}[levels]
    primary = rows[0]['arch'] == PRIMARY
    totals = [1] * levels
    state = dict(last=-1, end=1, ordinal=0)
    samples, hosts, readings = [], [], []
    for block in range(blocks):
        pairs = [[] for _ in arms]
        order = [(block + offset) % levels for offset in range(levels)]
        counts = [None] * levels
        for slot, position in enumerate(order + order[::-1]):
            _, edit, packets_by_arm = arms[position]
            totals[position] += hot + 4
            total = totals[position]
            header = f'SLOT {block} {slot} {position} {hot} {total} {edit * total}'
            match = re.fullmatch(header + r' ((?:0|[1-9]\d*)\.\d{9})' * 2, next(lines), re.ASCII)
            require(match, 'slot order or count')
            event, host = map(float, match.groups())
            require(0 < min(event, host) <= max(event, host) < 1e6, 'invalid duration')
            hosts.append(host)
            pairs[position].append(event)
            if primary and slot < levels:
                counts[position] = counters(lines, state, packets_by_arm, block, slot, position)
                totals[position] += 1
        samples.append(pairs)
        if primary:
            readings.append(counts)
    require(list(lines) == [f'END {total} {total * edit}' for total, (_, edit, _) in zip(totals, arms, strict=True)],
            'extra or incomplete launches')
    elapsed = stamp(end['ended_utc']) - stamp(end['launched_utc'])
    events = fsum(value for block in samples for pair in block for value in pair)
    require(hot * max(events, fsum(hosts)) <= 1e6 * elapsed and (not primary or
            state['end'] - state['start'] <= 1e9 * elapsed), 'attempt too short')
    return dict(blocks=samples, host_slots=hosts, busy=readings, hot=hot, device=gate[rows[0]['id']]['device'])


def decode(stage, arch, raw_pin, summary_pin=None):
    role = stage.split('-')[0]
    permit_pin, permit, captures = authorized(stage, arch)
    published = pin(raw_pin, TARGET)
    plan = read(PLAN, 'plan')
    runtime = read(GATE_CODE, 'runtime')
    require(sha(encode(plan)) == PLAN_SHA == runtime['plan_sha256'], 'design drift')
    name = stage + '-' + arch + '-'
    introduced(published, name + 'raw', permit_pin)
    raw = read(published, name + 'raw')
    require(raw == dict(arch=arch, stage=stage, permit_pin=permit_pin, permit_sha256=sha(encode(permit)),
                        attempts=raw['attempts']) and isinstance(raw['attempts'], list), 'raw binding')
    entries = iter(raw['attempts'])
    passed, refused, states = {}, {}, Counter()
    panel = plan['panels'][arch]
    minimum = max(stamp(permit['created_utc']), commit_time(permit_pin))
    if captures is not None:
        git('merge-base', '--is-ancestor', pin(CONTACT, TARGET), published)
        minimum = max(minimum, commit_time(CONTACT), commit_time(AUTHORITY))
    prior = (minimum, 0)
    for case, rows in batches(plan, arch, role).items():
        command = [arg for row in rows for arg in arguments(panel, row, captures is not None)]
        ordinal = 0
        while True:
            entry = next(entries)
            prior = envelope(entry, permit, runtime['executables'][arch], case, command, ordinal,
                             prior, commit_time(published) + 1)
            end = entry['end']
            states[end['state']] += 1
            if end['state'] != 'busy':
                break
            ordinal += 1
        decoded = (gates(panel, rows, iter(end['stdout'])) if captures is None
                   else timing(panel, rows, end, captures[case]))
        if end['state'] == 'interfered':
            refused[case] = 'post-dispatch-interference'
            continue
        passed[case] = decoded
    require(not list(entries) and passed, 'extra attempts or zero coverage')
    summary = dict(arch=arch, stage=stage, passed=passed, refused=refused, plan_sha256=PLAN_SHA, permit_pin=permit_pin,
                   raw_pin=published, raw_sha256=sha(encode(raw)))
    if summary_pin:
        checked = pin(summary_pin, TARGET)
        introduced(checked, name + 'summary', published)
        require(commit_time(published) < commit_time(checked) and encode(read(checked, name + 'summary')) == encode(summary)
                and encode(read(checked, name + 'raw')) == encode(raw), 'late raw, different summary or support')
    return summary, states


def audit(stage, arch, raw_pin=None, summary_pin=None):
    if not raw_pin:
        published, permit, _ = authorized(stage, arch)
        return dict(stage=stage, arch=arch, permit_pin=published, permit_sha256=sha(encode(permit)))
    summary, states = decode(stage, arch, raw_pin, summary_pin)
    passed = summary['passed']
    counts = dict(rows=sum(map(len, passed.values()))) if stage.endswith('-gate') else dict(
        slots=sum(len(item['host_slots']) for item in passed.values()),
        dispatches_profiled=sum(len(arm) for item in passed.values() for block in item['busy'] for arm in block))
    return dict(stage=stage, arch=arch, passed_batches=len(passed), refused=summary['refused'], states=states,
                raw_sha256=summary['raw_sha256'], summary_sha256=sha(encode(summary)), **counts)


def observations(stage, arch, verdict):
    raw, summary = ACQUISITIONS[stage, arch]
    git('merge-base', '--is-ancestor', summary, pin(verdict, TARGET))
    approved, _ = decode(stage, arch, raw, summary)
    files = [stage + '-gate-' + arch + '-summary', *(stage + '-' + arch + '-' + suffix
             for suffix in ('request', 'permit', 'raw', 'summary'))]
    inputs = {}
    for name in files:
        digest = sha(encode(read(summary, name)))
        require(sha(encode(read(verdict, name))) == digest, 'post-decode change')
        inputs[FOLDER + name + '.json'] = digest
    device, = {encode(item['device']) for item in approved['passed'].values()}
    metadata = dict(baseline_commit=BASE, candidate_commit=BASE, gpu=arch, device=parse(device), benchmark_set=stage,
                    repeat_count=7 if stage == 'probe' else 8, clocks='unlocked; device property is not a measured clock',
                    pattern_check_result='skipped', permit_pin=TIMED_TICKETS, forecast_pin=FREEZE, raw_pin=raw,
                    summary_pin=summary, inputs=inputs)
    return approved, metadata


def edit(revision, name):
    raw = blob(pin(revision, TARGET), 'graph/edits/codex-underfill-' + name + '.json')
    document = parse(raw)
    require(encode(document) == raw and document['id'] == 'codex-underfill-' + name and document['evidence']
            and all(sha(blob(revision, path)) == digest for path, digest in document['evidence'].items()),
            'noncanonical or unbound edit: ' + name)
    return document, sha(raw)


def probe_stats(blocks, position):
    require(isinstance(position, int) and not isinstance(position, bool) and 0 <= position < 7, 'bad probe level')
    require(len(blocks) == 7 and all(len(block) == 7 and all(len(pair) == 2 and all(
        type(value) in (float, int) and 0 < value < 1e6 for value in pair) for pair in block) for block in blocks),
        'partial or malformed probe')
    values = [mean(block[position]) for block in blocks]
    ratios = [value / mean(block[-1]) for block, value in zip(blocks, values, strict=True)]
    mirrors = [abs(block[position][0] - block[position][1]) / value for block, value in zip(blocks, values, strict=True)]
    return dict(observed_ratio=median(ratios), measured_delta_pct=100 * (median(ratios) - 1), block_ratios=ratios,
                noise_sd_pp=100 * stdev(ratios), median_us=median(values), noise_sd_us=stdev(values),
                mirror_pp=100 * median(mirrors))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('probe-gate', 'panel-gate', 'probe', 'panel'))
    parser.add_argument('arch', choices=(PRIMARY, LOCAL))
    parser.add_argument('raw_pin', nargs='?')
    parser.add_argument('summary_pin', nargs='?')
    print(encode(audit(**vars(parser.parse_args()))).decode(), end='')

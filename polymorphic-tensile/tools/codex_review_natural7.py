#!/usr/bin/env python3
"""Usage: tools/codex_review_natural7.py [--panel SHA] [--hot]. Replay natural USO receipts from Git only."""

import argparse
from collections import Counter
from datetime import datetime
import re
from struct import pack

from codex_review_score6 import paired, score, slots
from codex_review_split7 import T0, WARNING, WORKERS, check_sample, commit_time, git, stamp
from codex_review_usotail7 import DESIGN, DIRECTORY, LOCAL, PRIMARY, blob, encode, packets, parse, pin, require, sha


PROBE = '221454f1dc9'
LOCAL_FULL = '1e8bef89d97'
DRIVER = 'eee1d016724'
MOVED = '9d9b5f0e233'
DEVICE = dict(count=1, lane='bare', match='SMI bus == HIP bus', ordinal=0, physical='1',
              runtime='36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d')
SINGLE = 'SINGLE 1 BUS_MATCH 1\n'
FIELDS = ('id', 'arch', 'uid', 'index', 'symbol', 'body', 'macro', 'problem', 'lane')
COMMON = ('orchestration/gpu-lock.sh', 'bench/gfx1201/gpu_busy_check.sh', 'tools/demand/guard.py',
          'tools/graph_origami/evidence.py', 'tools/graph_origami/fresh_probe.cpp', 'tools/kstart/worker.py',
          'tools/kstart/acquire.py', 'tools/kstart/frame.py', 'tools/splitx/collect.py', 'tools/splitx/protocol.py',
          'tools/usotail/build.sh', 'tools/usotail/frame.patch', 'tools/usotail/frame.py', 'tools/usotail/worker.py',
          'tools/usotail/acquire.py', DIRECTORY + 'ledger6.json')


def revision(value):
    return pin(value, 'pt/codex-usotail')


def data(rev, name):
    raw = blob(rev, DIRECTORY + name + '.json')
    doc = parse(raw)
    require(encode(doc) == raw, 'noncanonical ' + name)
    return doc


def decision(label, target, date):
    line = f'APPROVED {label} {target}'
    issued = 'issued ' + date
    return dict(line=line, issued=issued, sha256=sha((line + '\n' + issued + '\n').encode()))


def boundary(value):
    require(set(value) == {'device', 'left', 'right'}, 'unexpected clock fields')
    left, device, right = [stamp(value[key]) for key in ('left', 'device', 'right')]
    require(left < right < left + 15, 'invalid window')
    return left, device, right


def envelope(item, pins, previous, until, diagnostic=None, *, counters=False):
    head, end, stdout = item['begin'], item['end'], item['stdout']
    require(item['pmc'] is None if not counters else isinstance(item['pmc'], dict)
            and item['pmc'] and pins['key']['arch'] == PRIMARY and end['outcome'] == 'complete', 'unexpected counters')
    profile = sha(encode(item['pmc'])) if counters else None
    require(set(item) == {'begin', 'end', 'stdout', 'pmc', 'closing'} and set(head) == {'opening', 'started', 'pins'}
            and encode(pins) == encode(head['pins']), 'unstaged gate or counters')
    require(set(end) == {'after', 'before', 'begin_sha256', 'ended', 'launched', 'outcome', 'pmc_sha256', 'status',
                         'stderr_sha256', 'stdout_sha256'} and sha(encode(head)) == end['begin_sha256']
            and sha(stdout.encode('ascii')) == end['stdout_sha256'] and end['pmc_sha256'] == profile, 'hash or fields')
    local = pins['key']['arch'] == LOCAL
    allowed = {sha(b''), sha(WARNING.encode())} if local else {sha(b'')}
    require(end['stderr_sha256'] in ({sha(diagnostic.encode())} if diagnostic else allowed), 'unexpected diagnostic')
    left, opening, sent = boundary(head['opening'])
    received, closing, right = boundary(item['closing'])
    checked = stamp(pins['approval']['checked'])
    require(previous[0] < checked < left < sent < received < right < until and previous[1] < opening
            and opening < stamp(head['started']) < stamp(end['ended']) < closing, 'out of order')
    if local:
        require(left <= opening <= sent and received <= closing <= right, 'inconsistent local clock')
    if end['outcome'] == 'busy':
        require(not stdout and not diagnostic and end['stderr_sha256'] == sha(b'')
                and all(end[key] is None for key in ('status', 'launched', 'before', 'after')), 'busy after launch')
        return right, closing
    require(stamp(head['started']) < stamp(end['launched']) < stamp(end['ended']) and type(end['status']) is int,
            'unbracketed launch')
    check_sample(end['before'], local)
    check_sample(end['after'], local)
    require(end['before'].get('model') == end['after'].get('model'), 'device changed')
    return right, closing


def gates(stdout, command):
    rows, cols, depth, arch, index, uid, symbol, groups, _, _, threads, _, *images = command
    require(stdout.endswith('\n') and '\r' not in stdout and len(images) == 2 and min(rows, cols) > 1, 'bad frame')
    lines = iter(stdout[:-1].split('\n'))
    require(re.fullmatch(rf'DEVICE {arch} {WORKERS[arch]} 7[0-9]{{7}} 7[0-9]{{7}} [1-9][0-9]*', next(lines))
            and next(lines) == f'PICK {index} {uid} {symbol}', 'actual device or pick differs')
    sync, pieces, differences = [], [], {}
    reference = sha(pack('<e', depth / 1024) * (rows * cols))
    for name, extent in (('exact', 1), ('rows', rows), ('cols', cols), ('general', 1)):
        for arm, image in enumerate(images):
            if name == 'exact':
                if arch == PRIMARY:
                    flag = re.fullmatch(f'SYNC {arm} ([01])', next(lines))
                    require(flag, 'invalid synchronizer')
                    sync.append(flag[1])
                header = f'BIND {arm} {len(image) // 2} {groups * threads} 1 1 {threads} 1 1 0 0 '
                require(next(lines) == header + image, 'different launch')
                pieces.append(image)
            check = re.fullmatch(rf'GATE {name} {arm} (0|[1-9][0-9]*) ([1-9][0-9]*) ([a-f0-9]{{64}})', next(lines))
            require(check, 'no gate or malformed gate')
            difference, count = map(int, check.groups()[:2])
            require(count <= rows * cols and (difference or count % extent == 0)
                    and difference <= rows * cols - rows * cols // extent and not (arm and difference), 'axis failure')
            if name == 'exact':
                require(check[3] == reference and count == rows * cols, 'incorrect product')
            if extent > 1:
                differences[f'{name}:{arm}'] = difference
            pieces.append(check[3])
    signature = sha(''.join(pieces).encode())
    require(len(set(sync)) <= 1 and next(lines) == 'IDENTITY ' + signature, 'identity')
    return signature, differences, list(lines)


def natural(name, published, full_release=False, segment=None):
    at = revision(published)
    plan = data(DESIGN, name)
    moved = segment == 'remainder'
    driver = revision(MOVED if moved else PROBE if full_release else DRIVER)
    step = name + '-gate'
    sources = {path: sha(blob(driver, path)) for path in (*COMMON, DIRECTORY + name + '.json')}
    require(sources[DIRECTORY + name + '.json'] == sha(encode(plan)), 'plan drift')
    git('merge-base', '--is-ancestor', driver, at)
    refusal = name == 'local' and not full_release
    approved, date = DESIGN, T0
    if refusal:
        failed = data(at, 'local-prepick')
        require(failed['accepted'] is False and failed['diagnostic'] == WARNING.replace('2 Signals', '103 Signals'),
                'unexpected first refusal')
        records = [failed['record']]
        rows = plan['rows'][:1]
        full = data(at, 'local-release')
        require(full['design'] == DESIGN and full['plan'] == sha(encode(plan)) and len(full['images']) == 309
                and plan['release']['images'].items() <= full['images'].items(), 'image amendment')
    elif full_release:
        require(name == 'local', 'full release only on local rerun')
        full = data(driver, 'local-release')
        require(data(at, 'local-prepick') == data(driver, 'local-prepick') and full == data(at, 'local-release')
                and full['plan'] == sha(encode(plan)) and len(full['images']) == 309
                and plan['release']['images'].items() <= full['images'].items(), 'different release or refusal')
        plan['release']['images'] = full['images']
        for path in (DIRECTORY + 'local-release.json', 'tools/usotail/fullgate.py'):
            sources[path] = sha(blob(driver, path))
        approved, date = driver, '2026-12-17T12:26:32Z'
        raw = data(at, 'local-full-raw')
        require(set(raw) == {'registration', 'attempts'} and raw['registration'] == driver, 'local driver')
        records = raw['attempts']
        rows = list(plan['rows'])
        require(len(rows) == len(records) == 6 and rows[3]['index'] == 10635
                and all(item['end']['outcome'] == 'complete' for item in records), 'wrong local support')
        busy = data(at, 'local-busy')
        require(busy['end']['outcome'] == 'busy', 'unexpected retry')
        rows.insert(3, rows[3])
        records.insert(3, busy)
    else:
        raw = data(at, step + '-raw')
        rows = plan['rows']
        if name == 'panel':
            require(set(raw) == {'initial', 'remainder'} and segment in raw, 'incomplete lanes')
            rows = [dict(row, lane='bare') for row in rows if row['lane'] == ('scheduled' if moved else 'bare')]
            require(len(rows) == len(raw[segment]['attempts']) == 16, 'wrong panel coverage')
            if moved:
                change = data(driver, 'remainder')
                require(change == data(at, 'remainder') and change['approval'] == DESIGN and change['decision'] == 'T5'
                        and change['plan_sha256'] == sha(encode(plan)) and change['allocation'] == DEVICE
                        and change['rows'] == [{key: row[key] for key in FIELDS} for row in rows]
                        and plan['runtime'] == DEVICE['runtime'], 'not just the scheduled remainder')
                initial = raw['initial']['attempts'][-1]['closing']
                require(boundary(initial)[2] < commit_time(driver)
                        and boundary(initial)[1] < boundary(raw[segment]['attempts'][0]['begin']['opening'])[1], 'lane order')
                for path in ('tools/usotail/service.py', 'tools/usotail/bare.py', 'tools/usotail/attest.patch',
                             DIRECTORY + 'remainder.json'):
                    sources[path] = sha(blob(driver, path))
                plan.update(binary=change['binary'], compiled=change['compiled'])
            raw = raw[segment]
        require(set(raw) == {'registration', 'attempts'} and raw['registration'] == driver, 'driver mismatch')
        records = raw['attempts']
    lower = max(commit_time(driver), datetime.fromisoformat(date.replace('Z', '+00:00')).timestamp())
    previous, outcomes, errors = {}, Counter(), Counter()
    for row, item in zip(rows, records, strict=True):
        key = {field: row[field] for field in FIELDS}
        launch = packets(row, plan['kernels'][row['uid']])
        permit = dict(checked=item['begin']['pins']['approval']['checked'], permits={'panel': decision('panel', approved, date)})
        expected = dict(step=step, registration=driver, path='OFF-heuristic/same-function/packet-replay', key=key,
                        approval=permit, sources=sources, binary=plan['binary'], compiled=plan['compiled'],
                        runtime=plan['runtime'], release_sha256=sha(encode(plan['release'])), command=['gate', *launch, '-'])
        if full_release:
            expected['staging'] = 'local-full'
        if moved:
            expected.update(amendment='remainder', allocation=DEVICE, argv=['./frame', *expected['command']])
        lane = row['lane']
        previous[lane] = envelope(item, expected, previous.get(lane, (lower, 0)), commit_time(at) + 1,
                                  failed['diagnostic'] if refusal else None)
        end = item['end']
        outcomes[end['outcome']] += 1
        if refusal:
            require(end['outcome'] == 'rejected' and end['status'] == 1 and key['index'] == 10484
                    and item['stdout'] == 'DEVICE gfx1201 32 70226015 70226015 2520000\nREJECT hipBLASLt status\n',
                    'not the pre-pick refusal')
        elif end['outcome'] != 'busy':
            require(end['outcome'] == 'complete' and end['status'] == 0, 'unreviewed failure')
            require(not moved or item['stdout'].startswith(SINGLE), 'no single-device check')
            _, flags, tail = gates(item['stdout'][len(SINGLE) if moved else 0:], launch)
            require(tail == ['END'], 'unexpected timing')
            errors.update({key: int(value > 0) for key, value in flags.items()})
    if name == 'panel':
        require(outcomes == {'complete': 16}, 'incomplete panel')
    return dict(outcomes=outcomes, violations=errors)


def local_observations():
    driver, freeze, gated, at = map(revision, ('c9a6d5478c4', '5d4b390595b', LOCAL_FULL, 'f7e597ac1cc'))
    for parent, child in ((DESIGN, freeze), (freeze, gated), (gated, driver), (driver, at)):
        git('merge-base', '--is-ancestor', parent, child)
    plan, raw = data(DESIGN, 'local'), data(at, 'local-hot-raw')
    prior, prices = data(gated, 'local-full-raw'), data(freeze, 'local-pre')
    require(raw['registration'] == driver and set(raw) == {'registration', 'attempts'} and len(raw['attempts']) == 6,
            'partial local timing data')
    for name, original in [('local', DESIGN), ('local-release', revision(PROBE)), ('local-pre', freeze), ('local-full-raw', gated)]:
        require(data(driver, name) == data(original, name), 'changed ' + name)
    plan['release']['images'] = data(gated, 'local-release')['images']
    files = [*COMMON, *(DIRECTORY + name + '.json' for name in ('local', 'local-release', 'local-pre', 'local-full-raw')),
             *('tools/usotail/' + name + '.py' for name in ('fullgate', 'hot', 'local', 'natural', 'exposure'))]
    sources = {path: sha(blob(driver, path)) for path in files}
    issued = '2026-12-17T12:36:58Z'
    approval = dict(panel=decision('panel', revision(PROBE), '2026-12-17T12:26:32Z'),
                    acquisition=decision('acquisition', driver, issued))
    lower = datetime.fromisoformat(issued.replace('Z', '+00:00')).timestamp()
    require(commit_time(driver) <= lower, 'approval predates driver')
    previous = lower, 0
    results = []
    for row, price, gate, item in zip(plan['rows'], prices['rows'], prior['attempts'], raw['attempts'], strict=True):
        key = gate['begin']['pins']['key']
        require(encode(key) == encode(price['key']) and price['refusal'] is None, 'price identity')
        launch = packets(row, plan['kernels'][row['uid']])
        signature, _, tail = gates(gate['stdout'], launch)
        require(tail == ['END'], 'non-gate receipt')
        delta = {name: price['on']['cycles'][name] - price['off']['cycles'][name] for name in ('stock', 'ext')}
        changes = {name: 100 * value / price['off']['cycles'][name] for name, value in delta.items()} | dict(zero=0.)
        require(encode(changes) == encode(price['delta_pct']) and delta == price['delta_cycles'], 'incorrect forecast')
        permit = dict(checked=item['begin']['pins']['approval']['checked'], permits=approval)
        pins = dict(step='local-hot', registration=driver, path='OFF-heuristic/same-function/packet-replay', key=key,
                    approval=permit, sources=sources, binary=plan['binary'], compiled=plan['compiled'],
                    runtime=plan['runtime'], release_sha256=sha(encode(plan['release'])), gate=gated, freeze=freeze,
                    forecast=changes, command=['measure', *launch, signature])
        previous = envelope(item, pins, previous, commit_time(at) + 1)
        require(item['end']['outcome'] == 'complete' and item['end']['status'] == 0
                and item['stdout'].startswith(gate['stdout'].removesuffix('END\n')), 'failed or changed validation')
        observed, _, lines = gates(item['stdout'], launch)
        require(observed == signature, 'not the registered gate')
        blocks, _ = slots(lines, hot=launch[9])
        results.append(dict(**key, **paired(blocks, count=10), prices=changes))
    return results


def local_scores():
    rows = local_observations()
    stats = {name: score(rows, name, 'uid', seed=94206, repeats=20000) for name in ('zero', 'stock', 'ext')}
    cells = {row['index']: {key: row[key] for key in ('observed', 'floor', 'sd')} for row in rows}
    return dict(cases=cells, methods={name: {key: item[key] for key in ('loss', 'gap', 'ci', 'rank')}
                                     for name, item in stats.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--panel')
    parser.add_argument('--hot', action='store_true')
    args = parser.parse_args()
    summary = dict(pre_pick=natural('local', PROBE), probe=natural('probe', PROBE),
                   local=natural('local', LOCAL_FULL, True))
    if args.panel:
        summary['panel'] = {label: natural('panel', args.panel, segment=label) for label in ('initial', 'remainder')}
    if args.hot:
        summary['local_hot'] = local_scores()
    print(encode(summary).decode(), end='')

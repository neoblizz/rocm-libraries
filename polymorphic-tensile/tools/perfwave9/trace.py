#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.trace RUN_DIR [--write]"""

import argparse
from collections import Counter
from datetime import datetime, timezone
from itertools import islice
import math
from pathlib import Path
from statistics import mean
import subprocess

from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.inventory import OUT
from perfwave9.panel import compact, save
from perfwave9.protocol import BLOCKS, HOT, WARM, PANELS
from perfwave9.worker import (BLIND_LANES, COHORTS, D_DEADLINE, INLINE_BOUND, INLINE_DEADLINE, MODES, filenames,
                              partition, repeat_shard)


INLINE_DISCOVERY = '6126bfe0f4497883dfaf723a0728dc3d6a314f5a'


def decode(command):
    fields = command.split()
    args = iter(fields)
    case, *_, count = islice(args, 9 if fields[4].isdigit() else 8)
    expected = {}
    for _ in range(int(count)):
        arm, mode, parts, wgm, mask, index, uid, space = islice(args, 8)
        launches = []
        for post in range(2):
            groups = next(args)
            if int(groups):
                width, symbol, packet = islice(args, 3)
                launches.append(f'PACK {arm} {post} {symbol} {packet} {groups} {width}')
        require(launches and arm not in expected and int(mask) in (1, 2, 3), 'arm identity')
        expected[arm] = (f'{arm} {index} {uid} {launches[0].split()[3]}', space, launches, int(mask))
    pairs = list(args)
    require(len(set(pairs)) == len(pairs) and all(len(pair) == 2 and set(pair) <= expected.keys()
                                                for pair in pairs), 'pair identity')
    return case, expected, pairs


def expect(lines, target):
    line = next(lines, None)
    require(line == target, f'expected {target}, got {line}')


def validate_gate(line, arm, pattern, mask):
    tag, label, index, first, bits, second, replay, passed = line.split()
    protected = pattern in (0, 3) or (pattern == 1 and mask & 1) or (pattern == 2 and mask & 2)
    valid = first == second and bits == replay and (first == '8' or (not protected and first == '10'))
    require((tag, label, index, passed) == ('GATE', arm, str(pattern), str(int(valid)))
            and all(0 <= int(value) < 2**32 for value in (first, bits, second, replay)), 'gate mismatch')
    return [int(first), int(bits)] if valid else [int(first), int(bits), int(second), int(replay)]


def slots(lines, pair, counts, helpers):
    counts.update(pair)
    events, hosts = [], []
    for block in range(BLOCKS):
        for slot in range(4):
            changed = int((slot in (1, 2)) != bool(block % 2))
            arm = pair[changed]
            counts[arm] += WARM + HOT
            prefix = ['SLOT', block, slot, changed, HOT, counts[arm], counts[arm] if arm in helpers else 0]
            *actual, event, host = next(lines).split()
            require(actual == list(map(str, prefix)) and all(0 < float(value) < 1e6 for value in (event, host)),
                    'slot order/count or invalid latency')
            events.append(float(event))
            hosts.append(float(host))
    return [events, hosts]


def validate(lines, job, timed):
    case, arms, pairs = decode(job['command'])
    expect(lines, 'CASE ' + case)
    helpers = set()
    for arm, (identity, space, launches, _) in arms.items():
        expect(lines, 'ARM ' + arm)
        expect(lines, ('EDIT ' if arm in 'QWLV' else 'PICK ') + identity)
        expect(lines, 'BIND ' + identity)
        expect(lines, f'SPACE {arm} {space}')
        if len(launches) == 2:
            helpers.add(arm)
    gates = {arm: [] for arm in sorted(arms)}
    for pattern in range(4):
        for arm, results in gates.items():
            _, _, launches, mask = arms[arm]
            if pattern == 0:
                for launch in launches:
                    expect(lines, launch)
            results.append(validate_gate(next(lines), arm, pattern, mask))
    failed = [arm for arm, results in gates.items() if any(len(item) != 2 for item in results)]
    measurements = {}
    counts = Counter({arm: 8 for arm in arms})
    if timed:
        for pair in pairs:
            if not set(pair).intersection(failed):
                expect(lines, 'PAIR ' + pair)
                measurements[pair] = slots(lines, pair, counts, helpers)
    for arm in sorted(arms):
        expect(lines, f'CALLS {arm} {counts[arm]} {counts[arm] if arm in helpers else 0}')
    expect(lines, 'END ' + case)
    return dict(gates=gates, failed=failed, pairs=measurements)


def rejected_before_gate(lines, job):
    case, arms, _ = decode(job['command'])
    expect(lines, 'CASE ' + case)
    for arm, (identity, space, _, _) in arms.items():
        expect(lines, 'ARM ' + arm)
        expect(lines, 'PICK ' + identity)
        line = next(lines)
        if line == 'STATUS 3':
            expect(lines, 'REJECT hipBLASLt')
            return dict(gates={}, failed=[arm], pairs={}, status=3)
        require(line == 'BIND ' + identity, 'unexpected binding')
        expect(lines, f'SPACE {arm} {space}')
    raise ValueError('expected refusal before gating')


def stamp(text):
    return datetime.fromisoformat(text).timestamp()


def workstation(stamp):
    return datetime.fromtimestamp(stamp, timezone.utc).astimezone().isoformat(timespec='milliseconds')


def metadata(values):
    for value in values:
        require(value['sku'] == 'M3000100' and value['skus'] == ['M3000100'] * 8 and value['power_cap_w'] == [750] * 8
                and all(value['clocks'].count(f'GPU[{gpu}]') == 2 for gpu in range(8)), 'device metadata')


def windows(directory, start, end, batches):
    samples = [parse(line) for line in (directory / 'use.jsonl').read_bytes().splitlines()]
    times = [stamp(row[0]) for row in samples]
    gpus = start['gpus']
    require(all(len(row) == len(gpus) + 1 and all(0 <= value <= 100 for value in row[1:]) for row in samples)
            and all(earlier < later for earlier, later in zip(times, times[1:])), 'telemetry')
    released = stamp(parse((directory / 'release.json').read_bytes())['started'])
    before, pool, after = map(float, directory.with_suffix('.clock').read_text().splitlines())
    offset = (before + after) / 2 - pool
    require(before <= after and pool <= stamp(start['started']) <= released and
            stamp(start['committed']) < released + before - pool, 'clock bracket')
    per_gpu = {}
    for index, gpu in enumerate(gpus):
        ready = parse((directory / f'ready{gpu}.json').read_bytes())
        stop = parse((directory / f'exit{gpu}.json').read_bytes())
        low, high = stamp(stop['started']), stamp(stop['finished'])
        require(ready['gpu'] == stop['gpu'] == gpu and ready['kfd_idle'] and stamp(ready['ready']) <= released
                <= low <= high <= stamp(end['ended']) and stop['batches'] == batches[gpu], 'GPU window')
        use = [row[index + 1] for row, point in zip(samples, times) if low <= point <= high]
        per_gpu[gpu] = dict(begin=workstation(low + offset), end=workstation(high + offset), seconds=high - low,
                            batches=batches[gpu], samples=len(use), idle_pct=100 * use.count(0) / len(use),
                            mean_busy_pct=mean(use))
    active = [value for row, point in zip(samples, times) if released <= point <= stamp(end['ended']) for value in row[1:]]
    full = [value for row in samples for value in row[1:]]
    return dict(clock_bracket_s=[before, pool, after], offset_s=offset, uncertainty_s=(after - before) / 2,
                dispatch=workstation(released + offset), per_gpu=per_gpu, samples=len(times),
                use_sha256=sha((directory / 'use.jsonl').read_bytes()), suite_s=stamp(end['ended']) - released,
                including_locks_s=stamp(end['ended']) - stamp(start['started']), mean_busy_pct=mean(active),
                idle_pct=100 * active.count(0) / len(active), including_locks_idle_pct=100 * full.count(0) / len(full))


def ledger(directory, start, freeze, label=None):
    entries = list(map(parse, (directory / 'ledger.jsonl').read_bytes().splitlines()))
    workers = [item for item in entries if item['kind'] != 'pool-sample']
    require(len(workers) == 2 * len(start['gpus']), 'unexpected ptq entries')
    if start['lane'] != 'dp':
        label = label or 'perfwave9-' + start['lane'] + '-' + start['mode']
        require(entries[0]['kind'] == entries[-1]['kind'] == 'pool-sample' and
                all(item['tranche'] == label for item in entries),
                'missing bracket')
    for gpu in start['gpus']:
        begin, end = [item for item in workers if item['gpu'] == str(gpu)]
        metadata([begin['meta'], end['meta']])
        require(begin['kind'] == 'timed-start' and end['kind'] == 'timed-exit' and end['returncode'] == 0 and
                all(begin[key] == end[key] == value for key, value in dict(commit=start['commit'],
                    prediction=freeze.relative_to(ROOT.parent).as_posix(), sha256=start['freeze']).items()),
                'unverified ptq launch')
    return entries


def collect(directory):
    start = parse((directory / 'start.json').read_bytes())
    end = parse((directory / 'end.json').read_bytes())
    metadata([start['before'], end['after']])
    pin, lane, mode, gpus = (start[key] for key in ('commit', 'lane', 'mode', 'gpus'))
    require(mode in MODES[lane] and mode != 'trial' and start['initial'] == end['codes'] == [0] * len(gpus)
            and len(gpus) == len(set(gpus)) and start['committed'] == git('log', '-1', '--format=%cI', pin),
            'incomplete workers')
    timed = mode != 'gate'
    jobs_path, prices_path, freeze_path = filenames(lane)
    discovery = lane == 'inline' and not timed and pin == INLINE_DISCOVERY
    if discovery:
        jobs_path = OUT / 'inline-jobs.json'
    jobs_bytes = verified(jobs_path, pin)
    config = parse(jobs_bytes)
    panel_sha = PANELS[lane.upper() if lane in BLIND_LANES else 'AB']
    if lane == 'inline':
        panel_sha = INLINE_BOUND
        registration = verified(OUT / 'inline-plan.json', pin)
        require(sha(registration) == panel_sha and config['jobs'].keys() == parse(registration)['cases'].keys(),
                'unregistered GA3 jobs')
    if lane in BLIND_LANES:
        require(sha(verified(OUT / f'{lane}-plan.json', pin)) == panel_sha and
                sha(verified(OUT / f'{lane}-commitment.json', pin)) == start['commitment_sha256'], 'unregistered frame')
        if timed:
            require(sha(verified(OUT / f'release-{lane}.json', pin)) == start['release_sha256'], 'unreleased frame')
        else:
            require(start['freeze'] is start['release_sha256'] is None and not (directory / 'use.jsonl').stat().st_size,
                    'unexpected telemetry in blind gate')
    require(config['plan_sha256'] == panel_sha and config['price_sha256'] == start['prices'] ==
            sha(verified(prices_path, pin)) and (config['blocks'], config['warm'], config['hot']) == (BLOCKS, WARM, HOT),
            'registration changed')
    jobs = config['jobs']
    entries = []
    selected = set()
    if timed:
        body = verified(freeze_path, pin)
        freeze = parse(body)
        staged = {path: sha(subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{path}'], cwd=ROOT))
                  for path in freeze['staged']}
        require(start['freeze'] == sha(body) and staged == freeze['staged'], 'not frozen')
        jobs = {case: jobs[case] for case in freeze['admit'][mode]}
        require(all(job['tranche'] == mode for job in jobs.values()), 'wrong tranche')
        if mode in COHORTS:
            selected = set(freeze['replicate'])
            require(selected == jobs.keys() & set(parse((OUT / f'{lane}-commitment.json').read_bytes())['replicate']),
                    'replication subset drift')
        entries = ledger(directory, start, freeze_path)
    require(len(jobs) == start['jobs'], 'schedule size')
    shards = partition(jobs, gpus)
    repeated = {gpu: repeat_shard(shard, selected) for gpu, shard in shards.items()}
    replicas = {}
    rows, manifest, devices = {}, {}, set()
    counts = Counter()
    files = sorted(directory.glob('gpu*-*.json'))
    require(all(len(files) == len(list(directory.glob('gpu*-*.' + ext))) for ext in ('out', 'err')), 'batch count')
    for path in files:
        batch = parse(path.read_bytes())
        gpu = batch['gpu']
        cases = batch['cases']
        replicate = batch.get('replicate', False)
        require(isinstance(replicate, bool) and (not replicate or mode in COHORTS), 'unplanned replica')
        subset = (repeated if replicate else shards)[gpu][batch['release']]
        require(path.stem == f'gpu{gpu}-{counts[gpu]:04}' and cases == subset[:len(cases)] and cases,
                f'wrong batch {path.stem}')
        attempted, completed = batch['attempted'], batch['completed']
        if discovery and batch['returncode'] == 1:
            require(attempted and completed == attempted[:-1] and attempted == cases[:len(attempted)],
                    'incomplete refusal')
        else:
            require(cases == completed == attempted and batch['returncode'] == 0, f'unresolved batch {path.stem}')
        del subset[:len(attempted)]
        counts[gpu] += 1
        output = path.with_suffix('.out').read_bytes()
        require(sha(output) == batch['stdout_sha256'] and not path.with_suffix('.err').read_bytes() and
                batch['stderr_sha256'] == sha(b''), 'transcript drift')
        lines = iter(output.decode().splitlines())
        device = next(lines)
        require(device.startswith('DEVICE gfx942 304 ') and len(device.split()) == 6, 'wrong device')
        devices.add(device)
        detail = manifest[path.stem] = dict(stdout=sha(output), sha256=sha(path.read_bytes()))
        if lane in BLIND_LANES and not timed:
            require('started' not in batch and 'finished' not in batch, 'blind batch cannot include timestamps')
        else:
            detail.update(started=batch['started'], finished=batch['finished'])
        if mode in COHORTS:
            detail.update(replicate=replicate)
        target = replicas if replicate else rows
        for case in attempted:
            require(case not in target, 'duplicate case')
            item = validate(lines, jobs[case], timed) if case in completed else rejected_before_gate(lines, jobs[case])
            target[case] = dict(gpu=gpu, batch=path.stem, **item)
        require(not list(lines), 'trailing transcript')
    require(rows.keys() == jobs.keys() and len(devices) == 1, 'incomplete sample')
    result = dict(schema='perfwave9/evidence/1', jobs_sha256=sha(jobs_bytes), start=start, end=end, device=devices.pop(),
                  ledger=entries, batches=manifest, rows=rows)
    if discovery:
        result['discovery'] = 'Untimed first attempt; superseded in full. Not an admission gate.'
    if mode in COHORTS:
        require(replicas.keys() == selected and all(rows[case]['gpu'] == replica['gpu'] and not replica['failed']
                and replica['pairs'].keys() == rows[case]['pairs'].keys() for case, replica in replicas.items()),
                'unmatched replica')
        last = max(stamp(batch['finished']) for batch in manifest.values() if not batch['replicate'])
        first = min(stamp(batch['started']) for batch in manifest.values() if batch['replicate'])
        require(last <= first, 'replication overlapped primary')
        result.update(replicates=replicas)
    if timed or lane not in BLIND_LANES:
        result.update(windows=windows(directory, start, end, counts))
    if mode == 'D':
        first = min(stamp(batch['started']) for batch in manifest.values())
        require(first + result['windows']['offset_s'] + result['windows']['uncertainty_s'] < D_DEADLINE.timestamp(),
                'D began after cutoff')
    if lane == 'inline':
        require(stamp(end['ended']) + result['windows']['offset_s'] + result['windows']['uncertainty_s']
                < INLINE_DEADLINE.timestamp(), 'inline ended after cutoff')
    return result


def trace_path(lane, mode):
    return OUT / f'{lane}-{mode}.json'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    evidence = collect(args.directory)
    rows, window = evidence['rows'], evidence.get('windows')
    raw = compact(evidence)
    print(sha(raw), len(raw), 'cases', len(rows), 'arms', sum(len(row['gates']) for row in rows.values()),
          'failed', Counter(arm for row in rows.values() for arm in row['failed']),
          'pairs', sum(len(row['pairs']) for row in rows.values()),
          'replicas', sum(len(row['pairs']) for row in evidence.get('replicates', {}).values()))
    if window:
        print('seconds', round(window['suite_s'], 2), 'idle', round(window['idle_pct'], 2))
    require(len(raw) < 5_000_000 and (not window or math.isfinite(window['idle_pct'])), 'oversized evidence or telemetry')
    mode = 'refusal' if 'discovery' in evidence else evidence['start']['mode']
    save(trace_path(evidence['start']['lane'], mode), raw, args.write)

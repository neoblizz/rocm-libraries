#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.audit RUN_DIR (verify private pool outputs on CPU)."""

import argparse
from collections import Counter
from datetime import datetime
import math
from pathlib import Path

from ga3_10.contract import FROZEN, JOBS, MANIFEST
from ga3_10.frame import PARTS
from graph_origami.evidence import parse, require, sha, unique, verified
from perfwave9 import trace, worker


def preamble(lines, job, mode, copy):
    case, arms, pairs = trace.decode(job['command'])
    require(len(arms) == 4 and not pairs, 'not the four paired arms')
    trace.expect(lines, 'CASE ' + case)
    for arm, (identity, space, launches, mask) in arms.items():
        require(mask == 3 and len(launches) == 1, 'not strict inline')
        for item in ('ARM ' + arm, 'PICK ' + identity, 'BIND ' + identity, f'SPACE {arm} {space}'):
            trace.expect(lines, item)
    if mode != 'profile':
        trace.expect(lines, f"OBSERVER {copy['copy']} {2 + int('fast' in copy['sites'])}")
    witnesses = []
    for pattern in range(4):
        for arm in sorted(arms):
            if not pattern:
                trace.expect(lines, arms[arm][2][0])
            result = trace.validate_gate(next(lines), arm, pattern, 3)
            require(len(result) == 2 and result[0] == 8, 'failed original gate')
            if mode != 'profile':
                trace.expect(lines, f'COPY {arm} {pattern} 8 {result[1]} 8 {result[1]}')
            witnesses.append(result[1])
    return list(arms), witnesses


def transcript(folder, jobs, copies, receipt):
    mode = receipt['mode']
    lines = iter((folder / 'stdout').read_text().splitlines())
    trace.expect(lines, 'DEVICE gfx942 304 70226015 70226015 2100000')
    trace.expect(lines, 'WALL 100000')
    for case in receipt['cases']:
        job = jobs[case]
        arms, witnesses = preamble(lines, job, mode, copies[case])
        samples = []
        if mode == 'events':
            for block in range(8):
                for slot in range(8):
                    tag, number, position, side, original, observer, size, digest = next(lines).split()
                    index = (block + min(slot, 7 - slot)) % 4
                    require((tag, int(number), int(position), side) == ('EVENT', block, slot, arms[index])
                            and int(size) == PARTS[index] * job['tiles'] * 128
                            and all(0 < float(value) < 1.e6 for value in (original, observer)), 'slot mismatch')
                    samples.append((block, slot, PARTS[index], float(original), float(observer), int(size), digest))
        for arm in sorted(arms):
            trace.expect(lines, f"CALLS {arm} {32 if mode == 'profile' else 8} 0")
        trace.expect(lines, 'END ' + case)
        yield case, witnesses, samples
    require(next(lines, None) is None, 'extra stdout')


def times(value):
    return datetime.fromisoformat(value).timestamp()


def check_meta(meta):
    require(meta['skus'] == ['M3000100'] * 8 and meta['power_cap_w'] == [750] * 8
            and len(meta['clocks'].split(';')) == 16, 'not the primary pool')


def audit(folder):
    root = folder / 'result'
    start, end = (parse((root / name).read_bytes()) for name in ('start.json', 'end.json'))
    revision, mode, gpus = start['commit'], start['mode'], start['gpus']
    for boundary in (start, end):
        check_meta(boundary['meta'])
    freeze = verified(FROZEN, revision)
    record = parse(freeze)
    require(all(sha(verified(name, revision)) == value for name, value in record['staged'].items()), 'changed input')
    require(sha(freeze) == start['freeze'] and set(gpus) <= set(record['assignment'])
            and end['status'] == [0] * len(gpus) and not any(start['use'][gpu] for gpu in gpus)
            and times(end['ended']) + 53 < times(record['cutoff']), 'invalid run envelope')
    jobs = parse(verified(JOBS, revision))['jobs']
    copies = parse(verified(MANIFEST, revision))
    if mode == 'pilot':
        jobs = {case: jobs[case] for case in record['pilots']}
    require(len(jobs) == start['jobs'], 'population mismatch')
    ledger = list(map(parse, (folder / 'ledger.jsonl').read_bytes().splitlines()))
    launches = unique((int(item['gpu']), item) for item in ledger if item['kind'] == 'timed-start')
    exits = unique((int(item['gpu']), item) for item in ledger if item['kind'] == 'timed-exit')
    require(set(launches) == set(gpus) == set(exits), 'missing worker')
    for gpu in gpus:
        begin, finish = launches[gpu], exits[gpu]
        check_meta(begin['meta'])
        require(begin['commit'] == revision and begin['sha256'] == start['freeze'] and finish['returncode'] == 0
                and all(begin[field] == finish[field] for field in ('started', 'meta', 'sha256', 'commit', 'tranche')),
                'unbound ptq capture')
    ready = max(times(parse((root / f'ready-{gpu}.json').read_bytes())['time']) for gpu in gpus)
    barriers = [times(parse((root / f'primary-{gpu}.json').read_bytes())['time']) for gpu in gpus] if mode == 'events' else []
    shards = worker.partition(jobs, gpus)
    batches = {}
    for gpu, shard in shards.items():
        index = 0
        for repeat in ([False, True] if mode == 'events' else [False]):
            if repeat:
                shard = worker.repeat_shard(shard, set(record['replicas']))
            for release, group in sorted(shard.items()):
                for offset in range(0, len(group), 16):
                    cases = group[offset:offset + 16]
                    for capture in (['events', 'profile'] if mode == 'pilot' else [mode]):
                        path = root / f'{capture}-{gpu}-{index:03}'
                        receipt = parse((path / 'receipt.json').read_bytes())
                        commands = ''.join(jobs[case]['command'] + '\n' for case in cases).encode('ascii')
                        require(receipt['cases'] == cases and receipt['release'] == release and receipt['gpu'] == gpu
                                and receipt['status'] == 0 and receipt['mode'] == capture and receipt['repeated'] == repeat
                                and receipt['input_sha256'] == sha(commands) and ready <= times(receipt['started'])
                                < times(receipt['ended']) <= times(exits[gpu]['time'])
                                and (not repeat or max(barriers) <= times(receipt['started'])), 'unbound batch')
                        require(all(worker.digest(path / name) == value for name, value in receipt['hashes'].items()),
                                'capture digest mismatch')
                        batches[path] = receipt
                    index += 1
    require(set(batches) == {path.parent for path in root.glob('*/receipt.json')}, 'unexpected batch')
    use = [list(map(int, line.split()[1:])) for line in (root / 'use.jsonl').read_text().splitlines()]
    require(use and all(len(row) == 8 and min(row) >= 0 and max(row) <= 100 for row in use), 'invalid utilization')
    seconds = times(end['ended']) - times(start['time'])
    require(math.isfinite(seconds) and seconds > 0, 'invalid wall interval')
    summary = dict(start=start, end=end, batches=len(batches), elapsed_s=seconds,
                   idle_pct=100 * sum(row[gpu] == 0 for row in use for gpu in gpus) / (len(use) * len(gpus)),
                   samples=len(use), ledger_sha256=worker.digest(folder / 'ledger.jsonl'),
                   receipts={path.name: worker.digest(path / 'receipt.json') for path in batches})
    return jobs, copies, batches, summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    jobs, copies, batches, summary = audit(parser.parse_args().directory)
    counts = Counter()
    for path, receipt in batches.items():
        for case, witnesses, samples in transcript(path, jobs, copies, receipt):
            counts[receipt['mode'], receipt['repeated']] += 1
    print(counts, 'seconds', summary['elapsed_s'], 'idle %', summary['idle_pct'])

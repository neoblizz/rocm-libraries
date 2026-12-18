#!/usr/bin/env python3
"""Usage: tools/sk11/cpu.sh audit gate|timed REVISION [--write --ledger]. Verify the whole worker transcript."""

import argparse
from collections import Counter
from datetime import datetime
from statistics import mean

from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9 import trace, worker
from perfwave9.panel import compact, save
from sk11 import census, controller, jobs


TIMED = census.OUT / 'timed.json'


def read(path):
    return parse(path.read_bytes())


def metadata(value):
    require(value['sku'] == 'M3000100' and value['skus'] == ['M3000100'] * 8 and value['power_cap_w'] == [750] * 8
            and all(value['clocks'].count(f'GPU[{gpu}] : {clock} clock level:') == 1 for gpu in jobs.DEVICES
                    for clock in ('sclk', 'mclk')), 'missing clocks, wrong SKU or power cap')


def traces(folder, assignments, timed):
    captures, batches, devices = {}, {}, set()
    expected = {f'gpu{gpu}-{index:04}' for gpu in jobs.DEVICES for index in range(4)}
    for suffix in ('json', 'out', 'err'):
        require({path.stem for path in folder.glob(f'gpu*-*.{suffix}')} == expected, 'extra or partial batch')
    for gpu, shard in worker.partition(assignments, jobs.DEVICES).items():
        for index, (layout, cases) in enumerate(sorted(shard.items())):
            name = f'gpu{gpu}-{index:04}'
            receipt = folder / (name + '.json')
            record = read(receipt)
            raw = receipt.with_suffix('.out').read_bytes()
            require(record['returncode'] == 0 and not record['replicate'] and record['gpu'] == gpu and
                    record['release'] == layout and record['cases'] == record['attempted'] == record['completed'] == cases
                    and record['stdout_sha256'] == sha(raw) and record['stderr_sha256'] == sha(b'')
                    and not receipt.with_suffix('.err').read_bytes(), 'incomplete or rejected worker output')
            lines = iter(raw.decode().splitlines())
            devices.add(next(lines))
            batches[name] = dict(sha256=worker.digest(receipt), **record)
            for case in cases:
                job = assignments[case]
                value = trace.validate(lines, job, timed)
                gates = value['gates']
                require(not value['failed'] and set(gates) == {'S', 'T', 'A'} and gates['S'] == gates['A']
                        and gates['S'][0] == gates['T'][0] and all(entry[0] == 8 for arm in gates.values() for entry in arm)
                        and set(value['pairs']) == ({'ST', 'SA'} if timed else set()) and case not in captures,
                        'bitwise, duplicate-axis, repeat, finite or pair failure')
                captures[case] = dict(gpu=gpu, kind=job['kind'], batch=name, **value)
            require(next(lines, None) is None, 'unplanned transcript')
    require(captures.keys() == assignments.keys() and len(devices) == 1, 'missing case or inconsistent runtime')
    device, = devices
    require(device.startswith('DEVICE gfx942 304 ') and len(device.split()) == 6, 'wrong target')
    return dict(cases=captures, batches=batches, device=device)


def ledger(folder, pin, seal):
    raw = (folder.parent / 'polymorphic-tensile/orchestration/ledger/ledger.jsonl').read_bytes()
    rows = list(map(parse, raw.splitlines()))
    require(all(row['tranche'] == 'sk11-timed' and row['kind'] in ('timed-start', 'timed-exit', 'pool-sample')
                for row in rows), 'unexpected tranche')
    for gpu in jobs.DEVICES:
        pair = [row for row in rows if row.get('gpu') == str(gpu)]
        require([row['kind'] for row in pair] == ['timed-start', 'timed-exit'] and pair[1]['returncode'] == 0
                and all(row['commit'] == pin and row['sha256'] == seal for row in pair), 'wrong ptq guard')
        metadata(pair[0]['meta'])
    require(sum(row['kind'] == 'pool-sample' for row in rows) >= 2, 'missing samples')
    return dict(sha256=sha(raw), records=rows)


def verify(mode, revision):
    timed = mode == 'timed'
    pin = git('rev-parse', revision)
    folder = census.DATA / f'{mode}-{pin}' / 'result'
    start, end = read(folder / 'start.json'), read(folder / 'end.json')
    inputs = parse(verified(jobs.JOBS, pin))
    seal = sha(verified(controller.FREEZE, pin)) if timed else None
    require(start['commit'] == pin and start['gpus'] == jobs.DEVICES and start['jobs'] == 64
            and start['mode'] == mode and start['lane'] == 'sk11' and start['jobs_sha256'] == sha(compact(inputs))
            and start['staged'] == controller.pins() and start['freeze'] == seal and end['codes'] == [0] * 8
            and start['initial'] == [0] * 8 and [item['free'] for item in start['checks'][-3:]] == [jobs.DEVICES] * 3,
            'different stage, preflight or exits')
    metadata(start['before'])
    metadata(end['after'])
    release = read(folder / 'release.json')['started']
    locks = {}
    for gpu in jobs.DEVICES:
        ready = read(folder / f'ready{gpu}.json')
        done = read(folder / f'exit{gpu}.json')
        require(ready['gpu'] == done['gpu'] == gpu and ready['kfd_idle'] and done['batches'] == 4
                and start['started'] <= ready['ready'] <= release <= done['started'] <= done['finished'] <= end['ended'],
                'incomplete barrier')
        locks[str(gpu)] = dict(ready=ready['ready'], started=done['started'], finished=done['finished'])
    usage = (folder / 'use.jsonl').read_bytes()
    samples = list(map(parse, usage.splitlines()))
    require(samples and all(len(row) == 9 and all(0 <= value <= 100 for value in row[1:]) for row in samples),
            'incomplete direct samples')
    span = (datetime.fromisoformat(end['ended']) - datetime.fromisoformat(start['started'])).total_seconds()
    active = [sample for sample in samples if release <= sample[0] <= max(row['finished'] for row in locks.values())]
    require(active and 0 < span < 248, 'outside window')
    availability = dict(unknown=sum(row['free'] is None for row in start['checks']),
                        before_wait=Counter(''.join(map(str, row['free'])) for row in start['checks'] if row['free'] is not None),
                        samples=len(samples), direct_sha256=sha(usage), seconds=span, during_work=len(active),
                        direct_idle_fraction=mean(value == 0 for sample in active for value in sample[1:]))
    receipt = dict(schema=f'sk11/{mode}/1', passed=True, jobs_sha256=start['jobs_sha256'], staged=start['staged'],
                   start=start, release=release, locks=locks, end=end, availability=availability,
                   **traces(folder, inputs['jobs'], timed))
    if timed:
        receipt['ptq'] = ledger(folder, pin, seal)
        gate = parse(verified(controller.GATE, pin))
        require(gate['passed'] and gate['staged'] == receipt['staged'] and gate['device'] == receipt['device']
                and all(row['gates'] == gate['cases'][case]['gates'] and row['gpu'] == gate['cases'][case]['gpu']
                        for case, row in receipt['cases'].items()), 'gate changed under timing')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['gate', 'timed'])
    parser.add_argument('revision')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    receipt = verify(args.mode, args.revision)
    target = TIMED if args.mode == 'timed' else controller.GATE
    save(target, compact(receipt), args.write)
    print(worker.digest(target), receipt['device'], len(receipt['cases']), receipt['availability'])
    if args.ledger:
        census.ledger(args.mode, target, 'K3 approved exposed full-panel verification', commit=receipt['start']['commit'],
                      cases=len(receipt['cases']), device=receipt['device'], meta=receipt['start']['before'])


if __name__ == '__main__':
    main()

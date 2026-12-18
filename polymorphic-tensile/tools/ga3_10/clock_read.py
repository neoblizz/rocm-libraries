#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.clock_read RUN_ID (audit CLI counters and gate transcripts)."""

import argparse
from collections import Counter
import csv
import gzip
from itertools import groupby
from statistics import mean, median

from busyrate9 import gemm, meter
from ga3_10.clock_run import DATA, METRICS, JOBS
from graph_origami.evidence import parse, require, sha, unique, verified
from perfwave9 import trace, worker


PIN = '756321674ec0570d7723d6b37d4ac0aa42d8fd4d'
FLOOR = 262144


def csv_rows(path):
    with gzip.open(path, 'rt', newline='') as stream:
        reader = csv.reader(stream)
        fields = next(reader)
        require(fields[1:5] == ['Dispatch_Id', 'Agent_Id', 'Queue_Id', 'Process_Id'] and
                fields[6:10] == ['Grid_Size', 'Kernel_Id', 'Kernel_Name', 'Workgroup_Size'] and
                fields[15:] == ['Counter_Name', 'Counter_Value', 'Start_Timestamp', 'End_Timestamp'], 'CSV format')
        seen = set()
        for index, records in groupby(reader, key=lambda row: int(row[1])):
            batch = list(records)
            header = batch[0]
            require(index not in seen and all(len(row) == len(fields) and row[:15] == header[:15] and
                    row[17:] == header[17:] for row in batch), 'mixed dispatch fields')
            seen.add(index)
            values = unique((row[15], float(row[16])) for row in batch)
            require(values.keys() == METRICS.keys() and all(value.is_integer() and value >= 0
                    for value in values.values()), 'incomplete XCD panel')
            grbm, busy, waves = [[int(values[f'PT_{key}_{die}']) for die in range(8)] for key in 'GBW']
            start, end = map(int, header[17:])
            grid, width = int(header[6]), int(header[9])
            require(end > start > 0 and grid >= width > 0 and grid % width == 0, 'invalid duration or grid')
            yield dict(id=index, agent=header[2], queue=int(header[3]), kernel=int(header[7]), groups=grid // width,
                       width=width, start=start, end=end, duration_ns=end - start, grbm=grbm, busy=busy,
                       waves=waves, cu=[int(values['PT_DUTY'])])


def capture(directory, gpu, case, payload):
    folder = directory / f'{gpu}-{case}'
    receipt = parse((folder / 'receipt.json').read_bytes())
    require(receipt['status'] == 0 and receipt['case'] == case and receipt['gpu'] == gpu and
            receipt['input_sha256'] == sha(payload) and receipt['started'] < receipt['ended'] and
            all(worker.digest(folder / name) == digest for name, digest in receipt['hashes'].items()),
            'corrupt or unbound capture')
    rows = sorted(csv_rows(folder / 'pmc.gz'), key=lambda row: row['id'])
    lines = iter((folder / 'stdout').read_text().splitlines())
    return receipt, rows, lines


def raw_ok(item):
    return (sum(item['waves']) == item['groups'] * (item['width'] // 64) and sum(item['cu']) > 0
            and all(0 <= active <= total and total > 0 for active, total in zip(item['busy'], item['grbm'], strict=True)))


def calibrate(directory, gpu):
    receipt, rows, lines = capture(directory, gpu, 'control', b'')
    trace.expect(lines, meter.DEVICE + ' 100000 1')
    counts = Counter(row['kernel'] for row in rows)
    kernels = [kernel for kernel, count in counts.items() if count == 7 * 4 * 4 * 34]
    require(len(kernels) == 1, 'control launch count')
    series = [row for row in rows if row['kernel'] == kernels[0]]
    meter.validate_order(series)
    records = []
    for position in range(112):
        block, step = divmod(position, 16)
        loops = meter.LOOPS[step % 4]
        groups = meter.GROUPS[(step // 4 + block) % 4]
        batch = series[position * 34:(position + 1) * 34]
        item = batch[-1]
        require(all(row['groups'] == groups and row['width'] == 256 for row in batch), 'invalid control dispatch')
        item.update(stamp=next(lines), block=block, loops=loops)
        records.append(item)
    trace.expect(lines, 'END')
    require(not list(lines), 'unexpected control output')
    return dict(receipt=receipt, **instrument(records))


def instrument(records):
    require(len(records) == 112, 'incomplete controls')
    exceptions = []
    for position, item in enumerate(records):
        block, step = divmod(position, 16)
        require(item['block'] == block and item['groups'] == meter.GROUPS[(step // 4 + block) % 4]
                and item['loops'] == meter.LOOPS[step % 4] and item['width'] == 256
                and item['end'] - item['start'] == item['duration_ns'] > 0, 'control mismatch')
        fields = item['stamp'].split()
        require(len(fields) == 25 and fields[0] == 'STAMP', 'invalid clock probe')
        counts, cycles, ticks = [list(map(int, fields[index::3])) for index in (1, 2, 3)]
        expected = [count * 4 for count in counts]
        require(sum(counts) == item['groups'] and min(counts + cycles + ticks) > 0, 'invalid stamp')
        if item['waves'] != expected:
            require(item['loops'] == 1024 and sum(item['cu']) > 0 and
                    all(0 <= busy <= total and total > 0 for busy, total in zip(item['busy'], item['grbm'], strict=True)),
                    'invalid offset control or busy counts')
            exceptions.append(dict(position=position, block=block, groups=item['groups'], loops=item['loops'],
                                   observed=item['waves'], expected=expected, kind='control wave mismatch'))
            item['direct_ghz'] = sum(cycles) * .1 / sum(ticks)
        else:
            require(raw_ok(item), 'invalid control counters')
            meter.stamp(item['stamp'], item, 100000)
    offsets = list(map(median, zip(*(item['surplus'] for item in records if item['loops'] in (16, 64)), strict=True)))
    for item in records:
        corrected = [value - offset for value, offset in zip(item['grbm'], offsets, strict=True)]
        item.update(positive=min(corrected) > 0, ghz=mean(corrected) / item['duration_ns'],
                    duty=sum(item['cu']) / (304 * mean(corrected)) if min(corrected) > 0 else None)
    checks = []
    for groups in meter.GROUPS:
        samples = [item for item in records if item['loops'] == 1024 and item['groups'] == groups]
        clock_error = median(abs(item['ghz'] / item['direct_ghz'] - 1) for item in samples)
        duty_error = median(abs(item['duty'] - groups / 304) if item['positive'] else 1 for item in samples)
        passed = len(samples) == 7 and all(item['positive'] for item in samples) and clock_error <= .05 and duty_error <= .05
        checks.append(dict(groups=groups, n=len(samples), clock_error=clock_error, duty_error=duty_error, passed=passed))
    return dict(offsets=offsets, validation=checks, supported=all(item['passed'] for item in checks),
                exceptions=exceptions, records=records)


def witness(lines, job):
    case, arms, pairs = trace.decode(job['command'])
    require(pairs == ['ST'] and list(arms) == ['S', 'T'], 'wrong contrast')
    trace.expect(lines, meter.DEVICE)
    trace.expect(lines, 'CASE ' + case)
    for arm, (identity, space, launches, mask) in arms.items():
        require(mask == 3 and len(launches) == 1, 'not protected GA3')
        for text in ('ARM ' + arm, 'PICK ' + identity, 'BIND ' + identity, f'SPACE {arm} {space}'):
            trace.expect(lines, text)
    for pattern in range(4):
        for arm in 'ST':
            if not pattern:
                trace.expect(lines, arms[arm][2][0])
            gate = trace.validate_gate(next(lines), arm, pattern, 3)
            require(gate[0] == 8 and gate == job['gates'][arm][pattern], 'G fingerprint drift')
    trace.expect(lines, 'PAIR ST')
    return {arm: list(map(int, arms[arm][2][0].split()[5:])) for arm in arms}


def exposures(directory, case, gpu, job, control):
    receipt, rows, lines = capture(directory, gpu, case, (job['command'] + '\n').encode('ascii'))
    grids = witness(lines, job)
    series = rows[-396:]
    require(len(series) == 396 and len({row['kernel'] for row in series}) == 1, 'mixed main launches')
    meter.validate_order(series)
    gate_grid = [[row['groups'], row['width']] for row in rows[:-396] if row['kernel'] == series[0]['kernel']]
    require(gate_grid == [grids[arm] for arm in 'SSTT' * 4], 'gate dispatch sequence drift')
    visits = []
    for position in range(12):
        block, slot = divmod(position, 2)
        arm = 'ST'[slot ^ (block % 2)]
        fields = next(lines).split()
        require(fields[:-1] == ['CLOCK', str(block), str(slot), str(int(arm == 'T')), str(8 + 33 * (block + 1)), '0']
                and 0 < float(fields[-1]) < 1e10, 'incorrect counted visit')
        batch = series[33 * position:33 * (position + 1)]
        require(all([row['groups'], row['width']] == grids[arm] for row in batch), 'grid or workgroup drift')
        item = batch[-1]
        item.update(event_ns=float(fields[-1]), arm=arm, block=block)
        reasons = [] if control['supported'] else ['instrument']
        if raw_ok(item):
            values = meter.rates(item, control['offsets'])
            item.update(values)
            reasons.extend(gemm.classify(values, FLOOR))
        else:
            reasons.append('waves' if sum(item['waves']) != item['groups'] * (item['width'] // 64) else 'counters')
        visits.append(dict(item, refusals=reasons))
    for arm in 'ST':
        trace.expect(lines, 'CALLS ' + arm + ' 206 0')
    trace.expect(lines, 'END ' + case)
    require(not list(lines), 'unexpected output')
    return dict(case=case, gpu=gpu, receipt=receipt, visits=visits)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run')
    folder = DATA / parser.parse_args().run / 'result'
    jobs = parse(verified(JOBS, PIN))['jobs']
    for device in parse((folder / 'start.json').read_bytes())['gpus']:
        checks = calibrate(folder, device)
        print(device, checks['supported'], 'mean H', mean(checks['offsets']), checks['validation'])
        for name in sorted(folder.glob(f'{device}-pw10-*')):
            identity = name.name.split('-', 1)[1]
            result = exposures(folder, identity, device, jobs[identity], checks)
            print(identity, 'refusals', Counter(reason for item in result['visits'] for reason in item['refusals']))

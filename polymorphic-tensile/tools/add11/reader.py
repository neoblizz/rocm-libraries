"""Usage: imported by add11.attribution; validate ptq, packet, fingerprint and dispatch transcripts."""

from collections import Counter
import csv
from datetime import datetime
import gzip
from itertools import groupby
from statistics import mean

from busyrate9 import meter
from graph_origami.evidence import ROOT, git, parse, require, sha, unique, verified
from perfwave9 import trace, worker


def csv_rows(path, metrics):
    with gzip.open(path, 'rt', newline='') as stream:
        reader = csv.reader(stream, strict=True)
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
            require(values.keys() == set(metrics) and all(value.is_integer() and value >= 0
                    for value in values.values()), 'incomplete counter panel')
            start, end = map(int, header[17:])
            grid, width = int(header[6]), int(header[9])
            require(end > start > 0 and grid >= width > 0 and grid % width == 0, 'invalid duration or grid')
            yield dict(id=index, agent=header[2], queue=int(header[3]), kernel=int(header[7]), groups=grid // width,
                       width=width, start=start, end=end, counts=[int(values[name]) for name in metrics])


def read_case(directory, gpu, case, job, metrics):
    folder = directory / f'{gpu}-{case}'
    proof = (folder / 'receipt.json').read_bytes()
    receipt = parse(proof)
    payload = (job['command'] + '\n').encode('ascii') if job else b''
    require(receipt['case'] == case and receipt['gpu'] == gpu and receipt['input_sha256'] == sha(payload)
            and not receipt['status'] and receipt['hashes'] == {path.name: worker.digest(path)
                for path in folder.iterdir() if path.is_file() and path.name != 'receipt.json'}, 'receipt mismatch')
    lines = iter((folder / 'stdout').read_text().splitlines())
    trace.expect(lines, meter.DEVICE)
    rows = sorted(csv_rows(folder / 'pmc.gz', metrics), key=lambda row: row['id']) if metrics else []
    return sha(proof), lines, rows


def witness(lines, job):
    case, arms, pairs = trace.decode(job['command'])
    require(pairs == ['ST'] and list(arms) == ['S', 'T'], 'wrong contrast')
    trace.expect(lines, 'CASE ' + case)
    for arm, (identity, space, launches, mask) in arms.items():
        require(mask == 3 and len(launches) in (1, 2), 'not protected')
        for text in ('ARM ' + arm, 'PICK ' + identity, 'BIND ' + identity, f'SPACE {arm} {space}'):
            trace.expect(lines, text)
    for pattern in range(4):
        for arm in 'ST':
            if not pattern:
                for packet in arms[arm][2]:
                    trace.expect(lines, packet)
            gate = trace.validate_gate(next(lines), arm, pattern, 3)
            require(gate[0] == 8 and gate == job['gates'][arm][pattern], 'fingerprint drift')
    trace.expect(lines, 'PAIR ST')
    return {arm: [tuple(map(int, packet.split()[5:])) for packet in item[2]] for arm, item in arms.items()}


def geometry(item):
    return item['groups'], item['width']


def valid_waves(item):
    return item['width'] % 64 == 0 and item['counts'][0] == item['groups'] * (item['width'] // 64)


def visits(lines, rows, case, grids):
    length = 30 * sum(map(len, grids.values()))
    tail = rows[-length:]
    require(len(tail) == length, 'truncated tail')
    meter.validate_order(tail)
    calls = Counter(S=8, T=8)
    order = iter(tail)
    roles, samples, invalid = {}, [], []
    for block in range(6):
        pair = {}
        for slot in range(2):
            edit = slot ^ (block % 2)
            arm = 'ST'[edit]
            calls[arm] += 5
            post = calls[arm] if len(grids[arm]) == 2 else 0
            trace.expect(lines, f'COUNT {block} {slot} {edit} {calls[arm]} {post}')
            for trial in range(5):
                for stage, grid in enumerate(grids[arm]):
                    item = next(order)
                    require(geometry(item) == grid and roles.setdefault(stage, item['kernel']) == item['kernel'],
                            'serialized dispatch order or geometry')
                    if trial == 4:
                        if not valid_waves(item):
                            invalid.append([block, arm, stage, item['counts'][0], grid[0] * (grid[1] // 64)])
                        pair[arm + ('p' if stage else '')] = [*item['counts'][1:], item['end'] - item['start']]
        samples.append(pair)
    require(next(order, None) is None and len(set(roles.values())) == len(roles), 'ambiguous roles')
    gates = [geometry(item) for item in rows[:-length] if item['kernel'] in roles.values()]
    require(gates == [grid for arm in 'SSTT' * 4 for grid in grids[arm]], 'gate dispatch sequence')
    for arm in 'ST':
        trace.expect(lines, f'CALLS {arm} 38 {38 if len(grids[arm]) == 2 else 0}')
    trace.expect(lines, 'END ' + case)
    require(next(lines, None) is None, 'trailing transcript')
    return samples, invalid


def stamps(name):
    return datetime.fromisoformat(name).timestamp()


def freeze_order(start, forecast_pin):
    pin = start['commit']
    git('merge-base', '--is-ancestor', forecast_pin, pin)
    require(stamps(git('log', '-1', '--format=%cI', forecast_pin)) <= stamps(start['started']), 'late forecast')
    lead = stamps(start['committed']) - stamps(start['started'])
    if lead > 0:
        clocks = (ROOT / 'graph/add11/pool-clock.tsv').read_text().splitlines()
        lower_bounds = [float(local) - float(pool) for local, pool, _ in (line.split() for line in clocks)]
        require(start['mode'] == 'part01' and pin == 'd41ffb900e666f01e58eff119f0e2282d853fa84'
                and len(lower_bounds) == 3 and lead < min(lower_bounds), 'unexplained clock lead')
    return lead


def audit(directory, frozen, jobs, mode, cases, label, forecast_pin):
    start = parse((directory / 'start.json').read_bytes())
    end = parse((directory / 'end.json').read_bytes())
    pin, gpus = start['commit'], start['gpus']
    require(start['freeze'] == sha(verified(frozen, pin)) and start['lane'] == 'add11' and start['mode'] == mode
            and start['initial'] == end['codes'] == [0] * len(gpus) and not start['hold']
            and len(gpus) == len(set(gpus)) and start['committed'] == git('log', '-1', '--format=%cI', pin)
            and start['jobs'] == len(cases), 'missing locked snapshot or freeze')
    lead = freeze_order(start, forecast_pin)
    trace.metadata([start['before'], end['after']])
    records = trace.ledger(directory, start, frozen, label)
    release = parse((directory / 'release.json').read_bytes())['started']
    duration = stamps(end['ended']) - stamps(start['started'])
    require(0 < duration <= 600, 'suite budget')
    for gpu in gpus:
        ready = parse((directory / f'ready{gpu}.json').read_bytes())['time']
        done = parse((directory / f'done{gpu}.json').read_bytes())
        require(stamps(start['started']) <= stamps(ready) <= stamps(release) <= stamps(done['time'])
                <= stamps(end['ended']), 'release barrier')
        trace.metadata([done['meta']])
    samples = list(map(parse, (directory / 'use.jsonl').read_bytes().splitlines()))
    require(all(len(row) == len(gpus) + 1 and all(0 <= value <= 100 for value in row[1:]) for row in samples)
            and all(stamps(left[0]) < stamps(right[0]) for left, right in zip(samples, samples[1:])), 'usage')
    assignment = worker.partition({case: jobs[case] for case in cases}, gpus)
    metadata = dict(start=start, end=end, release=release, elapsed_s=duration, usage_samples=len(samples),
                    local_commit_minus_pool_start_s=lead,
                    zero_use_fraction=mean(value == 0 for row in samples for value in row[1:]),
                    mean_use_pct=mean(value for row in samples for value in row[1:]),
                    ledger_sha256=worker.digest(directory / 'ledger.jsonl'), ledger_rows=len(records))
    return metadata, {case: gpu for gpu, releases in assignment.items() for group in releases.values() for case in group}

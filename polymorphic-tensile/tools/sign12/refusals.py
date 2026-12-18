"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.refusals [--write]. Wave integrity only, never a salvage score."""

import argparse

from add11 import reader
from graph_origami.evidence import encode, parse, publish, require, sha, verified
from perfwave9 import trace
from sign12 import counters, f1


def mismatches(folder, cases, jobs, metrics):
    from sweep12p.dispatch import attribute

    errors, receipts = [], []
    for case in cases:
        capture = folder / case
        receipt = parse((capture / 'receipt.json').read_bytes())
        path = capture / 'pmc.gz'
        job = jobs[case]
        require(receipt['pmc'] == sha(path.read_bytes()) and receipt['case'] == case
                and receipt['packet'] == job['packets_sha256'], 'changed capture')
        receipts.append(receipt['pmc'])
        rows = sorted(reader.csv_rows(path, metrics), key=lambda row: row['id'])
        _, arms, _ = trace.decode(job['command'])
        expected = [(arm, post, tuple(map(int, packet.split()[5:]))) for _ in range(4)
                    for arm in 'ST' for _ in range(2) for post, packet in enumerate(arms[arm][2])]
        require(len(expected) == 16 and all(post == 0 for _, post, _ in expected), 'expected inline main only')
        try:
            attribute(rows, expected, metrics)
        except ValueError as error:
            require(str(error) == 'wave mismatch', 'non-wave failure')
            subsets = [[row for row in rows if row['kernel'] == kernel] for kernel in {row['kernel'] for row in rows}]
            chosen, = [batch for batch in subsets if list(map(reader.geometry, batch)) == [item[2] for item in expected]]
            for row, (arm, _, (grid, width)) in zip(chosen, expected, strict=True):
                if not reader.valid_waves(row):
                    errors.append(dict(case=case, dispatch=row['id'], arm=arm, observed=row['counts'][0],
                                       expected=grid * (width // 64), pmc=receipt['pmc']))
    return dict(dispatches=16 * len(cases), errors=errors, hashes=sha(encode(receipts)))


def report():
    f1.instrument(f1.STAGE / 'pinned')
    forecast = verified(f1.FREEZE, 'HEAD')
    spec = parse(forecast)
    ledger = counters.LEDGER.read_bytes()
    result = parse((counters.OUT / 'counter-result.json').read_bytes())
    require(sha(forecast) == result['forecast'] and sha(ledger) in result['evidence'].values(), 'changed G1a result')
    raw = verified(f1.JOBS, spec['evidence']['pin'])
    roster = spec['panels']['SG']
    require(sha(raw) == roster['jobs'], 'wrong SG jobs')
    jobs = parse(raw)['jobs']
    failures = {}
    for group in f1.GROUPS:
        require('rejected' in result['measured_delta'][group], 'not a refused group')
        chunks, windows = [], []
        for offset in f1.OFFSETS:
            folder = f1.HERE / f'f1-SG-{group}-{offset}'
            start, end = [parse((folder / (name + '.json')).read_bytes()) for name in ('start', 'end')]
            windows.append(dict(start=start, end=end))
            cases = roster['cases'][offset:offset + 32]
            require(start['jobs'] == len(cases) and start['freeze'] == sha(forecast) and start['exposed']
                    and start['commit'] == start['publication']['revision'], 'wrong schedule')
            chunks.append(mismatches(folder, cases, jobs, spec['metrics'][group]))
        require(any(chunk['errors'] for chunk in chunks), 'missing refusal reason')
        failures[group] = dict(chunks=chunks, telemetry=counters.telemetry(spec, group, windows, ledger))
    return dict(schema='sign12/integrity/1', forecast=sha(forecast), failures=failures, scores=None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record = report()
    publish(counters.OUT / 'integrity.json', encode(record), args.write)
    for group, values in record['failures'].items():
        print(group, [error for chunk in values['chunks'] for error in chunk['errors']])
        print([item['seconds'] for item in values['telemetry']])

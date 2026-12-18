"""Usage: tools/cover11/cpu.sh python3 -B -m model12.calibration PROBE_PIN [--write]."""

import argparse
from collections import Counter
from datetime import datetime
from math import isfinite
from statistics import mean, median, stdev

from busyrate9 import meter
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from model12 import probe


LEDGER = ROOT / 'orchestration/ledger/model12-probe.jsonl'
RATES = probe.OUT / 'service.json'
RESULT = ROOT / 'graph/edits/codex-model12-calibration.json'


def sequence(mode):
    require(mode in probe.MODES, 'unexpected primitive')
    helper = mode == 'helper'
    grids = probe.GROUPS if helper else probe.GRIDS
    levels = probe.PLANES if helper else (64, 256)
    for visit in range(probe.REPS):
        for width in ((1, 2) if helper else probe.THREADS):
            for step in range(len(grids)):
                for index in range(len(levels)):
                    yield visit, width, grids[(step + visit) % len(grids)], levels[(index + visit) % len(levels)]


def visits(mode, lines):
    require(lines[0] == meter.DEVICE and lines[-1] == 'END', 'incomplete run or device mismatch')
    data = {}
    for key, line in zip(sequence(mode), lines[1:-1], strict=True):
        fields = line.split()
        require(fields[0] == 'VISIT' and tuple(map(int, fields[1:5])) == key and key not in data,
                'roster or order drift')
        hot = list(map(float, fields[5:]))
        require(len(hot) == probe.HOT and all(isfinite(value) and value > 0 for value in hot), 'bad event')
        data[key] = probe.REF * mean(hot)
    return data


def lane(mode, data, width, groups, work):
    service, deltas = [], []
    for visit in range(probe.REPS):
        cost = data[visit, width, groups, work]
        reference = data[visit, width, groups, 4 if mode == 'helper' else 64]
        if mode == 'helper':
            service.append(cost)
        else:
            service.append((cost - reference) / 192 / (16 if mode == 'matrix' else 128 * width))
        deltas.append(100 * (cost / reference - 1))
    center = median(service)
    require(isfinite(center) and center > 0, 'nonpositive median service; abort')
    return dict(median=center, sd=stdev(service), mad=median(abs(value - center) for value in service),
                minimum=min(service), maximum=max(service), median_delta_pct=median(deltas))


def estimate(runs):
    require(set(runs) == set(probe.DEVICES), 'need exactly two lanes')
    for device in runs:
        require(set(runs[device]) == set(probe.MODES), 'missing primitive')
    rates, evidence = {}, {}
    for mode in probe.MODES:
        traces = {gpu: visits(mode, runs[gpu][mode]) for gpu in probe.DEVICES}
        cells = sorted({(width, groups, work) for _, width, groups, work in sequence(mode)
                        if mode == 'helper' or work == 256})
        rates[mode], evidence[mode] = [], []
        for width, groups, work in cells:
            address = (dict(vw=width, groups=groups, parts=work) if mode == 'helper'
                       else dict(threads=width, grid=groups))
            lanes = {gpu: lane(mode, data, width, groups, work) for gpu, data in traces.items()}
            centers = [row['median'] for row in lanes.values()]
            rates[mode].append(dict(address, cycles=median(centers)))
            evidence[mode].append(dict(address, lanes=lanes,
                                       lane_difference_pct=100 * (max(centers) - min(centers)) / median(centers),
                                       median_delta_pct=median(row['median_delta_pct'] for row in lanes.values())))
    return rates, evidence


def archive(pin):
    frozen = verified(probe.PLAN, pin)
    contract = parse(frozen)
    registry = parse(git('show', f'{pin}:polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(registry[probe.PLAN.relative_to(ROOT.parent).as_posix()]['sha256'] == sha(frozen)
            and all(sha(verified(name, pin)) == digest for name, digest in contract['staged'].items()),
            'changed frozen plan or acquisition code')
    raw = LEDGER.read_bytes()
    records = [parse(line) for line in raw.splitlines()]
    samples = [row for row in records if row['kind'] == 'pool-sample']
    kinds = Counter(row['kind'] for row in records)
    require(kinds == {'busyrate9-pool': 1, 'timed-start': 2, 'busyrate9-capture': 6, 'busyrate9-shard': 2,
                      'timed-exit': 2, 'busyrate9-pool-end': 1, 'pool-sample': len(samples)} and len(samples) >= 2,
            'incomplete run')
    first, last = records[0], records[-1]
    seconds = (datetime.fromisoformat(last['ended']) - datetime.fromisoformat(first['started'])).total_seconds()
    require(first['kind'] == 'busyrate9-pool' and first['commit'] == pin and first['sha256'] == sha(frozen)
            and datetime.fromisoformat(first['started']).timestamp() > int(git('show', '-s', '--format=%ct', pin))
            and last['kind'] == 'busyrate9-pool-end' and last['codes'] == [0, 0] and 0 < seconds < 560,
            'wrong freeze, order or time budget')
    runs, hardware = {}, {}
    for gpu in probe.DEVICES:
        rows = [row for row in records if row.get('gpu') == gpu]
        require([item['kind'] for item in rows] == ['timed-start'] + ['busyrate9-capture'] * 3
                + ['busyrate9-shard', 'timed-exit'], 'missing locked capture')
        start, shard, end = rows[0], rows[-2], rows[-1]
        require(gpu in first['free'] and gpu in last['free'] and start['commit'] == pin
                and start['sha256'] == sha(frozen) and end['returncode'] == 0
                and all(end[key] == value for key, value in start.items() if key not in ('kind', 'time'))
                and samples[0]['time'] <= start['time'] <= end['time'] <= samples[-1]['time']
                and all(row['tranche'] == start['tranche'] for row in samples)
                and first['before'][int(gpu)] == shard['before_use'] == shard['after_use'] == last['after'][int(gpu)] == 0,
                'reservation, order or lock failure')
        for meta in (start['meta'], shard['after_meta']):
            require(meta['power_cap_w'] == [750.] * 8 and meta['skus'] == ['M3000100'] * 8
                    and len(meta['clocks'].split(';')) == 16 and shard['rocm'] == '7.2.0', 'telemetry mismatch')
        hardware[gpu] = dict(before=start['meta'], after=shard['after_meta'], rocm=shard['rocm'])
        runs[gpu] = {}
        previous = first['started']
        for item, expected in zip(rows[1:-2], contract['shards'][gpu], strict=True):
            require(previous < item['started'] < item['ended'] < last['ended'] and item['rc'] == 0
                    and item['id'] == expected['id'] and item['argv_sha256'] == sha(encode(expected['argv']))
                    and item['stderr_sha256'] == sha(b'') and item['stdout_sha256'] == sha(
                        ('\n'.join(item['stdout']) + '\n').encode()), 'wrong capture or failed sentinel')
            runs[gpu][item['id']] = item['stdout']
            previous = item['ended']
    return runs, dict(freeze=pin, probe_sha256=sha(frozen), ledger_sha256=sha(raw), seconds=seconds,
                      hardware=hardware, before_free=first['free'], after_free=last['free'], samples=len(samples))


def replay(pin, write):
    runs, receipt = archive(pin)
    rates, evidence = estimate(runs)
    price = dict(schema='model12/service/1', freeze=pin, ledger_sha256=receipt['ledger_sha256'], rates=rates,
                 units=dict(matrix='cycles / MFMA per wave', stage='cycles / byte per workgroup',
                            helper='cycles / dispatch including one launch'))
    proof = parse(verified(probe.PROOF, pin))
    proof.update(schema='model12/calibration/1', receipt=receipt, measured_delta=evidence,
                 rates_sha256=sha(encode(price)), limits='Synthetic rates only; not held-out GEMM data or physical bounds.')
    publish(RATES, encode(price), write)
    publish(RESULT, encode(proof), write)
    for mode, rows in evidence.items():
        print(mode, 'cells', len(rows), 'max lane difference %', max(row['lane_difference_pct'] for row in rows),
              'max relative SD %', 100 * max(lane['sd'] / lane['median'] for row in rows for lane in row['lanes'].values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    replay(args.pin, args.write)

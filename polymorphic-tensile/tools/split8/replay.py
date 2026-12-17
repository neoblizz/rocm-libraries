#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m split8.replay. Check the published run on CPU only."""

import re

from graph_origami.evidence import ROOT, encode, git, parse, require, sha, unique, verified
from split8.archive import PIN, RAW, RAW_HASH
from split8.protocol import FREEZE, GPUS, OUT, PLAN, command, helper, packets, plan
from split8.stage import REGISTRY
from split8.trace import verify
from splitx.protocol import timestamp
from splitx.score import finite, paired


ARCHIVE = '776601a9376d317e0446a786854eac89074bb6a8'
PREDICTION = FREEZE.relative_to(ROOT.parent).as_posix()


def clocks(meta):
    require(meta['power_cap_w'] == [750] * len(GPUS) and meta['sku'] == 'M3000100'
            and meta['skus'] == [meta['sku']] * len(GPUS), 'power cap or SKU')
    fields = re.findall(r'GPU\[(\d+)\] : ([sm]clk) clock level: \w+: \(([1-9]\d*)Mhz\)', meta['clocks'])
    require([(int(index), name) for index, name, _ in fields] ==
            [(gpu, name) for gpu in GPUS for name in ('sclk', 'mclk')], 'missing clocks')
    return [int(value) for _, _, value in fields]


def audit(records, pool, shards, probe):
    begin, *events, end = records
    devices = list(map(str, GPUS))
    require(begin['kind'] == 'split8-pool' and end['kind'] == 'split8-pool-end'
            and begin['commit'] == pool['commit'] == PIN and begin['sha256'] == pool['freeze_sha256']
            and begin['before'] == end['after'] == [0] * len(GPUS) and end['free'] == devices
            and set(shards) == set(devices) and pool['exit'] == 1, 'pool boundaries')
    for snapshot in pool['snapshots'].values():
        require(snapshot['idle'] == devices and not snapshot['processes'], 'busy boundary')
        clocks(snapshot['meta'])
    require(all(str(item['gpu']) in shards for item in events) and len(end['codes']) == len(GPUS), 'unknown GPU')
    starts, post = {}, {}
    for gpu in GPUS:
        key = str(gpu)
        start, *work, exit_record = [item for item in events if str(item['gpu']) == key]
        require(start['kind'] == 'timed-start' and start['commit'] == PIN and start['prediction'] == PREDICTION
                and start['sha256'] == begin['sha256'] and exit_record == dict(start, kind='timed-exit',
                time=exit_record['time'], returncode=end['codes'][gpu]), 'unpaired ptq lock')
        starts[key] = clocks(start['meta'])[gpu * 2:gpu * 2 + 2]
        previous = timestamp(start['meta']['time'])
        require(timestamp(begin['started']) <= previous <= timestamp(end['ended']), 'lock outside pool window')
        if gpu in pool['failed_preflight']:
            require(end['codes'][gpu] == 1 and not work, 'preflight refusal with work')
            continue
        *cases, receipt = work
        require(end['codes'][gpu] == 0 and receipt['kind'] == 'split8-shard' and receipt['probe'] == probe
                and receipt['rocm'] == '7.2.0' and 0 <= receipt['after_use'] <= 100
                and receipt['cases'] == shards[key] == [item['id'] for item in cases], 'incomplete shard')
        for item in cases:
            require(item['kind'] == 'split8-case' and item['gpu'] == gpu and item['rc'] == 0
                    and previous <= timestamp(item['started']) < timestamp(item['ended']), 'bad case or order')
            previous = timestamp(item['ended'])
        require(previous < timestamp(receipt['after_meta']['time']) <= timestamp(end['ended']), 'postflight order')
        post[key] = dict(use_pct=receipt['after_use'], clocks_mhz=clocks(receipt['after_meta'])[gpu * 2:gpu * 2 + 2])
    reads = [value for _, values in end['samples'] for value in values]
    require(len(reads) == len(GPUS) * len(end['samples']) and all(0 <= value <= 100 for value in reads), 'load')
    return dict(before_mhz=starts, post=post, zero_samples=reads.count(0), samples=len(reads),
                elapsed_s=timestamp(end['ended']) - timestamp(begin['started']))


def check_prediction(frame, row, forecast):
    require(all(row[key] == forecast[key] for key in ('uid', 'body', 'symbol', 'problem', 'base', 'edit'))
            and forecast['changed'] == ['GSU'] and forecast['packets'] == packets(frame, row)
            and forecast['argv_sha256'] == sha(encode(command(frame, row, 'measure'))), 'wrong forecast or packet')
    prices = forecast['delta_pct']
    require(set(prices) == {'ext', 'fixup', 'stock', 'zero'} and prices['zero'] == prices['stock'] == 0
            and all(finite(value) and value > -100 for value in prices.values()), 'invalid price')
    for method in ('ext', 'fixup', 'stock'):
        before, after = (forecast[side]['cycles'][method] for side in ('before', 'after'))
        require(before > 0 and after > 0 and after - before == forecast['delta_cycles'][method]
                and prices[method] == 100 * (after - before) / before, 'changed cycle delta')
    require(forecast['sign'] == {key: (value > 0) - (value < 0) for key, value in prices.items()}
            and forecast['sign']['ext'] == forecast['natural_sign'] == (1 if row['natural'] == 1 else -1),
            'different sign or automatic split vote')
    return prices


def replay():
    frame = plan()
    freeze = verified(FREEZE, PIN)
    frozen = parse(freeze)
    registry = parse(git('show', f'{PIN}:{ROOT.name}/{REGISTRY}'))[PREDICTION]
    raw = verified(RAW, ARCHIVE)
    pool = parse(verified(OUT / 'pool.json', ARCHIVE))
    peer = parse(verified(OUT / 'peer.json', ARCHIVE))
    require(sha(raw) == RAW_HASH == pool['ledger_sha256'] and frozen['plan_sha256'] == PLAN
            and registry['sha256'] == sha(freeze) == pool['freeze_sha256'] == peer['freeze_sha256']
            and not any(peer['overlaps'].values()) and pool['baseline_commit'] == pool['candidate_commit']
            == frame['host'], 'wrong capture or exposure')
    for path, digest in frozen['staged'].items():
        require(sha(verified(path, PIN)) == digest, 'worker drift: ' + path)
    order = parse((OUT / 'wave2.json').read_bytes())['eligible']
    panel = unique((row['id'], row) for row in frame['rows'] if row['id'] in order)
    assignment = unique((case, int(gpu)) for gpu, cases in frozen['shards'].items() for case in cases)
    require(list(panel) == order and panel.keys() == frozen['forecasts'].keys() == assignment.keys()
            and len(panel) == peer['eligible'] == 57 and all(len({row[key] for row in panel.values()}) == len(panel)
            for key in ('uid', 'body', 'symbol', 'problem')), 'not the registered body order')
    records = list(map(parse, raw.splitlines()))
    probe = parse((OUT / 'cpu.json').read_bytes())['build']['probe']
    run = audit(records, pool, frozen['shards'], probe)
    cases = unique((item['id'], (line, item)) for line, item in enumerate(records, 1) if item['kind'] == 'split8-case')
    require(cases.keys() == {case for case, gpu in assignment.items() if gpu not in pool['failed_preflight']},
            'missing case or unplanned launch')
    rows = []
    for case, row in panel.items():
        forecast = frozen['forecasts'][case]
        result = {key: row[key] for key in ('id', 'uid', 'index', 'body', 'macro', 'release', 'layout', 'size_class',
                                            'problem', 'fill', 'natural', 'tiles', 'slots', 'parts', 'edit')}
        result.update(dtype=row['cell']['dtype'], gpu=assignment[case], allocation_bytes=row['padded'],
                      helper=helper(row), prices=check_prediction(frame, row, forecast), observed=None,
                      refusal='preflight: GPU load or bus mapping' if case not in cases else None)
        rows.append(result)
        if case not in cases:
            continue
        line, record = cases[case]
        require(record['argv_sha256'] == forecast['argv_sha256'] and record['gpu'] == assignment[case], 'wrong run')
        trace = verify(frame, row, record)
        require(trace['refusal'] is None and trace['device']['runtime'] == trace['device']['driver'] == 70226015,
                'unexpected refusal or runtime')
        result.update(raw_line=line, device=trace['device'], post_use_pct=run['post'][str(record['gpu'])]['use_pct'],
                      **paired(trace['blocks'], trace['host']))
    return frozen, rows, run


if __name__ == '__main__':
    _, results, info = replay()
    print(sum(not row['refusal'] for row in results), 'gated transcripts verified of', len(results), 'frozen')
    print(info)

#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_post.py [RESULT_COMMIT] (CPU only, synthetic post probe)."""

from collections import defaultdict
from datetime import datetime, timedelta
import json
from math import isclose
from statistics import median
import struct
import sys

from review9_dp import DATA, blob, load, packets, require, sha


def main(commit=None):
    frozen = '2f85540ebba'
    path = 'graph/busyrate9/post.json'
    raw = blob(frozen, path)
    plan = json.loads(raw)
    require(sha(raw) == json.loads(blob(frozen, 'orchestration/ledger/frozen.json'))[
        'polymorphic-tensile/' + path]['sha256'], 'probe not sealed')
    require(sha(blob(frozen, 'tools/busyrate9/post.cpp')) == plan['files']['post.cpp'], 'source')
    frame, prices, jobs = load('ca39d019f5b')
    rows = {row['id']: row for row in frame['rows']}
    design = plan['design']
    require(design['peer_packets'] == prices['packets_sha256'], 'packet set')
    images = packets(DATA / 'packed.tsv', prices, jobs)
    helpers = defaultdict(set)
    for (case, arm, post), item in images.items():
        if post:
            parts = struct.unpack_from('<I', item[6], 100)[0]
            require(parts == struct.unpack_from('<I', images[case, arm, 0][6], 4)[0] & 0x3fff, case)
            helpers[rows[case]['out'], (parts - 1).bit_length()].add(item[5])
    ledger = (blob(commit, 'orchestration/ledger/busyrate9-post.jsonl') if commit else
              (DATA.parent / 'codex-busyrate9/post.jsonl').read_bytes())
    logs = list(map(json.loads, ledger.splitlines()))
    require(logs[0]['sha256'] == sha(raw) and logs[0]['commit'].startswith(frozen) and
            logs[-1]['codes'] == [0] * 8, 'probe envelope')
    print(sha(raw), datetime.fromisoformat(logs[0]['started']) + timedelta(seconds=51.5))
    measurements = defaultdict(dict)
    for record in logs:
        if record['kind'] in ('timed-start', 'busyrate9-shard'):
            meta = record.get('meta', record.get('after_meta'))
            require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], 'SKU')
        if 'stdout' not in record:
            continue
        gpu, out = record['gpu'], record['id']
        require(sha(('\n'.join(record['stdout']) + '\n').encode()) == record['stdout_sha256'] and
                record['stderr_sha256'] == sha(b'') and record['rc'] == 0, out)
        lines = iter(record['stdout'])
        require(next(lines).startswith('DEVICE gfx942 304 '), 'device')
        for parts in range(2, 9):
            slot = design['slots'][out][str(parts)]
            require(helpers[out, (parts - 1).bit_length()] == {slot['symbol']} and
                    next(lines) == f"BIND {parts} {out} {slot['symbol']}", 'helper')
            for ordinal in range(42):
                block, step = divmod(ordinal, 6)
                index = (block + step) % 6
                scale = (1, 4, 16, 32, 64, 128)[index]
                groups = scale * 256 // parts
                packet = bytearray(128)
                struct.pack_into('<8I', packet, 0, 3, 0, 4, 0, 3, 0, 5, 0)
                struct.pack_into('<f', packet, 40, 1.)
                for offset in (60, 68, 76):
                    struct.pack_into('<II', packet, offset, 1024, groups * 1024)
                struct.pack_into('<4I', packet, 88, 1024, groups, 1, parts)
                *fields, event = next(lines).split()
                require(fields == list(map(str, ('POST', block, scale, parts, groups, sha(packet)))) and
                        sha(packet) == slot['levels'][index]['sha256'] and 0 < float(event) < 1e6, fields)
                measurements[out, str(parts), index].setdefault(gpu, []).append(float(event))
        require(next(lines) == 'END' and next(lines, None) is None, out)
    require(len(measurements) == 126, 'grid')
    prices = json.loads(blob(commit, 'graph/busyrate9/post-rates.json'))['slots'] if commit else None
    errors = []
    for (out, parts, index), samples in measurements.items():
        require(len(samples) == 8 and all(len(values) == 7 for values in samples.values()), 'replication')
        observed = median(map(median, samples.values()))
        if prices:
            require(isclose(prices[out][parts]['levels'][index]['event_us']['median'], observed), 'profile')
        errors.append(design['slots'][out][parts]['levels'][index]['incremental_us'] - observed)
    print('knots', len(errors), 'signed/absolute error us', median(errors), median(map(abs, errors)))


if __name__ == '__main__':
    main(*sys.argv[1:])

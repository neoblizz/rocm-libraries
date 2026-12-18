#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_e1.py [prefix_pairs] (read-only; defaults to all 272)."""

from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import struct
import sys

from review9_clock import blob, require, sha


def arguments(expected, captured, positions, aliases):
    normalized = bytearray.fromhex(captured)
    expected = bytes.fromhex(expected)
    for position in positions:
        offset = 4 * position
        role, = struct.unpack_from('<Q', expected, offset)
        address, = struct.unpack_from('<Q', normalized, offset)
        require(1 <= role <= 10 and address > 10 and aliases.setdefault(role, address) == address,
                'pointer or alias mismatch')
        struct.pack_into('<Q', normalized, offset, role)
    require(len(set(aliases.values())) == len(aliases) and normalized == expected, 'ABI mismatch')
    return sha(normalized)


def stages(job, arm, capture):
    records = [record for record in job['records'] if record[1] == arm]
    split = job['natural'] if arm == 'S' else job['parts']
    require(len(records) == 1 + int(split > 1 and job['ga'] == 2), 'helper count')
    slots = 0 if job['wire'] == 'x3f' else 4 if job['scale_cd'] else 2
    main = [8, 10, 18, 20, *range(26, 26 + 2 * slots, 2), 28 + 2 * slots]
    if job['ga'] == 3:
        main.extend([35 + 2 * slots, 37 + 2 * slots])
    aliases = {}
    for index, (record, line) in enumerate(zip(records, capture.decode().splitlines(), strict=True)):
        filename, symbol, shape, raw, workspace = line.split('\t')
        name = Path(filename).name
        require(filename.endswith(f"/{job['directory']}/inputs/{job['release']}/{name}"), 'release path')
        require(record[:5] == [job['case'], arm, str(job['natural']), str(split), str(index)] and
                workspace == record[5], 'packet identity')
        groups, width = map(int, record[6:8])
        require(shape == f'{groups * width} 1 1 {width} 1 1 0 0', 'launch shape')
        digest = sha(symbol.encode())
        if index:
            require(symbol == record[8], 'helper symbol')
            image = job['helpers'][name]
            positions = range(0, 8 + 2 * slots, 2)
        else:
            require(digest == record[8] and name == job['main'], 'main image or symbol')
            image = job['image']
            positions = main
        yield dict(args=arguments(record[9], raw, positions, aliases), image=image, symbol=digest,
                   launch=shape, workspace=int(workspace))


def window(folder, start):
    times = []
    for prefix in ('before', 'after'):
        record = json.loads((folder / f'{prefix}-{start}.json').read_bytes(), strict=False)
        require(record['power_cap_w'] == [750] * 8 and record['sku'] == 'M3000100', 'power or device')
        for clock in ('mclk', 'sclk'):
            samples = re.findall(rf'GPU\[(\d+)\]\s+: {clock} clock level: [^;]*\((\d+)Mhz\)', record['clocks'])
            require(sorted(int(bus) for bus, _ in samples) == list(range(8)) and
                    all(int(mhz) > 0 for _, mhz in samples), 'clock samples')
        times.append(datetime.fromisoformat(record['time']))
    require(times[0] <= times[1], 'reversed chunk')
    return times


def audit(count):
    root = Path.home() / 'pt-data/codex-sweep12p'
    data = (root / 'e1.json').read_bytes()
    require(sha(data) == 'fa78ef9ea7c0a9e200c15d81f40addf54d434dd7550c259cde1bdacbf13432bb', 'payload')
    jobs = json.loads(data)
    sample = json.loads(blob('41b7cf0ad45', 'graph/codex-sweep12p/e1-sample.json'))['sample']
    require(0 < count <= len(jobs) == len(sample) == 272 and
            [job['case'] for job in jobs] == sorted({job['case'] for job in jobs}) and
            all(job == dict(job, **row) for job, row in zip(jobs, sample, strict=True)), 'sample')
    folder = root / 'e1-gate'
    raw = (folder / 'audit.jsonl').read_bytes().splitlines(keepends=True)
    require(2 * count <= len(raw) <= 544 and count % 16 == 0, 'capture count')
    totals = Counter()
    last = None
    for start in range(0, count, 16):
        begin, end = window(folder, start)
        require(last is None or last <= begin, 'overlapping chunks')
        last = end
        log = (folder / f'chunk-{start}.log').read_text().splitlines()
        require(len(log) == 32, 'incomplete chunk')
        for offset, line in enumerate(log):
            index = start + offset // 2
            job, arm = jobs[index], 'ST'[offset % 2]
            case = job['case']
            receipt = json.loads(raw[2 * start + offset])
            expected = dict(case=case, index=index, gpu=0, arm=arm)
            require(receipt == dict(receipt, **expected) and line.startswith(f'{case} {arm} '), 'capture order')
            if 'refusal' in receipt:
                totals['refused arms'] += 1
                continue
            require(line == f'{case} {arm} 76 True', 'not an untimed witness')
            capture = (folder / f'{case}-{arm}').read_bytes()
            launches = list(stages(job, arm, capture))
            require(receipt == dict(expected, stages=launches, capture=sha(capture)), 'receipt')
            totals['matched arms'] += 1
            totals['helpers'] += len(launches) - 1
    print(count, sha(b''.join(raw[:2 * count])), dict(totals))


if __name__ == '__main__':
    audit(int(sys.argv[1]) if len(sys.argv) > 1 else 272)

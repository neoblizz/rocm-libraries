#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_e1.py [prefix_pairs|freeze|failures|pilot|timed N] (read-only)."""

from collections import Counter
from datetime import datetime, timedelta
import json
from math import isclose, isfinite
from pathlib import Path
import re
import struct
import sys

from review9_clock import blob, git, require, sha
from review12_cut import pushes


ROOT = Path.home() / 'pt-data/codex-sweep12p'
STEM = 'graph/codex-sweep12p/e1-'
PIN = 'cffb94d4e9c'
SECOND = 'aaa43fca2ac'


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
    data = (ROOT / 'e1.json').read_bytes()
    require(sha(data) == 'fa78ef9ea7c0a9e200c15d81f40addf54d434dd7550c259cde1bdacbf13432bb', 'payload')
    jobs = json.loads(data)
    sample = json.loads(blob('41b7cf0ad45', 'graph/codex-sweep12p/e1-sample.json'))['sample']
    require(0 < count <= len(jobs) == len(sample) == 272 and
            [job['case'] for job in jobs] == sorted({job['case'] for job in jobs}) and
            all(job == dict(job, **row) for job, row in zip(jobs, sample, strict=True)), 'sample')
    folder = ROOT / 'e1-gate'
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
    return jobs, raw


def freeze():
    jobs, receipts = audit(272)
    proof = json.loads((ROOT / 'e1-witness.json').read_bytes())
    publication = proof['publication']
    branch = 'origin/pt/codex-sweep12p'
    revision = git('rev-parse', PIN).decode().strip()
    pushed = pushes(branch)[revision]
    registry = json.loads(blob(PIN, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + STEM + 'freeze.json']
    raw = blob(PIN, STEM + 'freeze.json')
    seal = json.loads(raw)
    require(sha(raw) == proof['sha256'] == registry['sha256'] and publication['revision'] == revision and
            publication['branch'] == branch and datetime.fromisoformat(publication['pushed']) == pushed and
            datetime.fromisoformat(registry['time']) <= datetime.fromisoformat(publication['committed']) <= pushed <=
            datetime.fromisoformat(publication['verified_at']), 'publication')
    require(seal['payload'] == sha((ROOT / 'e1.json').read_bytes()) and seal['gate_sha256'] == sha(b''.join(receipts)) and
            seal['sample'] == sha(blob(PIN, STEM + 'sample.json')) == sha(blob('41b7cf0ad45', STEM + 'sample.json')),
            'sample, jobs or receipts changed')
    require(seal['gpu'] == 0 and seal['rocm'] == '7.2.0' and seal['order'] == ['ST'] * 5 and
            seal['flags'] == ['-j', '4', '-i', '48', '--use_gpu_timer', '1'] and
            [device['gpu'] for device in seal['pci']] == list(range(8)) and
            len({device['bus'] for device in seal['pci']}) == 8 and
            all(device['ids'] == ['0x1002', '0x74a9', '0x00'] for device in seal['pci']), 'machine or protocol')
    require(set(seal['sources']) == {'e1_run.sh', 'e1_time.py', 'e1_trace.cpp', 'e1_stage.py', 'e1_pool.py'},
            'execution sources')
    for name, digest in seal['sources'].items():
        require(sha(blob(PIN, 'tools/sweep12p/' + name)) == digest, name)
    scores = blob(PIN, STEM + 'scorer.sha256').decode().splitlines()
    require(scores == [sha(blob(PIN, path)) + '  ' + path for path in
                       ('tools/sweep12p/e1_score.py', 'bench/remote/fe2_run.py')], 'score pins')
    for name, index in [('before', 0), ('after', 256)]:
        meta = json.loads((ROOT / 'e1-gate' / f'{name}-{index}.json').read_bytes(), strict=False)
        require(meta == seal[name] and datetime.fromisoformat(meta['time']) < pushed, 'gate metadata')
    for index, (row, job) in enumerate(zip(seal['rows'], jobs, strict=True)):
        evidence = {arm: json.loads(receipts[2 * index + slot]) for slot, arm in enumerate('ST')}
        require(row == dict(case=job['case'], flags=job['flags'], admitted=True, witness=evidence) and
                all('stages' in entry for entry in evidence.values()), 'witness drift')
    print('freeze', sha(raw), 'push', pushed.isoformat())
    return seal, pushed


def failures():
    seal, pushed = freeze()
    folder = ROOT / 'e1-timed'
    capture = (folder / 'time.jsonl').read_bytes()
    records = list(map(json.loads, capture.splitlines()))
    require(len(records) == 272 and set(folder.glob('*.log')) ==
            {folder / f'{index:03}-0-S.log' for index in range(272)}, 'incomplete run or extra slots')
    for side in ('before', 'after'):
        require(set(folder.glob(f'{side}-*.json')) == {folder / f'{side}-{index}.json' for index in range(0, 272, 8)},
                'metadata coverage')
    local = [datetime.fromisoformat(line) for line in (ROOT / 'e1time.log').read_text().splitlines()
             if re.fullmatch(r'2026-12-18T\d\d:\d\d:\d\d-08:00', line)]
    require(len(local) == 34 and local == sorted(local) and local[0] >= pushed + timedelta(seconds=60), 'local D13')
    last = pushed + timedelta(seconds=60)
    for index, (record, row) in enumerate(zip(records, seal['rows'], strict=True)):
        if index % 8 == 0:
            low, high = window(folder, index)
            require(high - low <= timedelta(minutes=5), 'chunk time')
        slot, = record['slots']
        raw = (folder / f'{index:03}-0-S.log').read_bytes()
        require(record['index'] == index and record['case'] == row['case'] and record['admitted'] and
                slot['arm'] == 'S' and slot['code'] == 255 and sha(raw) == slot['sha256'] and
                raw == b'Option 1 is not defined.\n', 'unexpected E1 outcome')
        start, begin, end, stop = map(datetime.fromisoformat, [record['start'], slot['start'], slot['end'], record['end']])
        require(max(last, low) <= start <= begin <= end <= stop < high + timedelta(seconds=1), 'slot outside window')
        last = stop
    result = json.loads(blob(SECOND, STEM + 'result.json'))
    require(result['captures'] == sha(capture) and result['refusals'] == {'bench error': 272} and
            result['n'] == 272 and not result['passed'] and result['agree'] == result['gap_n'] == 0 and
            result['median_abs_log_gap'] is None, 'E1 reported outcome')
    for row, record in zip(result['rows'], records, strict=True):
        require(row['slots'] == record['slots'] and row['case'] == record['case'] and not row['agree'] and
                row['refusal'] == 'bench error' and 'gap' not in row, 'E1 scored a refusal')
    print('rejected', len(records), sha(capture), 'first dispatch margins local / pool',
          (local[0] - pushed).total_seconds(), (datetime.fromisoformat(records[0]['start']) - pushed).total_seconds())
    return seal


def pilot():
    parent = failures()
    path = 'graph/codex-sweep12p/e1b-freeze.json'
    raw = blob(SECOND, path)
    proof = json.loads((ROOT / 'e1b-witness.json').read_bytes())
    branch = 'origin/pt/codex-sweep12p'
    revision = git('rev-parse', SECOND).decode().strip()
    pushed = pushes(branch)[revision]
    registry = json.loads(blob(SECOND, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + path]
    require(sha(raw) == proof['sha256'] == registry['sha256'] and proof['publication']['branch'] == branch and
            proof['publication']['revision'] == revision and datetime.fromisoformat(proof['publication']['pushed']) == pushed
            and (ROOT / 'e1b/e1-freeze.json').read_bytes() == raw and
            json.loads((ROOT / 'e1b/e1-witness.json').read_bytes()) == proof, 'E1b publication')
    require(blob(PIN, STEM + 'freeze.json') == blob(SECOND, STEM + 'freeze.json') and
            sha(blob(SECOND, STEM + 'sample.json')) == parent['sample'], 'changed parent')
    pilot_raw = (ROOT / 'e1b-pilot.json').read_bytes()
    witness = json.loads(pilot_raw)
    job = parent['rows'][0]
    flags = parent['flags'][:-1]
    require(set(witness) == {'S', 'T'}, 'pilot arms')
    for arm, entry in witness.items():
        require(entry['code'] == 76 and entry['argv'] == job['flags'][arm] + flags and
                entry['stages'] == job['witness'][arm]['stages'] and re.fullmatch('[0-9a-f]{64}', entry['capture']),
                'different pilot')
    sources = dict(parent['sources'], **{'e1b_run.sh': sha(blob(SECOND, 'tools/sweep12p/e1b_run.sh'))})
    for name, digest in sources.items():
        require(sha(blob(SECOND, 'tools/sweep12p/' + name)) == digest, name)
    for name in ('tools/sweep12p/e1_score.py', 'bench/remote/fe2_run.py', STEM + 'scorer.sha256'):
        require(blob(PIN, name) == blob(SECOND, name), 'changed scorer')
    expected = dict(parent, schema='sweep12p/e1b-freeze/1', panel='E1b', flags=flags, sources=sources,
                    pilot=witness, pilot_sha256=sha(pilot_raw), original=sha(blob(PIN, STEM + 'freeze.json')),
                    scorer=sha(blob(PIN, STEM + 'scorer.sha256')))
    require(json.loads(raw) == expected, 'unauthorized E1b change')
    print('E1b', sha(raw), 'push', pushed.isoformat(), 'pilot', job['case'], sha(pilot_raw))
    return expected, pushed


def client_time(raw, flags, uid):
    def value(flag):
        return flags[flags.index(flag) + 1]

    text = raw.decode()
    for field, expected in [('index', value('--solution_index')), ('UID', uid)]:
        require(re.findall(rf'^\s*--Solution {field}:\s*(\S+)\s*$', text, re.M) == [expected], field)
    header, values = [line.strip() for line in text.splitlines() if line.count(',') >= 8]
    require(header.startswith('[0]:') and text.count('Is supported 1 / Total solutions: 1') == 1,
            'bench result count')
    fields = header[4:].split(',')
    reported = dict(zip(fields, values.split(','), strict=True))
    require(len(fields) == len(reported), 'duplicate column')
    expected = {key: value('--' + key) for key in ('transA', 'transB', 'batch_count', 'alpha', 'beta',
                'a_type', 'b_type', 'c_type', 'd_type', 'compute_type', 'bias_type')}
    rows, cols, depth = (int(value(flag)) for flag in ('-m', '-n', '-k'))
    expected.update(m=rows, n=cols, k=depth, lda=rows if expected['transA'] == 'N' else depth,
                    ldb=depth if expected['transB'] == 'N' else cols, ldc=rows, ldd=rows,
                    stride_a=rows * depth, stride_b=cols * depth, stride_c=rows * cols, stride_d=rows * cols,
                    rotating_buffer=0, flush=0, use_gpu_timer=1, bias_vector=1, activation_type='none',
                    grouped_gemm=0, amaxD=0, swizzle_a=0, swizzle_b=0)
    for key in ('scaleA', 'scaleB', 'scaleC', 'scaleD'):
        expected[key] = value('--' + key) if '--' + key in flags else '0'
    for key, wanted in expected.items():
        require(reported[key] == str(wanted), 'bench field ' + key)
    elapsed, rate, bandwidth = (float(reported[key]) for key in ('us', 'hipblaslt-Gflops', 'hipblaslt-GB/s'))
    require(all(isfinite(number) and number > 0 for number in (elapsed, rate, bandwidth)) and
            isclose(elapsed * rate * 1000, 2 * rows * cols * depth, rel_tol=.01), 'bench units')
    return elapsed


def timed(count):
    seal, pushed = pilot()
    folder = ROOT / 'e1b-timed'
    lines = (folder / 'time.jsonl').read_bytes().splitlines(keepends=True)
    require(0 < count <= len(lines) <= 272 and count % 8 == 0, 'need complete E1b windows')
    sample = json.loads(blob(SECOND, STEM + 'sample.json'))['sample']
    local = [datetime.fromisoformat(line) for line in (ROOT / 'e1btime.log').read_text().splitlines()
             if re.fullmatch(r'2026-12-18T\d\d:\d\d:\d\d-08:00', line)]
    last = pushed + timedelta(seconds=60)
    require(count // 8 <= len(local) <= 34 and local == sorted(local) and local[0] >= last, 'local D13')
    logs, pairs = set(), []
    for index, line in enumerate(lines[:count]):
        if index % 8 == 0:
            low, high = window(folder, index)
            require(high - low <= timedelta(minutes=5), 'long window')
        record, row = json.loads(line), seal['rows'][index]
        require(record['case'] == row['case'] == sample[index]['case'] and record['index'] == index and
                record['admitted'] and 0 < len(record['slots']) <= 10, 'E1b order')
        start = datetime.fromisoformat(record['start'])
        require(start >= max(low, last), 'early or overlapping dispatch')
        last = start
        times = []
        for slot, call in enumerate(record['slots']):
            arm = 'ST'[slot % 2]
            path = folder / f'{index:03}-{slot}-{arm}.log'
            logs.add(path)
            raw = path.read_bytes()
            begin, end = map(datetime.fromisoformat, (call['start'], call['end']))
            require(last <= begin <= end and call['arm'] == arm and sha(raw) == call['sha256'], 'slot drift')
            last = end
            if call['code']:
                require(slot + 1 == len(record['slots']), 'retry after failure')
                break
            times.append(client_time(raw, row['flags'][arm], sample[index]['uid']))
        stop = datetime.fromisoformat(record['end'])
        require(last <= stop < high + timedelta(seconds=1), 'slot outside window')
        last = stop
        pairs.append(times if len(times) == 10 else None)
    require({path for path in folder.glob('*.log') if int(path.name.split('-')[0]) < count} == logs,
            'extra E1b slot')
    first = datetime.fromisoformat(json.loads(lines[0])['start'])
    print('E1b prefix', count, sha(b''.join(lines[:count])), 'slots', len(logs), 'incomplete', pairs.count(None),
          'first dispatch margins local / pool', (local[0] - pushed).total_seconds(), (first - pushed).total_seconds())
    return pairs


if __name__ == '__main__':
    if sys.argv[1:] == ['freeze']:
        freeze()
    elif sys.argv[1:] == ['failures']:
        failures()
    elif sys.argv[1:] == ['pilot']:
        pilot()
    elif sys.argv[1:2] == ['timed']:
        timed(int(sys.argv[2]))
    else:
        audit(int(sys.argv[1]) if len(sys.argv) > 1 else 272)

#!/usr/bin/env python3
"""Usage: python3 tools/demand/probe.py build | run SEALED_SHA INDEX | capture SEALED_SHA DIR | reduce SEALED_SHA DATA_SHA."""

import base64
import collections
import csv
import io
import itertools
from pathlib import Path
import re
import statistics as stats
import subprocess
import sys
import zlib

import guard
from guard import HERE, check, sha, digest, encode, read, write


ROOT = HERE.parents[1]
OUT = ROOT / 'graph/origami/demand'
LOCAL = guard.DATA / 'mi'
PLAN = 'probe-plan.json'
FILE = 'reader.json'
SIZES = (19, 152, 1216)
PITCHES = (4096, 8192, 16384)
BURSTS = (1, 4)
MATH = (0, 32, 384)
CAL = (16384, 262144)
COORDS = list(itertools.product(BURSTS, MATH, range(5)))
COUNTERS = ('SQ_WAVES_sum', 'TCC_HIT_sum', 'TCC_MISS_sum', 'TCC_EA0_RDREQ_sum',
            'TCC_EA0_RDREQ_32B_sum')
SERVICE = ('SQ_WAVES_sum', 'TCC_CYCLE_sum', 'TCC_EA0_RDREQ_LEVEL_sum',
           'TCC_EA0_RDREQ_DRAM_CREDIT_STALL_sum', 'TCC_EA0_RDREQ_sum', 'DEMAND_MAX_RDREQ')
WINDOWS = list(itertools.product(('time', 'profile', 'profile'), SIZES, PITCHES))
INPUTS = ('reader.cpp', 'guard.py', 'probe.py', 'identify.py', 'service.yaml')
SYMBOLS = ('_ZN12_GLOBAL__N_19calibrateEPjjPNS_5TraceE',
           '_ZN12_GLOBAL__N_16readerEPK15HIP_vector_typeIjLj4EEPjjjjjjjjPNS_5TraceE')


def pinned(path, revision):
    name = path.relative_to(ROOT.parent).as_posix()
    raw = path.read_bytes()
    check(subprocess.check_output(['git', 'show', f'{revision}:{name}'], cwd=ROOT) == raw,
          f'unpinned {name}')
    return raw


def revision_time(revision):
    check(re.fullmatch('[0-9a-f]{40}', revision), 'full revision required')
    subprocess.run(['git', 'merge-base', '--is-ancestor', revision, 'origin/pt/codex-demand'],
                   cwd=ROOT, check=True)
    return int(subprocess.check_output(['git', 'log', '-1', '--format=%ct', revision], cwd=ROOT))


def build():
    LOCAL.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    flags = ['--offload-arch=gfx942', '-O3', '-std=c++17']
    subprocess.run(['/opt/rocm/bin/hipcc', *flags, HERE / 'reader.cpp', '-o', 'reader'],
                   check=True, cwd=LOCAL)
    objdump = '/opt/rocm/llvm/bin/llvm-objdump'
    subprocess.run([objdump, '--offloading', 'reader'], cwd=LOCAL, check=True, stdout=subprocess.DEVNULL)
    image = 'reader.0.hipv4-amdgcn-amd-amdhsa--gfx942'
    isa = subprocess.check_output([objdump, '-d', image], cwd=LOCAL).decode('ascii')
    check(tuple(re.findall(r'^[0-9a-f]+ <(.+)>:$', isa, re.M)) == SYMBOLS, 'reader symbols')
    check(isa.count('global_load_dwordx4') == 5 and isa.count('v_fmac_f32') == 192
          and isa.count('HW_REG_XCC_ID') == 2 and isa.count('s_memtime ') == 4
          and isa.count('s_memrealtime ') == 4 and 'scratch_' not in isa, 'unexpected reader ISA')
    trace = [line.split('//')[0].strip() for line in isa.splitlines()
             if 'global_load_' in line or 's_waitcnt vmcnt' in line]
    check([item.split()[0] for item in trace] == ['s_waitcnt', 'global_load_dwordx4']
          + 4 * ['s_waitcnt'] + 4 * ['global_load_dwordx4'], 'unexpected load/wait schedule')
    excerpt = '\n'.join(line for line in isa.splitlines() if re.search(
        r'(<.+>:$|global_load_|s_waitcnt vmcnt|s_mem(time|realtime)|XCC_ID|s_.*branch.*\+0x(10c|3d8)>)', line))
    inventory = (LOCAL / 'inventory.txt').read_bytes()
    lines = [line for line in inventory.decode('ascii').splitlines() if line.startswith('Counter_Name')]
    names = list(dict.fromkeys(lines))
    labels = [line.split(':', 1)[1].strip() for line in names]
    check(all(lines.count(line) == 8 for line in names) and set(COUNTERS + SERVICE[:-1]) <= set(labels),
          'PMC inventory')
    service_inventory = (LOCAL / 'service-inventory.txt').read_bytes()
    check(service_inventory.count(b'Counter_Name        :\tDEMAND_MAX_RDREQ\n') == 8
          and b'DIMENSION_INSTANCE[0:15] DIMENSION_XCC[0:7]' in inventory, 'missing channel max')
    events = [name for name in labels if re.search('MALL|INFINITY|LLC|HBM|UMC|L3_', name, re.I)]
    (OUT / 'counters.txt').write_text('\n'.join(names) + '\n')
    sources = {name: digest(HERE / name) for name in INPUTS}
    sources['gpu-lock.sh'] = digest(ROOT / 'orchestration/gpu-lock.sh')
    result = dict(schema='demand/reader/3', gpu='gfx942', flags=flags, source=sources,
                  reader=digest(LOCAL / 'reader'), image=digest(LOCAL / image),
                  isa=sha(isa.encode()), excerpt=excerpt.splitlines(),
                  inventory_sha256=sha(inventory), list_sha256=digest(OUT / 'counters.txt'),
                  service_inventory_sha256=sha(service_inventory), mall_or_hbm=events,
                  counters=COUNTERS, service=SERVICE, windows=WINDOWS)
    (OUT / PLAN).write_bytes(encode(result))
    print('registration', digest(OUT / PLAN), len(labels), 'counters; MALL/HBM search', events)


def pins(plan, revision, index):
    mode, size, pitch = WINDOWS[index]
    return dict(registration=revision, plan_sha256=sha(encode(plan)), reader_sha256=plan['reader'],
                source_sha256=plan['source']['reader.cpp'], index=index, mode=mode, mib=size,
                pitch=pitch, path='private-reader', repeat_count=9 if mode == 'time' else 1,
                pmc=list(((), COUNTERS, SERVICE)[index // 9]))


def run(revision, index):
    with guard.locked():
        plan = read(HERE / PLAN)
        check(0 <= index < len(WINDOWS) and re.fullmatch('[0-9a-f]{40}', revision), 'index/registration')
        check(encode(WINDOWS) == encode(plan['windows']) and plan['reader'] == digest(HERE / 'reader')
              and set(plan['source']) == {*INPUTS, 'gpu-lock.sh'}
              and all(digest(HERE / name) == pin for name, pin in plan['source'].items()), 'source/image')
        mode, size, pitch = WINDOWS[index]
        target = HERE / f'{index:02}'
        argv = [str(HERE / 'reader'), str(size), str(pitch), mode]
        identity = pins(plan, revision, index)
        if mode == 'profile':
            extra = ['-E', 'service.yaml'] if index >= 18 else []
            argv = ['/opt/rocm/bin/rocprofv3', *extra, '--mangled-kernels', '--pmc', *identity['pmc'],
                    '--output-format', 'csv', '-d',
                    str(target / 'pmc'), '-o', 'frame', '--', *argv]
        guard.run(target, identity, argv, guard.environment())
        print('complete', index, mode)


def unpack(raw, mode, mib, pitch):
    lines = iter(raw.decode('ascii').splitlines())

    def take(prefix, suffix=''):
        match = re.fullmatch(re.escape(prefix) + suffix, next(lines, ''), re.ASCII)
        check(match, 'missing or invalid: ' + prefix)
        return match.groups()

    hardware = list(map(int, take('device gfx942 304', r' ([1-9]\d*)' * 6 + f' {mib} {pitch} {mode}')))
    check(70000000 < hardware[0] < 80000000 and len(hardware) == 6, 'runtime')
    for count in CAL:
        take(f'calibrated-check {count} 77824', r' [0-7]{304}')
    for burst, flops, arm in COORDS:
        take(f'verified {burst} {flops} {arm} 77824', r' [0-7]{304}')
    if mode == 'profile':
        for burst, flops, arm in COORDS:
            take(f'profile {burst} {flops} {arm}', r' [0-7]{912}')

    def timed(prefix, burst):
        value, cycles, ticks, placements = take(prefix,
            r' ((?:0|[1-9]\d*)\.\d{9}) ([1-9]\d*) ([1-9]\d*) ([0-7]{1216})')
        check(0 < float(value) < 1e6, 'invalid event time')
        maps = [placements[start:start+304] for start in range(0, len(placements), 304)]
        groups = [layout.count(str(domain)) for layout in maps for domain in range(8)]
        check(min(groups) > 0, 'missing XCD')
        return dict(us=float(value), mhz=int(cycles) / int(ticks) * hardware[5] / 1000,
                    lo=min(groups), hi=max(groups), mean=sum(groups) / len(groups),
                    kb_per_xcd=[burst * 4 * num for num in groups])

    blocks = []
    for block in range(9 if mode == 'time' else 0):
        clock = collections.defaultdict(list)
        for slot in range(4):
            count = CAL[(block + int(slot in (1, 2))) % 2]
            clock[count].append(timed(f'clock {block} {slot} {count}', 0))
        increment = stats.mean(item['us'] for item in clock[CAL[1]]) - stats.mean(
            item['us'] for item in clock[CAL[0]])
        check(increment > 0, 'non-increasing FMA calibration')
        slots = collections.defaultdict(list)
        for pos in range(6):
            pair = (block + pos) % 6
            burst, flops = BURSTS[pair % 2], MATH[pair // 2]
            for slot in range(10):
                arm = ((slot if slot < 5 else 9 - slot) + block + pos) % 5
                entry = timed(f'slot {block} {burst} {flops} {slot} {arm}', burst)
                slots[burst, flops, arm].append(entry)
        check(len(slots) == 30 and all(len(pair) == 2 for pair in slots.values()), 'missing mirror')
        blocks.append(dict(issue_mhz=4 * (CAL[1] - CAL[0]) / increment, slots=slots))
    take('complete')
    check(next(lines, None) is None and raw.endswith(b'\n'), 'trailing or truncated reader record')
    return hardware, blocks


def profile(raw, counters=COUNTERS):
    columns = ('Dispatch_Id', 'Agent_Id', 'Queue_Id', 'Grid_Size', 'Workgroup_Size', 'Kernel_Name',
               'Counter_Name', 'Counter_Value')
    rows = csv.DictReader(io.StringIO(raw.decode('ascii')), strict=True)
    check(rows.fieldnames and len(set(rows.fieldnames)) == len(rows.fieldnames)
          and set(columns) <= set(rows.fieldnames), 'counter columns')
    calls = collections.defaultdict(dict)
    identities = set()
    for row in rows:
        check(None not in row and None not in row.values() and all(row[key] for key in columns), 'bad PMC fields')
        name = row['Kernel_Name']
        check(re.fullmatch(r'Agent [1-9]\d*', row['Agent_Id']) and re.fullmatch('[1-9][0-9]*', row['Queue_Id'])
              and re.fullmatch('[1-9][0-9]*', row['Dispatch_Id']), 'unexpected PMC IDs')
        identity = tuple(row[field] for field in columns[1:5])
        group = calls[int(row['Dispatch_Id'])]
        check(group.setdefault('symbol', name) == name and group.setdefault('identity', identity) == identity
              and row['Counter_Name'] in counters
              and row['Counter_Name'] not in group, 'duplicate or mismatched counter')
        value = row['Counter_Value']
        check(value == '0.00000000e+00' or re.fullmatch(r'[0-9]+(?:\.0+)?', value), 'invalid PMC integer')
        group[row['Counter_Name']] = int(value.split('.')[0])
    check(sorted(calls) == list(range(1, len(calls)+1)), 'missing/extra dispatch ID')
    items = []
    for key in sorted(calls):
        item = calls[key]
        identity = item.pop('identity')
        check(set(item) == {*counters, 'symbol'}, 'incomplete counter vector')
        if item['symbol'] in ('__amd_rocclr_copyBuffer', '__amd_rocclr_fillBufferAligned'):
            continue
        identities.add(identity[:2])
        check(identity[2:] == ('77824', '256') and item['symbol'] == SYMBOLS[int(len(items) >= 2)],
              'wrong counter symbol or grid')
        items.append(item)
    check(len(items) == 122 and len(identities) == 1, 'missing/extra dispatch or device')
    return [items[34 + 3 * index] for index in range(30)]


def compress(data):
    return base64.b64encode(zlib.compress(data, level=9)).decode('ascii')


def decompress(blob):
    stream = zlib.decompressobj()
    raw = stream.decompress(base64.b64decode(blob, validate=True), 2 << 20)
    check(stream.eof and not stream.unused_data and not stream.unconsumed_tail, 'broken evidence stream')
    return raw


def registration(revision):
    revision_time(revision)
    plan = read(OUT / PLAN)
    pinned(OUT / PLAN, revision)
    for name in INPUTS:
        check(sha(pinned(HERE / name, revision)) == plan['source'][name], 'source drift')
    check(sha(pinned(ROOT / 'orchestration/gpu-lock.sh', revision)) == plan['source']['gpu-lock.sh']
          and sha(pinned(OUT / 'counters.txt', revision)) == plan['list_sha256'], 'external input drift')
    return plan


def verified(document, revision, plan):
    after = revision_time(revision)
    check(len(document) == len(WINDOWS), 'partial acquisition')
    hardware, blocks, profiles = [], {}, {}
    for index, (item, (mode, mib, pitch)) in enumerate(zip(document, WINDOWS)):
        required = {'receipt', 'stdout'} | ({'csv'} if mode == 'profile' else set())
        check(set(item) == required, 'unexpected evidence fields')
        after = guard.accepted(item['receipt'], pins(plan, revision, index), after)
        raw = decompress(item['stdout'])
        check(sha(raw) == item['receipt']['stdout_sha256'], 'wrong transcript digest')
        device, slots = unpack(raw, mode, mib, pitch)
        hardware.append(device)
        if mode == 'time':
            blocks[mib, pitch] = slots
        else:
            data = decompress(item['csv'])
            check(sha(data) == item['receipt']['csv_sha256'], 'counter digest')
            profiles.setdefault((mib, pitch), []).append(profile(data, item['receipt']['pins']['pmc']))
    check(all(device == hardware[0] for device in hardware), 'different hardware')
    return hardware[0], blocks, profiles


def capture(revision, directory):
    plan = registration(revision)
    document = []
    check({path.name for path in directory.iterdir()} == {f'{num:02}' for num in range(len(WINDOWS))},
          'attempt ledger')
    for index, (mode, _, _) in enumerate(WINDOWS):
        folder = directory / f'{index:02}'
        item = dict(receipt=guard.capture(folder), stdout=compress((folder / 'stdout').read_bytes()))
        if mode == 'profile':
            item.update(csv=compress(guard.pmc_file(folder).read_bytes()))
        document.append(item)
    verified(document, revision, plan)
    write(OUT / FILE, document)


def reduce(revision, data):
    from identify import identify
    plan = registration(revision)
    check(revision_time(data) > revision_time(revision), 'publication order')
    subprocess.run(['git', 'merge-base', '--is-ancestor', revision, data], check=True, cwd=ROOT)
    raw = pinned(OUT / FILE, data)
    document = read(OUT / FILE)
    device, blocks, profiles = verified(document, revision, plan)
    check(guard.stamp(document[-1]['receipt']['ended']) < revision_time(data) + 1,
          'acquisition after publication')
    result = identify(device, blocks, profiles)
    result.update(registration=revision, acquisition=data, receipt_sha256=sha(raw))
    target = OUT / 'constants.json'
    if target.exists():
        check(target.read_bytes() == encode(result), 'constants drift')
    else:
        write(target, result)
    print(result['admitted'], digest(target))


if __name__ == '__main__':
    operation = sys.argv[1]
    if operation == 'build':
        build()
    elif operation == 'run':
        run(sys.argv[2], int(sys.argv[3]))
    elif operation == 'capture':
        capture(sys.argv[2], Path(sys.argv[3]))
    elif operation == 'reduce':
        reduce(*sys.argv[2:])
    else:
        raise ValueError(__doc__)

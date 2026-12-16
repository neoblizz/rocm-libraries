#!/usr/bin/env python3
"""Usage: evidence.py TRUSTED_DATA_DIR RUN_DIR [--expect-run ID] (default: published panel)."""

import argparse
import hashlib
import itertools
import json
import math
import re
from pathlib import Path

CELLS = ('3', '8', '12', '24')
ITERS = {'3': 512, '8': 384, '12': 2000, '24': 192}
ARG_BYTES = {'3': (204, 244), '8': (172, 212), '12': (204, 244), '24': (208, 228)}
PANEL_ID = 'b352d67104a5921b083f06dc07e6d6ff8d897eaaec07c704cf015d4df85d06da'
WIDTH = {'f8_fnuz_r': 1, 'bf8_fnuz_r': 1, 'f16_r': 2, 'bf16_r': 2}
TOLERANCES = {1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1}
HEADER = ('transA,transB,grouped_gemm,batch_count,m,n,k,alpha,lda,stride_a,beta,ldb,stride_b,'
          'ldc,stride_c,ldd,stride_d,a_type,b_type,c_type,d_type,compute_type,scaleA,scaleB,'
          'scaleC,scaleD,amaxD,swizzle_a,swizzle_b,activation_type,bias_vector,bias_type,aux_type,'
          'rotating_buffer,flush,use_gpu_timer,hipblaslt-Gflops,hipblaslt-GB/s,us')
VALIDATION = ',CPU-Gflops,CPU-us,norm_error,atol,rtol'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def exact(actual, expected, context):
    if json.dumps(actual, sort_keys=True, allow_nan=False) != json.dumps(expected, sort_keys=True, allow_nan=False):
        raise ValueError(f'{context}: expected {str(expected)[:130]}, got {str(actual)[:130]}')


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate key')
    return result


def decode(text):
    result = json.loads(text, object_pairs_hook=unique)
    json.dumps(result, allow_nan=False)
    return result


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_id(root):
    manifest = decode((root / 'complete.json').read_text())
    canonical = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode('ascii')
    return hashlib.sha256(canonical + bytes.fromhex(sha(root / 'environment.json'))).hexdigest()


def environment(record):
    require(isinstance(record, dict) and set(record) == {'device', 'clocks', 'driver', 'bench', 'host', 'observer'},
            'environment keys')
    device = record['device']
    require(isinstance(device, int) and not isinstance(device, bool) and 0 <= device < 8, 'unexpected device')
    exact(record['driver'], {'system': {'Driver version': '6.16.13'}}, 'driver')
    hashes = [record[key] for key in ('bench', 'host', 'observer')]
    require(all(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) for value in hashes)
            and len(set(hashes)) == 3, 'invalid binary digests')
    clocks = record['clocks']
    require(isinstance(clocks, list) and len(clocks) == 2 * len(CELLS) + 1, 'missing idle checks')
    for idle in clocks:
        require(isinstance(idle, dict) and len(idle) == 8, 'invalid clock fields')
        for clock in ('sclk', 'mclk', 'fclk', 'socclk'):
            speed, level = (idle.get(f'{clock} clock {key}:') for key in ('speed', 'level'))
            require(isinstance(speed, str) and re.fullmatch(r'\([1-9][0-9]*Mhz\)', speed) and
                    isinstance(level, str) and re.fullmatch(r'S|[0-9]+', level), 'invalid clock')


def protocol():
    for cell in CELLS:
        for arm in 'AQS':
            yield cell, arm, 'verify', -1, -1
        yield cell, 'S', 'witness', -1, -1
    for cell in CELLS:
        for block, order in enumerate(itertools.permutations('AQS')):
            for position, arm in enumerate(order + order[::-1]):
                yield cell, arm, 'time', block, position


def tickets(snapshots, variant):
    """Check each launch's queue conservation from the cumulative 1024-byte prefix."""
    require(isinstance(snapshots, list) and len(snapshots) == 2, 'expected two reads')
    previous = [0] * 256
    transfers = []
    workers, items = variant['grid'], variant['items']
    for snapshot in snapshots:
        require(isinstance(snapshot, list) and len(snapshot) == 256 and
                all(isinstance(word, int) and not isinstance(word, bool) and 0 <= word < 2**32
                    for word in snapshot), 'invalid counters')
        steals = []
        for victim in range(8):
            base = victim * 32
            require(snapshot[base] == 0 and not any(snapshot[base + 3:base + 32]), 'reset or padding')
            totals = []
            for offset, source in ((1, (victim - 1) % 8), (2, victim)):
                value, last = snapshot[base + offset], previous[base + offset]
                misses = (value >> 16) - (last >> 16)
                valid = (value & 65535) - (last & 65535)
                require(misses == workers // 8 + (source < workers % 8) and valid >= 0, 'ticket mismatch')
                totals.append(valid)
            require(sum(totals) == items // 8 + (victim < items % 8), 'missing or excess valid pop')
            steals.append(totals[0])
        require(min(steals) == 0 and sum(steals) <= items - items // 8, 'impossible steal cycle')
        transfers.append(steals)
        previous = snapshot
    return transfers


def summary(variant):
    grid, tiles, items = (variant[key] for key in ('grid', 'tiles', 'items'))
    split = variant['parts'] > 1
    active = 'yes' if split else 'no'
    workspace = '262144 (256.00 KiB)' if split else '0 (0 B)'
    return (f"TensileLite::StreamK LAUNCH SUMMARY kernel='{variant['kernel']}' "
            'TileProcessingStrategy=StreamK WorkAssignment=DynamicWorkQueue '
            'EffectiveWorkAssignment=DynamicWorkQueue mode: reduction = tree isDynamic = yes '
            f'grid: selected = {grid} final = {grid} changedBy = none tiles: tiles = {tiles} '
            f"skTiles = {tiles if split else 0} skSplit = {max(2, variant['parts'])} "
            f'totalItems = {items} partials = {active} workspace: allocated = {active} '
            f'required = {workspace} ideal = {workspace} given = {workspace} '
            'dp-only: dpOnly = no source = none forceDPOnly = no streamKDP = no '
            f'work-queue: numQueues(NUM_XCD) = 8 dynamicPartialsSlots = {items if split else 0} '
            'fallbacks: fixedGrid = no workspaceDPFallback = no treeBoundsFallback = no clusterDPMulticast = no')


def number(value):
    require(re.fullmatch(r'[0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?', value) and math.isfinite(float(value))
            and format(float(value), '.6g') == value,
            f'bad number {value!r}')
    return float(value)


class Contract:
    def __init__(self, data):
        plan = data / 'codex_ws_plan.json'
        pins = data / 'codex_ws_pins.json'
        self.plan = decode(plan.read_text())
        self.build = decode(pins.read_text())
        self.identity = dict(plan=sha(plan), pins=sha(pins))
        require(self.build['plan'] == sha(plan) and set(self.plan) == set(CELLS), 'unexpected panel')
        expected = {cell + arm for cell in CELLS for arm in 'AQS'}
        require(set(self.build['pins']) == expected, 'missing metadata')
        require(set(self.build['probes']) == set(CELLS), 'missing probe')
        uids = [self.plan[cell]['arms'][arm]['uid'] for cell in CELLS for arm in 'AQS']
        require(all(isinstance(uid, str) and re.fullmatch('0u[1-9A-Za-z][0-9A-Za-z]{0,10}', uid)
                    for uid in uids) and len(set(uids)) == 12, 'invalid or repeated UID')
        indices = [entry['index'] for entry in self.build['pins'].values()]
        require(all(isinstance(index, int) and not isinstance(index, bool) and index >= 0 for index in indices)
                and len(set(indices)) == 12,
                'invalid index')

    def command(self, slot):
        cell, arm, phase, _, _ = slot
        pin = self.build['pins'][cell + arm]
        return [*self.plan[cell]['args'], '--rotating', '512', '--workspace', '134217728',
                '--use_gpu_timer', '--algo_method', 'index', '--solution_index', str(pin['index']),
                '--print_kernel_info', *(['-i', str(ITERS[cell]), '-j', '10'] if phase == 'time'
                                         else ['-i', '1', '-j', '1', '--verify_strict'])]

    def bench(self, slot, stdout, shape):
        cell, arm, phase, _, _ = slot
        validating = phase != 'time'
        variant = self.plan[cell]['arms'][arm]
        pin = self.build['pins'][cell + arm]
        lines = [line.strip() for line in stdout.splitlines() if line.strip()]
        require(len(lines) == 14 and lines[0] == 'hipBLASLt version: 100501' and
                lines[1] == 'hipBLASLt git version:' and
                lines[2] == 'Query device success: there are 1 devices. (Target device ID is 0)' and
                lines[3] == 'Device ID 0 : AMD Radeon Graphics gfx942:sramecc+:xnack- (PCI Chip ID: (not available))' and
                lines[4] == 'with 206.1 GB memory, max. SCLK 2100 MHz, max. MCLK 1300 MHz, compute capability 9.4' and
                lines[5] == 'maxGridDimX 2147483647, sharedMemPerBlock 65.5 KB, maxThreadsPerBlock 1024, warpSize 64' and
                lines[7] == 'Is supported 1 / Total solutions: 1', 'unexpected bench output')
        header = HEADER + (VALIDATION if validating else '')
        exact(lines[8], '[0]:' + header, 'result header')
        exact(lines[10], f"--Solution index: {pin['index']}", 'index')
        exact(lines[11], f"--Solution UID:   {variant['uid']}", 'UID')
        name = re.fullmatch(r'--Solution name:  (\S+)', lines[12])
        require(name and hashlib.sha256(name[1].encode()).hexdigest() == pin['solution'], 'solution name')
        exact(lines[13], f"--kernel name:    {variant['kernel']}", 'bench symbol')
        row = dict(zip(header.split(','), lines[9].split(','), strict=True))
        args = self.plan[cell]['args']
        request = dict(zip(args[::2], args[1::2], strict=True))
        rows, cols, batch, depth = shape
        expected = dict(transA=request['--transA'], transB=request['--transB'], grouped_gemm=0,
                        batch_count=batch, m=rows, n=cols, k=depth, alpha=1, beta=0,
                        lda=rows if request['--transA'] == 'N' else depth, stride_a=rows * depth,
                        ldb=depth if request['--transB'] == 'N' else cols, stride_b=cols * depth,
                        ldc=rows, stride_c=rows * cols, ldd=rows, stride_d=rows * cols,
                        scaleA=0, scaleB=0, scaleC=0, scaleD=0, amaxD=0, swizzle_a=0, swizzle_b=0,
                        activation_type='none', bias_vector=0, rotating_buffer=512, flush=0, use_gpu_timer=1)
        for field in ('a_type', 'b_type', 'c_type', 'd_type', 'compute_type'):
            expected[field] = request['--' + field]
        both_fp8 = all(WIDTH[expected[field]] == 1 for field in ('a_type', 'b_type'))
        expected['bias_type'] = 'f16_r' if both_fp8 else expected['d_type']
        expected['aux_type'] = expected['d_type']
        for field, value in expected.items():
            exact(row[field], str(value), field)
        size = sum(expected['stride_' + name] * WIDTH[expected[name + '_type']] for name in 'abd')
        blocks = math.ceil(512 * 2**20 / size)
        cap = 1 if validating else ITERS[cell]
        rotation = (f'Rotating buffer 512 MiB. Needed Size: {size // 2**20} MiB. '
                    f'Needed block count: {min(blocks, cap)}')
        if blocks > cap:
            rotation += f' (Capped to max iters: {cap})'
        exact(lines[6], rotation, 'rotating buffer')
        latency = number(row['us'])
        operations = 2 * rows * cols * depth / 1000
        require(latency > 0 and math.isclose(number(row['hipblaslt-GB/s']) * latency, 1e6 * size / 2**30,
                                             rel_tol=2e-5) and
                math.isclose(number(row['hipblaslt-Gflops']) * latency, operations, rel_tol=2e-5),
                'invalid latency or rate')
        if validating:
            limit = {'3': 0.25, '8': 0.1, '12': 0.125, '24': 0.25}[cell]
            require(number(row['norm_error']) < limit and number(row['atol']) in TOLERANCES and
                    number(row['rtol']) in TOLERANCES and
                    math.isclose(number(row['CPU-us']) * number(row['CPU-Gflops']), operations, rel_tol=2e-5),
                    'failed strict validation')
            return {'norm': number(row['norm_error'])}
        return {'us': latency}

    def check(self, slot, record):
        cell, arm, phase, _, _ = slot
        variant = self.plan[cell]['arms'][arm]
        require(isinstance(record, dict) and
                set(record) == {'slot', 'command', 'rc', 'trace', 'stdout', 'stderr', 'probe'}, 'record keys')
        require(isinstance(record['stdout'], str) and isinstance(record['stderr'], str), 'malformed client log')
        exact(record['slot'], list(slot), 'slot')
        exact(record['rc'], 0, 'exit status')
        exact(record['command'], self.command(slot), 'arguments')
        witness = phase == 'witness'
        exact(record['probe'], self.build['probes'][cell] if witness else None, 'probe identity')
        args = self.plan[cell]['args']
        shape = [int(args[args.index(key) + 1]) for key in ('-m', '-n', '--batch_count', '-k')]
        result = self.bench(slot, record['stdout'], shape)
        dynamic = arm != 'A'
        expected = ' '.join([summary(variant)] * 2) if dynamic and phase != 'time' else ''
        actual = ' '.join(record['stderr'].split())
        if actual != expected:
            mismatch = next((pos for pos, pair in enumerate(zip(expected, actual)) if pair[0] != pair[1]),
                            min(len(expected), len(actual)))
            raise ValueError(f'launch summary at {mismatch}: {actual[mismatch:mismatch+95]!r}')
        grid, threads = variant['grid'], variant['threads']
        wire = max(2, variant['parts'])
        packet = [variant['iters'], variant['items'], variant['tiles'] if variant['parts'] > 1 else 0,
                  wire, variant['iters'] // wire, grid]
        require(isinstance(record['trace'], dict) and 'snapshots' in record['trace'], 'missing or malformed trace')
        trace = record['trace'].copy()
        snapshots = trace.pop('snapshots')
        expected = dict(kernel=variant['kernel'], calls=ITERS[cell] + 10 if phase == 'time' else 2,
                        bytes=ARG_BYTES[cell][int(dynamic)], runtime=70226015, cu=304,
                        launch=[grid * threads, 1, 1, threads, 1, 1], shape=shape,
                        packet=packet if dynamic else None, flags=dynamic, workspace=dynamic)
        exact(sorted(trace), sorted(expected), 'trace keys')
        for field, value in expected.items():
            exact(trace[field], value, 'hip.' + field)
        if witness:
            result['steals'] = tickets(snapshots, variant)
        else:
            exact(snapshots, [], 'instrumentation on uninstrumented arm')
        return result

    def replay(self, root, expected_run=PANEL_ID):
        environment(decode((root / 'environment.json').read_text()))
        manifest = decode((root / 'complete.json').read_text())
        path = root / 'samples.jsonl'
        schedule = list(protocol())
        expected = dict(**self.identity, repeats=6, declared=len(schedule), completed=len(schedule),
                        digest=sha(path))
        exact(manifest, expected, 'completion')
        lines = path.read_text().splitlines()
        require(len(lines) == len(schedule), 'incomplete or extra samples')
        records = {slot: self.check(slot, decode(line)) for slot, line in zip(schedule, lines, strict=True)}
        exact(run_id(root), expected_run, 'untrusted run or environment')
        return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('--expect-run', default=PANEL_ID)
    options = parser.parse_args()
    print(len(Contract(options.data).replay(options.run, options.expect_run)), 'verified records')

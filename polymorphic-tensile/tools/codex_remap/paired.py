#!/usr/bin/env python3
"""Usage: paired.sh verify|bench|cost [case ...]. Offline: python3 -B paired_stats.py report."""

import csv
import filecmp
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys
import time
from contextlib import ExitStack

from experiment import fingerprint, invocation, read_until
from panels import BUILD, CASES, DATA, DENSE, PANEL, SESSION, solutions
from pitch import leading_b


ARMS = ('on', 'null', 'off', 'panel', 'pitch')
STRIP_ARMS = ('on', 'null', 'off', 'panel', 'strip')
MODES = ('integer', 'row', 'col', 'general')
UIDS = {739: 366143595342083825, 601: 366143595458132998, 784: 366143595311864168}
LAUNCHES = {'q128': 64, 'down128': 12, 'gate128': 12, 'gate512': 6}
FIELDS = ['case', 'stage', 'repeat', 'slot', 'arm', 'task', 'launches', 'gate',
          *(f'us{index}' for index in range(1, 8))]


def chunks(name, stage, strip=False):
    extended = name == 'q128' or (strip and name == 'gate128')
    return {'verify': 1, 'bench': 8 if extended else 3, 'cost': 1}[stage]


def schedule(name, stage, chunk, strip=False):
    assert 0 <= chunk < chunks(name, stage, strip) and stage in ('bench', 'cost')
    arms = STRIP_ARMS if strip else ARMS
    count = 12 if strip and stage == 'cost' else 10
    for offset in range(count):
        repeat = count * chunk + offset + 1
        if stage == 'bench':
            first = [(arms[(pos + offset // 2) % 5], 'gemm') for pos in (0, 1, 4, 2, 3)]
        else:
            if strip:
                first = [('on', 'gemm'), ('null', 'gemm'), ('off', 'gemm'), ('strip', 'gemm'),
                         ('strip', 'packA'), ('strip', 'withA')]
            else:
                first = [('on', 'gemm'), ('off', 'gemm'), ('pitch', 'gemm'), ('pitch', 'packA'),
                         ('pitch', 'packB'), ('pitch', 'withB'), ('pitch', 'withAB')]
            rotation = offset // 2
            first = first[rotation:] + first[:rotation]
        if offset % 2:
            first.reverse()
        order = first + first[::-1]
        if stage == 'cost':
            order.append((arms[-1], 'host'))
        for slot, (arm, task) in enumerate(order, 1):
            long_copy = 16 if name == 'q128' else 6
            launches = {'packA': long_copy, 'packB': 128, 'withA': long_copy, 'withAB': long_copy,
                        'host': 1}.get(task, LAUNCHES[name])
            yield repeat, slot, arm, task, launches


def expected(case, arm):
    stagger = arm in ('on', 'null')
    shift = 2 if case.unroll == 32 else 1
    return {'gemm_count': 1, 'internalArgs': 1 | (32 << 16) | (shift << 24) if stagger else 1,
            'internalArgs1': 0x08010008, 'numWorkGroups': case.rows // case.height * (case.tokens // case.width),
            'size_0': case.rows, 'size_1': case.tokens, 'size_2': 1, 'size_3': case.depth,
            'strideA1': case.depth, 'strideB1': leading_b(case) if arm == 'pitch' else case.depth,
            'strideC1': case.rows, 'strideD1': case.rows, 'alpha': 1, 'beta': 0}


def command(stage, arm, case, folder):
    cmd = invocation(stage, arm, case, folder)
    cmd['args'] += [str(UIDS[case.index]), str(expected(case, arm)['strideB1'])]
    cmd['env']['LD_LIBRARY_PATH'] = ':'.join(str(BUILD / 'release' / subdir)
                                             for subdir in ('library', 'tensilelite', 'origami')) + ':/opt/rocm/lib'
    return cmd


def audit(log, case, arm, symbol, packets=None):
    count = 2 * len(MODES)
    config, = re.findall(r'^CONFIG (.+)$', log, re.M)
    fields = dict(pair.split('=') for pair in config.split())
    assert fields['arm'] == arm and int(fields['solution']) == case.index
    assert int(fields['uid']) == UIDS[case.index] and int(fields['uso']) == (arm not in ('on', 'null'))
    assert int(fields['ldb']) == expected(case, arm)['strideB1']
    assert arm == 'pitch' or int(fields['heuristic']) == case.index
    root = BUILD / 'strip' if arm == 'strip' else PANEL if arm in ('panel', 'pitch') else DENSE
    library = root / 'library/gfx1201'
    bundle, = library.glob('*SAB*.co')
    objects = re.findall(r'^loaded code object (.+)$', log, re.M)
    assert objects == [str(library / 'Kernels.so-000-gfx1201.hsaco'), str(bundle)], 'wrong library'
    launches = re.split(r'^Kernel ', log, flags=re.M)[1:]
    assert len(launches) == count, 'wrong launch count'
    for launch in launches:
        actual = audit_launch(launch, case, arm, symbol, packets)
    checks = re.findall(r'^CHECK mode=(\w+) mismatches=(\d+) trial=(\d+)$', log, re.M)
    assert [(mode, int(trial)) for mode, _, trial in checks] == [(mode, trial) for mode in MODES for trial in range(2)]
    results = {mode: [int(bad) for tag, bad, _ in checks if tag == mode] for mode in MODES}
    return {'config': fields, 'args': actual, 'mismatches': results,
            'symbol_sha256': hashlib.sha256(symbol.encode()).hexdigest()}


def audit_launch(launch, case, arm, symbol, packets=None):
    args = expected(case, arm)
    threads = 512 if case.height == 256 else 128
    groups = args['numWorkGroups']
    geometry = f' l({threads}, 1, 1) x g({groups}, 1, 1) = ({threads * groups}, 1, 1)'
    assert launch.splitlines()[:2] == [symbol, geometry], 'wrong symbol or physical grid'
    offsets = ('gemm_count', 'internalArgs', 'internalArgs1', 'numWorkGroups', 'size_0', 'size_1', 'size_2',
               'size_3', 'a', 'b', 'strideA1', 'strideA2', 'strideB1', 'strideB2', 'alpha', 'beta', 'd', 'c',
               'strideD1', 'strideD2', 'strideC1', 'strideC2',
               *(('ESMRuntimeSupported',) if case.index != 784 else ()), 'scaleA', 'scaleB',
               'scaleC', 'scaleD', 'scaleAlphaVec', 'bias', 'bias_type', 'strideBias', 'activation_0',
               'activation_1', 'activationType', 'batchOffsetD', 'batchOffsetC', 'batchOffsetA', 'batchOffsetB')
    raw = re.findall(r'^\[(\d+)\.\.(\d+)\] (\w+): ((?:[\da-fA-F]{2} )+)\(([^)]+)\)', launch, re.M)
    actual = {}
    offset = 0
    packet = bytearray()
    for key, (first, last, field, data, display) in zip(offsets, raw, strict=True):
        pointer = key in ('a', 'b', 'c', 'd')
        width = 8 if pointer or key == 'bias' or key.startswith(('scale', 'batchOffset')) else 4
        assert field == key and int(first) == offset and int(last) == offset + width - 1
        offset += width
        payload = bytes.fromhex(data)
        assert len(payload) == width
        packet.extend(bytes(width) if pointer else payload)
        if pointer:
            value = int.from_bytes(payload, 'little')
            assert value == int(display, 16) and value and value % 8192 == 0
        else:
            value = int(display)
            encoding = '<f' if key in ('alpha', 'beta') else '<Q' if width == 8 else '<I'
            assert payload == struct.pack(encoding, value) and value == args.get(key, 0), key
        actual[key] = value
    assert actual['c'] == actual['d'] and len({actual['a'], actual['b'], actual['d']}) == 3
    assert len(packet) == (204 if case.index == 784 else 208)
    if packets is not None:
        packets.append(bytes(packet))
    return {key: actual[key] for key in args}


def validate_gate(case, gate, arms=ARMS):
    assert set(gate['arms']) == set(arms) and re.fullmatch('[a-f0-9]{64}', gate['build'])
    on, off = gate['arms']['on'], gate['arms']['off']
    device_fields = ('units', 'reported', 'lds', 'runtime', 'driver', 'maxClockKHz')
    for arm, info in gate['arms'].items():
        config = info['config']
        assert config['arm'] == arm and int(config['solution']) == case.index and int(config['uid']) == UIDS[case.index]
        assert arm == 'pitch' or int(config['heuristic']) == case.index
        assert int(config['uso']) == (arm not in ('on', 'null'))
        assert config['gpu'] == 'gfx1201' and int(config['units']) == 32
        assert all(config[key] == on['config'][key] and int(config[key]) > 0 for key in device_fields)
        assert info['args'] == expected(case, arm) and int(config['ldb']) == info['args']['strideB1']
        assert info['symbol_sha256'] == on['symbol_sha256'] and re.fullmatch('[a-f0-9]{64}', info['symbol_sha256'])
        assert on['symbol_sha256'].startswith(case.symbol_hash)
        assert set(info['mismatches']) == set(MODES) == set(info['outputs'])
        for mode, counts in info['mismatches'].items():
            assert all(isinstance(count, int) and not isinstance(count, bool) for count in counts)
            if arm in ('on', 'null') and mode == 'row':
                assert len(counts) == 2 and 0 < counts[0] == counts[1] <= (case.rows - 1) * case.tokens
            else:
                assert counts == [0, 0]
            assert re.fullmatch('[a-f0-9]{64}', info['outputs'][mode])
        reference = on if arm in ('on', 'null') else off
        assert info['outputs'] == reference['outputs'] and info['mismatches'] == reference['mismatches']
    assert on['outputs']['integer'] == off['outputs']['integer']
    assert on['outputs']['row'] != off['outputs']['row']


def verify(case, folder):
    stamp = folder / 'gate.json'
    stamp.unlink(missing_ok=True)
    assert solutions(DENSE) == solutions(PANEL)
    item = solutions(DENSE)[case.index]
    assert item['solutionUid'] == UIDS[case.index]
    gate = {'build': fingerprint(case), 'arms': {}}
    length = 2 * case.rows * case.tokens
    for arm in ARMS:
        dump = folder / f'{arm}.bin'
        dump.unlink(missing_ok=True)
        run = subprocess.run(**command('verify', arm, case, folder), timeout=60)
        log = folder / f'{arm}.log'
        log.write_text(run.stdout)
        if run.returncode:
            raise RuntimeError(f'{arm} failed ({run.returncode}); see {log.name}')
        info = audit(run.stdout, case, arm, item['kernelName'])
        info['outputs'] = {}
        with dump.open('rb') as source:
            for mode in MODES:
                data = source.read(length)
                assert len(data) == length and data == source.read(length), f'{arm} {mode} repeat failed'
                info['outputs'][mode] = hashlib.sha256(data).hexdigest()
            assert not source.read(1)
        if arm in ('null', 'panel', 'pitch'):
            reference = 'on' if arm == 'null' else 'off'
            assert filecmp.cmp(dump, folder / f'{reference}.bin', shallow=False), f'{arm} differs from {reference}'
        gate['arms'][arm] = info
        print(arm, info['config']['uid'], info['args']['strideB1'], info['mismatches'], flush=True)
        time.sleep(0.1)
    validate_gate(case, gate)
    assert gate['build'] == fingerprint(case)
    stamp.write_text(json.dumps(gate, indent=2) + '\n')


def gate_id(gate):
    return hashlib.sha256(json.dumps(gate, sort_keys=True).encode()).hexdigest()[:20]


def timing_file(folder, stage, chunk):
    return folder / f'{stage}-{chunk}.csv'


def read_chunk(rows, name, stage, chunk, gate, strip=False):
    for row, spec in zip(rows, schedule(name, stage, chunk, strip), strict=True):
        repeat, slot, arm, task, launches = spec
        prefix = (name, stage, repeat, slot, arm, task, launches, gate_id(gate))
        assert tuple(row) == tuple(FIELDS) and tuple(row.values())[:8] == tuple(map(str, prefix)), spec
        times = list(row.values())[8:]
        if task == 'host':
            assert times[1:] == [''] * 6
            times = times[:1]
        values = list(map(float, times))
        assert all(math.isfinite(value) and value > 0 for value in values)
        yield repeat, arm if task == 'gemm' else task, values


def measure(name, stage, chunk, folder):
    case = CASES[name]
    gate = json.loads((folder / 'gate.json').read_text())
    validate_gate(case, gate)
    assert gate['build'] == fingerprint(case), 'repeat validation after a change'
    identity = gate_id(gate)
    target = timing_file(folder, stage, chunk)
    assert not target.exists(), 'refusing to overwrite a completed chunk'
    temporary = target.with_suffix('.partial')
    with ExitStack() as stack:
        workers = {}
        for arm in (ARMS if stage == 'bench' else ('on', 'off', 'pitch')):
            worker = stack.enter_context(subprocess.Popen(**command(stage, arm, case, folder),
                                                          stdin=subprocess.PIPE, bufsize=1))
            config = read_until(worker, 'CONFIG ')
            assert dict(pair.split('=') for pair in config.split()[1:]) == gate['arms'][arm]['config']
            read_until(worker, 'READY')
            workers[arm] = worker
        with temporary.open('x') as output:
            writer = csv.writer(output, lineterminator='\n')
            writer.writerow(FIELDS)
            for repeat, slot, arm, task, launches in schedule(name, stage, chunk):
                time.sleep(0.015)
                worker = workers[arm]
                print(task, launches, file=worker.stdin, flush=True)
                line = read_until(worker, 'TIME ').split()
                assert line[1:3] == [task, str(launches)] and len(line) == (4 if task == 'host' else 10)
                writer.writerow([name, stage, repeat, slot, arm, task, launches, identity,
                                 *line[3:], *([''] * (10 - len(line)))])
                output.flush()
        for worker in workers.values():
            print('end 0', file=worker.stdin, flush=True)
        for worker in workers.values():
            assert worker.wait(timeout=20) == 0, 'timing worker failed'
    with temporary.open() as source:
        list(read_chunk(csv.DictReader(source), name, stage, chunk, gate))
    assert gate['build'] == fingerprint(case)
    temporary.rename(target)


def plan(stage, *names):
    names = names or list(CASES)
    assert len(names) == len(set(names)) and set(names) <= CASES.keys()
    for chunk in range(max(chunks(name, stage) for name in names)):
        for name in names:
            folder = DATA / name
            if chunk >= chunks(name, stage):
                continue
            if stage == 'verify':
                assert not any(folder.glob('*.csv')), 'will not replace gates for existing timings'
            elif timing_file(folder, stage, chunk).exists():
                continue
            print(name, chunk)


if __name__ == '__main__':
    assert SESSION == 'codex-remap-r2', 'use paired.sh'
    if sys.argv[1] == 'plan':
        plan(*sys.argv[2:])
    else:
        assert os.environ.get('PANEL_UNDER_LOCK') == '1', 'use paired.sh'
        _, stage, name, chunk = sys.argv
        target = DATA / name
        target.mkdir(exist_ok=True)
        print(name, stage, chunk, flush=True)
        if stage == 'verify':
            verify(CASES[name], target)
        else:
            measure(name, stage, int(chunk), target)

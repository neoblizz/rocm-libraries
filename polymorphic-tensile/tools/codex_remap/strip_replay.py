#!/usr/bin/env python3
"""Usage: strip.sh verify|bench|cost [case ...]. Requires the paired.sh verification files."""

import csv
import filecmp
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time

from experiment import fingerprint, read_until
from paired import (FIELDS, MODES, STRIP_ARMS, UIDS, audit, chunks, command, expected, gate_id,
                    read_chunk, schedule, timing_file, validate_gate)
from panels import BUILD, CASES, DATA, DENSE, PANEL, SESSION, solutions
from strips import STRIP

CLIENT = BUILD / 'validate_strip'
ROOT = DATA / 'strip'
IMAGES = {'dense': DENSE, 'panel': PANEL, 'strip': STRIP}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def artifacts(case):
    original = fingerprint(case)
    digest = hashlib.sha256(original.encode())
    files = sorted(path for path in (STRIP / 'library').rglob('*') if path.is_file())
    assert any(path.suffix == '.co' for path in files) and any('.dat' in path.name for path in files)
    for path in [CLIENT, *files]:
        digest.update(str(path.relative_to(BUILD)).encode() + b'\0')
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    images = {tag: sha((root / 'selected.hsaco').read_bytes()) for tag, root in IMAGES.items()}
    assert len(set(images.values())) == len(IMAGES)
    digest.update(json.dumps(images, sort_keys=True).encode())
    return {'build': digest.hexdigest(), 'original': original, 'images': images}


def expected_packet(case, arm):
    args = expected(case, arm)
    prefix = struct.pack('<8I16x4Iff16x4I', 1, args['internalArgs'], args['internalArgs1'], args['numWorkGroups'],
                         case.rows, case.tokens, 1, case.depth, case.depth, 0, case.depth, 0,
                         1, 0, case.rows, 0, case.rows, 0)
    return prefix + bytes(100 if case.index == 784 else 104)


def matches(stage):
    modes = MODES if stage == 'verify' else ('general',)
    return [f'MATCH {arm} {mode} {trial}' for mode in modes for arm in STRIP_ARMS
            for trial in range(2 if stage == 'verify' else 1)]


def validate(case, gate):
    validate_gate(case, gate, STRIP_ARMS)
    assert re.fullmatch('[0-9a-f]{64}', gate['original'])
    assert set(gate['images']) == set(IMAGES) and len(set(gate['images'].values())) == len(IMAGES)
    assert all(re.fullmatch('[0-9a-f]{64}', value) for value in gate['images'].values())
    assert len({info['symbol_sha256'] for info in gate['arms'].values()}) == 1
    assert gate['packets'] == {arm: expected_packet(case, arm).hex() for arm in ('on', 'off')}
    assert gate['matches'] == matches('verify')


def read_evidence(name, symbol, original):
    case, folder = CASES[name], ROOT / name
    prior = json.loads((DATA / name / 'gate.json').read_text())
    validate_gate(case, prior)
    assert prior['build'] == original, 'paired library or client changed'
    arms, packets = {}, {}
    for arm in STRIP_ARMS:
        path = folder if arm == 'strip' else DATA / name
        observed = []
        info = audit((path / f'{arm}.log').read_text(), case, arm, symbol, observed)
        assert len(observed) == 8 and set(observed) == {expected_packet(case, arm)}
        if arm in ('on', 'off'):
            packets[arm] = observed[0].hex()
        length = 2 * case.rows * case.tokens
        info['outputs'] = {}
        with (folder / f'{arm}.bin').open('rb') as source:
            for mode in MODES:
                payload = source.read(length)
                assert len(payload) == length and payload == source.read(length)
                info['outputs'][mode] = sha(payload)
            assert not source.read(1)
        if arm != 'strip':
            assert info == prior['arms'][arm]
        arms[arm] = info
    assert filecmp.cmp(folder / 'strip.bin', folder / 'off.bin', shallow=False), 'strip differs from dense USO'
    return arms, packets


def verify_api(name, symbol, gate):
    folder, case = ROOT / name, CASES[name]
    for arm in STRIP_ARMS:
        path = folder / f'{arm}.bin'
        path.unlink(missing_ok=True)
        if arm != 'strip':
            path.symlink_to(DATA / name / path.name)
    cmd = command('verify', 'strip', case, folder)
    cmd['args'][0] = str(CLIENT)
    cmd['env']['HIPBLASLT_TENSILE_LIBPATH'] = str(STRIP / 'library/gfx1201')
    run = subprocess.run(**cmd, timeout=60)
    (folder / 'strip.log').write_text(run.stdout)
    assert run.returncode == 0, f'strip API verification failed ({run.returncode}); see strip.log'
    gate['arms'], gate['packets'] = read_evidence(name, symbol, gate['original'])
    validate_gate(case, gate, STRIP_ARMS)
    print('API strip = dense USO:', gate['arms']['strip']['mismatches'], flush=True)


def confirm(worker, stage, case, symbol, gate):
    groups = expected(case, 'on')['numWorkGroups']
    threads = 512 if case.height == 256 else 128
    assert read_until(worker, 'SYMBOL ') == f'SYMBOL {sha(symbol.encode())} {groups} {threads}'
    for image in IMAGES:
        assert read_until(worker, 'IMAGE ') == 'IMAGE ' + gate['images'][image]
    for arm in ('on', 'off'):
        assert read_until(worker, 'ARGS ') == 'ARGS ' + sha(bytes.fromhex(gate['packets'][arm]))
    assert read_until(worker, 'BOUND') == 'BOUND'
    print('check', file=worker.stdin, flush=True)
    lines = [read_until(worker, 'MATCH ') for _ in matches(stage)]
    assert lines == matches(stage)
    if stage != 'verify':
        assert read_until(worker, 'READY') == 'READY'
    return lines


def slots(worker, name, stage, chunk, gate, path):
    identity = gate_id(gate)
    with path.open('x') as output:
        writer = csv.writer(output, lineterminator='\n')
        writer.writerow(FIELDS)
        for repeat, slot, arm, task, launches in schedule(name, stage, chunk, strip=True):
            time.sleep(0.015)
            print(arm, task, launches, file=worker.stdin, flush=True)
            line = read_until(worker, 'TIME ').split()
            assert line[1:4] == [arm, task, str(launches)] and len(line) == (5 if task == 'host' else 11)
            writer.writerow([name, stage, repeat, slot, arm, task, launches, identity,
                             *line[4:], *([''] * (11 - len(line)))])
            output.flush()
    print('end end 0', file=worker.stdin, flush=True)
    with path.open() as source:
        list(read_chunk(csv.DictReader(source), name, stage, chunk, gate, strip=True))


def run(name, stage, chunk):
    assert os.environ.get('PANEL_UNDER_LOCK') == '1', 'run via strip.sh'
    assert 0 <= chunk < chunks(name, stage, strip=True)
    print(name, stage, chunk, flush=True)
    case, folder = CASES[name], ROOT / name
    folder.mkdir(parents=True, exist_ok=True)
    stamp = folder / 'gate.json'
    current = artifacts(case)
    selected = solutions(DENSE)[case.index]
    assert selected == solutions(PANEL)[case.index] == solutions(STRIP)[case.index]
    assert selected['solutionUid'] == UIDS[case.index]
    symbol = selected['kernelName']
    if stage == 'verify':
        assert not stamp.exists() and not any(folder.glob('*.csv'))
        gate = current.copy()
        verify_api(name, symbol, gate)
    else:
        gate = json.loads(stamp.read_text())
        validate(case, gate)
        assert all(gate[key] == value for key, value in current.items())
        target = timing_file(folder, stage, chunk)
        assert not target.exists()
        pending = target.with_suffix('.partial')
    cmd = command('replay', 'off', case, folder)
    cmd['args'][0], cmd['args'][2] = str(CLIENT), stage
    cmd['args'][10:] = [str(folder), gate['packets']['on'], gate['packets']['off']]
    cmd['env']['REMAP_MODULES'] = str(BUILD)
    with subprocess.Popen(**cmd, stdin=subprocess.PIPE, bufsize=1) as worker:
        checks = confirm(worker, stage, case, symbol, gate)
        if stage == 'verify':
            gate['matches'] = checks
            validate(case, gate)
        else:
            slots(worker, name, stage, chunk, gate, pending)
        assert worker.wait(timeout=20) == 0, 'module client failed'
    assert current == artifacts(case)
    if stage == 'verify':
        stamp.write_text(json.dumps(gate, indent=2) + '\n')
        print('40 replay launches equal to API. Verified gate', gate_id(gate), flush=True)
    else:
        pending.rename(target)


def plan(stage, *names):
    names = names or list(CASES)
    assert len(names) == len(set(names)) and set(names) <= CASES.keys()
    for chunk in range(max(chunks(name, stage, strip=True) for name in names)):
        for name in names:
            if chunk >= chunks(name, stage, strip=True):
                continue
            folder = ROOT / name
            if stage == 'verify':
                assert (DATA / name / 'gate.json').is_file(), 'run paired.sh verify first'
                if (folder / 'gate.json').is_file():
                    continue
            elif timing_file(folder, stage, chunk).exists():
                continue
            print(name, chunk)


if __name__ == '__main__':
    assert SESSION == 'codex-remap-r2', 'use strip.sh'
    if sys.argv[1] == 'plan':
        plan(*sys.argv[2:])
    else:
        _, stage, name, chunk = sys.argv
        run(name, stage, int(chunk))

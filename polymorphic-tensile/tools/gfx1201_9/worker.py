#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_9.worker pilot r000 | seal | run [--until N]."""

import argparse
from collections import Counter
from datetime import datetime
import fcntl
import json
from pathlib import Path
import re
import subprocess
import sys
import time

from detaxis.packet import uid_number
from gfx1201_axis.frame import line
from gfx1201_axis.worker import ENV, LOCK, PTQ, SOURCES
from gfx1201_9.panel import BUILD, CASES, DATA, INVENTORY, LIB, OUT, SESSION, read_lines
from gfx1201_9.predict import MANIFEST, PRICES, SCREEN
from gfx1201_9.receipt import decode
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


FROZEN = '244e2b88f0030428e586aee6545f04a8f48035c4'
RULE = ROOT / 'graph/edits/codex-gfx1201-9-freeze.json'
PROTOCOL = OUT / 'protocol.json'
PROBE = DATA / 'pt9events'
RECEIPTS = OUT / 'receipts.jsonl'
CHUNKS = OUT / 'chunks.jsonl'
STEERING = ROOT / 'sessions' / SESSION / 'ORCHESTRATOR.md'
WORKLOADS = ('hipblaslt-bench', 'hipblaslt-test', 'hipblaslt-sequence', 'rocblas-bench', 'rocblas-test',
             'rocprofv3', 'determinism_harness', 'invariance_harness', 'rowcol_equivalence_harness',
             'rowcol_harness', 'uso_timing_harness', 'axis', 'pt9events')


def now():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def ledger(kind, summary, **fields):
    record = dict(kind='gfx1201_9_' + kind, session=SESSION, summary=summary, forecast_commit=FROZEN, **fields)
    subprocess.run([PTQ, 'ledger-add', json.dumps(record, allow_nan=False)], check=True)


def forecast():
    for path in (RULE, PRICES):
        subprocess.run([PTQ, 'check-frozen', path], stdout=subprocess.DEVNULL, check=True)
    for path in (RULE, PRICES, CASES, INVENTORY, SCREEN, MANIFEST):
        verified(path, FROZEN)
    rows = unique((row['id'], row) for row in read_lines(CASES))
    prices = unique((row['id'], row) for row in read_lines(PRICES))
    remap = parse(MANIFEST.read_bytes())
    require(list(prices) == parse(SCREEN.read_bytes())['cleared'], 'non-held-out price list')
    require(all(rows[key]['uid'] == value['uid'] for key, value in prices.items()), 'UID mismatch')
    return {key: (rows[key], value, remap.get(value['uid'])) for key, value in prices.items()}


def signatures(data=DATA, inventory=INVENTORY, extra=()):
    project = ROOT / 'tools/gfx1201_9'
    files = [project / name for name in ('build.sh', 'events.patch', 'staging.hpp', 'receipt.py', 'worker.py')]
    files += [ROOT / 'tools' / name for name in SOURCES] + [LOCK]
    files.extend(extra)
    probe = data / PROBE.name
    images = [BUILD / name for name in ('library/libhipblaslt.so', 'tensilelite/libtensilelite-host.so')]
    linked = subprocess.check_output(['ldd', probe], text=True, env=ENV)
    require(all(str(path) + '.1 ' in linked for path in images) and 'not found' not in linked, 'host library')
    manifest = {path.name: sha(path.read_bytes()) for path in LIB.iterdir() if path.is_file()}
    for info in parse(inventory.read_bytes())['tables'].values():
        library = info['release']
        require(manifest[library] == info['release_sha256'] and
                manifest[library.removesuffix('.dat.zlib') + '.co'] == info['co_sha256'], 'release drift')
    return dict(binary=sha(probe.read_bytes()), assembled=sha((data / 'events.cpp').read_bytes()),
                sources={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in files},
                host={str(path.relative_to(BUILD)): sha(path.read_bytes()) for path in images},
                device_files=len(manifest), device_manifest=sha(encode(manifest)))


def seal():
    require(not RECEIPTS.exists() and not CHUNKS.exists(), 'timing already started')
    forecast()
    protocol = dict(baseline_commit='9adc6cf75025dfc31a29d9a20cd549ba87c15ea9', candidate_commit=FROZEN,
                    benchmark_set='graph/gfx1201-9/predictions.jsonl', prices=sha(PRICES.read_bytes()),
                    rule=sha(RULE.read_bytes()), sealed=now(), signatures=signatures(),
                    repeat_count='2 * (1 + len(arms)) mirrored blocks, 4 warmups, calls timed launches per slot',
                    pattern_check_result='skipped', power_cap_w=None, clocks='HIP property only, no SMI or pinning',
                    receipt='packet = normalized pointer-free strict bytes; insert ends[tag].word at byte 4; '
                            'gates[pattern][arm] = [duplicate mismatches, nonzero count, D SHA-256]; '
                            'event_us and enqueue_us ordered by gfx1201_9.receipt:schedule, final arm is on clone')
    publish(PROTOCOL, encode(protocol), True)
    subprocess.run([PTQ, 'freeze', PROTOCOL], check=True)


def device_check(label, data=DATA):
    smi = subprocess.run(['rocm-smi', '--showuse'], capture_output=True, timeout=15)
    use = re.findall(rb'GPU\[(\d+)\]\s*:\s*GPU use \(%\):\s*(\d+)', smi.stdout)
    require(Path('/dev/dxg').exists() and (not use or use == [(b'0', b'0')]), 'GPU busy or not WSL')
    fuser = subprocess.run(['fuser', '/dev/dxg'], capture_output=True, timeout=10)
    require(fuser.returncode in (0, 1), 'device query failed')
    holders = {}
    for pid in fuser.stdout.split():
        require(pid.isdigit(), 'unknown dxg holder')
        try:
            holders[int(pid)] = Path('/proc', pid.decode(), 'comm').read_text().strip()
        except FileNotFoundError:
            holders[int(pid)] = 'exited'
    private = data / 'holders'
    private.mkdir(mode=0o700, exist_ok=True)
    snapshot = encode(dict(time=now(), holders=holders))
    (private / label).write_bytes(snapshot)
    busy = subprocess.run(['pgrep', '-x', '|'.join(name[:15] for name in WORKLOADS)], capture_output=True)
    require(busy.returncode == 1, 'workload detected')
    return dict(dxg_holders=len(holders), snapshot=sha(snapshot), smi_rc=smi.returncode,
                smi_use=0 if use else None, workload_matches=0)


def launch(case, price, proof, timed, data=DATA):
    args = [case[key] for key in ('dest', 'M', 'N', 'K', 'layout', 'dtype', 'solution_index')]
    args.extend([uid_number(case['uid']), case['symbol'], case['grid'], case['threads'], *case['words']])
    design = [[len(price['arms']), price['traversal'], price['calls'] if timed else 0, case['mt'][0], case['mt'][2]]]
    for tag in price['arms']:
        endpoint = price['ends'][tag]
        axes = sum({'rows': 1, 'cols': 2}[axis] for axis in endpoint['axes'])
        module, image = '-', '-'
        if tag in ('panel', 'strip'):
            module, image = data / 'pack' / proof[tag]['module'], proof[tag]['image']
            require(sha(module.read_bytes()) == image and case['symbol'] == proof[tag]['symbol'], 'wrong remap')
        design.append([tag, endpoint['word'], axes, module, image])
    return [data / PROBE.name, *map(str, args)], ''.join(' '.join(map(str, fields)) + '\n' for fields in design).encode()


def run_case(directory, item, timed, data=DATA):
    case, price, proof = item
    args, stream = launch(*item, timed, data)
    raw = directory / case['id']
    require(not raw.exists(), 'duplicate attempt')
    env = dict(ENV, PT_AXIS_LOCKED='1')
    if timed:
        env['PT9_EVENTS'] = '1'
    started = time.time()
    try:
        result = subprocess.run(args, env=env, capture_output=True, input=stream, timeout=90)
        stdout, stderr, code = result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code = error.stdout or b'', error.stderr or b'', -9
    payload = stdout + b'\nSTDERR\n' + stderr
    raw.write_bytes(payload)
    record = dict(id=case['id'], uid=case['uid'], index=case['solution_index'], t0=round(started, 6),
                  dt=round(time.time() - started, 6), rc=code, transcript=sha(payload), status='invalid')
    if code == 0:
        try:
            record.update(decode(*item, stdout, stderr, timed))
        except ValueError as error:
            record['reason'] = str(error)
    else:
        reason = re.search(rb'^REJECT ([a-zA-Z0-9 -]{1,48})$', stdout, re.M)
        record['reason'] = reason[1].decode() if reason else 'incomplete probe'
        if record['reason'] == 'OFF pick mismatch':
            record['status'] = 'different_incumbent'
    return record


def locked(keys, timed, steering):
    started = time.monotonic()
    descriptors = [int(entry.name) for entry in Path('/proc/self/fd').iterdir()
                   if entry.resolve() == Path.home() / 'pt-locks/gpu-local.lock']
    require(len(descriptors) == 1, 'expected inherited gpu-lock.sh descriptor')
    fcntl.flock(descriptors[0], fcntl.LOCK_EX | fcntl.LOCK_NB)
    label = ('events-' if timed else 'pilot-') + str(time.time_ns())
    initial = device_check(label + '-start')
    items = forecast()
    require(steering == sha(STEERING.read_bytes()), 'steering changed; review before continuing')
    if timed:
        subprocess.run([PTQ, 'check-frozen', PROTOCOL], check=True)
        require(parse(PROTOCOL.read_bytes())['signatures'] == signatures(), 'build drift')
        previous = read_lines(RECEIPTS) if RECEIPTS.exists() else []
        require([row['id'] for row in previous] + keys == list(items)[:len(previous) + len(keys)], 'non-prefix')
        require(not any(row['status'] == 'invalid' for row in previous[-1:]), 'review last refusal')
    directory = DATA / ('events' if timed else label)
    directory.mkdir(exist_ok=True)
    records = []
    destination = RECEIPTS if timed else directory / 'gates.jsonl'
    with destination.open('a') as output:
        for key in keys:
            if time.monotonic() - started > 445:
                break
            record = dict(run_case(directory, items[key], timed), chunk=label)
            output.write(line(record))
            output.flush()
            records.append(record)
            print(key, record['status'], record.get('reason', ''), flush=True)
            if record['status'] == 'invalid':
                break
    final = device_check(label + '-end')
    elapsed = round(time.monotonic() - started, 3)
    require(records and elapsed < 600, 'lock horizon')
    valid = [record for record in records if record['status'] == 'ok']
    meta = dict(chunk=label, initial=initial, final=final, lock_s=elapsed, at=now(),
                steering=steering, commit=git('rev-parse', 'HEAD'), first=records[0]['id'], last=records[-1]['id'],
                statuses=Counter(record['status'] for record in records),
                receipts_sha256=sha(''.join(map(line, records)).encode()))
    if timed:
        meta['protocol'] = sha(PROTOCOL.read_bytes())
        with CHUNKS.open('a') as stream:
            stream.write(line(meta))
    else:
        (directory / 'meta.json').write_bytes(encode(meta))
    kind = 'events' if timed else 'untimed'
    summary = f"{meta['first']}..{meta['last']}: {len(valid)}/{len(records)} gated, {kind}, {elapsed}s lock"
    ledger(kind, summary, **meta)
    require(not any(record['status'] == 'invalid' for record in records), 'review rejected receipt')


def run(args):
    items = forecast()
    timed = args.action == 'run'
    steering = sha(STEERING.read_bytes())
    while True:
        if timed:
            count = len(read_lines(RECEIPTS)) if RECEIPTS.exists() else 0
            keys = list(items)[count:min(args.until, count + args.batch)]
            if not keys:
                return
        else:
            keys = args.ids
            require(keys and set(keys) <= items.keys(), 'unknown probe')
        command = [LOCK, '-w', '120', sys.executable, '-B', '-m', 'gfx1201_9.worker',
                   '_events' if timed else '_pilot', steering, *keys]
        subprocess.run(command, check=True)
        if not timed:
            return
        time.sleep(3)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['pilot', 'seal', 'run', '_pilot', '_events'])
    parser.add_argument('ids', nargs='*')
    parser.add_argument('--until', type=int, default=224)
    parser.add_argument('--batch', type=int, default=12, choices=range(1, 25))
    args = parser.parse_args()
    if args.action == 'seal':
        seal()
    elif args.action.startswith('_'):
        locked(args.ids[1:], args.action == '_events', args.ids[0])
    else:
        run(args)

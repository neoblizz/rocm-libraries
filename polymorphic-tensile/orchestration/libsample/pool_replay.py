#!/usr/bin/env python3
"""Usage on the primary pool: pool_replay.py baseline|batch NEW_RUN_DIR [--wave PATH].

Run the frozen eight-shard replay under ptpool, then emit a ptq ledger-add payload.
"""
import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
import re
import signal
import statistics
import subprocess
import time


HERE = Path(__file__).resolve().parent
GPUS = range(8)
PANEL = 'b547fbaf75c6dbb7b4075a0ca7cb988992fc26c5e5d39c1eb4a5081be1de7730'
HOLDOUT = 'fad9b2caf938faef4d04ba123ec19d054455910a8bae27385858d845ab2dd76b'


def holdout(row):
    return ((row['dtype'], row['layout']) == ('f16', 'TN') or
            (row['K'] >= 8192 and max(row['M'], row['N']) >= 16384 and min(row['M'], row['N']) >= 512))


def prepare(wave, dest, panel_hash):
    panel = []
    expected = []
    for gpu in GPUS:
        shard = json.loads((wave / f'shard{gpu}.json').read_text())
        reference = (wave / f'res{gpu}.jsonl').read_text().splitlines()
        positions = range(0, 192, 6)
        if panel_hash == HOLDOUT:
            positions = [pos for pos, row in enumerate(shard) if pos not in range(0, 192, 6) and holdout(row)]
        rows = [shard[pos] for pos in positions]
        results = [reference[pos] for pos in positions]
        panel.extend(rows)
        expected.extend(map(json.loads, results))
        (dest / f'in{gpu}.json').write_text(json.dumps(rows))
    if hashlib.sha256(json.dumps(panel, sort_keys=True).encode()).hexdigest() != panel_hash:
        raise ValueError('wave 1 shard content changed')
    if [row['id'] for row in panel] != [row['id'] for row in expected]:
        raise ValueError('wave 1 results misaligned')
    return expected


def measure(pool, worker, dest):
    def command(option):
        return subprocess.check_output(['bash', pool, option], text=True)

    if sorted(map(int, command('gpus').split())) != list(GPUS) or 'locked:' in command('status'):
        raise RuntimeError('pool not idle')
    meta = json.loads(command('meta').replace('\t', ' '))
    if meta['power_cap_w'] != [750] * 8 or not meta['sku'] or not meta['clocks']:
        raise RuntimeError('expected eight 750 W GPUs with SKU and clocks')
    meta['rocm'] = Path('/opt/rocm/.info/version').read_text().strip()
    meta['worker_sha256'] = hashlib.sha256(worker.read_bytes()).hexdigest()
    if worker.name == 'libsample_worker2.py' and meta['worker_sha256'] != json.loads(
            (pool.parent / 'freeze.json').read_text())['worker_sha256']:
        raise ValueError('baseline worker changed since wave 1')
    (dest / 'meta.json').write_text(json.dumps(meta))
    locked = '''
        set -eu
        test "$HIP_VISIBLE_DEVICES" = "$PT_GPU"
        touch ready"$PT_GPU"
        until test -e start; do kill -0 "$2" && test ! -e release || exit 1; sleep .05; done
        python3 "$1" "in$PT_GPU.json" "out$PT_GPU.jsonl" >"log$PT_GPU" 2>&1
        touch done"$PT_GPU"
        until test -e release; do kill -0 "$2" || exit 1; sleep .1; done
    '''
    processes = []
    try:
        for gpu in GPUS:
            processes.append(subprocess.Popen(['bash', pool, 'run', str(gpu), 'bash', '-c',
                                               locked, 'worker', worker, str(os.getpid())],
                                              cwd=dest, start_new_session=True))
        deadline = time.monotonic() + 15
        while not all((dest / f'ready{gpu}').exists() for gpu in GPUS):
            if time.monotonic() > deadline or any(proc.poll() is not None for proc in processes):
                raise RuntimeError('could not acquire all eight locks')
            time.sleep(.05)
        samples = []
        start = time.monotonic()
        (dest / 'start').touch()
        with (dest / 'use.jsonl').open('w') as output:
            while not all((dest / f'done{gpu}').exists() for gpu in GPUS):
                if any(proc.poll() is not None for proc in processes):
                    raise RuntimeError('worker failed; see run directory')
                raw = subprocess.check_output(['/opt/rocm/bin/rocm-smi', '--showuse'], text=True,
                                              stderr=subprocess.DEVNULL, timeout=10)
                values = list(map(int, re.findall(r'GPU use \(%\): (\d+)', raw)))
                if len(values) != len(GPUS):
                    raise RuntimeError('missing utilization sample')
                samples.extend(values)
                print(json.dumps([time.monotonic() - start, values]), file=output, flush=True)
                time.sleep(.3)
        elapsed = max((dest / f'done{gpu}').stat().st_mtime for gpu in GPUS) - (dest / 'start').stat().st_mtime
    finally:
        (dest / 'release').touch()
        for proc in processes:
            if not (dest / 'start').exists() and proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
            proc.wait()
    return dict(meta=meta, seconds=elapsed, samples=len(samples), mean_gpu_pct=statistics.mean(samples),
                idle_pct=100 * samples.count(0) / len(samples))


def compare(expected, dest):
    actual = []
    for gpu in GPUS:
        actual.extend(map(json.loads, (dest / f'out{gpu}.jsonl').read_text().splitlines()))
    if [row['id'] for row in expected] != [row['id'] for row in actual]:
        raise ValueError('missing, reordered or extra replay rows')
    mismatches = []
    checks = Counter()
    by_axis = Counter()
    flips = Counter()
    matches = 0
    for old, new in zip(expected, actual):
        keys = (old.keys() | new.keys()) - {'t0', 'dt'}
        changes = sorted(key for key in keys if key not in new or key not in old or new[key] != old[key])
        if changes:
            mismatches.append([old['id'], changes])
        checks.update(new.get('observed', {}).values())
        for key, value in old.get('observed', {}).items():
            axis = key.rsplit('_', 1)[1]
            group = 'protected' if axis in old['prediction']['axis_su_on'] else 'unprotected'
            if key.startswith('uso1_'):
                group = 'uso1'
            by_axis[group] += 1
            verdict = new.get('observed', {}).get(key)
            if verdict == value:
                matches += 1
            else:
                flips[f'{group}:{value}->{verdict}'] += 1
    (dest / 'differences.json').write_text(json.dumps(mismatches))
    return dict(rows=len(actual), status=Counter(row['status'] for row in actual), checks=checks,
                checks_matched=matches, rows_changed=len(mismatches), reference_checks=by_axis, flips=flips)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['baseline', 'batch'])
    parser.add_argument('dest', type=Path)
    parser.add_argument('--wave', type=Path, default=Path.home() / 'pt-pool')
    parser.add_argument('--holdout', action='store_true', help='use the disjoint exact-replay panel')
    args = parser.parse_args()
    args.dest.mkdir()
    panel_hash = HOLDOUT if args.holdout else PANEL
    expected = prepare(args.wave, args.dest, panel_hash)
    worker = HERE / ('libsample_worker2.py' if args.mode == 'baseline' else 'libsample_batch.py')
    result = measure((args.wave / 'ptpool.sh').resolve(), worker, args.dest)
    result.update(compare(expected, args.dest))
    rate = result['rows'] * 3600 / result['seconds']
    result.update(kind='codex-poolbatch-' + args.mode + ('-holdout' if args.holdout else ''),
                  kernels_per_hour=rate, panel_sha256=panel_hash,
                  summary=f"{rate:.0f} rows/h, {result['mean_gpu_pct']:.2f}% GPU, "
                          f"{result['rows_changed']} rows changed vs wave 1")
    (args.dest / 'result.json').write_text(json.dumps(result))
    print(result['summary'])
    return int(bool(result['rows_changed']))


if __name__ == '__main__':
    raise SystemExit(main())

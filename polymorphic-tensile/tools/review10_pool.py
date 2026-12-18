#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_pool.py [commit trace_path archive_dir] (default: exposed C)."""

from collections import Counter
from datetime import datetime
import json
from math import isclose
from pathlib import Path
from statistics import mean
import sys

from review10_gate import batch, blob, require, sha


def stamp(text):
    value = datetime.fromisoformat(text)
    require(value.tzinfo is not None, 'ambiguous clock')
    return value.timestamp()


def metadata(record):
    require(record['power_cap_w'] == [750] * 8 and record['skus'] == ['M3000100'] * 8 and record['clocks'], 'pool')


def bracket(folder, windows):
    local, remote, final = map(float, folder.with_suffix('.clock').read_text().split())
    offset = (local + final) / 2 - remote
    require(local < final and windows['clock_bracket_s'] == [local, remote, final] and windows['offset_s'] == offset
            and windows['uncertainty_s'] == (final - local) / 2, 'clock bracket')
    return remote, offset


def telemetry(folder, windows, gpus):
    raw = (folder / 'use.jsonl').read_bytes()
    samples = [(stamp(time), values) for time, *values in map(json.loads, raw.splitlines())]
    require(sha(raw) == windows['use_sha256'] and len(samples) == windows['samples'] and samples
            and all(len(values) == len(gpus) and all(0 <= value <= 100 for value in values) for _, values in samples)
            and all(left[0] < right[0] for left, right in zip(samples, samples[1:])), 'telemetry')
    return samples


def utilization(samples, low, high, window, index=None):
    values = [value for time, readings in samples if low <= time <= high
              for position, value in enumerate(readings) if index is None or index == position]
    require(values and isclose(window['idle_pct'], 100 * values.count(0) / len(values)) and
            isclose(window['mean_busy_pct'], mean(values)), 'utilization')
    if index is not None:
        require(window['samples'] == len(values) and window['seconds'] == high - low, 'worker window')


def attest(folder, report, start, gpus):
    ledger = list(map(json.loads, (folder / 'ledger.jsonl').read_bytes().splitlines()))
    require(ledger == report['ledger'] and ledger[0]['kind'] == ledger[-1]['kind'] == 'pool-sample'
            and len({entry['tranche'] for entry in ledger}) == 1, 'ptq ledger')
    workers = [entry for entry in ledger if entry['kind'] != 'pool-sample']
    require(len(workers) == 2 * len(gpus), 'worker count')
    for gpu in gpus:
        before, after = [entry for entry in workers if entry['gpu'] == str(gpu)]
        require(before['kind'] == 'timed-start' and after['kind'] == 'timed-exit' and after['returncode'] == 0
                and before['prediction'] == after['prediction'] and before['commit'] == after['commit'] == start['commit']
                and before['sha256'] == after['sha256'] == start['freeze']
                == sha(blob(start['commit'], before['prediction'].removeprefix('polymorphic-tensile/'))), 'ptq seal')
        for worker in (before, after):
            metadata(worker['meta'])


def audit(commit='117f0c31d76', path='graph/perfwave9/c-C.json', archive=Path.home() / 'pt-data/codex-perfwave9/C2'):
    folder = Path(archive)
    report = json.loads(blob(commit, path))
    windows = report['windows']

    def read(name):
        return json.loads((folder / (name + '.json')).read_bytes())

    start, end = read('start'), read('end')
    gpus = start['gpus']
    require(start == report['start'] and end == report['end'] and end['codes'] == [0] * len(gpus)
            and len(set(gpus)) == len(gpus) and set(gpus) <= set(range(8)) and start['jobs'] == len(report['rows']), 'run')
    metadata(start['before'])
    metadata(end['after'])
    attest(folder, report, start, gpus)
    remote, offset = bracket(folder, windows)
    samples = telemetry(folder, windows, gpus)
    release = stamp(read('release')['started'])
    stop = stamp(end['ended'])
    require(remote <= stamp(start['started']) <= release < stop and windows['suite_s'] == stop - release
            and windows['including_locks_s'] == stop - stamp(start['started'])
            and abs(release + offset - stamp(windows['dispatch'])) < .0011, 'suite')
    utilization(samples, release, stop, windows)
    full = [value for _, values in samples for value in values]
    require(isclose(windows['including_locks_idle_pct'], 100 * full.count(0) / len(full)), 'lock idle')
    barrier = {gpu: stamp(read(f'primary{gpu}')['finished']) for gpu in gpus}
    bounds, counts = {}, Counter()
    for index, gpu in enumerate(gpus):
        ready, exit_record = read(f'ready{gpu}'), read(f'exit{gpu}')
        low, high = stamp(exit_record['started']), stamp(exit_record['finished'])
        window = windows['per_gpu'][str(gpu)]
        require(ready['gpu'] == read(f'primary{gpu}')['gpu'] == exit_record['gpu'] == gpu and ready['kfd_idle']
                and stamp(start['started']) <= stamp(ready['ready']) <= release <= low <= barrier[gpu] <= high <= stop
                and exit_record['batches'] == window['batches'] and abs(stamp(window['begin']) - low - offset) < .0011
                and abs(stamp(window['end']) - high - offset) < .0011, gpu)
        utilization(samples, low, high, window, index)
        bounds[gpu] = [low, high]
    names = set(report['batches'])
    for suffix in ('out', 'err', 'json'):
        require({entry.stem for entry in folder.glob('gpu*-*.' + suffix)} == names, 'batch files')
    seen = {'rows': {}, 'replicates': {}}
    starts, repeats, ends = [], [], []
    for name in sorted(names):
        filename = folder / (name + '.json')
        info, stream = batch(filename)
        gpu = info['gpu']
        require(name == f'gpu{gpu}-{counts[gpu]:04}' and next(stream) == report['device'] and
                report['batches'][name] == dict(sha256=sha(filename.read_bytes()), stdout=info['stdout_sha256'],
                                                **{key: info[key] for key in ('started', 'finished', 'replicate')}), name)
        counts[gpu] += 1
        low, high = stamp(info['started']), stamp(info['finished'])
        require(bounds[gpu][0] <= low <= high <= bounds[gpu][1], name)
        bounds[gpu][0] = high
        group = 'replicates' if info['replicate'] else 'rows'
        if info['replicate']:
            repeats.append(low)
        else:
            require(high <= barrier[gpu], name)
            starts.append(low)
            ends.append(high)
        for case in info['cases']:
            require(case not in seen[group] and report[group][case]['batch'] == name
                    and report[group][case]['gpu'] == report['rows'][case]['gpu'] == gpu, case)
            seen[group][case] = gpu
    require(all(counts[gpu] == windows['per_gpu'][str(gpu)]['batches'] for gpu in gpus)
            and all(seen[group].keys() == report[group].keys() for group in seen)
            and max(ends) <= max(barrier.values()) <= min(repeats), 'coverage or replica barrier')
    print('GPUs', len(gpus), 'batches', len(names), 'primary', len(seen['rows']), 'repeat', len(seen['replicates']),
          'barrier gap s', min(repeats) - max(ends))
    print('first batch midpoint corrected', datetime.fromtimestamp(min(starts) + offset).astimezone().isoformat(),
          'half bracket s', windows['uncertainty_s'], 'suite s', stop - release, 'idle %', windows['idle_pct'])
    return report


if __name__ == '__main__':
    audit(*sys.argv[1:])

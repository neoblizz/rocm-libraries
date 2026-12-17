#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_clock.py RESULT_COMMIT {smoke,clock} (no GPU)."""

from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
from statistics import mean, median
import subprocess
import sys

from review_wave1 import require


def git(*args):
    return subprocess.check_output(['git', *args])


def blob(commit, name):
    return git('show', f'{commit}:polymorphic-tensile/{name}')


def sha(raw):
    return sha256(raw).hexdigest()


def audit(commit, mode):
    log = list(map(json.loads, blob(commit, f'orchestration/ledger/busyrate9-{mode}.jsonl').splitlines()))
    pool, end = log[0], log[-1]
    freeze = pool['commit']
    git('merge-base', '--is-ancestor', freeze, commit)
    time = datetime.fromisoformat(git('show', '-s', '--format=%cI', freeze).decode().strip())
    path = f'graph/busyrate9/{mode}.json'
    manifest = blob(freeze, path)
    plan = json.loads(manifest)
    registry = json.loads(blob(freeze, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + path]
    require(sha(manifest) == registry['sha256'] == pool['sha256'] and manifest == blob(commit, path), path)
    corrected = datetime.fromisoformat(pool['started']) + timedelta(seconds=51.5)
    require(datetime.fromisoformat(registry['time']) <= time < corrected, 'order')
    for source, digest in plan['staged'].items():
        require(sha(blob(freeze, source)) == digest, source)
    for name in ('clock.cpp', 'counters.hpp'):
        require(sha(blob(freeze, 'tools/busyrate9/' + name)) == plan['files'][name], name)
    print(mode, freeze[:11], sha(manifest), time.isoformat(), pool['started'], 'margin', (corrected-time).total_seconds())
    require(end['codes'] == [0] * len(plan['shards']), 'pool failure')
    require({row['gpu'] for row in log[1:-1]} == plan['shards'].keys(), 'GPU coverage')
    for gpu in plan['shards']:
        start, capture, shard, exit_row = [row for row in log[1:-1] if row['gpu'] == gpu]
        require(start['kind'] == 'timed-start' and exit_row['kind'] == 'timed-exit'
                and start['commit'] == exit_row['commit'] == freeze
                and start['sha256'] == exit_row['sha256'] == sha(manifest)
                and exit_row['returncode'] == capture['rc'] == 0, gpu)
        require(datetime.fromisoformat(start['started']) <= datetime.fromisoformat(capture['started'])
                < datetime.fromisoformat(capture['ended']) <= datetime.fromisoformat(end['ended']), gpu)
        for meta in (start['meta'], shard['after_meta']):
            require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], gpu)
        lines = capture['stdout']
        require(sha(('\n'.join(lines) + '\n').encode()) == capture['stdout_sha256']
                and capture['stderr_sha256'] == sha(b'') and lines[-1] == 'END', gpu)
        yield gpu, plan['design'], lines


def samples(design, lines):
    tick = int(lines[0].split()[-2]) / 1e6
    expected = {(block, loops, fill['groups']) for block in range(design['repeats'])
                for loops in design['loops'] for fill in design['prediction']}
    for count, stamps in zip(lines[5:-1:2], lines[6:-1:2], strict=True):
        fields = count.split()
        block, loops = map(int, fields[1:3])
        groups = int(fields[11])
        expected.remove((block, loops, groups))
        duration = int(fields[10]) - int(fields[9])
        values = list(map(int, fields[14:]))
        clocks, busy, duty, waves = (values[off:off + 8] for off in range(0, 32, 8))
        stamps = list(map(int, stamps.split()[1:]))
        groups_die, cycles, ticks = (stamps[off::3] for off in range(3))
        require(len(values) == 32 and len(stamps) == 24 and sum(waves) == groups * 4
                and waves == [4 * value for value in groups_die]
                and all(0 < active <= total for active, total in zip(busy, clocks)), 'counters')
        offsets = [total - duration * tick * clock / wall for total, clock, wall in zip(clocks, cycles, ticks)]
        yield (loops, groups, duration, tick * sum(cycles) / sum(ticks), clocks, sum(duty), offsets,
               duration / float(fields[13]))
    require(not expected, 'missing dispatch')


def main(commit, mode):
    prices, cells = defaultdict(list), defaultdict(list)
    events = []
    for gpu, design, lines in audit(commit, mode):
        data = list(samples(design, lines))
        if mode == 'smoke':
            print('raw GHz vs stamps', mean(data[0][4]) / data[0][2], data[0][3],
                  'raw x4 duty', 4 * data[-1][5] / (304 * mean(data[-1][4])))
            continue
        correction = [median(column) for column in zip(*(row[6] for row in data if row[0] <= 64))]
        for loops, groups, duration, rate, clocks, duty, _, ratio in data:
            events.append(ratio)
            if loops == 1024:
                prices[groups].append(rate)
            if loops >= 256:
                corrected = [value - bias for value, bias in zip(clocks, correction)]
                require(min(corrected) > 0, gpu)
                cells[loops, groups, gpu].append((abs(mean(corrected) / duration / rate - 1),
                                                abs(duty / mean(corrected) - groups) / 304))
    if cells:
        print('GHz', {groups: median(rates) for groups, rates in sorted(prices.items())})
        print('events outside 10%', sum(abs(value - 1) > .1 for value in events), '/', len(events))
        for length in (256, 1024):
            errors = [tuple(map(median, zip(*values))) for key, values in cells.items() if key[0] == length]
            print(length, 'max errors', list(map(max, zip(*errors))), 'failed',
                  sum(max(pair) > .05 for pair in errors), '/', len(errors))


if __name__ == '__main__':
    main(*sys.argv[1:])

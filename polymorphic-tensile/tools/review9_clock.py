#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_clock.py RESULT_COMMIT {smoke,clock,traffic,array,cohort} (no GPU)."""

from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
from math import isclose
from statistics import mean, median, stdev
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
    for name in (('traffic.cpp',) if mode in ('traffic', 'array', 'cohort') else ('clock.cpp', 'counters.hpp')):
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


def traffic(commit):
    (gpu, design, lines), = audit(commit, 'traffic')
    control = blob('301c0b838cf', 'graph/busyrate9/clocks.json')
    rates = json.loads(control)['compute_clocks_ghz']
    require(sha(control) == design['control_sha256'] and rates == [row['ghz'] for row in design['groups']], 'prior')
    profile = blob(commit, 'graph/busyrate9/stream.json')
    result = json.loads(profile)
    require(gpu == '7' and len(lines) == 102 and lines[0].endswith(' 100000 1'), 'traffic scope')
    observed = defaultdict(list)
    for index, line in enumerate(lines[1:29]):
        tag, block, fill, event, *rest = line.split()
        counts, cycles, ticks = (list(map(int, rest[offset::3])) for offset in range(3))
        groups = 76 * (1 + (index // 4 + index) % 4)
        require(tag == 'MIX' and int(block) == index // 4 and int(fill) == groups == sum(counts)
                and len(rest) == 24 and min(counts + cycles + ticks) > 0 and float(event) > 0, index)
        observed[groups, 'ghz'].append(sum(cycles) / (10 * sum(ticks)))
        observed[groups, 'direct_cycles'].append(sum(cycles) / groups)
    for index, line in enumerate(lines[29:-1]):
        tag, block, size, *values = line.split()
        count = 1 << (16, 18, 20, 22, 24, 26, 27, 28)[(index // 8 + index) % 8]
        require(tag == 'STREAM' and int(block) == index // 8 and int(size) == count, index)
        control, write, reduce, both = map(float, values)
        for name, value in zip(('control', 'write', 'reduce', 'consecutive', 'interaction'),
                               (control, write, reduce, both, both - write - reduce)):
            observed[count, name].append(value)
    rows = {row['groups']: row for row in result['mixed']}
    rows.update({row['bytes']: row for row in result['stream_us']})
    for (size, name), values in observed.items():
        record = rows[size][name]
        require(record['n'] == len(values) and isclose(record['median'], median(values), abs_tol=1e-10)
                and isclose(record['sd'], stdev(values), abs_tol=1e-10), (size, name))
    rates = [median(observed[groups, 'ghz']) for groups in (76, 152, 228, 304)]
    require(all(isclose(rate, observed_rate) for rate, observed_rate in
                zip(result['compute_clocks_ghz'], rates, strict=True)), 'clock table')
    print('profile', sha(profile), rates, 'drop', 100 * (1 - rates[-1] / rates[0]))
    print('paired excess us', [median(values) for (_, name), values in observed.items() if name == 'interaction'])


def array(commit, mode):
    rates, overlap = defaultdict(list), defaultdict(list)
    invalid = set()
    bad_rates = 0
    positions = 28 if mode == 'array' else 60
    solo_end, shared_start = 0, float('inf')
    for gpu, design, lines in audit(commit, mode):
        require(design['solo_profile_sha256'] == sha(blob('7b0205ff430', 'graph/busyrate9/stream.json')), 'solo pin')
        data = iter(lines[1:-1])
        for phase, steps in ([(0, 16)] if gpu == '7' else []) + [(1, 16), (1, 32), (1, 4)]:
            for index in range(positions):
                start, finish = next(data).split(), next(data).split()
                fill = 76 * (1 + (index + index // 4) % 4)
                require(start[:3] == ['WINDOW', str(phase), str(steps)] and
                        finish[:3] == ['MIX', str(index // 4), str(fill)], 'order')
                begin, end, warm, tail = map(float, start[3:7])
                if mode == 'cohort' and int(start[7]):
                    invalid.add((steps, index))
                duration = warm + float(finish[3]) + tail
                require(min(warm, tail, float(finish[3])) > 0 and end - begin + 2 >= duration, 'duration')
                if phase:
                    shared_start = min(shared_start, begin)
                    overlap[steps, index].append((end - duration, begin + warm, end - tail, begin + duration))
                else:
                    solo_end = max(solo_end, end)
                dice = list(map(int, finish[4:]))
                require(len(dice) == 24 and sum(dice[::3]) == fill and min(dice) > 0, 'stamp')
                rate = sum(dice[1::3]) / sum(dice[2::3]) / 10
                bad_rates += not 0 < rate < 2.2
                rates[steps, fill, gpu if phase else 'solo'].append((index, rate))
        require(next(data, None) is None, 'extra slots')
    require(solo_end < shared_start and len(overlap) == 3 * positions, 'no isolation')
    margins = []
    for key, window in overlap.items():
        require(len(window) == 8, 'card count')
        openings, starts, ends, closings = zip(*window)
        margins.append(min(min(starts) - max(openings), min(closings) - max(ends)))
        if margins[-1] <= 0:
            invalid.add(key)
    print('minimum margin us', min(margins), 'bad aggregate rates', bad_rates, 'excluded', sorted(invalid))
    if mode == 'array':
        require(bad_rates == 6 and len(invalid) == 1, 'historical refusal')
        print('rejected in full')
        return
    result = json.loads(blob(commit, 'graph/busyrate9/array-rates.json'))
    require(invalid == {(int(move), index) for move, indices in result['rejected'].items() for index in indices},
            'exclusion rule')
    for key, samples in rates.items():
        retained = [rate for index, rate in samples if (key[0], index) not in invalid]
        require(len(retained) >= 7 and all(0 < rate < 2.2 for rate in retained), key)
        rates[key] = retained
    profiles = {row['pressure']: row['ghz'] for row in result['profiles']}
    require(profiles[0] == json.loads(blob('301c0b838cf', 'graph/busyrate9/clocks.json'))['compute_clocks_ghz'], 'R2')
    for steps in (32, 16, 4):
        clocks = [median(median(rates[steps, fill, str(gpu)]) for gpu in range(8)) for fill in (76, 152, 228, 304)]
        require(all(isclose(value, rate) for value, rate in zip(clocks, profiles[16 / steps], strict=True)), steps)
        print('pressure', 16 / steps, 'GHz', clocks)
    for record in result['neighbors']:
        solo, loaded = [rates[16, record['groups'], gpu] for gpu in ('solo', '7')]
        shift = 100 * (median(loaded) / median(solo) - 1)
        resolved = abs(shift) > 1 and (max(solo) < min(loaded) or max(loaded) < min(solo))
        require(isclose(shift, record['delta_pct'], abs_tol=1e-10) and resolved == record['resolved'], 'neighbor')
        print(record['groups'], shift, resolved)


def main(commit, mode):
    if mode in ('array', 'cohort'):
        return array(commit, mode)
    if mode == 'traffic':
        return traffic(commit)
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

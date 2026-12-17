#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.meter [--write]. Replay raw SDK captures on CPU."""

import argparse
from collections import Counter
from datetime import datetime
import math
from statistics import mean, median, stdev

from busyrate9.acquire import OUT
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified


CLOCK = 'fb40be9df716753fc958e254b8d3cd2d36c15733'
METRICS = ['METRIC ' + name + ' DIMENSION_INSTANCE:1 ' +
           ('DIMENSION_SHADER_ENGINE:4 ' if name.startswith('SQ') else '') + 'DIMENSION_XCC:8'
           for name in ('GRBM_COUNT', 'GRBM_GUI_ACTIVE', 'SQ_BUSY_CU_CYCLES', 'SQ_WAVES')]
DEVICE = 'DEVICE gfx942 304 70226015 70226015 2100000'
GROUPS = (76, 152, 228, 304)
LOOPS = (16, 64, 256, 1024)


def archive(name, pin):
    path = ROOT / f'orchestration/ledger/busyrate9-{name}.jsonl'
    raw = path.read_bytes()
    rows = list(map(parse, raw.splitlines()))
    forecast = OUT / (name + '.json')
    digest = sha(verified(forecast, pin))
    frozen = parse(forecast.read_bytes())
    registry = git('show', f'{pin}:polymorphic-tensile/orchestration/ledger/frozen.json')
    require(parse(registry)[forecast.relative_to(ROOT.parent).as_posix()]['sha256'] == digest, 'unfrozen')
    first, last = rows[0], rows[-1]
    devices = list(frozen['shards'])
    expected = sum(map(len, frozen['shards'].values()))
    require(Counter(row['kind'] for row in rows) == {'busyrate9-pool': 1, 'timed-start': len(devices),
            'busyrate9-capture': expected, 'busyrate9-shard': len(devices), 'timed-exit': len(devices),
            'busyrate9-pool-end': 1}, 'incomplete pool ledger')
    require(first['kind'] == 'busyrate9-pool' and last['kind'] == 'busyrate9-pool-end'
            and first['commit'] == pin and first['sha256'] == digest and last['codes'] == [0] * len(devices)
            and set(devices) <= set(first['free']) and all(first['before'][int(gpu)] == 0 for gpu in devices)
            and datetime.fromisoformat(first['started']).timestamp() > int(git('show', '-s', '--format=%ct', pin)),
            'wrong pool, freeze or order')
    captures = []
    post = {}
    for gpu, shard in frozen['shards'].items():
        run = [row for row in rows if row.get('gpu') == gpu]
        require([entry['kind'] for entry in run] == ['timed-start'] + ['busyrate9-capture'] * len(shard)
                + ['busyrate9-shard', 'timed-exit'], 'wrong device order')
        start, end = run[0], run[-1]
        require(start['commit'] == pin and start['sha256'] == digest and end['returncode'] == 0
                and all(end[key] == value for key, value in start.items() if key not in ('time', 'kind')),
                'inconsistent ptq guard')
        for meta in (start['meta'], run[-2]['after_meta']):
            require(meta['power_cap_w'] == [750.] * 8 and meta['skus'] == ['M3000100'] * 8
                    and len(meta['clocks'].split(';')) == 16, 'device metadata')
        require(run[-2]['rocm'] == '7.2.0', 'runtime')
        post[gpu] = run[-2]['after_use']
        prior = first['started']
        for item, expected_case in zip(run[1:-2], shard, strict=True):
            require(item['id'] == expected_case['id'] and item['argv_sha256'] == sha(encode(expected_case['argv']))
                    and prior < item['started'] < item['ended'] < last['ended'] and item['rc'] == 0
                    and item['stderr_sha256'] == sha(b'')
                    and item['stdout_sha256'] == sha(('\n'.join(item['stdout']) + '\n').encode()), 'capture')
            prior = item['ended']
            captures.append(item)
    loads = [load[int(gpu)] for _, load in last['samples'] for gpu in devices]
    seconds = (datetime.fromisoformat(last['ended']) - datetime.fromisoformat(first['started'])).total_seconds()
    return frozen, captures, dict(pin=pin, sha256=sha(raw), forecast=digest, before=first['before'],
                                  after=last['after'], post=post, idle=loads.count(0), readings=len(loads),
                                  start=first['started'], end=last['ended'], seconds=seconds)


def dispatch(line, sequence):
    fields = line.split()
    require(len(fields) == 46 and fields[0] == 'COUNT', 'invalid dispatch width')
    block, arm, part, seq, dispatch_id, agent, queue, kernel, start, end, groups, width = map(int, fields[1:13])
    event = float(fields[13])
    grbm, busy, quads, waves = [list(map(int, fields[pos:pos + 8])) for pos in (14, 22, 30, 38)]
    require(seq == sequence and start > 0 and end > start and math.isfinite(event) and event > 0
            and min(groups, width, agent, queue, kernel) > 0 and width % 64 == 0
            and sum(waves) == groups * (width // 64) and min(waves + quads) >= 0 and sum(quads) > 0
            and all(0 <= active <= clocks and clocks > 0 for active, clocks in zip(busy, grbm)), 'counter guard')
    return dict(block=block, arm=arm, part=part, groups=groups, width=width, id=dispatch_id,
                agent=agent, queue=queue, kernel=kernel, start=start, end=end, duration_ns=end - start,
                event_ns=event, grbm=grbm, busy=busy, cu=quads, waves=waves)


def validate_order(entries):
    require(len({(item['agent'], item['queue']) for item in entries}) == 1 and all(
        left['end'] <= right['start'] and left['id'] < right['id'] for left, right in zip(entries, entries[1:])),
        'callback order')


def stamp(line, item, wall_khz):
    fields = line.split()
    require(len(fields) == 25 and fields[0] == 'STAMP', 'invalid clock probe')
    counts, cycles, ticks = [list(map(int, fields[pos::3])) for pos in (1, 2, 3)]
    require(min(counts + cycles + ticks) > 0 and [count * 4 for count in counts] == item['waves'], 'XCC mapping')
    unit = wall_khz / 1.e6
    item['surplus'] = [clocks - item['duration_ns'] * duration * unit / elapsed
                       for clocks, duration, elapsed in zip(item['grbm'], cycles, ticks)]
    item['direct_ghz'] = sum(cycles) * unit / sum(ticks)
    item['cu_units'] = sum(item['cu']) / sum(cycles)


def rates(item, offsets):
    duration, event = item['duration_ns'], item['event_ns']
    clocks = mean(item['grbm'])
    active = mean(item['busy'])
    adjusted = [raw - surplus for raw, surplus in zip(item['grbm'], offsets, strict=True)]
    effective = mean(adjusted)
    require(math.isclose(active / event, (active / clocks) * (clocks / duration) * (duration / event)),
            'scope decomposition')
    return dict(corrected_cycles=effective, positive=min(adjusted) > 0, raw_ghz=clocks / duration,
                gui=active / clocks, scope=duration / event, busy_event=active / event,
                ghz=effective / duration, duty=sum(item['cu']) / (304 * effective) if effective > 0 else None)


def summary(values):
    return dict(n=len(values), median=median(values), sd=stdev(values), low=min(values), high=max(values))


def ladder():
    frozen, runs, receipt = archive('clock', CLOCK)
    design = frozen['design']
    require(design['loops'] == list(LOOPS) and design['repeats'] == 7 and len(runs) == 8, 'design')
    data, offsets, checks = [], {}, []
    for capture in runs:
        lines = capture['stdout']
        require(lines[:5] == [DEVICE + ' 100000 1', *METRICS] and lines[-1] == 'END' and len(lines) == 230,
                'clock header or length')
        gpu = capture['gpu']
        rows = []
        for seq, (counter, reference) in enumerate(zip(lines[5:-1:2], lines[6:-1:2], strict=True)):
            item = dispatch(counter, seq)
            block, step = divmod(seq, 16)
            require((item['block'], item['arm'], item['groups'], item['width'], item['part']) ==
                    (block, LOOPS[step % 4], GROUPS[(step // 4 + block) % 4], 256, 0), 'ladder order')
            stamp(reference, item, 100000)
            rows.append(item)
        validate_order(rows)
        require(len({row['kernel'] for row in rows}) == 1, 'multiple probe kernels')
        controls = [row['surplus'] for row in rows if row['arm'] in LOOPS[:2]]
        offsets[gpu] = list(map(median, zip(*controls)))
        for row in rows:
            row.update(rates(row, offsets[gpu]))
        for groups in GROUPS:
            for loops in LOOPS[2:]:
                block = [row for row in rows if row['groups'] == groups and row['arm'] == loops]
                clock_error = median(abs(row['ghz'] / row['direct_ghz'] - 1) for row in block)
                duty_error = median(abs(row['duty'] - groups / 304) if row['duty'] is not None else 1 for row in block)
                checks.append(dict(gpu=gpu, groups=groups, loops=loops, clock_error=clock_error,
                                   duty_error=duty_error, supported=all(row['positive'] for row in block)
                                   and clock_error <= .05 and duty_error <= .05))
        data.extend(rows)
    supported = [loops for loops in LOOPS[2:] if all(check['supported'] for check in checks if check['loops'] >= loops)]
    table = []
    for loops in LOOPS:
        for groups in GROUPS:
            subset = [row for row in data if row['arm'] == loops and row['groups'] == groups]
            table.append(dict(groups=groups, loops=loops, **{name: summary([row[name] for row in subset])
                for name in ('direct_ghz', 'cu_units', 'scope', 'gui', 'raw_ghz', 'ghz', 'duration_ns')},
                duty_median=median(row['duty'] for row in subset if row['positive'])))
    clocks = [row['direct_ghz']['median'] for row in table if row['loops'] == LOOPS[-1]]
    return dict(schema='busyrate9/clocks/1', instrument=receipt, samples=len(data), offsets=offsets,
                ladder=table, validation=checks, compute_clocks_ghz=clocks,
                min_cycles=min(supported) * 256 if supported else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = ladder()
    publish(OUT / 'clocks.json', encode(result), args.write)
    print(result['compute_clocks_ghz'], result['min_cycles'])
    for loops in LOOPS[2:]:
        checks = [row for row in result['validation'] if row['loops'] == loops]
        print(loops, sum(row['supported'] for row in checks), 'of', len(checks),
              *(max(row[key] for row in checks) for key in ('clock_error', 'duty_error')))

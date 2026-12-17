#!/usr/bin/env python3
"""Usage: probe.py reduce REGISTRATION_SHA ACQUISITION_SHA; pure reader evidence reducer."""

import math
from statistics import mean, median, stdev

from guard import check

DELTA_C = 1 - 1 / (31 * 361)


def signal(values, floor):
    check(len(values) == 9 and math.isfinite(floor) and floor >= 0, 'signal support')
    direction = 1 if median(values) > 0 else -1
    return direction if (abs(median(values)) > floor
                         and sum(direction * value > 0 for value in values) >= 8) else 0


def observations(blocks, size, burst, intensity):
    def one(block):
        pairs = [block['slots'][burst, intensity, arm] for arm in range(5)]
        spread, aligned, padded, control, hot = [mean(item['us'] for item in pair) for pair in pairs]
        mirror = [abs(pair[0]['us'] - pair[1]['us']) / 2 for pair in pairs]
        pad = control - padded
        gap = aligned - spread - pad
        mhz = mean(item['mhz'] for item in pairs[4])
        instructions = (size << 20) * intensity / (2 * 304 * 256)
        work = 4 * instructions / mhz
        return dict(spread=spread, aligned=aligned, hot=hot, padded=padded, gap=gap,
                    relative=gap / spread, pad=pad, noise=max(mirror[:4]), pad_noise=max(mirror[2:4]),
                    mhz=mhz, effective_mhz=block['issue_mhz'], isa_us=work,
                    xcd_min=min(item['lo'] for pair in pairs for item in pair),
                    xcd_max=max(item['hi'] for pair in pairs for item in pair))

    return [one(block) for block in blocks]


def contrast(rows, baseline):
    def column(key):
        return [row[key] for row in rows]

    middle = {key: median(column(key)) for key in rows[0]}
    gap_sd, pad_sd = stdev(column('gap')), stdev(column('pad'))
    pad_floor = max(pad_sd, middle['pad_noise'], .01 * middle['padded'])
    floor = max(gap_sd, middle['noise'], .01 * middle['spread'], abs(middle['pad']))
    pad_direction = signal(column('pad'), pad_floor)
    direction = signal(column('gap'), floor)
    hot, eligible, dominant = [], 0, 0
    for row, ref in zip(rows, baseline):
        extra = row['hot'] - ref['hot']
        hot.append(extra)
        test = (row['isa_us'] > 0 and abs(extra / row['isa_us'] - 1) <= .25
                and abs(row['effective_mhz'] / row['mhz'] - 1) <= .25)
        eligible += test
        dominant += (test and max(ref['spread'], ref['aligned']) < min(extra, row['isa_us'])
                     and extra <= min(row['spread'], row['aligned']))
    return dict(medians=middle, sd_us=gap_sd, sd_fraction=stdev(column('relative')),
                floor_us=floor, pad_floor_us=pad_floor, pad_direction=pad_direction,
                direction=direction if not pad_direction else 0, raw_direction=direction,
                hot_increment_us=median(hot), eligible_blocks=eligible, dominant_blocks=dominant,
                xcd_groups=[min(column('xcd_min')), max(column('xcd_max'))])


def compare(low, high, summaries):
    difference = [right['relative'] - left['relative'] for left, right in zip(low, high)]
    left, right = summaries
    sd = stdev(difference)
    floor = max(sd, math.hypot(*(point['floor_us'] / point['medians']['spread'] for point in summaries)))
    separated = 2 * left['xcd_groups'][1] <= 4 * right['xcd_groups'][0]
    return dict(relative=median(difference), sd=sd, floor=floor,
                direction=signal(difference, floor) if separated else 0, separated=separated)


def admission(pitches):
    def supported(items):
        return (sum(item['direction'] == 1 for item in items) >= 2
                and not any(item['direction'] < 0 for item in items))

    def endpoint(items):
        return median(item['medians']['relative'] for item in items) / DELTA_C

    check(len(pitches) == 3, 'pressure pitch support')
    low = [point['1:0'] for point in pitches]
    high = [point['4:0'] for point in pitches]
    pressure = [point['pressure'] for point in pitches]
    clean = all(item['separated'] for item in pressure) and all(
        item['pad_direction'] == 0 for item in low + high)
    if not (clean and supported(high) and supported(pressure)):
        return None
    first = endpoint(low) if supported(low) else 0.0
    last = endpoint(high)
    if last >= first >= 0:
        return dict(b1=first, b4=last, low_admitted=supported(low))
    return None


def excess(knots, kib):
    check(math.isfinite(kib) and kib >= 0, 'invalid demand')
    if knots is None:
        return 0.0
    first, last = knots['b1'], knots['b4']
    if kib <= 152:
        return first * (kib / 152)
    if kib >= 608:
        return last
    return first + (last - first) * ((kib - 152) / 456)


def exposure(pitches, both):
    ratios = []
    for point in pitches:
        base, loaded = point['4:0'], point['4:384']
        denominator = base['medians']['gap']
        ratio = loaded['medians']['gap'] / denominator if denominator else None
        loaded['absolute_gap_ratio'] = ratio
        if (base['direction'] == loaded['direction'] == 1 and loaded['dominant_blocks'] >= 8
                and ratio is not None and 0 < ratio <= 1):
            ratios.append(ratio)
    return median(ratios) if both and len(ratios) == 6 else None


def service(counts, second, size, arm):
    hit, miss = counts['TCC_HIT_sum'], counts['TCC_MISS_sum']
    reads, small = counts['TCC_EA0_RDREQ_sum'], counts['TCC_EA0_RDREQ_32B_sum']
    fabric = 32 * small + 64 * (reads - small)
    expected = 0 if size == 19 or arm == 4 else size << 20
    expected_hit = 0 if expected else 1
    cycles = second['TCC_CYCLE_sum']
    requests = second['TCC_EA0_RDREQ_sum']
    peak = second['DEMAND_MAX_RDREQ']
    stall = second['TCC_EA0_RDREQ_DRAM_CREDIT_STALL_sum']
    waves = counts['SQ_WAVES_sum'] == second['SQ_WAVES_sum'] == 1216
    failures = [name for name, valid in [('waves', waves), ('work', hit + miss > 0 and small <= reads),
                                         ('stall', cycles > 0 and 0 <= stall <= cycles),
                                         ('level', second['TCC_EA0_RDREQ_LEVEL_sum'] >= 0),
                                         ('peak', 0 <= peak <= requests <= 128 * peak)] if not valid]
    if failures:
        return dict(counts=counts, service_counts=second, waves_match=waves, quarantined=failures)
    return dict(counts=counts, service_counts=second, waves_match=waves, quarantined=[],
                inflight=second['TCC_EA0_RDREQ_LEVEL_sum'] / cycles,
                stalled=stall / cycles,
                max_mean=128 * peak / requests if requests else None,
                hit_rate=hit / (hit + miss), expected_hit=expected_hit,
                hit_within_10pp=abs(hit / (hit + miss) - expected_hit) <= .1,
                fabric_proxy=fabric, expected_fabric=expected,
                fabric_within_20pct=abs(fabric - expected) <= .20 * (size << 20))


def identify(device, blocks, profiles):
    from probe import BURSTS, MATH, SIZES, PITCHES, COORDS

    grid, levels, counters = {}, {}, {}
    for size in SIZES:
        levels[size] = []
        for pitch in PITCHES:
            key = f'{size}:{pitch}'
            cells = {}
            base = []
            for burst in BURSTS:
                baseline = observations(blocks[size, pitch], size, burst, 0)
                base.append(baseline)
                for intensity in MATH:
                    sample = observations(blocks[size, pitch], size, burst, intensity)
                    point = contrast(sample, baseline)
                    point['demand_kib_per_xcd'] = [4 * burst * num for num in point['xcd_groups']]
                    cells[f'{burst}:{intensity}'] = point
            cells['pressure'] = compare(*base, [cells['1:0'], cells['4:0']])
            grid[key] = cells
            levels[size].append(cells)
            counts = profiles[size, pitch]
            check(len(counts) == 2 and all(len(items) == len(COORDS) for items in counts),
                  'missing counter group')
            counters[key] = {f'{burst}:{intensity}:{arm}': service(first, second, size, arm)
                             for (burst, intensity, arm), first, second in zip(COORDS, *counts)}
    mall, hbm = (admission(levels[size]) for size in SIZES[1:])
    fraction = exposure(levels[152] + levels[1216], mall is not None and hbm is not None)
    diagnostic = [point['4:0'] for point in levels[19]]
    candidate = (all(item['xcd_groups'][1] < 64 and not item['pad_direction'] for item in diagnostic)
                 and sum(item['direction'] == 1 for item in diagnostic) >= 2
                 and not any(item['direction'] < 0 for item in diagnostic))
    return dict(schema='demand/identified/3', gpu='gfx942', hardware=device,
                admitted=dict(mall=mall, hbm=hbm, exposure=fraction), l2_candidate=candidate,
                service_diagnostics=counters, cells=grid)

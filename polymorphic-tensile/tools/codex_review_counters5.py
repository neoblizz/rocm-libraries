#!/usr/bin/env python3
"""Usage: codex_review_counters5.py [EXT_REV] — offline replay of the published CDNA receipts only."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from math import isfinite
import re
from statistics import mean, stdev

from codex_review_backtest5 import check
from codex_review_counterguard5 import ALT, ORIGINAL
from codex_review_counterplan5 import ALTERNATE, EDIT, FREEZE, HASH, IDENTITY, LAYOUT, frozen, layouts
from codex_review_freeze5 import parse, sha
from codex_review_pub4 import ancestor, git, published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap


PREFIXES = {'gfx942': 'afa480b82b3', 'gfx950': '60862ab666d'}
CONTINUE = 'e55fea68500'
HARDWARE = {'gfx942': ('0x74a9', 304), 'gfx950': ('0x75a3', 256)}
LIMITS = {'gfx942:12': .125, 'gfx942:22': .25, 'gfx942:3': .25,
          'gfx950:11': 1.e-12, 'gfx950:30': .01, 'gfx950:9': .01}
LAUNCH = 'skTiles skSplit tiles final effective isDynamic reduction totalItems dpOnly numQueues'.split()
WAVES = tuple(f'PT_W_X{part}' for part in range(8))
INSTRUCTIONS = tuple(f'PT_C_X{part}' for part in range(8))
BASE = {'PT_BUSY', *WAVES, *INSTRUCTIONS}
PASSES = {
    'core': BASE | {'PT_QCYC', 'PT_CUCYC', 'TCC_HIT_sum', 'TCC_MISS_sum', 'TCC_ATOMIC_sum'},
    'fabric': BASE | {'TCC_EA0_RDREQ_sum', 'TCC_EA0_RDREQ_DRAM_sum', 'TCC_BUBBLE_sum', 'TCC_EA0_RDREQ_32B_sum'},
}


def stamp(value):
    date = datetime.fromisoformat(value)
    require(date.tzinfo == timezone.utc and date.isoformat(timespec='microseconds') == value, 'bad UTC')
    return date.timestamp()


def time_of(revision):
    return int(git('show', '-s', '--format=%ct', revision))


def digest(*values):
    require(all(re.fullmatch('[0-9a-f]{64}', value) for value in values), 'absent digest')


def provenance(receipt, device, arch, pins):
    previous = time_of(FREEZE)
    prefix = PREFIXES[arch]
    segments = [(receipt['prefix'], prefix), (receipt, CONTINUE)]
    offsets = []
    for segment, revision in segments:
        require(segment['arch'] == arch and segment['images'] == pins['images'][arch]
                and segment['plan_commit'] == git('rev-parse', FREEZE).decode().strip()
                and segment['plan_sha256'] == HASH and segment['names'] == [], 'wrong plan, image or frame')
        check(segment.get('explicit_uso'), 0 if arch == 'gfx950' else None, 'USO override')
        for field, source in [('collector_sha256', 'tools/origami_ext/acquire.py'), ('fe2', 'bench/remote/fe2_run.py'),
                              ('fe3', 'bench/remote/fe3_xcc.py')]:
            require(segment[field] == sha(revision, source), 'collector binding')
        equipment = segment['equipment']
        require(equipment['model'] == HARDWARE[arch][0] and equipment['runtime'] == '7.2.0'
                and equipment['driver'] == '6.16.13' and set(equipment['idle']) ==
                ({'before'} if revision == prefix else {'before', 'after'}), 'equipment provenance')
        digest(segment['available_sha256'], segment['definitions_sha256'])
        require(segment['definitions_sha256'] == receipt['definitions_sha256'], 'counter set changed')
        started = stamp(segment['start'])
        require(started > previous, 'registration chronology')
        offsets.append(round(started - time_of(revision), 3))
        previous = started
    digest(receipt['raw_sha256'], device['prefix_sha256'])
    require(receipt['objects'] == device['objects'] and receipt['identity_sha256'] == sha(CONTINUE, IDENTITY)
            and receipt['layout_sha256'] == sha(ALTERNATE, LAYOUT)
            and receipt['lock_sha256'] == sha(CONTINUE, 'orchestration/gpu-lock.sh')
            and receipt['wrapper_sha256'] == sha(CONTINUE, 'tools/origami_ext/collect.sh'), 'continuation')
    print(arch, 'recorded start minus collector commit (s)', offsets)


def dispatches(slot, header, identity, plan, pin, mode):
    for key in ('header', 'words'):
        check(slot[key], header if key == 'header' else header[1:3], key)
    digest(slot['agent_sha256'], slot['csv_sha256'])
    check(slot['launch'], {key: pin[key] for key in LAUNCH if pin[key]} if pin['final'] else None, 'schedule')
    roles = [('main', plan)] + ([('post', plan['helper'])] if plan['helper'] else [])
    last = 0
    for event, (role, shape) in zip(slot['dispatches'], roles, strict=True):
        require(event['role'] == role and event['symbol_sha256'] == identity[role]['symbol_sha256'], 'role pin')
        require(all(type(event[field]) is int and event[field] > 0 for field in
                    ('agent', 'queue', 'dispatch', 'kernel_id', 'correlation', 'grid', 'wg', 'duration_ns')),
                'dispatch fields')
        require(event['dispatch'] > last and event['agent'] == event['queue'] == 2
                and (event['grid'], event['wg']) == (shape['grid'], shape['wg']), 'launch geometry')
        last = event['dispatch']
        counts = event['counts']
        require(counts.keys() == PASSES[mode] and all(type(count) is int and count >= 0 for count in counts.values())
                and counts['PT_BUSY'] > 0 and 64 * sum(map(counts.get, WAVES)) == shape['grid'] * shape['wg'],
                'counter identity or wave count')
    return [event['counts'] for event in slot['dispatches']]


def collect(receipt, arch, device, pins, projected, changes):
    arms = sorted(key for key in projected if key.startswith(arch + ':'))
    provenance(receipt, device, arch, pins)
    calls = [(key, -1, 'verify') for key in arms]
    calls.extend((key, repeat, mode) for repeat, order in enumerate((arms, reversed(arms)))
                 for key in order for mode in ('core', 'fabric'))
    cases = {key: {} for key in arms}
    last = stamp(receipt['prefix']['start'])
    for number, (slot, (key, repeat, mode)) in enumerate(zip(receipt['slots'], calls, strict=True)):
        if number == len(arms) + 1:
            require(stamp(receipt['start']) > last, 'prefix overlap')
            last = stamp(receipt['start'])
        plan = projected[key]
        family = key.rsplit(':', 1)[0]
        pin = pins['records'][family]['pins'][plan['pin']]
        segment = 'prefix' if number <= len(arms) else 'continuation'
        for name, value in dict(arm=key, mode=mode, repeat=repeat, index=int(pin['index']), uid=pin['uid'],
                                segment=segment, rc=0, plan_sha256=HASH).items():
            check(slot[name], value, name)
        digest(slot['stdout'], slot['stderr'])
        require(last <= stamp(slot['start']) < stamp(slot['end']), 'event order')
        last = stamp(slot['end'])
        if mode == 'verify':
            error = slot['norm']
            require(type(error) is float and isfinite(error) and 0 <= error < LIMITS[family], 'validation')
        else:
            identity = device['cases'][key]
            header = changes.get(key, identity)['header']
            cases[key][repeat, mode] = dispatches(slot, header, identity, plan, pin, mode)
    require(last < stamp(receipt['end']) < time_of(ORIGINAL), 'bad end or publication clock')
    print(arch, len(arms), 'verification receipts;', len(calls), 'calls;',
          sum(len(events) for case in cases.values() for events in case.values()), 'profiled dispatches')
    return cases


def fetch(counts):
    large, small, reads = (counts[name] for name in ('TCC_BUBBLE_sum', 'TCC_EA0_RDREQ_32B_sum', 'TCC_EA0_RDREQ_sum'))
    require(large + small <= reads, 'negative residual requests')
    return 64 * (reads + large) - 32 * small


def reduce_arm(groups, plan, units, original):
    core = [groups[repeat, 'core'][0] for repeat in range(2)]
    fabric = [groups[repeat, 'fabric'][0] for repeat in range(2)]
    reads = [fetch(event) for event in fabric]
    proxy = [event['TCC_EA0_RDREQ_DRAM_sum'] for event in fabric]
    require(proxy == [event['TCC_EA0_RDREQ_sum'] for event in fabric], 'changed MC request counts')
    sums = Counter(core[0]) + Counter(core[1])
    hits, misses = sums['TCC_HIT_sum'], sums['TCC_MISS_sum']
    hit = hits / (hits + misses)
    cycles = [sum(event['PT_BUSY'] for event in group) for group in groups.values()]
    factor = 4 / (sums['PT_BUSY'] * units)
    waves = sums['PT_QCYC'] * factor
    atomics = [event['TCC_ATOMIC_sum'] for event in core]
    instructions = [sum(map(group[0].get, INSTRUCTIONS)) for group in groups.values()]
    helper = [group[1] for group in groups.values() if len(group) == 2]
    helper_mfma = [sum(map(event.get, INSTRUCTIONS)) for event in helper]
    extra = [fetch(event) for event in helper if 'TCC_BUBBLE_sum' in event]
    expected = plan['predicted']
    observed = dict(l2_hit=hit, hits=hits, misses=misses, busy_samples=cycles, busy_cycles_sum=mean(cycles),
                    busy_sd=stdev(cycles), fabric_samples=reads, fabric_sd=stdev(reads), fabric_bytes=mean(reads),
                    helper_mfma=helper_mfma or None, helper_fabric_bytes=extra or None, mc_destined_requests=proxy,
                    mean_waves_per_cu=waves, busy_cu_fraction=factor * sums['PT_CUCYC'], atomics=atomics,
                    mfma=instructions, mall_hit=None, hbm_bytes=None, partial_bytes=None)
    error = dict(l2_pp=100 * (hit - expected['l2_hit']), busy_pct=100 * (mean(cycles) / expected['busy_cycles_sum'] - 1),
                 fabric_pct=100 * (mean(reads) / expected['fabric_read_bytes'] - 1))
    agrees = dict(geometry_and_waves=True, mfma=instructions == [expected['mfma']] * 4 and not any(helper_mfma),
                  atomics=atomics == [expected['arrivals'] + expected['ticket_count']] * 2,
                  within_assumed_ceiling=waves <= expected['mean_wave_ceiling'], l2=abs(error['l2_pp']) <= 10,
                  fabric=abs(error['fabric_pct']) <= 20, busy=abs(error['busy_pct']) <= 20,
                  mall=None, hbm=None, partial_bytes=None, stolen_items=None)
    stagger = plan['effective_su']
    return dict(observed=observed, error=error, agreement=agrees, original_packet_match=original,
                pre_partial_su=stagger, traversal_su=0 if expected['partial_writes'] and plan['pin'] != 'inc' else stagger)


def differences(first, last, fabric):
    return dict(l2_pp=100 * (last['l2_hit'] - first['l2_hit']),
                fabric_pct=100 * (last[fabric] / first[fabric] - 1),
                busy_pct=100 * (last['busy_cycles_sum'] / first['busy_cycles_sum'] - 1))


def compare(rows, projected, comparisons):
    results = {}
    for key in rows.keys() & comparisons.keys():
        source = comparisons[key]['before']
        endpoints = (source, key)
        first, last = [rows[arm]['observed'] for arm in endpoints]
        forecast = differences(*(projected[arm]['predicted'] for arm in endpoints), 'fabric_read_bytes')
        actual = differences(first, last, 'fabric_bytes')
        scatter = stdev(100 * (right / left - 1) for left, right in
                        zip(first['busy_samples'], last['busy_samples'], strict=True))
        results[key] = dict(before=source, observed=actual, predicted=forecast, paired_busy_sd_pp=scatter,
                            original_packet_match=all(rows[arm]['original_packet_match'] for arm in endpoints),
                            same_sign={name: value * actual[name] > 0 for name, value in forecast.items()})
    return results


def summary(rows, pairs):
    for field in ('mfma', 'atomics', 'l2', 'fabric', 'busy', 'within_assumed_ceiling'):
        print(field, sum(row['agreement'][field] for row in rows.values()), end='; ')
    print('pairs', len(pairs))
    for field in ('busy_pct', 'fabric_pct', 'l2_pp'):
        print(field, sum(row['same_sign'][field] for row in pairs.values()), 'same sign;',
              sum(row['predicted'][field] == 0 for row in pairs.values()), 'ties')
        if field != 'l2_pp':
            points = [Contrast(key, key.rsplit(':', 1)[0], pairs[key]['predicted'][field], pairs[key]['observed'][field])
                      for key in sorted(pairs)]
            score = bootstrap(points, seed=5105)
            print('case median log, zero, gap CI, rho', score['points'][1], score['intervals'][1], score['rho'])
    for key in sorted(pairs):
        item = pairs[key]
        if key.endswith('sk4_ws'):
            require(abs(item['observed']['busy_pct']) < item['paired_busy_sd_pp'], 'resolved stealing?')
            print(key, 'main atomics', *(rows[arm]['observed']['atomics'] for arm in (item['before'], key)))


def audit(target):
    require(ancestor(ALTERNATE, ORIGINAL) and ancestor(ORIGINAL, target.rev), 'bad history')
    pins, original, pairs, _ = frozen(target)
    devices, layout = layouts(target)
    changes = layout['changes']
    projected = original | {key: change['projection'] for key, change in changes.items()}
    reports = parse(target.text(EDIT))['measured_delta']
    diagnostic = parse(target.text(ALT))
    check(diagnostic['predicted_delta'], parse(published('codex-origami-ext', ALTERNATE).text(ALT))['predicted_delta'],
          'moved sensitivity')
    require(set(reports) == set(HARDWARE) and set(reports['gfx942']) ==
            {'arch', 'interpretation', 'mismatched', 'primary', 'receipt_sha256'}, 'merged frames')
    for arch, (_, units) in HARDWARE.items():
        path = f'graph/origami/counter-{arch}.json'
        receipt = parse(target.text(path))
        report = reports[arch] if arch == 'gfx950' else diagnostic['measured_delta']
        require(sha(ORIGINAL, path) == sha(target.rev, path) == report['receipt_sha256'] and receipt['arch'] == arch
                and report['primary'] is (arch == 'gfx950') and report['mismatched'] ==
                sorted(key for key in changes if key.startswith(arch + ':')), 'wrong admission')
        check({name: report[name] for name in reports[arch]}, reports[arch], 'frame')
        events = collect(receipt, arch, devices[arch], pins, projected, changes)
        rows = {key: reduce_arm(groups, projected[key], units, key not in changes) for key, groups in events.items()}
        contrasts = compare(rows, projected, pairs)
        check(report['rows'], rows, 'endpoints')
        check(report['contrasts'], contrasts, 'contrasts')
        summary(rows, contrasts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default='7d52d08c789')
    audit(published('codex-origami-ext', parser.parse_args().revision))

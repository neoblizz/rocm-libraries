#!/usr/bin/env python3
"""Usage: codex_review_transpose_time.py 5f7fb92f5c8 R57/square [--local ARCHIVE] [--peer REV]. No GPU."""

import argparse
from collections import Counter
from math import comb, expm1, isfinite, log1p
from pathlib import Path
import re
from statistics import correlation, fmean, geometric_mean, median, stdev
import struct
import subprocess
from tempfile import TemporaryDirectory

from codex_review_graphrows import Snapshot, exact
from codex_review_phase3 import keyed
from codex_review_queue import require
from codex_review_retrograph import read
from codex_review_ring import CASES, DEVICE, SCOPED, ranks, sha
from codex_review_ring_images import manifest
from codex_review_transpose import CASES5, EDIT, FREEZE, compare
from codex_review_transpose_log import CANDIDATE, GATES, HARDENED, HOT, SEALED, load, packet, preflight, raw


FIRST = 'b6ef2b61077'
PUBLISHED = '8d2a7eab45b56938168e9f672379a12584db6abfef3afcd5c33e738f914c35d3'
SUMMARY = 'data/codex_col_transpose_summary.csv'
SENSITIVITY = 'data/codex_col_transpose_sensitivity.csv'
PAIRS = ('N/A', 'E/A', 'T/A', 'P/A', 'P/T', 'P/E', 'T/E', 'E/N', 'T/N', 'P/N')
WARNING = 'Warning: Resource leak detected by SharedSignalPool, 2 Signals leaked.\n'


def event(text, launches):
    require(re.fullmatch(r'(0|[1-9]\d*)\.\d{9}', text), 'event format')
    value = float(text)
    require(isfinite(value) and 0 < value * launches < 180e6, 'event range')
    milliseconds, = struct.unpack('<f', struct.pack('<f', value * launches / 1000))
    require(f'{milliseconds * 1000 / launches:.9f}' == text, 'elapsed float precision or units')
    return value


def acquire(name, index, record, host, item, evidence, seen):
    pin, kind, rows, columns, depth, launches = CASES[name]
    arms = 'AENTP' if name == HOT else 'AENT'
    width = 2 * len(arms)
    receipts, general = evidence
    header = [DEVICE, f"START bench {name} {kind} {rows} {columns} {depth} {SCOPED[pin]} {item['uid']}"]
    header += ['DISPATCH ' + ' '.join(map(str, packet(name, arm, item)[0])) for arm in arms]
    size = rows * columns * (2 if kind == 'hh' else 4)
    header += [f'VALID {arm} general 0 {size} {columns} ' + ' '.join(general[arm]) for arm in arms]
    require(set(record) == {'exit', 'host', 'err', 'lines'} and isinstance(record['exit'], int)
            and not isinstance(record['exit'], bool) and record['exit'] == 0
            and record['host'] == host and record['err'] in ('', WARNING), (name, index, 'invocation'))
    lines = record['lines']
    require(lines[:len(header)] == header and lines[-1] == f'COMPLETE bench {name}'
            and len(lines) == len(header) + width**2 + 1, (name, index, 'extent or dispatch'))
    times, blocks = [], []
    for local in range(width):
        rotation, reversal = divmod(local, 2)
        first = arms[rotation:] + arms[:rotation]
        if reversal:
            first = first[::-1]
        samples = {arm: [] for arm in arms}
        for slot, arm in enumerate(first + first[::-1]):
            expected = f'SLOT {width * index + local} {slot} {arm} {receipts[arm]} {launches}'
            fields = lines[len(header) + local * width + slot].split(' ')
            require(len(fields) == 13 and fields[:6] == expected.split(), (name, index, local, slot))
            values = tuple(event(value, launches) for value in fields[6:])
            times.append(values)
            samples[arm].append((median(values), fmean(values)))
        blocks.append((first, samples))
    identity = tuple(times)
    require(identity not in seen, (name, index, 'duplicate events'))
    seen.add(identity)
    return blocks


def delta(ratios):
    return (geometric_mean(ratios) - 1) * 100


def compare_locks(locks, physical):
    test, control = physical.split('/')
    primary, average, outer, inner, all_blocks = [], [], [], [], []
    for blocks in locks:
        by_order, means = {True: [], False: []}, []
        for order, samples in blocks:
            first = order.index(test) < order.index(control)
            for position, output in [(0, by_order[first]), (1, means)]:
                numerator, denominator = [sum(item[position] for item in samples[arm]) for arm in (test, control)]
                output.append(numerator / denominator)
        require(len(by_order[True]) == len(by_order[False]) == len(blocks) // 2, 'unbalanced order')
        ratios = by_order[True] + by_order[False]
        primary.append(delta(ratios))
        average.append(delta(means))
        outer.append(delta(by_order[True]))
        inner.append(delta(by_order[False]))
        all_blocks.extend(100 * (ratio - 1) for ratio in ratios)
    require(len(primary) == 32 and ranks(len(primary)) == (10, 23), 'independent acquisition count')
    ordered = sorted(primary)
    return primary, dict(median_pct=median(primary), low_pct=ordered[9], high_pct=ordered[22], sd_pp=stdev(primary),
                         positive_locks=sum(value > 0 for value in primary), lock_mean_pct=fmean(primary),
                         event_mean_pct=median(average), outer_pct=median(outer), inner_pct=median(inner),
                         block_sd_pp=stdev(all_blocks))


def summarize(name, locks, gates, forecast, reports, diagnostics):
    baseline = median(value for blocks in locks for _, block in blocks for value, _ in block['A'])
    _, noise = compare_locks(locks, 'N/A')
    floor = noise['sd_pp']
    centered = abs(noise['median_pct']) <= floor <= 1
    for label in PAIRS:
        physical = label if name == HOT else label.replace('P', 'E')
        if physical == 'E/E':
            continue
        primary, results = compare_locks(locks, physical)
        low, high = results['low_pct'], results['high_pct']
        sign = 'slower' if low > 0 else 'faster' if high < 0 else 'unresolved'
        band = ('inside' if -floor <= low and high <= floor else 'outside') if centered else 'noisy'
        saved = reports.pop((name, label))
        exact(saved, timed_pair=physical, locks=32, blocks_per_lock=len(locks[0]), sign=sign, band=band,
              A_unequal=gates[name, 'A']['bad_elements'], A_first=gates[name, 'A']['first_bad_col'],
              P_unequal=gates[name, 'P']['bad_elements'])
        results.update(A_us=baseline, null_sd_pp=floor)
        if label in forecast:
            results['predicted_pct'] = forecast[label]
        else:
            require(not saved['predicted_pct'], (name, label, 'invented forecast'))
        compare({key: float(saved[key]) for key in results}, results, (name, label))
        halves = median(primary[:16]), median(primary[16:])
        lag = correlation(primary[1:], primary[:-1])
        if label in ('N/A', 'E/A', 'T/A', 'T/N') or name == HOT:
            print(name, label, 'pred', forecast.get(label, '-'), 'delta/lo/hi/null/means/outer/inner/halves/lag1',
                  *(round(value, 5) for value in (median(primary), low, high, floor, results['event_mean_pct'],
                                                  results['outer_pct'], results['inner_pct'], *halves, lag)), sign, band)
        if physical == label:
            adjacent = sorted(delta([1 + left / 100, 1 + right / 100])
                              for left, right in zip(primary[::2], primary[1::2], strict=True))
            first, last = ranks(len(adjacent))
            paired = median(adjacent), adjacent[first - 1], adjacent[last - 1]
            if diagnostics is not None:
                actual = diagnostics.pop((name, label))
                fields = ('first16_pct', 'last16_pct', 'lag1', 'paired_locks_pct', 'paired_low_pct', 'paired_high_pct')
                compare({key: float(actual[key]) for key in fields}, dict(zip(fields, (*halves, lag, *paired), strict=True)),
                        (name, label, 'sensitivity'))
            if label in ('N/A', 'T/A') or (name == HOT and label in ('P/A', 'P/N')):
                print('adjacent', name, label, first, last, *(round(value, 6) for value in paired))


def records(snapshot, experiment):
    pattern = read(snapshot, 'patterns/col-transpose-issue-lag')
    require(pattern['enable'] is False and pattern['admissible_for_parity'] is False, 'no enable')
    require(experiment['forecast'] == FREEZE and experiment['evidence_commit'] == FIRST and
            experiment['sha256'] == PUBLISHED and experiment['candidate'] == CANDIDATE and
            experiment['baseline'] == FREEZE and experiment['n_locks_per_cell'] == 32 and
            experiment['date'] == '2026-12-16' and experiment['arch'] == 'gfx1201', 'experiment identity')
    require(set(experiment['cells']) == set(CASES5), 'experiment roster')
    total = 0
    for name, cell in experiment['cells'].items():
        lines = [number for number, row in snapshot.csv(GATES).items() if row['cell'] == name]
        require(lines == list(range(min(lines), max(lines) + 1)), name)
        require(cell['column_and_path'] == f'{GATES}:{min(lines)}-{max(lines)}' and
                cell['P_is_E'] is (name != HOT), name)
        expected = {}
        for number, saved in snapshot.csv(SUMMARY).items():
            pair = saved['pair']
            if saved['cell'] != name or saved['timed_pair'] != pair or pair.endswith('/N'):
                continue
            require(cell['A_us'] == float(saved['A_us']) and cell['null_sd_pp'] == float(saved['null_sd_pp'])
                    and cell['A_unequal'] == int(saved['A_unequal']) and cell['P_unequal'] == 0, name)
            expected[pair] = dict(median_pct=float(saved['median_pct']), sign=saved['sign'], band=saved['band'],
                                  interval_pct=[float(saved['low_pct']), float(saved['high_pct'])],
                                  source=f'{SUMMARY}:{number}')
        require(expected == cell['paired'], (name, 'paired aliases or citations'))
        total += len(expected)
    hot = experiment['cells'][HOT]
    recovery = pattern['measured_recovery']
    require(recovery['cell'] == HOT and recovery['parity'] is False and recovery['gate'] == hot['column_and_path']
            and recovery['n_locks'] == 32 and recovery['null_sd_pp'] == hot['null_sd_pp'], 'recovery scope')
    for field, pair in [('trigger_vs_on', 'E/A'), ('private_vs_on', 'T/A'), ('paired_vs_trigger', 'P/E'),
                        ('paired_vs_private', 'P/T'), ('compensation_vs_on', 'P/A')]:
        require(recovery[field] == hot['paired'][pair], field)
    print('verified 34 non-alias sensitivities,', total, 'primary graph citations and 5 recovery pairs')


def chronology(root):
    def timestamp(revision):
        return int(subprocess.check_output(['git', 'show', '-s', '--format=%ct', revision]))

    gates = [(root / 'raw' / name / 'gate.json').stat().st_mtime for name in CASES5]
    timings = [(root / 'raw' / name / f'chunk{index}.json').stat().st_mtime
               for index in range(32) for name in CASES5]
    print('mtime corroboration only, forecast/build/gate/timing/publication in order',
          timestamp(FREEZE) < timestamp(HARDENED) < min(gates) <= max(gates) < min(timings)
          <= max(timings) < timestamp(FIRST), 'gate table committed before timing', timestamp(SEALED) < min(timings),
          'strict round robin', all(left < right for left, right in zip(timings[:-1], timings[1:], strict=True)))


def transfer(snapshot, square, peer):
    from codex_review_ring import panel, replay
    from codex_review_transfer import PINS, rates

    plan = 'graph/codex/external-plan.csv'
    require(peer.text(plan) == Snapshot('91115f46382').text(plan), 'forecast drift')
    quoted = keyed([row for row in peer.csv(plan).values() if row['panel'] == 'square'
                    and row['option'] == 'transpose' and row['reference'] == 'native'], 'cell')
    require(len(quoted) == 9, 'original square roster')
    summaries = keyed(snapshot.csv(SUMMARY).values(), 'cell', 'pair')
    images, cells = panel(square, '0b9ed7ad655', True)
    errors, zero, counts, identities = [], [], Counter(), set()
    for name in CASES5:
        pin, _, rows, columns, depth, _ = CASES[name]
        item, cell = images[pin], cells[name]
        replay(square, name, item, cell, True)
        for new, old in [('A', 'A'), ('T', 'R')]:
            fields, payload, _ = packet(name, new, item)
            archived = cell['probes'][old]
            require(archived['packet'] == payload.hex() and archived['binding'] == old + ' '.join(map(str, fields))[1:],
                    (name, new, 'non-equivalent packet'))
        identities.add((pin, SCOPED[pin], item['uid']))
        row = quoted.pop((name,))
        exact(row, arch='gfx1201', pin=pin, grid=fields[-2], source='tools/col_ring/panel.py:CELLS.' + name)
        expected = rates(rows, columns, depth, pin, PINS[pin].instructions)['transpose']
        price = 100 * expm1(expected)
        require(abs(float(row['predicted_pct']) - price) < 5.1e-9, name)
        measured = summaries[name, 'T/A']
        exact(measured, timed_pair='T/A', locks=32)
        observed, floor = (float(measured[key]) for key in ('median_pct', 'null_sd_pp'))
        require(isfinite(observed) and observed > -100 and 0 < floor < float('inf'), name)
        truth = log1p(observed / 100)
        errors.append(abs(expected - truth))
        zero.append(abs(truth))
        counts.update(sign=price * observed > 0, floor=abs(price - observed) <= floor, pp=abs(price - observed) <= 1,
                      zero_floor=abs(observed) <= floor, zero_pp=abs(observed) <= 1)
        print(name, 'T/A only: peer/observed/null SD/absolute pp', round(price, 6), observed, floor,
              round(abs(price - observed), 6))
    require(len(identities) == 4 and len(quoted) == 4, 'matched identity support')
    print('T/A diagnostic', dict(counts), 'median log vs zero', median(errors), median(zero))


def audit(snapshot, square, root, folder):
    for base, head in [(SEALED, FIRST), (FIRST, snapshot.rev)]:
        subprocess.run(['git', 'merge-base', '--is-ancestor', base, head], check=True)
    source = snapshot.text('data/codex_col_transpose_gfx1201.json')
    require(sha(source.encode()) == PUBLISHED and snapshot.text(SUMMARY) == Snapshot(FIRST).text(SUMMARY),
            'archive or summary drift')
    archived = load(source)
    proofs = preflight(snapshot, square, root, folder, archived)
    gates = keyed(snapshot.csv(GATES).values(), 'cell', 'arm')
    reports = keyed(snapshot.csv(SUMMARY).values(), 'cell', 'pair')
    require(len(reports) == 46, 'paired results')
    objects = manifest(square, square=True)
    frozen = read(Snapshot(FREEZE), EDIT)
    current = read(snapshot, EDIT)
    predicted = frozen['predicted']
    require(dict(current, measured=None) == frozen, 'forecast drift')
    diagnostics = None
    if current['measured'] and 'admissible_for_parity' in read(snapshot, 'patterns/col-transpose-issue-lag'):
        diagnostics = keyed(snapshot.csv(SENSITIVITY).values(), 'cell', 'pair')
        require(len(diagnostics) == 34, 'sensitivity roster')
    seen, counts = set(), Counter()
    if root:
        require({entry.name for entry in (root / 'raw').iterdir()} == set(CASES5), 'raw folder roster')
    for name in CASES5:
        item = objects[CASES[name][0]]
        cell = archived['cells'][name]
        require(set(cell) == {'gate', 'chunks'} and len(cell['chunks']) == 32, (name, 'lock count'))
        counts['gate_warnings'] += sum(entry['err'] == WARNING for entry in
                                       [cell['gate']['verify'], *cell['gate']['probes'].values()])
        if root:
            require({entry.name for entry in (root / 'raw' / name).iterdir()} ==
                    {'gate.json'} | {f'chunk{index}.json' for index in range(32)}, name)
        locks = []
        for index, record in enumerate(cell['chunks']):
            if root:
                require(record == raw(root, name, index, archived['build']), (name, index, 'raw mismatch'))
            blocks = acquire(name, index, record, archived['build']['host'], item, proofs[name], seen)
            locks.append(blocks)
            slots = len(blocks)**2
            counts.update(locks=1, blocks=len(blocks), slots=slots, events=7 * slots,
                          timed_launches=7 * slots * CASES[name][-1], warnings=bool(record['err']))
        summarize(name, locks, gates, predicted[name]['predicted_pct'], reports, diagnostics)
    require(not reports and len(seen) == 160, 'incomplete panel')
    if diagnostics is not None:
        require(not diagnostics, 'extra diagnostic rows')
        records(snapshot, current['measured'])
    if root:
        chronology(root)
    print('verified', dict(counts), 'sign coverage if independent', 1 - sum(comb(32, count) for count in range(10)) / 2**31)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('square', type=Path)
    parser.add_argument('--local', type=Path, help='also check original build and every acquisition commitment')
    parser.add_argument('--peer', help='also compare five pre-existing transpose/native prices; never P')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        current = Snapshot(args.revision)
        audit(current, args.square, args.local, Path(directory))
        if args.peer:
            transfer(current, args.square, Snapshot(args.peer))

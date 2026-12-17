#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_splits.py [igates igates2 I1] (paths to local GA3 raw directories)."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
from math import ceil, isclose
from pathlib import Path
from statistics import median, stdev
from struct import unpack_from
import sys

from review9_dp import DATA, blob, blocks_from, packets, require, sha
from review9_forecast import encoded
from review9_gate import check_case, seal
from review9_inline import exposed


PRICES = '6126bfe0f44'


def inspect():
    frames = exposed()
    raw = [blob(PRICES, f'graph/perfwave9/inline-{name}.json') for name in ('plan', 'prices', 'jobs')]
    plan, prices, jobs = map(json.loads, raw)
    require(sha(raw[0]) == prices['plan_sha256'] == jobs['plan_sha256'] and sha(raw[1]) == jobs['price_sha256'] and
            frames.keys() == jobs['jobs'].keys() == prices['rows'].keys() == plan['cases'].keys(), 'exposure')
    clock = blob(prices['clock_source'], 'graph/busyrate9/clocks.json')
    require(sha(clock) == prices['clocks_sha256'] and json.loads(clock)['compute_clocks_ghz'] ==
            prices['compute_clocks_ghz'], 'clock ladder')
    images = packets(DATA / 'inline-packed.tsv', prices, jobs)
    counts, forecasts = Counter(), defaultdict(list)
    evidence = defaultdict(dict)
    for key, (row, panel, width) in frames.items():
        case, price = plan['cases'][key], prices['rows'][key]
        cell, natural = row['cell'], row['natural']
        valid = [part for part in (1, 2, 4, 8) if (part > 1 or natural > 1) and
                 part * 32 <= cell['K'] and part <= ceil(cell['K'] / cell['DU'])]
        arms = {'S': natural, **{str(part): part for part in valid}}
        require((case['origin'], case['uid'], case['arms']) == (panel, row['uid'], arms), key)
        command = jobs['jobs'][key]['command'].split()
        require(command[:4] == [key, *(str(cell[axis]) for axis in 'MNK')] and int(command[7]) == len(arms), key)
        offset = 8
        for _ in arms:
            arm = command[offset]
            mode, forced, band, mask, index, uid, space = map(int, command[offset+1:offset+8])
            image = images.pop((key, arm, 0))
            evidence[key][arm, 0] = image
            split = arms[arm]
            require((mode, forced, band, mask, index, encoded(uid)) ==
                    (1, 0 if arm == 'S' else split, 0, 3, row['index'], row['uid']), key)
            require(image[:6] == (natural, split, space, split * row['tiles'], width, row['symbol']) and
                    command[offset+8:offset+13] == [str(image[3]), str(width), row['symbol'], sha(image[6]), '0'], key)
            control, traversal, grid, rows, cols, batch, depth = unpack_from('<7I', image[6], 4)
            require((control, grid, rows, cols, batch, depth) ==
                    (0xc000 + split, image[3], cell['M'], cell['N'], 1, cell['K']), key)
            offset += 13
            counts.update(arms=1, large=space > 256 * 2**20)
        require(len({unpack_from('<I', image[6], 8) for image in evidence[key].values()}) == 1, key)
        pairs = {f'S{part}' for part in valid if part != natural}
        if natural > 1:
            pairs.update(f'1{part}' for part in valid if part not in (1, natural))
        require(sorted(command[offset:]) == sorted(pairs) and price['delta_pct'].keys() == pairs, key)
        if natural in valid:
            require(evidence[key]['S', 0] == evidence[key][str(natural), 0], key)
        counts.update(pairs=len(pairs), aliases=natural in valid)
        for pair, values in price['delta_pct'].items():
            start, end = [price['cycles'][arm] for arm in pair]
            require(values[-1] == 0 and all(isclose(100 * (new/old - 1), value, abs_tol=1e-10)
                    for old, new, value in zip(start, end, values[:-1], strict=True)), key)
        for part, pair in case['from_one'].items():
            start, end = (price['cycles'][arm][2] for arm in pair)
            ratio = start/end if pair == 'S1' else end/start
            forecasts[natural > 1, int(part)].append(100 * (ratio - 1))
    require(not images, 'unclaimed launches')
    print('prices', sha(raw[1]), counts)
    for group in sorted(forecasts):
        print(group, len(forecasts[group]), median(forecasts[group]))
    return frames, plan, evidence, jobs


def eligible(frames, evidence, jobs):
    run = json.loads(blob('af93c27d95e', 'graph/perfwave9/inline-run.json'))
    first = json.loads(blob('af93c27d95e', 'graph/perfwave9/inline-refusal.json'))
    retained = {}
    counts = Counter()
    for key, (row, panel, width) in frames.items():
        cell = row['cell']
        allowed = {label: packet for label, packet in evidence[key].items() if packet[1] == 1 or
                   4 * cell['M'] * cell['N'] * packet[1] <= 128 * 2**20}
        original = jobs['jobs'][key]['command'].split()
        offset = 8 + int(original[7]) * 13
        rejected = [original[pos] for pos in range(8, offset, 13) if (original[pos], 0) not in allowed]
        require(rejected == run['workspace_refusals'].get(key, []) and
                first['rows'][key]['failed'] == rejected[:1], key)
        pairs = [pair for pair in original[offset:] if not set(pair).intersection(rejected)]
        arms = [field for pos in range(8, offset, 13) if original[pos] not in rejected
                for field in original[pos:pos+13]]
        require(original[:7] + [str(len(allowed))] + arms + pairs == run['jobs'][key]['command'].split(), key)
        counts.update(arms=len(allowed), pairs=len(pairs), skipped=len(rejected),
                      padded=sum(packet[2] > 128 * 2**20 for packet in allowed.values()))
        retained[key] = allowed
    print('workspace', counts)
    return retained, run


def gates(folder, frames, evidence):
    refused, counts = Counter(), Counter()
    missing = set(frames)
    for path in sorted(folder.glob('gpu*.out')):
        lines = iter(path.read_text().splitlines())
        require(next(lines).startswith('DEVICE gfx942 304 '), path.name)
        for header in lines:
            tag, key = header.split()
            require(tag == 'CASE' and key in missing, key)
            missing.remove(key)
            segment = list(iter(lambda: next(lines), 'END ' + key))
            row = frames[key][0]
            if 'STATUS 3' in segment:
                arm = next(line.split()[1] for line in reversed(segment) if line.startswith('ARM '))
                refused[arm, evidence[key][arm, 0][2] > 256 * 2**20, row['natural'] == 1] += 1
                continue
            counts.update(check_case(row, segment, evidence[key]))
    require(not missing and not counts['unprotected_mismatches'], 'incomplete or non-strict gates')
    print(folder.name, counts, 'refusals (arm, large, natural one)', refused)


def replay(folder, frames, design, evidence, run):
    frozen = '380f41c9e88'
    manifest = seal(frozen, 'inline-')
    start = json.loads((folder / 'start.json').read_bytes())
    end = json.loads((folder / 'end.json').read_bytes())
    require(start['freeze'] == sha(blob(frozen, 'graph/perfwave9/inline-freeze.json')) and
            start['commit'].startswith(frozen) and start['prices'] == run['price_sha256'] and
            end['codes'] == [0] * 8 and set(manifest['admit']['I']) == frames.keys(), 'envelope')
    for meta in (start['before'], end['after']):
        require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], 'device')
    remaining, counts = set(frames), Counter()
    starts, changes, common = [], defaultdict(list), defaultdict(list)
    prices = json.loads(blob(PRICES, 'graph/perfwave9/inline-prices.json'))['rows']
    published = {(row['case'], row['pair']): row for row in map(json.loads,
                 blob('d1497e1ee7d', 'graph/perfwave9/inline-I-pairs.jsonl').splitlines())}
    report = json.loads(blob('d1497e1ee7d', 'graph/perfwave9/inline-I.json'))
    require(start == report['start'] and end == report['end'] and len(published) == 3411, 'published sample')
    for path in sorted(folder.glob('gpu*.json')):
        batch = json.loads(path.read_bytes())
        starts.append(datetime.fromisoformat(batch['started']))
        raw = path.with_suffix('.out').read_bytes()
        require(batch['returncode'] == 0 and sha(raw) == batch['stdout_sha256'] == report['batches'][path.stem]['stdout'] and
                not path.with_suffix('.err').read_bytes(), path.name)
        lines = iter(raw.decode().splitlines())
        require(next(lines).startswith('DEVICE gfx942 304 '), path.name)
        for key in batch['cases']:
            remaining.remove(key)
            require(next(lines) == 'CASE ' + key, key)
            segment = list(iter(lambda: next(lines), 'END ' + key))
            values = blocks_from(segment)
            require(list(values) == run['jobs'][key]['command'].split()[-len(values):], key)
            for pair, observed in values.items():
                item = published.pop((key, pair))
                require(item['uid'] == frames[key][0]['uid'] and item['gpu'] == batch['gpu']
                        and item['prices'] == prices[key]['delta_pct'][pair] and all(isclose(number, item[field],
                        abs_tol=1e-10) for number, field in zip(observed, ('observed', 'floor', 'sd_pp'), strict=True)), key)
                if pair == 'S1':
                    reverse = item['reverse']
            counts.update(check_case(frames[key][0], segment, evidence[key], values))
            counts.update(pairs=len(values))
            timing = [line.split() for line in segment if line.startswith('SLOT ')]
            case = design['cases'][key]
            shared = all(case['from_one'].get(part) in values for part in ('2', '4', '8'))
            for view in ('from_natural', 'from_one'):
                for part, pair in case[view].items():
                    if pair not in values:
                        continue
                    change = values[pair][0]
                    if view == 'from_one' and pair == 'S1':
                        index = list(values).index(pair) * 32
                        slots = timing[index:index+32]
                        ratios = []
                        for block in range(8):
                            group = slots[block*4:block*4+4]
                            left, right = (sum(float(slot[7]) for slot in group if slot[3] == side) for side in '01')
                            ratios.append(left/right)
                        change = 100 * (median(ratios) - 1)
                        require(isclose(change, reverse['observed'], abs_tol=1e-10) and
                                isclose(100 * stdev(ratios), reverse['sd_pp'], abs_tol=1e-10), key)
                    changes[view, case['natural'] > 1, int(part)].append(change)
                    if view == 'from_one' and shared and part in ('2', '4', '8'):
                        start_arm, end_arm = '1' if case['natural'] > 1 else 'S', part
                        cycles = prices[key]['cycles']
                        prediction = 100 * (cycles[end_arm][2] / cycles[start_arm][2] - 1)
                        common[case['natural'] > 1, int(part)].append((change, prediction))
    first = min(starts) + timedelta(seconds=51.5)
    require(not remaining and not published and counts['pairs'] == 3411 and not counts['unprotected_mismatches'] and
            first > datetime.fromisoformat('2026-12-17T14:23:39-08:00'), 'coverage or order')
    print('corrected first', first, counts)
    for view in ('from_natural', 'from_one'):
        require(sum(len(series) for key, series in changes.items() if key[0] == view) == 2363, view)
    for group in sorted(changes):
        print(*group, len(changes[group]), median(changes[group]))
    for group, series in sorted(common.items()):
        print('common measured/F0', *group, len(series), *map(median, zip(*series)))


if __name__ == '__main__':
    population, design, packets_by_case, work = inspect()
    accepted, run = eligible(population, packets_by_case, work)
    for directory in sys.argv[1:]:
        folder = Path(directory)
        if folder.name.startswith('I'):
            replay(folder, population, design, accepted, run)
        else:
            gates(folder, population, packets_by_case if folder.name == 'igates' else accepted)

#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_inline.py [inlineaudit.jsonl] (offline synthetic GA3 audit)."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
from math import ceil, isclose
from pathlib import Path
from statistics import median
from struct import unpack_from
import sys

from review9_dp import DATA, blob, load, packets, require, sha
from review9_forecast import load_c


FREEZE = '6c87faa0066'


def exposed():
    frames = {}
    for prefix, commit, decoder in [('', 'ca39d019f5b', load), ('c-', '50ee0fae9f2', load_c)]:
        frame, prices, work = decoder(commit)
        images = packets(DATA / (prefix + 'packed.tsv'), prices, work)
        for row in frame['rows']:
            if row['ga'] != 3:
                continue
            key = row['id']
            require(key not in frames, key)
            for arm, split in [('S', row['natural']), ('T', row['parts'])]:
                packet = images[key, arm, 0]
                require((key, arm, 1) not in images and unpack_from('<I', packet[-1], 4)[0] == 0xc000 + split
                        and packet[3] == row['tiles'] * split and packet[5] == row['symbol'], key)
            frames[key] = row, work['jobs'][key]['tranche'], images[key, 'S', 0][4]
    return frames


def retry(original, ledger):
    commit = '7ec64290514'
    path = 'graph/busyrate9/inlinecycle.json'
    raw = blob(commit, path)
    design = json.loads(raw)
    refusal = blob(commit, 'orchestration/ledger/busyrate9-inline-refusal.jsonl')
    require(sha(raw) == json.loads(blob(commit, 'orchestration/ledger/frozen.json'))[
            'polymorphic-tensile/' + path]['sha256'] and design['design']['prior_sha256'] == sha(original)
            and design['shards'] == json.loads(original)['shards'] and design['design']['refusal'] == sha(refusal)
            and json.loads(refusal.splitlines()[-1])['codes'] == [1] * 8, 'retry binding')
    require(sha(blob(commit, 'tools/busyrate9/inline.cpp')) == design['files']['inline.cpp'], 'cycle probe')
    print('retry', sha(raw))
    commit = 'df57bc8fcea'
    path = 'graph/busyrate9/inlineaudit.json'
    raw = blob(commit, path)
    audit = json.loads(raw)
    second = blob(commit, 'orchestration/ledger/busyrate9-inlinecycle-refusal.jsonl')
    require(sha(raw) == json.loads(blob(commit, 'orchestration/ledger/frozen.json'))[
            'polymorphic-tensile/' + path]['sha256'] and audit['shards'] == design['shards'] and
            all(audit['design'][key] == value for key, value in design['design'].items()) and
            audit['design']['second_refusal'] == sha(second) and any(json.loads(second.splitlines()[-1])['codes'])
            and sha(blob(commit, 'tools/busyrate9/inline.cpp')) == audit['files']['inline.cpp'], 'audit binding')
    print('audited retry', sha(raw))
    if not ledger:
        return
    records = list(map(json.loads, Path(ledger).read_bytes().splitlines()))
    published = {(item['index'], item['variant']): item for item in map(json.loads,
                 blob('6440ea1e7bd', 'graph/busyrate9/inline-events.jsonl').splitlines())}
    shapes = json.loads(original)['design']['shapes']
    require(records[0]['sha256'] == sha(raw) and records[0]['commit'].startswith(commit)
            and records[-1]['codes'] == [0] * 8, 'retry envelope')
    starts = [row for row in records if row['kind'] == 'timed-start']
    first = min(datetime.fromisoformat(row['started']) for row in starts) + timedelta(seconds=51.5)
    require(first > datetime.fromisoformat('2026-12-17T14:17:39-08:00') and len(starts) == 8, 'chronology')
    for row in starts:
        meta = row['meta']
        require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], 'device')
    batches = {(int(gpu), batch['id']): batch['argv'] for gpu, jobs in design['shards'].items() for batch in jobs}
    results = defaultdict(list)
    rejected = Counter()
    variants = [(2, 1), (2, 0), (4, 0), (8, 0)]
    for row in records:
        if 'stdout' not in row:
            continue
        require(sha(('\n'.join(row['stdout']) + '\n').encode()) == row['stdout_sha256'] and row['rc'] == 0 and
                row['stderr_sha256'] == sha(b''), 'capture')
        lines = iter(line for line in row['stdout'] if not line.startswith('CLOCK '))
        for line in row['stdout']:
            if line.startswith('CLOCK '):
                index, parts, fixed, trace, repeat, attempt, count = map(int, line.split()[1:8])
                slot = index, parts, fixed, trace, repeat
                require(trace in (1, 2) and 0 <= repeat < 3 and count > 0 and
                        attempt == rejected[slot] < 2, 'diagnostic retry')
                rejected[slot] += 1
        require(next(lines).startswith('DEVICE gfx942 304 '), 'device')
        for argument in batches.pop((int(row['gpu']), row['id'])):
            index = int(argument.split(':')[0])
            for order in range(4):
                variant = variants[(index + order) % 4]
                fields = next(lines).split()
                require(fields[0] == 'CASE' and list(map(int, fields[1:4])) == [index, *variant]
                        and fields[-1] == 'PASS', 'gate')
                events = list(map(float, fields[4:46]))
                require(len(events) == 42 and min(events) > 0, 'timing')
                means, gaps = defaultdict(list), defaultdict(list)
                for block in range(7):
                    sequence = 'FEW' if block % 2 else 'WEF'
                    for slot, arm in enumerate(sequence):
                        left, right = events[6 * block + slot], events[6 * block + 5 - slot]
                        means[arm].append((left + right) / 2)
                        gaps[arm].append(abs(left - right))
                changes = [median(left-right for left, right in zip(means[new], means[old], strict=True))
                           for new, old in ('FW', 'EW', 'FE')]
                results[variant].append([*changes, max(map(median, gaps.values()))])
                name = ('fixed' if variant[1] else 'elect') + str(variant[0])
                receipt = published.pop((index, name))
                require(receipt['case'] == shapes[index]['case'] and receipt['gpu'] == int(row['gpu']) and
                        receipt['predicted_us'] == shapes[index]['predicted_us'][name]['full_minus_writers']
                        and all(isclose(receipt['us'][field], value, abs_tol=1e-10) for field, value in
                                zip(('FW', 'EW', 'FE', 'floor'), results[variant][-1], strict=True)), index)
        require(list(lines) == ['END'], 'trailing lines')
    require(not published and not batches and all(len(results[key]) == 883 for key in variants), 'coverage')
    print('corrected first', first, 'diagnostic rejections', sum(rejected.values()))
    for variant, series in results.items():
        print(variant, 'FW/EW/FE/floor', list(map(median, zip(*series))),
              'FW resolved', sum(abs(values[0]) > values[3] for values in series))


def main(ledger=None):
    path = 'graph/busyrate9/inline.json'
    raw = blob(FREEZE, path)
    pin = json.loads(blob(FREEZE, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + path]
    require(sha(raw) == pin['sha256'], 'freeze registry')
    manifest = json.loads(raw)
    for filename, checksum in manifest['staged'].items():
        require(sha(blob(FREEZE, filename)) == checksum, filename)
    require(sha(blob(FREEZE, 'tools/busyrate9/inline.cpp')) == manifest['files']['inline.cpp'], 'probe')
    frames = exposed()
    shapes = manifest['design']['shapes']
    commands = Counter(arg for jobs in manifest['shards'].values() for job in jobs for arg in job['argv'])
    require(len(shapes) == len(frames) == len(commands) == 883, 'frame')
    variants = {'fixed2': (2, 1), 'elect2': (2, 0), 'elect4': (4, 0), 'elect8': (8, 0)}
    for index, shape in enumerate(shapes):
        key = shape['case']
        row, panel, width = frames.pop(key)
        cell = row['cell']
        require([shape[name] for name in ('index', 'uid', 'panel', 'rows', 'cols', 'mt0', 'mt1', 'out', 'width',
                                         'tiles', 'split', 'split_arm')] ==
                [index, row['uid'], panel, cell['M'], cell['N'], cell['MT0'], cell['MT1'], row['out'], width,
                 row['tiles'], max(row['natural'], row['parts']), 'T' if row['natural'] == 1 else 'S'], key)
        dtype = ['f32', 'f16', 'bf16'].index(row['out'])
        args = [index, cell['M'], cell['N'], cell['MT0'], cell['MT1'], width, dtype]
        require(commands.pop(':'.join(map(str, args))) == 1, key)
        tiles = ceil(cell['M']/cell['MT0']) * ceil(cell['N']/cell['MT1'])
        waves = ceil(tiles/304)
        traffic = cell['M'] * cell['N'] / ((6000000 / .820512) * min(1, .015 * tiles))
        require(tiles == row['tiles'] and shape['predicted_us'].keys() == variants.keys(), key)
        for name, (parts, kept) in variants.items():
            read = 4 * traffic * (parts - kept)
            add = waves * ceil(cell['MT0'] * cell['MT1'] / width) * 4 * (parts - 1) / 2100
            sync, store = waves * 2135 / 2100, (2 if dtype else 4) * traffic
            expected = dict(sync=sync, read=read, add=add, store=store, full_minus_elect=max(read, add) + store,
                            full_minus_writers=sync + max(read, add) + (1 - kept) * store)
            require(all(isclose(value, shape['predicted_us'][name][field], rel_tol=1e-12)
                        for field, value in expected.items()), key)
    print(sha(raw), Counter(shape['panel'] for shape in shapes))
    for name in variants:
        print(name, median(shape['predicted_us'][name]['full_minus_writers'] for shape in shapes))
    retry(raw, ledger)


if __name__ == '__main__':
    main(*sys.argv[1:])

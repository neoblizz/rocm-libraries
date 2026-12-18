#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_wgm.py REVISION [--prefix] (offline)."""

from argparse import ArgumentParser
from collections import defaultdict
import json
from math import isclose, log
from statistics import median
from struct import unpack_from

from review9_panel import encoded
from review9_rdna import close, inspect
from review10_follow import BASE, blob, chunks, lines, require, sha
from review10_local_score import classify, compare, reconstruct
from review10_score import primary_interval
from review10_timed import ROOT, schedule


PIN = '5549aed7a84'
SEAL = 'f4bd05ae473'
WGM = BASE + 'wgm/'


def registrations():
    aliases, rows = inspect(PIN, ROOT.parents[1] / 'pt-build/gfx1201/release/Tensile/library/gfx1201', 10, True)
    archive = json.loads(blob('117f0c31d76', 'graph/gfx1201-9/archive.json'))
    blocked = {index for group in archive.values() for index in group['indices']}
    close(aliases, blocked)
    groups = defaultdict(list)
    items = {}
    for row, price in zip(rows, lines(PIN, 'wgm/predictions'), strict=True):
        key = row['id']
        require(row['uid'] not in blocked and row['uid'] == price['uid'] and key == price['id'] and
                price['arms'] == ['on', 'wgm1'] and price['cycles'] == 3 and price['calls'] == 1, key)
        rank = sha(('gfx1201-10/WGM/1217:replica:' + row['uid']).encode())
        groups[row['cohort'], row['sum']].append((rank, key))
        values = price['contrasts']['wgm1/on']
        for method in ('stock', 'traffic', 'serial_l2'):
            before, after = (price['ends'][arm]['cycles'][method] for arm in price['arms'])
            require(isclose(values['log_ratio'][method], log(after/before), abs_tol=1e-12) and
                    isclose(values['delta_cycles'][method], after-before, abs_tol=1e-10), key)
        require(values['log_ratio']['zero'] == values['log_ratio']['stock'] == 0, key)
        items[key] = row, price
    repeats = sorted(entry for group in groups.values() for entry in sorted(group)[:(len(group)+2)//3])
    return items, [key for _, key in repeats]


def verify(row, case, price, timed):
    key = case['id']
    source = (ROOT / 'wgm' / row['run'] / key).read_bytes()
    require(sha(source) == row['transcript'] and row['status'] == 'ok' and row['rc'] == 0, key)
    output, errors = source.split(b'\nSTDERR\n')
    require(output.startswith(row['header'].encode()) and b'SLOT ' not in errors, key)
    stream = iter(output.decode().splitlines())
    require(next(stream).startswith('DEVICE gfx1201 32 '), key)
    tag, index, uid, symbol = next(stream).split()
    require(tag == 'PICK' and encoded(int(uid)) == case['uid'] == row['uid'] and symbol == case['symbol'] and
            int(index) == row['index'] == case['solution_index'], key)
    identity = []
    packets = []
    for pattern in ('exact', 'rows', 'cols', 'mixed'):
        for ordinal, arm in enumerate(price['arms']):
            endpoint = price['ends'][arm]
            if pattern == 'exact':
                *binding, text = next(stream).split()
                packet = bytes.fromhex(text)
                packets.append(packet)
                words = unpack_from('<8I', packet)
                require(binding == ['BIND', str(ordinal), str(case['threads']*case['grid']), str(case['threads']), '-']
                        and sha(packet) == row['packets'][arm] and case['words'][0] == endpoint['word'] and
                        words == (1, endpoint['word'], endpoint['traversal'], case['grid'], case['M'], case['N'], 1,
                                  case['K']), key)
                identity.append(str(endpoint['word']))
            tag, source_pattern, number, missed, nonzero, bits = next(stream).split()
            require((tag, source_pattern, int(number)) == ('GATE', pattern, ordinal) and
                    0 < int(nonzero) <= case['M']*case['N'] and len(bytes.fromhex(bits)) == 32, key)
            if pattern in ('exact', 'mixed') or pattern in endpoint['axes']:
                require(int(missed) == 0, key)
            if ordinal:
                require(bits == identity[-2 if pattern == 'exact' else -1], key)
            identity.append(bits)
    original, edited = packets
    require(original[8] == 8 and edited == original[:8] + b'\x01' + original[9:] and
            row['identity'] == sha(''.join(identity).encode()) and next(stream) == 'IDENTITY ' + row['identity'], key)
    slots = list(schedule(3)) * (3 if timed else 0)
    for (block, slot, arm), event, host in zip(slots, row['event_us'], row['enqueue_us'], strict=True):
        require(event > 0 and host >= 0 and next(stream) == f'SLOT {block} {slot} {arm} 1 {event:.9f} {host:.9f}', key)
    require(list(stream) == ['END'], key)


def audit(revision, prefix=False):
    items, repeats = registrations()
    raw = blob(SEAL, WGM + 'release.json')
    release = json.loads(raw)
    require(raw == blob(revision, WGM + 'release.json') and release['forecasts'].startswith(PIN) and
            sha(blob(revision, WGM + 'jobs.jsonl')) == release['jobs'], 'release')
    for path, digest in release['plan'].items():
        require(sha(blob(revision, path)) == digest, path)
    pilots = chunks(revision, 'wgm/gates', PIN, PIN, '17:23:25', sha(blob(PIN, WGM + 'probe.json')), ['wgm_gate'])
    gates = {}
    for key, row in zip(items, pilots, strict=True):
        require(key == row['id'], key)
        verify(row, *items[key], False)
        gates[key] = row['header']
    rows = chunks(revision, 'wgm/timed', PIN, SEAL, '17:40:14', sha(raw), ['wgm_primary', 'wgm_replica'])
    jobs = lines(SEAL, 'wgm/jobs')
    require(len(items) == 264 and len(jobs) == 353 and len(rows) <= len(jobs) and (prefix or len(rows) == 353), 'coverage')
    for position, (key, job) in enumerate(zip([*items, *repeats], jobs, strict=True)):
        require(job['id'] == key and job['run'] == ('wgm_primary' if position < 264 else 'wgm_replica') and
                sha(gates[key].encode()) == job['header'], key)
        if position < len(rows):
            row = rows[position]
            require(row['header'] == gates[key] and all(row[field] == job[field] for field in
                    ('run', 'id', 'identity', 'packets', 'uid', 'index')), key)
            verify(row, *items[key], True)
    print('WGM no substitution, no gate change:', len(rows))
    if not prefix:
        score(revision, items, rows)


def score(revision, items, rows):
    pair = 'wgm1/on'
    report = json.loads(blob(revision, WGM + 'scores.json'))
    prices = {key: entry[1] for key, entry in items.items()}
    first, repeats = [{row['id']: reconstruct(prices[row['id']], row['event_us'])[0][pair]
                       for row in subset} for subset in (rows[:264], rows[264:])]
    multi = [key for key in items if items[key][0]['cohort'] == 'multi']
    gaps = [abs(first[key][0] - repeats[key][0]) for key in multi if key in repeats]
    between = median(gaps)
    require(report['between']['floor'] == between and len(gaps) == 80 and len(multi) == 240, 'between')
    labels = {key: {pair: classify(data, repeats.get(key), between)} for key, data in first.items()}
    for key, data in zip(first, lines(revision, 'wgm/measurements'), strict=True):
        require(key == data['id'] and labels[key] == data['deltas'], key)
    for group in ('multi', 'single', 'all'):
        keys = [key for key, item in items.items() if group == 'all' or item[0]['cohort'] == group]
        errors = compare(keys, labels, prices, pair, between, report[group])
        if group == 'multi':
            point, low, high, passed = primary_interval(errors, 'serial_l2', 'zero', 1217)
            primary = report['primary']
            require(primary['difference_of_medians'] == point and primary['paired_gap_ci95'] == [low, high] and
                    primary['passed'] == passed and primary['n'] == 240 and primary['contrast'] == pair, 'primary')
            print(primary, report[group]['methods']['serial_l2']['gain'])


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--prefix', action='store_true')
    audit(**vars(parser.parse_args()))

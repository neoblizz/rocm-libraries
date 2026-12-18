#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_local.py [GF_REVISION [JOBS_PIN PRICE_PIN]] (CPU only)."""

from collections import Counter, defaultdict
import json
from struct import unpack
import sys

from review9_clock import blob, require, sha
from review9_panel import encoded


def maximum(rows):
    neighbors = defaultdict(set)
    for row in rows:
        neighbors[row['code']].add(tuple(row['shape']))
    owners = {}

    def augment(code, visited):
        for shape in sorted(neighbors[code] - visited):
            visited.add(shape)
            if shape not in owners or augment(owners[shape], visited):
                owners[shape] = code
                return True
        return False

    return sum(augment(code, set()) for code in sorted(neighbors))


def supply():
    pin = '16ac9587cf1'
    history = json.loads(blob('b05982c6137', 'graph/eval11/local-history.json'))
    audit = json.loads(blob(pin, 'graph/add11/g1-census.json'))['exposure']
    prior = set(history['index'])
    problems = {tuple(map(int, value.split('|')[1:4])) for value in history['problem']}
    for values, key in [(prior, 'indices'), (problems, 'shapes')]:
        require(sha((json.dumps(sorted(values), separators=(',', ':')) + '\n').encode()) ==
                audit[key + '_sha256'], 'different exclusion: ' + key)
    pilots = json.loads(blob(pin, 'graph/add11/g1-pilot.json'))['samples']
    sample = list(map(json.loads, blob(pin, 'graph/add11/g1-supply.jsonl').splitlines()))
    aliases = ('uid', 'symbol', 'index', 'body', 'code')
    seen = {row[key] for row in pilots for key in aliases}
    while True:
        count = len(seen)
        for row in sample:
            if any(row[key] in seen for key in aliases):
                seen.update(row[key] for key in aliases)
        if len(seen) == count:
            break
    control_shapes = {tuple(row['shape']) for row in pilots}
    eligible = {}
    for row in sample:
        height, cols, batch, depth = row['shape']
        require(row['stored'] == -1 and row['ga'] == 2 and batch == 1 and row['index'] not in prior and
                (height, cols, depth) not in problems, 'ineligible G1 source')
        shape = tuple(row['shape'])
        if row['code'] not in seen and shape not in control_shapes:
            eligible[row['index'], shape] = row
    limit = maximum(eligible.values())
    print('supply', len(sample), 'eligible', len(eligible), 'maximum', limit)
    return eligible, limit


def prices(revision, jobs_pin, price_pin, rows, packets):
    from review11_prices import audit

    price = audit(revision, 'GF', price_pin, 'graph/add11/gf-prices.json')
    jobs = json.loads(blob(jobs_pin, 'graph/eval11/gf-jobs.json'))
    raw = blob(price_pin, 'graph/add11/gf-components.jsonl')
    require(sha(raw) == price['components_sha256'] and price['methods'] == ['F0', 'zero'] and
            jobs['bound_map_sha256'] == price['bound_map_sha256'], 'GF forecast')
    bills = {row['case']: row['arms'] for row in map(json.loads, raw.splitlines())}
    require(bills.keys() == jobs['jobs'].keys() == rows.keys() and len(bills) == len(raw.splitlines()), 'GF bills')
    hashes = defaultdict(list)
    for record in packets.decode().splitlines():
        case, arm, *_, data = record.split()
        hashes[case, arm].append(sha(bytes.fromhex(data)))
    for case, row in rows.items():
        command = jobs['jobs'][case]['command'].split()
        start, middle, end = [command.index(name) for name in 'STU']
        require(command[start+1:middle] == command[end+1:-2] and set(command[-2:]) == {'ST', 'SU'}, case)
        for arm, field, index in [('S', 'natural', start), ('T', 'parts', middle)]:
            charge = bills[case][arm]
            parts = row[field]
            expected = 8 * row['M'] * row['N'] * parts if parts > 1 else 0
            require(charge['gsu'] == parts and charge['grid'] == row['tiles'] * parts and
                    charge['partial_bytes'] == expected and charge['packet_sha256'] == hashes[case, arm] and
                    charge['cycles'] == price['rows'][case]['cycles'][arm][0] and
                    (parts > 1 or charge['cycles'] == charge['raw_stock_cycles']), case)
            require(command[index+1:index+6] == ['1', str(0 if arm == 'S' else parts), '0', '3', str(row['index'])]
                    and encoded(int(command[index+6])) == row['uid'] and
                    command[index+11] == hashes[case, arm][0] and
                    (parts == 1 or command[index+15] == hashes[case, arm][1]), case)
    print('GF clone, grid, debit and command hashes verified')


def check(revision=None, jobs_pin=None, price_pin=None):
    candidates, limit = supply()
    if not revision:
        return
    prefix = 'graph/eval11/gf-'
    frame = json.loads(blob(revision, prefix + 'plan.json'))
    packets = blob(revision, prefix + 'packets.tsv')
    require(sha(packets) == frame['packets_sha256'] and frame['primary'] ==
            dict(GA2=['F0', 'zero'], draws=10000, seed=11007, pass_rule='upper < 0'), 'plan')
    rows = {row['id']: row for row in frame['rows']}
    require(96 <= len(rows) == len(frame['rows']) == min(240, limit) and
            sorted(rows) == frame['replicate'], 'not maximum matching with full repetition')
    for field in ('index', 'body', 'code', 'symbol', 'uid', 'problem'):
        require(len({row[field] for row in rows.values()}) == len(rows), field)
    for row in rows.values():
        item = candidates[row['index'], tuple(row['shape'])]
        require(row['uid'] == encoded(int(item['uid'])) and all(row[key] == value for key, value in item.items()
                if key not in ('uid', 'id')), 'not a fresh exact match')
    images = set()
    for record in packets.decode().splitlines():
        case, arm, natural, split, post, space, groups, width, symbol, packet = record.split()
        row = rows[case]
        height, cols, batch, depth = row['shape']
        parts = row['natural'] if arm == 'S' else row['parts']
        require(int(natural) == row['natural'] and int(split) == parts and (case, arm, post) not in images, case)
        images.add((case, arm, post))
        data = bytes.fromhex(packet)
        words = unpack(f'<{len(data)//4}I', data)
        if post == '0':
            require(symbol == row['symbol'] and int(groups) == row['tiles'] * parts and
                    words[0] == 1 and words[1] & 16383 == parts and words[2] == 134283272 and
                    words[3:8] == (int(groups), height, cols, batch, depth), case)
        else:
            require(post == '1' and parts > 1 and width == '256' and words[-10:-6] == (height, cols, 1, parts), case)
    require(images == {(case, arm, str(helper)) for case, row in rows.items()
                       for arm, field in [('S', 'natural'), ('T', 'parts')] for helper in range(1 + (row[field] > 1))},
            'missing launch')
    print(len(images), 'bound packets', Counter(row['natural'] for row in rows.values()))
    if jobs_pin:
        prices(revision, jobs_pin, price_pin, rows, packets)


if __name__ == '__main__':
    check(*sys.argv[1:])

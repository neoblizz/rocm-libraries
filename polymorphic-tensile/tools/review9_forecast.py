#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_forecast.py ca39d019f5b [packed.tsv] (offline)."""

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import struct
import sys

from review9_clock import blob, sha
from review9_panel import encoded, require


def load_c(commit, lane='c'):
    path = f'graph/perfwave9/{lane}-commitment.json'
    registration = {'c': 'c278defccdd', 'd': 'a7115e3d818'}[lane]
    manifest = blob(commit, path)
    require(sha(manifest) == json.loads(blob(commit, 'orchestration/ledger/frozen.json'))[
        'polymorphic-tensile/' + path]['sha256'], 'C seal')
    registered = json.loads(manifest)
    raw = [blob(commit, f'graph/perfwave9/{lane}-{name}.json') for name in ('plan', 'prices', 'jobs')]
    frame, prices, work = map(json.loads, raw)
    require(list(map(sha, raw)) == [registered[key + '_sha256'] for key in ('plan', 'price', 'jobs')]
            and raw[0] == blob(registration, f'graph/perfwave9/{lane}-plan.json')
            and prices['plan_sha256'] == work['plan_sha256'] == sha(raw[0])
            and work['price_sha256'] == sha(raw[1]), 'C source')
    cells = defaultdict(list)
    for row in frame['rows']:
        cells[row['ga'], row['natural'] == 1].append(row)
    expected = ({(ga, single): 128 for ga in (2, 3) for single in (True, False)} if lane == 'c' else
                {(2, True): 105, (2, False): 81})
    require({key: len(value) for key, value in cells.items()} == expected, 'cell counts')
    selected = {row['id'] for cell in cells.values() for row in sorted(cell, key=lambda item:
                sha((f'pw9-{lane.upper()}-replicate:' + item['uid']).encode('ascii')))[:math.ceil(len(cell)/10)]}
    require(len(selected) == (52 if lane == 'c' else 20) and sorted(selected) == registered['replicate'] and
            {row['id'] for row in frame['rows']} == prices['rows'].keys() == work['jobs'].keys(), 'C IDs')
    all_pairs, replicas = Counter(), Counter()
    for key, job in work['jobs'].items():
        require(job['tranche'] == lane.upper(), key)
        names = {pair for roles in job['pairs'].values() for pair in roles.values() if pair}
        all_pairs.update(names)
        if key in selected:
            replicas.update(names)
    require(all_pairs == registered['contrasts'] and replicas == registered['replica_contrasts'], 'C sample')
    print(lane.upper(), 'seal', sha(manifest), 'pairs', sum(all_pairs.values()), 'repeated', sum(replicas.values()))
    return frame, prices, work


def load(commit):
    raw = {key: blob(commit, f'graph/perfwave9/{key}.json') for key in ('tranches', 'plan', 'prices', 'jobs')}
    groups, plan, prices, work = map(json.loads, raw.values())
    rows = {row['id']: row for row in plan['rows']}
    require(len(rows) == len(plan['rows']) and rows.keys() == prices['rows'].keys() == work['jobs'].keys(), 'ids')
    require(sha(raw['plan']) == prices['plan_sha256'] == work['plan_sha256']
            and sha(raw['prices']) == work['price_sha256'], 'inputs')
    for group in ('A', 'B'):
        expected = [key for key, row in rows.items()
                    if (int(sha(('pw9-B:' + row['uid']).encode())[7], 16) % 4 == 0) == (group == 'B')]
        require(expected == groups[group] == [key for key in rows if work['jobs'][key]['tranche'] == group], group)
    return plan, prices, work


def packets(path, prices, work):
    data = Path(path).read_bytes()
    require(sha(data) == prices['packets_sha256'] == work['build']['packets_sha256'], 'packets')
    result = {}
    for line in data.decode().splitlines():
        key, arm, natural, split, helper, space, grid, width, symbol, image = line.split()
        packet = key, arm, int(helper)
        require(packet not in result, packet)
        result[packet] = (int(natural), int(split), int(space), int(grid), int(width),
                          sha(symbol.encode()) if int(helper) else symbol, bytes.fromhex(image))
    return result


def check_job(row, job, kernel, raw):
    data = job['command'].split()
    cell, key = row['cell'], row['id']
    require(data[:7] == [key, *(str(cell[field]) for field in 'MNK'), row['layout'], cell['dtype'], row['out']], key)
    require(job['release'] == row['release'], key)
    arms = {}
    offset = 8
    for _ in range(int(data[7])):
        arm = data[offset]
        mode, forced, band, mask, index, uid, space = map(int, data[offset+1:offset+8])
        offset += 8
        require((index, encoded(uid)) == (row['index'], row['uid']) and arm not in arms, key)
        require(mode == (1 if arm in 'SRTU' else 2 if arm in 'CD' else 0)
                and forced == (row['parts'] if arm in 'GHTU' else 0), key)
        size = kernel['recipe']['size']
        parts = forced or row['natural']
        need_helper = parts > 1 and row['ga'] == 2
        launches = []
        for helper in (0, 1):
            if helper and not need_helper:
                require(data[offset] == '0', key)
                offset += 1
                break
            natural, split, workspace, grid, width, symbol, image = raw.pop((key, arm, helper))
            require((natural, split, workspace) == (row['natural'], parts, space), key)
            require(data[offset:offset+4] == [str(grid), str(width), symbol, sha(image)], key)
            offset += 4
            launches.append((grid, width, symbol, image))
            if helper:
                require(struct.unpack_from('<4I', image, 88) == (cell['M'], cell['N'], 1, parts), key)
                continue
            _, control, traversal, count, rows, cols, batch, depth = struct.unpack_from('<8I', image)
            require(symbol == row['symbol'] and (grid, width) == (parts * row['tiles'], kernel['threads']), key)
            require((count, rows, cols, batch, depth) == (grid, cell['M'], cell['N'], 1, cell['K']), key)
            require(traversal == (304 << 22) + (size['workGroupMappingXCC'] << 16) + (band or size['workGroupMapping']), key)
            require(control & 16383 == parts and (mode != 1 or (control >> 16 == 0 and mask == 3))
                    and (mode != 2 or (control >> 29 == 0 and mask & 2)), key)
        arms[arm] = tuple(launches)
    pairs = data[offset:]
    physical = {(arms[pair[0]], arms[pair[1]]) for pair in pairs}
    require(len(physical) == len(pairs) and all(left != right for left, right in physical), key)
    for name, triple in dict(su0='ASR', uso1='ASR', uso2='ACD', gsu='AGH', gsu_strict='STU').items():
        for target, pair in job['pairs'][name].items():
            start, finish = {'edit': (0, 1), 'repaired': (0, 2), 'incremental': (1, 2)}[target]
            left, right = arms[triple[start]], arms[triple[finish]]
            require((left == right) if pair is None else
                    pair in pairs and (left, right) == (arms[pair[0]], arms[pair[1]]), key)
    return len(pairs)


def main(commit, path=Path.home() / 'pt-data/codex-perfwave9/packed.tsv'):
    lane = Path(path).name.split('-')[0]
    plan, prices, work = load_c(commit, lane) if lane in ('c', 'd') else load(commit)
    raw = packets(path, prices, work)
    print('launches', len(raw))
    counts, decisions = Counter(), defaultdict(Counter)
    for row in plan['rows']:
        key = row['id']
        job, price = work['jobs'][key], prices['rows'][key]
        group = job['tranche']
        counts[group] += 1
        counts[group + ' pairs'] += check_job(row, job, plan['kernels'][row['uid']], raw)
        for name, prices_by_role in price['delta_pct'].items():
            arms = 'AXY' if name == 'su0' else prices['arms'][name]
            for role, values in prices_by_role.items():
                left, right = {'edit': (0, 1), 'repaired': (0, 2), 'incremental': (1, 2)}[role]
                before, after = (price['cycles'][arms[index]] for index in (left, right))
                require(values[-1] == 0 and all(old > 0 and new > 0 and math.isclose(100*(new/old-1), delta,
                        abs_tol=1e-10) for old, new, delta in zip(before, after, values[:-1], strict=True)), key)
            action = ('no_recovery_needed' if prices_by_role['edit'][1] <= 1.83 else
                      'propose' if 'repaired' in prices_by_role else 'no_distinct_band')
            require(action == job['action'][name], key)
            decisions[name][action] += 1
            if job['pairs'][name]['edit']:
                counts[group + ' ' + name] += 1
    require(not raw, 'unused packets')
    print(counts, dict(decisions))


if __name__ == '__main__':
    main(*sys.argv[1:])

#!/usr/bin/env python3
"""Usage: tools/codex_review_kstart6.py SPLIT_GFX942 SPLIT_GFX1201 A6_DIR [--keys | --probe | --panel]. CPU only."""

import argparse
from collections import Counter, defaultdict
from math import ceil, isclose, prod
from pathlib import Path
from struct import pack

from codex_review_panels6 import (
    DEMAND, LOCAL, REMOTE, SPLIT, blob, encode, encoded, git, history, key, local_kernel, parse, require, sha, table,
)
from graph_origami.fresh import numeric


PROBE = '0330df99ac398b5870c4d3315de698b911578586'
CONSTANTS = 'a52657ebc6dbdb7f070ecc067525eeb8d4a65996'
PANEL = 'a2e253e85ea02c9543be480745e585ba735ebb71'
LEDGER = '8639bc7ab58554139df504ec4826fa50492d5a41'
DIRECTORY = 'graph/origami/kstart/'


def exposed(panel, rows, folder, arch):
    """Resolve aliases of every registered body, including support failures and unpriced gates."""
    solutions, shapes, _, inverse, bodies = table(arch, folder, panel)
    aliases = defaultdict(list)
    for index, record in sorted(solutions.items()):
        number = record['solutionUid']
        require(inverse[number] == index, 'inconsistent release inverse')
        symbol = record['kernelName']
        aliases[bodies[symbol]].append(dict(uid=encoded(number), index=index, symbol=sha(symbol.encode())))
    selected = set()
    require(len({row['problem'] for row in rows}) == len(rows)
            and {row['uid'] for row in rows} == panel['kernels'].keys(), 'missing or duplicate registration')
    for row in rows:
        kernel = panel['kernels'][row['uid']]
        body = kernel['abi']['text_sha256']
        shape = tuple(row['cell'][field] for field in ('M', 'N', 'batch', 'K'))
        identity = {key: row[key] for key in ('uid', 'index', 'symbol')}
        require(isinstance(row['index'], int) and not isinstance(row['index'], bool)
                and shapes[shape] == row['index'] and identity in aliases[body],
                'unresolved exposed identity')
        if 'aliases' in kernel:
            require(encode(kernel['aliases']) == encode(aliases[body]), 'incomplete declared aliases')
        selected.add(body)
    records = [item for body in sorted(selected) for item in aliases[body]]
    require(len(records) == len({item['uid'] for item in records}), 'non-unique release UID')
    return dict(uids={item['uid'] for item in records}, symbols={item['symbol'] for item in records},
                bodies=selected, problems={row['problem'] for row in rows}, macros={row['macro'] for row in rows})


def expanded(remote, local, demand):
    git('merge-base', '--is-ancestor', DEMAND, 'origin/polymorphic-tensile')
    git('merge-base', '--is-ancestor', SPLIT, 'origin/pt/codex-splitx')
    base = history(local)
    panel = parse(blob(DEMAND, 'graph/origami/demand/panel.json'))
    split = parse(blob(SPLIT, 'graph/splitx/plan.json'))
    admissions = {}
    for arch, folder in ((REMOTE, remote), (LOCAL, local)):
        subset = [row for row in split['rows'] if row['arch'] == arch]
        admissions[arch] = {'split': exposed(split['panels'][arch], subset, folder, arch)}
    released = panel['device'] | dict(kernels=panel['kernels'], matcher='EqualityMatching', available=411)
    admissions[REMOTE]['demand'] = exposed(released, panel['rows'], demand, REMOTE)
    results, counts = {}, {}
    for arch, sets in admissions.items():
        merged = base[arch].export() | dict(bodies=[])
        counts[arch] = {}
        for label, fields in sets.items():
            counts[arch][label] = {field: len(values) for field, values in fields.items()}
            for field, values in fields.items():
                if field in ('uids', 'symbols', 'bodies', 'problems'):
                    require(values.isdisjoint(merged[field]), f'{label} prior {field} overlap')
                merged[field] = sorted(values.union(merged[field]))
        results[arch] = merged
    return results, counts


def exclusions(keys):
    native = blob(LEDGER, 'graph/steer5/exposure-ledger.json')
    require(sha(native) == 'c54c647960987de8ee4b6756f6de14ab10080c617820358c22711e86e1739438'
            and sha(encode(keys)) == '392cad662225f57b7dc60e3b0d27559314ebd4fe9b3420964f8f7e7969112e7d',
            'changed exclusions')
    blocked = defaultdict(set)
    for tier in parse(native)['keys'].values():
        for field, identifiers in tier.items():
            blocked[field].update(identifiers)
    for arch in keys.values():
        blocked['uid'].update(str(numeric(uid)) for uid in arch['uids'])
        blocked['body'].update(arch['bodies'])
        for field in ('symbol', 'macro', 'problem'):
            blocked[field].update(arch[field + 's'])
    return blocked


def packets(row, record, probe):
    cell, size = row['cell'], record['sizeMapping']
    rows, cols, depth = cell['M'], cell['N'], cell['K']
    height, width, _ = size['macroTile']
    tiles = ceil(rows / height), ceil(cols / width)
    groups = prod(tiles)
    workers = size['workGroupMappingXCCGroup']
    mapping = (304 if workers == -1 else workers) << 22 | size['workGroupMappingXCC'] << 16 | size['workGroupMapping']
    base = size['globalSplitU'] | size['globalSplitUCoalesced'] << 15 | size['globalSplitUWorkGroupMappingRoundRobin'] << 14
    driver = size['staggerUMapping']
    shift = size['staggerStrideShift']
    amount = size['staggerU']
    require(driver in (0, 1) and amount >= 2 and not (amount & (amount - 1)) and size['globalSplitU'] == 1,
            'unsupported probe')
    original = base | amount << 16 | shift << 24 | driver << 29
    hot = min(128, max(4, ceil(2**36 / (2 * rows * cols * depth))))
    launch = [rows, cols, depth, 'T', record['index'], record['solutionUid'], sha(record['kernelName'].encode()),
              groups, original, hot, prod(size['workGroup']), mapping]
    require(encode(launch) == encode(row['launch']), 'launch does not match release')
    axes = (0, 1) if probe else (driver,)
    words = [original, base] + [base | count << 16 | shift << 24 | axis << 29 for axis in axes for count in (amount, 1)]
    packets = [pack('<34I', 1, word, mapping, groups, rows, cols, 1, depth, 0, 0, 0, 0, depth, rows * depth,
                    depth, cols * depth, 0x3a800000, 0, 0, 0, 0, 0, rows, rows * cols, rows, rows * cols,
                    *([0] * 8)).hex() for word in words]
    require(row['packets'] == packets, 'packet bytes differ from physical launch')
    iterations, pgr = depth // size['depthU'], size['PrefetchGlobalRead']
    while amount and (amount << shift) > iterations:
        amount //= 2
    require(amount >= 2 and (pgr < 3 or iterations >= pgr), 'inactive after device clamp')
    result = {}
    for axis in axes:
        counts = Counter((coordinate % amount) * 2**shift for coordinate in range(tiles[axis]))
        different = sum(frequency * (tiles[axis] - frequency) for frequency in counts.values())
        spread = different * (iterations * size['depthU']) / (depth * tiles[axis]**2)
        require(len(counts) >= 2 and max(counts) < iterations and spread > 0, 'no physical contrast')
        result['MN'[axis]] = (sorted([value, frequency] for value, frequency in counts.items()), spread)
    return result


def registration(remote, frame, blocked, *, probe):
    release = parse(blob(SPLIT, 'graph/splitx/plan.json'))['panels'][REMOTE]
    require(release['images'].items() <= frame['device']['images'].items()
            and release['libraries'] == frame['device']['libraries'], 'different release')
    solutions, shapes, _, _, bodies = table(REMOTE, remote, release)
    aliases = defaultdict(list)
    for index, record in sorted(solutions.items()):
        name = record['kernelName']
        aliases[bodies[name]].append(dict(uid=encoded(record['solutionUid']), index=index, symbol=sha(name.encode())))
    exposed = {body for body, entries in aliases.items() if body in blocked['body'] or any(
        str(numeric(alias['uid'])) in blocked['uid'] or alias['symbol'] in blocked['symbol']
        or key(REMOTE, alias['index']) in blocked['index'] for alias in entries)}
    for record in solutions.values():
        if bodies[record['kernelName']] in exposed:
            size = record['sizeMapping']
            blocked['macro'].add(key(REMOTE, 'bf16', *size['macroTile'][:2], size['depthU']))
    blocked['body'].update(exposed)
    rows = frame['rows']
    for field in ('uid', 'symbol', 'body', 'id', 'index', 'problem'):
        require(len({row[field] for row in rows}) == len(rows), 'reused ' + field)
    spreads, starts, checked = [], [], 0
    for row in rows:
        cell = row['cell']
        height, width, depth = cell['M'], cell['N'], cell['K']
        record = solutions[shapes[height, width, 1, depth]]
        size = record['sizeMapping']
        name = record['kernelName']
        body = bodies[name]
        kernel = frame['kernels'][row['uid']]
        require(row['uid'] == encoded(record['solutionUid']) and row['index'] == record['index']
                and row['symbol'] == sha(name.encode()) and row['body'] == body
                and encode(kernel['recipe']) == encode(dict(local_kernel(record), arch=REMOTE))
                and kernel['mapping_sha256'] == sha(encode(size)) and kernel['aliases'] == aliases[body]
                and row['macro'] == key(REMOTE, 'bf16', *size['macroTile'][:2], size['depthU'])
                and row['problem'] == key(REMOTE, height, width, depth, 1), 'wrong release identity')
        require(all(row[field] not in blocked[field] for field in ('body', 'problem', 'macro'))
                and all(str(numeric(alias['uid'])) not in blocked['uid'] and alias['symbol'] not in blocked['symbol']
                        for alias in aliases[body]), 'prior exposure')
        checked += len(aliases[body])
        trace = packets(row, record, probe)
        for axis, (histogram, spread) in trace.items():
            starts.append(len(histogram))
            spreads.append(spread)
            if not probe:
                require(row['axis'] == axis and row['starts'] == len(histogram)
                        and row['packets'][0] == row['packets'][2], 'non-incumbent holdout')
            if probe:
                price = row['prices'][axis]
                terms = price['endpoints']
                require(price['refusal'] is None and price['delta_pct'] == dict(stock=0, ext=0, kstart=0, zero=0)
                        and terms['spread']['starts'] == histogram and isclose(terms['spread']['spread'], spread,
                                                                              rel_tol=1e-14)
                        and all(terms[arm]['spread'] == 0 and len(terms[arm]['starts']) == 1
                                and terms[arm]['starts'][0][0] == 0 for arm in ('control', 'on')), 'contrast drift')
    return dict(incumbents=len(rows), aliases=checked, starts=[min(starts), max(starts)],
                contrasts=len(spreads), spread=[min(spreads), max(spreads)])


def probe_registration(remote, keys):
    git('merge-base', '--is-ancestor', PROBE, 'origin/pt/codex-kstart')
    raw = blob(PROBE, DIRECTORY + 'probe.json')
    frame = parse(raw)
    require(sha(raw) == 'dcfcd5dbd2ff9f7ee8ae2eb302296385101b33bd17c6d2fa7405b9efebd79c31'
            and len(frame['rows']) == len({row['macro'] for row in frame['rows']}) == 8, 'probe registration')
    return registration(remote, frame, exclusions(keys), probe=True)


def panel_registration(remote, keys):
    git('merge-base', '--is-ancestor', CONSTANTS, PANEL)
    git('merge-base', '--is-ancestor', PANEL, 'origin/pt/codex-kstart')
    blocked = exclusions(keys)
    probe = parse(blob(PROBE, DIRECTORY + 'probe.json'))
    for row in probe['rows']:
        for field in ('macro', 'problem', 'body'):
            blocked[field].add(row[field])
        for alias in probe['kernels'][row['uid']]['aliases']:
            blocked['uid'].add(str(numeric(alias['uid'])))
            blocked['symbol'].add(alias['symbol'])
            blocked['index'].add(key(REMOTE, alias['index']))
    panel = parse(blob(PANEL, DIRECTORY + 'panel.json'))
    constants = blob(CONSTANTS, DIRECTORY + 'constants.json')
    require(panel['constants'] == CONSTANTS and sha(constants) == panel['constants_sha256']
            and panel['rates'] == parse(constants)['rates'] == dict(M=None, N=None), 'changed K4 decision')
    support = sha(encode(sorted(row['id'] for row in panel['rows'])))
    require(support == 'b3e9250cb7872a5ba9122cae5c6cf216cff6e972ba4aa4e0259ce6acb0a73180', 'changed R32 support')
    lanes = Counter()
    for row in panel['rows']:
        axis = row['axis']
        require(row['lane'] == ('bare', 'scheduled')[lanes[axis] % 2], 'assignment changed')
        lanes[axis] += 1
    result = registration(remote, panel, blocked, probe=False)
    return dict(result, support_sha256=support, drivers=dict(lanes))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gfx942', type=Path)
    parser.add_argument('gfx1201', type=Path)
    parser.add_argument('demand', type=Path)
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--keys', action='store_true', help='emit original history plus expanded registration keys')
    output.add_argument('--probe', action='store_true', help='verify K1 probe against the actual BF16 release')
    output.add_argument('--panel', action='store_true', help='check K5 support against K1, prior sets and all aliases')
    args = parser.parse_args()
    keys, counts = expanded(args.gfx942, args.gfx1201, args.demand)
    report = keys if args.keys else dict(sha256=sha(encode(keys)), phase5=counts)
    if args.probe:
        report['probe'] = probe_registration(args.gfx942, keys)
    if args.panel:
        report['panel'] = panel_registration(args.gfx942, keys)
    print(encode(report).decode(), end='')

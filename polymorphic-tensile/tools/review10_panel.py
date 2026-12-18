#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_panel.py [eval_revision [E|F|G|L|L2]] (unpriced audit)."""

from collections import Counter, defaultdict
import json
from math import ceil, gcd
from struct import unpack_from
import sys

from review9_clock import blob, git, require, sha
from review9_embargo import FRAME, REGISTRATION
from review9_panel import encoded, unpack_plan


def load(commit, lane='E'):
    registration, path, population, replicas = {
        'E': (REGISTRATION, FRAME, 506, 52), 'F': ('26faa6a8a63', 'graph/eval10/f-plan.json', 132, 15),
        'G': ('6f3734fd332', 'graph/eval10/g-plan.json', 756, 77),
        'L': ('bc6bb46321d', 'graph/eval10/l-plan.json', 1000, 101),
        'L2': ('df5e1a39ac8', 'graph/eval10/l2-plan.json', 2000, 202)
    }[lane]
    frame = blob(registration, path)
    plan = unpack_plan(frame, blob(commit, 'graph/eval10/l2-kernels.json') if lane == 'L2' else None)
    prefix = 'graph/eval10/' + lane.lower()
    work = json.loads(blob(commit, prefix + '-jobs.json'))
    packets = blob(commit, prefix + '-packets.tsv')
    require(frame == blob(commit, path) and sha(frame) == work['plan_sha256'] and
            work['registration'] == git('rev-parse', registration).decode().strip() and
            sha(packets) == work['build']['packets_sha256'], 'registration or packet substitution')
    require((work['blocks'], work['warm'], work['hot']) == (8, 4, 48), 'protocol')
    rows = {row['id']: row for row in plan['rows']}
    require(len(rows) == len(plan['rows']) == population and rows.keys() == work['jobs'].keys(), 'job IDs')
    cells = defaultdict(list)
    for row in rows.values():
        group = row.get('stratum'), row['natural']
        if lane in ('L', 'L2'):
            group = row['ga'], row['natural'] == 1
        cells[group].append((sha((f'pw10-{lane}-replicate:' + row['uid']).encode()), row['id']))
    repeats = sorted(key for cell in cells.values() for _, key in sorted(cell)[:ceil(len(cell)/10)])
    require(len(repeats) == replicas and repeats == work['replicate'], 'replicas')
    images = {}
    for line in packets.decode().splitlines():
        key, arm, natural, split, helper, space, grid, width, symbol, image = line.split()
        row = rows[key]
        kernel = plan['kernels'][row['uid']]
        size, cell = kernel['recipe']['size'], row['cell']
        parts = {'S': row['natural'], 'T': row['parts']}[arm]
        require((key, arm, helper) not in images and helper in ('0', '1') and
                row['ga'] == size['globalAccumulation'] and row['ga'] in
                ({2, 3} if lane in ('L', 'L2') else {2} if lane == 'F' else {3}), key)
        binary = bytes.fromhex(image)
        height, cols, depth, batch = (cell[field] for field in ('M', 'N', 'K', 'batch'))
        padded = 4 * row['tiles'] * cell['MT0'] * cell['MT1'] * parts if parts > 1 else 0
        require((int(natural), int(split), int(space)) == (row['natural'], parts, padded), key)
        if helper == '1':
            require(row['ga'] == 2 and parts == 2 and len(binary) == 128 and width == '256', key)
            words = unpack_from('<32I', binary)
            require(words[:8] == (3, 0, 4, 0, 3, 0, 5, 0) and words[8:15] == (0, 0, 0x3f800000, 0, 0, 0, 0)
                    and words[15:21] == (height, height * cols) * 3
                    and words[21:] == (0, height, cols, batch, parts) + (0,) * 6, key)
            elements = height * cols * batch
            vector = 1 if elements <= 2048 else gcd(height, 4)
            require(int(grid) == ceil(elements / (int(width) * vector)) and symbol.endswith(f'_VW{vector}'), key)
            symbol = sha(symbol.encode())
        else:
            require((int(grid), int(width), symbol) == (parts * row['tiles'], kernel['threads'], row['symbol']), key)
            group = size['workGroupMappingXCCGroup']
            traversal = ((304 if group == -1 else group) << 22) | (size['workGroupMappingXCC'] << 16) | size['workGroupMapping']
            control = (size['globalSplitUCoalesced'] << 15) | (size['globalSplitUWorkGroupMappingRoundRobin'] << 14) | parts
            require(len(binary) == kernel['abi']['packed'] == (172 if row['ga'] == 2 else 192), key)
            words = unpack_from('<26I', binary)
            require(words[:12] == (1, control, traversal, int(grid), height, cols, batch, depth, 1, 0, 2, 0)
                    and words[12:18] == (depth if row['layout'][0] == 'T' else height, height*depth,
                                          cols if row['layout'][1] == 'T' else depth, cols*depth, 0x3f800000, 0)
                    and words[18:22] == (4 if parts > 1 else 3, 0, 4 if parts > 1 and row['ga'] == 2 else 3, 0)
                    and words[22:] == (height, height*cols) * 2, key)
        images[key, arm, helper] = [space, grid, width, symbol, sha(binary)]
    require(len(images) == population * 2 + sum(row['ga'] == 2 for row in rows.values()), 'incomplete packets')
    for key, row in rows.items():
        job = work['jobs'][key]
        command = [key, *(str(row['cell'][field]) for field in 'MNK'), row['layout'], row['cell']['dtype'], row['out'], '2']
        if lane in ('F', 'L', 'L2'):
            command.insert(4, str(row['cell']['batch']))
        for arm, forced in [('S', 0), ('T', row['parts'])]:
            uid = job['command'].split()[len(command) + 6]
            require(encoded(int(uid)) == row['uid'], key)
            command.extend([arm, '1', str(forced), '0', '3', str(row['index']), uid, *images[key, arm, '0']])
            if row['ga'] == 2 and (forced or row['natural']) > 1:
                command.extend(images[key, arm, '1'][1:])
            else:
                command.append('0')
        require(job['command'].split() == command + ['ST'] and job['release'] == row['release'], key)
    print(lane, sha(frame), 'packets', sha(packets), len(images), 'replicas', len(repeats))
    return rows, work


def main(commit='d41367a66ca', lane='E'):
    rows, _ = load(commit, lane)
    old = json.loads(blob('117f0c31d76', 'graph/perfwave9/inline-plan.json'))
    print('strict pairs', Counter((row['natural'], row['parts']) for row in rows.values()))
    prior = {item['id']: item for name in ('plan', 'c-plan') for item in
             json.loads(blob('117f0c31d76', f'graph/perfwave9/{name}.json'))['rows']}
    exposed = set()
    for key, case in old['cases'].items():
        source = prior[key]
        require(source['uid'] == case['uid'] and source['ga'] == 3, key)
        exposed.update(source[field] for field in ('id', 'body', 'uid', 'symbol', 'problem'))
    require(exposed.isdisjoint(row[field] for row in rows.values()
                               for field in ('id', 'body', 'uid', 'symbol', 'problem')), 'P20 collision')
    print('P20', len(old['cases']), 'overlap 0')


if __name__ == '__main__':
    main(*sys.argv[1:])

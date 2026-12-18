#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_panel.py [eval_revision] (unpriced E audit)."""

from collections import Counter, defaultdict
import json
from math import ceil
from struct import unpack_from
import sys

from review9_clock import blob, git, require, sha
from review9_embargo import FRAME, REGISTRATION
from review9_panel import encoded


def load(commit):
    frame = blob(REGISTRATION, FRAME)
    plan = json.loads(frame)
    work = json.loads(blob(commit, 'graph/eval10/e-jobs.json'))
    packets = blob(commit, 'graph/eval10/e-packets.tsv')
    require(frame == blob(commit, FRAME) and sha(frame) == work['plan_sha256'] and
            work['registration'] == git('rev-parse', REGISTRATION).decode().strip() and
            sha(packets) == work['build']['packets_sha256'], 'registration or packet substitution')
    require((work['blocks'], work['warm'], work['hot']) == (8, 4, 48), 'protocol')
    rows = {row['id']: row for row in plan['rows']}
    require(len(rows) == len(plan['rows']) == 506 and rows.keys() == work['jobs'].keys(), 'job IDs')
    cells = defaultdict(list)
    for row in rows.values():
        cells[row['natural']].append((sha(('pw10-E-replicate:' + row['uid']).encode()), row['id']))
    repeats = sorted(key for cell in cells.values() for _, key in sorted(cell)[:ceil(len(cell)/10)])
    require(len(repeats) == 52 and repeats == work['replicate'], 'replicas')
    images = {}
    for line in packets.decode().splitlines():
        key, arm, natural, split, helper, space, grid, width, symbol, image = line.split()
        row = rows[key]
        kernel = plan['kernels'][row['uid']]
        size, cell = kernel['recipe']['size'], row['cell']
        parts = {'S': row['natural'], 'T': row['parts']}[arm]
        require((key, arm) not in images and row['ga'] == size['globalAccumulation'] == 3, key)
        require((int(natural), int(split), int(helper), int(grid), int(width), symbol) ==
                (row['natural'], parts, 0, parts * row['tiles'], kernel['threads'], row['symbol']), key)
        binary = bytes.fromhex(image)
        traversal = (304 << 22) + (size['workGroupMappingXCC'] << 16) + size['workGroupMapping']
        require(len(binary) == kernel['abi']['packed'] == 192 and unpack_from('<8I', binary) ==
                (1, 0xc000 + parts, traversal, int(grid), cell['M'], cell['N'], 1, cell['K']), key)
        require((int(space) > 0) == (parts > 1), key)
        images[key, arm] = [space, grid, width, symbol, sha(binary), '0']
    require(len(images) == 1012, 'incomplete packets')
    for key, row in rows.items():
        job = work['jobs'][key]
        command = [key, *(str(row['cell'][field]) for field in 'MNK'), row['layout'], row['cell']['dtype'], row['out'], '2']
        for arm, forced, offset in [('S', 0, 14), ('T', row['parts'], 27)]:
            uid = job['command'].split()[offset]
            require(encoded(int(uid)) == row['uid'], key)
            command.extend([arm, '1', str(forced), '0', '3', str(row['index']), uid, *images[key, arm]])
        require(job['command'].split() == command + ['ST'] and job['release'] == row['release'], key)
    print('E', sha(frame), 'packets', sha(packets), len(images), 'replicas', len(repeats))
    return rows, work


def main(commit='d41367a66ca'):
    rows, _ = load(commit)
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

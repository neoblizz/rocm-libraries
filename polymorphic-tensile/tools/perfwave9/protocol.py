#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.protocol [--cohort AB|C|D] [PACKED_TSV]"""

import argparse
from collections import Counter
from math import ceil, sqrt
from pathlib import Path
import struct

from detaxis.packet import controls, uid_number
from graph_origami.evidence import parse, require, sha, unique
from perfwave9.panel import PLAN, compact, regime
from perfwave9.worker import C_BOUND as C_DIGEST
from perfwave9.worker import D_BOUND as D_DIGEST
from steer8.regime import structural


PANEL_DIGEST = '40e4e0d3abaad6a0a6e5247bfed13d9a602661bc172eeb8f5939bd4edf51bcd7'
PANELS = {'AB': PANEL_DIGEST, 'C': C_DIGEST, 'D': D_DIGEST}
EDITS = {'su0': 'ASR', 'uso1': 'ASR', 'uso2': 'ACD', 'gsu': 'AGH', 'gsu_strict': 'STU'}
GATES = {'A': (0, False), 'S': (1, False), 'C': (2, False), 'G': (0, True), 'T': (1, True)}
REPAIRS = {'R': 'S', 'D': 'C', 'H': 'G', 'U': 'T'}
BLOCKS, WARM, HOT = 8, 4, 48
GPUS = tuple(range(8))


def prefix(cohort):
    require(cohort in PANELS, 'unknown panel')
    return '' if cohort == 'AB' else cohort.lower() + '-'


def plan(cohort='AB'):
    raw = PLAN.with_name(prefix(cohort) + 'plan.json').read_bytes()
    require(sha(raw) == PANELS[cohort], 'different registration')
    return parse(raw)


def recovery(row, kernel, parts):
    size = kernel['recipe']['size']
    cell = row['cell']
    along_m = ceil(cell['M'] / cell['MT0'])
    along_n = ceil(cell['N'] / cell['MT1'])
    if min(along_m, along_n) == 1:
        return 0
    domains = size['workGroupMappingXCC']
    window = min(row['tiles'], 304 * size['CUOccupancy'] / (domains * parts))
    width = max(1, min(along_n, round(sqrt(window * cell['MT0'] / cell['MT1']))))
    return width if width != min(along_n, size['workGroupMapping']) else 0


def endpoint(row, kernel, arm):
    source = REPAIRS.get(arm, arm)
    mode, force = GATES[source]
    info = regime(kernel)
    cell = row['cell']
    rows, cols, depth = (cell[key] for key in 'MNK')
    natural = structural(info, rows, cols, depth, cell['batch'])
    require(natural['gsu'] == row['natural'] == cell['GSU'] and natural['starts'] == row['starts'], 'auto GSU')
    parts = row['parts'] if force else row['natural']
    wgm = recovery(row, kernel, parts) if source != arm else 0
    ops = [f'set(GlobalSplitU={parts})'] if force else []
    if mode == 1:
        info.update(su=0, shift=0, mapping=0)
    elif mode == 2:
        if parts == 1 and info['mapping'] == 1 and depth % cell['DU'] == 0 and natural['starts'] >= 2:
            cap = 1 << (natural['starts'] - 1).bit_length()
            if cap < min(natural['su_eff'], natural['tiles0']):
                info['su'] = cap
                ops.append(f'set(StaggerU={cap})')
        info['mapping'] = 0
    if mode:
        ops.append(f'add_node(USO,mode={mode})')
    if wgm:
        ops.append(f'set(WorkGroupMapping={wgm})')
    info['gsu'] = parts
    resolved = structural(info, rows, cols, depth, cell['batch'])
    protected = sum(1 << index for index, axis in enumerate(('rows', 'cols')) if axis in resolved['preserved'])
    require(protected == 3 if mode == 1 else protected & 2 if mode == 2 else protected, 'unsafe axis')
    size = kernel['recipe']['size']
    _, strict, mapping = controls(size)
    control = (strict & 0xc000) | parts | info['su'] << 16 | info['shift'] << 24 | info['mapping'] << 29
    traversal = (mapping & 0xffff0000) | (wgm or size['workGroupMapping'])
    return dict(mode=mode, force=parts if force else 0, wgm=wgm, gsu=parts, control=control, traversal=traversal,
                mask=protected, starts=resolved['starts'], effective=resolved['su_eff'], ops='; '.join(ops))


def endpoints(row, kernel):
    result = {arm: endpoint(row, kernel, arm) for arm in GATES}
    for arm, source in REPAIRS.items():
        item = endpoint(row, kernel, arm)
        if item['wgm'] and (source in ('G', 'T') or result[source]['control'] != result['A']['control']):
            result[arm] = item
    return result


def inputs(frame, *, resolve=endpoints, strided=False):
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        cell = row['cell']
        require(strided or cell['batch'] == 1, 'batch count required by packer')
        for arm, item in resolve(row, kernel).items():
            fields = [row['id'], row['release'], kernel['table'], cell['M'], cell['N'], cell['K'], row['layout'],
                      cell['dtype'], row['out'], row['index'], uid_number(row['uid']), row['symbol'], row['tiles'],
                      kernel['threads'], arm, item['mode'], item['force'], item['wgm']]
            if strided:
                fields.insert(6, cell['batch'])
            yield ' '.join(map(str, fields))


def packets(text):
    def decode(line):
        case, arm, natural, gsu, post, space, groups, width, symbol, image = line.split()
        raw = bytes.fromhex(image)
        words = list(struct.unpack(f'<{len(raw) // 4}I', raw))
        return (case, arm, int(post)), dict(natural=int(natural), gsu=int(gsu), space=int(space), groups=int(groups),
                                           width=int(width), symbol=sha(symbol.encode()) if int(post) else symbol,
                                           raw=words, sha=sha(raw))
    return unique(decode(line) for line in text.splitlines())


def validate(row, kernel, arm, item, main, post):
    cell = row['cell']
    rows, cols, depth = (cell[key] for key in 'MNK')
    parts = item['gsu']
    padded = 4 * row['tiles'] * cell['MT0'] * cell['MT1'] * parts if parts > 1 else 0
    require(main['natural'] == row['natural'] and main['gsu'] == parts and main['space'] == padded
            and main['width'] == kernel['threads'] and main['groups'] == row['tiles'] * parts
            and main['symbol'] == row['symbol'] and bool(post) == (parts > 1 and row['ga'] == 2),
            f"{row['id']} {arm} main geometry or allocation")
    words = main['raw']
    destinations = [4 if parts > 1 else 3, 0, 4 if post else 3, 0]
    strides = [rows, rows * cols]
    bias_type = {'f16': 4, 'bf16': 7, 'f32': 0}[row['out']]
    tail = [3, 0, 6, 0, 0] if row['ga'] == 3 else []
    require(words[:12] == [1, item['control'], item['traversal'], main['groups'], rows, cols, cell['batch'], depth, 1, 0, 2, 0]
            and words[12:18] == [depth if row['layout'][0] == 'T' else rows, rows * depth,
                                 cols if row['layout'][1] == 'T' else depth, cols * depth, 0x3f800000, 0]
            and len(words) * 4 == kernel['abi']['packed']
            and words[18:] == destinations + strides * 2 + [0, 0, 5, 0, bias_type] + [0] * 4 + tail + [0] * 8,
            f"{row['id']} {arm} wrong launch: {words[:8]}")
    if post:
        require(post['space'] == padded and post['natural'] == row['natural'] and post['gsu'] == parts
                and post['raw'] == [3, 0, 4, 0, 3, 0, 5, 0, 0, 0, 0x3f800000, 0, 0, 0, 0] + strides * 3
                + [0, rows, cols, cell['batch'], parts] + [0] * 6,
                'wrong helper')


def bind(frame, text, *, resolve=endpoints):
    images = packets(text)
    result = {}
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]
        result[case] = ends = resolve(row, kernel)
        for arm, item in ends.items():
            main = images.pop((case, arm, 0))
            post = images.pop((case, arm, 1), None)
            validate(row, kernel, arm, item, main, post)
            item['launches'] = [main, post] if post else [main]
    require(not images, 'unplanned launch')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cohort', choices=PANELS, default='AB')
    parser.add_argument('packets', type=Path, nargs='?')
    args = parser.parse_args()
    frame = plan(args.cohort)
    if args.packets:
        registered = bind(frame, args.packets.read_text())
        print(sha(compact(registered)), Counter(arm for ends in registered.values() for arm in ends))
    else:
        print(*inputs(frame), sep='\n')

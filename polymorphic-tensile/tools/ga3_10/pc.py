#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.pc PROFILE_RUN_DIR [--write]. Never read event labels here."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import struct

from ga3_10.audit import audit, transcript
from ga3_10.frame import OUT, PARTS
from ga3_10.observer import ORIGINAL, decode
from graph_origami.evidence import parse, publish, require, sha, unique
from perfwave9.panel import compact
from perfwave9.regions import canonical


CELLS = OUT / 'pc.jsonl'
REGIONS = ('loop', 'fast', 'main', 'setup', 'poll', 'partial', 'election', 'read_add', 'output', 'direct', 'other')


def classify(offset, ranges):
    for name in REGIONS[:-1]:
        if name in ranges:
            begin, end = ranges[name]
            if begin <= offset < end:
                return name
    return 'other'


def grid(info, job):
    width, tiles = job['width'], job['tiles']
    require(info['workgroup_size'] == dict(x=width, y=1, z=1), 'wrong workgroup')
    parts = info['grid_size']['x'] // (width * tiles)
    require(parts in PARTS and info['grid_size'] == dict(x=width * tiles * parts, y=1, z=1), 'unknown grid')
    return parts


def dispatches(profile, jobs, copies):
    symbols = unique((item['symbol'], case) for case, item in copies.items())
    images = unique((item['code_object_id'], item) for item in profile['code_objects'])
    devices = unique((item['id']['handle'], item) for item in profile['agents'])
    functions = {}
    for item in profile['kernel_symbols']:
        name = item['kernel_name']
        if not name.endswith('.kd'):
            continue
        case = symbols.get(sha(name[:-3].encode()))
        if case is None:
            continue
        image = images[item['code_object_id']]
        copy = copies[case]
        entry = item['kernel_address']['handle']
        require(devices[image['agent_id']['handle']]['name'] == 'gfx942' and entry - image['load_delta'] == copy['entry']
                and item['kernel_object'] - image['load_delta'] == copy['kd']
                and item['kernel_object'] + item['kernel_code_entry_byte_offset'] == entry, 'not the loaded incumbent')
        functions[item['kernel_id']] = case, item['code_object_id']
    ids = {}
    for record in profile['buffer_records']['kernel_dispatch']:
        info = record['dispatch_info']
        if info['kernel_id'] not in functions:
            continue
        case, image = functions[info['kernel_id']]
        parts = grid(info, jobs[case])
        require(info['dispatch_id'] not in ids and info['agent_id'] == images[image]['agent_id'], 'dispatch alias')
        ids[info['dispatch_id']] = case, parts, image
    require(Counter((case, parts) for case, parts, _ in ids.values()) ==
            {(case, parts): 32 for case in jobs for parts in PARTS}, 'missing sampled launches')
    return ids


def process(batch):
    folder, receipt, jobs, copies = batch
    witnesses = unique((case, values) for case, values, _ in transcript(folder, jobs, copies, receipt))
    profile, = parse((folder / 'pc_results.json').read_bytes())['rocprofiler-sdk-tool']
    ids = dispatches(profile, jobs, copies)
    raw = profile['buffer_records']['pc_sample_stochastic']
    require(raw, 'empty PC capture')
    candidates = defaultdict(list)
    refused = defaultdict(list)
    for sample in raw:
        record = sample['record']
        if record['dispatch_id'] not in ids:
            continue
        case, parts, image = ids[record['dispatch_id']]
        pc = record['pc']
        group = record['wrkgrp_id']
        require(0 <= group['x'] < parts * jobs[case]['tiles']
                and group['y'] == group['z'] == 0 and 0 <= record['wave_in_grp'] < jobs[case]['width'] // 64,
                'sample outside launch')
        if pc['code_object_id'] != image:
            refused[case].append(dict(dispatch=record['dispatch_id'], expected=image, pc=pc, parts=parts))
            continue
        candidates[case].append((parts, pc['code_object_offset'], sample['inst_index'], record['dispatch_id']))
    strings = profile['strings']['pc_sample_instructions']
    results = {}
    for case, job in jobs.items():
        copy = copies[case]
        identity, _, instructions, body = decode(ORIGINAL / case)
        require(identity.items() <= copy.items(), 'ELF mismatch')
        counts = {parts: Counter() for parts in PARTS}
        hits = defaultdict(set)
        support = defaultdict(set)
        for parts, address, index, launch in candidates[case]:
            offset = address - identity['entry']
            require(offset in instructions and 0 <= index < len(strings), 'invalid sampled PC')
            op = instructions[offset][0]
            word = struct.unpack_from('<I', body, offset)[0]
            require(canonical(op, hex(word)) == strings[index], 'sampled operation and release disagree')
            counts[parts][classify(offset, copy['regions'])] += 1
            hits[parts].add(offset)
            support[parts].add(launch)
        results[case] = dict(case=case, uid=job['uid'], body=copy['body'], gpu=receipt['gpu'],
                             gates=sha(compact(witnesses[case])), counts=counts, refused=refused[case],
                             distinct=[len(hits[parts]) for parts in PARTS],
                             covered_launches=[len(support[parts]) for parts in PARTS])
    return results


def summary(rows):
    totals = {}
    for parts in PARTS:
        keys = [item['counts'][str(parts)] for item in rows]
        counts = Counter()
        for item in keys:
            counts.update(item)
        totals[parts] = dict(samples=sum(counts.values()), bodies=sum(map(bool, keys)), counts=dict(counts),
                             refused=sum(event['parts'] == parts for item in rows for event in item['refused']),
                             sampled_launches=sum(item['covered_launches'][PARTS.index(parts)] for item in rows),
                             covered={name: sum(key.get(name, 0) > 0 for key in keys) for name in REGIONS})
    return totals


def replay(folder, write):
    jobs, copies, batches, receipt = audit(folder)
    inputs = [(directory, batch, {case: jobs[case] for case in batch['cases']},
               {case: copies[case] for case in batch['cases']}) for directory, batch in batches.items()
              if batch['mode'] == 'profile']
    with ProcessPoolExecutor(3) as pool:
        records = unique((case, record) for result in pool.map(process, inputs) for case, record in result.items())
    require(records.keys() == jobs.keys(), 'incomplete PC pass')
    raw = b''.join(compact(records[case]) for case in sorted(records))
    if receipt['start']['mode'] == 'profile':
        publish(CELLS, raw, write)
    else:
        require(not write, 'pilot capture is not calibration')
    return summary(list(map(parse, raw.splitlines())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for parts, result in replay(args.directory, args.write).items():
        print(parts, result['bodies'], result['samples'], result['counts'])

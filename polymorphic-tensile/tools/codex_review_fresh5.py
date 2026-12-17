#!/usr/bin/env python3
"""Usage: codex_review_fresh5.py RELEASE_DIR [MAIN_REV] — verify F structure before any performance join."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path

import yaml

from codex_review_freeze5 import BASE, FRAME, parse, sha
from codex_review_graphrows import Snapshot
from codex_review_library import encoded
from codex_review_pub4 import ancestor, git, published
from codex_review_queue import require
from codex_review_r2pins import metadata


REGISTER = '36de97491cc'
FRESH = 'graph/origami/fresh.json'
LOGIC = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201/Equality/'
LEDGER = 'graph/measurements.csv'
REGISTRY = 'graph/eval/graph-mag2-sets.json'
STRUCT = 'graph/codex-struct/panel.json'
ARCH = 'gfx1201'


def key(*fields):
    return '|'.join(map(str, (ARCH, *fields)))


def exposures(base, release):
    macros, problems, indices, uids = set(), set(), set(), set()
    for path in (LEDGER, FRAME):
        for row in base.csv(path).values():
            if row['arch'] == ARCH:
                macros.add(key(row['dtype'], row['MT0'], row['MT1'], row['DU']))
                problems.add(key(row['M'], row['N'], row['K'], row['batch'] or 1))
                if row['solution'].isdigit():
                    indices.add(int(row['solution']))
    registry = parse(base.text(REGISTRY))
    uids.update(registry['identification_union']['uids'])
    for group in registry['groups']:
        for row in group['cells']:
            if row['arch'] == ARCH:
                macros.add(key(row['dtype'], row['MT0'], row['MT1'], row['DU']))
                problems.add(key(*row['problem'].split('x'), 1))
                indices.add(int(row['pin']))
                uids.update(row['uids'])
    struct = parse(base.text(STRUCT))
    for case in struct['cases']:
        problems.add(key(case['rows'], case['cols'], case['depth'], 1))
    for pin in struct['pins']:
        indices.add(pin['index'])
        macros.add(key('f16', pin['height'], pin['width'], pin['step']))
        uids.add(encoded(int(pin['uid'])))
    entries = metadata(release, indices)
    uids.update(encoded(kernel['solutionUid']) for kernel in entries.values())
    symbols = {sha256(kernel['kernelName'].encode()).hexdigest() for kernel in entries.values()}
    return dict(problems=problems, macros=macros, indices=indices, uids=uids, symbols=symbols)


def canonical(item):
    raw = json.dumps(item, sort_keys=True, indent=2, allow_nan=False) + '\n'
    return sha256(raw.encode()).hexdigest()


def candidates(files, excluded):
    eligible, counts = [], Counter()
    for path in files:
        logic = yaml.load(git('show', f'{BASE}:{path}'), Loader=yaml.CSafeLoader)
        if isinstance(logic, list):
            problem, states, defaults, choices = logic[4], logic[5], {}, logic[7]
        else:
            problem, states, choices = (logic[name] for name in ('ProblemType', 'Solutions', 'ExactLogic'))
            defaults = logic.get('DefaultSolution', {})
        dtype = {0: 'f32', 4: 'f16'}.get(problem['DataType'])
        if not dtype or problem['DestDataType'] != problem['DataType']:
            continue
        width = 2 if dtype == 'f16' else 4
        by_index = {entry['SolutionIndex']: defaults | entry for entry in states}
        require(len(states) == len(by_index), 'duplicate Equality index')
        for dims, selection in choices:
            if len(dims) != 4:
                continue
            rows, cols, batch, depth = dims
            elements = rows * cols + rows * depth + cols * depth
            if (batch != 1 or min(rows, cols, depth) < 64 or depth % 16 or
                    width * elements > 768 << 20 or rows * cols * depth < 1 << 26):
                continue
            index = selection[0]
            state = by_index[index]
            if (state['GlobalSplitU'] != 1 or not state['WorkGroupMapping'] or state['WorkGroupMappingXCC'] <= 0
                    or state['StaggerUMapping'] not in (0, 1) or not state['BufferLoad'] or not state['BufferStore']):
                continue
            shape = [rows, cols, depth, batch]
            problem_key = key(*shape)
            macro = key(dtype, state['MacroTile0'], state['MacroTile1'], state['DepthU'])
            uid = state['SolutionUID']
            counts['structural'] += 1
            if macro in excluded['macros'] or problem_key in excluded['problems'] or uid in excluded['uids']:
                counts['history'] += 1
                continue
            require(not problem.get('Sparse'), 'sparse selection')
            eligible.append(dict(problem=problem_key, macro=macro, uid=uid, dtype=dtype,
                                 source=path, source_index=index, shape=shape,
                                 transA='NT'[int(problem['TransposeA'])], transB='NT'[int(problem['TransposeB'])]))
    print('logic files', len(files), 'before/history/after', counts['structural'], counts['history'], len(eligible))
    return sorted(eligible, key=canonical)


def check_fresh(snapshot, release):
    base = Snapshot(BASE)
    require(ancestor(BASE, 'origin/polymorphic-tensile') and ancestor(REGISTER, snapshot.rev), 'unpublished frame')
    require(sha(snapshot.rev, FRESH) == sha(REGISTER, FRESH), 'revised registration')
    frame = parse(snapshot.text(FRESH))
    require(frame['calibration'] == [] and frame['revision'] == base.rev, 'calibration or base changed')
    files = [path for path in git('ls-tree', '-r', '--name-only', BASE, '--', LOGIC).decode().splitlines()
             if path.endswith('.yaml') and '/' not in path[len(LOGIC):]]
    require(len(files) == 42 and set(frame['sha256']) == {*files, REGISTRY, LEDGER, STRUCT}, 'incomplete sources')
    for path, digest in frame['sha256'].items():
        require(sha(BASE, path) == digest, 'wrong source bytes')
    inverse = release / 'TensileLiteLibrary_lazy_gfx1201_UidMapping.dat.zlib'
    require(frame['uid_mapping_sha256'] == sha256(inverse.read_bytes()).hexdigest(), 'wrong release')
    excluded = exposures(base, release)
    for name, values in excluded.items():
        require(sorted(values) == frame['exclusions'][name], ('exclusions', name, len(values)))
    print('historical keys', {name: len(values) for name, values in excluded.items()})
    ordered = candidates(files, excluded)
    attempts = frame['attempts']
    require(ordered == [row['candidate'] for row in attempts] and len(ordered) == frame['eligible_before_caps'],
            'outcome-independent ordering')
    compiled = metadata(release, {item['index'] for item in attempts})
    retained, seen, by_uid = [], set(), Counter()
    for attempt in attempts:
        index = attempt['index']
        entry = compiled[index]
        item = attempt['candidate']
        uid = encoded(entry['solutionUid'])
        symbol = sha256(entry['kernelName'].encode()).hexdigest()
        require(uid == item['uid'] and symbol == attempt['symbol_sha256'], 'UID/index/symbol mismatch')
        require(index not in excluded['indices'] and symbol not in excluded['symbols'], 'physical overlap')
        reason = ('duplicate_problem' if item['problem'] in seen else 'uid_cap' if by_uid[uid] == 2 else None)
        require(attempt['excluded'] == reason, 'unregistered removal')
        if not reason:
            seen.add(item['problem'])
            by_uid[uid] += 1
            retained.append(attempt)
    require(set(frame['kernels']) == set(by_uid) and len(seen) == 9, 'identity coverage')
    strata = Counter()
    for attempt, row in zip(retained, frame['rows'], strict=True):
        item = attempt['candidate']
        size = compiled[attempt['index']]['sizeMapping']
        height, width = size['macroTile'][:2]
        rows, cols, depth, batch = item['shape']
        require(item['macro'] == key(item['dtype'], height, width, size['depthU']) and batch == 1
                and row['source_index'] == attempt['index'] and row['uid'] == item['uid'] and row['equality'] == item
                and row['id'] == 'F-' + canonical(item)[:12] and row['edit'] == 'add_node(USO,mode=1)'
                and not row['base'] and row['refusal'] is None, 'edited identity')
        loops = depth // size['depthU']
        require(size['PrefetchGlobalRead'] == 2 and size['globalSplitU'] == 1 and size['staggerUMapping'] == 1,
                'unexpected F regime')
        bound = loops >> size['staggerStrideShift']
        count = min(size['staggerU'], 1 << (bound.bit_length() - 1)) if bound else 0
        drivers = (cols + width - 1) // width
        starts = min(count, drivers)
        label = 'active' if starts > 1 else 'inactive'
        require(row['family'] == label and row['starts'] == starts, 'wrong control assignment')
        strata[label] += 1
    require(frame['strata'] == strata == {'active': 7, 'inactive': 2}, 'stratum totals')
    for name, size in dict(strata, full=len(seen)).items():
        expected = .003 * math.sqrt(145 / size) * (1 + .841621 / 1.959964)
        require(math.isclose(frame['planning_gap'][name], expected, rel_tol=1e-12), 'planning arithmetic')
    print(len(seen), 'problems', len(by_uid), 'UIDs', dict(strata), 'no known overlap')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    parser.add_argument('revision', nargs='?', default=REGISTER)
    args = parser.parse_args()
    check_fresh(published('codex-origami', args.revision), args.release)

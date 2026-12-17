#!/usr/bin/env python3
"""Usage: tools/codex_review_detaxis8.py [--column SHA | --local]. Check packets and source eligibility on CPU."""

import argparse
from collections import Counter, defaultdict
from math import ceil, log2
import re
from struct import pack_into

import yaml

from codex_review_exposure8 import (BASE, PRIMARY, blob, counts, disjoint, encode, extend, git, inverse, keys,
                                    parse, pin, require, sha, unique)
from codex_review_plan8 import LOGIC, PLAN, exclusions, frame, verified
from graph_origami.fresh import equality, numeric


AXIS = '8c3216f0dac3f1f2ec6fc3a640061dda46648447'
HOST = '5ecc792883c8a818715620243f2b4195dc23917e'
FOLDER = 'graph/detaxis/'
TARGET = 'codex-detaxis'
LEDGER = '5f05f6ef22d8e6be36711ee3fc9f20464d185fd8'


def logic(plan):
    registrations = {}
    records = {}
    for name, entry in plan['release'].items():
        require(entry['revision'] == BASE, 'source changed')
        for table, source in entry['tables'].items():
            if not any(source['logic'].endswith('_' + token + '.yaml') for token in
                       ('BH_UserArgs', 'BH_Bias_HAS_SAV_UserArgs')):
                raise ValueError('unexpected family')
            raw = verified(LOGIC / source['logic'], BASE)
            require(sha(raw) == source['sha256'], 'logic digest')
            before, exact = raw.split(b'\nExactLogic:\n')
            document = yaml.load(before, Loader=yaml.CSafeLoader)
            problem = document['ProblemType']
            dtype = {4: 'f16', 7: 'bf16'}[problem['DataType']]
            layout = ''.join('NT'[int(problem['Transpose' + side])] for side in 'AB')
            require(problem['DestDataType'] == problem['DataType'] and len(document['Solutions']) == source['solutions']
                    and exact.count(b'- - [') == source['keys'], 'source support')
            states = unique((item['SolutionIndex'], document['DefaultSolution'] | item) for item in document['Solutions'])
            for index, state in states.items():
                uid = state['SolutionUID']
                require((name, uid) not in records, 'ambiguous logic UID')
                records[name, uid] = index, state, dtype, layout
            for row in plan['rows']:
                if (row['release'], row['layout'], row['cell']['dtype']) != (name, layout, dtype):
                    continue
                cell = row['cell']
                shape = ', '.join(str(cell[field]) for field in ('M', 'N', 'batch', 'K'))
                pattern = rb'^- - \[' + shape.encode() + rb'\]\n  - \[([0-9]+), '
                index, = re.findall(pattern, exact, re.MULTILINE)
                uid = row['uid']
                require(uid not in registrations and states[int(index)]['SolutionUID'] == uid, 'not shipped pick')
                registrations[uid] = table
    require(registrations.keys() == plan['kernels'].keys(), 'partial source table')
    return records, registrations


def prediction(cell, count, shift, driver, low):
    word = low | (count << 16) | (shift << 24) | (driver << 29)
    loops = cell['K'] // cell['DU']
    require(driver in (0, 1) and 0 <= count <= 255 and not count & (count - 1)
            and 0 <= shift <= 31 and count << shift < 2**32, 'unsupported word')
    while count << shift > loops:
        count //= 2
    groups = ceil(cell['MN'[driver]] / cell['MT' + str(driver)])
    offsets = {(group & max(0, count - 1)) << shift for group in range(groups)}
    protected = ['rows', 'cols'] if len(offsets) == 1 else [['cols'], ['rows']][driver]
    return dict(word=word, mapping=driver, driver='MN'[driver], effective=count,
                starts=len(offsets), preserved=protected)


def controls(row, size, column):
    cell = row['cell']
    count, shift, driver = size['staggerU'], size['staggerStrideShift'], size['staggerUMapping']
    low = 1 + 32768 * size['globalSplitUCoalesced'] + 16384 * size['globalSplitUWorkGroupMappingRoundRobin']
    natural = prediction(cell, count, shift, driver, low)
    forecast = dict(off=natural, uso1=prediction(cell, 0, 0, 0, low))
    require(natural['starts'] == row['starts'] and natural['effective'] == row['effective']
            and row['driver'] == ('single' if natural['starts'] == 1 else natural['driver']), 'driver metadata')
    if column:
        require(driver == 1 and cell['K'] % cell['DU'] == 0 and natural['starts'] > 1, 'outside E1g')
        redirected = prediction(cell, count, shift, 0, low)
        limit = 1 << (natural['starts'] - 1).bit_length()
        forecast['e1'] = prediction(cell, limit, shift, 0, low) if limit < redirected['starts'] else redirected
    elif natural['starts'] > 1:
        forecast['flip'] = prediction(cell, count, shift, 1 - driver, low)
    require(encode(forecast) == encode(row['predictions']), 'different frozen axis')
    return forecast


def arguments(row, kernel, column):
    cell, recipe, abi = row['cell'], kernel['recipe'], kernel['abi']
    size, layout = recipe['size'], row['layout']
    rows, cols, depth = (cell[field] for field in ('M', 'N', 'K'))
    grid = ceil(rows / cell['MT0']) * ceil(cols / cell['MT1'])
    require(row['grid'] == grid and cell['GSU'] == cell['batch'] == size['LocalSplitU'] == 1
            and (size['globalSplitU'] == 1 or size['globalSplitU'] == -1 and grid > 152)
            and layout == recipe['transA'] + recipe['transB'] == cell['transA'] + cell['transB']
            and cell['dtype'] == cell['dtypeB'] == kernel['dtype'] and cell['layoutA'] == 'natural'
            and size['PrefetchGlobalRead'] == 2 and row['release'] == kernel['release'], 'scope or auto-GSU')
    bias = row['release'] == 'GridBased'
    require(abi['packed'] in ((172, 192) if bias else (136, 156)) and 0 <= abi['segment'] - abi['packed'] < 8,
            'unexpected ABI')
    group = size['workGroupMappingXCCGroup']
    traversal = size['workGroupMapping'] + (size['workGroupMappingXCC'] << 16) + ((304 if group == -1 else group) << 22)
    images = []
    for arm in controls(row, size, column).values():
        packet = bytearray(abi['packed'])
        pack_into('<8I', packet, 0, 1, arm['word'], traversal, grid, rows, cols, 1, depth)
        pack_into('<4If', packet, 48, rows if layout[0] == 'N' else depth, rows * depth,
                  depth if layout[1] == 'N' else cols, cols * depth, 1 / 1024)
        pack_into('<4I', packet, 88, rows, rows * cols, rows, rows * cols)
        if bias:
            pack_into('<I', packet, 120, 4)
        images.append(packet.hex())
    calls = max(4, min(128, ceil(2**35 / (rows * cols * depth))))
    command = [rows, cols, depth, layout, cell['dtype'], row['index'], numeric(row['uid']), row['symbol'],
               grid, kernel['threads'], calls, int(bias), *images]
    require(encode(command) == encode(row['launch']), 'ABI packet mismatch')
    return command


def roster(plan, records, row):
    kernel = plan['kernels'][row['uid']]
    recipe = kernel['recipe']
    size = recipe['size']
    name, uid = row['release'], row['uid']
    index, state, dtype, layout = records[name, uid]
    require(state['StreamK'] == 0 and state['StaggerU'] == size['staggerU']
            and (state['StaggerUMapping'] if state['StaggerU'] else 0) == size['staggerUMapping']
            and state['DepthU'] == size['depthU'] == row['cell']['DU'] and state['WorkGroupMapping'] == size['workGroupMapping']
            and state['GlobalSplitU'] == size['globalSplitU'] and state['PrefetchGlobalRead'] == size['PrefetchGlobalRead']
            and [state['MacroTile0'], state['MacroTile1'], 1] == size['macroTile'] == [row['cell']['MT0'], row['cell']['MT1'], 1]
            and index == kernel['logic_index'] and layout == row['layout'] and dtype == kernel['dtype']
            and recipe['arch'] == row['arch'] == PRIMARY and uid == recipe['uid'] and recipe['index'] == row['index']
            and recipe['symbol_sha256'] == row['symbol'] and kernel['abi']['body'] == row['body']
            and kernel['macro'] == row['macro'], 'wrong source or release')
    for alias in kernel['aliases']:
        _, other, kind, _ = records[alias['release'], alias['uid']]
        require(alias['release'] == name and alias['macro'] == row['macro'] and kind == dtype
                and (other['MacroTile0'], other['MacroTile1'], other['DepthU']) == (*size['macroTile'][:2], size['depthU']),
                'different release or geometry in aliases')
    return keys(row, kernel['aliases'], row['body'], inverse(PRIMARY, plan['release'][name]['images']))


def audit(revision, cohort, blocked):
    revision = pin(revision, TARGET)
    raw = blob(revision, FOLDER + cohort + '.json')
    plan = parse(raw)
    check = parse(blob(revision, FOLDER + 'cpu-' + cohort + '.json'))
    screen = parse(blob(revision, FOLDER + 'screen-' + cohort + '.json'))
    git('merge-base', '--is-ancestor', HOST, 'origin/pt/handoff-uso2-start-count')
    require(plan['cohort'] == cohort and plan['host'] == HOST and plan['base'] == BASE and plan['underfill'] == PLAN
            and plan['steering'] == pin(LEDGER, 'graph-steer-7') and plan['lane'] == 'bare'
            and encode([plan['physical'], plan['visible']]) == encode([2, 1])
            and sha(raw) == check['plan_sha256'] == screen['plan_sha256']
            and plan['ledger'] == screen['ledger'] == sha(blob(LEDGER, 'graph/steer7/exposure-ledger.json')),
            'wrong registration')
    records, tables = logic(plan)
    seen, groups, inputs, transcripts = defaultdict(set), Counter(), [], defaultdict(list)
    candidates = []
    for row in plan['rows']:
        kernel = plan['kernels'][row['uid']]
        extend(seen, roster(plan, records, row))
        args = arguments(row, kernel, cohort == 'column')
        groups[row['layout'] + '/' + row['driver']] += 1
        inputs.append([row['id'], row['release'], tables[row['uid']], *args[:12]])
        for name, build in check['bindings'].items():
            modes = 3 if cohort == 'column' and name != 'baseline' else 2
            for arm in range(modes):
                transcripts[name].append(['PACK', row['id'], arm, *args[5:10], args[12 + arm]])
        candidate = {field: row[field] for field in ('arch', 'id', 'uid', 'index', 'symbol', 'body', 'macro', 'problem')}
        candidates.append(dict(candidate, build=plan['libraries']['library/libhipblaslt.so'], declared_soft=[]))
    require(len(plan['rows']) == len(plan['kernels']) == len(seen['body']) == len(seen['problem'])
            == len({row['id'] for row in plan['rows']}) > 0 and set(transcripts) == {'baseline', 'pack', 'cpu'},
            'incomplete identities')
    disjoint(blocked, seen)
    require(encode(candidates) == blob(revision, FOLDER + 'CANDIDATES-' + cohort + '.json')
            and sha(encode(candidates)) == screen['candidates_sha256'], 'candidate file mismatch')

    def digest(rows):
        return sha(''.join(' '.join(map(str, line)) + '\n' for line in rows).encode())

    require(digest(inputs) == check['input_sha256'] and all(digest(lines) == check['bindings'][name]['stdout_sha256']
            and len(lines) == check['bindings'][name]['packets'] for name, lines in transcripts.items()), 'CPU transcript')
    arms = Counter(arm for row in plan['rows'] for arm in row['predictions'])
    require(sum(arms.values()) == check['arms'], 'different number of arms')
    return seen, dict(sha256=sha(raw), exposures=counts(seen), natural=groups, arms=arms)


def plans(column=None):
    blocked = exclusions()
    extend(blocked, frame(blocked)[0])
    results = {}
    axis, results['axis'] = audit(AXIS, 'axis', blocked)
    if column:
        extend(blocked, axis)
        _, results['column'] = audit(column, 'column', blocked)
    return results


def local():
    """D15 upper bound: necessary conditions only, no runtime inference or fallback."""
    folder = LOGIC / 'gfx1201/GridBased'
    tree = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201/GridBased'
    names = git('ls-tree', '--full-tree', '--name-only', BASE + ':' + tree).splitlines()
    require(len(names) == 42 and set(names) == {path.name for path in folder.glob('*.yaml')}, 'incomplete source tree')
    ledger_raw = blob(pin(LEDGER, 'graph-steer-7'), 'graph/steer7/exposure-ledger.json')
    ledger = parse(ledger_raw)
    hard, soft = ({value.replace('|HHS|', '|f16|') for value in ledger['keys'][tier]['macro']}
                  for tier in ('hard', 'soft'))
    tables, controls, survivors = {}, [], []
    counts = Counter()
    for name in names:
        raw = verified(folder / name, BASE)
        if raw.startswith(b'- '):
            head = yaml.load(b'\n- '.join(raw.split(b'\n- ', 5)[:5]), Loader=yaml.CSafeLoader)
            require(len(head) == 5 and head[2] == 'gfx1201', 'unexpected release format')
            problem = head[4]
        else:
            head = yaml.load(raw.split(b'\nSolutions:\n', 1)[0], Loader=yaml.CSafeLoader)
            require(head['ArchitectureName'] == 'gfx1201', 'unexpected logic architecture')
            problem = head['ProblemType']
        if any(problem.get(key, problem['DataType']) != 4 for key in ('DataTypeA', 'DataTypeB', 'DestDataType')) \
                or not problem['TransposeB']:
            continue
        layout = 'TT' if problem['TransposeA'] else 'NT'
        original, states, exact = equality(raw)
        require(original == problem and layout == 'TT' and name not in tables, 'changed local family')
        tables[name] = dict(layout=layout, sha256=sha(raw), solutions=len(states), keys=len(exact))
        require(len(set(tuple(shape) for shape, _ in exact)) == len(exact), 'ambiguous picks')
        for shape, choice in exact:
            params = states[choice[0]]
            if not params['StaggerU'] or params['StaggerUMapping'] != 1:
                continue
            counts['natural_N'] += 1
            rows, cols, batch, depth = shape[:4]
            height, width, step = (params[field] for field in ('MacroTile0', 'MacroTile1', 'DepthU'))
            if not (batch == 1 and min(ceil(rows / height), ceil(cols / width)) > 1 and 0 < depth <= 16384
                    and max(rows, cols) <= 16384 and rows * cols <= 2**24 and (rows + cols) * depth <= 2**27
                    and depth % step == 0):
                counts['outside_shape_or_tail'] += 1
                continue
            tile = f'gfx1201|f16|{height}|{width}|{step}'
            if tile in hard or tile in soft:
                counts['hard_macro' if tile in hard else 'soft_macro'] += 1
                continue
            require(params['GlobalSplitU'] == params['LocalSplitU'] == params['PrefetchGlobalRead'] == 1,
                    'unexpected schedule')
            shift = ceil(log2(max(1, params['StaggerUStride'] / (2 * step))))
            count = params['StaggerU']
            while count and (count << shift) > depth // step:
                count //= 2
            output = controls if count < 2 else survivors
            output.append(dict(M=rows, N=cols, batch=batch, K=depth, uid=params['SolutionUID'], shift=shift,
                               effective=count, logic_index=choice[0], DU=step, SU=params['StaggerU'], starts=max(1, count)))
    require(len(tables) == 1 and not survivors and len(controls) == 1, 'redo release and joint exposure checks')
    raw = blob(pin('a5ff73f24aa', TARGET), 'graph/edits/codex-detaxis-local.json')
    record = parse(raw)
    evidence = record['evidence']
    require(evidence['base'] == BASE and evidence['tree'] == tree and evidence['headers'] == len(names)
            and evidence['ledger'] == LEDGER and evidence['ledger_sha256'] == sha(ledger_raw)
            and evidence['rule'] == pin('6138036103c', TARGET) and encode(evidence['tables']) == encode(tables)
            and encode(record['counts']) == encode(counts) and encode(record['remaining_single_start']) == encode(controls)
            and record['eligible_upper_bound'] == len(survivors) and record['predicted_delta']['time_pct'] is None
            and record['measured_delta'] is None, 'incorrect local screen')
    return dict(tables=tables, counts=counts, remaining_single_start=controls, possible_active=survivors, edit=sha(raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--column')
    mode.add_argument('--local', action='store_true')
    args = parser.parse_args()
    print(encode(local() if args.local else plans(args.column)).decode(), end='')

#!/usr/bin/env python3
"""Usage: tools/codex_review_detaxis8.py [--column SHA]. Check prospective packets and joint exclusions on CPU."""

import argparse
from collections import Counter, defaultdict
from math import ceil
import re
from struct import pack_into

import yaml

from codex_review_exposure8 import (BASE, PRIMARY, blob, counts, disjoint, encode, extend, git, inverse, keys,
                                    parse, pin, require, sha, unique)
from codex_review_plan8 import LOGIC, PLAN, exclusions, frame, verified
from graph_origami.fresh import numeric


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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--column')
    args = parser.parse_args()
    print(encode(plans(args.column)).decode(), end='')

#!/usr/bin/env python3
"""Usage: tools/codex_review_plan8.py [--keys]. Audit underfill F1 against shipped logic and ledger 7."""

import argparse
from collections import defaultdict
from math import ceil, log
from statistics import median

from codex_review_exposure8 import (BASE, LOCAL, PRIMARY, aliases, blob, counts, data, disjoint, encode, extend,
                                    history, inverse, key, ledger, parse, pin, require, sha, unique)
from graph_origami.evidence import verified
from graph_origami.fresh import equality
from graph_origami.panel import LOGIC


PLAN = '2bbbbea84ce359f57d831f64254f578f62aaed0a'
DESIGN = 'ba0e51b3f138cc642c39656fae5872a5964f22c6'
FOLDER = 'graph/underfill/'
TARGET = 'codex-underfill'
LEDGER = '22a3ab2d44c'
LEVELS = {PRIMARY: [9, 20, 40, 80, 144, 224, 304], LOCAL: [2, 4, 8, 16, 32, 48, 64]}


def exclusions():
    blocked, _ = ledger(LEDGER, history()[0])
    blocked['macro'] = {value.replace('|HHS|', '|f16|').replace('|BBS|', '|bf16|') for value in blocked['macro']}
    return blocked


def activity(tiles, slots, units):
    return dict(grid=tiles, slots=slots, fill=tiles / slots, cus=units, active=min(units, tiles),
                fraction=min(1.0, tiles / units), steps=ceil(tiles / units), resident_steps=ceil(tiles / slots),
                multiwave_within_slots=units < tiles <= slots)


def support(row, kernel, states, identities, anchors, mapping):
    arch, cell = row['arch'], row['cell']
    units = LEVELS[arch][-1]
    dtype, layout = ('f16', 'NN') if arch == PRIMARY else ('bf16', 'TT')
    anchor_rows, anchor_cols, batch, anchor_depth = row['anchor']
    source = key(arch, anchor_rows, anchor_cols, anchor_depth, batch)
    require(source == row['source'] != row['problem'] and anchors[tuple(row['anchor'])] == kernel['logic_index']
            and (cell['M'], cell['N'], 1, cell['K']) not in anchors, 'not the registered source or transfer')
    recipe, state = kernel['recipe'], states[kernel['logic_index']]
    size = recipe['size']
    require(recipe['transA'] + recipe['transB'] == row['layout'] == cell['transA'] + cell['transB'] == layout
            and kernel['layout'] == layout and dtype == cell['dtype'] == cell['dtypeB']
            and cell['layoutA'] == 'natural' and batch == cell['batch'] == 1, 'wrong type, layout or batch')
    height, width, depth = cell['MT0'], cell['MT1'], cell['DU']
    tile = (height, width, depth)
    require(size['macroTile'] == [height, width, 1] and size['depthU'] == depth
            and all((alias['uid'], *tile) in identities for alias in kernel['aliases'])
            and state['SolutionUID'] == row['uid'] and state['WorkGroupMapping'] == size['workGroupMapping']
            and state['StaggerU'] == size['staggerU'] and state['StreamK'] == 0
            and state['GlobalSplitUAlgorithm'] == 'MultipleBuffer' and state['GlobalSplitU'] == size['globalSplitU']
            == cell['GSU'] == size['LocalSplitU'] == 1 and size['globalAccumulation'] == 2
            and size['workspaceSizePerElemC'] == 4 and not size['globalSplitUCoalesced']
            and kernel['internal_args']['gsu'] and kernel['internal_args']['staggerU'], 'wrong incumbent or mode')
    rows, cols, parts = cell['M'], cell['N'], row['parts']
    tiles, slots = rows // height * (cols // width), size['CUOccupancy'] * (304 if arch == PRIMARY else 32)
    probe = row['role'] == 'probe'
    require(row['role'] in ('probe', 'panel') and isinstance(parts, int) and not isinstance(parts, bool)
            and (parts == 1 if probe else parts in (2, 4))
            and row['base'] == 'add_node(USO,mode=1)'
            and row['edit'] == ('' if probe else f'add_node(SummationSplit,g={parts},GSUC=0,GA=2)')
            and row['lane'] == ('bare' if arch == PRIMARY else 'local')
            and rows % height == cols % width == cell['K'] % (depth * parts) == 0
            and row['workspace'] == row['padded'] == (0 if probe else rows * cols * parts * 4) <= 128 << 20
            and row['tiles'] == tiles and row['slots'] == slots, 'launch geometry or graph edit')
    expected = [activity(tiles * factor, slots, units) for factor in ([1] if probe else [1, parts])]
    require(encode(row['activity']) == encode(expected), 'incorrect resident slots, active CUs or waves')
    if probe:
        require(row['stratum'] == 'probe' and slots == units and row['reference'] is (tiles == units)
                and LEVELS[arch][row['level']] == tiles, 'not a single-wave series')
    else:
        near = row['stratum'] == 'near2'
        require(tiles < slots and (2 * tiles >= slots) == near == (cell['K'] < 6144)
                and parts == (4 if row['stratum'] == 'long4' else 2), 'wrong transfer regime')
    group = aliases(row, kernel, mapping)
    group['problem'].add(source)
    return group


def panel(arch, registered, rows, blocked):
    raw = verified(LOGIC / registered['family'], BASE)
    problem, states, exact = equality(raw)
    identities = {(entry['SolutionUID'], entry['MacroTile0'], entry['MacroTile1'], entry['DepthU'])
                  for entry in states.values()}
    anchors = unique((tuple(shape[:4]), pick[0]) for shape, pick in exact)
    require(sha(raw) == registered['logic_sha256'] and len(anchors) == (110 if arch == PRIMARY else 7000)
            and problem['DataType'] == problem['DestDataType'] == (4 if arch == PRIMARY else 7)
            and problem['TransposeA'] is problem['TransposeB'] is (arch == LOCAL), 'logic mismatch')
    mapping = inverse(arch, registered['images'])
    build = registered['libraries']['library/libhipblaslt.so']
    groups, roster = {'probe': defaultdict(set), 'panel': defaultdict(set)}, {}
    series, bodies = defaultdict(list), defaultdict(list)
    macros = {role: defaultdict(set) for role in groups}
    for row in rows:
        uid = row['uid']
        extend(groups[row['role']], support(row, registered['kernels'][uid], states, identities, anchors, mapping))
        macros[row['role']][row['macro']].add(uid)
        bodies[uid].append(row['stratum'])
        if row['role'] == 'probe':
            series[row['series']].append((uid, row['cell']['K'], row['level']))
        for problem_key in (row['source'], row['problem']):
            label = sha(f'splitcost6|{uid}|{problem_key}'.encode())[:16]
            identity = {field: row[field] for field in ('arch', 'uid', 'index', 'body', 'macro', 'symbol')}
            candidate = dict(identity, id=label, problem=problem_key, declared_soft=[], build=build)
            require(roster.setdefault(label, candidate) == candidate, 'inconsistent admission')
    candidates = blob(PLAN, FOLDER + f'CANDIDATES-{arch}.json')
    require(candidates == encode(list(roster.values())) and sha(candidates) == registered['admission']['candidates_sha256'],
            'different candidates')
    for group in groups.values():
        disjoint(group, blocked)
    disjoint(*groups.values())
    require(len(series) == 12 and len({values[0][:2] for values in series.values()}) == 12
            and all(values == [(*values[0][:2], level) for level in range(7)] for values in series.values())
            and all(strata == ['probe'] * 14 or sorted(strata) == ['bridge2', 'long4', 'near2']
                    for strata in bodies.values()) and bodies.keys() == registered['kernels'].keys()
            and len(bodies) == sum(len(group['body']) for group in groups.values()) == (18 if arch == PRIMARY else 12)
            and len(groups['probe']['body']) == 6, 'partial panel or series')
    report = dict(candidates=len(roster), by_role={role: counts(group) for role, group in groups.items()},
                  multiwave=[sum(row['activity'][arm]['multiwave_within_slots'] for row in rows if row['role'] == 'panel')
                             for arm in (0, 1)],
                  macro_bodies={role: sorted(map(len, values.values()), reverse=True) for role, values in macros.items()})
    return groups, report


def frame(blocked):
    raw = blob(pin(PLAN, TARGET), FOLDER + 'plan.json')
    inventory = blob(PLAN, FOLDER + 'inventory.json')
    plan, inputs = parse(raw), parse(inventory)
    require(sha(raw) == '9183cf421ba7941ab1e7960c03a615d7584e41a7505e138f882aa97ddd0f4793'
            and inputs['base'] == plan['base'] == BASE and sha(inventory) == plan['inventory_sha256']
            and pin(LEDGER, 'graph-steer-7') == inputs['steer'] and set(plan['panels']) == {PRIMARY, LOCAL}
            and len(plan['rows']) == len({row['id'] for row in plan['rows']})
            == len({row['problem'] for row in plan['rows']}) == 222, 'different frame')
    combined, report = defaultdict(set), {}
    for arch, registered in plan['panels'].items():
        require(inputs['releases'][arch].items() <= registered.items()
                and data('splitcost/runtime')['libraries'][arch] == registered['libraries'], 'release mismatch')
        groups, report[arch] = panel(arch, registered, [row for row in plan['rows'] if row['arch'] == arch], blocked)
        for group in groups.values():
            if combined:
                disjoint(group, combined)
            extend(combined, group)
    return combined, report


def sensitivity():
    plan = parse(blob(PLAN, FOLDER + 'plan.json'))
    raw = blob(pin(DESIGN, TARGET), FOLDER + 'roofs.json')
    forecast = parse(blob(DESIGN, 'graph/edits/codex-underfill-probe-freeze.json'))
    roofs = parse(raw)
    require(sha(raw) == forecast['evidence'][FOLDER + 'roofs.json'] ==
            '517dfc9e3dfd603312332ff8a1bb7137b55f532b2809425c6d3eb549c268182c'
            and roofs['plan_sha256'] == sha(encode(plan)) and roofs['rows'].keys() == {row['id'] for row in plan['rows']},
            'changed diagnostic')
    predicted = unique((row['id'], row) for row in forecast['rows'])
    references = unique((row['series'], row['id']) for row in plan['rows'] if row.get('reference'))
    changes, compute = defaultdict(list), defaultdict(int)
    for row in plan['rows']:
        if row['role'] != 'probe':
            continue
        reference = references[row['series']]
        full, = roofs['rows'][reference]
        item, = roofs['rows'][row['id']]
        frozen = predicted.pop(row['id'])
        estimates = {method: 100 * (item['cycles'][method] / full['cycles'][method] - 1)
                     for method in ('stock', 'ext+cost')}
        peak = item['peak_bound_cycles']
        require(frozen['reference'] == reference and frozen['measured_delta_pct'] is None
                and all(encode(frozen[name]) == encode(row[name]) for name in row if name in frozen and name != 'reference')
                and estimates == frozen['predicted_delta_pct']
                and 100 * (peak / full['cycles']['ext+cost'] - 1) == frozen['peak_service_bound_pct']
                and full['peak_bound_cycles'] == full['cycles']['ext+cost'], 'different frozen comparison')
        if not row['reference']:
            require(item['binding'] == 'l2' and item['sensitive'] is True, 'not L2-sensitive')
            changes[row['arch']].append(peak / item['cycles']['ext+cost'])
            compute[row['arch']] += item['terms']['compute'] > item['terms']['l2']
    require(not predicted and len(references) == 24 and all(len(group) == 72 for group in changes.values()),
            'incomplete probe design')
    return {arch: dict(peak_discount_pct=[100 * (1 - value) for value in (max(group), median(group), min(group))],
                       max_abs_log_shift=-log(min(group)), compute_above_l2=compute[arch])
            for arch, group in changes.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--keys', action='store_true')
    options = parser.parse_args()
    reserved, summary = frame(exclusions())
    summary['sensitivity'] = sensitivity()
    rendered = encode({field: sorted(values) for field, values in reserved.items()})
    print((rendered if options.keys else encode(dict(summary, sha256=sha(rendered)))).decode(), end='')

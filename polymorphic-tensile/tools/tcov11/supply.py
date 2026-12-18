#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.supply [--write --ledger]. CPU prefilter only."""

import argparse
from collections import Counter, defaultdict
import re

import yaml

from cover11 import admit, census as base
from eval10 import library
from ga3_10.roster import blob
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import IDENTITY, compact, save, uid_number
from perfwave9.panel_d import token
from tcov11 import census


T0 = 'e9074f9e8df'
PEER = '26ffaf9b2561494aed320fdcdb5899d76407587d'
TARGET = census.OUT / 'supply.json'
FIELDS = re.compile(rb'^  (SolutionIndex|SolutionUID|DepthU|NumThreads|GlobalSplitU|_GlobalAccumulation|'
                    rb'WorkGroupMappingXCCGroup|_WorkspaceSizePerElemC|MatrixInstruction): (.+)$', re.M)


def history():
    raw = blob('graph/eval11/history.json', PEER)
    require(sha(raw) == admit.HISTORY, 'unbound history')
    blocked = {field: set(values) for field, values in parse(raw)['keys'].items()}
    signatures = parse(verified(census.RESIDUAL, T0))['evidence']
    for group in ('A', *admit.EXTENSIONS):
        raw = blob('graph/eval11/' + group.lower() + '-plan.json', PEER)
        require(sha(raw) == (admit.FIRST if group == 'A' else signatures['panels'][group]), 'changed panel')
        for row in parse(raw)['rows']:
            for field in IDENTITY:
                blocked[field].add(token(row, field))
    for extension, signature in signatures['ledgers'].items():
        raw = verified(base.OUT / (extension + '-exclusions.json'), T0)
        require(sha(raw) == signature, 'different proof set')
        for field, values in parse(raw)['keys'].items():
            blocked[field].update(values)
    return blocked


def states(raw, entries):
    defaults = yaml.load(census.prior.section(raw, b'DefaultSolution'), Loader=yaml.CSafeLoader)
    result = defaultdict(list)
    for entry in entries.split(b'\n- ')[1:]:
        overrides = {name.decode(): value.decode() for name, value in FIELDS.findall(b'  ' + entry)}
        state = defaults | overrides
        index = int(state['SolutionIndex'])
        support = re.search(rb'SupportUserGSU: (true|false)', entry)
        result[index].append(dict(uid=str(uid_number(state['SolutionUID'])), gsu=int(state['GlobalSplitU']),
                                  mode=state.get('_GlobalAccumulation'), threads=int(state['NumThreads']),
                                  xcc_group=int(state['WorkGroupMappingXCCGroup']), depth=int(state['DepthU']),
                                  mi=str(state['MatrixInstruction']), user=bool(support and support[1] == b'true')))
    return result


def reason(state, shape, blocked):
    rows, cols, batch, depth = shape[:4]
    if state['uid'] in blocked['uid']:
        return 'seen_uid'
    if f'gfx942|{rows}|{cols}|{depth}|{batch}' in blocked['problem']:
        return 'seen_problem'
    if batch != 1 or min(shape[:4]) <= 0 or depth % 2 or depth > 65536 or depth < 2 * state['depth']:
        return 'batch_or_split_depth'
    if state['gsu'] not in (-1, 1):
        return 'fixed_split_or_persistent'
    if state['mode'] not in ('MultipleBuffer', 'MultipleBufferSingleKernel'):
        return 'no_GA2_or_GA3_in_source'
    if state['xcc_group'] != -1:
        return 'XCC_group'
    if state['threads'] not in (128, 256):
        return 'workgroup'
    if 4 * ((rows + cols) * depth + rows * cols) > library.LIMITS['allocation']:
        return 'allocation'
    return 'possible'


def inspect(path, item, blocked):
    raw = (census.prior.BASE / path).read_bytes()
    require(sha(raw) == item['source'], 'changed logic')
    _, entries, exact = census.sections(raw)
    kernels = states(raw, entries)
    counts, forms, candidates = Counter(), Counter(), Counter()
    seen = set()
    for match in census.prior.KEY.finditer(exact):
        key = tuple(map(int, match[1].split(b',')))
        matches = kernels[int(match[2])]
        guard = reason(matches[0], key, blocked) if len(matches) == 1 else 'ambiguous_or_missing_exact_index'
        counts[guard] += 1
        forms[len(key)] += 1
        if guard == 'possible':
            seen.add(key[:4])
            candidates[matches[0]['mi']] += 1
    modes = Counter(str(state['mode']) for matches in kernels.values() for state in matches)
    require(sum(counts.values()) == item['keys'] and sum(modes.values()) == item['solutions'], 'source supply drift')
    supports = sum(state['user'] for matches in kernels.values() for state in matches)
    return dict(keys=item['keys'], reasons=counts, key_lengths=forms, source_modes=modes,
                explicit_true_user_gsu_entries=supports, possible_mi=candidates, distinct_shapes=len(seen)), seen


def summary():
    source = verified(census.RESIDUAL, T0)
    blocked = history()
    groups, files, shapes = defaultdict(Counter), {}, defaultdict(set)
    for path, item in parse(source)['files'].items():
        result, seen = inspect(path, item, blocked)
        files[path] = result
        group = item['class_name']
        shapes[group].update(seen)
        groups[group].update(files=1, possible_files=int(bool(seen)), keys=item['keys'],
                             possible_keys=result['reasons']['possible'])
    for group, values in groups.items():
        values['distinct_shapes'] = len(shapes[group])
    return dict(schema='tcov11/source-supply/1', residual_sha256=sha(source), peer=PEER, files=files, groups=groups,
                units='YAML indications, not serialized eligibility. UID/problem negatives through L7 only. No ABI, '
                      'stride, body/symbol, service, descriptor or dispatch inference. Missing support is not false.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    report = summary()
    save(TARGET, compact(report), args.write)
    print(sha(compact(report)), 'files with possible supply / total; possible keys, shapes')
    for group, row in sorted(report['groups'].items()):
        print(group, row['possible_files'], '/', row['files'], row['possible_keys'], row['distinct_shapes'])
    if args.ledger:
        census.ledger('supply', TARGET, report['units'], groups=report['groups'])

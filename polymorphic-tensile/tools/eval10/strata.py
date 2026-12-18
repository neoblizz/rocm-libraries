#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.strata [--write]  # CPU-only GA2 registration"""

import argparse
from collections import Counter

import numpy as np
from scipy.optimize import linear_sum_assignment

from detaxis.registry import expand
from eval10.panel import OUT, PATH, PLAN, plan
from graph_origami.evidence import ROOT, encode, parse, require, sha
from perfwave9.inline import PLAN as INLINE
from perfwave9.inventory import RELEASES, load, tables
from perfwave9.panel import IDENTITY, compact, regime, save, supported
from perfwave9.panel_c import LIMITS
from perfwave9.panel_d import after_c, crosswalk, extend_history, token
from steer8.regime import ceil_div, structural
from steer8.wave2_sample import size_class


REGISTRATION = OUT / 'f-plan.json'
SEED = 9421017
SPACE = 128 << 20
PREFERENCE = 256 << 20
ELEMENTS = (1 << 32) - 256


def history():
    prior, kernels, blocked, proof, _, prefix = after_c()
    previous = prior['rows'] + prefix
    inline = parse(INLINE.read_bytes())['cases']
    require(len(inline) == 883 and {case: row['uid'] for case, row in inline.items()}
            == {row['id']: row['uid'] for row in previous if row['ga'] == 3}, 'P20 not contained in history')
    previous.extend(extend_history('D', kernels, blocked, proof)['rows'])
    reserved = plan()
    require(proof == reserved['history'] and prior['releases'] == reserved['releases'], 'history changed')
    previous.extend(reserved['rows'])
    for row in reserved['rows']:
        for field in (*IDENTITY, 'macro'):
            blocked[field].add(token(row, field))
    expand(list(kernels.values()), blocked)
    proof['sha256'][str(PATH.relative_to(ROOT))] = PLAN
    proof['sha256'][str(INLINE.relative_to(ROOT))] = sha(INLINE.read_bytes())
    proof['including_e'] = {key: len(values) for key, values in blocked.items()}
    proof['including_e_sha256'] = sha(encode({key: sorted(values) for key, values in blocked.items()}))
    require(all(token(row, field) in blocked[field] for row in previous for field in IDENTITY), 'incomplete exclusion')
    return previous, kernels, blocked, proof, prior['releases']


def stratum(shape):
    rows, cols, batch, depth = shape
    if batch > 1:
        return 'batch'
    if batch == 1 and max(rows, cols, depth) > LIMITS['max_dim']:
        return 'large'
    return None


def candidate(shape, kernel, blocked):
    rows, cols, batch, depth = shape
    info, recipe = regime(kernel), kernel['recipe']
    identity = f'gfx942|{rows}|{cols}|{depth}|{batch}'
    if identity in blocked['problem']:
        return 'exposed_problem', None
    if min(shape) <= 0 or depth % 2 or depth > 65536 or depth < 2 * info['du']:
        return 'exact_pattern_or_split_depth', None
    natural = structural(info, rows, cols, depth, batch)
    parts = 2 if natural['gsu'] == 1 else 1
    split = max(parts, natural['gsu'])
    tiles = ceil_div(rows, info['mt0']) * ceil_div(cols, info['mt1']) * batch
    if split > 8 or 4 * rows * cols * batch * split > SPACE:
        return 'split_or_logical_workspace', None
    if 4 * tiles * info['mt0'] * info['mt1'] * split > PREFERENCE:
        return 'padded_workspace', None
    if batch * max(rows, cols) * depth > ELEMENTS:
        return 'input_addressing', None
    layout = recipe['transA'] + recipe['transB']
    label = 'pw10-' + sha(compact([SEED, recipe['uid'], identity]))[:16]
    cell = dict(arch='gfx942', M=rows, N=cols, K=depth, batch=batch, dtype=kernel['dtype'], dtypeB=kernel['dtype'],
                transA=layout[0], transB=layout[1], MT0=info['mt0'], MT1=info['mt1'], DU=info['du'],
                GSU=natural['gsu'], layoutA='natural')
    return 'eligible', dict(id=label, stratum=stratum(shape), arch='gfx942', release=kernel['release'],
                            index=recipe['index'], uid=recipe['uid'], symbol=recipe['symbol_sha256'],
                            body=kernel['abi']['body'], macro=kernel['macro'], cell=cell, out=kernel['out'],
                            layout=layout, problem=identity, tiles=tiles, natural=natural['gsu'], parts=parts,
                            ga=info['ga'], starts=natural['starts'], size_class=size_class(rows, cols, depth),
                            band='/'.join((kernel['dtype'], kernel['out'], layout)), novel_macro=kernel['macro']
                            not in blocked['macro'])


def cell(row):
    return row['stratum'] + ('/g1' if row['natural'] == 1 else '/g>1')


def match(candidates):
    """Maximize disjoint coverage, then split removals, then batched keys, then seeded hash."""
    bodies = sorted({row['body'] for row in candidates})
    problems = sorted({row['problem'] for row in candidates})
    for field in ('uid', 'symbol'):
        mapping = {}
        for row in candidates:
            require(mapping.setdefault(token(row, field), row['body']) == row['body'], 'ambiguous ' + field)
    body_index = {body: index for index, body in enumerate(bodies)}
    problem_index = {problem: index for index, problem in enumerate(problems)}
    base = len(bodies) + 1
    scores = np.zeros((len(bodies), len(problems)), dtype=np.int64)
    edges = {}
    for row in sorted(candidates, key=lambda item: item['id']):
        edge = body_index[row['body']], problem_index[row['problem']]
        value = base**2 + base * (row['natural'] > 1) + (row['stratum'] == 'batch')
        score = value * base * 65536 + int(row['id'][-4:], 16)
        if score > scores[edge]:
            scores[edge], edges[edge] = score, row
    assignment = zip(*linear_sum_assignment(scores, maximize=True))
    rows = [edges[edge] for edge in assignment if edge in edges]
    return sorted(rows, key=lambda row: (cell(row), row['id']))


def draw():
    previous, kernels, blocked, proof, releases = history()
    pools = {'batch': [], 'large': []}
    screen = {name: Counter() for name in pools}
    for job in tables(RELEASES):
        header, items, choices = load(job)
        require(header == releases[job[0]]['tables'][job[2]], 'release changed')
        eligible = {index: item for index, item in items.items() if not supported(item, blocked)
                    and item['recipe']['size']['globalAccumulation'] == 2}
        for shape, index in choices:
            if index not in eligible:
                continue
            group = stratum(shape)
            if group:
                reason, row = candidate(shape, eligible[index], blocked)
                screen[group][reason] += 1
                if row:
                    pools[group].append(row)
    candidates = pools['batch'] + pools['large']
    rows = match(candidates)
    supply = {}
    for group in ('batch/g1', 'batch/g>1', 'large/g1', 'large/g>1', 'all'):
        options = [row for row in candidates if group == 'all' or cell(row) == group]
        picks = [row for row in rows if group == 'all' or cell(row) == group]
        supply[group] = dict(keys=len(options), bodies=len({row['body'] for row in options}),
                             problems=len({row['problem'] for row in options}), selected=len(picks),
                             novel=sum(row['novel_macro'] for row in picks))
    chosen, schedules = crosswalk(rows, kernels, blocked, previous, 2)
    require(all(row['ga'] == 2 and chosen[row['uid']]['recipe']['uid'] == row['uid'] for row in rows),
            'not a fresh GA2 incumbent')
    return dict(schema='eval10/ga2-registration/1', cohort='F', seed=SEED, history=proof,
                limits=dict(batch_one_dim_above=LIMITS['max_dim'], input_elements=ELEMENTS, logical_workspace=SPACE,
                            padded_workspace=PREFERENCE, min_depth_tiles=2, even_k_at_most=65536, max_parts=8),
                eligibility='All eligible exact keys; batch>1 first classification, else any dimension >65536. '
                            'Maximize matched bodies then g>1 then batch then seeded hash. No replacement.',
                embargo='No timing without Round 2 settled, steering and an independent freeze before E labels.',
                schedules=schedules, screen=screen, supply=supply, releases=releases, rows=rows, kernels=chosen)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame = draw()
    raw = compact(frame)
    save(REGISTRATION, raw, args.write)
    print(sha(raw), len(raw), frame['history']['including_e'])
    print(frame['screen'], frame['supply'], frame['schedules'])

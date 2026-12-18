#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.additions [--write | --preview]  # no labels or forecasts"""

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from math import ceil

import numpy as np
from scipy.optimize import linear_sum_assignment

from eval10 import census, library, panel, strata
from eval11 import registry
from graph_core import ARCH
from graph_origami.evidence import parse, require, sha, verified
from perfwave9 import inline, inventory
from perfwave9.panel import compact
from perfwave9.panel_c import LIMITS
from perfwave9.panel_d import token


SEED = 9421101
TIME_US = (2, 8, 32)
WORK_MIB = (1, 8, 32)
WIDTH = {'f16': 2, 'bf16': 2, 'f32': 4}
MIB = 1 << 20


def proxy(cell, output):
    hardware = ARCH['gfx942']
    height, width, depth, batch = (cell[key] for key in ('M', 'N', 'K', 'batch'))
    read = depth * (height * WIDTH[cell['dtype']] + width * WIDTH[cell['dtypeB']])
    store = height * width * WIDTH[output]
    flops = 2 * height * width * depth
    return batch * max(flops / (1e6 * hardware['peak_tflops'][cell['dtype']]),
                       (read + store) / (1e3 * hardware['dram_gbs']))


def stratify(row, kernel, file):
    cell = row['cell']
    group = f"GA{row['ga']}/" + ('batch' if cell['batch'] > 1 else 'single')
    capacity = 304 * kernel['recipe']['size']['CUOccupancy']
    scale = proxy(cell, row['out'])
    workspace = 8 * row['tiles'] * cell['MT0'] * cell['MT1']
    strata_key = f'{group}/t{bisect_left(TIME_US, scale)}/w{bisect_left(WORK_MIB, workspace / MIB)}'
    return dict(row, logic_file=file, macro_class=census.macro_class(cell['MT0'], cell['MT1']),
                id='pw11-' + sha(compact([SEED, row['uid'], row['problem']]))[:16],
                panel_stratum='A-batch' if cell['batch'] > 1 else 'A',
                stratum=strata_key, noise_cell=group, base_proxy_us=scale, workspace_bytes=workspace,
                extra_cohort=ceil(2 * row['tiles'] / capacity) > ceil(row['tiles'] / capacity))


def candidate(shape, kernel, blocked):
    reason, row = strata.candidate(shape, kernel, blocked)
    if row is None:
        return reason, None
    if row['natural'] != 1 or row['parts'] != 2:
        return 'not_addition', None
    refusal = inline.refusal(row, 2)
    if refusal:
        return refusal, None
    if row['ga'] == 3:
        reason, checked = library.candidate(shape, kernel, blocked)
        if reason != 'inline_batch':
            return reason, checked
        if row['tiles'] * kernel['sync_per_wg'] > 409600 * 16:
            return 'synchronizer_capacity', None
    return 'eligible', row


def scan(blocked, releases):
    raw = verified(census.OUTPUT, registry.BASE)
    require(sha(raw) == library.CENSUS, 'changed L census')
    scope = {key: item for key, item in parse(raw)['files'].items() if item['reason'] == 'check_serialized_release'}
    files, kernels, options = {}, {}, []
    totals = Counter()
    baseline = Counter()
    for job in inventory.tables(library.RELEASES):
        release, folder, prefix = job
        header, items, choices = library.source(job)
        name = f"gfx942/{inventory.matching(release)}/{header['file']}"
        require(header == releases[release]['tables'][prefix] and header['keys'] == scope[name]['keys']
                and header['source'] == scope[name]['sha256'] and name not in files, 'different release')
        mbsk = library.modes(census.BASE / name)
        reasons = {index: library.schedule(item, blocked, mbsk[item['logic_index']]) for index, item in items.items()}
        serialized = inventory.read(folder / (prefix + '.dat.zlib'))
        limits = {item['index']: [pred['value'] for pred in item['problemPredicate']['value']
                                  if pred['type'] == 'GlobalSplitUCheckMinK'] for item in serialized['solutions']}
        for index, item in items.items():
            if not reasons[index]:
                require(limits[index] == [[32, item['recipe']['size']['globalSplitU']]], 'split predicate drift')
        counts = Counter()
        for shape, index in choices:
            reason = reasons[index]
            if reason:
                counts[reason] += 1
                continue
            kernel = items[index]
            reason, row = candidate(shape, kernel, blocked)
            mode = 'GA' + str(kernel['recipe']['size']['globalAccumulation'])
            group = mode + ('/batch' if shape[2] > 1 else '/single')
            counts[group + '/' + reason] += 1
            if row is not None:
                if library.candidate(shape, kernel, blocked)[1] is not None:
                    baseline[group] += 1
                options.append(stratify(row, kernel, name))
                kernels[release, index] = kernel
        totals.update(counts)
        require(sum(counts.values()) == header['keys'], 'lost exact key')
        files[name] = dict(keys=header['keys'], reasons=counts)
    require(files.keys() == scope.keys() and sum(totals.values()) == 6130048, 'incomplete 30-file screen')
    return options, kernels, dict(files=files, reasons=totals, l_eligible_additions=baseline)


def match(options):
    """Maximize cardinality, then prefer scarce strata with seeded tie-breaks."""
    bodies = {value: index for index, value in enumerate(sorted({row['body'] for row in options}))}
    problems = {value: index for index, value in enumerate(sorted({row['problem'] for row in options}))}
    support = defaultdict(set)
    for row in options:
        support[row['stratum']].add(row['body'])
    count = len(bodies)
    require(count <= 1000, 'unexpected additions supply')
    benefit = (count + 1)**2 * 65536
    scores = np.zeros((count, len(problems)), dtype=np.int64)
    edges = {}
    for row in sorted(options, key=lambda item: item['id']):
        edge = bodies[row['body']], problems[row['problem']]
        value = benefit + (count - len(support[row['stratum']])) * 65536 + int(row['id'][-4:], 16)
        if value > scores[edge]:
            scores[edge], edges[edge] = value, row
    assignment = zip(*linear_sum_assignment(scores, maximize=True))
    selected = [edges[edge] for edge in assignment if edge in edges]
    return sorted(selected, key=lambda row: (row['stratum'], row['id']))


def supply(options, rows):
    pools, counts = defaultdict(list), Counter()
    for row in options:
        for key in ('all', row['noise_cell'], row['stratum']):
            pools[key].append(row)
    for row in rows:
        counts.update(['all', row['noise_cell'], row['stratum']])
    for mode in (2, 3):
        for batch in ('single', 'batch'):
            key = f'GA{mode}/{batch}'
            pools.setdefault(key, [])
            for time_bin in range(4):
                for work_bin in range(4):
                    pools.setdefault(f'{key}/t{time_bin}/w{work_bin}', [])
    return {key: dict(keys=len(pool), bodies=len({row['body'] for row in pool}),
                      problems=len({row['problem'] for row in pool}), selected=counts[key])
            for key, pool in pools.items()}


def sequential(single, batch):
    first = match(single)
    taken = {key: set() for key in registry.FIELDS}
    registry.include(taken, first)
    remaining = [row for row in batch if all(token(row, key) not in taken[key] for key in registry.IDENTITY)]
    second = match(remaining)
    registry.crosscheck(taken, second)
    return first + second, remaining


def draw():
    blocked, digest = registry.history()
    releases = panel.plan('L2')['releases']
    options, kernels, screen = scan(blocked, releases)
    single = [row for row in options if row['panel_stratum'] == 'A']
    batch = [row for row in options if row['panel_stratum'] == 'A-batch']
    rows, remaining = sequential(single, batch)
    hits = registry.crosscheck(blocked, rows)
    chosen = {row['uid']: kernels[row['release'], row['index']] for row in rows}
    require(all(chosen[row['uid']]['recipe']['uid'] == row['uid'] and chosen[row['uid']]['abi']['body'] == row['body']
                for row in rows), 'invalid UID or body mapping')
    shared = len({row['body'] for row in single} & {row['body'] for row in batch})
    require(sum(row['panel_stratum'] == 'A' for row in rows) == 294, 'single-batch support changed')
    require(not any(row['ga'] == 2 and (row['cell']['batch'] > 1 or max(row['cell'][key] for key in 'MNK') > 65536)
                    for row in options), 'unexpected GA2 supply')
    screen.update(schema='eval11/addition-screen/1', supply=supply(options, rows), hits=hits,
                  batch_overlap_bodies=shared, batch_only_maximum=len(match(batch)),
                  batch_residual=supply(remaining, rows[294:])['all'],
                  untested_no_supply=['GA2 batch > 1', 'GA2 max(M,N,K) > 65536'])
    frame = dict(schema='eval11/incumbents/1', cohort='A', seed=SEED, history=dict(registry_sha256=digest, hits=hits),
                 releases=releases, census_sha256=library.CENSUS, edit='gsu_strict',
                 primary=dict(seed=11001, draws=10000, GA2=['PA', 'F2+GA3'], GA3=['PA', 'Fp']),
                 forecasts={'codex-add11': 'all'},
                 secondary=['all methods vs zero', 'GA2: F2+GA3 minus Fp and F0 (also in-profile only)',
                            'GA x batch', 'base_proxy_us', 'workspace_bytes', 'crossed stratum', 'extra_cohort'],
                 limits=dict(logical=strata.SPACE, padded=strata.PREFERENCE, ga3_allocation=LIMITS['allocation'],
                             ga3_batch='single and A-batch', cache_hints_ab=[0, 0]),
                 sampling=dict(time_us_upper=TIME_US, workspace_mib_upper=WORK_MIB,
                               proxy='max(dense FLOP/peak by input storage type, (A+B+D bytes)/HBM bandwidth)',
                               assignment='single then residual batch; maximize cardinality then scarce strata and seeded hash'),
                 rows=rows)
    return frame, chosen, screen


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--write', action='store_true')
    action.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    frame, kernels, screen = draw()
    for group, info in sorted(screen['supply'].items()):
        if group.count('/') <= 1:
            print(group, info)
    print('hits', screen['hits'], 'L', screen['l_eligible_additions'])
    if not args.preview:
        registry.publish(frame, kernels, screen, args.write)

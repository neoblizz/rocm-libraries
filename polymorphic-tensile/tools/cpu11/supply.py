#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.supply --check|--write. W0, no launch or draw."""

import argparse
from collections import Counter, defaultdict
from math import prod
import subprocess

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching

from codex_review_library import read
from gfx1201_9 import panel
from graph_core import ceil_div, effective_su, tiles_along, wgm_tile
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9.panel import compact


BASE = '9c3ef857160b532237060bf96ed282b2850b01e6'
EVAL = 'a49009750c2d2c3150b11fd3da7d05c752d3a731'
ADD = '16ac9587cf11d30e91bb9ed76bd3800e2504babd'
OUT = ROOT / 'graph/cpu11'
MINIMUM = 96
REGIMES = ('multi', 'single')
AXES = ('index', 'uid', 'symbol', 'body', 'code')


def blob(pin, path):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{path}'], cwd=ROOT)


def problem_key(shape):
    rows, cols, batch, depth = shape
    return f'gfx1201|{rows}|{cols}|{depth}|{batch}'


def summary(blocked):
    ordered = {field: sorted(items) for field, items in blocked.items()}
    return dict(counts={field: len(items) for field, items in ordered.items()}, sha256=sha(compact(ordered)))


def include(previous, directory, samples):
    blocked = defaultdict(set, {key: set(values) for key, values in previous.items()})
    for sample in samples:
        identity = directory[sample['index']]
        require(all(sample[field] == identity[field] for field in AXES), 'G1 identity mismatch')
        blocked['index'].add(sample['index'])
        blocked['problem'].add(problem_key(sample['shape']))
    panel.expand(blocked, directory)
    return blocked


def history(directory, bundles):
    git('merge-base', '--is-ancestor', EVAL, 'origin/pt/codex-eval11')
    git('merge-base', '--is-ancestor', ADD, 'origin/pt/codex-add11')
    raw = blob(EVAL, 'graph/eval11/local-history.json')
    prior = parse(raw)
    require(prior['cpu_revision'] == BASE and sha(encode(directory)) == prior['release_identity_sha256']
            and sha(compact(bundles)) == prior['bundles_sha256'], 'changed E22 library')
    before = include({'index': prior['index'], 'problem': prior['problem']}, directory, [])
    require(summary(before) == prior['closure'], 'E22 alias closure changed')
    for source in ('gfx1201-10/wgm', 'gfx1201-10/single'):
        for row in map(parse, verified(f'graph/{source}/panel.jsonl', BASE).splitlines()):
            identity = directory[row['solution_index']]
            require(all(identity[key] in before[key] for key in AXES)
                    and problem_key((row['M'], row['N'], 1, row['K'])) in before['problem']
                    and identity['code'] == row['code'], 'A1 exclusion missing')
    pilot = blob(ADD, 'graph/add11/g1-pilot.json')
    support = blob(ADD, 'graph/add11/g1-support.json')
    rows = blob(ADD, 'graph/add11/g1-supply.jsonl')
    samples = parse(pilot)['samples']
    require(len(samples) == 12 and parse(pilot)['support_sha256'] == sha(support)
            and parse(support)['supply_sha256'] == sha(rows) and len(rows.splitlines()) == 2775,
            'G1 supply or pilot changed')
    after = include(before, directory, samples)
    reserved = include(after, directory, map(parse, rows.splitlines()))
    screens = dict(E22=before, G1=after, reserve_GF=reserved)
    proof = dict(eval11=EVAL, add11=ADD, e22_sha256=sha(raw), pilot_sha256=sha(pilot), supply_sha256=sha(rows),
                 masks={name: summary(screen) for name, screen in screens.items()})
    return screens, proof


def capacity(edges):
    pairs = sorted(set(edges))
    bodies = sorted({body for body, _ in pairs})
    problems = sorted({problem for _, problem in pairs})
    matched = 0
    if pairs:
        left = {value: index for index, value in enumerate(bodies)}
        right = {value: index for index, value in enumerate(problems)}
        coordinates = ([left[body] for body, _ in pairs], [right[key] for _, key in pairs])
        matrix = csr_matrix(([1] * len(pairs), coordinates), shape=(len(left), len(right)))
        matched = int((maximum_bipartite_matching(matrix, perm_type='column') >= 0).sum())
    return dict(keys=len(edges), codes=len(bodies), problems=len(problems), matched=matched,
                pairs_sha256=sha(compact(pairs)))


def closure(directory):
    """A code must own every other identity used in the capacity calculation."""
    aliases = defaultdict(dict)
    for identity in directory.values():
        for field in AXES[:-1]:
            code = aliases[field].setdefault(identity[field], identity['code'])
            require(code == identity['code'], 'code does not partition ' + field)


def classification(item, shape):
    rows, cols, batch, depth = shape
    size, support = item['sizeMapping'], item['internalArgsSupport']
    if batch != 1 or min(rows, cols, depth) < 2:
        return 'batch_or_degenerate'
    if (size['globalSplitU'] != 1 or size['LocalSplitU'] != 1 or size['workAssignment'] != 'StaticGrid'
            or size['tileProcessingStrategy'] != 'None' or size['adaptiveGemm'] or size['packBatchDims']):
        return 'not_stored_static_one'
    if (support['version'] != 3 or not support['wgm'] or not support['useUniversalArgs'] or support['useSFC']
            or not support['staggerU'] or size['workGroupMappingXCCGroup'] != -1 or size['workGroupMappingXCC'] != 1
            or size['workGroupMapping'] != 8 or size['staggerUMapping'] not in (0, 1)):
        return 'other_abi'
    tiles = ceil_div(rows, size['macroTile'][0]), ceil_div(cols, size['macroTile'][1])
    if min(tiles) <= 1:
        return 'identity'
    require(wgm_tile(1, *tiles, 8) != wgm_tile(1, *tiles, 1), 'no permutation')
    effective = effective_su(size['staggerU'], size['staggerStrideShift'], depth, size['depthU'], 1,
                             size['PrefetchGlobalRead'])
    starts = min(max(effective, 1), tiles_along(size['staggerUMapping'], *tiles, batch))
    return 'multi' if starts > 1 else 'single'


def budget(shape, dest):
    rows, cols, _, depth = shape
    precision = {0: 24, 4: 11, 7: 8}[dest]
    if depth % (1 << max(0, depth.bit_length() - precision)) or (dest == 4 and depth > 65504):
        return 'inexact_reference'
    memory = 2 * (rows + cols) * depth + rows * cols * (4 if dest == 0 else 2)
    if memory > 128 << 20 or rows * cols > 2**24 or 2 * rows * cols * depth > 2**36:
        return 'over_budget'
    return 'short' if 2 * rows * cols * depth < 2**28 else 'original'


def candidates(directory, bundles):
    inventory = parse(verified('graph/gfx1201-10/single/inventory.json', BASE))
    require(inventory['release_identity_sha256'] == sha(encode(directory)), 'changed text')
    tables = inventory['tables']
    counts, pool = Counter(), []
    for name, proof in tables.items():
        path = panel.SOURCE / name
        problem, states, records, exact, info = panel.read_table(path)
        prefix = info['release'].removesuffix('.dat.zlib')
        require(dict(info, co_sha256=bundles[prefix]) == proof, 'A1 table changed')
        descriptions = {}
        for entry in exact:
            shape, index = entry['key'], entry['index']
            item = records[index]
            regime = classification(item, shape)
            if regime not in REGIMES:
                counts[regime] += 1
                continue
            category = budget(shape, problem['DestDataType'])
            counts[category] += 1
            if category == 'inexact_reference':
                continue
            if index not in descriptions:
                state, identity = states[item['libraryLogicIndex']], directory[index]
                size = item['sizeMapping']
                desc = panel.describe(path, problem, state, item, {})
                require(not desc.pop('prior_uid_or_symbol') and desc['symbol'] == identity['symbol']
                        and str(item['solutionUid']) == identity['uid'] and size['globalAccumulation'] == 2
                        and size['WavefrontSize'] == 32 and desc['threads'] == 32 * size['waveNum']
                        and desc['threads'] == prod(size['workGroup']), 'A1 ABI changed')
                descriptions[index] = dict(desc, body=identity['body'], code=identity['code'],
                                           size_sha256=sha(encode(size)))
            rows, cols, _, depth = shape
            case = dict(descriptions[index], M=rows, N=cols, K=depth, size_class=panel.size_class(rows, cols, depth))
            case.update(panel.forecast(case))
            require((case['starts'] > 1) == (regime == 'multi'), 'start count disagreement')
            pool.append(dict(case, cohort=regime, problem=problem_key(shape), budget=category))
    require(len(tables) == 12 and sum(counts.values()) == 96096, 'missing exact keys')
    return tables, counts, pool


def eligible(rows, blocked):
    return [row for row in rows if row['solution_index'] not in blocked['index']
            and row['problem'] not in blocked['problem']]


def coverage(rows):
    scopes = dict(original={'original'}, short_only={'short'}, W={'original', 'short'},
                  uncapped={'original', 'short', 'over_budget'})
    return {name: {group: capacity([(row['code'], row['problem']) for row in rows
                                    if row['budget'] in scope and row['cohort'] == group])
                   for group in REGIMES} for name, scope in scopes.items()}


def outside(tables, directory, blocked):
    """Count structural opportunities only: no typed packer or reference inferred for other tables."""
    known = {proof['release'] for proof in tables.values()}
    groups, sources = defaultdict(list), defaultdict(Counter)
    for prefix in read(panel.MAPPING).values():
        manifest = panel.LIB / (prefix + '.dat.zlib')
        release = read(manifest)
        items = unique((item['index'], item) for item in release['solutions'])
        for row in release['library']['rows']:
            kind = row['predicate']['type']
            if kind not in ('EqualityMatching', 'GridBasedMatching') or manifest.name in known:
                continue
            table = row['library']
            require([field['type'] for field in table['properties']] ==
                    ['FreeSizeA', 'FreeSizeB', 'BatchSize', 'BoundSize'], 'unsupported key order')
            sources[kind]['tables'] += 1
            sources[kind]['keys'] += len(table['table'])
            for entry in table['table']:
                index, shape = entry['index'], entry['key']
                if index in blocked['index'] or problem_key(shape) in blocked['problem']:
                    continue
                item = items[index]
                regime = classification(item, shape)
                if regime not in REGIMES:
                    continue
                dtype = item['problemType']['aType']
                pair = directory[index]['code'], problem_key(shape)
                for group in ('all', dtype):
                    groups[kind, group, regime].append(pair)
    return {kind: dict(sources[kind], unverified={group: {regime: capacity(groups[kind, group, regime])
                                                         for regime in REGIMES}
                                                 for group in sorted({key[1] for key in groups if key[0] == kind})})
            for kind in sorted(sources)}


def census():
    directory, bundles, _ = panel.release()
    closure(directory)
    screens, proof = history(directory, bundles)
    tables, counts, pool = candidates(directory, bundles)
    limits = {name: coverage(eligible(pool, blocked)) for name, blocked in screens.items()}
    extra = outside(tables, directory, screens['reserve_GF'])
    return dict(schema='cpu11/W0/1', base=BASE, inputs=proof, counts=counts, limits=limits,
                release_identity_sha256=sha(encode(directory)), minimum=MINIMUM, outside=extra,
                status='Structural supply only. Independent maxima, not registration or launch evidence.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = census()
    publish(OUT / 'w-supply.json', encode(result), args.write)
    for name, scopes in result['limits'].items():
        print(name, {key: [group['matched'] for group in value.values()] for key, value in scopes.items()})

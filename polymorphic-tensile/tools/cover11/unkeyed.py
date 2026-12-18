#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cover11.unkeyed [--write --ledger] [--jobs 3]."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
import sys

import yaml

from cover11 import census, releases
from cover11.residual import WAVE
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save


OUTPUT = census.OUT / 'unkeyed.json'
POLICY = ROOT.parent / 'projects/hipblaslt/tensilelite/tensilelite/ExecutionPolicy.py'
COUNTERS = ('policies', 'gsu', 'algorithm', 'user_gsu_source', 'atomic')


@lru_cache(maxsize=1)
def normalizer():
    verified(POLICY, WAVE)
    sys.path.insert(0, str(POLICY.parent.parent))
    try:
        from tensilelite import ExecutionPolicy
    finally:
        sys.path.pop(0)
    require(Path(ExecutionPolicy.__file__).resolve() == POLICY, 'unbound execution policy')
    return ExecutionPolicy.normalize_execution_policy_with_defaults


def schedules(data):
    """Count source intent, not solution legality or the runtime-resolved GSU."""
    require(data.get('ExactLogic') is None and data.get('RangeLogic') is None, 'unexpected lookup table')
    defaults = data.get('DefaultSolution', {})
    normalize = normalizer()
    counts = {key: Counter() for key in COUNTERS}
    inherited = 0
    for row in data['Solutions']:
        config = normalize(row, defaults)
        inherited += 'GlobalSplitU' not in row
        counts['policies'][config['TileProcessingStrategy'] + '/' + config['WorkAssignment']] += 1
        counts['gsu'][str(config['GlobalSplitU'])] += 1
        counts['algorithm'][config['GlobalSplitUAlgorithm']] += 1
        counts['atomic'][str(config['StreamKAtomic'])] += 1
        support = config['InternalSupportParams'].get('SupportUserGSU')
        counts['user_gsu_source'][{True: 'true', False: 'false', None: 'unspecified'}[support]] += 1
    return dict(**counts, inherited_gsu=inherited)


def shape_gate(problem):
    """Apply the source predicates only, never inventing a key or a selected index."""
    first = census.prior.reason(problem, census.prior.axes(problem)[0])
    if problem.get('GroupedGemm'):
        return 'grouped', first
    if first in ('not_strided_dense', 'sparse_or_swizzled'):
        return first, first
    if first == census.PASS:
        return 'dense', 'L'
    if first == census.TYPES:
        if releases.classify(problem):
            return 'dense', 'x1'
        added = releases.secondary(problem)
        if added and added[0] in ('x2i', 'x2v'):
            return 'dense', added[0]
    return 'dense', first


def inspect(job):
    path, item, digest = job
    raw = (census.prior.BASE / path).read_bytes()
    require(sha(raw) == digest, 'unbound logic: ' + path)
    data = yaml.load(raw, Loader=yaml.CSafeLoader)
    problem = data['ProblemType']
    require(data['ArchitectureName'] == 'gfx942' and len(data['Solutions']) == item['solutions']
            and item['keys'] == 0 and census.axes(problem) == (item['dtype'], item['layout']), 'source drift: ' + path)
    kind, gate = shape_gate(problem)
    return path, dict(family=item['family'], library=data['LibraryType'], metric=data['PerfMetric'],
                      mode=kind, source_gate=gate, solutions=item['solutions'], **schedules(data))


def summary(files):
    result = dict(files=len(files), solutions=sum(item['solutions'] for item in files), exact_keys=0,
                  inherited_gsu=sum(item['inherited_gsu'] for item in files))
    for field in COUNTERS:
        result[field] = sum((item[field] for item in files), Counter())
        require(sum(result[field].values()) == result['solutions'], 'incomplete partition: ' + field)
    return result


def unkeyed(jobs):
    raw = verified(census.OUTPUT, WAVE)
    old = verified(census.prior.OUTPUT, WAVE)
    source = parse(raw)
    require(sha(old) == source['baseline_sha256'] == census.CENSUS, 'different baseline')
    hashes = parse(old)['files']
    tasks = [(path, item, hashes[path]['sha256']) for path, item in source['files'].items()
             if item['reason'] in census.prior.REASONS.values()]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        files = dict(pool.map(inspect, tasks))
    by_selector, by_gate = defaultdict(list), defaultdict(list)
    for item in files.values():
        family = item['family']
        by_selector['/'.join((family, item['library'], item['metric'], item['mode']))].append(item)
        by_gate[family + '/' + item['source_gate']].append(item)
    families = {}
    for family, reason in census.prior.REASONS.items():
        totals = summary([item for item in files.values() if item['family'] == family])
        require(all(source['by_first_reason'][reason][key] == totals[key] for key in ('files', 'solutions', 'exact_keys')),
                'inconsistent directory: ' + family)
        families[family] = totals
    return dict(schema='cover11/unkeyed/1', pin=WAVE, census_sha256=sha(raw), policy_sha256=sha(POLICY.read_bytes()),
                families=families, by_selector={key: summary(group) for key, group in by_selector.items()},
                by_source_gate={key: summary(group) for key, group in by_gate.items()}, files=files,
                units='YAML solution entries after file defaults and selector normalization, before derivation. '
                      'Source gates ignore the missing dispatch. No launch, timing or new admission.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=3)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = unkeyed(args.jobs)
    save(OUTPUT, compact(result), args.write)
    print(sha(compact(result)), result['families'])
    if args.ledger:
        census.ledger('unkeyed', OUTPUT, result['units'], families=result['families'], selectors=result['by_selector'])

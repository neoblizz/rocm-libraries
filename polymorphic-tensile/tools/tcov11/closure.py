#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.closure [--write --ledger]. Census only; never draw."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from cover11 import admit, inventory as typed, releases as legacy
from detaxis.registry import expand
from eval10 import library
from ga3_10.roster import blob
from graph_origami.evidence import parse, require, sha, verified
from perfwave9 import inventory as base
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token
from steer8.wave2_sample import size_class
from tcov11 import census, coverage, inventory, supply


X3F = 'b8f23a3e4153cc1f2498685944c410fe5d373c2e'
XDATA = Path.home() / 'pt-data/codex-xcov11'
TARGET = census.OUT / 'x4t-fresh.json'


def add_codes(mapping, path, header, *, cached=True):
    cache = XDATA / 'texts' / (header['image'] + '.json')
    if cached and cache.exists():
        pairs = parse(cache.read_bytes())
    else:
        pairs = inventory.text_index(path).values()
    require(len(pairs) == header['bodies'], 'wrong ELF symbol count')
    for body, code in pairs:
        require(mapping.setdefault(body, code) == code, 'ambiguous link extent')


def reports(x3=None):
    cut = parse(verified(census.RESIDUAL, supply.T0))['evidence']
    result = {}
    for group, signature in cut['ledgers'].items():
        raw = verified(census.OUTPUT.parent / (group + '-exclusions.json'), supply.T0)
        require(sha(raw) == signature, 'different C48 cut')
        result[group] = parse(raw)
    for extension, revision in (x3 or {'x3f': X3F}).items():
        raw = blob(f'graph/xcov11/{extension}-exclusions.json', revision)
        graph = parse(blob(f'graph/edits/codex-xcov11-{extension}-interface.json', revision))
        require(sha(raw) == graph['evidence']['sha256'], 'different X3 proof')
        result[extension] = parse(raw)
    result['x4t'] = parse(coverage.TARGET.read_bytes())
    require(all(item['extension'] == key and item['source'] == cut['source_sha256'] for key, item in result.items()),
            'changed extension or source')
    return result


def directory(group, report):
    if group == 'x4t':
        return inventory.CACHE, inventory.load, inventory.tables(sorted(report['releases']))
    if group in ('x4e', 'x4v', 'x4m', 'x4p'):
        from tcov11 import dense
        return dense.CACHE, dense.load, dense.tables(sorted(report['releases']))
    if group.startswith('x3'):
        folders = {name: XDATA / name / 'Tensile/library/gfx942' for name in report['releases']}
        cache = XDATA / 'index'
        return cache, lambda job: base.load(job, cache_root=cache), base.tables(folders)
    return typed.CACHE, typed.load, base.tables({name: legacy.folder(name) for name in report['releases']})


def universe(ledgers):
    """Validate each immutable manifest and recover all aliases, not just those seen in a plan."""
    manifests = parse(blob('graph/eval11/a-plan.json', supply.PEER))['releases']
    pool, codes = [], {}
    for job in base.tables(library.RELEASES):
        name, folder, prefix = job
        header, items, _ = library.source(job)
        require(manifests[name]['tables'][prefix] == header, 'old table drift')
        add_codes(codes, folder / (prefix + '.co'), header)
        pool.extend(admit.identities(items))
    for group, report in ledgers.items():
        cache, load, jobs = directory(group, report)
        incremental = []
        for job in jobs:
            name, folder, prefix = job
            header, items, _ = load(job)
            expected = report['releases'][name]['tables'][prefix]
            require(all(expected[key] == value for key, value in header.items())
                    and expected['index'] == sha((cache / name / (prefix + '.mpk')).read_bytes()), 'changed index')
            add_codes(codes, folder / (prefix + '.co'), header, cached=not group.startswith('x4'))
            for item in items.values():
                abi = item['abi']
                if 'code' in abi:
                    require(codes[abi['body']] == abi['code'], 'uncertified unpadded identity')
            incremental.extend(admit.identities(items))
        require(len(incremental) == report['totals']['solutions'], 'incomplete universe')
        direct = defaultdict(set)
        for row in report['proofs'].values():
            for key in IDENTITY:
                direct[key].add(token(row, key))
        expand(incremental, direct)
        require({key: sorted(direct[key]) for key in IDENTITY} == report['keys'], 'proof closure drift')
        if 'trimmed' in report:
            require({codes[body] for body in direct['body']} == set(report['trimmed']['keys']), 'missing code alias')
        pool.extend(incremental)
        if group == 'x3f':
            reference = parse(blob('graph/xcov11/x3f-texts.json', X3F))
            require(sha(compact(codes)) == reference['mapping_sha256'], 'changed prior unpadded mapping')
    require({item['abi']['body'] for item in pool} == codes.keys(), 'incomplete extent map')
    return pool, codes


def signature(blocked):
    return dict(counts={key: len(values) for key, values in blocked.items()},
                sha256=sha(compact({key: sorted(values) for key, values in blocked.items()})))


def close(pool, codes, blocked):
    """First E20, then the joint fixed point across linker lengths as well as symbol and UID."""
    expand(pool, blocked)
    original = signature(blocked)
    while True:
        known = {codes[body] for body in blocked['body'] if body in codes}
        more = {body for body, code in codes.items() if code in known} - blocked['body']
        if not more:
            break
        blocked['body'].update(more)
        expand(pool, blocked)
    blocked['code'] = known
    return original, signature(blocked)


def closure(ledgers, predecessors=None, *, catalog=None):
    blocked = defaultdict(set, supply.history())
    pinned = parse(verified(census.RESIDUAL, supply.T0))['evidence']
    plans = dict(pinned['panels'], A=admit.FIRST)
    for group, raw in (predecessors or {}).items():
        frame = parse(raw)
        require(group not in plans and frame['cohort'] == group, 'duplicate predecessor')
        plans[group] = sha(raw)
        for row in frame['rows']:
            for field in (*IDENTITY, 'macro'):
                blocked[field].add(token(row, field))
    for item in ledgers.values():
        for field, keys in item['keys'].items():
            blocked[field].update(keys)
    pool, codes = catalog or universe(ledgers)
    padded, joint = close(pool, codes, blocked)
    return blocked, dict(history_sha256=admit.HISTORY, plans=plans, alias_entries=len(pool),
                         proof_ledgers={key: sha(compact(value)) for key, value in ledgers.items()},
                         mapping_sha256=sha(compact(codes)), padded=len(codes), unpadded=len(set(codes.values())),
                         e20=padded, joint=joint)


def scan(blocked):
    job, = inventory.tables(['TypeTNExplicit'])
    header, kernels, choices = inventory.load(job)
    guard = {index: inventory.schedule(item, blocked) for index, item in kernels.items()}
    strata, modes, seen, reasons = defaultdict(Counter), Counter(), defaultdict(set), Counter()
    for shape, index in choices:
        kernel = kernels[index]
        rows, cols, _, depth = shape
        area = census.prior.macro_class(*kernel['recipe']['size']['macroTile'][:2])
        cell = area + '/' + size_class(rows, cols, depth)
        reason = guard[index]
        if not reason:
            reason, row = inventory.candidate(shape, kernel, blocked)
            if row:
                require(reason == 'eligible', 'refused row')
                modes[f"GA{row['ga']}/{row['natural']}->{row['parts']}"] += 1
                for field in (*IDENTITY, 'code'):
                    seen[field].add(token(row, field))
        reasons[reason] += 1
        strata[cell][reason] += 1
    require(sum(reasons.values()) == header['keys'] == 285319 and sum(modes.values()) == reasons['eligible']
            and all(not (values & blocked[field]) for field, values in seen.items()), 'eligibility or exposure drift')
    return dict(file=header['file'], entries=len(kernels), exact_keys=header['keys'], reasons=reasons, modes=modes,
                eligible=reasons['eligible'], distinct={key: len(values) for key, values in seen.items()}, by_stratum=strata)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    blocked, proof = closure(reports())
    data = scan(blocked)
    result = dict(schema='tcov11/fresh/1', closure=proof, **data,
                  scope='Through L7, C48, X3f and X4t proof sets. Re-close with all intervening plans before drawing.')
    save(TARGET, compact(result), args.write)
    print(sha(compact(result)), proof['joint'], data['reasons'], data['distinct'], data['modes'])
    if args.ledger:
        census.ledger('x4t-supply', TARGET, result['scope'], eligible=data['eligible'], distinct=data['distinct'],
                      modes=data['modes'], alias_entries=proof['alias_entries'], closure=proof['joint']['sha256'])

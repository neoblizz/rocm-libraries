#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.extent [--write]  # CPU only, hidden device."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_library import unbundle
from eval10 import library
from eval10.timed import blob
from eval11 import extensions, registry
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9.panel import compact, save


CHECKPOINT = '6e88b999fd6'
PRIOR = ('A', 'L3', 'L4', 'L5', 'L6', 'L7')
CACHE = registry.DATA / 'gfx942-extents.json'
ARTIFACT = registry.OUT / 'extent.json'


def reference():
    git('merge-base', '--is-ancestor', CHECKPOINT, 'origin/pt/codex-xcov11')
    return parse(blob(CHECKPOINT, 'polymorphic-tensile/graph/xcov11/prior-texts.json'))


def sources():
    manifests = parse(verified(library.REGISTRATION, registry.BASE))['releases']
    for group, folder in library.RELEASES.items():
        for prefix, table in manifests[group]['tables'].items():
            yield folder / (prefix + '.co'), table['image'], table['bodies']
    interface = extensions.api(extensions.GRADIENT)
    for name in extensions.EXTENSIONS:
        path = interface.census.OUT / (name + '-exclusions.json')
        for group, record in parse(path.read_bytes())['releases'].items():
            for prefix, table in record['tables'].items():
                yield interface.releases.folder(group) / (prefix + '.co'), table['image'], table['bodies']


def inspect(job):
    path, digest, count = job
    require(sha(path.read_bytes()) == digest, 'changed gfx942 code object')
    with TemporaryDirectory() as work:
        symbols = unbundle(path, 942, Path(work))
    require(len(symbols) == count, 'missing ELF text')
    return [(sha(data), sha(data.rstrip(b'\0'))) for data in symbols.values()]


def mapping():
    peer = reference()
    if CACHE.exists():
        result = parse(CACHE.read_bytes())
    else:
        jobs = list(sources())
        require(len(jobs) == peer['files'], 'source universe changed')
        result = {}
        with ProcessPoolExecutor(max_workers=2) as pool:
            for entries in pool.map(inspect, jobs):
                for body, code in entries:
                    require(result.setdefault(body, code) == code, 'ambiguous symbol extent')
        require(sum(job[2] for job in jobs) == peer['symbols'], 'source count changed')
    require(sha(compact(result)) == peer['mapping_sha256'] and len(result) == peer['distinct_padded'] and
            len(set(result.values())) == peer['distinct_unpadded'], 'X2 and evaluator text maps disagree')
    if not CACHE.exists():
        save(CACHE, compact(result), True)
    return result


def families(extents):
    by_code = defaultdict(set)
    for body, code in extents.items():
        by_code[code].add(body)
    return {key: sorted(values) for key, values in by_code.items() if len(values) > 1}


def close(blocked, extents):
    codes = {extents[body] for body in blocked['body'] if body in extents}
    before = len(blocked['body'])
    blocked['body'].update(body for body, code in extents.items() if code in codes)
    return len(blocked['body']) - before


def replay():
    extents = mapping()
    rosters = {'history': registry.history()[0]['body']}
    for name in extensions.EXTENSIONS:
        raw = blob(extensions.GRADIENT, f'polymorphic-tensile/graph/cover11/{name}-exclusions.json')
        rosters[name] = set(parse(raw)['keys']['body'])
    for group in PRIOR:
        rows = registry.plan(group)[0]['rows']
        rosters[group] = {row['body'] for row in rows}
    summary, conflicts = {}, {}
    previous = set()
    for name, bodies in rosters.items():
        codes = {extents[body] for body in bodies if body in extents}
        summary[name] = dict(bodies=len(bodies), mapped=len(bodies & extents.keys()), codes=len(codes),
                             sha256=sha(compact(sorted(codes))))
        if name in PRIOR:
            conflicts[name] = dict(prior_hits=len(previous & codes), duplicate_or_missing=len(bodies) - len(codes))
        previous.update(codes)
    return dict(schema='eval11/gfx942-extents/1', scope='ELF symbol bytes less trailing zero bytes only; L through X2g',
                source=reference(), collisions=families(extents), rosters=summary, conflicts=conflicts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = replay()
    save(ARTIFACT, compact(result), args.write)
    print('X2', result['source']['mapping_sha256'], result['rosters']['history'], result['conflicts'])

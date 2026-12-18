#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.history [--write]. Rebuild through L15, without labels."""

import argparse
from pathlib import Path

from eval11 import registry, stream_plan
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save
from sk11 import fresh


DATA = Path.home() / 'pt-data/codex-eval12'
OUT = ROOT / 'graph/eval12'
BASE = '972265e34ed'
CLOSED = 'f65fc30a52353f45a8f89a4be415faceb7e5f847fda2edfc41bfed0c4c70ec67'
ARTIFACT = OUT / 'history.json'
CACHE = DATA / 'catalog.json'


def path(group, suffix):
    return OUT / (group.lower() + '-' + suffix)


def digest(blocked):
    return sha(compact(registry.ordered(blocked)))


def rebuild():
    blocked, manifests, evidence = fresh.prior()
    for group, receipt in evidence['plans'].items():
        require(receipt['plan'] == sha(verified(registry.path(group, 'plan.json'), BASE)), 'changed ' + group)
    registry.withdrawal('L12', evidence['plans']['L12']['plan'])
    report = parse(verified(fresh.packets.REPORT, BASE))
    raw = verified(fresh.packets.EXPOSED, BASE)
    require(sha(raw) == report['exposed_sha256'] and sha(fresh.packets.BOUND.read_bytes()) == report['bound_sha256'],
            'wrong SK3 predicate or exposure artifact')
    entries = fresh.catalog(manifests, evidence) + fresh.double_entries(report)
    fresh.include(blocked, parse(raw)['rows'])
    fresh.close(blocked, entries)
    offer = verified(fresh.OFFER, BASE)
    require(sha(offer) == stream_plan.SUPPLY and digest(blocked) == parse(offer)['evidence']['closed_sha256'],
            'different pre-L15 closure')
    prior, pin = registry.plan('L15', BASE)
    stream_plan.components(prior['rows'], entries)
    require(all(fresh.fresh(row, blocked) for row in prior['rows']), 'L15 exposure')
    fresh.include(blocked, prior['rows'])
    fresh.close(blocked, entries)
    require(digest(blocked) == CLOSED, 'post-L15 closure drift')
    evidence['plans']['L15'] = dict(n=len(prior['rows']), plan=pin)
    directory = compact(entries)
    DATA.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(directory)
    return dict(schema='eval12/history/1', base=BASE, prior=evidence, offer=sha(offer), exposed=sha(raw),
                bound=report['bound_sha256'], entries=len(entries), catalog=sha(directory),
                closed=CLOSED, counts={field: len(values) for field, values in blocked.items()})


def history(groups=()):
    proof = parse(ARTIFACT.read_bytes())
    directory = CACHE.read_bytes()
    require(sha(directory) == proof['catalog'], 'rebuild closure cache with eval12.history')
    entries = parse(directory)
    blocked, manifests, _ = fresh.prior()
    prior = registry.history()[0]['macro']
    for group in fresh.PRIOR:
        frame = parse(verified(registry.path(group, 'plan.json'), BASE))
        prior.update(row['macro'] for row in frame['rows'] if 'macro' in row)
    fresh.include(blocked, parse(verified(fresh.packets.EXPOSED, BASE))['rows'])
    fresh.include(blocked, registry.plan('L15', BASE)[0]['rows'])
    fresh.close(blocked, entries)
    require(digest(blocked) == proof['closed'] == CLOSED, 'closure mismatch')
    releases = {}
    for group in groups:
        raw = verified(path(group, 'plan.json'), 'HEAD')
        frame = parse(raw)
        require(frame['cohort'] == group and group not in releases, 'ambiguous predecessor')
        fresh.include(blocked, frame['rows'])
        prior.update(row['macro'] for row in frame['rows'] if 'macro' in row)
        releases[group] = sha(raw)
    fresh.close(blocked, entries)
    receipt = dict(base=sha(compact(proof)), predecessors=releases, closed=digest(blocked),
                   counts={field: len(values) for field, values in blocked.items()})
    blocked['macro'] = prior
    return blocked, entries, manifests, receipt


def check(rows, blocked, entries):
    hits = registry.crosscheck(blocked, rows)
    codes = {row['code'] for row in rows}
    hits['code'] = len(codes & blocked['code'])
    require(not hits['code'] and len(codes) == len(rows), 'stripped text collision')
    return dict(hits=hits, components=stream_plan.components(rows, entries))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    result = rebuild()
    OUT.mkdir(parents=True, exist_ok=True)
    save(ARTIFACT, compact(result), parser.parse_args().write)
    print(sha(compact(result)), result['entries'], result['counts'])

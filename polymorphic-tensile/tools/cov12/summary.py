#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.summary [--write]. Audit frozen supply, not timing credit."""

import argparse
from collections import Counter, defaultdict

from cov12 import census, controls, d18, eqsupply, joint, supply
from eval11 import stream_plan
from eval12 import history
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save


PIN = 'a84d2f33630e8790e43a2b493acdfc499882e85e'
CUT = {'codex-cov12': PIN, 'codex-cov12b': '02b6475f3c58ec18b03bfc2077ef2e187ff1ad33',
       'codex-eval12': '51fc449bce9142e60dc9e8062a6a53f8f884197f',
       'codex-sweep12p': 'ae2f31aa537bb249f9f1707f01ba800a3b9e8fb4',
       'codex-sweep12s': '971c02735812b0bbbd9cd9213859e4f53d68ec8c'}
PRIMARY = (*supply.CLASSES, 'indexed', *controls.TAGS, 'experimental', 'streamk', 'grouped', 'freesize',
           'complex', 'groupabi', 'converted', 'integer')
OUT = census.OUT / 'summary.json'
EDIT = ROOT / 'graph/edits/codex-cov12-summary.json'


def inputs():
    documents, sources = {}, {}
    for tag in ('residual', *PRIMARY, 'freesize-w', 'x1f'):
        record = (verified(census.EDIT, '8290d52d750') if tag == 'residual'
                  else eqsupply.frozen(EDIT.with_name(f'codex-cov12-{tag}.json'), PIN))
        evidence = parse(record)['evidence']
        path = census.OUTPUT if tag == 'residual' else census.OUT / f'supply-{tag}.json'
        raw = path.read_bytes()
        require(evidence.get('supply', evidence.get('path')) == str(path.relative_to(ROOT))
                and evidence['sha256'] == sha(raw), 'not the frozen evidence: ' + tag)
        doc = parse(raw)
        if tag != 'residual':
            require(doc['registration'] is False and doc['inputs'].get('model', census.MODEL) == census.MODEL,
                    'registration or different policy: ' + tag)
        documents[tag] = doc
        sources[tag] = dict(file=path.name, sha256=sha(raw), edit_sha256=sha(record))
    peer = parse(git('show', joint.PEER + ':polymorphic-tensile/graph/codex-cov12b/census.json'))
    require(peer['t0'] == sources['residual']['sha256'], 'different peer census')
    sources['peer'] = dict(pin=joint.PEER, path_keys_sha256=sha(compact(sorted(peer['files']))))
    return documents, peer['files'], sources


def classify(documents, peer):
    original = documents['residual']['files']
    decisions, released = {}, set()

    def decide(path, tag, disposition, cases=()):
        require(path not in decisions, 'duplicate disposition: ' + path)
        base = original[path]
        partition = census.partition(path)
        require(partition.items() <= base.items(), 'different original partition')
        decisions[path] = dict(**partition, first_reason=base['first_reason'], group=tag, disposition=disposition,
                               builder=d18.PEER if disposition == 'delegated' else d18.OWNER, cases=sorted(cases))

    for path, item in peer.items():
        require(original[path].items() <= item.items(), 'different delegated source')
        decide(path, 'unreleased' if item['first_reason'].startswith('unreleased_') else 'outputs', 'delegated')
    for path, item in original.items():
        if item['first_reason'] == 'different_cu_count':
            require(item['required_cus'] != 304, 'native hardware now matches')
            decide(path, 'residual', 'refused')
    nested = documents['freesize-w']
    require(nested['files'].keys() == documents['freesize']['files'].keys() and not nested['rows'],
            'C4-W must be a nested refusal')
    for tag in PRIMARY:
        doc = documents[tag]
        by_file = defaultdict(list)
        for row in doc['rows']:
            by_file[row['logic_file']].append(row['id'])
        require(by_file.keys() <= doc['files'].keys() and {row['id'] for row in doc['rows']}
                == doc.get('packet_hashes', {}).keys(), 'unbound row: ' + tag)
        for path, item in doc['files'].items():
            base = original[path]
            header = item.get('header', item)
            require(header['source'] == base['source'] and header.get('keys', base['keys']) == base['keys']
                    and census.partition(path).items() <= item.items(), 'different source or partition: ' + path)
            cases = by_file[path]
            if tag in (*supply.CLASSES, *controls.TAGS):
                require(sorted(item['fresh']) == sorted(cases), 'different released cases')
            if tag in supply.CLASSES:
                if not cases:
                    require(path in documents['indexed']['files'], 'missing C3 refusal recheck')
                    continue
                released.add(path)
            if tag == 'freesize':
                require(item['problems'] == nested['files'][path]['problems'], 'C4-W query drift')
            decide(path, tag, 'supplied' if cases else 'refused', cases)
    require(released == set(documents['indexed']['previously_released']), 'different C3 crosswalk')
    require(decisions.keys() == original.keys(), 'incomplete disposition ledger')
    return decisions


def identities(documents):
    """Separate cross-release uniqueness from the dated post-B1AB and S04 check on C20 only."""
    blocked, entries, _, closure = joint.close(CUT)
    require('polymorphic-tensile/graph/codex-cov12b/b1ab-plan.json' in closure['plans']
            and any('/codex-sweep12s/s04-' in path for path in closure['plans']), 'incomplete R101–104 cut')
    latest = [row for tag in controls.TAGS for row in documents[tag]['rows']]
    closure['C20'] = history.check(latest, blocked, entries)
    offered = [row for tag in PRIMARY for row in documents[tag]['rows']]
    exposed = [row for tag in controls.TAGS for row in parse(verified(controls.path(tag, 'plan.json'), PIN))['rows']]
    extra = documents['x1f']
    require(extra['files'].keys().isdisjoint(documents['residual']['files']), 'C9 overlaps T0')
    continuity = []
    for owner, batch in extra['batches'].items():
        raw = (census.OUT / batch['file']).read_bytes()
        rows = parse(raw)
        require(sha(raw) == batch['sha256'] and len(rows) == batch['pairs'] and all(
            census.partition(row['logic_file'])['owner'] == owner for row in rows), 'changed C9 shard')
        continuity.extend(rows)
    require(Counter(row['logic_file'] for row in continuity) ==
            {path: item['accepted'] for path, item in extra['files'].items()}, 'wrong C9 file counts')
    combined = offered + continuity + exposed
    catalog = set(map(tuple, entries))
    require(all(stream_plan.keys(row)[:4] in catalog for row in combined), 'identity absent from joint catalog')
    for axis in ('id', 'problem'):
        require(len({row[axis] for row in combined}) == len(combined), 'duplicate ' + axis)
    return dict(residual_pairs=len(offered), continuity_pairs=len(continuity), exposed=len(exposed),
                distinct_components=stream_plan.components(combined, entries), distinct_problems=len(combined),
                post_release=closure)


def build():
    documents, peer, sources = inputs()
    files = classify(documents, peer)
    identity = identities(documents)
    counts = Counter(item['disposition'] for item in files.values())
    groups = {}
    for tag in PRIMARY:
        selected = [item for item in files.values() if item['group'] == tag and item['cases']]
        groups[tag] = dict(screened=len(documents[tag]['files']), supplied=len(selected),
                           pairs=sum(len(item['cases']) for item in selected))
    require(sum(group['pairs'] for group in groups.values()) == identity['residual_pairs'], 'missing released pairs')
    return dict(schema='cov12/dispositions/1', pin=PIN, model=census.MODEL, sources=sources, counts=counts,
                files=files, by_binding=groups, identities=identity, registration=False, measured_delta=None,
                scope='S17 residual paths at T0, each once. Screened counts overlap. Original owners, not transfers. '
                      'C9 is outside T0. Supply at release, not a reservation or timed coverage. Reclose D18 and D27.')


def edit(report):
    return dict(schema='cov12/guard/1', id='codex-cov12-summary', regime='gfx942 304 CU, P1, S17 residual',
                ops=['require one disposition per file', 'separate disjoint supply from registration and timing'],
                structural_changes=[], nodes=['CUCount', 'WorkAssignment', 'GlobalSplitU', 'GRID_FILL', 'TIME'],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                graph_path='Selected incumbent -> bound split -> original P1 Origami(T) - Origami(S); '
                           'no new price in this audit', predicted_delta=None, measured_delta=None,
                evidence=dict(path=str(OUT.relative_to(ROOT)), sha256=sha(compact(report)), counts=report['counts'],
                              by_binding=report['by_binding'], pin=PIN, model=census.MODEL))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = build()
    save(OUT, compact(result), args.write)
    save(EDIT, encode(edit(result)), args.write)
    print(sha(compact(result)), result['counts'], result['identities']['post_release']['C20'])

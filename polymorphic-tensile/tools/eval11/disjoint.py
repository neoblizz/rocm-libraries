#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.disjoint A [L3 L4 ...] [--write]"""

import argparse

from eval10 import panel
from eval10.timed import blob
from eval11 import registry
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token


P3 = 'e3ea9f4f04e'
CALIBRATION = [('busyrate9/calibration', 'rows', 43), ('perfwave9/inline-plan', 'cases', 883),
               ('ga3-10/attribution-jobs', 'jobs', 528), ('ga3-10/clock-jobs', 'jobs', 162)]


def keys(rows):
    return {key: {token(row, key) for row in rows} for key in IDENTITY}


def roster():
    history, digest = registry.history()
    rosters = {'history': {key: history[key] for key in IDENTITY}}
    sources = {'history': digest}
    prior = {}
    for group in panel.REGISTRATIONS:
        rows = panel.plan(group)['rows']
        rosters[group] = keys(rows)
        sources[group] = panel.REGISTRATIONS[group][2]
        prior.update({row['id']: row for row in rows})
    for name, field, expected in CALIBRATION:
        raw = verified('graph/' + name + '.json', registry.BASE)
        records = parse(raw)[field]
        require(len(records) == expected, 'changed calibration roster')
        identities = [item if 'uid' in item else prior[case] for case, item in records.items()]
        rosters[name] = {'uid': {token(row, 'uid') for row in identities}}
        sources[name] = sha(raw)
    raw = blob(P3, 'polymorphic-tensile/graph/add11/traffic-jobs.json')
    traffic = parse(raw)['jobs']
    require(len(traffic) == 2648 and traffic.keys() == {case for case, row in prior.items()
            if row['natural'] == 1 and row['parts'] == 2}, 'different P3 census')
    rosters['P3 exposed'] = keys([prior[case] for case in traffic])
    sources['P3 exposed'] = sha(raw)
    for roster in rosters.values():
        require(all(values <= history[field] for field, values in roster.items()), 'gap in historical closure')
    return rosters, sources


def checks(groups):
    require(groups and groups[0] == 'A' and len(groups) == len(set(groups)), 'register A first, once')
    rosters, sources = roster()
    panels = {}
    for group in groups:
        frame, digest = registry.plan(group)
        require(set(frame['history'].get('predecessors', ())) == set(panels) - {'A'}, 'missing predecessor')
        for earlier, reference in frame['history'].get('predecessors', {}).items():
            require(reference['plan'] == sources[earlier], 'changed predecessor')
        panels[group] = keys(frame['rows'])
        sources[group] = digest
        if 'cover_revision' in frame:
            extension = frame.get('extension', 'x1')
            current = frame['history']['proof_ledger_sha256']
            ledgers = frame['history'].get('proof_ledgers', {extension: current})
            require(ledgers[extension] == current, 'unbound panel proofs')
            for name, expected in ledgers.items():
                file = f'polymorphic-tensile/graph/cover11/{name}-exclusions.json'
                source = frame['history'].get('proof_sources', {}).get(name, dict(revision=frame['cover_revision'], path=file))
                raw = blob(source['revision'], source['path'])
                require(sha(raw) == expected == sources.setdefault(name, sha(raw)), 'changed proof ledger')
                rosters[name] = {key: set(values) for key, values in parse(raw)['keys'].items()}
            for tag, source in frame['history'].get('extra_proofs', {}).items():
                raw = blob(source['revision'], source['path'])
                require(sha(raw) == source['sha256'] == sources.setdefault(tag, sha(raw)), 'changed external proof')
                rosters[tag] = keys(parse(raw)['rows'])
    comparisons = {}
    for group, fresh in panels.items():
        for name, earlier in {**rosters, **panels}.items():
            if group == name:
                continue
            hits = {key: len(values & fresh[key]) for key, values in earlier.items()}
            require(not any(hits.values()), group + ' exposure: ' + name)
            comparisons[group + ' vs ' + name] = hits
    return dict(schema='eval11/disjoint/1', sources=sources, hits=comparisons,
                scope='Direct identity intersections; calibration-only rows report UIDs. Transitive closure in plans.',
                cardinality={name: {key: len(values) for key, values in roster.items()}
                             for name, roster in {**rosters, **panels}.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('groups', nargs='+')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = checks(args.groups)
    raw = compact(result)
    save(registry.path(args.groups[-1], 'disjoint.json'), raw, args.write)
    print(sha(raw), len(result['hits']), 'comparisons, 0 hits')

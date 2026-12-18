#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.local_history [--write]  # masked CPU; prior to G1."""

import argparse
from collections import defaultdict

from eval10.timed import blob
from eval11 import registry
from gfx1201_9 import panel as prior, screen
from graph_origami.evidence import encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save


CPU = '9c3ef857160b532237060bf96ed282b2850b01e6'
SOURCES = {'gfx1201-9': 264, 'gfx1201-10': 264, 'gfx1201-10/wgm': 264, 'gfx1201-10/single': 96}
AXES = ('index', 'uid', 'symbol', 'body', 'code', 'problem')
REGISTRY = registry.OUT / 'local-history.json'


def problem(row):
    cell = row.get('cell', row)
    values = [cell[key] for key in ('M', 'N', 'K')] + [cell.get('batch', 1)]
    require(all(isinstance(value, int) and not isinstance(value, bool) and value > 0 for value in values),
            'missing shape')
    return 'gfx1201|' + '|'.join(map(str, values))


def identity(row, directory):
    index = row.get('solution_index', row.get('index'))
    entry = directory[index]
    require(str(prior.uid_number(row['uid'])) == entry['uid'] and row['symbol'] == entry['symbol']
            and all(row.get(key, entry[key]) == entry[key] for key in ('code', 'body')), 'changed release identity')
    key = problem(row)
    require(row.get('problem', key) == key, 'changed problem')
    return dict(entry, problem=key)


def keys(rows, directory):
    items = [identity(row, directory) for row in rows]
    return {key: {item[key] for item in items} for key in AXES}


def check(rows, directory, blocked):
    proposed = keys(rows, directory)
    require(rows and all(len(values) == len(rows) for values in proposed.values()), 'duplicate proposal')
    hits = {field: len(proposed[field] & blocked[field]) for field in AXES}
    require(not any(hits.values()), 'workstation exposure: ' + str(hits))
    return hits


def include(blocked, roster):
    for key, values in roster.items():
        blocked[key].update(values)


def summary(roster):
    return dict(counts={key: len(values) for key, values in roster.items()},
                sha256=sha(compact(registry.ordered(roster))))


def cpu_evidence(lookup, work):
    git('merge-base', '--is-ancestor', CPU, 'origin/pt/codex-cpu11')
    folder = 'polymorphic-tensile/graph/cpu11/'
    paths = git('ls-tree', '-r', '--name-only', CPU, '--', folder).splitlines()
    require(folder + 'wgm-work.jsonl' in paths, 'missing CPU attribution record')
    hashes, indices = {}, set()
    for path in paths:
        raw = blob(CPU, path)
        hashes[path] = sha(raw)
        indices.update(screen.find_indices(path, raw, lookup, True))
        if path.endswith('/wgm-work.jsonl'):
            rows = list(map(parse, raw.splitlines()))
            require(len(rows) == len(work) == 360 and {row['id'] for row in rows} == work.keys() and all(
                work[row['id']][key] == row[key] for row in rows for key in ('uid', 'code')), 'CPU attribution drift')
    return hashes, indices


def rebuild():
    directory, bundles, skipped = prior.release()
    signature = sha(encode(directory))
    blocked, axis, hashes = prior.exposure()
    for name, receipt in hashes.items():
        require(sha(verified(name, registry.BASE)) == receipt['sha256'], 'changed historical roster')
    history, digest = registry.history()
    include(blocked, {key: history[key] for key in ('uid', 'symbol', 'body')})
    blocked['problem'].update(value for value in history['problem'] if value.startswith('gfx1201|'))
    for name in prior.PRIOR:
        blocked['problem'].update(row['problem'] for row in parse(verified(name, registry.BASE))
                                  if row['arch'] == 'gfx1201')
    rosters = {'axis': keys(axis, directory)}
    work = {}
    for name, expected in SOURCES.items():
        source = f'graph/{name}/panel.jsonl'
        raw = verified(source, registry.BASE)
        rows = list(map(parse, raw.splitlines()))
        inventory = parse(verified(f'graph/{name}/inventory.json', registry.BASE))
        require(inventory['release_identity_sha256'] == signature and sha(raw) == inventory['sample_sha256']
                and len(rows) == expected, 'changed historical registration')
        hashes[source] = dict(sha256=sha(raw), count=expected)
        rosters[name] = keys(rows, directory)
        if name.endswith(('/wgm', '/single')):
            work.update({row['id']: row for row in rows})
    for roster in rosters.values():
        include(blocked, roster)
    lookup = screen.crosswalk(directory)
    archive = verified(screen.ARCHIVE, registry.BASE)
    for record in parse(archive).values():
        blocked['index'].update(record['indices'])
    for uid in screen.wave1():
        blocked['index'].update(lookup.get(uid.encode(), ()))
    scanned, matched = 0, {}
    for path, indices in screen.tracked(lookup, registry.BASE, ('notes', 'handoff')):
        scanned += 1
        known = indices & directory.keys()
        if known:
            matched[path] = sorted(known)
            blocked['index'].update(known)
    cpu_files, cpu_indices = cpu_evidence(lookup, work)
    blocked['index'].update(cpu_indices)
    prior.expand(blocked, directory)
    local = defaultdict(set)
    for index in blocked['index'] & directory.keys():
        for key, value in directory[index].items():
            local[key].add(value)
    local['problem'].update(blocked['problem'])
    require(all(roster[field] <= local[field] for roster in rosters.values() for field in AXES), 'exposure gap')
    report = dict(schema='eval11/gfx1201-history/1', revision=registry.BASE, registry_sha256=digest,
                  cpu_revision=CPU, cpu_files=cpu_files, cpu_indices=len(cpu_indices & directory.keys()),
                  release_identity_sha256=signature, release_indices=len(directory), skipped_v0=skipped,
                  bundles_sha256=sha(compact(bundles)), source=hashes, archive_sha256=sha(archive), files_scanned=scanned,
                  files_with_matches=len(matched), matches_sha256=sha(compact(matched)),
                  rosters={name: summary(roster) for name, roster in rosters.items()}, closure=summary(local),
                  index=sorted(local['index']), problem=sorted(local['problem']),
                  scope='Through P6 CPU11. Add G1 pilot and later exposures before any workstation registration.')
    return report


def load():
    raw = verified(REGISTRY, 'HEAD')
    report = parse(raw)
    directory, bundles, _ = prior.release()
    require(sha(encode(directory)) == report['release_identity_sha256'] and
            sha(compact(bundles)) == report['bundles_sha256'], 'workstation library changed')
    blocked = defaultdict(set, index=set(report['index']), problem=set(report['problem']))
    prior.expand(blocked, directory)
    require(summary(blocked) == report['closure'], 'workstation roster changed')
    return directory, blocked, sha(raw)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = rebuild()
    save(REGISTRY, compact(report), args.write)
    print(report['closure'], report['files_scanned'], report['files_with_matches'], report['cpu_indices'])

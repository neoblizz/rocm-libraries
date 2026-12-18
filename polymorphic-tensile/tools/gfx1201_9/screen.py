#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_9.screen [--archive] [--write]."""

import argparse
from collections import Counter, defaultdict
import csv
import io
from pathlib import Path
import re
import subprocess
import tarfile

from detaxis.packet import uid_number
from gfx1201_9.panel import BASE, CASES, INVENTORY, LEDGERS, OUT, expand, exposure, read_lines, release, strata
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from graph_origami.panel import uid_string
from split8.screen import FAMILY, source_uids


ARCHIVE = OUT / 'archive.json'
SCREEN = OUT / 'screen.json'
RAW = ('uso', 'uso-fp8', 'uso-fp8-r2', 'uso-col-parity', 'uso-column-mode', 'baseline-gfx1201', 'batch-invariance')
INDEX = re.compile(r'index|idx|^pin$|^algo$|(^|_)solution$|^sol[0-9]?$', re.I)
TOKEN = re.compile(rb'\b(?:0u[A-Za-z0-9]{9,11}|[0-9]{16,20}|[a-f0-9]{64}|Cijk_[A-Za-z0-9_]+)\b')


def crosswalk(identities):
    lookup = defaultdict(set)
    for index, identity in identities.items():
        for key in ('uid', 'body', 'code', 'symbol'):
            lookup[identity[key].encode()].add(index)
        lookup[uid_string(int(identity['uid'])).encode()].add(index)
    return lookup


def find_indices(name, raw, lookup, local):
    found = set()
    for token in TOKEN.findall(raw):
        found.update(lookup.get(sha(token).encode() if token.startswith(b'Cijk_') else token, ()))
    if local:
        found.update(map(int, re.findall(rb'^(?:ALGO(?:_REFUSED)?|LIST) (\d+) ', raw, re.M)))
        if name.endswith('.csv'):
            table = csv.DictReader(io.StringIO(raw.decode()))
            columns = [key for key in table.fieldnames or [] if INDEX.search(key)]
            for item in table:
                for key in columns:
                    value = (item.get(key) or '').strip()
                    if value.isdecimal() and len(value) <= 5:
                        found.add(int(value))
        if name.endswith('.json'):
            found.update(map(int, re.findall(rb'"(?:solution_index|source_index|index|pin)":\s*"?(\d{1,5})\b', raw)))
    return found


def archived(lookup):
    groups = {}
    for name in RAW:
        files, indices = [], set()
        folder = Path.home() / 'pt-data' / name
        for path in sorted(folder.rglob('*')):
            if path.is_file() and path.suffix in ('.log', '.txt', '.csv'):
                raw = path.read_bytes()
                found = find_indices(path.name, raw, lookup, True)
                if found:
                    files.append(sha(raw))
                    indices.update(found)
        require(indices, f'missing prior {name} evidence')
        groups[name] = dict(files=len(files), file_set=sha(encode(sorted(files))), indices=sorted(indices))
    return groups


def tracked(lookup, revision=BASE, extra=()):
    roots = ('data', 'bench', 'graph', 'orchestration/libsample', 'orchestration/ledger')
    command = ['git', 'archive', revision + ':polymorphic-tensile', *roots, *extra]
    with subprocess.Popen(command, stdout=subprocess.PIPE, cwd=ROOT.parent) as proc:
        with tarfile.open(fileobj=proc.stdout, mode='r|') as archive:
            for member in archive:
                if not member.isfile():
                    continue
                name = member.name
                local = ('gfx1201' in name or name.startswith('data/codex_col_')) and 'mi300' not in name
                raw = archive.extractfile(member).read()
                yield name, find_indices(name, raw, lookup, local)
        require(proc.wait() == 0, 'base archive failed')


def wave1():
    nominal, rows = {}, read_lines(LEDGERS / 'libsample_mi300x_wave1.jsonl')
    require(len(rows) == 1568, 'partial wave 1')
    for row in rows:
        name = row['file']
        if name not in nominal:
            nominal[name] = source_uids(verified(FAMILY / 'GridBased' / name, BASE))
        yield str(uid_number(nominal[name][row['logic_index']]))


def screen(archive, write):
    blocked, _, _ = exposure()
    identities, _, _ = release()
    inventory = parse(INVENTORY.read_bytes())
    require(sha(encode(identities)) == inventory['release_identity_sha256'], 'different release')
    require(sha(CASES.read_bytes()) == inventory['sample_sha256'], 'registration changed')
    expand(blocked, identities)
    lookup = crosswalk(identities)
    if archive:
        publish(ARCHIVE, encode(archived(lookup)), write)
    rows = read_lines(CASES)
    codes = {row['code']: row['id'] for row in rows}
    require(codes.keys().isdisjoint(blocked['code']), 'overlap with registration exclusions')
    reasons, evidence = defaultdict(list), {}

    def include(name, indices):
        present = set(indices) & identities.keys()
        groups = {identities[index]['code'] for index in present}
        hits = sorted(codes[code] for code in groups & codes.keys())
        for label in hits:
            reasons[label].append(name)
        blocked['index'].update(present)
        evidence[name] = dict(release_indices=len(present), codes=len(groups), hits=hits)

    include('registration', blocked['index'])
    nominal = set(wave1())
    include('wave1-nominal', {index for item in nominal for index in lookup.get(item.encode(), ())})
    for key, group in parse(ARCHIVE.read_bytes()).items():
        include('archive/' + key, group['indices'])
    scanned = 0
    for name, indices in tracked(lookup):
        if indices or name.startswith(('graph/origami/chanphase/', 'graph/origami/kstart/')):
            include(name, indices)
        scanned += 1
    expand(blocked, identities)
    kept = [row for row in rows if row['id'] not in reasons]
    require(kept and all(identities[row['solution_index']][key] not in blocked[key]
                         for row in kept for key in ('index', 'uid', 'symbol', 'body', 'code')), 'uncleared alias')
    excluded = blocked['index'] & identities.keys()
    return dict(base=BASE, inventory=sha(INVENTORY.read_bytes()), archive=sha(ARCHIVE.read_bytes()),
                scanned=scanned, files=evidence, wave1_nominal=len(nominal), excluded_indices=len(excluded),
                excluded_codes=len(blocked['code']), excluded_index_sha256=sha(encode(sorted(excluded))),
                withheld=reasons, cleared=[row['id'] for row in kept], strata=len(set(map(strata, kept))),
                cohorts=Counter(row['cohort'] for row in kept), layouts=Counter(row['layout'] for row in kept),
                destinations=Counter(row['dest'] for row in kept), tiles=len({tuple(row['mt']) for row in kept}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--archive', action='store_true', help='also audit the local historical log snapshot')
    args = parser.parse_args()
    result = screen(args.archive, args.write)
    publish(SCREEN, encode(result), args.write)
    print('withheld', len(result['withheld']), 'cleared', len(result['cleared']), result['cohorts'])
    print('collisions', [(key, len(item['hits'])) for key, item in result['files'].items() if item['hits']])

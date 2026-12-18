#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.census x1 [x3f ...] [--write]. Structural leads, not admission."""

import argparse
from collections import Counter, defaultdict

from cover11 import inventory as typed
from eval10 import census, library, panel
from eval12.history import DATA, history, path
from graph_origami.evidence import require, sha
from perfwave9 import inventory
from perfwave9.panel import compact, save
from sk11 import fresh
from tcov11 import dense, inventory as explicit
from xcov11 import inventory as native


READERS = dict(x1=typed, x2v=typed, x2i=typed, x2g=typed, x3f=native, x3s=native,
               x4t=explicit, x4m=dense, x4p=dense, x4e=dense, x4v=dense)
KEY_SEED = 9421200


def tables(extension, releases):
    if extension == 'base':
        yield from inventory.tables(library.RELEASES)
    else:
        yield from READERS[extension].tables(sorted(releases))


def read(extension, job, releases):
    name, _, prefix = job
    if extension == 'base':
        header, items, keys = library.source(job)
        file = f"gfx942/{inventory.matching(name)}/{header['file']}"
        require(header == releases[name]['tables'][prefix], 'changed original table')
    else:
        expected = releases[name]['tables'][prefix]
        directory = fresh.cache(extension, name) / name
        require(sha((directory / (prefix + '.mpk')).read_bytes()) == expected['index'], 'changed index')
        header, items, keys = READERS[extension].load(job)
        require(header.items() <= expected.items(), 'changed typed table')
        file = header.get('path', 'gfx942/GridBased/' + header['file'])
    return file, header, items, keys


def shortlist(extension, file, items, keys, blocked, codes):
    if extension == 'base':
        modes = library.modes(census.BASE / file)
        guards = {index: library.schedule(item, blocked, modes[item['logic_index']]) for index, item in items.items()}
        candidate = library.candidate
    else:
        reader = READERS[extension]
        guards = {index: reader.schedule(item, blocked) for index, item in items.items()}
        candidate = reader.candidate
    counts, directions, rows, additions = Counter(), Counter(), [], {}
    for shape, index in keys:
        reason = guards[index]
        if reason or shape[2] != 1:
            counts[reason or 'batch'] += 1
            continue
        reason, row = candidate(shape, items[index], blocked)
        if row is None:
            counts[reason] += 1
            continue
        counts['structural'] += 1
        row['logic_file'] = file
        cell = panel.category(row)
        directions[cell] += 1
        case = 'pw12-' + sha(compact([KEY_SEED, row['uid'], row['problem']]))[:16]
        if row['natural'] == 1 and extension == 'x1' and index in additions and additions[index]['id'] <= case:
            continue
        row.update(id=case, noise_cell=cell, code=codes[row['body']])
        require(fresh.fresh(row, blocked), 'missed an exclusion')
        if row['natural'] == 1 and extension == 'x1':
            additions[index] = row
        else:
            rows.append(row)
    rows.extend(additions.values())
    require(sum(counts.values()) == len(keys), 'structural census gap')
    return sorted(rows, key=lambda row: row['id']), counts, directions


def summary(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row['noise_cell']].append(row)
    return {cell: dict(keys=len(group), **{field: len({row[field] for row in group}) for field in fresh.packets.KEYS})
            for cell, group in sorted(groups.items())}


def scan(extension, blocked, codes, releases, proof):
    counts, directions, files, rows = Counter(), Counter(), {}, []
    for job in tables(extension, releases):
        file, header, items, keys = read(extension, job, releases)
        leads, partition, cells = shortlist(extension, file, items, keys, blocked, codes)
        require(file not in files, 'duplicate source')
        files[file] = dict(source=header['source'], table=header['table'], keys=len(keys), counts=partition,
                           directions=cells, leads=len(leads), leads_sha256=sha(compact(leads)))
        counts.update(partition)
        directions.update(cells)
        rows.extend(leads)
    require(rows or files, 'no source')
    require(len({row['id'] for row in rows}) == len(rows), 'ID collision')
    raw = compact(rows)
    (DATA / (extension + '-leads.json')).write_bytes(raw)
    return dict(schema='eval12/census/1', scope='Structural only. Not eligible until D27 and fresh cross-panel check.',
                extension=extension, history=proof, key_seed=KEY_SEED, counts=counts, files=files, directions=directions,
                lead_rule='Minimum seeded ID per index per file on X1 additions only; otherwise all structural leads.',
                leads=summary(rows), leads_sha256=sha(raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extensions', nargs='+', choices=['base', *READERS])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    denied, entries, manifests, evidence = history()
    mapping = {padded: code for _, _, padded, code in entries}
    for name in args.extensions:
        result = scan(name, denied, mapping, manifests[name], evidence)
        save(path(name, 'census.json'), compact(result), args.write)
        print(name, len(result['files']), result['directions'], result['leads'], flush=True)

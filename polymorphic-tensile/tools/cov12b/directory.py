#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.directory [--build-x3]. Validate T0 release inputs."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

from cov12b import census
from graph_origami.evidence import parse, require, sha, unique, verified
from perfwave9 import inventory
from perfwave9.panel import compact, uid_number
from tcov11 import releases, serial, tables
from xcov11 import inventory as packed


BASE = '38d2d1c45b27668600bcb3f6f9b8d62717528642'
DATA = Path.home() / 'pt-data/codex-cov12b'
X3 = 'X3_additional_output'
CATALOG = '8778d52f570a58d4b84c3499959252f900b6be1c2f9dce602be92fce77ad2696'


@dataclass
class Table:
    entry: dict
    header: dict
    items: dict
    choices: list
    problem: dict
    records: dict
    folder: Path

    def aliases(self):
        for item in self.items.values():
            recipe, abi = item['recipe'], item['abi']
            yield [str(uid_number(recipe['uid'])), recipe['symbol_sha256'], abi['body'], abi['code']]


def population():
    return parse(verified(census.INDEX, BASE))['files']


def x3_groups(files):
    groups = defaultdict(dict)
    for path, entry in files.items():
        if entry['tranche'] != X3:
            continue
        name = 'SideFloat' + (entry['interface']['gradient'] or 'E')
        require(entry['layout'] not in groups[name], 'duplicate X3 layout')
        groups[name][entry['layout']] = dict(path=path, class_name=X3, **entry)
    require(len(groups) == 3 and all(len(group) == 4 for group in groups.values()), 'incomplete X3 groups')
    return groups


def build_x3():
    """Use the unmodified logic-filter recipe in a session-private destination, not a peer's cache."""
    with patch.object(tables.census, 'DATA', DATA):
        for name, group in x3_groups(population()).items():
            tables.build(name, group, 2)
            print(name, 'verified', flush=True)


def jobs(files):
    for target in ('side', 'mixed', 'equality', 'epilogue'):
        prior = parse(verified(f'graph/codex-tcov11/{target}-dense.json', census.PIN))['files']
        for name, group in tables.groups(target).items():
            if any(entry['path'] in files for entry in group.values()):
                yield group, prior, (name, releases.folder(name))
    if any(entry['tranche'] == X3 for entry in files.values()):
        for name, group in x3_groups(population()).items():
            yield group, {}, (name, DATA / name / 'Tensile/library/gfx942')
    for path, entry in files.items():
        if entry['source_reason'] != 'sparse_or_swizzled':
            continue
        record = packed.releases.population()['x3s'][path]
        name = record['release']
        require(name and record['source'] == entry['source'], 'unavailable packed release')
        group = {entry['layout']: dict(path=path, class_name='x3s', **entry)}
        yield group, {}, (name, packed.releases.folder(name))


def read(files):
    """No eligibility inference from filenames. Bind the actual matcher, keys, UID map and both ELF extents."""
    result = {}
    for group, prior, (name, folder) in jobs(files):
        for job in inventory.tables({name: folder}):
            prefix = job[2]
            raw = inventory.read(folder / (prefix + '.dat.zlib'))
            records = unique((row['index'], row) for row in raw['solutions'])
            problem = raw['solutions'][0]['problemType']
            layout = ''.join('T' if problem['trans' + side] else 'N' for side in 'AB')
            path = group[layout]['path']
            if path not in files:
                continue
            entry = files[path]
            header, items, choices = serial.read(job, group)
            require(path not in result and header['path'] == path and records.keys() == items.keys()
                    and all(header[key] == entry[key] for key in ('source', 'layout', 'family', 'solutions', 'keys')),
                    'different source or incomplete release')
            if prior:
                require(header.items() <= prior[path].items(), 'changed typed release')
            if entry['source_reason'] == 'sparse_or_swizzled':
                old, cached, keys = packed.load(job)
                require(old['source'] == entry['source'] and old['table'] == header['table']
                        and old['image'] == header['image'] and cached.keys() == items.keys()
                        and all(cached[index]['abi'] == item['abi'] for index, item in items.items())
                        and sorted(keys) == sorted([list(shape), index] for shape, index, _ in choices),
                        'changed X3s release')
                packed.types(problem, 'x3s')
                for item in items.values():
                    item['recipe']['epilogue'] = dict(bias=problem['useBias'], activation=problem['activationType'],
                                                      bias_types=problem['biasDataTypeWhiteList'])
            result[path] = Table(entry, header, items, choices, problem, records, folder)
    require(result.keys() == files.keys(), 'missing release tables')
    return result


def catalog():
    tables_by_path = read(population())
    aliases = sorted(identity for table in tables_by_path.values() for identity in table.aliases())
    require(len(tables_by_path) == 145 and len(aliases) == 651 and sha(compact(aliases)) == CATALOG,
            'different release or ELF directory')
    return tables_by_path, aliases


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--build-x3', action='store_true')
    if cli.parse_args().build_x3:
        build_x3()
    by_path, identities = catalog()
    print(len(by_path), len(identities), CATALOG)

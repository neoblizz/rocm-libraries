#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.coverage x3f [--write --ledger]."""

import argparse
from unittest.mock import patch

from cover11 import census as prior, coverage as typed, report
from graph_origami.evidence import ROOT, encode, parse, require, sha
from perfwave9.panel import compact, save
from xcov11 import capacity, census, inventory, proof, releases, texts, wire


def bind_codes(proofs, tables):
    by_body = {}
    for kernels in tables:
        for kernel in kernels.values():
            body, code = (kernel['abi'][key] for key in ('body', 'code'))
            require(by_body.setdefault(body, code) == code, 'inconsistent ELF extent')
    blocked = {by_body[body] for body in proofs['keys']['body']}
    require({body for body, code in by_body.items() if code in blocked} == set(proofs['keys']['body']),
            'proof alias outside existing closure: reclose across link lengths')
    return dict(keys=sorted(blocked), unpadded=len(set(by_body.values())), mapping_sha256=sha(compact(by_body)),
                direct={case: by_body[row['body']] for case, row in proofs['proofs'].items()})


def check_supply(data):
    tables = capacity.supply(releases.source_groups('x3s'))
    expected = {case: (name, mode) for name, table in tables.items() for case, mode in table['specimens'].items()}
    require(expected == {case: (row['release'], 'GA' + str(row['ga'])) for case, row in data['proofs'].items()},
            'not the first bounded X3s specimens')
    for name, release in data['releases'].items():
        item, = release['tables'].values()
        require(all(item[key] == tables[name][key] for key in ('source', 'image', 'table', 'index', 'kernels', 'keys')),
                'changed X3s serialization')


def coverage(extension, jobs):
    for path in sorted(census.OUT.glob(extension + '?-plan.json')):
        proof.recheck(path.name.removesuffix('-plan.json'))
    with patch.multiple(typed, census=census, inventory=inventory, releases=releases, wire=wire):
        data = typed.coverage(extension, jobs)
    tables = (inventory.load(job)[1] for job in inventory.tables(sorted(data['releases'])))
    data['trimmed'] = bind_codes(data, tables)
    require(data['totals']['tested_files'] == data['totals']['files'], 'unwitnessed source file')
    if extension == 'x3s':
        check_supply(data)
    return data


def guard(data, previous, aliases):
    with patch.object(report, 'census', census):
        record = report.record(data, previous)
    extension = data['extension']
    record['id'] = 'codex-xcov11-' + extension + '-interface'
    record['regime'] = ('MI300X 304 CU; protected ST, same serialized static GA2/GA3 incumbent; '
                        + ('native FP32' if extension == 'x3f' else 'pre-swizzled TN, excluding sparse'))
    record['evidence'].update(unpadded_exclusions=len(data['trimmed']['keys']),
                              unpadded_file=str(aliases.relative_to(ROOT)), unpadded_sha256=sha(aliases.read_bytes()))
    if extension == 'x3s':
        tables = capacity.supply(releases.source_groups(extension))
        record['counts'].update(grid_serialized=dict(files=len(tables), solutions=sum(row['kernels'] for row in tables.values()),
                                                     exact_keys=sum(row['keys'] for row in tables.values())),
                                no_legal_split=sorted(name for name, row in tables.items() if not row['eligible']),
                                eligible_before_exposure=sum(row['eligible'] for row in tables.values()))
        record['evidence'].update(supply=str((census.OUT / capacity.OUTPUT).relative_to(ROOT)), supply_sha256=capacity.SUPPLY)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extension', choices=['x3f', 'x3s'])
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    extension = args.extension
    data = coverage(extension, args.jobs)
    path = census.OUT / (extension + '-exclusions.json')
    save(path, compact(data), args.write)
    aliases = census.OUT / (extension + '-texts.json')
    extents = texts.report(['x3f'] if extension == 'x3f' else ['x3f', 'x3s'])
    save(aliases, compact(extents), args.write)
    require(not extents['multiple_extents_touching_X3'], 'reconcile unpadded cross-directory aliases before drawing')
    records = ROOT / 'graph/edits'
    previous = 'codex-cover11-x2g' if extension == 'x3f' else 'codex-xcov11-x3f'
    baseline = parse((records / (previous + '-interface.json')).read_bytes())['counts']['combined_source']
    record = guard(data, baseline, aliases)
    save(records / (record['id'] + '.json'), encode(record), args.write)
    if args.ledger:
        prior.ledger(extension + '-coverage', path, 'X3 serialized tables and blind correctness, not timed coverage.',
                     counts=record['counts'], correctness=record['correctness'], exclusions=record['evidence']['exclusions'])
    print(extension, sha(path.read_bytes()), record['counts'], record['correctness'], record['evidence']['exclusions'])


if __name__ == '__main__':
    main()

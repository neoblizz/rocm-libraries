#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.capacity [--only PackBRRFull] [--write]. No draw or prices."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

from cover11 import proof
from graph_origami.evidence import parse, require, sha
from perfwave9.panel import compact, save
from xcov11 import census


OUTPUT = 'x3s-capacity.json'
SUPPLY = '6650878bebe528d0e759fea4320c8465690109ba76428bda1379ca4b1326f128'


def scan(job):
    from xcov11 import inventory, releases

    name, _, prefix = job
    header, items, choices = inventory.load(job)
    entry = releases.population()['x3s']['gfx942/GridBased/' + header['file']]
    require(entry['release'] == name and header['source'] == entry['source'] and header['kernels'] == len(items)
            == entry['solutions'] and header['keys'] == len(choices) == entry['keys'], 'source mismatch')
    blocked = defaultdict(set)
    schedules = {index: inventory.schedule(kernel, None) for index, kernel in items.items()}
    counts, eligible, seen = Counter(), Counter(), set()
    for shape, index in choices:
        reason = schedules[index]
        if not reason:
            reason, row = inventory.candidate(shape, items[index], blocked)
            require((reason == 'eligible') == (row is not None), 'ambiguous eligibility')
            if row is not None:
                eligible['GA' + str(row['ga'])] += 1
                seen.add(row['code'])
        counts[reason] += 1
    require(sum(counts.values()) == len(choices) and counts['eligible'] == sum(eligible.values()), 'incomplete scan')
    with patch.object(proof, 'inventory', inventory):
        specimens = {row['id']: 'GA' + str(row['ga']) for row, _ in proof.specimen(choices, items, blocked)}
    return name, dict(**header, index=sha((inventory.CACHE / name / (prefix + '.mpk')).read_bytes()),
                      schedule_keys=sum(not schedules[index] for _, index in choices), eligible=counts['eligible'],
                      eligible_codes=len(seen), eligible_by_ga=eligible, by_first_reason=counts, specimens=specimens)


def check(report, names):
    require(report['schema'] == 'xcov11/supply/1' and report['source'] == sha((census.OUT / 'source.json').read_bytes())
            and names == report['tables'].keys(), 'incomplete supply ledger')
    for name, table in report['tables'].items():
        require(table['eligible'] == table['by_first_reason'].get('eligible', 0) == sum(table['eligible_by_ga'].values())
                and sum(table['by_first_reason'].values()) == table['keys'] and table['eligible'] <= table['schedule_keys']
                <= table['keys'] and bool(table['eligible_codes']) == bool(table['eligible'])
                and set(table['specimens'].values()) <= table['eligible_by_ga'].keys(), 'supply drift: ' + name)
    return {name: 'no_bounded_specimen' if table['eligible'] else 'no_legal_split'
            for name, table in report['tables'].items() if not table['specimens']}


def supply(groups):
    raw = (census.OUT / OUTPUT).read_bytes()
    require(sha(raw) == SUPPLY, 'changed packed supply ledger')
    report = parse(raw)
    empty = check(report, set(groups))
    require(len(groups) == 14 and len(empty) == 6 and set(empty.values()) == {'no_legal_split'},
            'cannot drop an eligible or unwitnessed table')
    for name, table in report['tables'].items():
        source, = groups[name].values()
        require(source['source'] == table['source'] and source['path'] == 'gfx942/GridBased/' + table['file']
                and source['keys'] == table['keys'] and source['solutions'] == table['kernels']
                and sorted(table['specimens'].values()) == sorted(table['eligible_by_ga']), 'unbound supply: ' + name)
    return report['tables']


def main():
    from xcov11 import inventory, releases

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    names = {entry['release'] for entry in releases.population()['x3s'].values() if entry['release']}
    require(not args.only or (not args.write and set(args.only) <= names), 'cannot publish partial census')
    tables = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for name, result in pool.map(scan, inventory.tables(args.only or sorted(names))):
            require(name not in tables, 'multiple X3s tables in one release')
            tables[name] = result
            print(name, result['schedule_keys'], result['eligible_by_ga'], result['by_first_reason'],
                  'proofs', result['specimens'], flush=True)
    if not args.only:
        report = dict(schema='xcov11/supply/1', source=sha((census.OUT / 'source.json').read_bytes()), tables=tables,
                      units='GridBased exact keys after schedule and shape guards; before exposure. Not a held-out panel.')
        empty = check(report, names)
        path = census.OUT / OUTPUT
        save(path, compact(report), args.write)
        print(sha(path.read_bytes()), 'untested:', empty)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.fresh mixed [--write --ledger]."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

from cover11 import admit
from ga3_10.roster import blob
from graph_origami.evidence import git, parse, require, sha
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token
from tcov11 import census, closure, serial, tables


def sources(peer, folder):
    paths = git('ls-tree', '--name-only', '-r', peer, '--', 'polymorphic-tensile/graph/' + folder)
    return {Path(path).name for path in paths.splitlines()}


def declared(cut):
    evaluator, extension = cut['eval11'], cut['xcov11']
    registered = sources(evaluator, 'eval11')
    seen = {name.split('-')[0].upper() for name in registered if re.fullmatch(r'l[0-9]+-plan.json', name)}
    require(seen >= admit.EXTENSIONS.keys(), 'incomplete evaluator cut')
    extra = {group: blob('graph/eval11/' + group.lower() + '-plan.json', evaluator)
             for group in sorted(seen - admit.EXTENSIONS.keys())}
    inputs = sources(extension, 'xcov11')
    ledgers = closure.reports({name.split('-')[0]: extension for name in sorted(inputs)
                               if re.fullmatch(r'x3[fs]-exclusions.json', name)})
    proofs = {name.split('-')[0]: blob('graph/xcov11/' + name, extension) for name in sorted(inputs)
              if name.endswith('-plan.json') and name.split('-')[0][:-1] not in ledgers}
    if 'tcov11' in cut:
        revision = cut['tcov11']
        names = sources(revision, 'codex-tcov11')
        for item in sorted(names):
            if re.fullmatch(r'x4[emvp]-exclusions.json', item):
                ledgers[item.split('-')[0]] = parse(blob('graph/codex-tcov11/' + item, revision))
        for item in sorted(names):
            if re.fullmatch(r'x4[a-z]{2}-plan.json', item) and item[:3] not in ledgers:
                proofs[item[:4]] = blob('graph/codex-tcov11/' + item, revision)
    return ledgers, extra, proofs


def extra_plans(blocked, codes, extra):
    for name, raw in extra.items():
        frame = parse(raw)
        require(frame['cohort'] == name and frame['rows'], 'invalid public exposure')
        for row in frame['rows']:
            abi = frame['kernels'][row['uid']]['abi']
            require(abi['body'] == row['body'] and abi['code'] == row['code'] ==
                    codes.setdefault(row['body'], row['code']), 'unbound exposure identity')
            for field in (*IDENTITY, 'macro'):
                blocked[field].add(token(row, field))


def augment(directory, blocked, codes, pool):
    for _, items, _ in directory:
        for item in items.values():
            abi = item['abi']
            require(codes.setdefault(abi['body'], abi['code']) == abi['code'], 'conflicting trimmed identity')
        pool.extend(admit.identities(items))
    return closure.close(pool, codes, blocked)


def census_rows(directory, blocked):
    result, totals, modes = {}, Counter(), Counter()
    eligible = defaultdict(set)
    for header, items, choices in directory:
        reasons, rows = serial.scan(header, items, choices, blocked)
        reports = []
        for row in rows:
            mode = f"GA{row['ga']}/{row['natural']}->{row['parts']}"
            modes[mode] += 1
            for key in (*IDENTITY, 'code'):
                eligible[key].add(token(row, key))
            reports.append(dict(index=row['index'], uid=row['uid'], body=row['body'], problem=row['problem'],
                                packed=items[row['index']]['abi']['packed'], split=mode))
        totals.update(files=1, keys=header['keys'], solutions=len(items), fresh_files=int(bool(rows)), fresh=len(rows))
        result[header['path']] = dict(**header, reasons=reasons, fresh=len(rows), witnesses=reports)
    return dict(files=result, totals=totals, modes=modes, distinct={key: len(values) for key, values in eligible.items()})


def material(target, cut):
    ledgers, extra, pending = declared(cut)
    pool, codes = closure.universe(ledgers)
    blocked, prior = closure.closure(ledgers, extra, catalog=(pool, codes))
    del blocked['code']
    extra_plans(blocked, codes, pending)
    directory = list(serial.directory(target))
    padded, joint = augment(directory, blocked, codes, pool)
    receipt = dict(target=target, cut=cut, prior=prior, leading_dimensions=['D', 'C', 'A', 'B'],
                   pending={tag: sha(raw) for tag, raw in pending.items()}, padded=padded, joint=joint,
                   mapping_sha256=sha(compact(codes)), alias_entries=len(pool))
    return receipt, directory, blocked, pool, codes


def recount(target, cut):
    receipt, directory, blocked, _, _ = material(target, cut)
    return dict(schema='tcov11/serialized-screen/2', **receipt, **census_rows(directory, blocked),
                units='Necessary serialized schedule, shape, FP32 workspace and closure checks only. '
                      'Fresh is before endpoint wire, syntax, service, price and proof; not a draw or admission.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=tables.PREFIX)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    path = census.OUT / (args.target + '-dense.json')
    cut = {name: git('rev-parse', 'origin/pt/codex-' + name) for name in ('eval11', 'xcov11', 'tcov11')} if args.write else (
        parse(path.read_bytes())['cut'])
    result = recount(args.target, cut)
    save(path, compact(result), args.write)
    print(sha(compact(result)), result['totals'], result['modes'], result['distinct'])
    if args.ledger:
        census.ledger(args.target + '-dense', path, result['units'], cut=cut, closure=result['joint']['sha256'],
                      totals=result['totals'], modes=result['modes'], distinct=result['distinct'])


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.controls [--write --ledger]."""

import argparse
from collections import Counter, defaultdict

from graph_origami.evidence import git, parse, require, sha
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token
from tcov11 import census, closure, dense, fresh


SCREEN = census.OUT / 'x4p-screen.json'


def reserve(extension, blocked, reserved):
    counts = Counter()
    for job in dense.tables(sorted(dense.groups(extension))):
        header, items, choices = dense.load(job)
        for shape, index in choices:
            kernel = items[index]
            if dense.schedule(kernel, blocked):
                continue
            reason, row = dense.candidate(shape, kernel, blocked)
            if row is None:
                continue
            require(reason == 'eligible', 'reserved refusal')
            for field in (*IDENTITY, 'code'):
                value = token(row, field)
                require(value not in blocked[field], 'exposure in prospective supply')
                reserved[field].add(value)
            counts[header['path']] += 1
    return counts


def cells(files):
    return {(path, row['split'].split('/')[0]) for path, file in files.items() for row in file['witnesses']}


def screen(cut):
    receipt, directory, blocked, pool, codes = fresh.material('epilogue', cut)
    history = receipt['prior']
    require({'L8', 'L9', 'L11'} <= history['plans'].keys() and
            {'x3s', 'x4t', 'x4e', 'x4v', 'x4m'} <= history['proof_ledgers'].keys(), 'incomplete proof cut')
    before = fresh.census_rows(directory, blocked)
    reserved = defaultdict(set)
    reservations = {panel: reserve(extension, blocked, reserved) for panel, extension in [('L12', 'x4e'), ('L13', 'x4m')]
                    if panel not in history['plans']}
    for field in IDENTITY:
        blocked[field].update(reserved[field])
    del blocked['code']
    _, protected = closure.close(pool, codes, blocked)
    require(reserved['code'] <= blocked['code'], 'missing prospective text alias')
    after = fresh.census_rows(directory, blocked)
    require(cells(after['files']) == cells(before['files']), 'prospective reservation consumes a proof cell')
    return dict(schema='tcov11/proof-screen/1', **receipt, before=before['totals'], reservations=reservations,
                reserved=closure.signature(reserved), protected=protected, **after,
                units='Before X4p exposure. Reserve every eligible predecessor key until its draw, for proof choice only.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    cut = {name: git('rev-parse', 'origin/pt/codex-' + name) for name in ('eval11', 'xcov11', 'tcov11')} if args.write else (
        parse(SCREEN.read_bytes())['cut'])
    result = screen(cut)
    save(SCREEN, compact(result), args.write)
    print(sha(compact(result)), result['before'], result['totals'], result['modes'], len(cells(result['files'])))
    if args.ledger:
        census.ledger('x4p-screen', SCREEN, result['units'], cut=cut, closure=result['protected']['sha256'],
                      totals=result['totals'], reserved=result['reserved'])

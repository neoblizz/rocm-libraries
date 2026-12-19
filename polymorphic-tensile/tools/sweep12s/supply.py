#!/usr/bin/env python3
"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m sweep12s.supply S01 [--write]."""

import argparse
from collections import Counter

from eval12 import history, preflight, screen
from graph_origami.evidence import parse, sha, verified
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh
from sweep12s.register import closure, path


def supply(group):
    blocked, entries, _, proof = closure(group, False)
    aliases = screen.components(entries)
    covered = parse(verified(history.OUT / 'mi300x-coverage.json', 'HEAD'))['files']
    result = {}
    for extension in ('x1', 'x2g', 'x2v', 'x2i', 'x3f', 'x3s', 'x4t', 'x4p', 'x4m'):
        stage = 'd27' if history.path(extension, 'd27.json').exists() else 'census'
        report, rows = preflight.load(extension, stage)
        leads = [row for row in rows if sha(row['logic_file'].encode())[0] in '89abcdef' and fresh.fresh(row, blocked)]
        files = {row['logic_file'] for row in leads}
        components = {aliases[str(uid_number(row['uid']))] for row in leads}
        problems = {row['problem'] for row in leads}
        item = dict(stage=stage, source=sha(compact(report)), leads=len(leads), components=len(components),
                    problems=len(problems), files=len(files), uncovered=len(files - covered.keys()),
                    cells=Counter(row['noise_cell'] for row in leads))
        result[extension] = item
        print(extension, stage, len(leads), len(components), len(problems), len(files), item['uncovered'])
    return dict(after=group, history=proof, classes=result,
                scope='Fresh individual leads, not a joint matching. No live or price eligibility implied.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    save(path(args.group, 'supply.json'), compact(supply(args.group)), args.write)

#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_issue.py (S18 workstation freeze, CPU only)."""

import json
from math import ceil, isclose, log
from statistics import median

from review9_rdna import close, inspect
from review10_follow import BASE, blob, lines, require, sha
from review10_timed import ROOT


PIN = '4e9f0ca677e'
PREFIX = BASE + 'single/'


def forecast():
    windows = {entry['id']: entry for entry in lines(PIN, 'single/paths')}
    aliases, rows = inspect(PIN, ROOT.parents[1] / 'pt-build/gfx1201/release/Tensile/library/gfx1201', 10, True, windows)
    blocked = {index for group in json.loads(blob('117f0c31d76', 'graph/gfx1201-9/archive.json')).values()
               for index in group['indices']}
    close(aliases, blocked)
    items = {}
    values = []
    require(len(windows) == len(rows) == 96, 'single-start plan')
    for row, price in zip(rows, lines(PIN, 'single/predictions'), strict=True):
        key = row['id']
        branch = windows[key]
        require(row['uid'] == price['uid'] and row['uid'] not in blocked and row['starts'] == 1 and
                row['effective'] == 0 and key == price['id'] and sum(branch['vector'].values()) ==
                branch['valu_slots'] == 33 and price['window'] == branch['window'], key)
        for arm, slots in [('on', 33), ('wgm1', 0)]:
            endpoint = price['ends'][arm]
            issue = endpoint['issue']
            cycles = endpoint['cycles']
            waves = row['threads']//32
            cost = slots * ceil(waves/2) * issue['rounds']
            require(issue['simds'] == 2 and issue['waves'] == waves and issue['valu_cycles'] == 1 and
                    issue['slots'] == slots and issue['additive'] == cycles['issue']-cycles['stock'] and
                    cycles['issue'] == cycles['stock']+cost,
                    (key, arm))
        delta = price['contrasts']['wgm1/on']
        for model in ('issue', 'stock', 'traffic', 'serial_l2'):
            original, edited = (price['ends'][arm]['cycles'][model] for arm in ('on', 'wgm1'))
            require(isclose(delta['log_ratio'][model], log(edited/original), abs_tol=1e-12) and
                    delta['delta_cycles'][model] == edited-original, (model, key))
        values.append(delta['log_ratio']['issue'])
        items[key] = row, price
    repeats = sorted(items, key=lambda key: sha(('gfx1201-10/single/1217:repeat:' + items[key][0]['uid']).encode()))
    require(repeats == json.loads(blob(PIN, PREFIX + 'inventory.json'))['replicas'], 'repeat draw')
    print('issue min/median/max', min(values), median(values), max(values))
    return items, repeats


if __name__ == '__main__':
    forecast()

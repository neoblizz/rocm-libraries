#!/usr/bin/env python3
"""Usage: python3 -B pattern.py [CELL.json]. CPU-only structural check, never a dispatch decision."""

import argparse
import json
import math
from pathlib import Path
from types import SimpleNamespace

from forecast import PROJECT, RECORD, compensation, ensure
from checks import load

PATTERN = PROJECT / 'graph/patterns/col-transpose-issue-lag.json'


def propose(pattern, cell):
    regime = pattern['regime']
    if not isinstance(cell, dict) or set(cell) != set(regime['equals']).union(regime['variable']):
        return None
    for key, expected in regime['equals'].items():
        if type(cell[key]) is not type(expected) or cell[key] != expected:
            return None
    if not all(type(cell[key]) is int and 0 < cell[key] < 2**31 for key in regime['variable']):
        return None
    shape = SimpleNamespace(arch=cell['arch'], dtype=cell['dtype'], layout=cell['layout'],
                            batch=cell['batch'], gsu=cell['GSU'], rows=cell['M'], cols=cell['N'],
                            depth=cell['K'], tile=(cell['MT0'], cell['MT1'], cell['DU']),
                            mapping=cell['mapping'], shift=cell['shift'], stagger=cell['SU'],
                            iters=cell['K'] // cell['DU'])
    effective = shape.stagger
    while effective << shape.shift > shape.iters:
        effective >>= 1
    across = shape.rows // cell['MT0']
    if min(effective, shape.cols // cell['MT1']) <= across:
        return None
    issued = tuple(cell[f'loads_{side}'] * cell['threads'] * cell[f'GRVW_{side}'] for side in ('A', 'B'))
    unique = tuple(cell[side] * cell['DU'] for side in ('MT0', 'MT1'))
    if issued != (unique[0], unique[1] * 2):
        return None
    edit = compensation(shape, (1, 2), cell['PGR'], regime['capacity_B'])
    if edit is None:
        return None
    window = regime['window_groups']
    ensure(across**2 == window and edit == {'WGM': 1, 'shift': 1}, 'different treatment')
    volume = 2 * (across * sum(issued) * shape.iters + window * cell['MT0'] * cell['MT1'])

    def lag(elements, shift):
        return 2 * across * elements * ((across - 1) << shift)

    old = lag(issued[0], shape.shift)
    current = lag(issued[1], shape.shift)
    new = lag(issued[1], edit['shift'])
    equal = (window - across) / (window - 1)
    trigger = (1 + equal) / 2 * math.log((volume + current) / (volume + old))
    proposal = 0.5 * math.log((volume + new) / (volume + old))
    prices = {'E/A': trigger, 'P/A': proposal, 'P/E': proposal - trigger}
    return dict(edit=pattern['compensation']['edit'], enable=False,
                lag_bytes_per_window={'A': old, 'E': current, 'P': new},
                predicted_pct={key: round(100 * math.expm1(value), 6) for key, value in prices.items()})


def check(pattern):
    example = dict(pattern['regime']['equals'], M=1024, N=8192, K=4096)
    result = propose(pattern, example)
    frozen = load(RECORD.read_text())['predicted']['kv8192']['predicted_pct']
    ensure(result and all(frozen[key] == price for key, price in result['predicted_pct'].items()), 'forecast drift')
    ensure(propose(pattern, dict(example, N=16384)) == result, 'held-out geometry')
    for overrides in ({'N': 2048}, {'M': 2048}, {'N': 8193}, {'K': 4097}, {'N': 32768, 'K': 1280},
                      {'WGM': 1}, {'mapping': 0}, {'PGR': 1}, {'GSU': 2}, {'GSU': True}, {'loads_B': 4},
                      {'overrides': True}, {'dense': False}, {'dtype': 'bf16'}, {'unknown': 0}):
        ensure(propose(pattern, dict(example, **overrides)) is None, f'unsafe proposal: {overrides}')
    for field in example:
        ensure(propose(pattern, {key: value for key, value in example.items() if key != field}) is None,
               f'missing {field}')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cell', nargs='?', type=Path, help='regime.equals plus M,N,K as integers')
    path = parser.parse_args().cell
    pattern = load(PATTERN.read_text())
    tested = check(pattern)
    print(json.dumps(tested if not path else propose(pattern, load(path.read_text())), indent=2))

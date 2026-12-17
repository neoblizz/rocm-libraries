#!/usr/bin/env python3
"""Usage: codex_review_cap_guard4.py MAG_REV [--diagnose] — synthetic M4 intake and bit-gate controls."""

import argparse
import csv
from io import StringIO

from codex_review_cap4 import ARGS, HARNESS, PIN, ROLES, SET, SLOTS, plan
from codex_review_cap_trials4 import RESULT
from codex_review_eguard4 import MODULES, damaged
from codex_review_library import encoded
from codex_review_mag_guard import reader
from codex_review_pub4 import ancestor, published
from codex_review_queue import require


UID = '366143595390346780'


def gate_text(cell, arm, symbol):
    name = cell['name']
    library = 'merged' if arm == 'COL' else 'e1'
    uso = 0 if arm == 'OFF' else 2
    header = f'# cell={name} arm={arm} lib={library} uso={uso} si={PIN}\n'
    pair = f'NONFINITE {PIN} 0\nALGO {PIN} 1 of 512 first_diff=-1 hash=0123456789abcdef name={symbol}\n'
    last = (f'SUMMARY mode=col dtype=f16/f16/f16 layout=TN uso={uso} fill=wide M={cell["N_out"]} K={cell["K"]} '
            'N=512 ran=1 uniform=1 nonuniform=0 refused=0 alpha=0.0009765625\n')
    return header + 3 * pair + last


def gate_changes(text):
    lines = text.splitlines(keepends=True)
    yield 'one-pair', ''.join(lines[:3] + lines[-1:])
    yield 'extra-pair', ''.join(lines[:3] + lines[1:])
    yield 'missing-NONFINITE', ''.join(lines[:1] + lines[2:])
    yield 'missing-ALGO', ''.join(lines[:2] + lines[3:])
    for label, old, new in [('header-index', 'si=10555', 'si=105551'), ('header-uso', 'uso=2', 'uso=0'),
                            ('path', 'lib=e1', 'lib=merged'), ('axis', 'of 512', 'of 256'),
                            ('shape', 'M=14336', 'M=8'), ('dtype', 'dtype=f16', 'dtype=f32'),
                            ('layout', 'layout=TN', 'layout=NN'), ('fill', 'fill=wide', 'fill=narrow'),
                            ('alpha', 'alpha=0.0009765625', 'alpha=1'), ('mode', 'mode=col', 'mode=row'),
                            ('wrong-algo', 'ALGO 10555', 'ALGO 10554'), ('symbol', 'name=C', 'name=X'),
                            ('hash', 'hash=01', 'hash=11'), ('first-diff', 'first_diff=-1', 'first_diff=1'),
                            ('nonfinite', 'NONFINITE 10555 0', 'NONFINITE 10555 1'),
                            ('ran', 'ran=1 uniform=1', 'ran=3 uniform=3'), ('refusal', 'refused=0', 'refused=1')]:
        yield label, text.replace(old, new, 1)


def ledger(cells, kernels, uid):
    times, actions = [], []
    for cell in cells:
        name = cell['name']
        for rep in range(1, 5):
            for pos, (slot, arm) in enumerate(zip(SLOTS, ROLES, strict=True)):
                key = dict(cell=name, solution_index=PIN, rep=rep, slot_pos=pos, slot=slot, arm=arm)
                times.append(dict(cell=name) | {field: value for field, value in cell.items() if field != 'name'} |
                             key | dict(mean_us=100, min_us=99, cv=.01, status='converged'))
                actions.append(key | dict(uid=uid, kernel=kernels[name]))
    return times, actions


def timing_changes(times, kernels):
    for key, value in [('mean_us', '-1'), ('min_us', '150'), ('cv', 'nan'), ('status', 'failed'),
                       ('arm', 'COL'), ('N_out', 2048), ('solution_index', 10554)]:
        yield key, [times[0] | {key: value}, *times[1:]], kernels
    for key, value in [('uid', ''), ('uid', '1'), ('kernel', 'other'), ('solution_index', 1)]:
        yield 'kernel-' + key + ('-missing' if not value else ''), times, [kernels[0] | {key: value}, *kernels[1:]]
    for count in (32, 96):
        wrong = '1' if kernels[0]['uid'] == UID else encoded(int(UID) + 1)
        yield f'UID-{count}', times, [row | dict(uid=wrong) for row in kernels[:count]] + kernels[count:]
    yield 'extra-slot', times + [times[0]], kernels + [kernels[0]]
    yield 'extra-alias', times + [times[0] | dict(slot_pos='00')], kernels + [kernels[0] | dict(slot_pos='00')]
    yield 'missing-kernel', times, kernels[1:]
    yield 'partial-repeat', times[1:], kernels[1:]
    yield 'absent-repeat', times[8:], kernels[8:]


def serialized(rows, columns):
    text = StringIO()
    writer = csv.DictWriter(text, columns, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode()


def check(target, diagnose):
    plan(target)
    with reader(target, (*MODULES, 'graph_mag2_cap'), (SET, ARGS, HARNESS)) as (parser, root):
        cells, kernels = parser.load_set(), parser.load_args()
        gates = root / 'gate'
        gates.mkdir()
        for entry in cells:
            for arm in ('OFF', 'COL', 'E1'):
                name = entry['name']
                (gates / f'gate_col_{name}_{arm}.txt').write_text(gate_text(entry, arm, kernels[name]))
        path = gates / f'gate_col_{cells[0]["name"]}_E1.txt'
        times, actions = ledger(cells, kernels, encoded(int(UID)) if ancestor(RESULT, target.rev) else UID)

        def admitted():
            try:
                rows = parser.parse_gate(gates, cells, kernels)
                return len(rows) == 9 and all(int(row['passes']) for row in rows)
            except parser.Refused:
                return False

        def slots(rows, legs):
            left, right = root / 'time.csv', root / 'keys.csv'
            left.write_bytes(serialized(rows, parser.AB_COLS))
            right.write_bytes(serialized(legs, parser.KER_COLS))
            try:
                parsed = parser.parse_ab(left, right, cells, kernels)
                result = parser.reduce_cells(*parsed, cells)
                if len(result) != 3 or not all(int(row['scored']) for row in result):
                    return 0
                return min(int(row['reps_complete']) for row in result)
            except parser.Refused:
                return 0

        require(slots(times, actions) == 4 and admitted(), 'bad positive controls')
        results = []
        gate = list(gate_changes(path.read_text()))
        for label, variant in gate:
            with damaged(root, {path.relative_to(root): variant.encode()}):
                if admitted():
                    results.append(label)
        print('gates all pass despite damage', len(results), '/', len(gate), results)
        changes = list(timing_changes(times, actions))
        active = {label: slots(rows, legs) for label, rows, legs in changes}
        accepted = [label for label, count in active.items() if count == 4]
        dropped = [label for label, count in active.items() if count == 3]
        print('timing accepted as four complete', len(accepted), '/', len(changes), accepted, 'three retained', dropped)
        require(slots(times, actions) == 4 and admitted(), 'control drift')
        require(diagnose or not (results or accepted or dropped), 'cap admission faults')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('--diagnose', action='store_true')
    options = parser.parse_args()
    check(published('graph-mag-2', options.graph), options.diagnose)

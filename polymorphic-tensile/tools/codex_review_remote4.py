#!/usr/bin/env python3
"""Usage: codex_review_remote4.py MECH_REV [--guard] [--diagnose] — CPU faults on copied records only."""

import argparse
import ast
from copy import deepcopy
from hashlib import sha256
import json
import re
import sys

from codex_review_mag_guard import reader
from codex_review_pub4 import published
from codex_review_queue import require


DIRECTORY = 'graph/codex-mech/'
FILES = ('bench/remote/fe2_run.py', 'tools/codex_mech_trace.cpp')
GATE = 'sk-gate.jsonl'
TIMED = 'sk-measure.jsonl'


def pins(snapshot):
    result = {}
    for module, field in [('id', 'GATES'), ('pins', 'TIMES')]:
        source = snapshot.text(f'tools/codex_mech_{module}.py')
        node, = [item.value for item in ast.parse(source).body if isinstance(item, ast.Assign)
                 and isinstance(item.targets[0], ast.Name) and item.targets[0].id == field]
        mapping = ast.literal_eval(node)
        require(len(mapping) == 2 and not result.keys() & mapping.keys(), 'ambiguous lock')
        result.update(mapping)
    require(set(result) == {TIMED, GATE, 'measure.txt', 'gate.txt'}, 'incorrect input set')
    return result


def packed(lines):
    return b''.join((json.dumps(line, separators=(',', ':'), sort_keys=True) + '\n').encode('ascii')
                    for line in lines)


def replace_field(row, field, change, extra=False):
    lines = row['stdout'].splitlines()
    index, = [number for number, line in enumerate(lines) if line.startswith('[0]:')]
    names = lines[index][4:].split(',')
    cells = lines[index + 1].split(',')
    require(len(names) == len(cells), 'invalid fixture')
    if extra:
        names.append(field)
        cells.append(change)
    else:
        cells[names.index(field)] = change
    lines[index] = '[0]:' + ','.join(names)
    lines[index + 1] = ','.join(cells)
    row['stdout'] = '\n'.join(lines) + '\n'


def faults(gate, timing):
    for label, path, replacement in [
            ('context-cu', [0, 'context', 'cu'], 304.0), ('wrong-device', [0, 'context', 'gpu'], 'gfx950'),
            ('clock', [-1, 'clocks', 0], 0), ('complete', [-1, 'complete'], 1),
            ('binary', [0, 'binary'], 'd' * 64), ('gate-digest', [0, 'gate'], 'c' * 64),
            ('slot', [1, 'slot', 2], False), ('exit', [1, 'rc'], False), ('calls', [1, 'trace', 'calls'], 543),
            ('symbol', [1, 'trace', 'symbol'], 'other'), ('device-version', [1, 'trace', 'runtime'], 70226015.0),
            ('packet-size', [2, 'trace', 'packet', 0], 204), ('word', [1, 'trace', 'packet', 3], 0),
            ('wg-count', [6, 'trace', 'packet', 1], 152), ('k', [2, 'trace', 'packet', 8], 4344),
            ('steps', [2, 'trace', 'packet', 9], 128), ('share', [6, 'trace', 'packet', 10], 272),
            ('packed', [6, 'trace', 'packet', 12], 304), ('pointer', [2, 'trace', 'packet', 13], True),
            ('path', [1, 'command', -1], '0')]:
        damaged = deepcopy(timing)
        parent = damaged
        for field in path[:-1]:
            parent = parent[field]
        parent[path[-1]] = replacement
        yield label, gate, packed(damaged)
    for label, pattern, replacement in [
            ('missing-uid', r'^.*--Solution UID:.*\n', ''), ('uid', r'0uR2vufj0wCw', '0ubQaPmjDYJQ'),
            ('missing-index', r'^.*--Solution index:.*\n', ''), ('index', r'index: 32', 'index: 33'),
            ('solution', r'--Solution name:  Cijk', '--Solution name:  Bijk'),
            ('arch', r'gfx942:', 'gfx950:'), ('support', r'Is supported 1', 'Is supported 0'),
            ('rotate', r'Needed block count: 4', 'Needed block count: 1')]:
        damaged = deepcopy(timing)
        text, count = re.subn(pattern, replacement, damaged[1]['stdout'], flags=re.M)
        require(count == 1, label)
        damaged[1]['stdout'] = text
        yield label, gate, packed(damaged)
    for field, change in [('norm_error', 'nan'), ('atol', '1'), ('rtol', '-1'), ('CPU-us', '0')]:
        invalid = [json.loads(line) for line in gate.splitlines()]
        replace_field(invalid[1], field, change)
        yield field, packed(invalid), None
    for label, search, replacement in [('mode', 'reduction = tree', 'reduction = parallel(DP)'),
                                        ('workspace', '1245184 (1.19 MiB)', '0 (0 B)'),
                                        ('dp-only', 'dpOnly      = no', 'dpOnly      = yes')]:
        invalid = [json.loads(line) for line in gate.splitlines()]
        invalid[4]['stderr'] = invalid[4]['stderr'].replace(search, replacement)
        yield label, packed(invalid), None
    for field, change in [('us', 'nan'), ('us', '-1'), ('us', '0.125805'), ('hipblaslt-Gflops', '0'),
                          ('rotating_buffer', '0'), ('use_gpu_timer', '1'), ('stride_b', '4352'),
                          ('scaleA', '1'), ('bias_vector', '1'), ('amaxD', '1')]:
        damaged = deepcopy(timing)
        replace_field(damaged[1], field, change)
        yield field + ':' + change, gate, packed(damaged)
    for field in ['us', 'norm_error']:
        damaged = deepcopy(timing)
        replace_field(damaged[1], field, 'nan', extra=True)
        yield 'extra-' + field, gate, packed(damaged)
    yield 'missing', gate, packed(timing[:-2] + timing[-1:])
    yield 'duplicated', gate, packed(timing[:2] + timing[1:])
    yield 'duplicate-key', gate, packed(timing).replace(b'"rc":0,', b'"rc":1,"rc":0,', 1)
    yield 'unterminated', gate, packed(timing)[:-1]


def audit(target, diagnose, guard):
    gate, raw = (target.text(DIRECTORY + name).encode('ascii') for name in (GATE, TIMED))
    lock = pins(target)
    require(sha256(gate).hexdigest() == lock[GATE] and sha256(raw).hexdigest() == lock[TIMED], 'stale data')
    timing = [json.loads(line) for line in raw.splitlines()]
    require(packed(timing) == raw and len(timing) == 58, 'source encoding')
    accepted = []
    total = 0
    require('fe2_run' not in sys.modules, 'use isolated parser')
    modules = ('codex_mech_remote',)
    if guard:
        modules += ('codex_mech', 'codex_mech_graph', 'codex_mech_guard')
    try:
        with reader(target, modules, FILES) as (remote, root):
            good = remote.read(raw, gate)
            require(all(len(good[cell]) == 7 for cell in ('W', 'S')), 'positive control')
            for label, trial_gate, trial in faults(gate, timing):
                total += 1
                changed = (sha256(trial_gate).hexdigest() != lock[GATE] if trial is None
                           else sha256(trial).hexdigest() != lock[TIMED])
                require(changed, 'identical mutation: ' + label)
                try:
                    if trial is None:
                        remote.read(trial_gate)
                    else:
                        remote.read(trial, trial_gate)
                except ValueError:
                    continue
                accepted.append(label)
    finally:
        sys.modules.pop('fe2_run', None)
    print(target.rev[:11], 'reader accepted', len(accepted), 'of', total, accepted, 'hash matches: 0')
    require(diagnose or not accepted, 'acquisition parser admits contradictions; publication pins protect replay')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', help='trusted remote-reader revision; no probe execution')
    parser.add_argument('--guard', action='store_true', help='test the supplemental guard before scoring')
    parser.add_argument('--diagnose', action='store_true', help='print historical admissions instead of failing')
    args = parser.parse_args()
    audit(published('codex-mech', args.revision), args.diagnose, args.guard)

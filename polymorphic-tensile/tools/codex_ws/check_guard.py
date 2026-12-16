#!/usr/bin/env python3
"""Usage: check_guard.py TRUSTED_DATA_DIR RUN_DIR (negative controls; never changes the run)."""

import argparse
import copy
import json
import re
import tempfile
from pathlib import Path

from evidence import Contract, decode, protocol, require, run_id, sha


def reject(label, check, *args):
    try:
        check(*args)
    except ValueError:
        return
    raise RuntimeError('false accept: ' + label)


def change_column(text, key, value):
    lines = text.splitlines()
    header, = [pos for pos, line in enumerate(lines) if line.startswith('[0]:')]
    values = lines[header + 1].split(',')
    values[lines[header][4:].split(',').index(key)] = value
    lines[header + 1] = ','.join(values)
    return '\n'.join(lines) + '\n'


def attacks(contract, run):
    contract.replay(run)
    lines = (run / 'samples.jsonl').read_text().splitlines()
    slots = list(protocol())
    records = {slot: decode(line) for slot, line in zip(slots, lines, strict=True)}
    steal = ('3', 'S', 'witness', -1, -1)
    static = ('8', 'A', 'verify', -1, -1)
    split = ('12', 'S', 'verify', -1, -1)
    timed = ('3', 'S', 'time', 0, 2)
    trials = 0

    def mutate(slot, field, change, label):
        nonlocal trials
        record = copy.deepcopy(records[slot])
        original = record[field]
        record[field] = change(copy.deepcopy(original))
        require(record[field] != original, f'{label} did not mutate')
        reject(label, contract.check, slot, record)
        trials += 1

    for slot in (static, split, steal, timed):
        for field in ('Solution UID', 'Solution index', 'Solution name', 'kernel name'):
            for replacement in ('', '--' + field + ': 99\n'):
                mutate(slot, 'stdout', lambda text: re.sub(r'    --' + field + r':.*\n', replacement, text), field)
        mutate(slot, 'stdout', lambda text: text + text, 'duplicate result')
        mutate(slot, 'stdout', lambda text: text.replace('hipblaslt-Gflops,', 'hipblaslt-Gflops,x,'), 'arity')
        for field, replacement in [('bias_type', '?'), ('aux_type', 'failed'), ('hipblaslt-GB/s', '1')]:
            mutate(slot, 'stdout', lambda text: change_column(text, field, replacement), field)
        for original, replacement in [('206.1 GB', '.. GB'), ('65.5 KB', '.. KB'), ('block count: ', 'block count: 0')]:
            mutate(slot, 'stdout', lambda text: text.replace(original, replacement), 'bad header ' + original)
        mutate(slot, 'rc', lambda value: value + 2, 'client failure')
        for key in ('kernel', 'launch', 'calls', 'shape', 'bytes', 'cu', 'packet', 'workspace', 'snapshots'):
            mutate(slot, 'trace', lambda trace: {name: value for name, value in trace.items() if name != key},
                   'missing ' + key)
    for slot in (steal, timed):
        mutate(slot, 'stdout', lambda text: text.replace('169 MiB', '0 MiB'), 'wrong size')
    for field, replacement in [('atol', '0.5'), ('rtol', '0.055'), ('atol', '0'), ('rtol', 'failed'),
                               ('CPU-us', '1'), ('CPU-Gflops', '1'), ('norm_error', '1e-999')]:
        mutate(steal, 'stdout', lambda text: change_column(text, field, replacement), field)
    mutate(timed, 'stdout', lambda text: text.replace('block count: 4', 'block count: 1 (Capped to max iters: 1)'),
           'validation rotation in timed record')
    mutate(split, 'stderr', lambda _: None, 'missing diagnostic text')
    for key, replacement in [('calls', 1), ('kernel', 'other'), ('launch', [0] * 6),
                             ('flags', False), ('packet', [0] * 6), ('shape', [1] * 4)]:
        mutate(timed, 'trace', lambda trace: {**trace, key: replacement}, 'wrong ' + key)
    for pattern, replacement in [('isDynamic = yes', 'isDynamic = no'), ('skTiles    = 16', 'skTiles    = 0'),
                                 ('final       = 64', 'final       = 0'), ('DynamicWorkQueue', 'StaticGrid'),
                                 ('dpOnly      = no', ''), ('262144', '0'), ('tiles      = 16', 'tiles      = 17')]:
        mutate(split, 'stderr', lambda text: text.replace(pattern, replacement, 1), 'contradictory ' + pattern)
    for bad in ('nan', '0', '-1', 'inf'):
        mutate(timed, 'stdout', lambda text: re.sub(r'[^,\n]+\n    --Solution index:',
                                                    bad + '\n    --Solution index:', text), 'invalid us ' + bad)
    for bad in ('failed', 'nan', '3'):
        mutate(split, 'stdout', lambda text: re.sub(r'[^,\n]+(?=,[^,\n]+,[^,\n]+\n    --Solution index:)',
                                                    bad, text), 'invalid norm ' + bad)
    mutate(steal, 'probe', lambda _: None, 'ordinary kernel instead of witness')
    mutate(steal, 'trace', lambda trace: {**trace, 'snapshots': trace['snapshots'][:1]}, 'missing second read')
    for offset in (0, 1, 2, 3):
        def alter(trace):
            trace['snapshots'][1][offset] += 1
            return trace
        mutate(steal, 'trace', alter, 'counter ' + str(offset))

    def cycle(trace):
        for offset in range(0, 256, 32):
            trace['snapshots'][1][offset + 1] += 1
            trace['snapshots'][1][offset + 2] -= 1
        return trace

    mutate(steal, 'trace', cycle, 'impossible closed steal cycle')
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'environment.json').write_bytes((run / 'environment.json').read_bytes())
        for trial, replacement in [('truncated', lines[:-1]), ('extra', lines + lines[-1:]),
                                   ('duplicate', lines[:-1] + lines[-2:-1]), ('misordered', lines[::-1]),
                                   ('missing validation', lines[1:]), ('declared', lines), ('completed', lines),
                                   ('repeats', lines), ('bad json', lines[:-1] + ['{']),
                                   ('duplicate key', ['{"rc":0,' + lines[0][1:]] + lines[1:])]:
            path = root / 'samples.jsonl'
            path.write_text('\n'.join(replacement) + '\n')
            manifest = decode((run / 'complete.json').read_text())
            manifest['digest'] = sha(path)
            if trial in manifest:
                manifest[trial] -= 1
            (root / 'complete.json').write_text(json.dumps(manifest))
            reject(trial, contract.replay, root, run_id(root))
            trials += 1
        for filename in ('samples.jsonl', 'complete.json'):
            (root / filename).write_bytes((run / filename).read_bytes())
        for key, value in [('observer', None), ('device', True), ('clocks', []), ('driver', {}), ('host', 'stale')]:
            env = decode((run / 'environment.json').read_text())
            env[key] = value
            (root / 'environment.json').write_text(json.dumps(env))
            reject('bad environment ' + key, contract.replay, root, run_id(root))
            trials += 1
        for key in ('host', 'observer', 'bench'):
            env = decode((run / 'environment.json').read_text())
            env[key] = 'a' * 64
            (root / 'environment.json').write_text(json.dumps(env))
            reject('untrusted ' + key, contract.replay, root)
            trials += 1
        (root / 'environment.json').write_bytes((run / 'environment.json').read_bytes())
        (root / 'samples.jsonl').write_text('\n'.join(' ' + line for line in lines) + '\n')
        manifest = decode((run / 'complete.json').read_text())
        manifest['digest'] = sha(root / 'samples.jsonl')
        (root / 'complete.json').write_text(json.dumps(manifest))
        contract.replay(root, run_id(root))
        reject('rehashed samples with untrusted run ID', contract.replay, root)
        trials += 1
    print('clean panel accepted;', trials, 'corruptions rejected')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('run', type=Path)
    arguments = parser.parse_args()
    attacks(Contract(arguments.data), arguments.run)

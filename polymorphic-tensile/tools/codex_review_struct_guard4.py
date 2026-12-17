#!/usr/bin/env python3
"""Usage: codex_review_struct_guard4.py STRUCT_REV [--all] — CPU scratch copies of raw and sealed parser controls."""

import argparse
from hashlib import sha256
import json
import subprocess
import sys

from codex_review_fill_guard4 import snapshot
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_struct_id4 import FREEZE_SHA, IDENTIFICATION, binding
from codex_review_struct_panel4 import PANEL, RELEASE_MODULES, TOPOLOGY
from codex_review_struct_prices4 import MODELS, PROPOSAL
from codex_review_struct_trials4 import ABI, BATCHES, BUILD, FROZEN, PARENT, PATCH, RAW


MODULES = (*RELEASE_MODULES, *MODELS, 'codex_struct/abi', 'codex_struct/device', 'codex_struct/freeze')
FILES = (PANEL, BUILD, ABI, FROZEN, IDENTIFICATION, PATCH, PARENT, PROPOSAL, TOPOLOGY)
DRIVE = '''
import json
import sys
import device
from panel import load

batch = sys.argv[1]
gate_path, timed_path = [device.RAW / (batch + '-' + stage + '.txt') for stage in ('gate', 'measure')]
originals = [path.read_bytes() for path in (gate_path, timed_path)]
manifest = load(device.BUILD_RECORD.read_bytes())
def direct(gate, timed):
    device.read(timed, batch, manifest, gate)
def sealed():
    device.archived(batch, 'HEAD')
def accepts(operation, *args):
    try:
        operation(*args)
    except (ValueError, OverflowError, FileNotFoundError):
        return False
    return True
direct(*originals)
sealed()
out = {}
for name, pair in json.load(sys.stdin).items():
    raw = [text.encode() for text in pair]
    if raw == originals:
        raise ValueError('inert fault: ' + name)
    for path, data in zip((gate_path, timed_path), raw):
        path.write_bytes(data)
    out[name] = [accepts(direct, *raw), accepts(sealed)]
for path, data in zip((gate_path, timed_path), originals):
    path.write_bytes(data)
direct(*originals)
sealed()
print(json.dumps(out))
'''


def swap(raw, prefix, column, value):
    lines = raw.splitlines()
    index = next(pos for pos, entry in enumerate(lines) if entry.startswith(prefix))
    fields = lines[index].split(' ')
    if value is None:
        del fields[column]
    else:
        require(value != fields[column], ('inert field', prefix, column))
        fields[column] = value
    lines[index] = ' '.join(fields)
    return '\n'.join(lines) + '\n'


def changes(gate, timed, batch):
    label = BATCHES[batch][0]
    row = next(line.split() for line in gate.splitlines() if line.startswith(f'BIND {label} 1 '))
    bind = f'BIND {label} 1 '
    for name, field, value in [('no_index', 6, None), ('wrong_index', 6, '10424'), ('no_uid', 7, None),
                               ('wrong_uid', 7, '366143595504560442'), ('symbol', 8, 'f' * 64), ('parts', 9, '7'),
                               ('shape', 3, '256'), ('native', 10, '3'), ('effective', 11, '3'),
                               ('grid', 12, '1'), ('threads', 13, '16'), ('ABI', 14, str(412 - int(row[14]))),
                               ('workspace', 15, '4'), ('path', 16, 'wrong')]:
        yield name, [swap(text, bind, field, value) for text in (gate, timed)]
    for name, prefix, field, value in [('dirty', 'IDLE ', 2, '1'), ('build', 'BUILD ', 1, 'd' * 64),
                                        ('arch', 'DEVICE ', 1, 'gfx942'), ('bad_exact', f'GATE {label} 0 exact ', 7, 'b' * 64),
                                        ('bad_axis', f'GATE {label} 1 cols ', 3, 'rows'),
                                        ('failed', f'GATE {label} 1 cols ', 6, '1'),
                                        ('no_output', f'GATE {label} 0 cols ', 5, '0'),
                                        ('prefill', f'GATE {label} 1 cols ', 7, 'a' * 64),
                                        ('wrong_count', f'END {label} ', 4, '12')]:
        yield name, [swap(text, prefix, field, value) for text in (gate, timed)]
    for name, column, value in [('wrong_block', 2, '4'), ('wrong_side', 4, '1'), ('hot', 5, '49'),
                                 ('main', 6, '10'), ('post', 7, '10'), ('NaN', 8, 'nan'),
                                 ('infinity', 8, 'inf'), ('negative', 8, '-3.000000000'), ('zero', 8, '0.000000000'),
                                 ('unsourced_precision', 8, '17.000000001')]:
        yield name, [gate, swap(timed, 'SLOT ', column, value)]
    slots = timed.splitlines(keepends=True)
    first = next(index for index, text in enumerate(slots) if text.startswith('SLOT '))
    yield 'partial', [gate, ''.join(slots[:first] + slots[first + 1:])]
    yield 'duplicate', [gate, ''.join(slots[:first] + slots[first: first + 1] + slots[first:])]
    yield 'reorder', [gate, ''.join(slots[:first] + slots[first:first + 2][::-1] + slots[first + 2:])]
    yield 'missing_gate', ['', timed]
    yield 'extra', [gate, timed + 'extra\n']
    yield 'truncated', [gate, timed[:-1]]
    yield 'reversed', [gate, swap(timed, 'RUN ', 4, gate.splitlines()[0].split()[-1])]
    yield 'unequal_commits', [gate, swap(timed, 'RUN ', 3, 'a' * 40)]
    yield 'opaque/nonexistent_commit', [swap(text, 'RUN ', 3, 'a' * 40) for text in (gate, timed)]
    yield 'opaque/early_clock', [swap(text, 'RUN ', 4, '2020-01-01T00:00:0' + str(number) + '+00:00')
                                 for number, text in enumerate((gate, timed))]
    elements = int(row[3]) * int(row[4])
    for name, value in [('all_ff', sha256(b'\xff' * (2 * elements)).hexdigest()), ('axis_digest', 'a' * 64)]:
        changed = []
        for text in (gate, timed):
            for number in range(2):
                text = swap(text, f'GATE {label} 0 cols {number} ', 7, value)
            changed.append(text)
        yield 'opaque/' + name, changed


def audit(source, batches):
    binding(source)
    paths = [RAW + batch + '-' + stage + '.txt' for batch in batches for stage in ('gate', 'measure')]
    with snapshot(source, (*FILES, *paths), MODULES) as (root, env):
        env.pop('PYTHONPATH', None)
        folder = root / 'tools/codex_struct'
        for batch in batches:
            gate, timed = [source.text(RAW + batch + '-' + stage + '.txt') for stage in ('gate', 'measure')]
            edits = dict(changes(gate, timed, batch))
            proc = subprocess.run([sys.executable, '-B', '-c', DRIVE, batch], cwd=folder, env=env,
                                  input=json.dumps(edits).encode(), capture_output=True, timeout=90)
            require(proc.returncode == 0, ('native controls', proc.stderr.splitlines()[-1:]))
            flags = json.loads(proc.stdout)
            require(flags.keys() == edits.keys(), 'incomplete mutation coverage')
            direct = [name for name, outcomes in flags.items() if outcomes[0]]
            sealed = [name for name, outcomes in flags.items() if outcomes[1]]
            print(batch, len(edits), 'faults; direct accepts', direct, 'archived accepts', sealed, flush=True)
            require(not sealed and all(name.startswith('opaque/') for name in direct), 'unexpected evidence admission')
        proc = subprocess.run([sys.executable, '-B', 'freeze.py'], cwd=folder, env=env,
                              capture_output=True, timeout=90)
        require(proc.returncode == 0 and FREEZE_SHA.encode() in proc.stdout, ('freeze drift', proc.stderr.splitlines()[-1:]))
        print('restored freeze exact')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--all', action='store_true', help='all published batches, not just ID')
    args = parser.parse_args()
    audit(published('codex-struct', args.revision), BATCHES if args.all else ('id',))

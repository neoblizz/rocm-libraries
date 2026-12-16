#!/usr/bin/env python3
"""Usage: codex_review_ws_guard.py TRUSTED_REV SAMPLES_JSONL (CPU; first four real validations or full run)."""

import argparse
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def load(root, revision):
    for name in ('data/codex_ws_plan.json', 'data/codex_ws_pins.json', 'tools/codex_ws/evidence.py'):
        source = subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{name}'])
        (root / Path(name).name).write_bytes(source)
    spec = importlib.util.spec_from_file_location('reviewed_contract', root / 'evidence.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, module.Contract(root)


def result_field(record, key, new_value):
    lines = record['stdout'].splitlines()
    header, = [pos for pos, line in enumerate(lines) if line.strip().startswith('[0]:transA,')]
    names = lines[header].strip().removeprefix('[0]:').split(',')
    values = lines[header + 1].split(',')
    index = names.index(key)
    if values[index] == new_value:
        raise ValueError('ineffective mutation')
    values[index] = new_value
    lines[header + 1] = ','.join(values)
    record['stdout'] = '\n'.join(lines) + '\n'


def make_timing(verified, module, contract):
    record = deepcopy(verified)
    slot = ('3', 'S', 'time', 0, 2)
    record.update(slot=list(slot), command=contract.command(slot), stderr='')
    record['trace']['calls'] = module.ITERS['3'] + 10
    lines = record['stdout'].splitlines()
    header, = [pos for pos, line in enumerate(lines) if line.strip().startswith('[0]:transA,')]
    for pos in (header, header + 1):
        lines[pos] = lines[pos].rsplit(',', 5)[0]
    record['stdout'] = '\n'.join(lines) + '\n'
    return record


def corrupt_text(record, pattern, replacement):
    altered, count = re.subn(pattern, replacement, record['stdout'], count=1, flags=re.M)
    if count != 1 or altered == record['stdout']:
        raise ValueError(pattern)
    record['stdout'] = altered


def mutations(control, witness, timing):
    for label, source in [('verified', control), ('timed', timing)]:
        for key, value in [('rc', 2), ('probe', 'unexpected object'), ('trace', None)]:
            yield label + '-' + key, source, {**source, key: value}
        for pattern, replacement, name in [
            (r'^[ \t]*--Solution UID:.*$', '', 'missing-uid'),
            (r'--Solution UID:   \w+', '--Solution UID:   0u1', 'wrong-uid'),
            (r'^[ \t]*--Solution index:.*$', '', 'missing-index'),
            (r'--Solution index: \d+', '--Solution index: 999', 'wrong-index'),
            (r'--kernel name:    \S+', '--kernel name:    stale', 'wrong-symbol'),
            (r'with [0-9.]+ GB memory', 'with .. GB memory', 'malformed-device'),
            (r'Needed Size: \d+ MiB', 'Needed Size: 0 MiB', 'zero-buffer-size'),
        ]:
            altered = deepcopy(source)
            corrupt_text(altered, pattern, replacement)
            yield label + '-' + name, source, altered
        for key, value in [('us', '0'), ('us', 'inf'), ('m', '49'), ('hipblaslt-Gflops', '1'),
                           ('bias_type', '?'), ('aux_type', 'failed'), ('use_gpu_timer', '0')]:
            altered = deepcopy(source)
            result_field(altered, key, value)
            yield f'{label}-{key}={value}', source, altered
        for field in ['calls', 'launch', 'packet', 'shape', 'bytes', 'flags', 'workspace']:
            altered = deepcopy(source)
            trace = altered['trace']
            if isinstance(trace[field], list):
                trace[field][-1 if field == 'packet' else 0] = 0
            elif isinstance(trace[field], bool):
                trace[field] = False
            else:
                trace[field] -= 1
            yield label + '-' + field, source, altered
        yield label + '-extra-result', source, {**source, 'stdout': source['stdout'] + source['stdout']}
    for key, value in [('norm_error', '0.25'), ('norm_error', 'nan'), ('rtol', 'failed'), ('atol', '0.5'),
                       ('rtol', '0.055'), ('CPU-us', '1')]:
        altered = deepcopy(control)
        result_field(altered, key, value)
        yield f'verified-{key}={value}', control, altered
    for label, text in [('wrong-path', control['stderr'].replace('DynamicWorkQueue', 'StaticGrid')),
                        ('extra-summary', control['stderr'] * 2), ('missing-summary', '')]:
        yield label, control, {**control, 'stderr': text}
    for action in ('stale', 'missing', 'padding', 'counter', 'less-misses', 'wrong-victim', 'boolean', 'cycle'):
        altered = deepcopy(witness)
        first, second = altered['trace']['snapshots']
        if action == 'stale':
            second[:] = first
        elif action == 'missing':
            altered['trace']['snapshots'].pop()
        elif action == 'padding':
            second[255] = 1
        elif action == 'counter':
            second[32] = 1
        elif action == 'less-misses':
            second[1] -= 65536
        elif action == 'wrong-victim':
            second[2] += 1
            second[34] -= 1
        elif action == 'boolean':
            second[0] = False
        elif action == 'cycle':
            for base in range(0, 256, 32):
                second[base + 1] = first[base + 1] + (114 << 16) + 1
                second[base + 2] = first[base + 2] + (114 << 16) + 154
        yield 'probe-' + action, witness, altered


def exercise(module, contract, path):
    records = [module.decode(line) for line in path.read_text().splitlines()]
    schedule = list(module.protocol())
    if len(records) not in {4, len(schedule)}:
        raise ValueError('expected a four-validation fixture or entire run')
    if len(records) == len(schedule):
        contract.replay(path.parent)
        timing = records[schedule.index(('3', 'S', 'time', 0, 2))]
    else:
        timing = make_timing(records[2], module, contract)
    results = [contract.check(slot, record) for slot, record in zip(schedule[:4], records[:4], strict=True)]
    contract.check(('3', 'S', 'time', 0, 2), timing)
    print('Positive controls: cell 3, four original checks,', 'real timing' if len(records) > 4 else 'synthetic timing')
    print('Witness valid steals:', results[3]['steals'])
    accepted = []
    count = 0
    for label, original, changed in mutations(records[2], records[3], timing):
        if json.dumps(original) == json.dumps(changed):
            raise ValueError('ineffective: ' + label)
        count += 1
        try:
            contract.check(tuple(original['slot']), changed)
        except ValueError:
            continue
        accepted.append(label)
    print(f'Rejected {count - len(accepted)}/{count}; false accepts:', ', '.join(accepted) or 'none')
    return int(bool(accepted))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('samples', type=Path)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        return exercise(*load(Path(folder), options.revision), options.samples)


if __name__ == '__main__':
    sys.exit(main())

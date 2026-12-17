#!/usr/bin/env python3
"""Usage: review_wave1.py SAMPLE_JSON (sample_logic.py output with per=30, seed=1217)."""

import collections
import datetime
import hashlib
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1] / 'orchestration'
AXES = ['rows', 'cols']


def require(condition, what):
    if not condition:
        raise ValueError(what)


def replay(row):
    key = row['id']
    if 'solution_index' not in row:
        require('observed' not in row and 'prediction' not in row, key)
        return 'no_incumbent'
    su, mapping = row['su'], row['sum']
    require(isinstance(su, int) and not isinstance(su, bool) and su >= 0 and mapping in (0, 1, 4), key)
    protected = AXES if su == 0 else ['cols' if mapping == 0 else 'rows']
    require(row['prediction'] == dict(axis_su_on=protected, uso1=AXES), key)
    observed = row['observed']
    require(set(observed) == {f'{mode}_{axis}' for mode in ('su_on', 'uso1') for axis in AXES}, key)
    require(set(observed.values()) <= {'pass', 'FAIL', 'skip'}, key)
    if 'skip' in observed.values():
        require(min(row['M'], row['N']) == 1, key)
        return 'invalid'
    preserved = [axis for axis in AXES if observed['su_on_' + axis] == 'pass']
    checks = dict(axis_ok=set(protected) <= set(preserved), axis_exact=protected == preserved,
                  uso1_ok=all(observed['uso1_' + axis] == 'pass' for axis in AXES))
    require(all(row[field] is result for field, result in checks.items()), key)
    return 'ok'


def main(path):
    freeze = json.loads((ROOT / 'libsample/freeze.json').read_text())
    worker = (ROOT / 'libsample/libsample_worker2.py').read_bytes()
    require(hashlib.sha256(worker).hexdigest() == freeze['worker_sha256'], 'worker digest')
    sample = [row for row in json.loads(path.read_text())['sample'] if re.fullmatch(
        r'aquavanjaram_Cijk_(?:Ailk|Alik)_(?:Bjlk|Bljk)_(?:BBS|BSS|HHS|HSS)_BH_Bias_HAS_SAV_UserArgs.yaml',
        row['file'])]
    require(hashlib.sha256(json.dumps(sample).encode()).hexdigest() == freeze['sample_sha256'], 'sample digest')
    ledger = ROOT / 'ledger/libsample_mi300x_wave1.jsonl'
    rows = sorted(map(json.loads, ledger.read_text().splitlines()), key=lambda row: row['id'])
    groups = collections.defaultdict(collections.Counter)
    for index, (source, row) in enumerate(zip(sample, rows, strict=True)):
        key = row['id']
        require(all(row[field] == source[field] for field in ('id', 'file', 'logic_index', 'layout', 'dtype',
                                                               'M', 'N', 'K', 'size_class')), key)
        require(source['mt'] == row['logic_name_mt'] and row['gpu'] == str(index % 8), key)
        status = replay(row)
        require(row['status'] == status, key)
        counts = groups[row['dtype'], row['layout'], row['size_class']]
        counts['sample'] += 1
        counts[status] += 1
        if status == 'ok':
            for field in ('axis_ok', 'axis_exact', 'uso1_ok'):
                counts[field] += row[field]
            counts['outside'] += row['su'] > 0 and row['sum'] not in (0, 1)
    fields = 'sample ok no_incumbent invalid axis_ok axis_exact uso1_ok outside'.split()
    print('dtype layout size', *fields)
    for group, counts in sorted(groups.items()):
        print(*group, *(counts[field] for field in fields))
    total = sum(groups.values(), collections.Counter())
    print('total', *(total[field] for field in fields))
    frozen = datetime.datetime.fromisoformat(freeze['frozen_at']).timestamp()
    seconds = max(row['t0'] + row['dt'] for row in rows) - min(row['t0'] for row in rows)
    print('started before freeze:', sum(row['t0'] < frozen for row in rows), 'rows/hour:', round(len(rows)*3600/seconds))
    for label, subset in [('all', rows), ('ok', [row for row in rows if row['status'] == 'ok'])]:
        print(label, 'UIDs:', len({row['uid'] for row in subset if row.get('uid')}))


if __name__ == '__main__':
    main(Path(sys.argv[1]))

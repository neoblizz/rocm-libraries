#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_waves.py aa2e37543e5 (integrity only; no performance estimates)."""

from collections import defaultdict
import csv
from datetime import datetime
import gzip
import json
from pathlib import Path
import sys

from review9_clock import blob, git, require, sha


def audit_case(folder, case, schedule, gpu, group):
    directory = folder / case
    raw = (directory / 'pmc.gz').read_bytes()
    receipt = json.loads((directory / 'receipt.json').read_bytes())
    require(receipt == dict(case=case, gpu=gpu, group=group, packet=schedule['packet'], pmc=sha(raw),
                            stdout=sha((directory / 'stdout').read_bytes())), 'receipt drift')
    kernels = defaultdict(dict)
    for row in csv.DictReader(gzip.decompress(raw).decode().splitlines()):
        if row['Counter_Name'] != 'SQ_WAVES_sum':
            continue
        index = int(row['Dispatch_Id'])
        rows = kernels[row['Kernel_Id']]
        require(index not in rows, 'duplicate waves')
        rows[index] = row
    arms = 'SSTT' * 4
    grids = [(64 * schedule['waves'][arm], 256) for arm in arms]
    candidates = []
    for rows in kernels.values():
        ordered = [rows[index] for index in sorted(rows)]
        if [(int(row['Grid_Size']), int(row['Workgroup_Size'])) for row in ordered] == grids:
            candidates.append(ordered)
    require(len(candidates) == 1, 'ambiguous or missing geometry')
    chosen, = candidates
    require(len({(row['Agent_Id'], row['Queue_Id']) for row in chosen}) == 1, 'mixed queue')
    errors = []
    for arm, row in zip(arms, chosen, strict=True):
        waves = float(row['Counter_Value'])
        require(waves.is_integer() and waves >= 0, 'invalid waves')
        expected = schedule['waves'][arm]
        if waves != expected:
            errors.append(dict(arm=arm, case=case, dispatch=int(row['Dispatch_Id']), expected=expected,
                               observed=int(waves), pmc=receipt['pmc']))
    return errors


def audit(pin):
    freeze = 'graph/edits/codex-sign12-counters.json'
    raw = blob(pin, freeze)
    plan = json.loads(raw)
    integrity = json.loads(blob(pin, 'graph/codex-sign12/integrity.json'))
    require(not blob(pin, 'graph/codex-sign12/counters.jsonl') and integrity['scores'] is None and
            integrity['forecast'] == sha(raw), 'refused results scored or unbound')
    branch = 'origin/pt/codex-sign12'
    history = git('reflog', 'show', '--date=iso-strict', '--format=%H %gD %gs', branch).decode().splitlines()
    margins = []
    for group in ('C', 'R'):
        chunks = integrity['failures'][group]['chunks']
        differences = []
        for offset, chunk in zip((0, 32, 64), chunks, strict=True):
            folder = Path.home() / 'pt-data/codex-sign12' / f'f1-SG-{group}-{offset}'
            start = json.loads((folder / 'start.json').read_bytes())
            revision, pushed = start['commit'], start['publication']['pushed']
            require(history.count(f'{revision} refs/remotes/{branch}@{{{pushed}}} update by push') == 1 and
                    start['freeze'] == sha(raw) and raw == blob(revision, freeze), 'publication drift')
            margins.append((datetime.fromisoformat(start['started']) - datetime.fromisoformat(pushed)).total_seconds())
            cases = plan['panels']['SG']['cases'][offset:offset + 32]
            errors = []
            for index, case in enumerate(cases):
                errors.extend(audit_case(folder, case, plan['predicted_delta']['rows'][case], index % 8, group))
            require(chunk['dispatches'] == len(cases) * 16 and errors == chunk['errors'], 'mismatch roster')
            differences.extend(item['observed'] - item['expected'] for item in errors)
        require(differences, 'no wave refusal')
        print(group, sum(item['dispatches'] for item in chunks), 'wave errors', differences)
    require(min(margins) >= 60, 'timing before D13')
    print('minimum raw push margin (s)', min(margins))


if __name__ == '__main__':
    audit(sys.argv[1])

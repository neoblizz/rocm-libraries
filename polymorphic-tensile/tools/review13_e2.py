#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_e2.py (CPU; read-only)."""

import json
import math
from pathlib import Path
from statistics import median, stdev

from review9_clock import blob, git, require, sha
from review13_receipts import parse


BASE = 'e08c461685e'
PRODUCT = '04ea93860a3'
LIBRARY = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/'
DATA = Path.home() / 'pt-data'
E1C = DATA / 'claude-steer-12/e1c'


def sources():
    owned = {'TuningCacheStore.cpp', 'UserDrivenTuningParser.cpp', 'include/TuningCacheStore.hpp',
             'include/UserDrivenTuningParser.hpp', 'rocblaslt_auxiliary.cpp', 'tensile_host.cpp'}
    paths = git('diff', '--name-only', BASE, PRODUCT, '--', 'projects/hipblaslt/library').decode().splitlines()
    require(set(paths) == {LIBRARY + name for name in owned}, 'unexpected library changes')
    return {name: {rev: sha(git('show', f'{rev}:{name}')) for rev in (BASE, PRODUCT)}
            for name in paths}


def pinned(path, expected):
    raw = path.read_bytes()
    require(sha(raw) == expected, 'digest mismatch: ' + path.name)
    return raw


def margin(pairs):
    arms = [[pair[arm] for pair in pairs] for arm in 'ST']
    require(len(pairs) == 5 and all(math.isfinite(us) and us > 0 for arm in arms for us in arm),
            'invalid pair series')
    baseline, edited = map(median, arms)
    dispersion = math.hypot(*(stdev(map(math.log, arm)) for arm in arms))
    gain = -math.log(edited / baseline)
    if 100 * (baseline - edited) > baseline and gain > dispersion:
        return gain - max(-math.log1p(-.01), dispersion)
    return None


def selection():
    freeze = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    roster = json.loads(pinned(E1C / 'bench.json', freeze['roster_sha256']))
    published = json.loads(blob('f449f43dc71', 'graph/claude-steer-12/e1c-result.json'))['evidence']
    lanes = [[] for _ in range(8)]
    require(len(set(roster['order'])) == len(roster['order']) == published['rows'] == 272, 'roster')
    for index, identifier in enumerate(roster['order']):
        key = f'{index:03}'
        pins = published['per_row'][key]
        case = roster['cases'][identifier]
        row = json.loads(pinned(E1C / 'run/records' / (key + '.json'), pins['record_sha256']))
        receipt = json.loads(pinned(E1C / 'run/slots' / (identifier + '.json'), pins['receipt_sha256']))
        require(not row['pending'] and not receipt['pending'] and not receipt['failure']
                and row['slots'] == receipt['slots'] and row['edit_id'] == identifier
                and row['lane'] == case['lane'] == index % 8 and row['index'] == case['index'] == index
                and row['bitwise_ok'] is None and row['decision'] != 'error', 'D37 record ' + key)
        times = []
        for slot, arm in enumerate('ST' * 5):
            raw = pinned(E1C / 'run/slots' / key / f'{slot}-{arm}.log', pins['logs_sha256'][slot])
            times.append(parse(raw, case['argv'][slot], case['solution_uid'], case['stage_digests'][arm]))
        pairs = [dict(S=base, T=edit) for base, edit in zip(times[::2], times[1::2], strict=True)]
        require(times == receipt['samples'] and pairs == row['pairs_us'], 'D37 samples ' + key)
        excess = margin(pairs)
        if excess is not None:
            lanes[index % 8].append((excess, index, row))
    selected = []
    for lane, wins in enumerate(lanes):
        wins.sort(reverse=True)
        require(len(wins) >= 2 and wins[0][0] > wins[1][0], 'no unique maximum')
        excess, index, row = wins[0]
        stages = row['stage_digests']
        require(stages['S'] != stages['T'], 'unidentifiable override')
        command = row['argv'][1]
        print(lane, len(wins), index, f'{excess:.9f}', command[command.index('--d_type') + 1],
              command[command.index('--splitk') + 1], len(stages['S']), len(stages['T']))
        selected.append(row)
    return selected


if __name__ == '__main__':
    print('library sha256 before / after')
    for path, hashes in sources().items():
        print(path.removeprefix(LIBRARY), *hashes.values())
    print('lane wins index margin output target stages-S stages-T')
    selection()

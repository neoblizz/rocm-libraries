#!/usr/bin/env python3
"""Usage: review_wave2.py COMMIT SOLUTION_DIR [--score] (offline; use raw-ledger commit for --score)."""

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

from detaxis.packet import uid_number
from review_starts import resolve
from review_wave1 import AXES, ROOT, require


def blob(commit, path):
    return subprocess.check_output(['git', 'show', f'{commit}:polymorphic-tensile/{path}'])


def verify(row, solution, rule):
    key = row['id']
    require((solution['uid'], solution['kernel']) == (row['uid'], row['kernel']), key)
    size = dict(macroTile=[solution['mt0'], solution['mt1'], 1], depthU=solution['du'],
                globalSplitU=solution['gsu'], workGroup=[solution['wg_threads']],
                globalAccumulation=solution['ga'], synchronizerSizePerWG=solution['sync_per_wg'],
                staggerUMapping=solution['mapping'], staggerU=solution['su'],
                staggerStrideShift=solution['shift'], PrefetchGlobalRead=solution['pgr'])
    structural = resolve(row, size)
    prediction = row['prediction']
    require(all(prediction[field] == value for field, value in structural.items()), key)
    risk = [axis for axis in AXES if axis not in structural['preserved']]
    require(prediction['at_risk'] == risk and prediction['uso1'] == AXES, key)
    output = row['out']
    bits = {'bf16': 7, 'f16': 10, 'f32': 23}[output]
    probability = rule['c_vis'][output] * 2**(bits-24) * math.sqrt(row['K'] / (12 * solution['k_inst']))
    probability = min(1, max(0.5 if output == 'f32' else 0, probability))
    comparisons = (structural['starts'] - 1) * row['N' if risk == ['rows'] else 'M']
    expected = probability * comparisons
    chance = -math.expm1(-expected)
    require(prediction['n_cmp'] == comparisons and prediction['expected'] == round(expected, 6)
            and prediction['p_break'] == round(chance, 6), key)
    category = ('both' if not risk else 'break' if chance >= rule['p_hi'] else
                'hold' if chance <= rule['p_lo'] else 'indeterminate')
    exact = {'both': AXES, 'break': structural['preserved'], 'hold': AXES, 'indeterminate': None}
    require(row['cls'] == category and prediction['exact'] == exact[category], key)


def score(rows, results, omitted):
    counts = Counter()
    losses, squares = [], []
    for row in rows:
        key = row['id']
        if key in omitted:
            continue
        record = results[key]
        require(all(record[field] == value for field, value in row.items() if field not in ('kernel', 'mt')), key)
        match = (uid_number(record['found_uid']) == row['uid'] and record['found_index'] == row['index'])
        require(record['identity_ok'] == match, key)
        if not match:
            require(record['status'] == 'incumbent_mismatch', key)
            counts['refused'] += 1
            continue
        require(record['status'] == 'ok', key)
        observed = record['observed']
        for mode in ('su_on', 'uso1'):
            for axis, dimension in zip(AXES, ('M', 'N')):
                value = observed[f'{mode}_{axis}']
                require(value == 'skip' if row[dimension] == 1 else value in ('pass', 'FAIL'), key)
                counts['skips'] += value == 'skip'
        passed = [axis for axis in AXES if observed['su_on_' + axis] != 'FAIL']
        prediction = row['prediction']
        counts['n'] += 1
        counts['E1'] += set(prediction['preserved']) <= set(passed)
        counts['E2'] += passed == prediction['preserved']
        counts['E4'] += all(observed['uso1_' + axis] != 'FAIL' for axis in AXES)
        if prediction['exact'] is not None:
            counts['n_det'] += 1
            counts['E3_det'] += passed == prediction['exact']
        else:
            probability = prediction['p_break']
            broken = prediction['at_risk'][0] not in passed
            losses.append(-math.log(probability if broken else 1 - probability))
            squares.append((probability - broken)**2)
    print(dict(counts), 'indeterminate', len(losses), 'loss', round(sum(losses)/len(losses), 4),
          'Brier', round(sum(squares)/len(squares), 4))


def main(commit, directory, mode=None):
    base = 'orchestration/libsample/wave2/'
    spec = json.loads(blob(commit, base + 'freeze.json'))
    sample = spec['sample']
    for path, digest in {**spec['tools'], sample['path']: sample['sha256']}.items():
        require(hashlib.sha256(blob(commit, path)).hexdigest() == digest, path)
    rows = json.loads(blob(commit, sample['path']))['sample']
    ordered = sorted(rows, key=lambda row: (row['lib'], row['id']))
    require(len(sample['shards']) == 8, 'shard count')
    for gpu in range(8):
        name = f'shard{gpu}.json'
        raw = blob(commit, base + name)
        require(hashlib.sha256(raw).hexdigest() == sample['shards'][name]
                and json.loads(raw) == ordered[gpu::8], name)
    tables = {}
    for name, digest in spec['solutions'].items():
        raw = (Path(directory) / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest, name)
        tables[name.removeprefix('solutions-').removesuffix('.json')] = json.loads(raw)
    for row in rows:
        verify(row, tables[row['lib']][str(row['index'])], spec['rule'])
    uids = {row['uid'] for row in rows}
    require(len(uids) == len(rows) == len({row['id'] for row in rows}) == sample['rows'], 'duplicate or missing rows')
    wave = (ROOT / 'ledger/libsample_mi300x_wave1.jsonl').read_text().splitlines()
    prior = {uid_number(row['uid']) for row in map(json.loads, wave) if row.get('uid')}
    split_bytes = blob('78df517cb6a', 'graph/split8/CANDIDATES-gfx942.json')
    panel = json.loads(split_bytes)
    registered = {uid_number(row['uid']) for row in panel}
    print('validated:', len(rows), Counter(row['cls'] for row in rows))
    print('wave 1 overlap:', len(uids & prior), 'split8 overlap:', len(uids & registered))
    overlapping = [row['id'] for row in rows if row['uid'] in prior | registered]
    if mode == '--score':
        amendment = json.loads(blob(commit, base + 'amendment-A1-split8-overlap.json'))
        require(amendment['ids'] == overlapping and not uids & prior and
                amendment['split8_candidates_sha256'] == hashlib.sha256(split_bytes).hexdigest(), 'amendment mismatch')
        raw = blob(commit, 'orchestration/ledger/libsample_mi300x_wave2.jsonl').splitlines()
        results = {row['id']: row for row in map(json.loads, raw)}
        require(len(raw) == len(results) == len(rows), 'result count or duplicate ID')
        score(rows, results, set())
        score(rows, results, set(overlapping))
        return 0
    print('overlapping IDs:', overlapping)
    return int(bool(uids & (prior | registered)))


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))

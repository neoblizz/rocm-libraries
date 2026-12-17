#!/usr/bin/env python3
"""Usage: codex_review_mall_trials4.py MAG_REV [--raw] — M1 score, optionally verify original trial archive."""

import argparse
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median

from codex_review_graphrows import exact
from codex_review_id4 import near, timeline
from codex_review_identity4 import LIBRARY
from codex_review_library import unique
from codex_review_mag import digest, dimensions
from codex_review_mag_id import partition, score, support
from codex_review_mag_raw import PROVENANCE, decode, deployment, reduce_pair
from codex_review_mall4 import CELLS, FREEZE, FROZEN, LOCK, binding, stage
from codex_review_phase3 import keyed
from codex_review_pub4 import git, published
from codex_review_queue import require
from codex_review_r2pins import metadata
from codex_review_score4 import Contrast, bootstrap, show
from codex_review_support4 import archive


RESULT = '43c45396436'
SCORE = 'graph/eval/graph-mag2-m1-score.json'
OUTPUTS = {SCORE: '3700398398a0c52005282917c0ae0426dab269fbef34f2152a61246edd909c41',
           CELLS: '75aafe46768eae271cf9cdae23ea67500d10333d2b13ddacd003f7f79c8ae0bd'}
FRAME = '2de234901d049b544de5336210a928fdffbd903e4b455a9379e847b67f316fce'
DATA = Path.home() / 'pt-data'


def commit_time(revision):
    return datetime.fromisoformat(git('show', '-s', '--format=%cI', revision).decode().strip())


def trials(target, plan, probes, ledger, raw, release, harness):
    files = {item.name: item.read_bytes() for item in raw.iterdir() if item.is_file() and not item.is_symlink()}
    manifest = ''.join(f'{sha256(files[name]).hexdigest()}  {name}\n' for name in sorted(files))
    require(len(files) == 154 and sha256(manifest.encode()).hexdigest() == FRAME, 'M1 archive drift')
    library = deployment(release, harness, PROVENANCE)
    binding(target, plan, probes, library)
    records = metadata(library, {int(row['pin']) for row in probes.values()})
    stamps = [[], []]
    probe_times = []
    for label, row in plan.items():
        key, = label
        probe = probes[label]
        record = records[int(probe['pin'])]
        mapping = record['sizeMapping']
        identity = record['solutionUid'], math.prod(mapping['workGroup']), mapping['ExpertSchedulingMode']
        exact(probe, pin=record['index'], heur_off=record['index'], heur_on=record['index'],
              gsu=1, args_only_stagger_differs=1, prov=PROVENANCE)
        static = files.pop(f'probe_{key}.txt').decode('ascii').splitlines()
        probe_times.append(datetime.fromisoformat(static[0].split(' ts=')[1]))
        require(static[2] == PROVENANCE and static[-2:] == ['DONE', 'EXIT 0'] and
                f"PIN idx={probe['pin']} ws=0 name={probe['kernel']}" in static, 'preprobe')
        processes = []
        for rep in (0, 1):
            samples = [files.pop(f'time_{key}_rep{rep}' + suffix).decode('ascii')
                       for suffix in ('.txt', '.probe.txt', '.txt.err')]
            process = decode(row, probe, identity, rep, *samples)
            processes.append(process)
            stamps[rep].append(process['stamp'])
        values = reduce_pair(*processes)
        saved = ledger[label]
        exact(saved, pin=probe['pin'], rounds0=15, rounds1=15, prov=PROVENANCE)
        require(bool(saved['why']) == (values['retained'] == 0), 'reason')
        for field, value in values.items():
            digits = 3 if field in ('host_ratio', 'off_us') else 4
            require(float(saved[field]) == round(value, digits), (key, field))
    ordered = stamps[0] + stamps[1][::-1]
    require(not files and ordered == sorted(set(ordered)) and max(probe_times) < commit_time(FREEZE) <
            ordered[0] < ordered[-1] < commit_time(RESULT), 'trial order')
    print('verified 154 files, 44 processes, 176 packets, 5280 timing blocks',
          *(stamp.isoformat() for stamp in (commit_time(FREEZE), ordered[0], ordered[-1], commit_time(RESULT))))


def crossings(plan, rows, report):
    groups = defaultdict(list)
    for (key,), design in plan.items():
        if design['shape'].startswith('tier-') and key in rows:
            groups[design['dtype'], int(design['N']), int(design['K'])].append(key)
    pairs = []
    for (dtype, width, depth), group in groups.items():
        if len(group) == 2:
            warm, cold = group
            left, right = rows[warm], rows[cold]
            require((left['tier'], right['tier']) == ('MALL', 'DRAM'), 'regime order')
            gap = right['observed'] - left['observed']
            floor = max(left['floor'], right['floor'])
            same = left['pin'] == right['pin']
            pairs.append(dict(N=width, K=depth, dtype=dtype, mall=warm, dram=cold, same_kernel_key=same,
                              mall_pct=left['observed'], dram_pct=right['observed'], gap_pct=round(gap, 4),
                              max_floor_pct=floor, claim_dram_gt_mall=gap > floor))
    near(report, pairs)
    for label, pool in [('complete', pairs), ('same index', [pair for pair in pairs if pair['same_kernel_key']])]:
        print(label, len(pool), 'over max floor', sum(pair['claim_dram_gt_mall'] for pair in pool),
              'gaps pp', [pair['gap_pct'] for pair in pool])


def audit(target, raw=None, release=None, harness=None):
    _, frozen, plan, probes = stage(target)
    timeline(target, ((RESULT, tuple(OUTPUTS)),), start=FREEZE)
    require(all(digest(target, path) == expected for path, expected in OUTPUTS.items()), 'M1 output drift')
    saved = json.loads(target.text(SCORE), object_pairs_hook=unique)
    near(saved, dict(frozen=dict(path=FROZEN, sha256=LOCK), cells=dict(path=CELLS, sha256=OUTPUTS[CELLS])))
    ledger = keyed(target.csv(CELLS).values(), 'cell_id')
    require(list(ledger) == list(plan), 'ledger roster')
    if raw:
        trials(target, plan, probes, ledger, raw, release, harness)
    rows, claims = {}, []
    for price in frozen['cells']:
        key = price['cell_id']
        row, design = ledger[key,], plan[key,]
        exact(row, **{field: design[field] for field in ('M', 'N', 'K', 'dtype', 'rho_band', 'token_band', 'k_band')},
              pin=probes[key,]['pin'], rounds0=15, rounds1=15, prov=PROVENANCE)
        if row['retained'] == '0':
            require(row['why'], 'missing rejection')
            continue
        exact(row, retained=1, why='')
        observed, floor = float(row['delta_pct']), float(row['floor_pct'])
        rows[key] = dict(problem=dimensions(row, 'MNK'), observed=observed, floor=floor, pin=row['pin'],
                         tier='MALL' if price['mall_resident'] else 'DRAM', token_band=row['token_band'],
                         prices=price['pred_pct'])
        claims.append(dict(cell_id=key, measured_pct=observed, floor_pct=floor, tier_pct=price['pred_pct']['tier'],
                           flat_pct=price['pred_pct']['flat'], mall_resident=price['mall_resident']))
    near(saved['rows'], claims)
    prior = support(archive())
    pins = {row['pin'] for row in prior.values()}
    problems = {row['problem'] for row in prior.values()}
    print('rejected CSV lines', [index for index, row in target.csv(CELLS).items() if row['retained'] == '0'],
          'prior-ID pin/problem matches', sum(row['pin'] in pins for row in rows.values()),
          sum(row['problem'] in problems for row in rows.values()), 'median floor %', median(row['floor'] for row in rows.values()))
    for arm in ('tier', 'flat'):
        prices = {key: row['prices'][arm] for key, row in rows.items()}
        def metrics(group):
            values = score(group, prices)
            for field in ('sign_acc', 'within_one_floor', 'zero_within_one_floor'):
                if values[field] is not None:
                    values[field] = float(values[field])
            return values

        actual = {'all': metrics(rows)}
        for axis in ('tier', 'token_band'):
            actual[axis] = {name: metrics(group) for name, group in partition(rows, axis).items()}
        near(saved['arms'][arm], actual)
        print(arm, 'resolved/sign accuracy', actual['all']['n_resolved'], actual['all']['sign_acc'])
    for arm, baseline in [('tier', 'zero'), ('flat', 'zero'), ('tier', 'flat')]:
        contrasts = [Contrast(key, 'x'.join(map(str, row['problem'])), row['prices'][arm], row['observed'],
                              row['prices'].get(baseline, 0.0)) for key, row in rows.items()]
        show(arm + '-' + baseline, bootstrap(contrasts))
    crossings(plan, rows, saved['pairs'])
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--raw', nargs='?', type=Path, const=DATA / 'graph-mag-2/m1raw')
    parser.add_argument('--release', type=Path, default=LIBRARY.parents[2])
    parser.add_argument('--harness', type=Path, default=DATA / 'graph-mag/uso_timing_harness')
    options = parser.parse_args()
    audit(published('graph-mag-2', options.revision), options.raw, options.release, options.harness)

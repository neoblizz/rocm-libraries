#!/usr/bin/env python3
"""Usage: codex_review_fill_trials4.py MAG_REV MECH_REV [--raw] — M2 complete-frame, floor and C1–C3 checks."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
from math import expm1, log1p
from pathlib import Path
from statistics import median

from codex_review_cross4 import read
from codex_review_fill4 import ARMS, BIND, DESIGN, EXPAND, FORMS, FREEZE, FROZEN, MECH, PIN, PROJECTION, bindings, stage
from codex_review_graphrows import exact
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_mag_raw import deployment
from codex_review_mall_trials4 import commit_time
from codex_review_phase3 import keyed
from codex_review_pub4 import PREFIX, git, published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap, spearman
from codex_review_tierraw import PROVENANCE, RELEASE, parse_probe, parse_time
from codex_review_tierscore import check_ledger, deltas, ledger


MANIFEST = 'data/graph_mag2_m2_raw_manifest.txt'
CELLS = 'data/graph_mag2_m2_cells_gfx1201.csv'
SCORE = 'graph/eval/graph-mag2-m2-score.json'
RAW = Path.home() / 'pt-data/graph-mag-2/m2raw'
RESULT = '2438c7a8eb6'
ARCHIVE = '0eb32833e30411f496800b48dcf2c4b4543abe720bf9f8ccd609ceec94619d3f'
LOCK = '1fd251c0af04e2096e7f2320c76f39c1308abd98097ba5e1d697c98b42bbe8a6'


def introduction(target, path):
    commits = git('log', '--format=%H', '--no-renames', f'{FREEZE}..{target.rev}', '--', PREFIX + path).splitlines()
    require(len(commits) == 1, ('missing or mutable', path))
    return commits[0].decode()


def frames(target, plan, probes, kept, frozen, raw, release):
    directory = deployment(release, release / 'clients/hipblaslt-bench', PROVENANCE)
    records = bindings(probes, directory)
    files = {path.name: path.read_bytes() for path in raw.iterdir() if path.name.startswith(('probe_', 'time_'))
             and path.is_file() and not path.is_symlink()}
    manifest = ''.join(f'{sha256(files[name]).hexdigest()}  {name}\n' for name in sorted(files))
    require(len(files) == 60 and manifest == target.text(MANIFEST), 'incomplete or altered raw M2 archive')
    checks = []
    for key, row in plan.items():
        probe = probes[key]
        solution = records[int(probe['pin'])]
        exact(probe, solname_sha=sha256(solution['name'].encode()).hexdigest())
        checks.append(parse_probe(files.pop(f'probe_{key}.txt').decode(), row, probe, directory, solution))
    require(checks == sorted(set(checks)) and commit_time(DESIGN) <= checks[0] < checks[7] <= commit_time(EXPAND)
            <= checks[8] < checks[-1] < commit_time(BIND), 'probe timing')
    processes, slots, stamps = {key: [] for key in kept}, [], []
    for repeat in range(4):
        for key, probe in kept.items():
            text = files.pop(f'time_{key}_rep{repeat}.txt').decode()
            stamp, calls, complete = parse_time(text, plan[key], probe, records[int(probe['pin'])], repeat)
            require(complete and len(calls) == 12, 'unfinished repeat')
            processes[key].append(calls)
            stamps.append(stamp)
            slots.extend(calls)
    require(not files and len(slots) == 528 and stamps == sorted(set(stamps)), 'timing coverage or order')
    require(datetime.fromisoformat(frozen['freeze_ts']) <= commit_time(FREEZE) < stamps[0] < stamps[-1] <=
            commit_time(introduction(target, MANIFEST)), 'acquisition chronology')
    print('probe, freeze, first/last repeat starts', checks[0].isoformat(), checks[-1].isoformat(),
          commit_time(FREEZE).isoformat(), stamps[0].isoformat(), stamps[-1].isoformat())
    print('starts before explicit peer projection', sum(stamp < commit_time(PROJECTION) for stamp in stamps),
          'slot statuses', dict(Counter(slot['status'] for slot in slots)), 'cv > .20', sum(slot['cv'] > .2 for slot in slots))
    return ledger({key: plan[key] for key in kept}, processes, 'mean_us', False)


def bind(target, raw, release):
    _, plan, probes, kept, frozen, _ = stage(target)
    timeline(target, (('c3dcf2c46d1', (MANIFEST,)), ('767e3ab34dc', (CELLS, CELLS + '.json'))), start=FREEZE)
    require(digest(target, MANIFEST) == ARCHIVE and digest(target, CELLS) == LOCK, 'M2 trials drift')
    near(read(target, CELLS + '.json'), dict(options=dict(stat='mean', s2=False, reduction='pct'),
                                            manifest=dict(path=MANIFEST, sha256=ARCHIVE), cells=dict(path=CELLS, sha256=LOCK)))
    received = keyed(target.csv(CELLS).values(), 'cell_id', 'arm')
    require(list(received) == [(key, arm) for key in kept for arm in ARMS], 'missing or reordered M2 rows')
    times = None
    if raw:
        reduced, times = frames(target, plan, probes, kept, frozen, raw, release)
        check_ledger(kept, reduced, received)
    for (key, arm), row in received.items():
        exact(row, G=ARMS[arm], reps_used='0 1 2 3', prov=PROVENANCE,
              **{field: plan[key][field] for field in ('M', 'N', 'K', 'l2_onset_g')})
        require(row['retained'] in ('0', '1') and (row['retained'] == '0') == bool(row['why']), 'rejection reason')
        require(all(float(row[f't_rep{index}']) > 0 for index in range(4)), 'missing latency')
    print('retained, median floor %, rejects', sum(row['retained'] == '1' for row in received.values()),
          median(float(row['floor_pct']) for row in received.values() if row['retained'] == '1'),
          [key for key in kept if received[key, 'uso1']['retained'] != '1'])
    return frozen, received, times


def ratio(edit, base):
    return 100 * expm1(log1p(edit / 100) - log1p(base / 100))


def summary(label, rows, method, control='zero'):
    contrasts = [Contrast(row['key'], row['problem'], row[method], row['observed'], row[control]) for row in rows]
    results = bootstrap(contrasts)
    def fmt(values):
        return ' '.join(f'{val:+.6f}' for val in values)
    print(label, method, '-', control, results['rows'], results['problems'], 'row', fmt(results['points'][0]),
          'problem', fmt(results['points'][1]), 'CI', fmt(results['intervals'][1]))
    return results


def verify(reference, received):
    source = published('graph-mag-2', RESULT)
    timeline(source, ((RESULT, (SCORE,)),), start='767e3ab34dc')
    report = read(source, SCORE)
    near(report, dict(frozen=dict(path=FROZEN, sha256=PIN), cells=dict(path=CELLS, sha256=LOCK)))
    for row, stored in zip(reference, report['rows'], strict=True):
        source_row = received[row['problem'], row['arm']]
        near(stored, dict(cell_id=row['problem'], arm=row['arm'], base_grid=row['grid'], measured_pct=row['observed'],
                          floor_pct=float(source_row['floor_pct']), **{form + '_pct': row[form] for form in FORMS}))
    splits = [row for row in reference if row['arm'] != 'uso1']
    groups = dict(all=reference, split=splits, split_underfilled=[row for row in splits if row['grid'] < 64])
    for form in FORMS:
        for label, group in groups.items():
            data = [Contrast(row['key'], row['problem'], row[form], row['observed']) for row in group]
            price, zero = map(median, zip(*(item.losses() for item in data)))
            near(report['arms'][form][label], dict(n=len(group), med_abs_log=price, zero=zero, spearman=spearman(data)))
    claims = report['claims']
    values = report['arms']
    near(claims['C1'], dict(holds=True, fill_wgp=values['fill_wgp']['split']['med_abs_log'],
                           zero=values['fill_wgp']['split']['zero'], nofill=values['nofill']['split']['med_abs_log']))
    eligible = {row['problem'] for row in splits if row['grid'] <= 8}
    require(set(claims['C2']['problems']) == eligible and claims['C2']['holds'] is True, 'C2 support')
    for key in eligible:
        arms = [received[key, name] for name in ('s2', 's4', 's8')]
        best = min(float(row['delta_pct']) for row in arms)
        floor = max(float(row['floor_pct']) for row in arms)
        near(claims['C2']['problems'][key], dict(best_split_pct=best, floor_pct=floor, holds=best < -floor))
    sep = [row for row in splits if 32 <= row['grid'] < 64]
    errors = {name: median(abs(log1p(row['observed']/100) - log1p(row[name]/100)) for row in sep)
              for name in ('fill_wgp', 'fill_cu')}
    near(claims['C3'], dict(problems=sorted({row['problem'] for row in sep}), rows=len(sep),
                            holds=errors['fill_wgp'] < errors['fill_cu'], **errors))
    print('published C1-C3 and all nine scores agree')


def panels(frozen, received, times, peer):
    ours = keyed(read(peer, MECH)['predictions'], 'cell', 'arm')
    reference, matched, direct = [], [], []
    quarter, shifts = {}, []
    for price in frozen['cells']:
        key, count = price['cell_id'], price['base_grid']
        compute = min(1, min(count, price['resident']) * min(1, price['wg_waves'] / 4) / 32)
        base = received[key, 'uso1']
        if compute <= .25:
            quarter[key] = []
        for arm, predictions in price['arms'].items():
            row = received[key, arm]
            if row['retained'] != '1':
                continue
            obs = float(row['delta_pct'])
            common = dict(key=key + '/' + arm, problem=key, arm=arm, grid=count, zero=0.)
            reference.append(common | predictions | dict(observed=obs))
            if arm == 'uso1':
                continue
            if key in quarter:
                quarter[key].append(obs < -float(row['floor_pct']))
            if base['retained'] != '1':
                continue
            relative = {name: ratio(predictions[name], price['arms']['uso1'][name]) for name in FORMS}
            measured = ratio(obs, float(base['delta_pct']))
            other = ours[key, arm]
            entry = common | relative | dict(observed=measured, peer=other['pred_pct'], off=other['off_pct'],
                                            stratum=other['regime']['stratum'])
            matched.append(entry)
            if times:
                within = median(deltas(times[key][arm], times[key]['uso1']))
                shifts.append(abs(within - measured))
                direct.append(entry | dict(observed=within))
    split = [row for row in reference if row['arm'] != 'uso1']
    separated = [row for row in split if 32 <= row['grid'] < 64]
    require(len(quarter) == 3, 'quarter support')
    print('C2 eligible/count, complete and any split beats base by its floor',
          [(key, len(values), len(values) == 3 and any(values)) for key, values in quarter.items()])
    for control in ('zero', 'nofill'):
        summary('C1', split, 'fill_wgp', control)
    summary('C3', separated, 'fill_wgp', 'fill_cu')
    for label, group in [('all', matched), ('under', [row for row in matched if row['stratum'] == 'under']),
                         ('full', [row for row in matched if row['stratum'] == 'full'])]:
        summary('matched ' + label, group, 'peer')
        summary('matched ' + label, group, 'fill_wgp')
        summary('matched ' + label, group, 'peer', 'fill_wgp')
    if times:
        print('max absolute label shift pp', max(shifts))
        for method in ('peer', 'fill_wgp'):
            summary('within repeat', direct, method)
    return reference, matched, direct


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('mech')
    parser.add_argument('--raw', nargs='?', type=Path, const=RAW)
    parser.add_argument('--release', type=Path, default=RELEASE)
    options = parser.parse_args()
    trial = bind(published('graph-mag-2', options.graph), options.raw, options.release)
    retained, _, _ = panels(*trial, published('codex-mech', options.mech))
    verify(retained, trial[1])

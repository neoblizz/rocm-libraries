#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.attribution [--private] [--write]. Exposed bodies only."""

import argparse
import math
from statistics import median

from ga3_10 import audit, events, pc
from ga3_10.contract import FROZEN, METHODS, PRICES
from ga3_10.factorial import resolve
from ga3_10.frame import DATA, OUT, PARTS
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified
from perfwave9.panel import compact


PIN = '3dbf6bfcbbdb214f02d283d01c86a60405be57d1'
RECORD = ROOT / 'graph/edits/codex-ga3-10-calibration.json'
RECEIPTS = OUT / 'receipts.json'
SECTIONS = {'wall': events.WALL, 'wave': events.WAVE, 'tail': events.TAIL}


def index(path):
    return unique((item['case'], item) for item in map(parse, path.read_bytes().splitlines()))


def private(write):
    receipts = {}
    gates = {}
    for directory in ('pilot1', 'gates1', 'events1', 'pc2'):
        jobs, copies, batches, run = audit.audit(DATA / directory)
        mode = run['start']['mode']
        require(run['start']['commit'] == PIN and run['start']['rocm'] == '7.2.0' and mode not in receipts,
                'unknown experiment or release')
        receipts[mode] = run
        for folder, batch in batches.items():
            for case, witnesses, _ in audit.transcript(folder, jobs, copies, batch):
                digest = sha(compact(witnesses))
                require(gates.setdefault(case, digest) == digest, 'different bitwise witness')
    require(set(receipts) == {'pilot', 'validate', 'events', 'profile'} and len(gates) == 528, 'incomplete pool')
    require(gates == {case: item['gates'] for case, item in index(events.STAGES).items()}, 'unbound gate')
    publish(RECEIPTS, encode(dict(runs=receipts, witnesses=sha(compact(gates)))), write)


def paired():
    receipts = parse(RECEIPTS.read_bytes())
    contract = parse(verified(FROZEN, PIN))
    verified(PRICES, PIN)
    prices, base, replicas, profiles = map(index, (PRICES, events.STAGES, events.REPEATS, pc.CELLS))
    require(base.keys() == prices.keys() == profiles.keys() and len(base) == 528
            and replicas.keys() == set(contract['replicas'])
            and receipts['witnesses'] == sha(compact({case: row['gates'] for case, row in base.items()})), 'coverage')
    for case, row in base.items():
        require(all(row[field] == prices[case][field] for field in ('body', 'uid', 'natural')), 'different packet')
        for pair in (profiles[case], *([replicas[case]] if case in replicas else [])):
            require(all(pair[field] == row[field] for field in ('uid', 'body', 'gpu', 'gates')), 'different launch')
    return base, replicas, prices, profiles


def log_ratio(change):
    return math.log1p(change / 100)


def drifts(primary, repeats):
    change = {case: abs(log_ratio(other['observed']) - log_ratio(primary[case]['observed']))
              for case, other in repeats.items()}
    require(len(change) > 1, 'need an independent drift estimate')
    overall = math.expm1(median(change.values()))
    return {case: math.expm1(median(value for key, value in change.items() if key != case))
            if case in change else overall for case in primary}


def calls(pairs, method):
    hits = gains = wins = over = strong = 0
    errors = []
    for item in pairs:
        prediction = item['predicted'][method]
        actual = item['observed']
        errors.append(abs(log_ratio(prediction) - log_ratio(actual)))
        hits += int(item['resolved'] and prediction * actual > 0)
        if prediction < 0:
            gains += 1
            win = item['resolved'] and actual < 0
            wins += int(win)
            if -prediction > 200 * item['drift']:
                over += 1
                strong += int(win)
    return dict(median_abs_log=median(errors), sign_hits=hits, gain_calls=gains, gain_hits=wins,
                precision=wins / gains if gains else None, over_two=over, over_hits=strong,
                over_precision=strong / over if over else None)


def diagnostics(primary, replicas, prices, parts):
    first = {case: row['pairs'][parts] for case, row in primary.items()}
    second = {case: row['pairs'][parts] for case, row in replicas.items()}
    between = drifts(first, second)
    pairs = [dict(observed=row['observed'], resolved=resolve(row, second.get(case), between[case]), drift=between[case],
                  predicted=prices[case]['arms'][parts]['delta_pct']) for case, row in first.items()]
    return dict(median_pct=median(row['observed'] for row in pairs), resolved=sum(row['resolved'] for row in pairs),
                median_mirror_pp=median(row['floor'] for row in first.values()),
                median_between_pp=100 * median(between.values()),
                median_sd_pp=median(row['sd_pp'] for row in first.values()),
                predictions={name: calls(pairs, name) for name in METHODS}, enable=False)


def describe(rows):
    costs = {}
    for parts in map(str, PARTS):
        arms = [item['arms'][parts] for item in rows]
        costs[parts] = {section: {name: median(arm[section][name] for arm in arms) for name in names}
                        for section, names in SECTIONS.items()}
        for key in ('original_us', 'observer_us', 'span_us', 'inflation'):
            costs[parts][key] = median(arm[key] for arm in arms)
        costs[parts]['captures'] = sum(arm['captures'] for arm in arms)
        costs[parts]['rejects'] = sum(len(arm['rejected']) for arm in arms)
        costs[parts]['waves'] = sum(arm['waves'] for arm in arms)
    growth = {}
    for section, names in SECTIONS.items():
        growth[section] = {}
        for name in names:
            changes = [item['arms']['8'][section][name] - item['arms']['4'][section][name] for item in rows]
            growth[section][name] = dict(median_us=median(changes), increases=sum(value > 0 for value in changes))
    return dict(bodies=len(rows), median_us=costs, paired_8_minus_4=growth)


def report(write):
    primary, replicas, prices, profiles = paired()
    instructions = list(profiles.values())
    stages = {}
    for name, group in (('all', list(primary.values())), ('natural_one', [row for row in primary.values() if row['natural'] == 1]),
                        ('natural_split', [row for row in primary.values() if row['natural'] > 1]),
                        ('repeat_only', list(replicas.values()))):
        stages[name] = describe(group)
    original = {parts: diagnostics(primary, replicas, prices, parts) for parts in ('2', '4', '8')}
    contract = parse(FROZEN.read_bytes())
    record = {field: contract[field] for field in ('ops', 'nodes', 'edges', 'regime', 'graph_path', 'predicted_delta',
                                                  'structural_changes', 'floor', 'prediction')}
    record.update(schema='ga3-10/calibration/1', status='exposed calibration only; no held-out selection or enablement',
                  measured_delta=original, stages=stages, profile=pc.summary(instructions),
                  profile_bodies_all_four=sum(all(item['covered_launches']) for item in instructions),
                  profile_bodies_any=sum(any(item['covered_launches']) for item in instructions),
                  conclusion='No growth in median handoff. Main completion frontier grows despite shorter wave prefixes. '
                             'Last-entry delays grow. Read/add also grows. PC counts are sparse, not elapsed time.',
                  evidence=dict(pin=PIN, hashes={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in
                                (FROZEN, PRICES, RECEIPTS, events.STAGES, events.REPEATS, pc.CELLS)}))
    publish(RECORD, encode(record), write)
    return original


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--private', action='store_true')
    args = parser.parse_args()
    if args.private:
        private(args.write)
    for parts, result in report(args.write).items():
        print(parts, result['resolved'], *(round(result[key], 4) for key in ('median_pct', 'median_between_pp')),
              *[tuple(item[key] for key in ('sign_hits', 'gain_hits', 'gain_calls')) for item in result['predictions'].values()])

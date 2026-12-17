#!/usr/bin/env python3
"""Usage: PYTHONPATH=D_PEER_TOOLS:tools python3 -B -m busyrate9.score_d REV [--directory RUN] [--write]."""

import argparse
from pathlib import Path

from busyrate9 import score_c
from busyrate9.predict import compact
from busyrate9.score import EDITS, OUT
from graph_origami.evidence import encode, git, parse, publish, require, sha, verified


PANEL = score_c.Contract('D', '597d43f940008aee9925946be7083aac4ceeb84c',
                         '76cafca3c638a0765694da91b0630cd5658994866d70917b01f267882dcb4eda',
                         '9b1c1c0c4155e71020746785839461413dbb3258e2c06a780a2adab6f7babb44',
                         bodies=186, contrasts=1800, identities=0, physical=1428, repeat_bodies=20, repeat_pairs=144)
PAIRS = OUT / 'd-pairs.jsonl'
REPEATS = OUT / 'd-replicas.jsonl'
EDIT = EDITS / 'codex-busyrate9-d-measured.json'
CONTRASTS = (*score_c.CONTRASTS, ('ext', 'zero'))


def same_model(held, release):
    base = verified(OUT / 'held-c.json', score_c.PIN)
    parent = parse(base)
    require(held['parent'] == release['predictor_commit'] == score_c.PIN
            and held['parent_sha256'] == score_c.HELD == sha(base)
            and held['price_decoder'] == parent['peer']
            and all(held[key] == parent[key] for key in ('arms', 'constants_sha256', 'ext', 'graph_paths',
                    'graph_sha256', 'methods', 'native', 'ops', 'profiles', 'rate', 'reference_ghz', 'sources',
                    'stock', 'units')), 'different model from C')
    for name, digest in held['sources'].items():
        require(sha(verified(name, score_c.PIN)) == digest, 'modified model source')
    for name, digest in held['profiles'].items():
        require(sha(verified(OUT / name, score_c.PIN)) == digest, 'modified price table')
    for name, digest in held['adapter'].items():
        require(sha(verified('tools/busyrate9/' + name, PANEL.pin)) == digest, 'modified D adapter')


def directions(rows):
    faster = {row['case'] for row in rows if row['observed'] < -row['floor']}
    slower = {row['case'] for row in rows if row['observed'] > row['floor']}
    result = dict(resolved=len(faster) + len(slower), always_slower_hits=len(slower), observed_gains=len(faster))
    for method in score_c.METHODS:
        gains = {row['case'] for row in rows if row['prices'][method] < 0}
        result[method] = dict(predicted=len(gains), wins=len(gains & faster), losses=len(gains & slower),
                              unresolved=len(gains - (faster | slower)), missed_wins=len(faster - gains))
    return result


def score(revision, directory, write):
    from busyrate9 import cohort_d, forecast_d

    held, records, repeats, grouped, receipt, jobs = score_c.observations(revision, directory, PANEL)
    same_model(held, receipt['release'])
    primary = held['primary']
    key = primary['edit'] + '.' + primary['contrast']
    rows = grouped[key]
    require(key == 'gsu_strict.edit' and len(rows) == PANEL.bodies and not receipt['strict_ag_aliases']
            and primary['inference'] == dict(seed=9327, draws=10000)
            and all(row['pair'] == 'ST' and row['ga'] == 2 and not row['novel'] for row in rows), 'D population')
    metrics = {label: score_c.metrics(items, primary['inference'] if label == key else None, CONTRASTS)
               for label, items in grouped.items()}
    strata = {}
    signs = {name: directions(grouped[name]) for name in (key, 'gsu.edit')}
    for name, size in cohort_d.CELLS.items():
        subset = [row for row in rows if (row['natural'] == 1) == (name == 'add')]
        require(len(subset) == size, 'unregistered D cell')
        strata[name] = score_c.metrics(subset, primary['inference'], CONTRASTS)
        signs[name] = directions(subset)
    paired = metrics[key]['paired']
    passed = paired['F2-F0']['ci95'][1] < 0
    pair_bytes, repeat_bytes = (b''.join(map(compact, items)) for items in (records, repeats))
    forecast = parse(verified(forecast_d.EDIT, PANEL.pin))
    output = dict(forecast, schema='busyrate9/d-measured/1', submitted=PANEL.bodies, refusals=0, passed=passed,
                  status='D confirms GA2 magnitude only' if passed else 'D fails to confirm GA2 magnitude',
                  enable=False, pooled_C_passed=False, source='graph/busyrate9/d-pairs.jsonl',
                  measured_delta='d-pairs.jsonl:observed, second versus first packet, latency percent',
                  primary_strata=strata, metrics=metrics, directions=signs, recovery=score_c.recovery(records, jobs),
                  frozen_support=score_c.support(held, verified(forecast_d.DETAILS, PANEL.pin)),
                  sensitivity=score_c.sensitivity(records, repeats), evidence=dict(**forecast['evidence'],
                  measurement=receipt, pairs_sha256=sha(pair_bytes), replica_sha256=sha(repeat_bytes)))
    publish(PAIRS, pair_bytes, write)
    publish(REPEATS, repeat_bytes, write)
    publish(EDIT, encode(output), write)
    print('strict GA2 D', passed, 'F2-F0', paired['F2-F0'], 'F1-F0', paired['F1-F0'])
    for label, stats in [(key, metrics[key]), *strata.items()]:
        print(label, stats['n'], *(round(stats['methods'][name]['median_abs_log'], 5) for name in score_c.METHODS),
              signs[label]['F2'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    score(git('rev-parse', '--verify', args.revision + '^{commit}'), args.directory, args.write)

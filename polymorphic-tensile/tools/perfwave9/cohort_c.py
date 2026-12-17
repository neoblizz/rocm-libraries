#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.cohort_c commit|release [REVISION FILE] [--write]"""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import re
import subprocess

from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.inventory import OUT
from perfwave9.panel import save
from perfwave9.protocol import C_DIGEST, plan
from perfwave9.trace import decode
from perfwave9.worker import C_DEADLINE, C_PIN, PEER, check_release, digest, filenames, validate_peer


COMMITMENT = OUT / 'c-commitment.json'
RELEASE = OUT / 'release-c.json'


def replicas(frame):
    cells = defaultdict(list)
    for row in frame['rows']:
        key = sha(('pw9-C-replicate:' + row['uid']).encode('ascii'))
        cells[row['ga'], row['natural'] > 1].append((key, row['id']))
    require(len(cells) == 4 and all(len(rows) == 128 for rows in cells.values()), 'C cell imbalance')
    selected = sorted(case for rows in cells.values() for _, case in sorted(rows)[:13])
    require(len(selected) == len(set(selected)) == 52, 'invalid C sample')
    return selected


def commitment():
    frame = plan('C')
    jobs_path, prices_path, _ = filenames('c')
    jobs = parse(jobs_path.read_bytes())
    prices = parse(prices_path.read_bytes())
    require(jobs['plan_sha256'] == prices['plan_sha256'] == C_DIGEST and jobs['price_sha256'] == digest(prices_path)
            and jobs['jobs'].keys() == prices['rows'].keys() == {row['id'] for row in frame['rows']}
            and prices['ordered_methods'] == ['stock', 'ext', 'zero'], 'wrong C jobs or forecast')
    selected = replicas(frame)
    counts, repeated = Counter(), Counter()
    for case, task in jobs['jobs'].items():
        identity, arms, pairs = decode(task['command'])
        cycles = prices['rows'][case]['cycles']
        aliases = {'X': 'S', **({'Y': 'R'} if 'R' in arms else {})}
        require(identity == case and task['tranche'] == 'C' and pairs
                and arms.keys() | aliases.keys() == cycles.keys()
                and all(cycles[alias] == cycles[arm] for alias, arm in aliases.items()), 'C price coverage')
        counts.update(pairs)
        if case in selected:
            repeated.update(pairs)
    return dict(schema='perfwave9/registration/1', lane='c', registration=C_PIN, plan_sha256=C_DIGEST,
                jobs_sha256=digest(jobs_path), price_sha256=digest(prices_path), submitted=512, new_macro=96,
                contrasts=counts, primary_pairs=sum(counts.values()), replica_pairs=sum(repeated.values()),
                replicate=selected, replica_contrasts=repeated,
                sampling='First 13 in each GA x (natural>1) cell by sha256(pw9-C-replicate:<UID>); all physical pairs; '
                         'fresh process, same GPU and jobs after all primary batches, before unlocking. No replacement.',
                admission='Untimed pass on every arm, including poison replays and launch attestation; '
                          'failed gates abstain; preserve the 512 submitted denominator. Check again before timing.',
                timing='Only after committed independent peer release for exactly C before 17:00 PST. No fallback.',
                primary='As P4: latency cost 100*(median of 8 ABBA/BAAB block ratios - 1); 4 warm and 48 hot '
                        'per slot; larger arm median absolute mirror gap relative to arm mean. First pass only.',
                metrics='Sign accuracy on resolved (ties miss), midrank rho, median absolute log error vs zero, '
                        'resolved fraction, proposed WGM repairs <= own floor and rescues of resolved losses.',
                sensitivity='Audit only. For GSU, SU/USO and WGM separately: per-UID median absolute log-ratio drift, '
                            'then median and p90 across repeated UIDs. Diagnostic floor = max(original, '
                            '(100+observed_pct)*expm1(other-UID median drift)); require concordant resolution in '
                            'both runs for changes below 3%. Never pool repeats, fit prices or change primaries.')


def observe(revision, filename):
    require(re.fullmatch('[0-9a-f]{10,40}', revision) and re.fullmatch(r'[\w-]+\.json', filename), 'forecast input')
    git('fetch', '-q', 'origin', 'pt/codex-busyrate9')
    now = datetime.now().astimezone().replace(microsecond=0)
    require(now <= C_DEADLINE, 'C missed its deadline; leave it untimed')
    tip = git('rev-parse', PEER)
    revision = git('rev-parse', '--verify', revision + '^{commit}')
    git('merge-base', '--is-ancestor', revision, tip)
    committed_at = git('log', '-1', '--no-walk', '--format=%cI', revision)
    require(datetime.fromisoformat(committed_at) <= now, 'future forecast')
    path = 'polymorphic-tensile/graph/busyrate9/' + filename
    raw = subprocess.check_output(['git', 'show', f'{revision}:{path}'], cwd=ROOT)
    receipt = dict(decision='released', first_observed=now.isoformat(), branch=PEER, observed_tip=tip,
                   revision=revision, peer_committed=committed_at, path=path, forecast_sha256=sha(raw),
                   plan_sha256=C_DIGEST, registration=C_PIN,
                   verified='Fetched origin, checked ancestry, SHA256, exact 512/512 forecast IDs with no extras.')
    validate_peer('C', receipt, raw, parse(verified(OUT / 'c-plan.json', C_PIN)))
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('commit', 'release'))
    parser.add_argument('inputs', nargs='*')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.action == 'commit':
        record = commitment()
        save(COMMITMENT, encode(record), args.write)
        print(digest(COMMITMENT), record['primary_pairs'], record['replica_pairs'])
    elif args.write:
        require(len(args.inputs) == 2 and not RELEASE.exists(), 'supply freeze revision and file basename once')
        record = observe(*args.inputs)
        save(RELEASE, encode(record), True)
        print(record)
    else:
        print(check_release('C'))

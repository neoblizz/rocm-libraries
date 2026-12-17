#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.cohort_c commit|release [REVISION FILE] [--cohort C|D] [--write]"""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import math
import re
import subprocess

from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.inventory import OUT
from perfwave9.panel import save
from perfwave9.protocol import plan
from perfwave9.trace import decode
from perfwave9.worker import COHORTS, PEER, check_release, digest, filenames, validate_peer


COMMITMENT = OUT / 'c-commitment.json'


def replicas(frame):
    group = frame['cohort']
    cells = defaultdict(list)
    for row in frame['rows']:
        key = sha((f'pw9-{group}-replicate:' + row['uid']).encode('ascii'))
        cells[row['ga'], row['natural'] > 1].append((key, row['id']))
    expected = {'C': [128] * 4, 'D': [81, 105]}
    require(sorted(map(len, cells.values())) == expected[group], 'cell imbalance')
    selected = sorted(case for rows in cells.values() for _, case in sorted(rows)[:math.ceil(len(rows) / 10)])
    require(len(selected) == len(set(selected)) == {'C': 52, 'D': 20}[group], 'invalid replica sample')
    return selected


def commitment(group='C'):
    pin, bound, deadline, submitted = COHORTS[group]
    frame = plan(group)
    jobs_path, prices_path, _ = filenames(group.lower())
    jobs = parse(jobs_path.read_bytes())
    prices = parse(prices_path.read_bytes())
    require(jobs['plan_sha256'] == prices['plan_sha256'] == bound and jobs['price_sha256'] == digest(prices_path)
            and jobs['jobs'].keys() == prices['rows'].keys() == {row['id'] for row in frame['rows']}
            and len(jobs['jobs']) == submitted and prices['ordered_methods'] == ['stock', 'ext', 'zero'], 'wrong forecast')
    selected = replicas(frame)
    counts, repeated = Counter(), Counter()
    for case, task in jobs['jobs'].items():
        identity, arms, pairs = decode(task['command'])
        cycles = prices['rows'][case]['cycles']
        aliases = {'X': 'S', **({'Y': 'R'} if 'R' in arms else {})}
        require(identity == case and task['tranche'] == group and pairs
                and arms.keys() | aliases.keys() == cycles.keys()
                and all(cycles[alias] == cycles[arm] for alias, arm in aliases.items()), 'price coverage')
        counts.update(pairs)
        if case in selected:
            repeated.update(pairs)
    size = '13' if group == 'C' else 'ceil(n/10)'
    return dict(schema='perfwave9/registration/1', lane=group.lower(), registration=pin, plan_sha256=bound,
                jobs_sha256=digest(jobs_path), price_sha256=digest(prices_path), submitted=submitted,
                new_macro=sum(row['novel_macro'] for row in frame['rows']),
                contrasts=counts, primary_pairs=sum(counts.values()), replica_pairs=sum(repeated.values()),
                replicate=selected, replica_contrasts=repeated,
                sampling=f'First {size} in each GA x (natural>1) cell by sha256(pw9-{group}-replicate:<UID>); '
                         'all physical pairs; '
                         'fresh process, same GPU and jobs after all primary batches, before unlocking. No replacement.',
                admission='Untimed pass on every arm, including poison replays and launch attestation; '
                          f'failed gates abstain; preserve the {submitted} submitted denominator. Check again before timing.',
                timing=f'Only after committed independent peer release for exactly {group} before {deadline:%H:%M} PST. '
                       'No fallback.',
                primary='As P4: latency cost 100*(median of 8 ABBA/BAAB block ratios - 1); 4 warm and 48 hot '
                        'per slot; larger arm median absolute mirror gap relative to arm mean. First pass only.',
                metrics='Sign accuracy on resolved (ties miss), midrank rho, median absolute log error vs zero, '
                        'resolved fraction, proposed WGM repairs <= own floor and rescues of resolved losses.',
                sensitivity='Audit only. For GSU, SU/USO and WGM separately: per-UID median absolute log-ratio drift, '
                            'then median and p90 across repeated UIDs. Diagnostic floor = max(original, '
                            '(100+observed_pct)*expm1(other-UID median drift)); require concordant resolution in '
                            'both runs for changes below 3%. Never pool repeats, fit prices or change primaries.')


def validate_nested(raw, group='C'):
    held = parse(raw)
    jobs_path, prices_path, _ = filenames(group.lower())
    revision = git('log', '-1', '--format=%H', '--', str(prices_path.relative_to(ROOT.parent)))
    jobs = parse(verified(jobs_path, revision))['jobs']
    prices = parse(verified(prices_path, revision))
    require(held['plan'] == COHORTS[group][0] and held['tranche'] == group
            and held['packets_sha256'] == prices['packets_sha256']
            and held['methods'] == ['stock', 'ext', 'F0', 'F1', 'F2', 'zero'] and held['rows'].keys() == jobs.keys(),
            'not the nested forecast')
    count = 0
    for case, item in held['rows'].items():
        baseline = prices['rows'][case]['delta_pct']
        require(item['comparisons'] == jobs[case]['pairs'] and item['delta_pct'].keys() == baseline.keys(),
                'peer comparison mismatch')
        for edit, terms in baseline.items():
            predictions = item['delta_pct'][edit]
            require(predictions.keys() == terms.keys(), 'incomplete forecast')
            for contrast, values in predictions.items():
                require(len(values) == 6 and all(math.isfinite(value) and value > -100 for value in values)
                        and [values[0], values[1], values[5]] == terms[contrast], 'peer baseline mismatch')
                count += 1
    return count


def check_transfer(reference, candidate):
    shared = ('methods', 'arms', 'graph_sha256', 'constants_sha256', 'profiles', 'reference_ghz',
              'graph_paths', 'rate', 'native', 'ext', 'stock')
    for field in shared:
        require(reference[field] == candidate[field], 'changed D model field: ' + field)
    primary = candidate['primary']
    require(all(primary[field] == reference['primary'][field] for field in
                ('edit', 'contrast', 'arms', 'metric', 'method', 'comparator'))
            and primary['inference'] == {'draws': 10000, 'seed': 9327}, 'different D primary')
    core = [name for name in reference['sources'] if name.startswith(('tools/graph_', 'tools/busyrate9/'))
            and not name.endswith(('/cohort.py', '/score.py'))]
    require(core and all(reference['sources'][name] == candidate['sources'].get(name) for name in core),
            'changed D predictor sources')
    return sorted(core)


def observe(revision, filename, first_fetch=None, group='C'):
    pin, bound, deadline, count = COHORTS[group]
    require(re.fullmatch('[0-9a-f]{10,40}', revision) and re.fullmatch(r'[\w-]+\.json', filename), 'forecast input')
    git('fetch', '-q', 'origin', 'pt/codex-busyrate9')
    now = datetime.now().astimezone().replace(microsecond=0)
    require(now < deadline, 'missed deadline; leave it untimed')
    tip = git('rev-parse', PEER)
    observed = now
    if first_fetch:
        timestamp, prior = first_fetch
        observed = datetime.fromisoformat(timestamp)
        require(observed <= now and re.fullmatch('[0-9a-f]{40}', prior), 'invalid origin observation')
        git('merge-base', '--is-ancestor', prior, tip)
        tip = prior
    revision = git('rev-parse', '--verify', revision + '^{commit}')
    git('merge-base', '--is-ancestor', revision, tip)
    committed_at = git('log', '-1', '--no-walk', '--format=%cI', revision)
    require(datetime.fromisoformat(committed_at) <= observed, 'future forecast')
    path = 'polymorphic-tensile/graph/busyrate9/' + filename
    raw = subprocess.check_output(['git', 'show', f'{revision}:{path}'], cwd=ROOT)
    registry = parse(git('show', f'{revision}:polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(registry[path]['sha256'] == sha(raw), 'peer ptq freeze mismatch')
    receipt = dict(decision='released', first_observed=observed.isoformat(), branch=PEER, observed_tip=tip,
                   revision=revision, peer_committed=committed_at, path=path, forecast_sha256=sha(raw),
                   plan_sha256=bound, registration=pin, verified_at=now.isoformat(),
                   verified=f'Fetched origin, checked ancestry, ptq, SHA256, exact {count}/{count} forecast IDs with no extras.',
                   nested_contrasts=validate_nested(raw, group))
    validate_peer(group, receipt, raw, parse(verified(OUT / f'{group.lower()}-plan.json', pin)))
    if group == 'D':
        reference = parse(verified(OUT / 'release-c.json', '8f992552be3'))
        git('merge-base', '--is-ancestor', reference['revision'], revision)
        previous = subprocess.check_output(['git', 'show', f"{reference['revision']}:{reference['path']}"], cwd=ROOT)
        require(sha(previous) == reference['forecast_sha256'], 'changed C baseline')
        receipt.update(predictor_commit=reference['revision'], unchanged_sources=check_transfer(parse(previous), parse(raw)))
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('commit', 'release'))
    parser.add_argument('inputs', nargs='*')
    parser.add_argument('--cohort', choices=COHORTS, default='C')
    parser.add_argument('--first-fetch', nargs=2, metavar=('TIME', 'TIP'))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    lane = args.cohort.lower()
    if args.action == 'commit':
        record = commitment(args.cohort)
        output = OUT / f'{lane}-commitment.json'
        save(output, encode(record), args.write)
        print(digest(output), record['primary_pairs'], record['replica_pairs'])
    elif args.write:
        output = OUT / f'release-{lane}.json'
        require(len(args.inputs) == 2 and not output.exists(), 'supply freeze revision and file basename once')
        record = observe(*args.inputs, first_fetch=args.first_fetch, group=args.cohort)
        save(output, encode(record), True)
        print(record)
    else:
        print(check_release(args.cohort))

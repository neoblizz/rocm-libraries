#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.freeze dp|sk|c|d|inline [--write]; then ptq freeze FILE"""

import argparse
from collections import Counter

from graph_origami.evidence import encode, parse, require, sha, verified
from perfwave9.panel import save
from perfwave9.protocol import PANELS, PANEL_DIGEST, plan
from perfwave9.stage import staged_hashes
from perfwave9.trace import decode, trace_path
from perfwave9.worker import BLIND_LANES, BOUND, INLINE_BOUND, INLINE_JOBS, INLINE_RUN, RECORDS, digest, filenames


def check_c_amendment(freeze):
    original = parse(verified(RECORDS / 'c-freeze.json', '50ee0fae9f2'))
    worker = 'tools/perfwave9/worker.py'
    original['staged'][worker] = freeze['staged'][worker]
    require(original == freeze, 'only the C worker digest may change')
    return freeze


def contract(lane, historical=False):
    jobs_path, prices_path, _ = filenames(lane)
    jobs = parse(jobs_path.read_bytes())
    gate_path = trace_path(lane, 'gate')
    gate = parse(gate_path.read_bytes())
    panel_sha = PANELS[lane.upper() if lane in BLIND_LANES else 'AB']
    if lane == 'inline':
        panel_sha = INLINE_BOUND
    require(jobs['plan_sha256'] == panel_sha and gate['start']['lane'] == lane
            and jobs['price_sha256'] == digest(prices_path) == gate['start']['prices']
            and digest(jobs_path) == gate['jobs_sha256'] and gate['start']['mode'] == 'gate'
            and gate['rows'].keys() == jobs['jobs'].keys() and not any(row['pairs'] for row in gate['rows'].values()),
            'unverified gate')
    if lane in BLIND_LANES:
        commitment_path = RECORDS / f'{lane}-commitment.json'
        commitment = parse(commitment_path.read_bytes())
        groups = {lane.upper(): [row['id'] for row in plan(lane.upper())['rows']]}
        require(digest(commitment_path) == gate['start']['commitment_sha256'] and not gate.get('windows')
                and commitment['jobs_sha256'] == digest(jobs_path) and set(groups[lane.upper()]) == jobs['jobs'].keys(),
                'different registration')
    elif lane == 'inline':
        registration = RECORDS / 'inline-plan.json'
        cases = parse(registration.read_bytes())['cases']
        require(digest(registration) == INLINE_BOUND and cases.keys() == jobs['jobs'].keys()
                and digest(jobs_path) == INLINE_RUN and jobs['original_sha256'] == INLINE_JOBS
                and digest(RECORDS / 'inline-refusal.json') == jobs['discovery_sha256'] and 'discovery' not in gate,
                'GA3 roster drift')
        groups = {'I': sorted(cases)}
    else:
        require(digest(RECORDS / 'tranches.json') == BOUND, 'tranches changed')
        groups = parse((RECORDS / 'tranches.json').read_bytes())
    eligible = {case for case, audit in gate['rows'].items() if not audit['failed']}
    admit = {group: [case for case in ids if case in eligible] for group, ids in groups.items()}
    pairs = Counter()
    for group, cases in admit.items():
        for case in cases:
            job = jobs['jobs'][case]
            identity, arms, comparisons = decode(job['command'])
            require(identity == case and job['tranche'] == group and comparisons
                    and arms.keys() == gate['rows'][case]['gates'].keys(), 'wrong release')
            pairs[group] += len(comparisons)
    require(sum(map(len, admit.values())) == len(eligible), 'unregistered case')
    if lane == 'inline':
        return dict(schema='perfwave9/freeze/1', lane=lane, plan_sha256=panel_sha, price_sha256=digest(prices_path),
                    gate_sha256=digest(gate_path), staged=staged_hashes(lane, historical), admit=admit,
                    physical_pairs=pairs, exclusions=sorted(gate['rows'].keys() - eligible),
                    workspace_refusals=jobs['workspace_refusals'], discovery_sha256=jobs['discovery_sha256'],
                    scope='Exposed GA3 only. Calibration check, not held out. No fitting or enablement.',
                    measure='Strict USO1; gate all arms. Eight ABBA/BAAB blocks, 4 warm + 48 hot; P4 ratio and mirror.',
                    views='From natural and from one per inline-plan.json. Reverse S1 in raw blocks. Never pool.',
                    methods=['stock', 'ext', 'F0', 'zero'])
    if lane in BLIND_LANES:
        replicate = sorted(eligible.intersection(commitment['replicate']))
        replica_pairs = sum(len(decode(jobs['jobs'][case]['command'])[2]) for case in replicate)
        result = dict(schema='perfwave9/freeze/1', lane=lane, plan_sha256=panel_sha,
                    price_sha256=digest(prices_path), gate_sha256=digest(gate_path), staged=staged_hashes(lane, historical),
                    commitment_sha256=digest(commitment_path), admit=admit, physical_pairs=pairs,
                    exclusions=sorted(gate['rows'].keys() - eligible), replicate=replicate, replica_pairs=replica_pairs,
                    **{field: commitment[field] for field in ('primary', 'timing', 'metrics', 'sensitivity', 'sampling')})
        return check_c_amendment(result) if lane == 'c' else result
    return dict(schema='perfwave9/freeze/1', lane=lane, plan_sha256=PANEL_DIGEST, tranches_sha256=BOUND,
                price_sha256=digest(prices_path), gate_sha256=digest(gate_path),
                staged=staged_hashes(lane, historical),
                B_rule="int(sha256('pw9-B:'+base62_uid_with_0u)[:8],16)%4 == 0",
                B_condition='peer held-out forecast on origin including exactly B, else 2026-12-17T16:00:00-08:00',
                admit=admit, physical_pairs=pairs, exclusions=sorted(gate['rows'].keys() - eligible),
                primary='same launch with edits; never pool logical aliases; no-op packets reported separately',
                measure='8 ABBA/BAAB; 4 warm+48 hot per slot; median block mean ratios; larger median mirror floor',
                metrics='resolved above floor; ties miss sign, midrank Spearman, median absolute log error vs zero',
                compensation='only action=propose; hit if repaired vs original <= +1 own mirror floor; report rescues',
                descriptive=['new typed macro', 'GA x natural split', 'auto sign vote', 'unsplit tiles >=304',
                             'size', 'dtype', 'layout', 'macro tile', 'r=ln(measured)-ln(extension)'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lane', choices=('dp', 'sk', 'c', 'd', 'inline'))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    content = contract(args.lane, historical=not args.write)
    raw = encode(content)
    save(filenames(args.lane)[2], raw, args.write)
    print(sha(raw), content['physical_pairs'])

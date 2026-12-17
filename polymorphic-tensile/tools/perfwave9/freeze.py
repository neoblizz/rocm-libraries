#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.freeze dp|sk [--write]; then ptq freeze FILE"""

import argparse
from collections import Counter

from graph_origami.evidence import encode, parse, require, sha
from perfwave9.panel import save
from perfwave9.protocol import PANEL_DIGEST
from perfwave9.stage import staged_hashes
from perfwave9.trace import decode, trace_path
from perfwave9.worker import BOUND, RECORDS, digest, filenames


def contract(lane, historical=False):
    jobs_path, prices_path, _ = filenames(lane)
    jobs = parse(jobs_path.read_bytes())
    gate_path = trace_path(lane, 'gate')
    gate = parse(gate_path.read_bytes())
    require(digest(RECORDS / 'tranches.json') == BOUND and jobs['plan_sha256'] == PANEL_DIGEST
            and jobs['price_sha256'] == digest(prices_path) == gate['start']['prices']
            and digest(jobs_path) == gate['jobs_sha256'] and gate['start']['mode'] == 'gate'
            and gate['rows'].keys() == jobs['jobs'].keys(), 'unverified gate')
    groups = parse((RECORDS / 'tranches.json').read_bytes())
    eligible = {case for case, audit in gate['rows'].items() if not audit['failed'] and not audit['pairs']}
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
    parser.add_argument('lane', choices=('dp', 'sk'))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    content = contract(args.lane, historical=not args.write)
    raw = encode(content)
    save(filenames(args.lane)[2], raw, args.write)
    print(sha(raw), content['physical_pairs'])

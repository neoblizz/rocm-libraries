"""Usage: masked python3 -B -m sweep12p.replication --pin; publish receipt; --cut once at pool close."""

import argparse
from datetime import datetime

from eval10.release import origin_push
from eval10.score import paired
from eval12 import pool
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9.panel import compact, save


CUT = datetime.fromisoformat('2026-12-18T10:57:45-08:00')
CLOSE = '662192258f6880a6edf936dcab9d2d0d8d035923'
ARMS = ('F2+GA3', 'Fp8')
RECEIPT = pool.path('P01', 'plan.json').parent / 'd19-cut.json'


def published_at(cut):
    branch = pool.branch('P01')
    events = git('reflog', 'show', '--date=iso-strict', '--format=%H %gD %gs', branch)
    for line in events.splitlines():
        if not line.endswith(' update by push'):
            continue
        pushed = line.split('@{')[1].split('}')[0]
        if datetime.fromisoformat(pushed) <= cut:
            return line.split()[0], pushed
    raise ValueError('no confirmed publication by cutoff')


def pin_cut():
    require(datetime.now().astimezone() >= CUT and not RECEIPT.exists(), 'cannot repin cutoff')
    revision, pushed = published_at(CUT)
    witness = origin_push(pool.branch('P01'), revision)
    require(witness['pushed'] == pushed and revision == CLOSE, 'ambiguous publication')
    save(RECEIPT, compact(dict(cut=CUT.isoformat(), publication=witness, original_cut='2026-12-18T15:00:00-08:00',
                               reason='Owner wind-down 10:47, steering 10:54: pool roster closed before final replay')), True)
    print(revision, pushed)


def check(panel, pin='HEAD'):
    plan = parse(verified(pool.path(panel, 'plan.json'), pin))
    raw = verified(pool.path(panel, 'release.json'), pin)
    release = parse(raw)
    prices = verified(pool.path(panel, 'prices.json'), pin)
    require(sha(prices) == release['prices_sha256'], 'P1 release drift')
    prices = parse(prices)['rows']
    eligible = []
    for row in plan['rows']:
        if (row['scale_ab'] == 'Scalar' and {row['cell']['dtype'], row['cell']['dtypeB']} <= {'fp8', 'bf8'}
                and (row['ga'], row['natural'], row['parts']) == (3, 1, 2)):
            require(row['wire'] == 'x1', 'unexpected scalar fp8 binding')
            eligible.append(row['id'])
    bills = release['D19_s_f0_cycles']
    require(set(eligible) == bills.keys() == {case for case, values in release['rows'].items()
                                             if 'F2+GA3' in values}, 'D19 arm set drift')
    require(all(set(ARMS) <= release['rows'][case].keys() and bills[case] == prices[case]['cycles']['S']['F0']
                for case in eligible), 'D19 bill drift')
    long_cases = [case for case in eligible if bills[case] >= 262144]
    print(panel, 'eligible', len(long_cases), 'of', len(eligible))
    return plan, release, long_cases, sha(raw)


def decide():
    output = pool.path('P01', 'plan.json').parent / 'd19.json'
    require(datetime.now().astimezone() >= CUT and not output.exists(), 'one decision only at cut')
    receipt = verified(RECEIPT, pool.branch('P01'))
    witness = parse(receipt)['publication']
    pin = witness['revision']
    require(pin == CLOSE and (pin, witness['pushed']) == published_at(CUT) and parse(receipt)['cut'] == CUT.isoformat(), 'cut drift')
    frames = sorted((name.split('/')[-1].split('-')[0].upper() for name in
                    git('ls-tree', '-r', '--name-only', pin, '--', 'polymorphic-tensile/graph/codex-sweep12p').splitlines()
                    if name.endswith('-score.json') and name.split('/')[-1].startswith('p')), key=lambda panel: int(panel[1:]))
    rows, proof = [], {}
    for panel in frames:
        if int(panel[1:]) < 3:
            continue
        plan, release, cases, digest = check(panel, pin)
        labels = verified(pool.path(panel, 'labels.jsonl'), pin)
        seal = parse(verified(pool.path(panel, 'commitment.json'), pin))
        require(sha(labels) == seal['labels_sha256'], 'label drift')
        firsts = list(map(parse, labels.splitlines()))
        require([label['case'] for label in firsts] == [row['id'] for row in plan['rows']], 'not plan order')
        rows.extend(dict(label, predicted_pct=release['rows'][label['case']]) for label in firsts
                    if label['case'] in cases)
        proof[panel] = dict(labels=sha(labels), release=digest, selected=cases)
    require(rows and len({row['case'] for row in rows}) == len(rows), 'missing or repeated case')
    result = paired(rows, ARMS, 12199, [ARMS])['F2+GA3 minus Fp8']
    decision = 'descriptive' if len(rows) < 32 else ('pass' if result['interval95'][1] < 0 else 'fail')
    record = dict(schema='sweep12p/D19/1', cut=CUT.isoformat(), revision=pin, cut_receipt=sha(receipt), evidence=proof, n=len(rows),
                  seed=12199, order='batch then plan', draws=10000, contrast='F2+GA3 minus Fp8',
                  statistic='difference of medians of absolute ln(T/S) errors', decision=decision, **result)
    save(output, compact(record), True)
    print(len(rows), decision, result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('panel', nargs='?')
    actions.add_argument('--cut', action='store_true')
    actions.add_argument('--pin', action='store_true')
    args = parser.parse_args()
    if args.pin:
        pin_cut()
    elif args.cut:
        decide()
    else:
        check(args.panel)

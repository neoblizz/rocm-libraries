#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.results L11 REVEAL_PIN [--write --ledger]. After P7 only."""

import argparse
from collections import Counter
from datetime import datetime
import re

from cover11 import results as prior
from eval10 import score
from ga3_10.roster import blob
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from tcov11 import admit, census, fresh, retirement


OWNER = 'codex-tcov11'
PEER = 'origin/pt/codex-eval11'
PANELS = ('L11', 'L13', 'L14')


def require_closed():
    files = fresh.sources(PEER, 'eval11')
    branch = 'origin/pt/' + OWNER
    book = parse(blob('orchestration/ledger/frozen.json', branch))
    for name in sorted(files):
        if not re.fullmatch('l[0-9]+-plan.json', name):
            continue
        original = blob('graph/eval11/' + name, PEER)
        if OWNER in parse(original)['forecasts']:
            tag = name.split('-')[0]
            if tag == 'l12':
                retirement.withdrawal(PEER, original)
                continue
            held_path = census.OUT / ('held-' + tag + '.json')
            edit_path = ROOT / 'graph/edits' / (OWNER + '-' + tag + '-forecast.json')
            held, edit = verified(held_path, branch), verified(edit_path, branch)
            require(all(book[str(path.relative_to(ROOT.parent))]['sha256'] == sha(data)
                        for path, data in ((held_path, held), (edit_path, edit)))
                    and parse(edit)['evidence']['forecast'] == sha(held) and parse(held)['plan_sha256'] == sha(original),
                    'P7: wrong or outstanding forecast')


def replay(rows, published, seed, *, cell=False):
    if not rows:
        require(published == dict(n=0, reason='untested: no supply'), 'empty cell promoted')
        return published
    methods = list(published['methods'])
    require(all(set(methods) == row['predicted_pct'].keys() for row in rows), 'different method set')
    reproduced = score.describe(rows, methods, eligible=cell)
    require(all(published[key] == value for key, value in reproduced.items()), 'method, rank or sign drift')
    contrasts = [key.split(' minus ') for key in published['comparisons']]
    paired = score.paired(rows, methods, seed, contrasts)
    require(paired == published['comparisons'], 'paired-body interval mismatch')
    return dict(reproduced, comparisons=paired, rank=published['rank'])


def report(group, peer):
    require_closed()
    require(group in PANELS and re.fullmatch('[0-9a-f]{11,40}', peer), 'pin the public score')
    pin = git('rev-parse', peer + '^{commit}')
    git('merge-base', '--is-ancestor', pin, PEER)
    tag = group.lower()
    prefix = 'graph/eval11/' + tag + '-'
    disclosure = parse(blob(prefix + 'reveal.json', pin))
    public = disclosure['commitment']
    commitment = public['revision']
    require(group in disclosure['all_registered'] and public['branch'] == PEER and pin != commitment,
            'no prior P7 commitment')
    git('merge-base', '--is-ancestor', commitment, pin)
    require(tag + '-labels.jsonl' not in fresh.sources(commitment, 'eval11'), 'revealed before commitment')
    committed = blob(prefix + 'commitment.json', commitment)
    before = parse(committed)
    raw = blob(prefix + 'release.json', pin)
    receipt = parse(raw)
    publisher = receipt['peers'][OWNER]
    frozen = publisher['revision']
    git('merge-base', '--is-ancestor', frozen, 'origin/pt/' + OWNER)
    held_path = census.OUT / ('held-' + tag + '.json')
    edit_path = ROOT / 'graph/edits' / (OWNER + '-' + tag + '-forecast.json')
    held, graph = verified(held_path, frozen), verified(edit_path, frozen)
    book = parse(blob('orchestration/ledger/frozen.json', frozen))
    require(all(book[str(path.relative_to(ROOT.parent))]['sha256'] == sha(data)
                for path, data in ((held_path, held), (edit_path, graph))), 'missing peer freeze')
    record, forecast = parse(graph), parse(held)
    frame = parse(blob(prefix + 'plan.json', pin))
    registration = receipt['registration']
    stamps = [datetime.fromisoformat(item['pushed']) for item in (registration, publisher, public)]
    require(stamps == sorted(stamps) and all(stamp.tzinfo for stamp in stamps) and
            blob(prefix + 'commitment.json', pin) == committed and sha(raw) == before['receipt_sha256']
            and sha(held) == publisher['sha256'] == record['evidence']['forecast']
            and record['measured_delta'] is None and sha(compact(frame)) == receipt['plan_sha256'] == forecast['plan_sha256']
            and forecast['registration'] == registration['revision'] and before['panel'] == receipt['panel'] == group
            and frame['primary'] == receipt['primary'] and frame['cohort'] == forecast['cohort'] == group,
            'invalid registration, forecast or hash chronology')
    scores = blob(prefix + 'score.json', pin)
    summary = parse(scores)
    source = summary['source']
    observed = blob(prefix + 'labels.jsonl', pin)
    require(sha(observed) == before['labels_sha256'] == source['labels_sha256'] and sha(raw) == source['release_sha256']
            and source['commitment_commit'] == commitment and summary['panel'] == group
            and summary['draws'] == 10000 and summary['seed'] == frame['primary']['seed']
            and summary['files'] == Counter(row['logic_file'] for row in frame['rows']), 'score or label drift')
    groups, measured = prior.bind(frame, forecast, list(map(parse, observed.splitlines())), receipt)
    seed = summary['seed']
    checks, cells = {}, {}
    for mode in ('GA2', 'GA3'):
        rows = groups[mode]
        checks[mode] = replay(rows, summary['summaries'][mode], seed)
        for name, addition in [('g1', True), ('g>1', False)]:
            key = mode + '/' + name
            subset = [row for row in rows if (row['natural'] == 1) == addition]
            cells[key] = replay(subset, summary['cells'][key], seed, cell=True)
        if mode in frame['primary']:
            if admit.descriptive(group, frame['rows']):
                result = summary['primary'].get(mode, {})
                require(not result.get('pass') and not result.get('upper_below_zero'), 'D27a: descriptive only')
                continue
            test = score.contrast_test(rows, *frame['primary'][mode], seed, comparisons=checks[mode]['comparisons'])
            require(test == summary['primary'][mode], 'different primary test')
    evidence = dict(record['evidence'], evaluator=pin, forecast_pin=frozen, commitment=commitment, labels=sha(observed),
                    public_score=sha(scores), release=sha(raw), forecast_record=sha(graph),
                    seconds_to_freeze=(stamps[1] - stamps[0]).total_seconds())
    return dict(record, id=OWNER + '-' + tag + '-observed', status='held-out; no model update', evidence=evidence,
                measured_delta=dict(units='100 * (T / S - 1), first acquisition; positive slower', arm='ST',
                                    by_case=measured, primary=summary['primary'], scoring=checks, cells=cells,
                                    bodies=len(measured), files=summary['files'], repeats=summary['repeats'],
                                    labels=prefix + 'labels.jsonl'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=PANELS)
    parser.add_argument('peer')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = report(args.group, args.peer)
    target = ROOT / 'graph/edits' / (result['id'] + '.json')
    save(target, compact(result), args.write)
    stamps = result['evidence']['seconds_to_freeze']
    measured = result['measured_delta']
    print(sha(compact(result)), stamps, measured['bodies'], measured['primary'])
    if args.ledger:
        census.ledger(args.group.lower() + '-observed', target, result['status'], primary=measured['primary'],
                      bodies=measured['bodies'], evaluator=result['evidence']['evaluator'])

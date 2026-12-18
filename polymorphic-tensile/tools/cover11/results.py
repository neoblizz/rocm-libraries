#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.results L3 PUBLIC_SCORE_PIN [--write --ledger], after P7 reveal."""

import argparse
from collections import defaultdict
import re

from cover11 import census, price
from eval10 import score
from ga3_10.roster import blob
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


def load(group, peer):
    require(re.fullmatch('[0-9a-f]{11,40}', peer), 'pin public score commit')
    pin = git('rev-parse', '--verify', peer + '^{commit}')
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-eval11')
    tag = group.lower()
    prefix = 'graph/eval11/' + tag + '-'
    reveal = parse(blob(prefix + 'reveal.json', pin))
    require(group in reveal['all_registered'] and reveal['commitment']['branch'] == 'origin/pt/codex-eval11',
            'P7 reveal missing')
    commitment = reveal['commitment']['revision']
    git('merge-base', '--is-ancestor', commitment, pin)
    committed = blob(prefix + 'commitment.json', commitment)
    require(blob(prefix + 'commitment.json', pin) == committed and parse(committed)['panel'] == group,
            'P7 commitment changed')
    scored = blob(prefix + 'score.json', pin)
    summary = parse(scored)
    source = summary['source']
    release = blob(prefix + 'release.json', pin)
    receipt = parse(release)
    publisher = receipt['peers']['codex-cover11']
    forecast_pin = publisher['revision']
    git('merge-base', '--is-ancestor', forecast_pin, 'origin/pt/codex-cover11')
    held = verified(census.OUT / f'held-{tag}.json', forecast_pin)
    frozen = parse(held)
    record = verified(ROOT / f'graph/edits/codex-cover11-{tag}-forecast.json', forecast_pin)
    frame = blob(prefix + 'plan.json', pin)
    require(frozen['cohort'] == group == summary['panel'] == receipt['panel']
            and sha(held) == publisher['sha256'] == parse(record)['evidence']['forecast']
            and sha(frame) == receipt['plan_sha256'] == frozen['plan_sha256']
            and sha(release) == source['release_sha256'] == parse(committed)['receipt_sha256']
            and source['commitment_commit'] == commitment, 'not the registered comparison')
    labels = blob(prefix + 'labels.jsonl', pin)
    require(sha(labels) == parse(committed)['labels_sha256'] == source['labels_sha256'], 'unbound observations')
    evidence = dict(evaluator=pin, public_score=sha(scored), commitment=commitment, labels=sha(labels),
                    release=sha(release), forecast_pin=forecast_pin, forecast_record=sha(record))
    return parse(frame), frozen, list(map(parse, labels.splitlines())), receipt, summary, parse(record), evidence


def bind(frame, held, labels, receipt):
    groups, measured = defaultdict(list), {}
    for row, label in zip(frame['rows'], labels, strict=True):
        case = row['id']
        prediction = held['rows'][case]
        require(case == label['case'] and case not in measured and all(row[key] == label[key] == prediction[key]
                for key in ('uid', 'body', 'symbol', 'problem', 'ga', 'natural', 'parts')),
                'different measurement identity')
        vector = prediction['delta_pct'][price.EDIT]['edit']
        prices = dict(zip(held['methods'], vector, strict=True))
        require(all(receipt['rows'][case][method] == value for method, value in prices.items()), 'projection drift')
        groups['GA' + str(row['ga'])].append(dict(label, predicted_pct=prices))
        measured[case] = label['observed']
    require(measured.keys() == held['rows'].keys() == receipt['rows'].keys(), 'incomplete held-out population')
    return groups, measured


def comparisons(mode, rows, held, public, *, direction=False):
    replay = score.describe(rows, held['methods'], eligible=direction)
    require(all(public[key] == value for key, value in replay.items() if key != 'methods')
            and all(public['methods'][key] == value for key, value in replay['methods'].items()),
            'direction, rank, resolution or error changed')
    contrasts = [('F2+GA3', 'F0'), ('F2+GA3', 'zero')] if mode == 'GA2' else [('Fp', 'zero')]
    if mode == 'GA2' and held['cohort'] != 'L3':
        contrasts.append(('F2+GA3', 'Fp'))
    if 'Fp-reuse' in held['methods']:
        contrasts.append(('Fp-reuse', 'F0'))
    if 'Fp8' in held['methods']:
        contrasts.extend([('Fp8', 'F0'), ('Fp8', 'Fp-reuse')])
    paired = score.paired(rows, held['methods'], held['primary']['seed'], contrasts)
    require(all(public['comparisons'][key] == value for key, value in paired.items()), 'bootstrap drift')
    return dict(n=len(rows), resolved=replay['resolved'], contrasts=paired, methods=replay['methods'])


def compare(groups, held, summary):
    result = {}
    seed = held['primary']['seed']
    absent = set()
    if held['cohort'] == 'L7':
        absent = {'GA2/g>1', 'GA3/g1', 'GA3/g>1'}
        require(set(groups) == {'GA2'} and set(summary['cells']) == absent | {'GA2/g1'}
                and all(summary['cells'][name] == dict(n=0, reason='untested: no supply') for name in absent),
                'unexpected or mislabeled empty gradient cell')
    for mode, rows in groups.items():
        result[mode] = comparisons(mode, rows, held, summary['summaries'][mode])
        if mode in held['primary']:
            test = score.contrast_test(rows, *held['primary'][mode], seed, comparisons=result[mode]['contrasts'])
            require(test == summary['primary'][mode], 'primary test changed')
        if held['cohort'] != 'L3':
            cells = defaultdict(list)
            for row in rows:
                cells[mode + ('/g1' if row['natural'] == 1 else '/g>1')].append(row)
            require(set(cells) == {key for key in summary['cells'] if key.startswith(mode + '/') and key not in absent},
                    'missing or unexpected direction')
            result[mode]['cells'] = {name: comparisons(mode, subset, held, summary['cells'][name], direction=True)
                                     for name, subset in cells.items()}
    return result


def report(group, peer):
    frame, held, labels, receipt, summary, record, evidence = load(group, peer)
    groups, measured = bind(frame, held, labels, receipt)
    checks = compare(groups, held, summary)
    result = dict(record, id=f'codex-cover11-{group.lower()}-observed', status='held-out; no model update',
                  evidence=dict(record['evidence'], **evidence), measured_delta=dict(
                      units='100 * (T / S - 1) percent; first acquisition, positive slower', arm='ST',
                      by_case=measured, scoring=checks, primary=summary['primary'],
                      labels=f'graph/eval11/{group.lower()}-labels.jsonl'))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('peer')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = report(args.group, args.peer)
    target = ROOT / 'graph/edits' / (result['id'] + '.json')
    raw = compact(result)
    require(len(raw) < 5_000_000, 'split evidence')
    save(target, raw, args.write)
    measured = result['measured_delta']
    print(sha(raw), measured['primary'])
    if args.ledger:
        census.ledger(args.group.lower() + '-observed', target, 'P7 reveal; paired by body, no fitting.',
                      evidence=result['evidence'], primary=measured['primary'], scoring=measured['scoring'])


if __name__ == '__main__':
    main()

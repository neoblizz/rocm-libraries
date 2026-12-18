#!/usr/bin/env python3
"""Usage after P7 only: tools/cover11/cpu.sh python3 -B -m xcov11.results L8 PUBLIC_SCORE_PIN [--write --ledger]."""

import argparse
from collections import defaultdict
import re

from cover11 import census as base, results as typed
from eval10 import score
from ga3_10.roster import blob
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from xcov11 import admit, census, forecast


def released(group, peer):
    require(re.fullmatch('[0-9a-f]{11,40}', peer), 'expected public score commit')
    pin = git('rev-parse', '--verify', peer + '^{commit}')
    git('merge-base', '--is-ancestor', pin, admit.PEER)
    public = set(git('ls-tree', '--name-only', admit.PEER + ':polymorphic-tensile/graph/eval11').splitlines())
    for panel in admit.EXTENSIONS:
        name = panel.lower()
        if name + '-plan.json' in public:
            require((census.OUT / ('held-' + name + '.json')).is_file() and name + '-reveal.json' in public,
                    'open X3 forecast or reveal')
    tag = group.lower()
    prefix = 'graph/eval11/' + tag + '-'
    reveal = parse(blob(prefix + 'reveal.json', pin))
    require(group in reveal['all_registered'] and reveal['commitment']['branch'] == admit.PEER, 'missing P7 reveal')
    commitment = reveal['commitment']['revision']
    git('merge-base', '--is-ancestor', commitment, pin)
    committed = blob(prefix + 'commitment.json', commitment)
    require(blob(prefix + 'commitment.json', pin) == committed and parse(committed)['panel'] == group, 'P7 hash drift')
    release = blob(prefix + 'release.json', pin)
    receipt = parse(release)
    publisher = receipt['peers']['codex-xcov11']
    revision = publisher['revision']
    git('merge-base', '--is-ancestor', revision, admit.OWNER)
    held = verified(census.OUT / ('held-' + tag + '.json'), revision)
    frozen = parse(held)
    registry = parse(blob('orchestration/ledger/frozen.json', revision))
    expected = registry['polymorphic-tensile/graph/xcov11/held-' + tag + '.json']['sha256']
    record = verified(ROOT / f'graph/edits/codex-xcov11-{tag}-forecast.json', revision)
    frame = blob(prefix + 'plan.json', pin)
    scored = blob(prefix + 'score.json', pin)
    summary = parse(scored)
    source = summary['source']
    require(frozen['cohort'] == group == summary['panel'] == receipt['panel']
            and sha(held) == expected == publisher['sha256'] == parse(record)['evidence']['forecast']
            and sha(frame) == receipt['plan_sha256'] == frozen['plan_sha256']
            and sha(release) == source['release_sha256'] == parse(committed)['receipt_sha256']
            and source['commitment_commit'] == commitment, 'unbound projection or score')
    forecast.validate(parse(frame), frozen['rows'], frozen['coverage']['binding'])
    labels = blob(prefix + 'labels.jsonl', pin)
    require(sha(labels) == parse(committed)['labels_sha256'] == source['labels_sha256'], 'unbound labels')
    evidence = dict(evaluator=pin, public_score=sha(scored), commitment=commitment, labels=sha(labels),
                    release=sha(release), forecast_pin=revision, forecast_record=sha(record))
    return parse(frame), frozen, list(map(parse, labels.splitlines())), receipt, summary, parse(record), evidence


def compare(groups, held, summary):
    results = {}
    cells = defaultdict(list)
    seed = held['primary']['seed']
    modes = {'GA2', 'GA3'}
    directions = {f'{mode}/{band}' for mode in modes for band in ('g1', 'g>1')}
    empty = dict(n=0, reason='untested: no supply')
    require(summary['seed'] == seed and summary['draws'] == held['primary']['draws'] == 10000,
            'changed bootstrap')
    require(groups.keys() <= modes == summary['summaries'].keys() and 'GA3' in groups
            and summary['primary'].keys() == {'GA3'} and directions == summary['cells'].keys()
            and summary['bodies'] == sum(map(len, groups.values())), 'missing mode, direction or body')
    for mode in modes - groups.keys():
        require(summary['summaries'][mode] == empty, 'mislabeled empty mode')
        results[mode] = dict(empty, cells={})
    for mode, rows in groups.items():
        result = typed.comparisons(mode, rows, held, summary['summaries'][mode])
        if mode in held['primary']:
            test = score.contrast_test(rows, *held['primary'][mode], seed, comparisons=result['contrasts'])
            require(test == summary['primary'][mode], 'primary test changed')
        for row in rows:
            cells[mode + ('/g1' if row['natural'] == 1 else '/g>1')].append(row)
        result['cells'] = {}
        results[mode] = result
    for key in directions - cells.keys():
        require(summary['cells'][key] == empty, 'mislabeled empty cell')
        results[key.split('/')[0]]['cells'][key] = empty
    for key, rows in cells.items():
        mode = key.split('/')[0]
        results[mode]['cells'][key] = typed.comparisons(mode, rows, held, summary['cells'][key], direction=True)
    return results


def report(group, peer):
    frame, held, labels, receipt, summary, record, evidence = released(group, peer)
    groups, measured = typed.bind(frame, held, labels, receipt)
    checks = compare(groups, held, summary)
    return dict(record, id=f'codex-xcov11-{group.lower()}-observed', status='held-out; no model update',
                evidence=dict(record['evidence'], **evidence), measured_delta=dict(
                    units='100 * (T / S - 1) percent; first acquisition, positive slower', arm='ST',
                    by_case=measured, scoring=checks, primary=summary['primary'],
                    labels=f'graph/eval11/{group.lower()}-labels.jsonl'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=admit.EXTENSIONS)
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
    if args.ledger:
        base.ledger(args.group.lower() + '-observed', target, 'X3 public score replay. No additional acquisitions.',
                    cases=len(measured['by_case']), primary=measured['primary'], **result['evidence'])
    print(sha(raw), len(measured['by_case']), measured['primary'])


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Usage after P7 only: tools/cover11/cpu.sh python3 -B -m xcov11.results L8 PUBLIC_SCORE_PIN [--write --ledger]."""

import argparse
from collections import Counter, defaultdict
import re

from cover11 import census as base, results as typed
from eval10 import score
from ga3_10.roster import blob
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.trace import metadata
from xcov11 import admit, census, forecast


def services(held):
    """Split the frozen null-fallback bucket by the actual reduction ABI."""
    counts = Counter()
    for row in held['rows'].values():
        reason = row['native_fallback']
        require((row['ga'] == 3 and reason is None) or (row['ga'] == 2 and reason in (
            None, 'different_helper', 'outside_profile', 'unprofiled_output')), 'unknown reduction service')
        counts[reason or ('inline' if row['ga'] == 3 else 'profiled_post')] += 1
    legacy = counts.copy()
    legacy['inline'] += legacy.pop('profiled_post', 0)
    require(+legacy == Counter(held['fallback']), 'wrong service counts')
    return counts


def acquisitions(frame, trace, labels):
    first, repeats = trace['rows'], trace['replicates']
    require(len(labels) == len(first) == len(frame['rows']) and sorted(repeats) == frame['replicate'],
            'wrong first-pass or repeat set')
    for row, label in zip(frame['rows'], labels, strict=True):
        case = row['id']
        require(case == label['case'] and label['pair'] == 'ST' and label['logic_file'] == row['logic_file']
                and label['observed'] == label['first']['observed'] and (case in repeats) == (label['repeat'] is not None),
                'wrong first-pass label')
        for run, sample in ((first[case], label['first']), (repeats.get(case), label['repeat'])):
            if run is not None:
                require(not run['failed'] and run['gpu'] == label['gpu'] and run['pairs'].keys() == {'ST'}
                        and score.measure(run['pairs']['ST']) == sample, 'wrong trace, GPU or arm')
    drifts = score.uid_drifts(dict(case=row['case'], dp_pct=row['observed'], repeat_pct=row['repeat']['observed'])
                              for row in labels if row['repeat'] is not None)
    for row in labels:
        resolution = score.resolve(row['case'], row['first'], row['repeat'], drifts)
        require(row['drift_log'] == drifts.get(row['case']) and all(row[key] == value for key, value in resolution.items()),
                'changed resolution floor')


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
    committed = parse(blob(prefix + 'commitment.json', commitment))
    require(blob(prefix + 'commitment.json', pin) == compact(committed) and committed['panel'] == group, 'P7 hash drift')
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
    disclosure = reveal['all_registered'][group]['codex-xcov11']
    require(all(publisher[key] == disclosure[key] for key in ('branch', 'revision', 'sha256', 'path'))
            and publisher['branch'] == admit.OWNER and publisher['path'] == 'polymorphic-tensile/graph/xcov11/held-' + tag + '.json'
            and frozen['cohort'] == group == summary['panel'] == receipt['panel']
            and sha(held) == expected == publisher['sha256'] == parse(record)['evidence']['forecast']
            and sha(frame) == receipt['plan_sha256'] == frozen['plan_sha256']
            and sha(release) == source['release_sha256'] == committed['receipt_sha256']
            and source['commitment_commit'] == commitment, 'unbound projection or score')
    plan = parse(frame)
    forecast.validate(plan, frozen['rows'], frozen['coverage']['binding'])
    labels = blob(prefix + 'labels.jsonl', pin)
    require(sha(labels) == committed['labels_sha256'] == source['labels_sha256'], 'unbound labels')
    raw = blob(prefix + 'trace.json', pin)
    trace = parse(raw)
    start, end = trace['start'], trace['end']
    metadata([start['before'], end['after']])
    require(sha(raw) == source['trace_sha256'] and trace['windows'] == summary['windows']
            and not trace['gate_fingerprint_changes'] and not source['gate_fingerprint_changes']
            and start['mode'] == group and start['gpus'] == list(range(8)) and start['initial'] == end['codes'] == [0] * 8
            and start['commit'] == source['receipt_commit'] == committed['timing_revision']
            and start['prices'] == source['forecasts'] == committed['forecast_sha256'] == {'codex-xcov11': expected}
            and start['jobs_sha256'] == frozen['peer_sha256']['jobs.json'] and start['freeze'] == sha(release)
            and plan['replicate'] == receipt['replicate'] and len(plan['replicate']) == summary['repeats'], 'unbound trace')
    rows = list(map(parse, labels.splitlines()))
    acquisitions(plan, trace, rows)
    evidence = dict(evaluator=pin, public_score=sha(scored), commitment=commitment, labels=sha(labels),
                    trace=sha(raw), first_passes=len(rows), repeats=summary['repeats'], services=services(frozen),
                    release=sha(release), forecast_pin=revision, forecast_record=sha(record))
    return plan, frozen, rows, receipt, summary, parse(record), evidence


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

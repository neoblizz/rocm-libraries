#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.replay A|L3 EVAL_COMMIT [--write] (after P7 reveal)."""

import argparse
from collections import defaultdict
from datetime import datetime
import subprocess

from add11 import admission, forecast, l3
from eval10 import score
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified


DIRECTORY = 'polymorphic-tensile/graph/eval11'
GROUPS = {'A': forecast, 'L3': l3}
SEEDS = {'A': 11001, 'L3': 11003}
BASELINES = {2: 'F2+GA3', 3: 'Fp'}


def blob(pin, group, suffix):
    return subprocess.check_output(['git', 'show', f'{pin}:{DIRECTORY}/{group.lower()}-{suffix}'], cwd=ROOT)


def closed(names):
    plans = {name.removesuffix('-plan.json') for name in names if name.endswith('-plan.json')}
    require({'a', 'l3'} <= plans and all(name + '-release.json' in names for name in plans),
            'P7: missing registration or open forecast')


def permission(pin, group):
    git('merge-base', '--is-ancestor', pin, admission.PEER)
    for revision in (pin, admission.PEER):
        closed(set(git('ls-tree', '--name-only', revision + ':' + DIRECTORY).splitlines()))
    reveal = parse(blob(pin, group, 'reveal.json'))
    seal = blob(pin, group, 'commitment.json')
    original = reveal['commitment']['revision']
    git('merge-base', '--is-ancestor', original, pin)
    require(reveal['commitment']['branch'] == admission.PEER and seal == blob(original, group, 'commitment.json'),
            'changed label commitment')
    require(GROUPS.keys() <= reveal['all_registered'].keys(), 'missing peer disclosure')
    for name, module in GROUPS.items():
        witness = reveal['all_registered'][name]['codex-add11']
        dates = [datetime.fromisoformat(witness[key]) for key in ('committed', 'pushed', 'verified_at')]
        git('merge-base', '--is-ancestor', witness['revision'], 'origin/pt/codex-add11')
        require(dates == sorted(dates) and sha(verified(module.PRICES, witness['revision'])) == witness['sha256'],
                'missing prior publication or price drift')
    return original, parse(seal), reveal['all_registered'][group]['codex-add11']


def additions(frame, labels, receipt, document):
    rows = []
    forecast.validate(document)
    for row, label in zip(frame['rows'], labels, strict=True):
        case = row['id']
        require(case == label['case'] and all(row[key] == label[key] for key in ('uid', 'body', 'symbol', 'problem', 'ga')),
                'wrong label order or identity')
        if row['natural'] != 1:
            require(case not in document['rows'], 'removal included in PA')
            continue
        item = document['rows'][case]
        vector = item['delta_pct'][forecast.EDIT]['edit']
        prices = receipt['rows'][case]
        require(row['parts'] == 2 and all(row[key] == item[key] for key in ('uid', 'body', 'symbol', 'problem', 'ga'))
                and [prices[name] for name in document['methods']] == vector and prices['zero'] == 0,
                'different incumbent or substituted forecast')
        rows.append(dict(label, predicted_pct=prices, cell=row['noise_cell']))
    require(len(rows) == len(document['rows']) == len({row['body'] for row in rows}), 'missing or repeated additions')
    return rows


def contrasts(rows, seed, exact=False):
    modes = {row['ga'] for row in rows}
    require(len(modes) == 1, 'mixed accumulation modes')
    baseline = BASELINES[modes.pop()]
    description = score.describe(rows, ['PA', baseline, 'zero'], eligible=exact)
    description['contrast'] = score.contrast_test(rows, 'PA', baseline, seed)
    return description


def replay(group, pin, write):
    seal_pin, commitment, witness = permission(pin, group)
    module = GROUPS[group]
    document = parse(verified(module.PRICES, witness['revision']))
    record = parse(verified(module.RECORD, witness['revision']))
    plan = blob(pin, group, 'plan.json')
    receipt = blob(pin, group, 'release.json')
    report = parse(blob(pin, group, 'score.json'))
    source = report['source']
    require(commitment['panel'] == report['panel'] == group and sha(plan) == document['plan_sha256']
            and sha(receipt) == commitment['receipt_sha256'] == source['release_sha256']
            and source['commitment_commit'] == seal_pin and not source['gate_fingerprint_changes']
            and document['packets_sha256'] == sha(blob(pin, group, 'packets.tsv'))
            and record['predicted_delta']['sha256'] == witness['sha256'], 'unbound evidence')
    raw = blob(pin, group, 'labels.jsonl')
    require(sha(raw) == commitment['labels_sha256'] == source['labels_sha256'], 'different measurements')
    rows = additions(parse(plan), list(map(parse, raw.splitlines())), parse(receipt), document)
    buckets = defaultdict(list)
    for row in rows:
        buckets['GA' + str(row['ga'])].append(row)
        buckets[row['cell']].append(row)
    results = {key: contrasts(items, SEEDS[group], '/' in key) for key, items in buckets.items()}
    for key, item in results.items():
        if '/' in key:
            comparison = item['contrast']
            published = report['cells'][key]['comparisons'][comparison['contrast']]
            require(all(comparison[field] == published[field] for field in ('difference', 'interval95')),
                    'independent cell interval differs')
        elif group == 'A':
            require(item['contrast'] == report['primary'][key], 'independent primary differs')
    record.update(schema='add11/pa-replay/1', role='primary' if group == 'A' else 'secondary',
                  measured_delta=dict(source=commitment['file'], sha256=sha(raw), count=len(rows),
                                      field='observed; select natural=1 in plan order', units='100*(T/S-1)',
                                      populations=results))
    record['evidence'].update(evaluator=pin, commitment=seal_pin, publication=witness['revision'],
                              receipt=sha(receipt), score=sha(blob(pin, group, 'score.json')),
                              replay='tools/add11/replay.py:replay; tools/eval10/score.py:contrast_test')
    target = module.RECORD.with_name(module.RECORD.stem + '-result.json')
    publish(target, encode(record), write)
    for mode in ('GA2', 'GA3'):
        print(group, mode, results[mode]['contrast'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=GROUPS)
    parser.add_argument('revision')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    replay(args.group, git('rev-parse', args.revision + '^{commit}'), args.write)

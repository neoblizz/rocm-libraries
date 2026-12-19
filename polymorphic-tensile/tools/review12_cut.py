#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_cut.py {p,s} REV [--final]. Without --final only check membership."""

import argparse
from collections import defaultdict
from datetime import datetime
import json
import re

from review9_clock import blob, git, require, sha
from review12_score import measurements, verify


def local(clock):
    return datetime.fromisoformat('2026-12-18T' + clock + '-08:00')


CUT = local('15:00:00')


def pushes(branch):
    raw = git('reflog', 'show', '--date=iso-strict', '--format=%H %gD %gs', branch).decode()
    events = re.findall(rf'^([a-f0-9]{{40}}) refs/remotes/{branch}@\{{([^}}]+)\}} update by push$', raw, re.M)
    require(events and len(dict(events)) == len(events), 'missing or ambiguous pushes')
    return {revision: datetime.fromisoformat(stamp) for revision, stamp in events}


def result_at_cut(branch, revision, folder, events):
    require(datetime.now().astimezone() >= CUT, 'no cumulative decision before cutoff')
    pin, stamp = next((tip, time) for tip, time in events.items() if time <= CUT)
    receipt = blob(revision, folder + 'd19-cut.json')
    witness = json.loads(receipt)['publication']
    result = json.loads(blob(revision, folder + 'd19.json'))
    require(witness['branch'] == branch and witness['revision'] == result['revision'] == pin and
            datetime.fromisoformat(witness['pushed']) == stamp and result['draws'] == 10000 and
            result['cut'] == json.loads(receipt)['cut'] == CUT.isoformat() and
            sha(receipt) == result.get('cut_receipt', result.get('receipt_sha256')), 'wrong cutoff')
    git('merge-base', '--is-ancestor', pin, revision)
    return pin, result


def registered(pin, stem, events):
    path = ':(top)polymorphic-tensile/' + stem + 'plan.json'
    commit, = git('log', '--diff-filter=A', '--format=%H', pin, '--', path).decode().splitlines()
    if stem.endswith('/s02-'):
        original = json.loads(blob(commit, stem + 'plan.json'))
        commit = git('rev-parse', '8e6b04b3422').decode().strip()
        ratified = json.loads(blob(commit, stem + 'plan.json'))
        original['history']['tips'] = ratified['history']['tips']
        original['screen_sha256'] = ratified['screen_sha256']
        require(original == ratified, 'S02 ratification changed selection')
    require(blob(commit, stem + 'plan.json') == blob(pin, stem + 'plan.json'), 'registration drift')
    return events[commit]


def collect(kind, pin, folder, events):
    files = git('ls-tree', '--full-tree', '--name-only', pin + ':polymorphic-tensile/' + folder.rstrip('/')).decode().splitlines()
    panels = sorted((name.split('-')[0] for name in files if re.fullmatch(kind + r'\d+-labels.jsonl', name)),
                    key=lambda name: int(name[1:]))
    require(panels, 'no numbered labels')
    bodies, proof, nodes = set(), {}, defaultdict(lambda: defaultdict(list))
    for panel in panels:
        stem = folder + panel + '-'
        frame, prices, seal = (json.loads(blob(pin, stem + suffix + '.json'))
                               for suffix in ('plan', 'prices', 'commitment'))
        labels = blob(pin, stem + 'labels.jsonl')
        require(sha(labels) == seal['labels_sha256'], 'label hash')
        for suffix in ('plan', 'prices'):
            path = stem + suffix + '.json'
            require(blob(pin, path) == blob(seal['timing_revision'], path), 'timing drift')
        rows = measurements(frame, labels)
        require(len({row['body'] for row in rows} - bodies) == len(rows), 'repeated body')
        bodies.update(row['body'] for row in rows)
        pool = kind == 'p'
        if pool:
            if int(panel[1:]) < 3:
                continue
            raw = blob(pin, stem + 'release.json')
            require(sha(raw) == seal['receipt_sha256'], 'release digest')
            release, node = json.loads(raw), 'pool'
        else:
            trace = json.loads(blob(pin, stem + 'trace.json'))
            binding = trace['binding']
            compact = (json.dumps(binding, sort_keys=True, separators=(',', ':')) + '\n').encode()
            node = binding['node_sha256'] + ':' + sha(compact)
            pushed = registered(pin, stem, events)
            start = datetime.fromisoformat(trace['start'])
            require(pushed < start <= datetime.fromisoformat(trace['end']) <= CUT and
                    binding == json.loads(blob(pin, stem + 'timed-freeze.json'))['binding'], 'Slurm timing or binding')
        selected = defaultdict(list)
        for entry, row in zip(frame['rows'], rows, strict=True):
            case = row['case']
            price = prices['rows'][case]
            row['price'] = release['rows'][case] if pool else dict(price['delta_pct'], P1=price['predicted_delta'])
            scalar = (entry['wire'] == 'x1' and entry['scale_ab'] == 'Scalar' and
                      {entry['cell']['dtype'], entry['cell']['dtypeB']} <= {'fp8', 'bf8'})
            schedule = entry['ga'], entry['natural'], entry['parts']
            if scalar and schedule == (3, 1, 2) and price['cycles']['S']['F0'] >= 262144:
                require({'F2+GA3', 'Fp8'} <= row['price'].keys(), 'D19 not computed')
                selected['D19'].append(row)
            if pool:
                continue
            if (pushed > local('08:51:38') and scalar and schedule == (2, 1, 2) and
                    frame['history'].get('allocation') != 'X1-F' and not entry['stratum'].startswith('X1-F/')):
                require({'F2+GA3', 'P1'} <= row['price'].keys(), 'D28 missing arm')
                selected['D28'].append(row)
            if (pushed > local('08:54:09') and schedule == (2, 1, 2) and entry['wire'] == 'x3f' and
                    entry['release'] == 'Single' and entry['cell']['dtype'] == entry['cell']['dtypeB'] == entry['out'] == 'f32'
                    and prices['calls'].get('D28b')):
                require({'F2+GA3', 'F2+GA3+fabric'} <= row['price'].keys(), 'D28b missing arm')
                selected['D28b'].append(row)
            if start > local('09:07:30') and entry['natural'] == 1 and row['resolved'] is not None:
                selected['D29b'].append(row)
        strata = nodes[node]
        proof[panel.upper()] = {key: [row['case'] for row in group] for key, group in selected.items()}
        for key, group in selected.items():
            strata[key].extend(group)
    print('unique bodies', len(bodies), 'numbered panels', len(panels))
    for node, groups in nodes.items():
        print(node[:12], {key: len(group) for key, group in groups.items()})
    return proof, nodes


def compare(result, proof, nodes):
    require(result['evidence'].keys() == proof.keys(), 'panel omissions')
    pool = 'pool' in nodes
    if not pool:
        require(result['order'] == list(proof) and result['nodes'].keys() == result['D28'].keys() ==
                result['D28b'].keys() == nodes.keys(), 'order or node grouping')
    for panel, groups in proof.items():
        record = result['evidence'][panel]
        require(record['selected' if pool else 'long_cases'] == groups.get('D19', []), 'D19 members')
        if not pool:
            for key in ('D28', 'D28b'):
                require(record.get(key.lower() + '_cases', []) == groups.get(key, []), 'replication members')
    for node, groups in nodes.items():
        for key, seed, candidate, control in [('D19', 12199 if pool else 12299, 'F2+GA3', 'Fp8'),
                                               ('D28', 12298, 'F2+GA3', 'P1'),
                                               ('D28b', 12296, 'F2+GA3+fabric', 'F2+GA3')]:
            if pool and key != 'D19':
                continue
            rows = groups[key]
            report = result if pool else result['nodes' if key == 'D19' else key][node]
            require(report['n'] == len(rows) and report['seed'] == seed, 'denominator or seed')
            decisive = len(rows) >= 32
            if pool:
                require(report['decision'] in (('pass', 'fail') if decisive else ('descriptive',)), 'pool decision')
            else:
                require((report['status'] == 'decisive') == decisive, 'Slurm decision')
            if len(rows) >= 10:
                stats = dict(report, passed=report['decision'] == 'pass') if pool else dict(
                    report[candidate + ' minus ' + control], n=len(rows), passed=report.get('passed'))
                verify(rows, seed, stats, candidate, control, descriptive=not decisive)
        if groups.get('D29b'):
            from scipy.stats import beta
            rows = groups['D29b']
            wins = sum(row['resolved'] and row['observed'] < 0 for row in rows)
            upper = 1. if wins == len(rows) else beta.ppf(.975, wins + 1, len(rows) - wins)
            print(node[:12], 'D29b', wins, len(rows), upper, 'descriptive' if len(rows) < 300 else upper < .01)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=('p', 's'))
    parser.add_argument('revision')
    parser.add_argument('--final', action='store_true')
    args = parser.parse_args()
    directory = 'graph/codex-sweep12' + args.kind + '/'
    ref = 'origin/pt/codex-sweep12' + args.kind
    git('merge-base', '--is-ancestor', args.revision, ref)
    history = pushes(ref)
    revision, decision = result_at_cut(ref, args.revision, directory, history) if args.final else (args.revision, None)
    membership, partitions = collect(args.kind, revision, directory, history)
    if decision is not None:
        compare(decision, membership, partitions)

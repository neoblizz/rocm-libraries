"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.sg_replay [--write]. After freeze, SG (not SG2)."""

import argparse
from collections import Counter
from math import log1p
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9.panel import compact
from sign12 import exposed, pricing, score


PIN = '9a5a755d7c1'
DEST = exposed.OUT / 'sg-replay.json'


def replay():
    git('merge-base', '--is-ancestor', PIN, 'origin/pt/codex-sign12')
    policy = verified(pricing.POLICY, PIN)
    frame, text, labels, prior, sources = exposed.read('SG', None)
    rows = [row for row in frame['rows'] if row['ga'] == 3 and row['parts'] == 1]
    selected = {row['id'] for row in rows}
    kernels = compact({row['uid']: frame['kernels'][row['uid']] for row in rows})
    packets = ''.join(line for line in text.splitlines(keepends=True) if line.split()[0] in selected).encode('ascii')
    frame.pop('kernels')
    frame.update(rows=rows, kernels_sha256=sha(kernels), packets_sha256=sha(packets), replicate=[])
    plan = compact(frame)
    require(len(selected) == len(rows) == 567, 'not all exposed removals')
    with TemporaryDirectory() as directory:
        paths = [Path(directory) / name for name in ('plan.json', 'kernels.json', 'packets.tsv')]
        for path, blob in zip(paths, (plan, kernels, packets), strict=True):
            path.write_bytes(blob)
        raw = subprocess.check_output([sys.executable, '-B', '-m', 'sign12.pricing', *paths,
                                       '--power-cap-w', '750', '--cus', '304'], cwd=ROOT)
    result = parse(raw)
    require(result['plan_sha256'] == sha(plan) and result['policy_sha256'] == sha(policy)
            and result['packets_sha256'] == sha(packets) and result['rows'].keys() == selected, 'bad replay')
    joined = []
    for row in rows:
        case = row['id']
        price, label = result['rows'][case], labels[case]
        require(all(price[key] == label[key] == row[key] for key in ('uid', 'body', 'problem', 'natural', 'parts', 'ga'))
                and price['delta_pct'][score.CONTROL] == prior[case]['P1'], 'different control or label')
        joined.append(dict(label, predicted_pct=price['delta_pct'], price=price))
    groups = {'all': joined, **{str(parts): [row for row in joined if row['natural'] == parts] for parts in (2, 4, 8)}}
    return dict(schema='sign12/sg-replay/1', scope='Exposed SG GA3 removals only, no model changes or held-out credit',
                freeze=git('rev-parse', PIN), policy=sha(policy), sources=sources, prices_sha256=sha(raw),
                groups={name: describe(group) for name, group in groups.items()}), joined


def describe(rows):
    active = [row for row in rows if row['price']['abstain'] is None]
    changes = [row['price']['premium_us'] * pricing.CYCLES_PER_US - row['price']['removed_cycles'] for row in active]
    transitions = Counter()
    for row in rows:
        pair = tuple(row['predicted_pct'][name] < 0 for name in (score.CONTROL, score.EDGE))
        category = 'gain' if row['observed'] < 0 else 'loss'
        transitions[{(True, False): 'drop', (False, True): 'add', (True, True): 'keep', (False, False): 'neither'}[pair]
                    + '/' + (category if row['resolved'] else 'unresolved')] += 1
    errors = {name: median(abs(log1p(row['observed'] / 100) - log1p(row['predicted_pct'][name] / 100))
                           for row in rows) for name in score.METHODS}
    return dict(signs=score.describe(rows), active=len(active), inactive_reasons=Counter(
        row['price']['abstain'] for row in rows if row['price']['abstain']), calls=transitions,
        median_absolute_log_error=errors, magnitude_difference=errors[score.EDGE] - errors[score.CONTROL],
        S_change_cycles=dict(min=min(changes), median=median(changes), max=max(changes),
                             negative=sum(change < 0 for change in changes)) if changes else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report, _ = replay()
    publish(DEST, encode(report), args.write)
    for group, item in report['groups'].items():
        print(group, item['active'], item['signs'][score.EDGE]['net'], dict(item['calls']), item['magnitude_difference'])

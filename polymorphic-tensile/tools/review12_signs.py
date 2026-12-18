#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_signs.py POOL_REV P15 SLURM_REV S04 (revealed sweeps only)."""

from collections import Counter, defaultdict
import json
from math import isfinite
import sys

from review12_score import blob, measurements, require, sha


def count(revision, panel, totals):
    site = panel[0].lower()
    stem = f'graph/codex-sweep12{site}/{panel.lower()}-'

    def read(name):
        return json.loads(blob(revision, stem + name + '.json'))

    frame, seal, score = map(read, ('plan', 'commitment', 'score'))
    raw = blob(revision, stem + 'labels.jsonl')
    require(sha(raw) == seal['labels_sha256'], 'labels')
    source, field, overall = ('release', 'P1', 'overall') if site == 'p' else ('prices', 'predicted_delta', 'all')
    frozen = blob(seal['timing_revision'], stem + source + '.json')
    require(frozen == blob(revision, stem + source + '.json'), 'price drift')
    forecasts = json.loads(frozen)['rows']
    counts = Counter()
    for label, row in zip(measurements(frame, raw), frame['rows'], strict=True):
        ga, natural, parts = (row[key] for key in ('ga', 'natural', 'parts'))
        require(all(row[key] == label[key] for key in ('ga', 'natural', 'parts')), 'edit drift')
        require(ga in (2, 3) and ((natural == 1 and parts == 2) or (natural > 1 and parts == 1)), 'edit')
        direction = 'addition' if natural == 1 else 'removal'
        prediction = forecasts[row['id']][field]
        require(isfinite(prediction), 'missing P1')
        if label['resolved'] is None:
            require(panel == 'P16' and len(forecasts) == 1 and score[overall]['methods']['P1']['signs'] is None,
                    'unexpected sign abstention')
            print(panel, 'excluded singleton; no sign inference')
            return
        event = Counter(n=1, resolved=int(label['resolved']))
        if label['resolved'] and label['observed'] < 0:
            event['resolved_gains'] += 1
        if prediction < 0:
            event['calls'] += 1
            outcome = 'wins' if label['observed'] < 0 else 'losses'
            event[outcome if label['resolved'] else 'unresolved'] += 1
        counts.update(event)
        for key in ('all', direction, f'{direction}/GA{ga}', f'{site}/{direction}'):
            totals[key].update(event)
    signs = score[overall]['methods']['P1']['signs']
    require(counts['n'] == len(forecasts) and all(counts[key] == signs[key] for key in
            ('calls', 'wins', 'losses', 'unresolved', 'resolved_gains')), 'sign counts: ' + panel)


if __name__ == '__main__':
    _, pool, last_pool, slurm, last_slurm = sys.argv
    totals = defaultdict(Counter)
    for revision, last, prefix in ((pool, last_pool, 'P'), (slurm, last_slurm, 'S')):
        require(last.startswith(prefix) and int(last[1:]) > 0, 'panel cutoff')
        for number in range(1, int(last[1:]) + 1):
            count(revision, f'{prefix}{number:02}', totals)
    fields = 'n resolved calls wins losses unresolved resolved_gains'.split()
    print('cell', *fields)
    for key in sorted(totals):
        print(key, *(totals[key][field] for field in fields))

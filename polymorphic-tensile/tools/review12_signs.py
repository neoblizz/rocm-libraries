#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_signs.py POOL_REV P15 SLURM_REV S04 [--screen] (revealed sweeps only)."""

from collections import Counter, defaultdict
import json
from math import isfinite
import sys

from review12_score import blob, measurements, require, sha


def count(revision, panel, totals, removals):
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
        if direction == 'removal':
            removals.append(dict(site=site, ga=ga, p1=prediction, area=row['cell']['M'] * row['cell']['N'],
                                 gain=event['resolved_gains']))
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


def captured(rows, key, limit):
    boundary = sorted(row[key] for row in rows)[limit - 1]
    below = [row['gain'] for row in rows if row[key] < boundary]
    ties = [row['gain'] for row in rows if row[key] == boundary]
    slots = limit - len(below)
    return sum(below) + max(0, slots - ties.count(0)), sum(below) + min(slots, sum(ties))


def screen(removals):
    print('Exposed removals only; independent queues. Min/max gains over all cutoff tie orders.')
    print('site GA rows gains budget pairs P1_min P1_max area_min area_max')
    for site in ('both', 'p', 's'):
        for ga in ('both', 2, 3):
            rows = [row for row in removals if site in ('both', row['site']) and ga in ('both', row['ga'])]
            if not rows:
                continue
            for budget in (.1, .2, .3, .5):
                limit = max(1, round(budget * len(rows)))
                print(site, ga, len(rows), sum(row['gain'] for row in rows), budget, limit,
                      *captured(rows, 'p1', limit), *captured(rows, 'area', limit))


if __name__ == '__main__':
    compare = sys.argv[-1] == '--screen'
    if compare:
        sys.argv.pop()
    _, pool, last_pool, slurm, last_slurm = sys.argv
    totals = defaultdict(Counter)
    removals = []
    for revision, last, prefix in ((pool, last_pool, 'P'), (slurm, last_slurm, 'S')):
        require(last.startswith(prefix) and int(last[1:]) > 0, 'panel cutoff')
        for number in range(1, int(last[1:]) + 1):
            count(revision, f'{prefix}{number:02}', totals, removals)
    fields = 'n resolved calls wins losses unresolved resolved_gains'.split()
    print('cell', *fields)
    for key in sorted(totals):
        print(key, *(totals[key][field] for field in fields))
    if compare:
        screen(removals)

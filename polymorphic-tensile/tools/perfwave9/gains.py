#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.gains [--write]  # diagnostic; no enablement or repricing"""

import argparse
from collections import Counter

from graph_origami.evidence import encode, parse, require, sha, verified
from perfwave9.inventory import OUT
from perfwave9.panel import save


PATH = OUT / 'gain-diagnostics.json'
SOURCES = {'dp': '00776d4e9d5', 'sk': 'c278defccdd'}


def diagnostic(rows, index=1):
    resolved, calls = Counter(), Counter()
    for item in rows:
        cost = item['observed']
        price = item['prices'][index]
        label = 'win' if cost < -item['floor'] else 'loss' if cost > item['floor'] else 'tie'
        resolved[label] += 1
        if price < 0:
            calls[label] += 1
    return dict(timed=len(rows), predicted_faster=sum(calls.values()), wins=calls['win'], losses=calls['loss'],
                unresolved=calls['tie'], actual_wins=resolved['win'], missed_wins=resolved['win'] - calls['win'],
                always_slower_hits=resolved['loss'], resolved=len(rows) - resolved['tie'])


def evaluate():
    hashes, edits = {}, {}
    for lane, revision in SOURCES.items():
        values = []
        for group in 'AB':
            path = OUT / f'{lane}-{group}-pairs.jsonl'
            raw = verified(path, revision)
            hashes[path.name] = sha(raw)
            values.extend(map(parse, raw.splitlines()))
        score = parse(verified(OUT / f'{lane}-both-score.json', revision))
        for name, reference in score['edits'].items():
            for cut in ('all', 'new'):
                population = [item for item in values if name + '.edit' in item['labels']
                              and (cut == 'all' or item['novel_macro'])]
                result = diagnostic(population)
                expected = reference[cut]['primary']
                require(len({item['uid'] for item in population}) == len(population) == expected['n']
                        and result['resolved'] == expected['resolved']
                        and result['always_slower_hits'] == expected['actual_losses'], 'wrong contrast')
                edits.setdefault(name, {})[cut] = result
    return dict(schema='perfwave9/gain-diagnostic/1', sources=SOURCES, sha256=hashes, edits=edits,
                definition='Raw extension delta < 0 on .edit only, with win/loss at one original mirror floor; '
                           'not compensation, not a filter or a deployment recommendation.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = evaluate()
    save(PATH, encode(report), args.write)
    for name, groups in report['edits'].items():
        for group, result in groups.items():
            print(name, group, *(result[key] for key in ('predicted_faster', 'wins', 'losses', 'unresolved',
                                                        'actual_wins', 'missed_wins')))

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.sensitivity [--write]. Post-hoc local exposure audit only."""

import argparse

from graph_origami.evidence import ROOT, encode, publish, require, sha, verified
from splitx.aliases import ALIASES
from splitx.audit import published
from splitx.check import check, reviewer, table
from splitx.protocol import OUT, canonical
from splitx.register import EDITS, LOCAL
from splitx.score import panel


SCORE_PIN = '86ce461e8e5b0f2d782b7b141325e3590abffe7f'
ALIAS_PIN = '4f6e204f5100bb53bfe66e09837c3f1cc8e0f6a4'
ORIGINAL = EDITS / 'codex-splitx-local-measured.json'


def sensitivity(rows, affected, review):
    omitted = set(affected)
    available = {row['id'] for row in rows if row['refusal'] is None}
    require(len({row['id'] for row in rows}) == len(rows)
            and len(omitted) == len(affected) and omitted < available and omitted
            and all(row['arch'] == LOCAL for row in rows), 'unknown, repeated or unmeasured omission')
    remaining = [row for row in rows if row['id'] not in omitted]
    results = panel(remaining)
    complete = [row for row in remaining if row['refusal'] is None]
    require(len(complete) + len(omitted) == len(available)
            and table(review, complete, results['units']) == 36, 'changed support or comparison count')
    return dict(omitted=affected, remaining=results)


def document():
    published(ALIAS_PIN, SCORE_PIN)
    check('L', SCORE_PIN)
    paths = {ORIGINAL: SCORE_PIN, OUT / 'scores.json': SCORE_PIN, ALIASES: ALIAS_PIN}
    inputs = {path: verified(path, pin) for path, pin in paths.items()}
    edit = canonical(inputs[ORIGINAL])
    scores = canonical(inputs[OUT / 'scores.json'])
    masks = canonical(inputs[ALIASES])['proxy']['affected']
    require(set(masks['body']) < set(masks['macro']), 'body not inside macro')
    review = reviewer()
    return dict(schema='polymorphic-tensile/splitx-exposure/1', id='codex-splitx-local-history',
                applies_to=edit['id'], pattern=edit['pattern'], base=edit['base'], ops=edit['ops'],
                nodes=edit['nodes'], edges=edit['edges'], arch=LOCAL, new_measurements=0,
                scope='Post hoc only. Prior proxy exposure: full local frame not demonstrably kernel-disjoint.',
                evidence={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in inputs.items()},
                score_pin=SCORE_PIN, alias_pin=ALIAS_PIN, registered=len(scores['rows']),
                seed=scores['seed'], draws=scores['draws'],
                exclusions={name: sensitivity(scores['rows'], affected, review) for name, affected in masks.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = document()
    publish(EDITS / (result['id'] + '.json'), encode(result), args.write)
    for name, subset in result['exclusions'].items():
        print(name, subset['remaining']['units']['uid']['models']['all']['vs_zero'])

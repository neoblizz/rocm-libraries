#!/usr/bin/env python3
"""Usage: codex_review_effects5.py [EXT_REV] — cross-check every retrospective panel and UID interval."""

import argparse

from codex_review_backtest5 import check, statistics
from codex_review_freeze5 import FREEZE, STOCK, parse, sha
from codex_review_frun5 import PRICES, PREDICT
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap
from codex_review_switched5 import (
    ARCHIVE, MEASURED, METHODS, NATIVE, SCORED, SCORES, audit_rows, cohorts,
)


RECORD = 'graph/edits/codex-origami-ext-effects.json'
REVIEWED = '07c4b1cc287'
GATE = '5f7f80c5e92'
PANELS = {'E.paired', 'E.loco.USO', 'E.loco.StreamK', 'E.paired.su_removal', 'E.paired.column_mode',
          'E.paired.col_stagger_cap', 'E.paired.no950', 'E.paired.queue', 'E.paired.static', 'E.steal_only',
          'M4.paired', 'STRUCT.paired', 'STRUCT.paired.split', 'F.paired', 'F.uninterrupted'}


def verify_arm(rows, name, method, stock):
    metrics, scope = statistics(rows, name, method)
    contrasts = [Contrast(row['id'], row['uid'], row['prices'][method], row['observed']) for row in rows]
    uid = bootstrap(contrasts, seed=5105)
    check(float(uid['points'][1][0]), metrics['uid_error'], 'UID estimate')
    return dict(problem_error=metrics['problem_error'], uid_error=metrics['uid_error'],
                spearman=metrics['spearman'], gap_ci=metrics['gap_ci'], uid_gap_ci=uid['intervals'][1],
                delta_error_vs_stock=metrics['problem_error'] - stock, ties=metrics['ties'],
                sign_correct=metrics['correct_sign'], within_floor=metrics['within_floor']), scope


def audit(target):
    require(ancestor(REVIEWED, target.rev) and sha(REVIEWED, RECORD) == sha(target.rev, RECORD), 'moved summary')
    document = parse(target.text(RECORD))
    section = document['measured_delta']
    inputs = [(FREEZE, STOCK), (PRICES, ARCHIVE), (PRICES, PREDICT),
              (GATE, 'graph/origami/fresh-gate.json'), (MEASURED, 'graph/origami/fresh-measure.json'), (SCORED, SCORES)]
    require(document['model'] == published('codex-origami-ext', NATIVE).rev and
            [document['predicted_delta'][name] for name in ('stock', 'freeze')] ==
            [published('codex-origami', pin).rev for pin in (FREEZE, PRICES)] and
            [section[key] for key in ('gate', 'measurement', 'joined')] ==
            [published('codex-origami', pin).rev for pin in (GATE, MEASURED, SCORED)], 'source revisions')
    hashes = {path.split('/')[-1].removesuffix('.json'): sha(pin, path) for pin, path in inputs}
    require(section['sha256'] == hashes and document['predicted_delta']['inputs'] ==
            {key: hashes[key] for key in ('stock', 'switched', 'fresh-predictions')}, 'unbound data')
    joined, parents = audit_rows(published('codex-origami', SCORED))
    groups = cohorts(joined['rows'], parents)
    groups['E.steal_only'] = [row for row in groups['E.paired'] if row['edit_id'] == 'ws_SQ']
    require({row['id'] for row in groups['E.steal_only']} == {'mbc1f81d0d0', 'mcf75b74273', 'm01683b15b5'},
            'not incremental stealing')
    require(section['panels'].keys() == PANELS, 'wrong panels')
    for name in sorted(PANELS):
        rows = groups[name]
        require(all(row['family'] != 'kernel_substitution' for row in rows), 'substitution')
        arms = {}
        stock = statistics(rows, name, 'stock')[0]['problem_error']
        for method in sorted(METHODS):
            arms[method], support = verify_arm(rows, name, method, stock)
        expected = dict(arms=arms, count=len(rows), problems=support['problems'], kernels=support['known_uids'],
                        with_floor=support['floors'], sign_resolved=support['sign']['count'],
                        magnitude_resolved=support['magnitude']['count'])
        check(section['panels'][name], expected, name)
        print(name, len(rows), 'all vs zero', *(round(arms[method]['problem_error'], 6) for method in ('all', 'zero')),
              'UID gap CI', arms['all']['uid_gap_ci'])
    print(len(PANELS), 'panels', len(PANELS) * len(METHODS), 'arms')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default=REVIEWED)
    audit(published('codex-origami-ext', parser.parse_args().revision))

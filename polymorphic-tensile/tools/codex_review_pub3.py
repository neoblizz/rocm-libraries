#!/usr/bin/env python3
"""Usage: codex_review_pub3.py MAG_REV SERVICE_REV — audit immutable milestones, not wall-clock execution."""

import argparse
from hashlib import sha256
import subprocess

from codex_review_disjoint import HISTORY
from codex_review_graphrows import ROOT, Snapshot
from codex_review_queue import require


MAGNITUDE = (
    ('data/graph_mag_idset_gfx1201.csv',),
    ('data/graph_mag_probe_gfx1201.csv', 'graph/edits/graph-mag-id-frozen.json'),
    ('data/graph_mag_idset_amendments.csv',),
    ('graph/eval/graph-mag-identification.json',),
    ('data/graph_mag_id_cells_gfx1201.csv', 'graph/eval/graph-mag-id-blind.json', 'graph/graph-mag-constants.json'),
    ('graph/edits/graph-mag-heldout-frozen.json', 'graph/eval/graph-mag-predictions.json',
     'graph/eval/graph-mag-predictions.csv', 'graph/eval/graph-mag-predictions.csv.sha256'),
    ('graph/eval/graph-mag-scoreboard.json',),
    ('graph/eval/graph-mag-lopo-supplement.json',),
)
SERVICE = (
    ('prior.csv', 'prior.json'), ('gate.txt',), ('measure.txt',),
    ('service.txt', 'identification.json', 'identified.csv', 'identified.json'),
    ('scored.csv', 'scores.csv'), ('dispatch.csv', 'dispatch-summary.csv'), ('common-roster.csv',),
    ('exposure.csv', 'split-bounds.csv'), ('peer-rows.csv', 'peer-scores.csv'), ('recovery.csv',),
)
ARCHIVE = ('graph/measurements.csv', 'graph/eval/predictions.csv', 'graph/codex/measurements.csv',
           'graph/codex/p3-replay.csv', 'graph/codex/v3-prices.csv')


def changes(snapshot, paths):
    payload = subprocess.check_output(['git', 'log', '--full-history', '-m', '--no-renames', '--format=%H',
                                       '--name-status', f'{HISTORY}..{snapshot.rev}', '--',
                                       *('polymorphic-tensile/' + path for path in paths)], cwd=ROOT, text=True)
    return [line for line in payload.splitlines() if line]


def introduced(snapshot, path):
    history = changes(snapshot, [path])
    require(len(history) == 2 and history[1] == 'A\tpolymorphic-tensile/' + path, ('missing or mutable', path))
    return Snapshot(history[0])


def before(left, right):
    require(left.rev != right.rev, ('not strictly earlier', left.rev))
    subprocess.run(['git', 'merge-base', '--is-ancestor', left.rev, right.rev], cwd=ROOT, check=True)


def chain(snapshot, prefix, groups, expected):
    previous = Snapshot(HISTORY)
    before(previous, snapshot)
    require(not changes(snapshot, ARCHIVE), 'historical observation or price modified')
    checksums = {}
    for group in groups:
        publication = introduced(snapshot, prefix + group[0])
        before(previous, publication)
        for name in group:
            path = prefix + name
            require(path not in checksums and introduced(snapshot, path).rev == publication.rev, path)
            blob = subprocess.check_output(['git', 'cat-file', 'blob', f'{snapshot.rev}:polymorphic-tensile/{path}'],
                                           cwd=ROOT)
            checksums[path] = sha256(blob).hexdigest()
        print(publication.rev[:11], *group)
        previous = publication
    inventory = ''.join(f'{checksums[path]}  {path}\n' for path in sorted(checksums))
    require(sha256(inventory.encode()).hexdigest() == expected, 'publication content changed')
    print('immutable blobs', len(checksums), 'manifest', expected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('magnitude')
    parser.add_argument('service')
    args = parser.parse_args()
    chain(Snapshot(args.magnitude), '', MAGNITUDE, 'bc38a4689a4ad44ad8a43081fe016948a7b19a0dc1ba2f9c2ca05ca834cda158')
    chain(Snapshot(args.service), 'graph/codex-2/', SERVICE, '37c615736909f065e2cf32c6eb503001b7a1f597c26b904f2bbbd04a3a8034d0')

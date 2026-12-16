#!/usr/bin/env python3
"""Usage: codex_review_pub3.py MAG_REV SERVICE_REV [--extended] [--guide] — publication order and replay pins."""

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
EXTENSIONS = (
    ('data/graph_mag_split_set_gfx1201.csv', 'data/graph_mag_split_probe_gfx1201.csv',
     'graph/edits/graph-mag-split-frozen.json'),
    ('data/graph_mag_split_raw_manifest.txt',),
    ('graph/graph-mag-split-constants.json', 'graph/edits/graph-mag-split-heldout-frozen.json',
     'graph/eval/graph-mag-split-heldout.csv', 'graph/eval/graph-mag-split-heldout.csv.sha256',
     *(f'data/graph_mag_split_cells{mode}_gfx1201.csv{suffix}' for mode in ('', '_log', '_median', '_s2')
       for suffix in ('', '.json')),
     *(f'graph/eval/graph-mag-split-score{mode}.json' for mode in ('', '-log', '-median', '-s2'))),
    ('graph/eval/graph-mag-split-composite.json',),
    ('data/graph_mag_sk_idset_gfx942.csv', 'graph/edits/graph-mag-sk-frozen.json'),
    ('graph/eval/graph-mag-split-lowo-folds.json', 'graph/eval/graph-mag-split-choice-check.json'),
    ('data/graph_mag_sk_cells_gfx942.csv', 'data/graph_mag_sk_raw_manifest.txt', 'graph/graph-mag-sk-constants.json',
     'graph/eval/graph-mag-sk-lopo-folds.json', 'graph/eval/graph-mag-sk-disjoint-recheck.json'),
    ('graph/edits/graph-mag-sk-heldout-frozen.json', 'graph/eval/graph-mag-sk-predictions.csv',
     'graph/eval/graph-mag-sk-predictions.csv.sha256'),
    ('graph/eval/graph-mag-sk-scoreboard.json',),
)
ARCHIVE = ('graph/measurements.csv', 'graph/eval/predictions.csv', 'graph/codex/measurements.csv',
           'graph/codex/p3-replay.csv', 'graph/codex/v3-prices.csv')
GUIDE = (
    ('d2d1e99a1d7', 'graph/edits/graph-mag-id-frozen.json', 'd6ae55fd911618444ca7abc812b4f2077fbebf5a857c8dc6f2f61d9f3abc6c2b'),
    ('4c85216db80', 'graph/eval/graph-mag-patterns.json', '88d57818aa093a5b732ed3a5db57537713b30c359cf1aeee9e5b10a9262f88a4'),
    ('46a7d98a2c9', 'graph/eval/graph-mag-lopo-supplement.json', '17c998f421fa597878f3c7938fff48bb6d9aa5af149803f8a4a8efc0fb37a561'),
    ('7681cdafd90', 'notes/graph-mag.md', '6dddd80c8e525b1e68137408aea1096621cb2a23fc6298d77ac32e7f4ace117f'),
    ('633e770ca98', 'tools/graph_mag_sk.py', '58c3d4ed77fd11c0413ceb7add7dea249d3bba67586125d8694ccd5a3a06877c'),
    ('908344ac276', 'tools/graph_mag_patterns.py', '7ec5f5af48e9a1f8431bf594f0eecec240e358c007dd9243f4df5366abd6d5f1'),
)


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


def guide(snapshot):
    previous = Snapshot(HISTORY)
    for original, path, expected in GUIDE:
        name = 'polymorphic-tensile/' + path
        revisions = subprocess.check_output(['git', 'log', '--no-merges', '--no-renames', '--diff-filter=AM',
                                             '--format=%H', f'{HISTORY}..{snapshot.rev}', '--', name],
                                            cwd=ROOT, text=True).splitlines()
        matches = [rev for rev in revisions if sha256(subprocess.check_output(
            ['git', 'cat-file', 'blob', f'{rev}:{name}'], cwd=ROOT)).hexdigest() == expected]
        require(len(matches) == 1, (original, path, 'missing or ambiguous replay anchor'))
        current = Snapshot(matches[0])
        before(previous, current)
        print('guide', original, '->', current.rev[:11], path)
        previous = current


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


def extensions(snapshot):
    before(introduced(snapshot, MAGNITUDE[-1][0]), introduced(snapshot, EXTENSIONS[0][0]))
    chain(snapshot, '', EXTENSIONS, '0b7cbec80cbb01ccfaaf259135823eccf190c2cf574c613068fa421014ab256d')
    report = 'graph/eval/graph-mag-split-heldout-score.json'
    corrected, change, original, addition = changes(snapshot, [report])
    require(change == 'M\tpolymorphic-tensile/' + report and addition == 'A\tpolymorphic-tensile/' + report,
            'unexpected report history')
    require(introduced(snapshot, EXTENSIONS[3][0]).rev == original, 'report order')
    before(introduced(snapshot, EXTENSIONS[-1][0]), Snapshot(corrected))
    for revision, expected in ((original, '756dbc0dc1e07163cd6ea0f468efc248323670696847fb502c0ee893679ab098'),
                               (corrected, '8aa9f3d827a095c3c183ef0f3d16c5344ed6ed6ecced566dd236f0d7332d82ec')):
        require(sha256(Snapshot(revision).text(report).encode()).hexdigest() == expected, 'report drift')
    print('R47 historical -> corrected score', original[:11], corrected[:11])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('magnitude')
    parser.add_argument('service')
    parser.add_argument('--extended', action='store_true')
    parser.add_argument('--guide', action='store_true')
    args = parser.parse_args()
    chain(Snapshot(args.magnitude), '', MAGNITUDE, 'bc38a4689a4ad44ad8a43081fe016948a7b19a0dc1ba2f9c2ca05ca834cda158')
    chain(Snapshot(args.service), 'graph/codex-2/', SERVICE, '37c615736909f065e2cf32c6eb503001b7a1f597c26b904f2bbbd04a3a8034d0')
    if args.extended:
        extensions(Snapshot(args.magnitude))
    if args.guide:
        guide(Snapshot(args.magnitude))

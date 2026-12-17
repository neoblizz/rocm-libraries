#!/usr/bin/env python3
"""Usage: codex_review_holdout4.py MAG_REV [--faults [--diagnose]] — frozen E and incoming ID gate."""

import argparse
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256

from codex_review_corev3 import identifiers
from codex_review_graphrows import exact
from codex_review_mag import digest
from codex_review_mag_guard import reader
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_support4 import archive, collisions, id_sets, keys, roster, training


FREEZE = 'ebf1d9b8718949d09d4010f5a3eb5bd6ce12ceb9'
SPLIT = 'graph/eval/graph-mag2-split.csv'
SUMMARY = 'graph/eval/graph-mag2-split.json'
LOCK = '12fc3ff3159a65500f0572dd3e1a9e68332bfd1546bb399a47a5361739f45110'
SOURCES = ('graph/measurements.csv', 'graph/eval/graph-mag-predictions.csv',
           'data/graph_mag_idset_gfx1201.csv', 'data/graph_mag_probe_gfx1201.csv',
           'data/graph_mag_split_set_gfx1201.csv', 'data/graph_mag_split_probe_gfx1201.csv',
           'data/graph_mag_sk_idset_gfx942.csv')
DESIGN = {('gfx1201', '4096', '128', '14336'), ('gfx1201', '3584', '128', '18944')}
K12 = ('gfx942', 'fp8', '16', '64', '16')
WIDTH = {'bf16': 2, 'f16': 2, 'fp8': 1, 'bf8': 1, 'f32': 4, 'f64': 8, 'i8': 1}


def zone(row):
    if row['arch'] != 'gfx1201':
        return '', ''
    left = WIDTH[row['dtype']]
    right = WIDTH[row['dtypeB'] or row['dtype']]
    destination = int(row['bpe_d'] or (4 if left == 1 else 2))
    height, width, depth, batch = map(int, row['problem'][1:])
    size = batch * ((height * left + width * right) * depth + height * width * destination)
    return f'{size / 2**20:.1f}', 'DRAM' if size > 64 * 2**20 else 'MALL'


def holdout(target):
    base = archive()
    require(ancestor(FREEZE, target.rev) and digest(target, SPLIT) == LOCK, 'E drift')
    require(all(target.text(path) == base.text(path) for path in SOURCES), 'source changed')
    records, eligible = roster(base)
    plans = id_sets(base)
    pool = set().union(*(plans[label] for label in ('camp-plan', 'split', 'stream')))
    shared = collisions(eligible, dict(enumerate(pool)))
    require(len(shared) == 578, 'earlier ID collisions')
    expected = {mid: row for mid, row in eligible.items() if mid not in shared and row['problem'][:4] not in DESIGN}
    split = identifiers(target, 'eval/graph-mag2-split')
    require(len(expected) == 305 and list(expected) == list(split), 'split order or identities')
    fields = 'case edit_id family arch dtype dtypeB M N K batch MT0 MT1 DU solution rho_band token_band k_band'.split()
    for mid, row in expected.items():
        size, tier = zone(row)
        pin = '|'.join((row['arch'], row['dtype'], row['solution'])) if row['solution'] else ''
        exact(split[mid], **{field: row[field] for field in fields}, ws_mib=size, tier=tier,
              problem='|'.join(row['problem']), macro_key='|'.join(keys(row).tile), solution_key=pin)
        require(set(split[mid]) == set(fields) | {'mid', 'problem', 'macro_key', 'solution_key', 'ws_mib', 'tier'},
                'unexpected field in structure-only file')
    return records, expected, {eligible[mid]['problem'] for mid in shared}


def exposure(target):
    records, rows, spill = holdout(target)
    print('E', len(rows), 'problems', len({row['problem'] for row in rows.values()}),
          'tiers', dict(Counter(zone(row)[1] or row['arch'] for row in rows.values())))
    print('no index', sum(not row['solution'] for row in rows.values()),
          'null failed', sum('null_failed' in row['tags'] for row in rows.values()),
          'other edits of ID-matched problems', sum(row['problem'] in spill for row in rows.values()))
    old = {}
    for family, fit in training(archive(), records).items():
        old.update(collisions({mid: row for mid, row in rows.items() if row['family'] == family},
                              {row['mid']: keys(row) for row in fit}))
    print('legacy LOCO exposure', len(old), 'by pin', sum(bool(index) for tile, index in old.values()))
    witnesses = [mid for mid, row in rows.items() if keys(row).tile == K12]
    require(not any(row['solution'] == '10424' for row in rows.values()), 'R collision')
    remaining = {row['problem'] for mid, row in rows.items() if mid not in witnesses}
    print('K12', *witnesses, 'other rows/problems', len(rows) - len(witnesses), len(remaining))


@contextmanager
def replaced(path, damaged):
    content = path.read_bytes()
    require(damaged != content, 'inert mutation')
    try:
        path.write_bytes(damaged)
        yield
    finally:
        path.write_bytes(content)


def gate(target, diagnose):
    with reader(target, ('graph_core', 'graph_mag2_split'), (*SOURCES, SPLIT, SUMMARY)) as (peer, root):
        clean = peer.build()
        require(clean == (target.text(SPLIT), target.text(SUMMARY)), 'positive regeneration')
        require(peer.e_kernel(*K12) and not peer.e_kernel('gfx1201', 'f16', 96, 128, 64, 10424), 'positive gate')
        refused, accepted = [], []

        def exercise(name, function, path, payload):
            with replaced(root / path, payload):
                try:
                    result = function()
                except (peer.Refused, ValueError):
                    refused.append(name)
                else:
                    if result is False or (isinstance(result, tuple) and result != clean):
                        accepted.append(name)
                    else:
                        refused.append(name + ':unaffected')

        lines = (root / SPLIT).read_bytes().splitlines(keepends=True)
        no_peer = b''.join(line for line in lines if b'gfx942|fp8|16|64|16,' not in line)
        for label, payload in [('no-K12', no_peer), ('header', lines[0]), ('empty', b'')]:
            exercise(label, lambda: peer.e_kernel(*K12), SPLIT, payload)
        for path in (SOURCES[3], SOURCES[5], SOURCES[6]):
            content = (root / path).read_bytes().splitlines(keepends=True)
            exercise(path.split('/')[-1], peer.build, path, content[0])
        require(sha256((root / SPLIT).read_bytes()).hexdigest() == LOCK and peer.build() == clean,
                'positive control not restored')
        print('corrupt gate or build changed admission', len(accepted), 'of', len(accepted) + len(refused),
              accepted, 'unchanged/blocked', refused)
        require(diagnose or not accepted, 'fail-open admission')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--faults', action='store_true', help='import the specified trusted peer revision')
    parser.add_argument('--diagnose', action='store_true', help='print historical failures without requiring closure')
    args = parser.parse_args()
    snapshot = published('graph-mag-2', args.revision)
    exposure(snapshot)
    if args.faults:
        gate(snapshot, args.diagnose)

#!/usr/bin/env python3
"""Usage: codex_review_provenance4.py MECH_REV [--archive DIR] — CPU verification against earlier P3 copies."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from codex_review_graphrows import exact
from codex_review_id4 import DIRECTORY, IDS, near
from codex_review_library import unique
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_real3 import analyze, build, check942v5, inputs
from codex_review_support4 import archive
from codex_review_transfer4 import RECEIPT, REPLAY, cite


PREVIOUS = Path.home() / 'pt-data/codex-review-2'
ARMS = ('inc', 'sk3')


def copied(root):
    panel = root / 'r22'
    bindings = build(root / 'r54/ids942.csv', 942)
    current = root / 'r48/remote942'
    samples = check942v5(panel, current, root / 'r42/remote942', inputs(panel, 942), bindings)
    files = {'commands': panel / 'panel/cells942.txt'}
    for part, cells in [('v5a', (8, 11)), ('v5b', (14, 15, 19, 22)), ('v5c', (26,))]:
        for name in ('meta.csv', 'timing.csv', *(f'logs/cell{cell}.log' for cell in cells)):
            files[part + '/' + name] = current / part / name
    return bindings, samples, {key: sha256(path.read_bytes()).hexdigest() for key, path in files.items()}


def identities(compiled, cell, item):
    for arm in ARMS:
        identity = compiled[cell][arm]
        require((item[arm + '_index'], item[arm + '_uid']) == (identity['index'], identity['uid']),
                ('wrong compiled identity', cell, arm))


def audit(snapshot, root):
    base = archive()
    source = published('codex-mech', REPLAY)
    require(source.text(RECEIPT) == snapshot.text(RECEIPT), 'retrospective receipt changed')
    published_raw = json.loads(source.text(RECEIPT), object_pairs_hook=unique)
    report = published_raw['transfer']
    compiled, samples, checks = copied(root)
    require(checks == report['sha256'], 'P3 hashes do not match earlier copies')
    trials = cite(base, 'data/feature_enable_p3_measured_gfx942.csv', 'cell', 'arm')
    archive_rows = cite(base, 'data/graph_mag_sk_idset_gfx942.csv', 'cell')
    labels, seen = Counter(), set()
    for key, record in published_raw['stream']['cells'].items():
        cell = int(archive_rows[key,]['src_cell'])
        identities(compiled, cell, record)
        if record['validated']:
            seen.add(cell)
    for key, record in report['cells'].items():
        cell = int(key)
        identities(compiled, cell, record)
        require(record['validated'] is True and record['admitted_slots'] == 24, 'unvalidated transfer')
        for arm in ARMS:
            require(samples[cell][arm] == record[arm + '_us'], ('P3 repeat mismatch', key, arm))
        trial = trials[key, 'sk3']
        stats = analyze(samples[cell])['inc', 'sk3']
        exact(trial, inc_valid='pass', edit_valid='pass', blocks=6, n_inc=12, n_edit=12,
              inc_mean_us=round(stats['inc_mean_us'], 3), edit_mean_us=round(stats['edit_mean_us'], 3),
              aa_noise_maxabs=round(stats['aa_noise_maxabs'], 4), edit_null_maxabs=round(stats['edit_noise'], 4),
              floor_used=round(stats['floor_used'], 4), guard_floor=round(stats['both_floor'], 4),
              meas_delta_mean=round(stats['meas_delta_mean'], 4),
              block_deltas=' '.join(f'{value:+.4f}' for value in stats['blocks']))
        labels['same test kernel'] += int(cell in seen)
        labels['edit increases floor'] += int(stats['both_floor'] > stats['floor_used'])
        labels['guard floor >5%'] += int(stats['both_floor'] > .05)
        if stats['both_floor'] > .05:
            print(key, trial['ref'], 'both floor %.4f' % stats['both_floor'])
    print('P3 matched archive hashes', len(checks), 'raw paired slots', len(report['cells']) * 24, dict(labels))
    assembly = json.loads(snapshot.text(DIRECTORY + 'assembly.json'), object_pairs_hook=unique)
    for index, arm in enumerate(ARMS):
        pin = compiled[12][arm]
        near(pin, dict(index=str(32 + index), uid=IDS[index]))
        require(sha256(pin['kernel'].encode()).hexdigest() == assembly['symbol_sha256'][index], 'K12 symbol')
    require(12 not in seen and '12' not in report['cells'], 'ID contamination')
    print('compiled identities: 30 SK geometries, 7 P3 transfers, both K12 ID symbols')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--archive', type=Path, default=PREVIOUS)
    args = parser.parse_args()
    audit(published('codex-mech', args.revision), args.archive)

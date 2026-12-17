#!/usr/bin/env python3
"""Usage: codex_review_identity4.py MAG_REV MECH_REV [--library DIR] — reference mapping, no dispatch."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from codex_review_graphrows import exact
from codex_review_holdout4 import holdout
from codex_review_library import encoded
from codex_review_local4 import SYMBOL, UID
from codex_review_mag_raw import TYPES
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_r2pins import metadata, unpack
from codex_review_support4 import archive, id_sets


LIBRARY = Path.home() / 'pt-build/gfx1201/release/Tensile/library/gfx1201'
INDEX = 'TensileLiteLibrary_lazy_gfx1201_Mapping.dat.zlib'
REVERSE = 'TensileLiteLibrary_lazy_gfx1201_UidMapping.dat.zlib'
LABELS = TYPES | {'Float8': 'fp8'}
TABLES = 'fbb8fb406819846452dbf41a270f4d62124e3c0f22d9e2f50b2b2e9d8e74cc9b'


def resolve(directory, pins, gate):
    mapping = unpack(directory / INDEX)
    tables = {mapping[max(start for start in mapping if start <= pin)] + '.dat.zlib' for pin in pins}
    hashes = {name: sha256((directory / name).read_bytes()).hexdigest() for name in tables | {INDEX, REVERSE}}
    objects = dict(line.split()[1:] for line in gate if line.startswith('OBJECT '))
    require({INDEX, REVERSE} < hashes.keys() & objects.keys() and all(
        hashes[name] == objects[name] for name in hashes.keys() & objects.keys()), 'wrong reference release')
    raw = ''.join(f'{name} {digest}\n' for name, digest in sorted(hashes.items())).encode()
    require(len(hashes) == 8 and sha256(raw).hexdigest() == TABLES, 'changed mapping or solutions')
    print('compressed tables including indices', len(hashes), sha256(raw).hexdigest())
    selected = metadata(directory, pins)
    require(len({record['solutionUid'] for record in selected.values()}) == len(pins), 'UID collisions')
    return selected


def geometry(record):
    mapping = record['sizeMapping']
    return dict(MT0=mapping['macroTile'][0], MT1=mapping['macroTile'][1], DU=mapping['depthU'])


def matching(rows, records):
    custom = Counter()
    for row in rows:
        reference = records[int(row['solution'])]
        problem = reference['problemType']
        exact(row, dtype=LABELS[problem['aType']], transA='T' if problem['transA'] else 'N',
              transB='T' if problem['transB'] else 'N')
        if 'non_tensile_kernel' in row['tags']:
            require(reference['kernelName'].startswith('wvSplitK_'), 'unexpected custom kernel')
            exact(row, solution=10793, MT0=1, MT1=1, DU=1, SU=0)
            custom[row['solution']] += 1
        else:
            exact(row, **geometry(reference))
    return custom


def audit(mag, mech, directory):
    base = archive()
    _, held, _ = holdout(mag)
    local = [row for row in held.values() if row['arch'] == 'gfx1201']
    resolved = [row for row in local if row['solution']]
    probes = [row for suffix in ('probe', 'split_probe')
              for row in base.csv('data/graph_mag_' + suffix + '_gfx1201.csv').values()]
    evaluation = {int(row['solution']) for row in resolved}
    training = {int(item.pin[1]) for roster in id_sets(base).values() for item in roster if item.pin}
    require(len(resolved) == 166 and len(evaluation) == 17 and len(training) == 39
            and not evaluation & training, 'E/reference intersection')
    records = resolve(directory, evaluation | training, mech.text('graph/codex-mech/gate.txt').splitlines())
    require(str(records[10424]['solutionUid']) == UID and
            sha256(records[10424]['kernelName'].encode()).hexdigest() == SYMBOL, 'R binding mismatch')
    print('R reference UID', encoded(records[10424]['solutionUid']))
    for probe in probes:
        record = records[int(probe['pin'])]
        exact(probe, kernel=record['kernelName'], **geometry(record))
    aliases = defaultdict(list)
    for pin, record in records.items():
        aliases[record['kernelName']].append(pin)
    overlap = [sorted(group) for group in aliases.values() if training.intersection(group)
               and evaluation.intersection(group)]
    print('reference records, unique symbols, aliases, cross-screen', len(records), len(aliases),
          sorted(sorted(group) for group in aliases.values() if len(group) > 1), overlap)
    require(not overlap and len(probes) == 115, 'shared compiled symbol or probe drift')
    custom = matching(resolved, records)
    print('local E with reference', Counter(row['selection'] for row in resolved), 'custom', dict(custom))
    missing = [row for row in held.values() if not row['solution']]
    require(len(missing) == 87 and all(row['arch'] == 'gfx1201' and row['selection'] == 'heuristic'
            for row in missing), 'unknown incumbent scope')
    print('without index', Counter(row['source'].split(':')[0].split('/')[-1] for row in missing))
    print('proxy', sum(row['noise_kind'].startswith('proxy:') for row in missing))
    require(all(row['noise_pct'] == '4.35' for row in missing if row['edit_id'] == 'e2_su0'), 'E2 drift')
    receipt = json.loads(mech.text('graph/codex-mech/replay.json'))['split']['cells']
    for entry in receipt.values():
        solution = records[entry['index']]
        require(entry['uid'] == encoded(solution['solutionUid']) and
                entry['symbol'] == sha256(solution['kernelName'].encode()).hexdigest(), 'split replay drift')
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('mech')
    parser.add_argument('--library', type=Path, default=LIBRARY)
    args = parser.parse_args()
    audit(published('graph-mag-2', args.mag), published('codex-mech', args.mech), args.library)

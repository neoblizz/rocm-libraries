#!/usr/bin/env python3
"""Usage: codex_review_sktrials4.py MAG_REV [--raw] — M3 provenance, slot and validation replay."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_graphrows import exact
from codex_review_id4 import timeline
from codex_review_library import unique
from codex_review_mag import digest
from codex_review_phase3 import keyed
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_skplan4 import FREEZE, stage
from codex_review_skprobe3 import PLAN as OLD_PLAN, SOURCE, descriptions, identity, load_runner, probe, table
from codex_review_sktime3 import CELLS as OLD_CELLS, reduce_cell, slots


RESULT = 'cadbe20211f'
EFREEZE = 'f2a9605eb73'
TOOL = 'tools/graph_mag2_sk.py'
MANIFEST = 'data/graph_mag2_sk_raw_manifest.txt'
CELLS = 'data/graph_mag2_sk_cells_gfx942.csv'
PARAMS = 'graph/graph-mag2-sk-constants.json'
EPRICES = 'graph/eval/graph-mag2-sk-e-predictions.csv'
LOCKS = {MANIFEST: 'ff4e8f60624b99a7c81ef7c033d6ac9569a3a37c44a56dfab3b595be6dc5aec3',
         CELLS: '95bce63d123f983d385577af07f0f57a636dfe2c7a4d28bd39530844e0e42978',
         PARAMS: 'f8af43bf9200e4d3c5e9d2602d5985f4f549de59169893120590d70b7debf4a3',
         EPRICES: '44fe51c55cc166f97a994875bf83d0e5766c2d5669f8a8914ec0d92ce5035291'}


def provenance(target):
    timeline(target, ((RESULT, (CELLS, MANIFEST, PARAMS)), (EFREEZE, (EPRICES, EPRICES + '.sha256'))), start=FREEZE)
    for path, lock in LOCKS.items():
        require(digest(target, path) == lock, ('M3 drift', path))
    require(target.text(EPRICES + '.sha256') == LOCKS[EPRICES] + '  ' + Path(EPRICES).name + '\n', 'E lock')
    params = json.loads(target.text(PARAMS), object_pairs_hook=unique)
    parent = published('graph-mag-2', params['model_commit'])
    snapshot = published('graph-mag-2', RESULT)
    require(ancestor(parent.rev, snapshot.rev), 'fit parent')
    for item in params['inputs'].values():
        path, expected = item['path'], item['sha256']
        if path == TOOL:
            old, new = digest(parent, path), digest(snapshot, path)
            run = snapshot.text(path).replace(f'CONST2_SHA = "{LOCKS[PARAMS]}"', 'CONST2_SHA = None')
            require(sha256(run.encode()).hexdigest() == expected, 'unexplained fit source')
            print('fitter SHA-256 parent, saved, recorded (reproduced with CONST2_SHA=None):',
                  *(value[:12] for value in (old, new, expected)))
        else:
            require(digest(target, path) == expected, 'fit source')
    return params


def verify_manifest(snapshot, raw, plan):
    names = {'cells_sk2.txt'}
    for run in ('probe1', 'time1'):
        names.update((run + '.out', run + '/meta.csv', run + '/timing.csv'))
        names.update(f'{run}/logs/cell{key}.log' for key in plan)
        require({item.name for item in (raw / run / 'logs').iterdir()} == {f'cell{key}.log' for key in plan}, 'log roster')
    require(len(names) == 27 and all((raw / name).is_file() and not (raw / name).is_symlink() for name in names),
            'raw file roster')
    manifest = ''.join(f'{sha256((raw / name).read_bytes()).hexdigest()}  {name}\n' for name in sorted(names))
    require(snapshot.text(MANIFEST) == manifest, 'raw file hashes')


def trials(target, source, plan, frozen, saved, raw):
    verify_manifest(target, raw, plan)
    runner = load_runner(source)
    with TemporaryDirectory() as folder:
        root = Path(folder)
        (root / 'cells_sk.txt').symlink_to((raw / 'cells_sk2.txt').resolve())
        catalog = descriptions(runner, root, frozen, plan)
    require(not table(raw / 'probe1/timing.csv') and
            sha256((raw / 'probe1/meta.csv').read_bytes()).hexdigest() == frozen['probe_meta_sha256'], 'probe receipt')
    old = keyed([entry for entry in source.csv(SOURCE).values() if entry['arm'] == 'sk3'], 'cell')
    before, after = (keyed(table(raw / run / 'meta.csv'), 'cell') for run in ('probe1', 'time1'))
    calls = table(raw / 'time1/timing.csv')
    require(list(before) == list(after) == list(saved) and len(calls) == 240 and
            list(calls[0]) == 'cell arm block pos us iters index uid'.split(), 'partial run')
    samples = Counter(), Counter()
    bindings = {}
    for index, (key, row) in enumerate(plan.items()):
        probe_meta, run_meta = before[key,], after[key,]
        arguments, problem, names = catalog[key]
        exact(probe_meta, args=arguments, status='checked (see *_valid per arm)')
        exact(row, probe_prov=frozen['probe_prov'][0])
        bound = identity(row, probe_meta, names, old[row['src_cell'],])
        require(bindings.setdefault(row['kernel'], bound) == bound, 'pin drift')
        first, second = ((raw / run / 'logs' / f'cell{key}.log').read_text() for run in ('probe1', 'time1'))
        probe(runner, first, row, probe_meta, problem, bound, samples[0])
        split = second.index('## time ')
        probe(runner, second[:split], row, run_meta, problem, bound, samples[1], timing=True)
        series = slots(key, row, probe_meta, run_meta, calls[index*24:(index+1)*24], second[split:].splitlines())
        entry = reduce_cell(row, series)
        require(entry.keys() == saved[key,].keys(), 'cell columns')
        exact(saved[key,], **entry)
    print('27 hashes; benchmark rows in probe then repeat checks', *map(dict, samples), 'slot echoes', len(calls))


def audit(target, raw=None):
    source, design, frozen = stage(target)
    params = provenance(target)
    saved = keyed(target.csv(CELLS).values(), 'cell')
    require(list(saved) == [(key,) for key in design], 'M3 ledger')
    if raw:
        trials(target, source, design, frozen, saved, raw)
    design = {key: row for (key,), row in keyed(target.csv(OLD_PLAN).values(), 'cell').items()} | design
    actual = keyed(target.csv(OLD_CELLS).values(), 'cell') | saved
    require(len(actual) == len(design) == 40 and list(actual) == [(key,) for key in design], 'combined roster')
    skipped, high, counts = [], [], Counter()
    for key, row in design.items():
        entry = actual[key,]
        exact(entry, retained=1, n_timings=24, n_expected=24, inc_uid=row['inc_uid'], sk3_uid=row['sk3_uid'])
        valid = (row['inc_valid'], row['sk3_valid']) == ('pass', 'pass')
        if not valid:
            exact(row, inc_valid='skipped(size)', sk3_valid='skipped(size)')
            skipped.append(key)
        if float(entry['sk_null_pct']) > 5:
            high.append(key)
        counts[row['stratum'], valid] += 1
    for name, variant in params['variants'].items():
        require([str(fold['left_out']) for fold in variant['folds']] == [str(row['cell']) for row in variant['rows']]
                == list(design), ('fit roster', name))
    print('both variants, combined 40; selected', params['selected'], 'skips', skipped, 'edit null >5%', high)
    print('by stratum/pass', dict(counts))
    return params, design, actual


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--raw', nargs='?', type=Path, const=Path.home() / 'pt-data/graph-mag-2/sk')
    options = parser.parse_args()
    audit(published('graph-mag-2', options.revision), options.raw)

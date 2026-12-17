#!/usr/bin/env python3
"""Usage: codex_review_support4.py [--examples] — phase-2 exposure audit, no prices or fit."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import subprocess

from codex_review_corev3 import EXCLUDED, identifiers, sources, split, strict_json
from codex_review_graphrows import ROOT, Snapshot, exact
from codex_review_phase3 import keyed
from codex_review_queue import require


BASE = '9b1cc2fa33aaa933d486601d5818a1750bf3ccbc'


def archive():
    subprocess.run(['git', 'merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile'],
                   cwd=ROOT, check=True)
    return Snapshot(BASE)


def roster(base):
    records = identifiers(base, 'measurements')
    scores = identifiers(base, 'eval/graph-mag-predictions')
    eligible = {}
    for mid, row in records.items():
        case = row['case']
        family = 'streamk+ws' if case in ('streamk', 'work_stealing') else case
        problem = tuple(row[key] for key in ('arch', 'M', 'N', 'K', 'batch'))
        require(all(value.isdigit() and int(value) > 0 for value in problem[1:]), mid)
        ok = row['valid'] == 'yes' and not row['exclude']
        row.update(family=family, problem=problem, refs=sources(row), trainable=(
            ok and case not in EXCLUDED and 'null_failed' not in row['tags']))
        if ok:
            exact(scores[mid], family=family, problem='|'.join(problem), case=case)
            eligible[mid] = row
    require(len(records) == 1026 and len(scores) == 893 and scores.keys() == eligible.keys(), 'frame')
    return records, eligible


def training(base, records):
    info = strict_json(base, 'graph-mag-predictions')
    folds = keyed(info['folds'], 'fold')
    groups = defaultdict(dict)
    for mid, row in records.items():
        groups[row['family']][mid] = row
    result = {}
    for family, held in groups.items():
        name = 'LOCO:' + family
        fold = folds.pop((name,))
        keep, problems, references = split(records, name, held)
        fit = [row for row in keep if row['trainable']]
        require((fold['purged_same_problem'], fold['purged_shared_source']) == (problems, references), name)
        require(set(fold['arms']) == {'structure', 'anchored'} and all(
            arm['n_fit'] == len(fit) for arm in fold['arms'].values()), name)
        result[family] = fit
    require(not folds, 'unexpected fold')
    return result


@dataclass(frozen=True)
class Keys:
    tile: tuple
    pin: tuple | None


def keys(row):
    tile = tuple(row[field] for field in ('arch', 'dtype', 'MT0', 'MT1', 'DU'))
    require(all(tile) and all(value.isdigit() and int(value) > 0 for value in tile[2:]), row.get('mid'))
    pin = row['solution']
    return Keys(tile, (row['arch'], pin) if pin and row['arch'] == 'gfx1201' else None)


def id_sets(base):
    def table(name):
        return keyed(base.csv('data/graph_mag_' + name + '_gfx1201.csv').values(), 'cell_id')

    plan, probe, cells = map(table, ('idset', 'probe', 'id_cells'))
    amendments = keyed(base.csv('data/graph_mag_idset_amendments.csv').values(), 'cell_id')
    require(len(plan) == 108 and len(amendments) == 4 and plan.keys() == probe.keys() == cells.keys()
            and amendments.keys() < plan.keys() and sum(row['retained'] == '1' for row in cells.values()) == 92,
            'camp scope')
    found = defaultdict(set)
    for name, entry in plan.items():
        launch = probe[name]
        exact(launch, complete=1, args_only_stagger_differs=1)
        identity = keys(launch | dict(arch='gfx1201', dtype=entry['dtype'], solution=launch['pin']))
        found['camp-plan'].add(identity)
        if name in amendments:
            require(cells[name]['why'].startswith('amendment A1:') and cells[name]['retained'] == '0', name)
        else:
            exact(cells[name], pin=launch['pin'], **{field: entry[field] for field in ('M', 'N', 'K', 'dtype')})
            if cells[name]['retained'] == '1':
                found['camp-kept'].add(identity)
    for launch in table('split_probe').values():
        exact(launch, complete=1)
        found['split'].add(keys(launch | dict(arch='gfx1201', dtype='f16', solution=launch['pin'])))
    outcomes = Counter()
    for launch in base.csv('data/graph_mag_sk_idset_gfx942.csv').values():
        exact(launch, probe_complete=1, inc_valid=launch['sk3_valid'])
        outcomes[launch['inc_valid']] += 1
        require(launch['inc_uid'] and launch['sk3_uid'] and launch['inc_uid'] != launch['sk3_uid'], 'SK UIDs')
        found['stream'].add(keys(launch | dict(arch='gfx942', solution='')))
    require(outcomes == {'pass': 21, 'skipped(size)': 9}, 'unexpected validation roster')
    found['service'].add(Keys(('gfx1201', 'f16', '64', '64', '64'), ('gfx1201', '10613')))
    return found


def collisions(test, pool):
    by_tile, by_pin = defaultdict(set), defaultdict(set)
    for identifier, launch in pool.items():
        by_tile[launch.tile].add(identifier)
        if launch.pin is not None:
            by_pin[launch.pin].add(identifier)
    hits = {}
    for mid, row in test.items():
        identity = keys(row)
        matches = by_tile[identity.tile], by_pin[identity.pin]
        if any(matches):
            hits[mid] = matches
    return hits


def audit(examples):
    base = archive()
    records, eligible = roster(base)
    folds = training(base, records)
    ids = id_sets(base)
    blocks = {}
    for name, entities in ids.items():
        blocks[name] = collisions(eligible, dict(enumerate(entities)))
        print(name, 'tile keys', len({entry.tile for entry in entities}), 'rows', len(blocks[name]),
              'by pin', sum(bool(pin) for tile, pin in blocks[name].values()))
    external = set().union(*blocks.values())
    spill = {eligible[mid]['problem'] for mid in external}
    local = {}
    for family, fit in sorted(folds.items()):
        test = {mid: row for mid, row in eligible.items() if row['family'] == family}
        local.update(collisions(test, {row['mid']: keys(row) for row in fit}))
    for name, removed in [('camp-kept', blocks['camp-kept']), ('external', external),
                          ('whole-problem', {mid for mid, row in eligible.items() if row['problem'] in spill})]:
        candidates = eligible.keys() - removed
        overlapping = candidates & local.keys()
        safe = candidates - overlapping
        print(name, 'remaining', len(candidates), 'lack index', sum(not eligible[mid]['solution'] for mid in candidates),
              'same-fold training overlap', len(overlapping), 'by pin', sum(bool(local[mid][1]) for mid in overlapping),
              'neither', len(safe), 'problems', len({eligible[mid]['problem'] for mid in safe}))
        if name == 'external':
            print('surviving families', dict(sorted(Counter(eligible[mid]['family'] for mid in safe).items())))
            if examples:
                print('training collisions by family', dict(sorted(Counter(
                    eligible[mid]['family'] for mid in overlapping).items())))
                for mid in sorted(mid for mid in overlapping if local[mid][1] and eligible[mid]['trainable'])[:3]:
                    source = min(local[mid][1])
                    print('test/train', mid, source, 'index', eligible[mid]['solution'],
                          'problems', '|'.join(eligible[mid]['problem']), '|'.join(eligible[source]['problem']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--examples', action='store_true')
    audit(parser.parse_args().examples)

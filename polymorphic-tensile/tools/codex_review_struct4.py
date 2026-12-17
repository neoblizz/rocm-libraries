#!/usr/bin/env python3
"""Usage: codex_review_struct4.py MAG_REV [--library DIR] [--list] [--archive] [--reservations STRUCT_REV]."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import re

from codex_review_cap4 import SET as CAP
from codex_review_graphrows import exact
from codex_review_holdout4 import DESIGN, holdout
from codex_review_identity4 import LABELS, LIBRARY, geometry
from codex_review_library import encoded
from codex_review_phase3 import keyed
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_r2pins import metadata
from codex_review_support4 import Keys, archive, id_sets, keys, roster


RESERVED = '056a9856db3'
ID = (10580, 10450)
TEST = (10582, 10650, 10431, 10433, 10501, 10642, 10536, 10542, 10457, 10429, 10495)


@dataclass(frozen=True)
class Exposure:
    group: str
    label: str
    identity: Keys
    problem: tuple
    uid: str = ''
    kernel: str = ''


def shape(row, arch):
    dims = tuple(row[field] for field in ('M', 'N', 'K')) + (row.get('batch', '1'),)
    require(all(value.isdigit() and int(value) > 0 for value in dims), 'invalid shape')
    return (arch, *dims)


def probes(source, label, plans, launches):
    design, actual = [keyed(source.csv(f'data/{name}_gfx1201.csv').values(), 'cell_id') for name in (plans, launches)]
    require(design.keys() == actual.keys(), label)
    for index, plan in design.items():
        probe = actual[index]
        exact(probe, complete=1)
        pin = probe['pin']
        require(pin.isdigit() and probe['kernel'], 'no physical identity')
        identity = keys(probe | dict(arch='gfx1201', solution=pin, dtype=plan['dtype']))
        group = label
        if label == 'M2':
            require(probe['admitted'] in ('0', '1'), 'M2 role')
            group = label if probe['admitted'] == '1' else 'M2-probe-only'
        yield Exposure(group, index[0], identity, shape(plan, 'gfx1201'), kernel=probe['kernel'])


def stream(source, group, prefix):
    cells = keyed(source.csv(f'data/{prefix}_sk_idset_gfx942.csv').values(), 'cell')
    for index, row in cells.items():
        exact(row, probe_complete=1)
        require(row['inc_uid'].startswith('0u') and row['inc_uid'] != row['sk3_uid'], 'invalid incumbent UID')
        yield Exposure(group, index[0], keys(row | dict(arch='gfx942', solution='')),
                       shape(row, 'gfx942'), row['inc_uid'])


def pool(target):
    base = archive()
    legacy = id_sets(base)
    rows = [*probes(base, 'camp-plan', 'graph_mag_idset', 'graph_mag_probe'),
            *probes(base, 'split', 'graph_mag_split_set', 'graph_mag_split_probe'),
            *stream(base, 'stream', 'graph_mag'),
            *probes(target, 'M1', 'graph_mag2_m1_set', 'graph_mag2_m1_probe'),
            *probes(target, 'M2', 'graph_mag2_m2_set', 'graph_mag2_m2_probe'),
            *stream(target, 'M3', 'graph_mag2')]
    for label in ('camp-plan', 'split', 'stream'):
        require({row.identity for row in rows if row.group == label} == legacy[label], 'legacy frame drift')
    for row in target.csv(CAP).values():
        exact(row, solution_index=10555, a_type='f16_r')
        problem = shape(dict(M=row['N_out'], N=row['tokens'], K=row['K']), 'gfx1201')
        identity = Keys(('gfx1201', 'f16', '128', '256', '32'), ('gfx1201', '10555'))
        rows.append(Exposure('M4-observed', row['name'], identity, problem, '0uR2wNK3i2jU'))
    _, held, _ = holdout(target)
    rows.extend(Exposure('E', mid, keys(row), row['problem']) for mid, row in held.items())
    require(len({(row.group, row.label) for row in rows}) == len(rows), 'duplicate reservation')
    counts = Counter(row.group for row in rows)
    for group, expected in [('M1', 22), ('M2', 11), ('M2-probe-only', 5), ('M3', 10), ('M4-observed', 3), ('E', 305)]:
        require(counts[group] == expected, ('frame coverage', group, counts[group]))
    return rows


def resolve(rows, directory):
    pins = {int(item.identity.pin[1]) for item in rows if item.identity.pin}
    records = metadata(directory, pins)
    by_pin = {}
    for item in rows:
        if not item.identity.pin:
            continue
        pin = int(item.identity.pin[1])
        record = records[pin]
        uid = encoded(record['solutionUid'])
        require(not item.uid or item.uid == uid, (item.group, pin, 'uid mismatch'))
        require(not item.kernel or item.kernel == record['kernelName'], (item.group, pin, 'symbol mismatch'))
        if pin != 10793:
            expected = ('gfx1201', LABELS[record['problemType']['aType']], *map(str, geometry(record).values()))
            require(item.identity.tile == expected, (item.group, pin, 'metadata mismatch'))
        by_pin[item.identity.pin] = uid
    require(len(set(by_pin.values())) == len(pins), 'aliased reference UID')
    print('local reference pins with unique reverse UID mappings', len(pins))
    return by_pin


def matches(query, rows, mapping):
    found = defaultdict(set)
    for item in rows:
        if query.identity.tile == item.identity.tile:
            found[item.group].add('tile')
        if query.identity.pin and query.identity.pin == item.identity.pin:
            found[item.group].add('pin')
        if query.uid and query.uid == (item.uid or mapping.get(item.identity.pin)):
            found[item.group].add('uid')
        if query.problem and query.problem == item.problem:
            found[item.group].add('problem')
    return found


def summarize(rows, listing):
    held = [row for row in rows if row.group == 'E']
    earlier = [row for row in rows if row.group in ('camp-plan', 'split', 'stream')]
    for label in sorted({row.group for row in rows}):
        group = [row for row in rows if row.group == label]
        pins = {row.identity.pin[1] for row in group if row.identity.pin}
        tiles = {row.identity.tile for row in group}
        overlap = []
        for sample in (earlier, held):
            overlap.append(sum(any(hits - {'problem'} for hits in matches(row, sample, {}).values()) for row in group))
        print(label, 'attempts, pins, tiles, problems', len(group), len(pins), len(tiles),
              len({row.problem for row in group}), 'legacy/E exposure', *overlap)
        if listing:
            print('pins', ','.join(sorted(pins, key=int)))
            print('tiles', ','.join('|'.join(tile) for tile in sorted(tiles)))


def archived(rows):
    _, historical = roster(archive())
    remaining = {mid: Exposure('history', mid, keys(row), row['problem']) for mid, row in historical.items()}
    for label, groups in [('new ID', ('M1', 'M2', 'M3')), ('legacy ID', ('camp-plan', 'split', 'stream')),
                          ('unused probes', ('M2-probe-only',)), ('seen M4', ('M4-observed',)), ('published E', ('E',))]:
        subset = [item for item in rows if item.group in groups]
        exposure = {mid: matches(item, subset, {}) for mid, item in remaining.items()}
        hit = {mid for mid, results in exposure.items() if any(match - {'problem'} for match in results.values())}
        if label == 'published E':
            direct = {row.label for row in subset}
            require(remaining.keys() & direct <= hit and len(hit - direct) == 10 and
                    all(remaining[mid].problem[:4] in DESIGN for mid in hit - direct), 'E exposure')
            print('published E direct', len(remaining.keys() & direct), 'additional aliases', len(hit - direct))
        remaining = {mid: item for mid, item in remaining.items() if mid not in hit}
        print('less', label, len(hit), 'remaining rows/problems', len(remaining), len({item.problem for item in remaining.values()}),
              'index not numeric', sum(not historical[mid]['solution'].isdigit() for mid in remaining),
              'problem spill', sum(any('problem' in causes for causes in exposure[mid].values()) for mid in remaining))
    require(not remaining, 'unaccounted historical rows')


def reservations(source, rows, directory):
    first = published('codex-struct', RESERVED)
    require(ancestor(first.rev, source.rev), 'missing reservation')
    line, = [line for line in first.text('sessions/codex-struct/STATUS.md').splitlines() if 'To graph-mag-2:' in line]
    require(tuple(map(int, re.findall(r'\b\d{5}\b', line))) == ID + TEST, 'changed reserved scope')
    mapping = resolve(rows, directory)
    records = metadata(directory, set(ID + TEST))
    require(len({entry['solutionUid'] for entry in records.values()}) == len(records), 'reference UID collision')
    require(len({entry['kernelName'] for entry in records.values()}) == len(records), 'symbol collision')
    training, tests = [], []
    for pin in ID + TEST:
        entry = records[pin]
        problem = entry['problemType']
        require(problem['transA'] and not problem['transB'] and all(problem[operand + 'Type'] == 'Half'
                for operand in 'abcd'), 'reservation type')
        tile = ('gfx1201', 'f16', *map(str, geometry(entry).values()))
        role = 'ID' if pin in ID else 'test'
        item = Exposure(role, str(pin), Keys(tile, ('gfx1201', str(pin))), (), encoded(entry['solutionUid']), entry['kernelName'])
        chances = matches(item, rows, mapping)
        for peer in rows:
            if peer.kernel and peer.kernel == item.kernel:
                chances[peer.group].add('symbol')
        print(role, pin, item.uid, 'x'.join(tile[2:]), 'external', {key: sorted(why) for key, why in chances.items()})
        require(not chances, ('MAG exposure', pin))
        if role == 'ID':
            training.append(item)
        else:
            require(not any(item.identity.tile == arm.identity.tile or item.kernel == arm.kernel for arm in training),
                    ('ID alias in test', pin))
            tests.append(item)
    print('test distinct tiles', len({row.identity.tile for row in tests}), 'symbols', len({row.kernel for row in tests}))
    require(len({row.identity.tile for row in training + tests}) == len(records), 'nonunique reservation tile')
    return training, tests


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--archive', action='store_true', help='R49: account for earlier historical exposure')
    parser.add_argument('--reservations', metavar='STRUCT_REV', help='audit the initial two ID and eleven test pins')
    parser.add_argument('--library', type=Path, help='gfx1201 release library; read metadata only')
    options = parser.parse_args()
    frame = pool(published('graph-mag-2', options.mag))
    summarize(frame, options.list)
    if options.archive:
        archived(frame)
    if options.reservations:
        reservations(published('codex-struct', options.reservations), frame, options.library or LIBRARY)
    elif options.library:
        resolve(frame, options.library)

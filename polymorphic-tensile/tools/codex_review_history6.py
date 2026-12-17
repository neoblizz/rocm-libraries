#!/usr/bin/env python3
"""Usage: tools/codex_review_history6.py [--release GFX1201_DIR] [--keys] [--steering REV]. CPU only."""

import argparse
from dataclasses import dataclass, field
from pathlib import Path
import subprocess

from graph_origami.evidence import ROOT, csv_rows, encode, git, parse, require, sha, verified
from graph_origami.panel import LOGIC, TOKENS, logic_solution, uid_string, validate_uid


BASE = 'f117d96005a9131b0f8307238ec3fdab2a8a88d5'
COUNTER_REVIEW = '3b6cbf59381b85742d3b3418127ddc85a23a9a7d'
REMOTE = 'gfx942'
LOCAL = 'gfx1201'


def blob(revision, path):
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{path}'], cwd=ROOT)


def table(path, count):
    rows = list(csv_rows(blob(BASE, path)))
    require(len(rows) == count, f'{path}: row count')
    return rows


def key(*parts):
    return '|'.join(map(str, parts))


@dataclass
class Exposure:
    uids: set = field(default_factory=set)
    symbols: set = field(default_factory=set)
    indices: set = field(default_factory=set)
    macros: set = field(default_factory=set)
    problems: set = field(default_factory=set)
    unknown_macros: set = field(default_factory=set)

    def record(self, arch, dtype, height, width, step, rows, cols, depth, batch=1):
        self.problems.add(key(arch, rows, cols, depth, batch))
        self.macros.add(key(arch, dtype, height, width, step))

    def export(self):
        return {name: sorted(values) for name, values in vars(self).items()}


def prior():
    """Reconstruct the full ledger and all identification attempts, not just priced E rows."""
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    result = {arch: Exposure() for arch in (REMOTE, LOCAL)}
    for path, size in (('graph/measurements.csv', 1026), ('graph/eval/graph-mag2-split.csv', 305)):
        for row in table(path, size):
            arch = row['arch']
            if arch not in result:
                continue
            info = result[arch]
            info.record(arch, row['dtype'], row['MT0'], row['MT1'], row['DU'],
                        row['M'], row['N'], row['K'], row['batch'] or 1)
            if arch == LOCAL:
                if row['solution']:
                    info.indices.add(int(row['solution']))
                else:
                    info.unknown_macros.add(key(arch, row['dtype'], row['MT0'], row['MT1'], row['DU']))
    registry = parse(blob(BASE, 'graph/eval/graph-mag2-sets.json'))
    for group in registry['groups']:
        for entry in group['cells']:
            arch = entry['arch']
            info = result[arch]
            info.record(arch, entry['dtype'], entry['MT0'], entry['MT1'], entry['DU'],
                        *entry['problem'].split('x'))
            info.uids.update(map(validate_uid, entry['uids']))
            if arch == LOCAL:
                info.indices.add(int(entry['pin']))
    return result


def local(info, release):
    """STRUCT (including design) + historical release crosswalk + the actual F panel."""
    struct = parse(blob(BASE, 'graph/codex-struct/panel.json'))
    for pin in struct['pins']:
        info.indices.add(pin['index'])
        info.macros.add(key(LOCAL, 'f16', pin['height'], pin['width'], pin['step']))
        info.uids.add(uid_string(int(pin['uid'])))
    for case in struct['cases']:
        info.problems.add(key(LOCAL, case['rows'], case['cols'], case['depth'], 1))
    fresh = parse(blob(BASE, 'graph/origami/fresh.json'))
    exclusions = fresh['exclusions']
    for name in ('indices', 'macros', 'problems'):
        require(sorted(getattr(info, name)) == exclusions[name], 'prior F ' + name)
    require(info.uids.issubset(exclusions['uids']), 'F missed historical UID')
    info.uids.update(map(validate_uid, exclusions['uids']))
    info.symbols.update(exclusions['symbols'])
    require(len(fresh['rows']) == 9 and len(fresh['kernels']) == 8, 'F support')
    for uid, kernel in fresh['kernels'].items():
        require(uid == kernel['uid'] and uid not in info.uids, 'F identity')
        info.uids.add(validate_uid(uid))
        info.indices.add(kernel['index'])
        info.symbols.add(kernel['symbol_sha256'])
    for entry in fresh['rows']:
        cell = entry['cell']
        info.record(LOCAL, cell['dtype'], cell['MT0'], cell['MT1'], cell['DU'],
                    cell['M'], cell['N'], cell['K'], cell['batch'])
    if release:
        from codex_review_r2pins import metadata

        inverse = release / 'TensileLiteLibrary_lazy_gfx1201_UidMapping.dat.zlib'
        require(sha(inverse.read_bytes()) == fresh['uid_mapping_sha256'], 'different release')
        entries = metadata(release, info.indices)
        require({sha(item['kernelName'].encode()) for item in entries.values()} == info.symbols,
                'historical symbol crosswalk')
        require({uid_string(item['solutionUid']) for item in entries.values()} <= info.uids,
                'historical UID crosswalk')
        for uid, kernel in fresh['kernels'].items():
            record = entries[kernel['index']]
            require(uid_string(record['solutionUid']) == uid and
                    sha(record['kernelName'].encode()) == kernel['symbol_sha256'], 'F binding')


def remote(info):
    """Read every shipped P2 UID even for a skipped check. Source indices are file-local."""
    original = {}
    for row in table('data/feature_enable_p2_frozen_gfx942.csv', 45):
        path = LOGIC / 'aquavanjaram' / row['group'] / row['file']
        shape = tuple(int(row[name]) for name in ('M', 'N', 'B', 'K'))
        state, problem = logic_solution(verified(path, BASE), int(row['solution']), shape)
        tile = tuple(state[name] for name in ('MacroTile0', 'MacroTile1', 'DepthU'))
        require(tile == tuple(int(row[name]) for name in ('mt0', 'mt1', 'depthu')), 'P2 tile')
        require(problem['DataType'] == int(row['pt_DataType']), 'P2 dtype')
        original[row['cell']] = validate_uid(state['SolutionUID'])
        info.record(REMOTE, TOKENS[problem['DataType']], *tile, shape[0], shape[1], shape[3], shape[2])
    require(len(set(original.values())) == 45, 'P2 incumbent coverage')
    info.uids.update(original.values())
    for path, count in (('feature_enable_p2_measured_gfx942', 45), ('feature_enable_p3_measured_gfx942', 40)):
        for row in table('data/' + path + '.csv', count):
            for name in ('inc_kernel', 'edit_kernel'):
                if row[name]:
                    info.symbols.add(sha(row[name].encode()))
            if row.get('edit_uid'):
                info.uids.add(validate_uid(row['edit_uid']))
    for path, count in (('feature_enable_p3_xcc_gfx942', 91), ('codex_ws_slots', 160)):
        for row in table('data/' + path + '.csv', count):
            info.uids.add(validate_uid(row['uid']))
    for cell, plan in parse(blob(BASE, 'data/codex_ws_plan.json')).items():
        require(plan['arms']['A']['uid'] == original[cell], 'queue alias')
        for arm in plan['arms'].values():
            info.uids.add(validate_uid(arm['uid']))
            info.symbols.add(sha(arm['kernel'].encode()))


def counter_aliases(info):
    """Cross-check the reviewed branch's nine phase-four attempts; never admit their timings."""
    git('merge-base', '--is-ancestor', COUNTER_REVIEW, 'origin/pt/codex-demand')
    directory = 'graph/origami/counter-'
    pins = parse(blob(COUNTER_REVIEW, directory + 'pins.json'))['records']
    identity = parse(blob(COUNTER_REVIEW, directory + 'identity.json'))['devices'][REMOTE]['cases']
    mappings = parse(blob(COUNTER_REVIEW, directory + 'layout.json'))['metadata']
    require(len(identity) == 9 and set(identity) == {tag for tag in mappings if tag.startswith(REMOTE + ':')},
            'incomplete counter exclusion')
    for tag, record in identity.items():
        cell, arm = tag.rsplit(':', 1)
        pin = pins[cell]['pins']['inc' if arm in ('clamp', 'slab') else arm]
        symbol = sha(pin['symbol'].encode())
        require(symbol == record['main']['symbol_sha256'] and pin['uid'] == mappings[tag]['uid'] and
                int(pin['index']) == mappings[tag]['index'] and validate_uid(pin['uid']) in info.uids,
                'counter alias ' + tag)
        info.symbols.add(symbol)


def history(release=None):
    exposures = prior()
    local(exposures[LOCAL], release)
    remote(exposures[REMOTE])
    counter_aliases(exposures[REMOTE])
    panel = parse(blob(BASE, 'graph/origami/panel.json'))
    for uid, kernel in panel['kernels'].items():
        if kernel['arch'] in exposures:
            info = exposures[kernel['arch']]
            require(uid == kernel['uid'] and uid in info.uids, 'panel UID missing')
            if kernel['arch'] == LOCAL:
                require(kernel['index'] in info.indices and kernel['symbol_sha256'] in info.symbols,
                        'panel release identity missing')
    return exposures


def missing(exposures, revision):
    """Report keys absent from steering's mandatory tier, including skipped P2 plans."""
    revision = git('rev-parse', '--verify', revision + '^{commit}')
    git('merge-base', '--is-ancestor', revision, 'origin/pt/graph-steer-5')
    hard = parse(blob(revision, 'graph/steer5/exposure-ledger.json'))['keys']['hard']
    uids = {uid_string(int(value)) for value in hard['uid']}
    require(len(uids) == len(hard['uid']), 'duplicate steering UID')
    result = {}
    for arch, info in exposures.items():
        result[arch] = dict(uids=sorted(info.uids - uids),
                            indices=sorted(index for index in info.indices
                                           if key(arch, index) not in hard['index']),
                            macros=sorted(info.macros - set(hard['macro'])),
                            problems=sorted(info.problems - set(hard['problem'])),
                            symbols=sorted(info.symbols - set(hard['symbol'])))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', type=Path, help='also verify the original gfx1201 release tables')
    parser.add_argument('--keys', action='store_true', help='emit all exposure keys, not only counts')
    parser.add_argument('--steering', help='check inclusion against the published steering ledger')
    args = parser.parse_args()
    exposures = history(args.release)
    result = (missing(exposures, args.steering) if args.steering else
              {arch: info.export() for arch, info in exposures.items()})
    differences = any(any(row.values()) for row in result.values())
    if not args.keys:
        result = {arch: {name: len(keys) for name, keys in row.items()} for arch, row in result.items()}
    print(encode(result).decode(), end='')
    if args.steering and differences:
        raise SystemExit('historical exclusions missing from the hard tier')

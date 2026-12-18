#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.equality [--write --ledger]."""

import argparse
from copy import deepcopy
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import zlib

import msgpack

from cover11 import census as prior, releases as grid, wire
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9 import inventory
from perfwave9.panel import compact, save, uid_number
from tcov11 import census, coverage, releases, tables


TARGET = census.OUT / 'e0.json'


def change_selector(original, before, after):
    require({before, after} == {'Equality', 'GridBased'}, 'unknown selector')
    candidate = deepcopy(original)
    row, = candidate['library']['rows']
    require(row['predicate'] == {'type': before + 'Matching'} and row['library']['distance'] == before
            and row['library']['type'] == 'Matching', 'selector mismatch')
    row['predicate']['type'] = after + 'Matching'
    row['library']['distance'] = after
    return candidate


def pack(source, frame, executable, transport=wire.pack_input):
    row, = frame['rows']
    folder = source.parent
    with TemporaryDirectory(dir='/dev/shm', prefix='tcov11-e0-') as temp:
        target = Path(temp) / row['release']
        target.mkdir()
        proposed = target / source.name
        original = inventory.read(source)
        before = original['library']['rows'][0]['library']['distance']
        after = {'GridBased': 'Equality', 'Equality': 'GridBased'}[before]
        modified = change_selector(original, before, after)
        require(change_selector(modified, after, before) == original, 'not a selector-only edit')
        key = [row['cell'][field] for field in ('M', 'N', 'batch', 'K')]
        for table in (original, modified):
            record, = [item for item in table['solutions'] if item['index'] == row['index']]
            choice, = [item for item in table['library']['rows'][0]['library']['table'] if item['key'] == key]
            require(choice['index'] == record['index'] and record['solutionUid'] == uid_number(row['uid'])
                    and sha(record['kernelName'].encode()) == row['symbol'], 'different exact incumbent')
        environment = dict(os.environ, LD_LIBRARY_PATH=f'{releases.GENERATOR}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib')
        data = transport(frame)
        command = [executable, temp]
        proposed.symlink_to(folder / source.name)
        first = subprocess.check_output(command, input=data, env=environment)
        proposed.unlink()
        proposed.write_bytes(zlib.compress(msgpack.packb(modified)))
        require(inventory.read(proposed) == modified, 'control did not roundtrip')
        second = subprocess.check_output(command, input=data, env=environment)
        require(first == second, 'selector changed packet bytes')
        return first, sha(proposed.read_bytes())


def specimens():
    options = {2: [], 3: []}
    for path in sorted(prior.OUT.glob('x1?-plan.json')):
        proof = parse(verified(path, coverage.STAGE))
        for row in proof['rows']:
            kernel = proof['kernels'][row['uid']]
            release = proof['releases'][row['release']]
            size = release['tables'][kernel['table']]['keys']
            options[row['ga']].append((size, row['id'], path, row, kernel, release))
    for choices in options.values():
        _, _, path, row, kernel, release = min(choices)
        yield path, row, kernel, release


def equality_inventory():
    properties = set()
    files = {}
    for name, group in tables.groups('equality').items():
        for _, folder, prefix in inventory.tables({name: releases.folder(name)}):
            file = folder / (prefix + '.dat.zlib')
            table = inventory.read(file)
            matcher, = table['library']['rows']
            require(matcher['predicate'] == {'type': 'EqualityMatching'} and matcher['library']['distance'] == 'Equality'
                    and matcher['library']['type'] == 'Matching', 'unexpected production selector')
            properties.add(sha(compact(matcher['library']['properties'])))
            problem = table['solutions'][0]['problemType']
            key = group[''.join('T' if problem['trans' + side] else 'N' for side in 'AB')]['path']
            require(key not in files, 'duplicate Equality source')
            files[key] = sha(file.read_bytes())
    require(len(files) == 28, 'incomplete FNUZ Equality population')
    return properties, files


def audit():
    require(Path('/dev/dxg').samefile('/dev/null'), 'masked CPU only')
    properties, files = equality_inventory()
    evidence = {}
    executable = census.DATA / 'x4t-src/pack'
    for path, row, kernel, release in specimens():
        name, case = row['release'], row['id']
        frame = dict(rows=[row], kernels={row['uid']: kernel}, releases={name: release})
        source = grid.folder(name) / (kernel['table'] + '.dat.zlib')
        table = inventory.read(source)
        require(sha(compact(table['library']['rows'][0]['library']['properties'])) in properties
                and release['images'][source.name] == sha(source.read_bytes())
                and release['images'][kernel['table'] + '.co'] == sha(source.with_suffix('').with_suffix('.co').read_bytes()),
                'different exact key convention or object')
        raw, mirror = pack(source, frame, executable)
        packet = verified(path.with_name(path.name.replace('-plan.json', '-packets.tsv')), coverage.STAGE)
        reference = b''.join(line for line in packet.splitlines(keepends=True) if line.split()[0] == case.encode())
        require(raw == reference, 'original packer differs from exposed stream')
        ends = wire.bind(frame, raw.decode())[case]
        evidence[case] = dict(public_plan=str(path.relative_to(ROOT)), uid=row['uid'], index=row['index'], ga=row['ga'],
                              symbol=row['symbol'], body=row['body'], problem=row['problem'],
                              original=sha(source.read_bytes()), selector_control=mirror, both_packets=sha(raw),
                              arms={arm: [dict(groups=call['groups'], width=call['width'], gsu=call['gsu'],
                                     workspace=call['space'], args=call['sha']) for call in side['launches']]
                                    for arm, side in ends.items()})
    return dict(schema='tcov11/selector-control/1', cases=evidence, packer=sha(executable.read_bytes()),
                equality_tables=files, property_signatures=sorted(properties),
                scope='Controlled change of predicate and distance only, same exposed ExactLogic choice, same code. '
                      'No claim that independent selectors choose the same kernel. No new dispatch or calibration.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = audit()
    save(TARGET, compact(result), args.write)
    record = dict(schema='cover11/guard/1', id='codex-tcov11-selector', status='CPU launch equivalence only',
                  nodes=['Matching', 'GlobalSplitU', 'USO', 'GRID_FILL', 'PARTIAL_BYTES', 'TIME'],
                  ops=[dict(op='change lookup predicate and distance to Equality, hold incumbent and split fixed')],
                  structural_changes=[], edges=['req:ExactLogic->Launch', 'perf:GRID_FILL->TIME'],
                  graph_path='Fixed index and UID -> same arguments and grid -> identical endpoint bill',
                  regime=result['scope'], predicted_delta=dict(same_endpoint_pct=0), measured_delta=None,
                  evidence=dict(path=str(TARGET.relative_to(ROOT)), sha256=sha(compact(result)), cases=list(result['cases'])))
    save(ROOT / 'graph/edits/codex-tcov11-selector.json', encode(record), args.write)
    print(sha(compact(result)), len(result['equality_tables']), list(result['cases']))
    if args.ledger:
        census.ledger('selector', TARGET, result['scope'], cases=list(result['cases']), timings=0)

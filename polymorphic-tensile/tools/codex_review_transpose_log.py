#!/usr/bin/env python3
"""Usage: codex_review_transpose_log.py 16f285f9298 R57/square --local ~/pt-data/codex-col-transpose. CPU only."""

import argparse
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

from codex_review_graphrows import Snapshot, exact as equal
from codex_review_library import unique
from codex_review_phase3 import keyed
from codex_review_queue import require
from codex_review_ring import CASES, SCOPED, exact, panel, sha
from codex_review_transpose import CASES5, FREEZE
from codex_review_transpose_guard import HARDENED, HOT, export


CANDIDATE = '243b930cca9'
SEALED = '16f285f9298'
BUILD = 'data/codex_col_transpose_build.json'
GATES = 'data/codex_col_transpose_gates.csv'


def reject(value):
    raise ValueError(value)


def load(content):
    return json.loads(content, object_pairs_hook=unique, parse_constant=reject)


def signature(data):
    return sha(json.dumps(data, sort_keys=True, allow_nan=False).encode())


def fingerprint(root, snapshot, items):
    library = root / 'build'
    require(load((root / 'square/manifest.json').read_bytes()) == {str(pin): item for pin, item in items.items()},
            'changed manifest')
    objects = {}
    for position, variant in enumerate(('base', 'square')):
        folder = library / variant
        for path in (folder / 'library').rglob('*'):
            if path.is_file():
                objects[str(path.relative_to(library))] = sha(path.read_bytes())
        for item in items.values():
            image = folder / Path(item['bundle']).with_suffix('.hsaco')
            key = str(image.relative_to(library))
            require(f"{variant}/library/gfx1201/{item['bundle']}" in objects, key)
            objects[key] = sha(image.read_bytes())
            require(objects[key] == item['images'][position], key)
    sources = [snapshot.text(f'tools/{name}/client.cpp').encode() for name in ('col_transpose', 'col_ring')]
    include = (library / 'probe_support.hpp').read_bytes()
    require(include == sources[1].split(b'struct Dispatch\n')[0], 'probe helper source')
    binaries = {'client': 'client', 'frontend': 'release/library/libhipblaslt.so.1',
                'host': 'release/tensilelite/libtensilelite-host.so.1',
                'patched_host': 'handoff/tensilelite/libtensilelite-host.so.1'}
    return dict(baseline=FREEZE, candidate=CANDIDATE, images=signature(objects),
                sources=signature(list(map(sha, [*sources, include]))),
                **{key: sha((library / file).read_bytes()) for key, file in binaries.items()})


def raw(root, name, index, info):
    file = root / 'raw' / name / ('gate.json' if index < 0 else f'chunk{index}.json')
    require(file.is_file() and not file.with_suffix('.pending').exists(), (name, index))
    record = load(file.read_bytes())
    require(set(record) == {'commitment', 'data'} and
            record['commitment'] == signature([name, index, info, record['data']]), (name, index))
    return record['data']


def packet(name, arm, item):
    pin, dtype, rows, columns, depth, _ = CASES[name]
    height, width, batch = item['shape']
    groups = (rows // height) * (columns // width)
    require(batch == 1 and not rows % height and not columns % width and groups == (512 if name == HOT else 128), name)
    mode = 0 if arm in 'AN' else 2
    phase = 2 if dtype == 'hh' and not (name == HOT and arm in 'PV') else 1
    stagger = 8 if arm == 'T' or (mode and dtype != 'hh') else 32
    word = (int(not mode) << 29) + (phase << 24) + (stagger << 16) + 1
    mapping = 0x08010001 if name == HOT and arm == 'P' else 0x08010008
    words = (1, word, mapping, groups, rows, columns, 1, depth, 0, 0, 0, 0, depth, 0, depth, 0,
             0x3a800000, 0, 0, 0, 0, 0, rows, 0, rows, 0)
    payload = struct.pack('<26I104x', *words)
    image = item['images'][int(arm == 'T')]
    fields = (arm, mode, SCOPED[pin], item['uid'], sha(item['symbol'].encode()), image, sha(payload), word, groups, 128)
    return fields, payload, mapping


def gate(name, evidence, info, item, controls, reader, rows):
    pin, dtype, height, columns, depth, _ = CASES[name]
    checked = 'AENTPV' if name == HOT else 'AENTP'
    probes, outputs = reader.check_gate(name, evidence, info)
    reference = exact(height, columns, depth, 2 if dtype == 'hh' else 4)
    checksum = signature([name, -1, info, evidence])
    original = {(line[1], line[2], line[3]): tuple(line[6:]) for line in map(str.split, controls.splitlines())
                if line[0] == 'VALID'}
    receipts, general = {}, {}
    for arm in checked:
        key = 'A' if arm == 'N' else arm
        fields, payload, mapping = packet(name, arm, item)
        binding = ' '.join(map(str, fields))
        probe = probes[key]
        require(probe['packet'] == payload.hex() and probe['binding'] == key + binding[1:], (name, arm, 'launch'))
        receipts[arm] = sha(binding.encode())
        general[arm] = outputs['general'][arm]
        for fill in ('exact', 'columns', 'general'):
            result = outputs[fill][arm]
            if fill == 'exact':
                require(result[2:] == reference, (name, arm, 'integer output'))
            prior = 'A' if arm in 'AN' else 'R' if arm == 'T' else 'C'
            changed = name == HOT and arm in 'PV' and fill != 'exact'
            for trial in '012':
                stored = original[prior, fill, trial]
                require((result[2] != stored[2]) == changed and (changed or result == stored), (name, arm, fill))
            if fill == 'columns' and arm in 'AN':
                granule = max(item['shape'][1], columns // 32)
                require(result[1] == str(item['shape'][1]) and int(result[0]) > 0 and int(result[0]) % granule == 0,
                        (name, arm, 'insensitive'))
            else:
                require(result[:2] == ('0', '-1'), (name, arm, fill, 'mismatch'))
        _, mode, scoped, uid, symbol, image, packet_id, word, groups, threads = fields
        equal(rows.pop((name, arm)), probe=key, full=pin, scoped=scoped, uid=uid, mode=mode, groups=groups,
              threads=threads, internalArgs=f'{word:08x}', internalArgs1=f'{mapping:08x}',
              bad_elements=outputs['columns'][arm][0], first_bad_col=outputs['columns'][arm][1],
              exact_D_sha256=reference[0], columns_D_sha256=outputs['columns'][arm][2],
              general_D_sha256=general[arm][2], symbol_sha256=symbol, image_sha256=image,
              packet_sha256=packet_id, gate_commitment=checksum)
    print(name, pin, SCOPED[pin], item['uid'], 'A bad/first', *outputs['columns']['A'][:2],
          'P bad', outputs['columns']['P'][0], 'P=E', general['P'] == general['E'])
    return receipts, general


def preflight(snapshot, square, root, folder, archived=None):
    items, _ = panel(square, '0b9ed7ad655', True)
    for base, head in [(FREEZE, CANDIDATE), (CANDIDATE, 'd02580920be'), (HARDENED, SEALED), (SEALED, snapshot.rev)]:
        subprocess.run(['git', 'merge-base', '--is-ancestor', base, head], check=True)
    require(snapshot.text(BUILD) == Snapshot(HARDENED).text(BUILD) and snapshot.text(GATES) == Snapshot(SEALED).text(GATES),
            'pre-timing artifact changed')
    info = load(snapshot.text(BUILD))
    require(info['candidate'] == CANDIDATE and info['baseline'] == FREEZE, 'host pin')
    if root:
        require(info == fingerprint(root, Snapshot(HARDENED), items), 'build hashes')
    if archived is not None:
        require(set(archived) == {'cells', 'build'} and archived['build'] == info and set(archived['cells']) == set(CASES5),
                'panel')
    reader, _ = export(Snapshot(HARDENED), folder)
    reader.PLAN.write_text(snapshot.text(BUILD))
    rows = keyed(snapshot.csv(GATES).values(), 'cell', 'arm')
    require(len(rows) == 26 and reader.plan() == info, 'gate count or plan')
    evidence = {}
    for name in CASES5:
        record = archived['cells'][name]['gate'] if archived is not None else raw(root, name, -1, info)
        if root and archived is not None:
            require(raw(root, name, -1, info) == record, name)
        controls = (square / 'raw' / name / 'verify.log').read_text()
        evidence[name] = gate(name, record, info, items[CASES[name][0]], controls, reader, rows)
    require(not rows, 'extra preflight records')
    print('pre-timing gates: 26 arm bindings, 234 validations; build hashes', 'replayed' if root else 'archive only')
    return evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('square', type=Path)
    parser.add_argument('--local', type=Path, required=True)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        preflight(Snapshot(args.revision), args.square, args.local, Path(directory))

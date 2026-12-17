#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/panel.py [--write] [--release]  (CPU only)."""

import argparse
import csv
from dataclasses import asdict, dataclass
from hashlib import sha256
import io
import json
from math import prod
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'graph/codex-struct'
EDITS = ROOT / 'graph/edits'
DATA = Path.home() / 'pt-data/codex-struct'
BASE = 'cbc30b578f09a71e5ffe749721f48bd7e5b75ec7'
MAG = '34a55cd11db1b75cad1b8c9fa753b44bd9779499'
REGISTRY = 'graph/eval/graph-mag2-sets.json'
SETS_SHA = '22e936d29ebe0ea0b59cdf2de770e15baea8fb8d4af76092920f250d5c22f722'
ID = (10580, 10450)
TEST = (10582, 10650, 10431, 10433, 10501, 10642, 10536, 10542, 10457, 10429, 10495)
DESIGN = (10555, 10591)
PANEL = OUT / 'panel.json'
sys.path.insert(0, str(HERE.parent))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def blob(revision, name):
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{name}'], cwd=ROOT)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate key')
    return result


def load(raw):
    def invalid(value):
        raise ValueError('invalid constant: ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def encode(value):
    return (json.dumps(value, allow_nan=False, indent=2) + '\n').encode()


def publish(path, value, write):
    raw = encode(value)
    if write:
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(raw)
    else:
        require(path.read_bytes() == raw, 'receipt mismatch: ' + path.name)
    print(path.name, digest(raw))


@dataclass(frozen=True)
class Pin:
    index: int
    uid: str
    symbol_sha256: str
    height: int
    width: int
    step: int
    waves: int
    occupancy: int
    mapping: int
    shift: int
    prefetch: int

    @property
    def tile(self):
        return self.height, self.width, self.step


@dataclass(frozen=True)
class Case:
    name: str
    family: str
    index: int
    rows: int
    cols: int
    depth: int
    parts: int

    @property
    def role(self):
        if self.index in ID:
            return 'id'
        return 'test' if self.index in TEST else 'design'

    @property
    def problem(self):
        return self.rows, self.cols, self.depth, 1

    @property
    def cap(self):
        return self.family == 'cap'

    @property
    def trigger(self):
        return f'add_node(USO,mode={2 if self.cap else 1})'

    @property
    def edit(self):
        if self.cap:
            return 'set(StaggerU=2)'
        return f'add_node(SummationSplit,g={self.parts},GSUC=0,GA=2)'

    def cell(self, pin):
        require(self.index == pin.index, 'wrong pin')
        return dict(arch='gfx1201', dtype='f16', transA='T', transB='N', layoutA='natural',
                    M=self.rows, N=self.cols, K=self.depth, batch=1, bpe_d=2,
                    MT0=pin.height, MT1=pin.width, DU=pin.step, mapping=pin.mapping,
                    SU=32, shift=pin.shift, PGR=pin.prefetch, WGM=8, GSU=1, GSUC=0,
                    GSUWGMRR=0, GA=2, occupancy=pin.occupancy, wg_waves=pin.waves,
                    resident_wg=32 * pin.occupancy)


CASES = (
    Case('IC', 'cap', 10580, 9216, 256, 16384, 1),
    Case('IF', 'full', 10450, 4096, 64, 6144, 2),
    Case('IU', 'under', 10450, 1024, 64, 20480, 2),
    Case('C1', 'cap', 10582, 6144, 320, 6144, 1),
    Case('C2', 'cap', 10650, 8192, 256, 20480, 1),
    Case('C3', 'cap', 10582, 6144, 320, 12288, 1),
    Case('C4', 'cap', 10650, 8192, 256, 6144, 1),
    Case('C5', 'cap', 10582, 6144, 320, 20480, 1),
    Case('C6', 'cap', 10650, 8192, 256, 12288, 1),
    Case('K1s', 'under', 10542, 1024, 64, 22528, 2),
    Case('K1l', 'under', 10542, 1024, 64, 45056, 2),
    Case('K2l', 'under', 10642, 512, 160, 73728, 2),
    Case('K2s', 'under', 10642, 512, 160, 36864, 2),
    Case('K3s', 'under', 10431, 1024, 64, 20736, 2),
    Case('K3l', 'under', 10431, 1024, 64, 40960, 2),
    Case('U1', 'under', 10501, 1280, 64, 18432, 2),
    Case('U2', 'under', 10495, 640, 64, 24576, 2),
    Case('U3', 'under', 10642, 2560, 160, 8192, 2),
    Case('U4', 'under', 10536, 1280, 128, 12544, 2),
    Case('F1', 'full', 10431, 4096, 128, 7168, 2),
    Case('F2', 'full', 10433, 4096, 128, 8192, 8),
    Case('F3', 'full', 10457, 4096, 64, 12288, 8),
    Case('F4', 'full', 10429, 4096, 96, 10240, 2),
    Case('F5', 'full', 10501, 2048, 128, 14336, 2),
    Case('F6', 'full', 10495, 1024, 128, 18432, 8),
    Case('D1', 'cap', 10555, 14336, 512, 4096, 1),
    Case('D2', 'cap', 10555, 8192, 512, 8192, 1),
    Case('D3', 'cap', 10555, 28672, 512, 8192, 1),
    Case('D4', 'under', 10591, 2048, 128, 11008, 2),
    Case('D5', 'under', 10591, 2048, 128, 24576, 2),
)


def release_pins():
    from codex_mech_local import LIB, OBJECTS, SOLUTION
    from codex_review_r2pins import metadata

    for name, expected in OBJECTS.items():
        require(digest((LIB / name).read_bytes()) == expected, 'incompatible library: ' + name)
    records = metadata(LIB, set(ID + TEST + DESIGN))
    pins = {}
    for index in ID + TEST + DESIGN:
        row = records[index]
        problem, size = row['problemType'], row['sizeMapping']
        require(problem['transA'] and not problem['transB'] and all(
            problem[operand + 'Type'] == 'Half' for operand in ('a', 'b', 'c', 'd')), 'not f16 TN')
        expected = dict(globalAccumulation=2, globalSplitU=1, globalSplitUCoalesced=False,
                        globalSplitUWorkGroupMappingRoundRobin=False, waveNum=size['waveNum'],
                        WavefrontSize=32, workGroupMapping=8, staggerU=32,
                        workAssignment='StaticGrid', workspaceSizePerElemC=4)
        require(all(size[key] == value for key, value in expected.items()) and
                prod(size['workGroup']) == 32 * size['waveNum'], 'unexpected launch policy')
        pins[index] = Pin(index, str(row['solutionUid']), digest(row['kernelName'].encode()),
                          *size['macroTile'][:2], size['depthU'], size['waveNum'], size['CUOccupancy'],
                          size['staggerUMapping'], size['staggerStrideShift'], size['PrefetchGlobalRead'])
    require(digest((LIB / (SOLUTION + '.dat.zlib')).read_bytes()) == OBJECTS[SOLUTION + '.dat.zlib'],
            'library changed while reading')
    return pins


def decoded(uid):
    alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
    require(uid.startswith('0u') and len(uid) > 2, 'bad encoded UID')
    result = 0
    for symbol in uid[2:]:
        result = result * 62 + alphabet.index(symbol)
    return str(result)


def exclusion(pins, release):
    registry = blob(MAG, REGISTRY)
    require(digest(registry) == SETS_SHA, 'changed peer exclusion set')
    keys = load(registry)
    hashes = {MAG[:11] + ':' + REGISTRY: SETS_SHA}

    def read(revision, name):
        raw = blob(revision, name)
        hashes[revision[:11] + ':' + name] = digest(raw)
        table = csv.DictReader(io.StringIO(raw.decode(), newline=''), strict=True)
        require(len(table.fieldnames) == len(set(table.fieldnames)), 'duplicate field')
        rows = list(table)
        require(all(None not in row and None not in row.values() for row in rows), 'bad field count')
        return rows

    groups = {}
    for group in keys['groups']:
        for row in group['cells']:
            if row['arch'] == 'gfx1201':
                rows, cols, depth = row['problem'].split('x')
                groups.setdefault(group['id'], []).append(dict(row, M=rows, N=cols, K=depth,
                                                                pin=str(row['pin'])))
    require({label: len(rows) for label, rows in groups.items()} == {
        'phase2-id': 108, 'phase2-split': 7, 'm1': 22, 'm2': 11, 'm2-probe-only': 5, 'm4': 3},
        'incomplete peer exposure')
    held = read(MAG, 'graph/eval/graph-mag2-split.csv')
    require(len(held) == len({row['mid'] for row in held}) == 305, 'E coverage')
    groups['E'] = [dict(row, pin=row['solution']) for row in held if row['arch'] == 'gfx1201']
    legacy = read(BASE, 'graph/measurements.csv')
    groups['whole_previous_ledger'] = [dict(row, pin=row['solution']) for row in legacy
                                       if row['arch'] == 'gfx1201']
    summary = {}
    for label, rows in groups.items():
        known = {int(row['pin']) for row in rows if row['pin'].isdigit()}
        tiles = {tuple(int(row[key]) for key in ('MT0', 'MT1', 'DU')) for row in rows
                 if row['dtype'] == 'f16' and all(row[key] for key in ('MT0', 'MT1', 'DU'))}
        problems = {tuple(int(row.get(key, 1) or 1) for key in ('M', 'N', 'K', 'batch')) for row in rows}
        reported = {decoded(uid) for row in rows for uid in row.get('uids', [])}
        summary[label] = dict(rows=len(rows), unknown_index=sum(not row['pin'].isdigit() for row in rows),
                              reported_uids=sorted(reported),
                              pins=sorted(known), f16_tiles=sorted(map(list, tiles)),
                              problem_hits=[case.name for case in CASES if case.role != 'design'
                                            and case.problem in problems])
        require(not summary[label]['problem_hits'], f'reserved shape exposed: {label}')
        if label == 'whole_previous_ledger':
            continue
        for index in ID + TEST:
            require(index not in known and pins[index].tile not in tiles and pins[index].uid not in reported,
                    f'peer collision: {index} {label}')
        if release:
            from codex_mech_local import LIB
            from codex_review_r2pins import metadata
            uids = {str(row['solutionUid']) for row in metadata(LIB, known).values()}
            require(len(uids) == len(known) and all(pins[index].uid not in uids for index in ID + TEST),
                    'peer reference UID alias')
    return dict(inputs=hashes, gfx1201=summary)


def document(pins, release=False):
    require(tuple(pins) == ID + TEST + DESIGN, 'reserved indices changed')
    for key in ('index', 'uid', 'tile', 'symbol_sha256'):
        require(len({getattr(pin, key) for pin in pins.values()}) == len(pins), 'alias: ' + key)
    require(len({case.name for case in CASES}) == len({case.problem for case in CASES}) == len(CASES),
            'overlapping problem or duplicate case')
    require(set(pins) == {case.index for case in CASES}, 'unbound launch')
    for case in CASES:
        pin = pins[case.index]
        require(pin.mapping == int(case.cap) and case.depth % (pin.step * case.parts) == 0,
                'wrong mapping or partial K')
        require(case.role == 'design' or not (case.rows % pin.height or case.cols % pin.width),
                'partial test tile')
    return dict(schema='codex-struct/panel/1', pins=[asdict(pin) for pin in pins.values()],
                cases=[dict(asdict(case), role=case.role) for case in CASES],
                exclusion=exclusion(pins, release))


def read_pins():
    rows = load(PANEL.read_bytes())['pins']
    return unique([(row['index'], Pin(**row)) for row in rows])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', action='store_true', help='repeat CPU release lookup, including reverse UIDs')
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    use_library = options.release or options.write
    panel = document(release_pins() if use_library else read_pins(), use_library)
    publish(PANEL, panel, options.write)
    for name, group in panel['exclusion']['gfx1201'].items():
        print(name, group['rows'], 'unknown index', group['unknown_index'], 'shape hits', group['problem_hits'])

#!/usr/bin/env python3
"""Usage: python3 -B identity.py [--capture DIRECTORY] [--write]"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

import acquire
from acquire import require, sha

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'graph/origami'
PATH = OUT / 'counter-identity.json'
FIRST = {'gfx942': ('afa480b82b3', 'raw942-1'), 'gfx950': ('60862ab666d', 'raw950-4')}
POST = {'gfx950:11:sk3': 'Cijk_DD_PostGSU4_VW2',
        'gfx950:30:inc': 'Cijk_II_HAI_ScaleAlphaVec_PostGSU2_VW4'}


def git_sha(revision, name):
    raw = subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{name}'], cwd=ROOT.parent)
    return hashlib.sha256(raw).hexdigest()


def sources(revision):
    return {Path(name).name: git_sha(revision, name) for name in
            ('tools/origami_ext/acquire.py', 'tools/origami_ext/collect.sh', 'bench/remote/fe2_run.py',
             'bench/remote/fe3_xcc.py', 'orchestration/gpu-lock.sh')}


def archive(base, arch, symbols):
    objects = base / f'obj{arch[3:]}' / arch
    images, locations = {}, {}
    for path in sorted(objects.iterdir()):
        if path.suffix not in ('.co', '.hsaco', '.zlib'):
            continue
        images[path.name] = sha(path)
        if path.suffix == '.zlib':
            continue
        data = path.read_bytes()
        if data[:4] == b'CCOB':
            data = subprocess.check_output(['zstd', '-qd'], input=data[32:])
        for symbol in symbols:
            if b'\0' + symbol.encode('ascii') + b'\0' in data:
                require(symbol not in locations, 'ambiguous image')
                locations[symbol] = path.name
    require(locations.keys() == symbols, 'missing image')
    return images, locations


def header(key, plan, pin, args):
    arch = key.split(':')[0]
    packed = plan['packed']
    fields = set(pin['name'].split('_'))
    require({'AGNTAB0', 'WGMXCC1', 'WGMXCCGn1'} <= fields, 'unsupported ABI')
    for tag in ('GSUC', 'GSUWGMRR'):
        require(len(fields & {tag + '0', tag + '1'}) == 1, tag)
    low = packed['gsu']
    if low is None:
        require('GSU0' in fields and bool(pin['final']), 'not SK')
        low = 0
    first = (low | (int('GSUC1' in fields) << 15) | (int('GSUWGMRR1' in fields) << 14)
             | (packed['su'] << 16) | (packed['shift'] << 24) | (packed['mapping'] << 29))
    second = packed['wgm'] | (packed['xcc'] << 16) | ({'gfx942': 304, 'gfx950': 256}[arch] << 22)
    sizes = [int(args[args.index(flag) + 1]) for flag in ('-m', '-n', '--batch_count', '-k')]
    return [1, first, second, plan['grid'], *sizes]


def build(base):
    plan_file, pins_file = OUT / 'counter-plan.json', OUT / 'counter-pins.json'
    plan, pins = json.loads(plan_file.read_bytes()), json.loads(pins_file.read_bytes())
    require(sha(plan_file) == acquire.PLAN_SHA and sha(pins_file) == plan['pins_sha256'], 'changed input')
    published = json.loads(PATH.read_bytes()) if base is None else None
    records = {}
    for arch, (revision, label) in FIRST.items():
        cases, symbols = {}, {}
        for key, row in plan['dispatches'].items():
            if not key.startswith(arch + ':'):
                continue
            record = pins['records'][key.rsplit(':', 1)[0]]
            pin = record['pins'][row['pin']]
            cases[key] = dict(header=header(key, row, pin, record['args'].split()))
            symbols[key, 'main'] = pin['symbol']
            require(bool(row['helper']) == (key in POST), 'helper coverage')
            if key in POST:
                symbol = POST[key]
                require(re.fullmatch(r'Cijk_\w+_PostGSU\d+_VW' + str(row['helper']['vw']), symbol), 'wrong VW')
                symbols[key, 'post'] = symbol
                cases[key]['post_symbol'] = symbol
        source = sources(revision)
        if base is not None:
            directory = base / label
            require(all(sha(directory / name) == digest for name, digest in source.items()), 'old collector')
            prefix = acquire.prefix_hash(directory / 'measured')
            images, locations = archive(base, arch, set(symbols.values()))
        else:
            old = published['devices'][arch]
            prefix, images = old['prefix_sha256'], old['objects']
            locations = {symbol: old['cases'][key][role]['object'] for (key, role), symbol in symbols.items()}
        for (key, role), symbol in symbols.items():
            require(locations[symbol] in images, 'unbound object')
            cases[key][role] = dict(symbol_sha256=hashlib.sha256(symbol.encode('ascii')).hexdigest(),
                                    object=locations[symbol])
        records[arch] = dict(cases=cases, objects=images, prefix_sha256=prefix, prefix_commit=revision,
                             prefix_sources=source)
    return dict(plan_sha256=acquire.PLAN_SHA, devices=records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    identity = build(args.capture)
    if args.write:
        require(args.capture is not None, 'need original archives')
        acquire.dump(PATH, identity)
    else:
        require(sha(PATH) == acquire.IDENTITY_SHA and identity == json.loads(PATH.read_bytes()), 'identity mismatch')
    print(sha(PATH), len(identity['devices']), 'devices')

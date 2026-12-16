#!/usr/bin/env python3
"""Usage: build.sh baseline; build.sh square. CPU comparisons before device work."""

from collections import Counter
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'col_ring'))
from generate import linked, lookup, normalize, unbundle
from panel import BUILD, DATA, PINS, SCOPED, SHIPPED, digest, ensure
from evidence import check_manifest, load
from report import PUBLISHED


def original(panel):
    archive = Path(__file__).resolve().parents[2] / f'data/codex_col_{panel}_gfx1201.json'
    manifest = load(archive.read_text())['manifest']
    ensure(digest(json.dumps(manifest, sort_keys=True).encode()) == PUBLISHED[panel][1], 'control provenance')
    return manifest


def assembly():
    folders = [BUILD / name / 'build_tmp' / name.upper() / 'assembly' for name in ('base', 'repeat')]
    print(*folders, sep='\n')
    first, again = [{entry.name for entry in folder.glob('*.s')} for folder in folders]
    ensure(len(first) == 820 and first == again, 'assembly inventory')
    by_symbol = {pin.symbol: index for index, pin in PINS.items()}
    resources = {}
    for name in sorted(first):
        before, repeat = [(folder / name).read_text() for folder in folders]
        ensure(normalize(before) == normalize(repeat), f'assembly drift: {name}')
        symbols = re.findall(r'^\.globl (\S+)', before, re.M)
        for symbol in symbols:
            index = by_symbol.get(digest(symbol.encode()))
            if not index:
                continue
            ensure(index not in resources, 'duplicate entry')
            resources[index] = [int(re.search(r'\.amdhsa_' + label + r' (\d+)', before)[1]) for label in
                                ('next_free_vgpr', 'next_free_sgpr', 'group_segment_fixed_size')]
            if index in (1514, 7886, 9468, 10132):
                loop = before.split('label_LoopBeginL:\n', 1)[1].split('s_cbranch_scc0 label_LoopBeginL', 1)[0]
                loads = Counter(re.findall(r'^buffer_load_b128\s+v\[vgprG2L([AB])', loop, re.M))
                ensure(loads == {'A': 8, 'B': 16}, 'wrong two-step vector fanout')
                print(index, 'two steps', loads, 'resources', resources[index])
    ensure(resources.keys() == PINS.keys(), 'missing assembly')
    print(len(first), 'files, no baseline drift (only labels normalized)')
    return resources


def baseline():
    resources = assembly()
    base, repeat = BUILD / 'base', BUILD / 'repeat'
    first, again, shipped = map(lookup, (base, repeat, SHIPPED))
    ensure(first == again, 'repeat metadata')
    manifest = original('ring')
    controls = {}
    for index, (record, bundle) in first.items():
        full, name = shipped[index]
        ensure(name == bundle and record == {**full, 'index': SCOPED[index]}, 'incumbent identity')
        if bundle not in controls:
            image = unbundle(base, bundle)
            ensure(image.read_bytes() == unbundle(repeat, bundle).read_bytes(), 'linked drift')
            controls[bundle] = image
        image = controls[bundle]
        item = manifest[str(index)]
        ensure(item['uid'] == record['solutionUid'] and item['scoped'] == record['index']
               and item['symbol'] == record['kernelName'] and item['bundle'] == bundle, 'binding')
        ensure(linked(image, item['symbol'], 0) == item['loop'][0]
               and resources[index] == item['resources'][0], 'changed control')
        item['images'] = [digest(image.read_bytes()), None]
        item['loop'][1] = None
    print(len(controls), 'byte-identical control image pairs')
    (DATA / 'manifest.json').write_text(json.dumps(manifest, sort_keys=True) + '\n')


def square():
    manifest = load((DATA / 'square/manifest.json').read_text())
    check_manifest(manifest)
    ensure(manifest == original('square'), 'different from historical baseline or square objects')
    print('Historical square and baseline image, pin and resource bindings reproduced.')


if __name__ == '__main__':
    {'baseline': baseline, 'square': square}[sys.argv[1]]()

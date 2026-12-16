#!/usr/bin/env python3
"""Usage: python3 -B strips.py predict; build.sh --r2 --strip for private codegen and CPU check."""

import argparse
import difflib
import re
import shutil

from panels import BUILD, CASES, GAP, PANEL, PERIOD, SESSION, UNITS, normalize, solutions, tile_order, unbundle

STRIP = BUILD / 'strip'


def predict():
    for name, case in CASES.items():
        order = list(tile_order(case.rows // case.height, case.tokens // case.width))
        total = weight = shifted = extra = 0
        tile_bytes = 2 * case.height * case.depth
        for start in range(0, len(order), UNITS):
            cohort = order[start:start + UNITS]
            panels = {tile for tile, _ in cohort}
            columns = {column for _, column in cohort}
            read = len(panels) * case.height * case.depth
            total += read + len(columns) * case.width * case.depth + len(cohort) * case.height * case.width
            weight += read
            shifted += sum(tile * GAP % PERIOD != 0 for tile in panels)
            regions = set()
            for tile in panels:
                address = tile * (tile_bytes + GAP)
                regions.update(range(address // PERIOD, (address + tile_bytes - 1) // PERIOD + 1))
            extra += len(regions) - len(panels) * (tile_bytes // PERIOD)
        assert case.depth * 2 % PERIOD == 0 and case.depth % case.unroll == 0
        assert case.height * case.unroll * 2 % PERIOD == 0 and case.height % (256 // case.unroll) == 0
        vectors = case.unroll // 8
        dense = [(lane // vectors * case.depth + lane % vectors * 8) * 2 for lane in range(32)]
        strip = [(lane // vectors * case.unroll + lane % vectors * 8) * 2 for lane in range(32)]
        assert len({offset // GAP % (PERIOD // GAP) for offset in dense}) == 1
        assert strip == list(range(0, 512, 16))
        panel = 1 + shifted * (PERIOD // 2) / total
        ratio = 1 + (GAP / 512 - 1) * (2 * case.unroll / case.depth) * weight / total
        print(name, 'panel/on, strip/panel, strip/on:', *(f'{100 * (value - 1):+.3f}%'
                                                           for value in (panel, ratio, panel * ratio)))
        print(f'  shifted tiles {shifted}, extra regions in union {extra}, '
              f'union panel/on {100 * extra * (PERIOD // 2) / total:+.4f}%')
        for granularity in (64, 128, 256):
            counts = [len({offset // granularity for offset in layout}) for layout in (dense, strip)]
            print(f'  {granularity}B aligned chunks per A wave: {counts[0]} -> {counts[1]}')


def stage():
    target = BUILD / 'strip-python'
    shutil.copytree(BUILD / 'panel-python', target, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))
    writer = target / 'tensilelite/KernelWriterAssembly.py'
    source = writer.read_text()
    names = tuple(sorted(item['kernelName'] for item in solutions(PANEL).values()))
    row = '        moduleLoadStridedBatch.add(SAddCU32(dst=sgpr("SrdA+1"), src0=sgpr("SrdA+1"), src1=0))'
    advance = '        module.add(gsuComponent.graIncrements(self, kernel, loopIdx, tP))'
    assert source.count(row) == source.count(advance) == 1
    source = source.replace(row, row + '''
        moduleLoadStridedBatch.add(SMovB32(dst=self.strideRef(tc, tP["tileIdx"]), src=kernel["DepthU"]))''')
    source = source.replace(advance, advance + f'''
        if tc == "A" and self.states.kernelName in {names!r}:
          module.add(SMovB32(dst=sgpr("GlobalReadIncsA+0"), src=2*kernel["MacroTile0"]*kernel["DepthU"]))''')
    writer.write_text(source)


def check():
    assert solutions(STRIP) == solutions(PANEL)
    cases = {solutions(PANEL)[case.index]['kernelName']: case for case in CASES.values()}
    folders = [root / 'build_tmp' / root.name.upper() / 'assembly' for root in (PANEL, STRIP)]
    print(*folders, sep='\n')
    entries, again = [{path.name for path in folder.glob('*.s')} for folder in folders]
    assert entries == again and len(entries) == 732
    changed = set()
    for name in sorted(entries):
        before, after = [(folder / name).read_text() for folder in folders]
        if before == after:
            continue
        before, after = normalize(before), normalize(after)
        if before == after:
            continue
        symbol = re.search(r'^\.globl (\S+)', before, re.M)[1]
        case = cases[symbol]
        diff = list(difflib.unified_diff(before.splitlines(), after.splitlines(), name, name, lineterm=''))
        print(*diff, sep='\n', flush=True)
        inserted = [line[1:].strip() for line in diff[2:] if line.startswith('+')]
        assert not any(line.startswith('-') for line in diff[2:])
        assert inserted == [f's_mov_b32 s[sgprStrideA0I], {case.unroll}',
                            f's_mov_b32 s[sgprGlobalReadIncsA+0], {2 * case.height * case.unroll}']
        changed.add(symbol)
    assert changed == cases.keys()
    assert unbundle(STRIP) != unbundle(PANEL)
    print(f'{len(entries)} assemblies; {len(changed)} strip differences; linked payload differs.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = {'stage': stage, 'check': check, 'predict': predict}
    parser.add_argument('command', choices=commands)
    action = parser.parse_args().command
    assert action == 'predict' or SESSION == 'codex-remap-r2'
    commands[action]()

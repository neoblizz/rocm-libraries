#!/usr/bin/env python3
"""Usage: build.sh square or square.py check. Guarded square transpose of WGM coordinates."""

import difflib
import json
import re
import shutil
import subprocess
import sys

from generate import linked, lookup, normalize, replace_once, unbundle
from panel import BUILD, CELLS, DATA, PINS, digest, ensure


CONTROL = BUILD / 'base'
EDIT = BUILD / 'square'
OUTPUT = DATA / 'square'
WIDTH = {1514: 8, 7886: 8, 9468: 8, 10132: 8, 10555: 2}


def check_map():
    total = 0
    for name, cell in CELLS.items():
        if cell.index not in WIDTH:
            continue
        width = WIDTH[cell.index]
        across, bands = cell.rows // cell.pin.height, cell.columns // cell.pin.width
        ensure(width == min(8, bands) and across % width == bands % width == 0, 'square guard')
        seen, shifts = set(), {}
        effective = min(32, cell.period // 256)
        for serial in range(cell.groups):
            band, within = divmod(serial, across * width)
            old_row, lane = divmod(within, width)
            old_col = band * width + lane
            delta = (old_row ^ old_col) & (width - 1)
            row, col = old_row ^ delta, old_col ^ delta
            ensure(row < across and col < bands and (row, col) not in seen, 'tile alias or overflow')
            seen.add((row, col))
            ensure(row % width == lane == serial % width, 'wrong phase')
            square = serial // (width * width)
            shift = (old_col - row % width) % effective
            ensure(shift == shifts.setdefault(square, shift), 'relative phase changed')
        ensure(len(seen) == cell.groups, 'incomplete map')
        total += cell.groups
        print(name, len(seen), 'tiles, translations', sorted(set(shifts.values())))
    print('Checked', total, 'issued groups')


def stage():
    check_map()
    OUTPUT.mkdir(exist_ok=True)
    original = BUILD / 'release/tensilelite-generator/python'
    target = BUILD / 'square-python'
    shutil.copytree(original, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))
    writer = target / 'tensilelite/KernelWriterAssembly.py'
    symbols = {entry['kernelName']: WIDTH[index] for index, (entry, _) in lookup(CONTROL).items() if index in WIDTH}
    marker = '      module.add(DefaultWGM(self, kernel, sgprWGM))\n'
    insertion = f'''      squareWidth = {symbols!r}.get(self.states.kernelName)
      if squareWidth:
        with self.allocTmpSgpr(1, tag="squareXor") as scratch:
          delta = sgpr(scratch.idx)
          row = sgpr("WorkGroup0")
          column = sgpr("WorkGroup1")
          module.add(SXorB32(dst=delta, src0=row, src1=column, comment="square delta"))
          module.add(SAndB32(dst=delta, src0=delta, src1=squareWidth-1, comment="square mask"))
          module.add(SXorB32(dst=row, src0=row, src1=delta, comment="square row"))
          module.add(SXorB32(dst=column, src0=column, src1=delta, comment="square column"))
'''
    writer.write_text(replace_once(writer.read_text(), marker, marker + insertion))


def compare():
    folders = [root / 'build_tmp' / root.name.upper() / 'assembly' for root in (CONTROL, EDIT)]
    print(*folders, sep='\n')
    inventories = [{entry.name for entry in folder.glob('*.s')} for folder in folders]
    ensure(len(inventories[0]) == 820 and inventories[0] == inventories[1], 'assembly frame')
    changed = set()
    with (OUTPUT / 'asm.diff').open('w') as result:
        for filename in sorted(inventories[0]):
            before, after = [(folder / filename).read_text() for folder in folders]
            if before == after:
                continue
            before, after = map(normalize, (before, after))
            if before == after:
                continue
            symbol, = re.findall(r'^\.globl (\S+)', before, re.M)
            index, = [index for index, pin in PINS.items() if pin.symbol == digest(symbol.encode())]
            ensure(index in WIDTH and index not in changed, 'changed scope')
            changed.add(index)
            ensure(after.count('// square ') == 4 and f', {WIDTH[index]-1} ' in next(
                line for line in after.splitlines() if '// square mask' in line), 'wrong square')
            diff = list(difflib.unified_diff(before.splitlines(True), after.splitlines(True), filename, filename, n=0))
            ensure(len(diff) == 11 and diff[2].startswith('@@ ') and all(line.startswith('+') for line in diff[3:]),
                   'not a single eight-instruction insertion')
            ensure([line[1:].split()[0] for line in diff[3:]] == [
                's_wait_alu', 's_xor_b32', 's_wait_alu', 's_delay_alu', 's_and_b32', 's_wait_alu', 's_xor_b32', 's_xor_b32'],
                'unexpected setup instructions')
            result.writelines(diff)
    ensure(changed == WIDTH.keys(), 'missing changed symbol')


def check():
    check_map()
    compare()
    base, edited = lookup(CONTROL), lookup(EDIT)
    ensure(base == edited, 'metadata changed')
    manifest = json.loads((DATA / 'manifest.json').read_text())
    images = {}
    for index, width in WIDTH.items():
        entry, bundle = edited[index]
        if bundle not in images:
            images[bundle] = unbundle(EDIT, bundle)
        image = images[bundle]
        item = manifest[str(index)]
        item['images'][1] = digest(image.read_bytes())
        ensure(item['images'][0] != item['images'][1], 'unchanged object')
        item['loop'][1] = linked(image, entry['kernelName'], 0)
        ensure(item['loop'][0] == item['loop'][1], 'hot loop counts')
        table = subprocess.check_output(['nm', '-D', '--defined-only', image], text=True)
        start, = [int(line.split()[0], 16) for line in table.splitlines() if line.endswith(' T ' + item['symbol'])]
        text = subprocess.check_output(['/opt/rocm/llvm/bin/llvm-objdump', '-d', f'--start-address={start}',
                                        f'--stop-address={start+14000}', image], text=True)
        scalar = [line.split('//')[0].strip() for line in text.splitlines() if line.startswith('\ts_')]
        ops = '\n'.join(line for line in scalar if not line.startswith(('s_wait_', 's_delay_')))
        pattern = (r's_xor_b32 (s\d+), (s\d+), (s\d+)\ns_and_b32 \1, \1, ' + str(width-1)
                   + r'\ns_xor_b32 \2, \2, \1\ns_xor_b32 \3, \3, \1')
        matches = re.findall(pattern, ops)
        ensure(len(matches) == 1 and len(set(matches[0])) == 3, 'missing linked exchange')
        print(index, 'linked square width', width, 'registers', matches[0])
    del manifest['10475']
    (OUTPUT / 'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    {'stage': stage, 'check': check}[sys.argv[1]]()

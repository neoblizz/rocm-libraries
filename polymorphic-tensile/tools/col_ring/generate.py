#!/usr/bin/env python3
"""Usage: generate.py stage|check. Private generator copy only; never install ring/library."""

import difflib
import json
import re
import shutil
import subprocess
import sys
import textwrap
import zlib

import msgpack

from panel import BUILD, CELLS, DATA, PINS, SHIPPED, digest, ensure


def lookup(root):
    found = {}
    for record in (root / 'library/gfx1201').glob('*_SAB_SCD_SAV_UA_Type_*_Alik_Bljk_Cijk_Dijk_gfx1201.dat.zlib'):
        library = msgpack.unpackb(zlib.decompress(record.read_bytes()), strict_map_key=False)
        for entry in library['solutions']:
            for index, pin in PINS.items():
                if pin.uid != entry['solutionUid']:
                    continue
                ensure(index not in found and entry['libraryLogicIndex'] == pin.source, 'source pin')
                ensure(root != SHIPPED or entry['index'] == index, 'full index')
                ensure(digest(entry['kernelName'].encode()) == pin.symbol, 'wrong symbol')
                properties = entry['sizeMapping']
                expected = dict(workAssignment='StaticGrid', macroTile=[pin.height, pin.width, 1],
                                depthU=pin.depth, DirectToVgprA=False, DirectToVgprB=True,
                                staggerUMapping=int(index != 10475), staggerU=32,
                                staggerStrideShift=2 if pin.depth == 32 else 1,
                                workGroupMapping=8, workGroupMappingXCC=1, LocalSplitU=1,
                                workGroup=[32, 8 if index == 10555 else 4, 1],
                                globalSplitU=1 if pin.dtype == 'hh' else -1,
                                PrefetchGlobalRead=1 if index == 10555 else 2, CUOccupancy=2)
                ensure(all(properties[key] == value for key, value in expected.items()), 'changed graph')
                found[index] = (entry, record.with_suffix('').with_suffix('.co').name)
    ensure(found.keys() == PINS.keys(), f'incomplete pins in {root}: {list(found)}')
    ensure(len({item['index'] for item, _ in found.values()}) == len(PINS), 'aliased index')
    return found


def replace_once(text, mark, replacement):
    ensure(text.count(mark) == 1, f'generator drift: {mark}')
    return text.replace(mark, replacement)


def stage():
    original = BUILD / 'release/tensilelite-generator/python'
    target = BUILD / 'ring-python'
    shutil.copytree(original, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))
    names = tuple(sorted(entry['kernelName'] for entry, _ in lookup(BUILD / 'base').values()))
    guard = f'self.states.kernelName in {names!r}'
    writer = target / 'tensilelite/KernelWriter.py'
    source = writer.read_text()
    marker = '    self.states.srdShiftLeft["B"] = kernel["GlobalReadVectorWidthB"] if not kernel["UseSubtileImpl"] else 0\n'
    writer.write_text(replace_once(source, marker, marker + f'''    if {guard}:
      self.states.srdShiftLeft["A"] = self.states.srdShiftLeft["B"] = 0
'''))
    assembly = target / 'tensilelite/KernelWriterAssembly.py'
    source = assembly.read_text()
    start = source.index('      if self.states.asmCaps["s_sub_u64"]', source.index('  def calculateStagger('))
    end = source.index('      # Apply stagger offset to A/B SRD', start)
    source = source[:start] + f'      if not ({guard}):\n' + textwrap.indent(source[start:end], '  ') + source[end:]
    marker = '        # add a wrap increment, if needed:\n'
    source = replace_once(source, marker, f'''        if {guard}:
          if tc not in ("A", "B"):
            raise ValueError("ring requires two dense inputs")
          base = sgpr("Srd%s+0"%tc)
          stride = sgpr("GlobalReadIncs%s+%u"%(tc, loopIdx))
          imod.add(SAddU32(dst=base, src0=base, src1=stride, comment="ring advance"))
          imod.add(SAndN2B32(dst=base, src0=base, src1=sgpr("WrapU%s+0"%tc), comment="ring modulo"))
          return
''' + marker)
    assembly.write_text(source)
    print(f'Private aligned full-tile K ring only: {len(names)} symbols')


def check_math():
    counts = 0
    for case in CELLS.values():
        period = case.period
        ensure(period > 0 and period & (period - 1) == 0, 'non-binary period')
        ensure(case.depth % case.pin.depth == 0 and case.rows % case.pin.height == 0
               and case.columns % case.pin.width == 0, 'tail or edge')
        step = case.pin.depth * (period // case.depth)
        for width in (case.pin.height, case.pin.width):
            ensure(width % 2 == 0, 'odd tile')
            for base in (0, 2 * period, 2**32 - 2 * period):
                for offset in range(0, period, step):
                    after = ((base + offset + step) & 0xffffffff) & ~period
                    ensure(after == base + (offset + step) % period, 'ring failed')
                    ensure((width - 1) * period + step <= width * period - offset, 'limit failed')
                    counts += 1
    print(f'Checked {counts} phase/limit transitions')


def normalize(text):
    labels = {}
    return re.sub(r'label_[A-Za-z0-9_]+', lambda match: labels.setdefault(match[0], f'LBL{len(labels)}'), text)


def compare(roots):
    folders = [root / 'build_tmp' / root.name.upper() / 'assembly' for root in roots]
    print(*folders, sep='\n')
    sets = [{source.name for source in folder.glob('*.s')} for folder in folders]
    ensure(sets[0] and sets[0] == sets[1] == sets[2], 'assembly inventory')
    resources = {}
    with (DATA / 'asm.diff').open('w') as output:
        for filename in sorted(sets[0]):
            raw = [(folder / filename).read_text() for folder in folders]
            if raw[0] == raw[1] == raw[2]:
                continue
            before, repeat, after = map(normalize, raw)
            ensure(before == repeat, f'baseline drift {filename}')
            if before == after:
                continue
            symbol, = re.findall(r'^\.globl (\S+)', before, re.M)
            index, = [index for index, pin in PINS.items() if pin.symbol == digest(symbol.encode())]
            ensure(index not in resources and f'.globl {symbol}\n' in after, 'assembly scope')
            ensure('ring modulo' in after and 'Is this the wrapIter?' not in after, 'old wrap')
            prepads = [line.split('//')[0].strip() for line in after.splitlines() if 'pre-pad to make room' in line]
            ensure(prepads and all(line.endswith(', 0') for line in prepads)
                   and 'add prepad for pointer shift' not in after, 'prepad survives')
            def allocated(text):
                return [int(re.search(r'\.amdhsa_' + label + r' (\d+)', text)[1])
                        for label in ('next_free_vgpr', 'next_free_sgpr', 'group_segment_fixed_size')]
            resources[index] = [allocated(before), allocated(after)]
            output.writelines(difflib.unified_diff(before.splitlines(True), after.splitlines(True), filename, filename))
    ensure(resources.keys() == PINS.keys(), 'not all six variants changed')
    print(f'{len(sets[0])} files per arm, 0 repeat drift, {len(resources)} changed')
    return resources


def unbundle(root, filename):
    image = root / (filename[:-3] + '.hsaco')
    bundle = root / 'library/gfx1201' / filename
    subprocess.run(['/opt/rocm/llvm/bin/clang-offload-bundler', '--type=o', f'--input={bundle}',
                    '--targets=hipv4-amdgcn-amd-amdhsa--gfx1201', '--unbundle', f'--output={image}'], check=True)
    return image


def linked(image, symbol, ring):
    table = subprocess.check_output(['nm', '-D', '--defined-only', image], text=True)
    exports = [(int(line.split()[0], 16), line.split()[-1]) for line in table.splitlines() if ' T ' in line]
    start, = [address for address, name in exports if name == symbol]
    ensure(sum(address == start for address, _ in exports) == 1, 'aliased export')
    stop = min((address for address, _ in exports if address > start), default=start+24000)
    disassembly = subprocess.check_output(['/opt/rocm/llvm/bin/llvm-objdump', '-d', f'--start-address={start}',
                                          f'--stop-address={min(stop, start+24000)}', image], text=True)
    entry = re.search(r'^([0-9a-f]+) <([^>]+)>:', disassembly, re.M)
    ensure(entry and int(entry[1], 16) == start and entry[2] in (symbol, 'label_ASM_Start'), 'wrong linked entry')
    prefix, tail = disassembly.split('s_cbranch_scc0 label_LoopBeginL', 1)
    target = int(re.search(r'// ([\da-fA-F]+): BFA1([\da-fA-F]{4})', tail)[1], 16)
    branch = int(re.search(r'// [\da-fA-F]+: BFA1([\da-fA-F]{4})', tail)[1], 16)
    first = target + 4 + 4 * (branch - 65536)
    ensure(start < first < target, 'loop bounds')
    body = [line.split()[0] for line in prefix.splitlines() if (token := re.search(r'// ([\da-fA-F]+):', line))
            and int(token[1], 16) >= first] + ['s_cbranch_scc0']
    masks = sum(opcode in ('s_and_not1_b32', 's_andn2_b32') for opcode in body)
    ensure(masks == 4 * ring and body.count('s_cselect_b32') == 12 * (not ring), 'linked ring fingerprint')
    return [len(body), sum(opcode.startswith('s_') for opcode in body),
            sum(opcode.startswith('v_wmma') for opcode in body), sum(opcode.startswith('buffer_load') for opcode in body)]


def check():
    check_math()
    roots = [BUILD / name for name in ('base', 'repeat', 'ring')]
    resources = compare(roots)
    shipped = lookup(SHIPPED)
    base, repeat, ring = map(lookup, roots)
    ensure(base == repeat, 'repeated metadata')
    images = {}
    manifest = {}
    for index, (entry, bundle) in base.items():
        expected, original = shipped[index]
        ensure(bundle == original and entry == {**expected, 'index': entry['index']}, 'shipped vs scoped metadata')
        edited, candidate = ring[index]
        ensure(bundle == candidate, 'changed bundle')
        normalized = dict(edited, sizeMapping=dict(edited['sizeMapping'],
                          MathClocksUnrolledLoop=entry['sizeMapping']['MathClocksUnrolledLoop']))
        ensure(entry == normalized, 'changed parameters')
        if bundle not in images:
            plain, again, folded = [unbundle(root, bundle) for root in roots]
            ensure(plain.read_bytes() == again.read_bytes() != folded.read_bytes(), 'image compare')
            images[bundle] = [plain, folded]
        body = [linked(image, entry['kernelName'], variant) for variant, image in enumerate(images[bundle])]
        ensure(body[0][0] == PINS[index].instructions * 2 and body[0][2:] == body[1][2:], 'loop change')
        manifest[index] = dict(scoped=entry['index'], uid=entry['solutionUid'], bundle=bundle,
                               symbol=entry['kernelName'], shape=entry['sizeMapping']['macroTile'],
                               images=[digest(image.read_bytes()) for image in images[bundle]],
                               resources=resources[index], loop=body)
        print(index, entry['index'], body, resources[index])
    (DATA / 'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    {'stage': stage, 'check': check}[sys.argv[1]]()

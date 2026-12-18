#!/usr/bin/env python3
"""Usage: tools/gfx1201_9/remap.sh NEW_DIR (private, CPU-only). Never use these objects with dense A."""

import argparse
from collections import defaultdict
import difflib
from pathlib import Path
import re
import shutil

import yaml

from codex_remap.panels import GAP, normalize
from codex_review_library import read, unbundle
from gfx1201_9.panel import BUILD, CASES, OUT, SOURCE, read_lines, recovery
from graph_origami.evidence import encode, publish, require, sha
from graph_origami.panel import uid_string


MANIFEST = OUT / 'remap.json'
GENERATOR = BUILD / 'tensilelite-generator/python'
VARIANTS = ('dense', 'repeat', 'panel', 'strip')


def packed(cases=CASES):
    return {row['uid']: row for row in read_lines(cases) if row['cohort'].startswith('pack')}


def edit(source, variant):
    """Specialize codex_remap/{panels,strips}.py:stage to this already filtered set of UIDs."""
    marker = '      moduleLoadGeneralBatch.add(scalarMultiply64Bpe(tileStart, tileStart, tP["bpeGR"], stmp, "tileStart"))'
    advance = '        module.add(gsuComponent.graIncrements(self, kernel, loopIdx, tP))'
    require(variant in ('panel', 'strip') and source.count(marker) == source.count(advance) == 1 and GAP == 256,
            'unrecognized release generator')
    prologue = '''      if tc == "A":
        moduleLoadStridedBatch.add(SLShiftLeftB32(dst=sgpr(stmp), src=sgpr("WorkGroup0"), shiftHex=8))
        moduleLoadStridedBatch.add(SAddU32(dst=sgpr("SrdA+0"), src0=sgpr("SrdA+0"), src1=sgpr(stmp)))
        moduleLoadStridedBatch.add(SAddCU32(dst=sgpr("SrdA+1"), src0=sgpr("SrdA+1"), src1=0))
'''
    if variant == 'strip':
        prologue += '        moduleLoadStridedBatch.add(SMovB32(dst=self.strideRef(tc, tP["tileIdx"]), src=kernel["DepthU"]))\n'
        source = source.replace(advance, advance + '''
        if tc == "A":
          module.add(SMovB32(dst=sgpr("GlobalReadIncsA+0"), src=2*kernel["MacroTile0"]*kernel["DepthU"]))''')
    return source.replace(marker, prologue + marker)


def stage(work, cases=CASES):
    groups = defaultdict(list)
    for row in packed(cases).values():
        require(recovery(row) == row['cohort'], 'ineligible packed input')
        groups[row['file']].append(row)
    output = work / 'logic/gfx1201/GridBased'
    output.mkdir(parents=True)
    for name, rows in groups.items():
        table = yaml.load((SOURCE / name).read_bytes(), Loader=yaml.CSafeLoader)
        require(isinstance(table, list) and table[-1] == 'GridBased', 'unexpected YAML format')
        states = {state['SolutionIndex']: state for state in table[5]}
        lookup = {tuple(shape): choice for shape, choice in table[7]}
        table[5], table[7] = [], []
        for local, row in enumerate(rows):
            shape = (row['M'], row['N'], 1, row['K'])
            index, perf = lookup[shape]
            require(index == row['logic_index'] and states[index]['SolutionUID'] == row['uid'], 'not incumbent')
            table[5].append(dict(states[index], SolutionIndex=local))
            table[7].append([list(shape), [local, perf]])
        (output / name).write_text(yaml.dump(table, Dumper=yaml.CSafeDumper, default_flow_style=None, sort_keys=False))
    for variant in ('panel', 'strip'):
        folder = work / (variant + '-python')
        shutil.copytree(GENERATOR, folder, ignore=shutil.ignore_patterns('__pycache__'))
        writer = folder / 'tensilelite/KernelWriterAssembly.py'
        writer.write_text(edit(writer.read_text(), variant))


def compare(left, right, row, variant):
    before, after = normalize(left), normalize(right)
    delta = list(difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm=''))
    if variant == 'repeat':
        require(not delta, 'nondeterministic control')
        return []
    added = [line[1:].split('//')[0].strip() for line in delta[2:] if line.startswith('+')]
    require(added and not any(line.startswith('-') for line in delta[2:]), 'non-additive edit')
    if variant == 'panel':
        first = re.fullmatch(r's_lshl_b32 (s\d+), s\[sgprWorkGroup0\], (?:8|0x8)', added[0])
        require(first and added[1:] == ['s_wait_alu depctr_sa_sdst(0)', 's_delay_alu instid0(SALU_CYCLE_1)',
                                        f's_add_u32 s[sgprSrdA+0], s[sgprSrdA+0], {first[1]}',
                                        's_addc_u32 s[sgprSrdA+1], s[sgprSrdA+1], 0'], ('unexpected panel', added))
    else:
        height, _, step = row['mt']
        require(added == [f's_mov_b32 s[sgprStrideA0I], {step}',
                          f's_mov_b32 s[sgprGlobalReadIncsA+0], {2 * height * step}'], ('unexpected strip', added))
    return added


def objects(work, variant, rows):
    directory = work / variant
    assembly = {}
    for path in sorted((directory / 'build_tmp').glob('*/assembly/*.s')):
        text = path.read_text()
        for symbol in re.findall(r'^\.globl (\S+)', text, re.M):
            require(symbol not in assembly, 'repeated generated symbol')
            assembly[symbol] = text
    result = {}
    for lib in sorted((directory / 'library/gfx1201').glob('TensileLibrary_*_Type_*.dat.zlib')):
        folder = directory / lib.stem.split('.')[0]
        folder.mkdir(exist_ok=True)
        kernels = unbundle(lib.with_suffix('').with_suffix('.co'), 1201, folder)
        image = folder / 'bundle.hsaco'
        for record in read(lib)['solutions']:
            uid = uid_string(record['solutionUid'])
            row, name = rows[uid], record['kernelName']
            require(uid not in result and sha(encode(record['sizeMapping'])) == row['size_sha256'], 'mapping drift')
            code = kernels[name].rstrip(b'\0')
            artifact = dict(module=str(image.relative_to(work)), image=sha(image.read_bytes()),
                            symbol=sha(name.encode()), code=sha(code), code_bytes=len(code))
            result[uid] = artifact, name, assembly[name]
    require(result.keys() == rows.keys(), 'private object set mismatch')
    return result


def check(work, write, cases=CASES):
    rows = packed(cases)
    require(rows, 'empty assembly comparison')
    emitted = {variant: objects(work, variant, rows) for variant in VARIANTS}
    verified = {}
    for uid, row in rows.items():
        before, name, previous = emitted['dense'][uid]
        require(before['code'] == row['code'], (uid, 'baseline text differs from shipped body'))
        proof = dict(dense=before, asm=sha(normalize(previous).encode()))
        for variant in VARIANTS[1:]:
            data, actual_name, current = emitted[variant][uid]
            require(actual_name == name, 'variant changed symbol')
            changes = compare(previous, current, row, variant)
            require((before['code'] == data['code']) == (variant == 'repeat'), 'machine code delta')
            proof[variant] = dict(data, added=changes)
            previous = current
        (work / f'{uid}.symbol').write_text(name)
        verified[uid] = proof
    publish(cases.resolve().with_name(MANIFEST.name), encode(verified), write)
    print(f'{len(rows)} ship = dense = repeat; panel and strip diffs verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['stage', 'check'])
    parser.add_argument('work', type=Path)
    parser.add_argument('--cases', type=Path, default=CASES)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work, args.cases)
    else:
        check(args.work, args.write, args.cases)

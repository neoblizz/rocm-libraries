#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.dense mixed|equality|epilogue."""

import argparse
from collections import Counter
from functools import lru_cache
from pathlib import Path

import msgpack

from eval10 import library
from graph_origami.evidence import parse, require, sha
from perfwave9 import inventory
from perfwave9.panel import save
from tcov11 import census, releases, serial, tables as sources


CACHE = census.DATA / 'index'
TARGETS = {'x4m': 'mixed', 'x4e': 'equality', 'x4v': 'equality', 'x4p': 'epilogue'}
EPILOGUES = {('Scalar', 1, 1, 'Hipblaslt_all'): 'full', ('', 0, 0, 'None'): 'plain',
             ('Scalar', 0, 0, 'None'): 'ab', ('Scalar', 1, 0, 'None'): 'bias',
             ('Vector', 1, 1, 'Hipblaslt_all'): 'vector'}


def folder(name):
    return releases.folder(name)


def screen(target):
    return parse((census.OUT / (target + '-dense.json')).read_bytes())['files']


@lru_cache(maxsize=None)
def groups(extension):
    target = TARGETS[extension]
    files = screen(target)
    eligible = {item['release'] for path, item in files.items() if item['fresh']
                and ('_SABV_' in path) == (extension == 'x4v')}
    records = parse(census.OUTPUT.read_bytes())['files']
    residual = parse(census.RESIDUAL.read_bytes())['files']
    groups = {}
    for path, item in files.items():
        name = item['release']
        if name not in eligible:
            continue
        stored, entry = records[path], residual[path]
        group = groups.setdefault(name, {})
        require(all(stored[field] == entry[field] for field in ('family', 'dtype', 'layout', 'solutions', 'keys'))
                and item['source'] == entry['source'] and stored['layout'] not in group, 'census drift')
        group[stored['layout']] = dict(entry, path=path, **stored)
    require(groups.keys() == eligible and groups, 'empty or missing extension')
    return groups


def tables(names):
    return inventory.tables({name: folder(name) for name in names})


def contract(problem, extension):
    left, right = (problem[side + 'Type'] for side in 'ab')
    pair = (problem['computeInputTypeA'], problem['computeInputTypeB'])
    output = problem['dType']
    xf32 = extension == 'x4p' and left == 'Float'
    require(problem['computeType'] == 'Float' and problem['cType'] == output
            and bool(problem['highPrecisionAccumulate']) == (not xf32)
            and problem['stridedBatched'] and not any(problem[key] for key in ('groupedGemm', 'sparse', 'useGradient',
            'useE', 'outputAmaxD', 'swizzleTensorA', 'swizzleTensorB')), 'not dense FP32 accumulation')
    fields = tuple(problem[key] for key in ('useScaleAB', 'useBias', 'useScaleAlphaVec', 'activationType'))
    require(fields in EPILOGUES and problem['useScaleCD'] == (output == 'Float8_fnuz') and
            (not problem['useBias'] or ('Float' in problem['biasDataTypeWhiteList'] and problem['biasSrcWhiteList'] == [3])),
            'unproved epilogue')
    mode = EPILOGUES[fields]
    if extension == 'x4p':
        require(left == right == output and left in ('BFloat16', 'Half', 'Float') and pair == (left, right)
                and mode == 'plain' and problem['f32XdlMathOp'] == ('XFloat32' if xf32 else 'Float'),
                'not a plain BF16, Half or XF32 MAC')
    elif extension == 'x4m':
        require({left, right} == {'Half', 'Float8_fnuz'} and pair == ('Half', 'Half') and output == 'Half'
                and mode in ('full', 'plain'), 'not mixed fp8/half with half MAC')
    else:
        require(left == 'Float8_fnuz' and right in ('Float8_fnuz', 'BFloat8_fnuz') and pair == (left, right)
                and output in ('BFloat16', 'Float8_fnuz', 'Half', 'Float') and (extension == 'x4v') == (mode == 'vector'),
                'not FNUZ Equality')
    return mode


def build(job, extension):
    name, path, prefix = job
    group = groups(extension)[name]
    sources.build(name, group, 4)
    meta, items, choices = serial.read(job, group)
    current = screen(TARGETS[extension])[meta['path']]
    require(all(current[field] == value for field, value in meta.items()), 'changed table since supply audit')
    problem = inventory.read(path / (prefix + '.dat.zlib'))['solutions'][0]['problemType']
    mode = contract(problem, extension)
    header = dict(meta, file=Path(meta['path']).name, bodies=meta['symbols'], kernels=len(items), epilogue=mode)
    for kernel in items.values():
        kernel.update(epilogue=mode, family=meta['family'], extension=extension, refused=[])
    for shape, index, refusal in choices:
        if refusal:
            items[index]['refused'].append([list(shape), refusal])
    raw = msgpack.packb([header, items, [(shape, index) for shape, index, _ in choices]])
    dest = CACHE / name / (prefix + '.mpk')
    dest.parent.mkdir(exist_ok=True, parents=True)
    save(dest, raw, not dest.exists())
    return load(job)


def load(job):
    name, path, prefix = job
    raw = (CACHE / name / (prefix + '.mpk')).read_bytes()
    header, items, choices = msgpack.unpackb(raw, strict_map_key=False)
    require(header['release'] == name and header['table'] == sha((path / (prefix + '.dat.zlib')).read_bytes())
            and header['image'] == sha((path / (prefix + '.co')).read_bytes())
            and header['path'] == 'gfx942/' + header['family'] + '/' + header['file']
            and header['source'] == sha((census.prior.BASE / header['path']).read_bytes())
            and header['keys'] == len(choices) and header['kernels'] == len(items), 'source or library changed')
    return header, items, choices


def schedule(kernel, blocked):
    return serial.guard(kernel, blocked or {})


def source_macro(shape, kernel):
    """Source strata precede schedule and history guards, including duplicate logic indices."""
    if [list(shape), 'ambiguous_logic_index'] in kernel['refused']:
        return 'ambiguous-index'
    return census.prior.macro_class(*map(int, kernel['macro'].split('|')[2:4]))


def candidate(shape, kernel, blocked):
    for key, refusal in kernel['refused']:
        if list(shape) == key:
            return refusal, None
    if shape[2] != 1:
        return 'outside_X1_batch', None
    reason, row = library.candidate(shape, kernel, blocked)
    if row is not None:
        row['cell']['dtypeB'] = kernel['dtypeB']
        row.update(code=kernel['abi']['code'], logic_file='gfx942/' + kernel['family'] + '/' + kernel['filename'],
                   **{key: kernel[key] for key in ('scale_ab', 'scale_cd', 'bias', 'epilogue', 'extension')})
    return reason, row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=set(TARGETS.values()))
    args = parser.parse_args()
    for extension, target in TARGETS.items():
        if target == args.target:
            counts = Counter()
            for job in tables(sorted(groups(extension))):
                header, items, choices = build(job, extension)
                counts.update(files=1, keys=len(choices), solutions=len(items))
            print(extension, counts)

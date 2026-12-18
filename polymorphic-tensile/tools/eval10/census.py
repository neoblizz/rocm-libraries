#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.census [--jobs 3] [--write]

Enumerate the gfx942 source population, independently of launchable releases.
"""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import re

import yaml

from eval10 import panel
from graph_origami.evidence import ROOT, git, require, sha
from perfwave9.inventory import FAMILY
from perfwave9.panel import compact, save
from steer8.wave2_sample import size_class


PIN = '117f0c31d76373f47f6f0789eefcb00ebf3fd1ad'
TREE = '0fcb214f3758e4fe1e584658e7d6e1fac0dae742'
BASE = FAMILY.parent
OUTPUT = panel.OUT / 'l-census.json'
TYPES = ('f32', 'f64', 'c32', 'c64', 'f16', 'i8x4', 'i32', 'bf16', 'i8', 'i64', 'xf32', 'f8n', 'b8n',
         'f8b8n', 'b8f8n', 'f8', 'b8', 'f8b8', 'b8f8', 'f6', 'b6', 'f4', 'e8', 'e5m3', 'i4')
REASONS = {'FreeSize': 'free_size_no_exact_incumbent', 'StreamK': 'stream_k_not_static',
           'Experimental': 'experimental_selector'}
FIELDS = re.compile(rb'^(?:  )?(SolutionUID|SolutionIndex|MacroTile0|MacroTile1|DepthU): (\S+)', re.M)
KEY = re.compile(rb'\n- - \[([0-9, ]+)\]\n  - \[(\d+),')


def macro_class(height, width):
    area = height * width
    return 'small' if area <= 4096 else 'medium' if area <= 16384 else 'large'


def section(raw, field):
    start = raw.index(b'\n' + field + b':\n') + len(field) + 2
    end = re.compile(rb'\n[A-Za-z][A-Za-z0-9_]*:').search(raw, start)
    return raw[start:end.start() if end else len(raw)]


def axes(problem):
    types = [TYPES[problem.get('DataType' + operand, problem['DataType'])] for operand in 'AB']
    types.append(TYPES[problem['DestDataType']])
    layout = ''.join('T' if problem['Transpose' + operand] else 'N' for operand in 'AB')
    return '/'.join(types), layout


def reason(problem, dtype):
    if problem.get('GroupedGemm') or not problem.get('StridedBatched'):
        return 'not_strided_dense'
    if problem.get('Sparse') or problem.get('SwizzleTensorA') or problem.get('SwizzleTensorB'):
        return 'sparse_or_swizzled'
    if dtype not in ('f16/f16/f16', 'bf16/bf16/bf16', 'f16/f16/f32', 'bf16/bf16/f32', 'f32/f32/f32'):
        return 'input_or_output_type'
    if problem['DataType'] != problem.get('DataTypeA', problem['DataType']):
        return 'converted_mfma_type'
    if dtype.startswith('f32/') and problem.get('F32XdlMathOp') != 10:
        return 'not_xfloat32_math'
    if any(problem.get(key) for key in ('UseScaleAB', 'UseScaleCD', 'OutputAmaxD', 'UseE', 'Gradient')):
        return 'scale_aux_amax_or_gradient'
    if not (problem.get('UseBias') == 1 and problem.get('BiasSrc') == 'D' and problem.get('UseScaleAlphaVec')
            and problem.get('Activation') and problem.get('ActivationType') == 'hipblaslt_all'):
        return 'different_epilogue_abi'
    return 'check_serialized_release'


def source_cells(raw):
    solutions = {}
    entries = section(raw, b'Solutions').split(b'\n- ')[1:]
    for entry in entries:
        fields = dict(FIELDS.findall(entry))
        index = int(fields[b'SolutionIndex'])
        tile = [int(fields[key]) for key in (b'MacroTile0', b'MacroTile1', b'DepthU')]
        if index in solutions:
            solutions[index] = None, None, 'ambiguous-index'
        else:
            solutions[index] = fields[b'SolutionUID'].decode(), tile, macro_class(*tile[:2])
    exact = section(raw, b'ExactLogic')
    counts, witnesses = Counter(), {}
    for match in KEY.finditer(exact):
        shape = tuple(map(int, match[1].split(b',')))
        rows, cols, batch, depth = shape[:4]
        index = int(match[2])
        uid, tile, macro = solutions.get(index, (None, None, 'missing-index'))
        cell = macro + '/' + size_class(rows, cols, depth)
        if not counts[cell]:
            witnesses[cell] = dict(index=index, uid=uid, tile=tile, key=shape)
        counts[cell] += 1
    require(counts and sum(counts.values()) == exact.count(b'\n- - '), 'unparsed source key')
    return dict(solutions=len(entries), keys=sum(counts.values()), strata=counts, first_exact=witnesses)


def inspect(job):
    path, blob = job
    raw = (BASE / path).read_bytes()
    digest = hashlib.sha1(f'blob {len(raw)}\0'.encode())
    digest.update(raw)
    require(blob == digest.hexdigest(), 'changed source: ' + path)
    family, method, _ = path.split('/', 2)
    item = dict(blob=blob, sha256=sha(raw))
    if family != 'gfx942':
        require(re.fullmatch(r'gfx942_\d+cu', family), 'unknown CU family')
        return path, dict(item, reason='different_cu_count')
    problem = yaml.load(section(raw, b'ProblemType'), Loader=yaml.CSafeLoader)
    dtype, layout = axes(problem)
    item.update(dtype=dtype, layout=layout, math=problem.get('F32XdlMathOp'))
    if method in REASONS:
        return path, dict(item, reason=REASONS[method])
    require(method in ('GridBased', 'Equality'), 'unknown matching family')
    try:
        return path, dict(item, reason=reason(problem, dtype), **source_cells(raw))
    except Exception as error:
        raise ValueError(path) from error


def census(jobs):
    ref = PIN + ':' + BASE.relative_to(ROOT.parent).as_posix()
    require(git('rev-parse', ref) == TREE, 'different aquavanjaram tree')
    tasks = []
    for line in git('ls-tree', '-r', ref).splitlines():
        mode, kind, blob, name = line.split()
        require(mode == '100644' and kind == 'blob' and name.endswith('.yaml'), 'not a logic file')
        tasks.append((name, blob))
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        files = dict(pool.map(inspect, tasks))
    require(len(files) == len(tasks) == 859, 'incomplete logic census')
    return dict(schema='eval10/logic-census/1', revision=PIN, tree=TREE, base=BASE.relative_to(ROOT.parent).as_posix(),
                file_count=len(files), families=Counter(name.split('/')[0] for name in files),
                reasons=Counter(item['reason'] for item in files.values()),
                scope='Source population only. first_exact is an illustrative YAML key per file and stratum, '
                      'not a serialized launch, price or holdout. Eligible releases are further screened in l-screen.json.',
                axes='A/B/D dtype, A/B transpose, MT0*MT1 <=4096/<=16384/larger, max(M,N) and K <=512/<=4096/larger.',
                exact_keys=sum(item.get('keys', 0) for item in files.values()), files=files)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=3)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = census(args.jobs)
    raw = compact(result)
    save(OUTPUT, raw, args.write)
    print(sha(raw), len(raw), result['families'], result['reasons'], result['exact_keys'])

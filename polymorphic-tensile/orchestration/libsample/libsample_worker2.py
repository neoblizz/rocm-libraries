#!/usr/bin/env python3
"""Usage: python3 orchestration/libsample/libsample_worker2.py SHARD_JSON OUT_JSONL

Untimed single-split checks from a checkout under ptpool. Discover one incumbent,
join its index and UID to the deployed library, then re-attest every pinned check.
"""
from functools import lru_cache
import json
from math import prod
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from orchestration.libsample import libsample_batch as batch
from codex_review_library import encoded, read
from graph_core import effective_su, resolved_gsu, ceil_div


def run(args, lib):
    env = dict(os.environ, LD_LIBRARY_PATH=f'{batch.BUILD}/library:/opt/rocm/lib',
               HIPBLASLT_TENSILE_LIBPATH=str(lib))
    return subprocess.run([batch.CLIENTS / 'hipblaslt-bench', *args], env=env,
                          capture_output=True, text=True, timeout=180)


def check(row, lib, args):
    case = batch.problem(row)
    result = run(['-m', str(row['M']), '-n', str(row['N']), '-k', str(row['K']),
                  '--precision', row['precision'], '--transA', case['transA'], '--transB', case['transB'],
                  '--print_kernel_info', '-i', '1', '-j', '0', *args], lib)
    if result.returncode:
        raise ValueError(f'bench exit {result.returncode}')
    if result.stderr.strip():
        raise ValueError('bench diagnostic')
    (fields, identity), = batch.parse(result)
    if not identity[1] or not batch.matches(case, fields):
        raise ValueError('missing UID or problem mismatch')
    return fields, identity


def incumbent(row, lib):
    return check(row, lib, ['--algo_method', 'heuristic', '--requested_solution', '1'])[1]


@lru_cache(maxsize=2)
def catalog(lib):
    directory = lib / 'Tensile/library/gfx942'
    tables = read(directory / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib')
    entries = {}
    for table in tables.values():
        for item in read(directory / (table + '.dat.zlib'))['solutions']:
            if item['index'] in entries:
                raise ValueError('duplicate solution index')
            entries[item['index']] = {key: item[key] for key in ('index', 'solutionUid', 'sizeMapping')}
    return entries


def solution(lib, index):
    return catalog(lib)[index]


def predict(row, size):
    """No name-token defaults: even SU=0 needs a complete serialized launch."""
    stagger, mapping, split, shift, prefetch, depth = (size.get(key) for key in (
        'staggerU', 'staggerUMapping', 'globalSplitU', 'staggerStrideShift', 'PrefetchGlobalRead', 'depthU'))
    if (not all(type(value) is int for value in (stagger, mapping, split, shift, prefetch, depth))
            or not 0 <= stagger < 256 or stagger & (stagger - 1) or mapping not in (0, 1)
            or split not in (-1, 1) or not 0 <= shift <= 31 or stagger << shift >= 2**32
            or prefetch < 0 or depth <= 0 or row.get('batch', 1) != 1
            or size.get('workAssignment') != 'StaticGrid' or size.get('tileProcessingStrategy') != 'None'):
        raise ValueError('unsupported or missing launch fields')
    width, height, batch_tile = size['macroTile']
    if batch_tile != 1 or min(width, height) <= 0:
        raise ValueError('invalid macro tile')
    cell = dict(arch='gfx942', M=row['M'], N=row['N'], K=row['K'], MT0=width, MT1=height, DU=depth,
                GSU=split, GA=size['globalAccumulation'], sync_per_wg=size['synchronizerSizePerWG'],
                wg_threads=prod(size['workGroup']), packBatchDims=size.get('packBatchDims', 0))
    if resolved_gsu(cell) != 1:
        raise ValueError('auto GSU outside single-split scope')
    effective = effective_su(stagger, shift, row['K'], depth, 1, prefetch)
    tiles = ceil_div(row['M'], width) if mapping == 0 else ceil_div(row['N'], height)
    axes = ['rows', 'cols'] if min(effective, tiles) < 2 else ['cols' if mapping == 0 else 'rows']
    return dict(axis_su_on=axes, uso1=['rows', 'cols'])


def uniform(row, lib, identity, uso, axis):
    fields, actual = check(row, lib, ['--algo_method', 'index', '--solution_index', str(identity[0]),
                                     '--uniform_summation_order', uso, '--uniform_check', axis,
                                     '--initialization', 'norm_dist'])
    if actual != identity:
        raise ValueError('incumbent changed')
    verdict = fields.get('row_uniform' if axis == 'row' else 'col_uniform')
    if verdict not in ('pass', 'FAIL', 'skip'):
        raise ValueError('missing gate verdict')
    return verdict


def evaluate(row):
    record = {key: row[key] for key in ('id', 'file', 'layout', 'dtype', 'size_class', 'M', 'N', 'K', 'logic_index')}
    record.update(logic_name_mt=row['mt'], gpu=os.environ.get('PT_GPU'), t0=time.time(),
                  library='GridBased' if row['dtype'] == 'f16' else 'Equality')
    lib = batch.INPUTS / record['library']
    stage = 'discovery'
    try:
        identity = incumbent(row, lib)
        index, uid, name = identity
        stage = 'launch'
        item = solution(lib, index)
        if item['index'] != index or encoded(item['solutionUid']) != uid:
            raise ValueError('serialized incumbent mismatch')
        size = item['sizeMapping']
        record.update(solution_index=index, uid=uid, kernel=name, su=size['staggerU'], sum=size['staggerUMapping'],
                      kernel_mt='x'.join(map(str, [*size['macroTile'][:2], size['depthU']])),
                      gsu_requested=size['globalSplitU'], prediction=predict(row, size), gsu=1)
        stage = 'gate'
        observed = {tag: uniform(row, lib, identity, 'on' if uso else 'off', axis)
                    for uso, axis, tag in batch.GATES}
        batch.score(record, observed)
    except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as error:
        record.update(status='invalid', stage=stage, reason=str(error) if isinstance(error, ValueError)
                      else type(error).__name__)
    record['dt'] = time.time() - record['t0']
    return record


def main(shard, output):
    rows = json.loads(Path(shard).read_bytes())
    with open(output, 'a') as stream:
        for row in rows:
            print(json.dumps(evaluate(row)), file=stream, flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:])

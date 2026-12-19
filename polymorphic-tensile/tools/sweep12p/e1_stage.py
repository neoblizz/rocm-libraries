"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.e1_stage >PRIVATE/e1.json."""

import json
from functools import lru_cache

from eval12 import pool
from graph_origami.evidence import parse, require, verified


@lru_cache(maxsize=1)
def source(panel):
    rows = parse(verified(pool.path(panel, 'plan.json'), 'HEAD'))['rows']
    packets = verified(pool.path(panel, 'packets.tsv'), 'HEAD').decode().splitlines()
    return {row['id']: row for row in rows}, packets


def flags(row):
    types = dict(fp8='f8_fnuz_r', bf8='bf8_fnuz_r', f16='f16_r', bf16='bf16_r', f32='f32_r')
    shape = row['cell']
    a_type, b_type, out = (types[key] for key in (shape['dtype'], shape['dtypeB'], row['out']))
    require(shape['batch'] == 1 and row['wire'] in ('x1', 'x3f', 'x4e'), 'unexpected E1 binding')
    args = (f"-m {shape['M']} -n {shape['N']} -k {shape['K']} --batch_count 1 "
            f"--transA {shape['transA']} --transB {shape['transB']} --a_type {a_type} --b_type {b_type} "
            f"--c_type {out} --d_type {out} --compute_type f32_r --alpha 1 --beta 0 --c_equal_d "
            f"--api_method cpp --algo_method index --solution_index {row['index']} --print_kernel_info "
            '--uniform_summation_order 1 --workspace 268435456 --bias_vector --bias_type f32_r').split()
    if row['scale_ab'] == 'Scalar':
        args.extend(['--scaleA', '1', '--scaleB', '1'])
    if row['scale_cd']:
        args.extend(['--scaleC', '1', '--scaleD', '1'])
    return dict(S=args, T=[*args, '--splitk', str(row['parts'])])


def payload():
    sample = parse(verified(pool.path('P01', '').parent / 'e1-sample.json', 'HEAD'))
    jobs = []
    for item in sorted(sample['sample'], key=lambda row: row['panel']):
        rows, packets = source(item['panel'])
        row = rows[item['case']]
        records = [line.split() for line in packets if line.startswith(row['id'] + ' ')]
        jobs.append(dict(item, directory=pool.BINARIES[row['wire']], flags=flags(row), records=records,
                         scale_cd=row['scale_cd'], ga=row['ga'], natural=row['natural'], parts=row['parts']))
    return sorted(jobs, key=lambda row: row['case'])


if __name__ == '__main__':
    print(json.dumps(payload(), separators=(',', ':'), sort_keys=True))

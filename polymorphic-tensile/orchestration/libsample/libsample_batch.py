#!/usr/bin/env python3
"""Usage: ptpool.sh run GPU python3 libsample_batch.py SHARD_JSON NEW_OUT_JSONL

Use the wave-1 hipblaslt-bench client, once per library chunk for incumbent
discovery, then once for all four pinned checks of each resolved problem.
"""
import argparse
from collections import deque
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time


BUILD = Path.home() / 'pt-fe3/build-gfx942'
CLIENTS = BUILD / 'clients'
INPUTS = Path.home() / 'pt-data/codex-detaxis/work/axis/inputs'
GATES = ((0, 'row', 'su_on_rows'), (0, 'column', 'su_on_cols'),
         (1, 'row', 'uso1_rows'), (1, 'column', 'uso1_cols'))


def problem(row):
    precision = row['precision']
    if (row['dtype'], precision) not in (('f16', 'f16_r'), ('bf16', 'bf16_r')) or row.get('batch', 1) != 1:
        raise ValueError('expected wave-1 single GEMM f16 or bf16')
    trans_a, trans_b = row['layout']
    return dict(function='matmul', M=row['M'], N=row['N'], K=row['K'], transA=trans_a, transB=trans_b,
                a_type=precision, b_type=precision, c_type=precision, d_type=precision,
                compute_type='c_f32_r', scale_type='f32_r', iters=1, cold_iters=0,
                initialization='hpl', requested_solution_num=1, algo_method=0, print_kernel_info=True)


def gates(case, index):
    return [dict(case, initialization='norm_dist', algo_method=2, solution_index=index,
                 uniform_summation_order=uso, uniform_check=axis) for uso, axis, tag in GATES]


def bench(library, cases):
    env = dict(os.environ, LD_LIBRARY_PATH=f'{BUILD}/library:/opt/rocm/lib',
               HIPBLASLT_TENSILE_LIBPATH=str(INPUTS / library))
    tests = ''.join('- ' + json.dumps(dict(case, name=f'pool_{pos}')) + '\n'
                    for pos, case in enumerate(cases))
    with tempfile.TemporaryDirectory() as directory:
        data = Path(directory) / 'cases.data'
        subprocess.run(['python3', CLIENTS / 'hipblaslt_gentest.py', '-t', CLIENTS / 'hipblaslt_template.yaml',
                        '-o', data], input=tests, text=True, check=True, timeout=60)
        return subprocess.run([CLIENTS / 'hipblaslt-bench', '--data', data], env=env, text=True,
                              capture_output=True, check=True, timeout=180 + 10 * len(cases))


def parse(result):
    blocks = re.split(r'(?m)^\[\d+\]:', result.stdout)[1:]
    for block in blocks:
        header, values = block.splitlines()[:2]
        fields = dict(zip(header.split(','), values.strip().split(','), strict=True))
        index = re.search(r'--Solution index:\s+(\d+)', block)
        name = re.search(r'--Solution name:\s+(\S+)', block)
        uid = re.search(r'--Solution UID:\s+(\S+)', block)
        if not index or not name:
            raise ValueError('incomplete solution identity')
        yield fields, (int(index[1]), uid[1] if uid else None, name[1])


def matches(case, fields):
    return all(fields[key.lower() if key in ('M', 'N', 'K') else key] == str(case[key])
               for key in ('M', 'N', 'K', 'transA', 'transB', 'a_type', 'b_type', 'c_type', 'd_type'))


def discover(cases, result):
    pending = deque(parse(result))
    identities = []
    for case in cases:
        if pending and matches(case, pending[0][0]):
            identities.append(pending.popleft()[1])
        else:
            identities.append(None)
    if pending or identities.count(None) != result.stderr.count('NO solution found!'):
        raise ValueError('discovery rows do not match requested problems')
    return identities


def token(name, key):
    match = re.search(r'_' + key + r'(n?\d+)(?:_|$)', name)
    return int(match[1].replace('n', '-')) if match else None


def predict(row, library, identity, start):
    rec = {key: row[key] for key in ('id', 'file', 'layout', 'dtype', 'size_class', 'M', 'N', 'K', 'logic_index')}
    rec.update(library=library, logic_name_mt=row['mt'], gpu=os.environ['PT_GPU'], t0=start)
    if identity is None:
        return dict(rec, status='no_incumbent')
    index, uid, name = identity
    stagger, mapping = token(name, 'SU'), token(name, 'SUM')
    tile = re.search(r'_MT(\d+x\d+x\d+)_', name)
    axes = ['rows', 'cols'] if not stagger else ['rows' if mapping else 'cols']
    rec.update(solution_index=index, uid=uid, su=stagger, sum=mapping, kernel_mt=tile[1] if tile else None,
               sk=token(name, 'SK'), kernel=name[:60], prediction=dict(axis_su_on=axes, uso1=['rows', 'cols']))
    return rec


def score(rec, observed):
    rec['observed'] = observed
    if any(value not in ('pass', 'FAIL') for value in observed.values()):
        rec['status'] = 'invalid'
        return
    passed = [axis for axis in ('rows', 'cols') if observed['su_on_' + axis] == 'pass']
    predicted = rec['prediction']['axis_su_on']
    rec.update(status='ok', axis_ok=all(axis in passed for axis in predicted), axis_exact=passed == predicted,
               uso1_ok=all(observed['uso1_' + axis] == 'pass' for axis in rec['prediction']['uso1']))


def run_chunk(rows, library):
    start = time.time()
    cases = [problem(row) for row in rows]
    identities = discover(cases, bench(library, cases))
    records = [predict(row, library, identity, start) for row, identity in zip(rows, identities)]
    checks = [gate for case, identity in zip(cases, identities) if identity is not None
              for gate in gates(case, identity[0])]
    if checks:
        results = deque(parse(bench(library, checks)))
        if len(results) != len(checks):
            raise ValueError('missing or extra uniform check')
        for case, identity, rec in zip(cases, identities, records):
            if identity is None:
                continue
            observed = {}
            for _, axis, tag in GATES:
                fields, actual = results.popleft()
                if actual != identity or not matches(case, fields):
                    raise ValueError(f"{rec['id']}: incumbent or problem changed during {tag}")
                verdict = fields['row_uniform' if axis == 'row' else 'col_uniform']
                if verdict not in ('pass', 'FAIL', 'skip'):
                    raise ValueError(f'unexpected uniform check: {verdict}')
                observed[tag] = verdict
            score(rec, observed)
    amortized = (time.time() - start) / len(records)
    for rec in records:
        rec['dt'] = amortized
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('shard', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--chunk', type=int, default=32)
    args = parser.parse_args()
    if not os.environ.get('PT_GPU') or os.environ.get('HIP_VISIBLE_DEVICES') != os.environ['PT_GPU']:
        parser.error('run under ptpool.sh run GPU')
    if os.getenv('HIPBLASLT_TUNING_FILE') or args.chunk < 1:
        parser.error('tuning must be disabled and chunk positive')
    rows = json.loads(args.shard.read_text())
    with args.output.open('x') as output:
        for start in range(0, len(rows), args.chunk):
            chunk = rows[start:start + args.chunk]
            records = [None] * len(chunk)
            for dtype, library in [('bf16', 'Equality'), ('f16', 'GridBased')]:
                positions = [pos for pos, row in enumerate(chunk) if row['dtype'] == dtype]
                if positions:
                    results = run_chunk([chunk[pos] for pos in positions], library)
                    for pos, rec in zip(positions, results):
                        records[pos] = rec
            if None in records:
                raise ValueError('unsupported dtype or incomplete chunk')
            for rec in records:
                print(json.dumps(rec), file=output)
            output.flush()
    print('done', len(rows))


if __name__ == '__main__':
    main()

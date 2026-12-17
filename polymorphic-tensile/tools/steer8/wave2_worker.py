#!/usr/bin/env python3
"""Wave-2 untimed bitwise gates on one pool GPU (run under ptpool.sh run GPU; HIP_VISIBLE_DEVICES == PT_GPU).

Usage: python3 wave2_worker.py SHARD_JSON NEW_OUT_JSONL --libdir NAME=DIR [--libdir ...] [--chunk 32]
Adapted from pt/codex-poolbatch orchestration/libsample/libsample_batch.py (batched hipblaslt-bench datafile path).
Changes for wave 2: per-row a/b/c/d types (HSS/BSS keep a float destination), one library per row ('lib' key),
full kernel name and UID recorded, the discovered incumbent is compared with the frozen expected index and UID,
'skip' accepted only for a single-line axis (M==1 rows, N==1 cols) and recorded as vacuous.
Predictions are NOT computed here: they are frozen in sample.json before launch and copied into each record.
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
GATES = ((0, 'row', 'su_on_rows'), (0, 'column', 'su_on_cols'),
         (1, 'row', 'uso1_rows'), (1, 'column', 'uso1_cols'))
TYPE = {'f16': 'f16_r', 'bf16': 'bf16_r', 'f32': 'f32_r'}


def problem(row):
    ta, tb = row['layout']
    return dict(function='matmul', M=row['M'], N=row['N'], K=row['K'], transA=ta, transB=tb,
                a_type=TYPE[row['dtype']], b_type=TYPE[row['dtype']], c_type=TYPE[row['out']],
                d_type=TYPE[row['out']], compute_type='c_f32_r', scale_type='f32_r', iters=1, cold_iters=0,
                initialization='hpl', requested_solution_num=1, algo_method=0, print_kernel_info=True)


def gates(case, index):
    return [dict(case, initialization='norm_dist', algo_method=2, solution_index=index,
                 uniform_summation_order=uso, uniform_check=axis) for uso, axis, tag in GATES]


def bench(libdir, cases):
    env = dict(os.environ, LD_LIBRARY_PATH=f'{BUILD}/library:/opt/rocm/lib', HIPBLASLT_TENSILE_LIBPATH=str(libdir))
    tests = ''.join('- ' + json.dumps(dict(case, name=f'w2_{pos}')) + '\n' for pos, case in enumerate(cases))
    with tempfile.TemporaryDirectory() as directory:
        data = Path(directory) / 'cases.data'
        subprocess.run(['python3', CLIENTS / 'hipblaslt_gentest.py', '-t', CLIENTS / 'hipblaslt_template.yaml',
                        '-o', data], input=tests, text=True, check=True, timeout=120)
        return subprocess.run([CLIENTS / 'hipblaslt-bench', '--data', data], env=env, text=True,
                              capture_output=True, check=True, timeout=300 + 20 * len(cases))


def parse(result):
    for block in re.split(r'(?m)^\[\d+\]:', result.stdout)[1:]:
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


def uid_number(uid):
    v = 0
    for ch in uid[2:]:
        v = v * 62 + '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'.index(ch)
    return v


def run_chunk(rows, libdir):
    start = time.time()
    cases = [problem(row) for row in rows]
    identities = discover(cases, bench(libdir, cases))
    records = []
    for row, identity in zip(rows, identities):
        rec = {k: row[k] for k in ('id', 'lib', 'dtype', 'out', 'tok', 'layout', 'M', 'N', 'K', 'size_class',
                                   'cell', 'cls', 'index', 'uid', 'prediction')}
        rec.update(gpu=os.environ['PT_GPU'], t0=start)
        if identity is None:
            rec['status'] = 'no_incumbent'
        else:
            index, uid, name = identity
            rec.update(found_index=index, found_uid=uid, kernel=name,
                       identity_ok=(index == row['index'] and uid is not None and uid_number(uid) == row['uid']))
        records.append(rec)
    checks = [gate for case, identity in zip(cases, identities) if identity is not None
              for gate in gates(case, identity[0])]
    if checks:
        results = deque(parse(bench(libdir, checks)))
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
                observed[tag] = fields['row_uniform' if axis == 'row' else 'col_uniform']
            rec['observed'] = observed
            vac = {'rows': rec['M'] == 1, 'cols': rec['N'] == 1}
            bad = [t for t, v in observed.items() if v not in ('pass', 'FAIL')
                   and not (v == 'skip' and vac[t.split('_')[-1]])]
            rec['status'] = 'invalid' if bad else ('ok' if rec['identity_ok'] else 'incumbent_mismatch')
    for rec in records:
        rec['dt'] = (time.time() - start) / len(records)
    return records


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('shard', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--libdir', action='append', required=True)
    ap.add_argument('--chunk', type=int, default=32)
    a = ap.parse_args()
    if not os.environ.get('PT_GPU') or os.environ.get('HIP_VISIBLE_DEVICES') != os.environ['PT_GPU']:
        ap.error('run under ptpool.sh run GPU')
    if os.getenv('HIPBLASLT_TUNING_FILE') or a.chunk < 1:
        ap.error('tuning must be disabled and chunk positive')
    libdirs = dict(item.split('=', 1) for item in a.libdir)
    rows = json.loads(a.shard.read_text())
    with a.output.open('x') as output:
        for lib in sorted({row['lib'] for row in rows}):
            mine = [row for row in rows if row['lib'] == lib]
            for start in range(0, len(mine), a.chunk):
                chunk = mine[start:start + a.chunk]
                try:
                    recs = run_chunk(chunk, Path(libdirs[lib]).expanduser())
                except Exception as err:            # isolate: one row per process, record the failing row
                    print('chunk failed, isolating rows:', repr(err)[:300], flush=True)
                    recs = []
                    for row in chunk:
                        try:
                            recs += run_chunk([row], Path(libdirs[lib]).expanduser())
                        except Exception as err1:
                            recs.append(dict({k: row[k] for k in ('id', 'lib', 'dtype', 'out', 'layout', 'M', 'N',
                                                                  'K', 'cell', 'cls', 'index', 'uid', 'prediction')},
                                             status='error', error=repr(err1)[:500], gpu=os.environ['PT_GPU']))
                for rec in recs:
                    print(json.dumps(rec), file=output)
                output.flush()
    print('done', len(rows))


if __name__ == '__main__':
    main()

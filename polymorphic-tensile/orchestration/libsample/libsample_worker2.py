#!/usr/bin/env python3
"""Library-scale untimed bitwise gates on one GPU (HIP_VISIBLE_DEVICES set by ptpool).
Usage: libsample_worker2.py SHARD_JSON OUT_JSONL
Incumbent = the solution hipBLASLt selects (heuristic, requested_solution 1) for the Logic ExactLogic problem.
Predictions are computed from the incumbent's kernel-name tokens and written before any gate launch."""
import json, os, re, subprocess, sys, time
B = os.path.expanduser('~/pt-fe3/build-gfx942')
BENCH = B + '/clients/hipblaslt-bench'
INP = os.path.expanduser('~/pt-data/codex-detaxis/work/axis/inputs/')
shard, outp = sys.argv[1], sys.argv[2]
rows = json.load(open(shard))
env0 = dict(os.environ, LD_LIBRARY_PATH=B + '/library:/opt/rocm/lib')
TRANS = {'NN': ('N', 'N'), 'TN': ('T', 'N'), 'NT': ('N', 'T'), 'TT': ('T', 'T')}

def run(args, lib, timeout=180):
    env = dict(env0, HIPBLASLT_TENSILE_LIBPATH=lib)
    t = time.time()
    try:
        p = subprocess.run([BENCH] + args, env=env, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout + p.stderr, time.time() - t
    except subprocess.TimeoutExpired:
        return -9, 'timeout', time.time() - t

def problem(r):
    ta, tb = TRANS[r['layout']]
    return ['-m', str(r['M']), '-n', str(r['N']), '-k', str(r['K']), '--precision', r['precision'], '--transA', ta, '--transB', tb]

def incumbent(r, lib):
    rc, out, _ = run(problem(r) + ['--algo_method', 'heuristic', '--requested_solution', '1', '--print_kernel_info', '-i', '1', '-j', '0'], lib)
    idx = re.search(r'--Solution index:\s+(-?\d+)', out)
    name = re.search(r'--Solution name:\s+(\S+)', out)
    uid = re.search(r'--Solution UID:\s+(\S+)', out)
    return (int(idx.group(1)) if idx else None), (name.group(1) if name else None), (uid.group(1) if uid else None)

def tok(name, key):
    m = re.search(r'_' + key + r'(n?\d+)(?:_|$)', name)
    if not m: return None
    v = m.group(1)
    return -int(v[1:]) if v.startswith('n') else int(v)

def uniform(r, lib, idx, uso, axis):
    rc, out, dt = run(problem(r) + ['--algo_method', 'index', '--solution_index', str(idx), '--uniform_summation_order', uso,
        '--uniform_check', axis, '--initialization', 'norm_dist', '-i', '1', '-j', '0'], lib)
    res = None
    for line in out.splitlines():
        mm = re.search(r',(pass|FAIL|skip),', line)
        if mm: res = mm.group(1)
    if res is None:
        res = 'refused' if ('INVALID' in out or 'NO solution' in out) else ('error' if rc != 0 else 'unknown')
    return res

def predict(su, mp, gsu_name):
    if su in (None, 0):
        off = ['rows', 'cols']
    else:
        off = ['cols'] if (mp or 0) == 0 else ['rows']
    return dict(axis_su_on=off, uso1=['rows', 'cols'])

t_start = time.time()
with open(outp, 'a') as fo:
    for r in rows:
        rec = dict(id=r['id'], file=r['file'], layout=r['layout'], dtype=r['dtype'], size_class=r['size_class'],
                   M=r['M'], N=r['N'], K=r['K'], logic_index=r['logic_index'], logic_name_mt=r['mt'],
                   gpu=os.environ.get('PT_GPU'), t0=time.time())
        libname = 'GridBased' if r['dtype'] == 'f16' else 'Equality'
        lib = INP + libname; rec['library'] = libname
        idx, name, uid = incumbent(r, lib)
        if idx is None or idx < 0 or not name:
            rec['status'] = 'no_incumbent'
        else:
            su, mp = tok(name, 'SU'), tok(name, 'SUM')
            mt = re.search(r'_MT(\d+)x(\d+)x(\d+)_', name)
            rec.update(solution_index=idx, uid=uid, su=su, sum=mp, kernel_mt=('x'.join(mt.groups()) if mt else None),
                       sk=tok(name, 'SK'), kernel=name[:60])
            pred = predict(su, mp, name); rec['prediction'] = pred   # frozen before gates
            obs = {}
            for uso, tag in (('off', 'su_on'), ('on', 'uso1')):
                for axis, ax in (('row', 'rows'), ('column', 'cols')):
                    obs[f'{tag}_{ax}'] = uniform(r, lib, idx, uso, axis)
            rec['observed'] = obs
            bad = [k for k, v in obs.items() if v not in ('pass', 'FAIL')]
            if bad:
                rec['status'] = 'invalid'
            else:
                rec['status'] = 'ok'
                pres = [ax for ax in ('rows', 'cols') if obs[f'su_on_{ax}'] == 'pass']
                rec['axis_ok'] = all(obs[f'su_on_{ax}'] == 'pass' for ax in pred['axis_su_on'])
                rec['axis_exact'] = pres == pred['axis_su_on']
                rec['uso1_ok'] = all(obs[f'uso1_{ax}'] == 'pass' for ax in pred['uso1'])
        rec['dt'] = time.time() - rec['t0']
        fo.write(json.dumps(rec) + '\n'); fo.flush()
print('done', len(rows), round(time.time() - t_start, 1))

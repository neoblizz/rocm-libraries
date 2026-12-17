#!/usr/bin/env python3
"""Usage: python3 -B tools/steer9/residuals.py covariates FREEZE_COMMIT OUT.json
       python3 -B tools/steer9/residuals.py analyze COVARIATES.json MEASURED.json OUT.json

Steering S1.4/S1.5 (notes/claude-steer-9.md): pick the next Origami mechanism from perfwave9's per-pair residuals.

covariates: label-free. Reads graph/perfwave9/{plan,prices,jobs}.json at FREEZE_COMMIT, and for every
(row, edit, pair) writes the arms' grids, helper dispatches, workspace bytes and the ext/stock cycles. It also writes
the frozen ext log ratio and the S1.4 covariates x1..x4 (M1 fill, M2 dispatch/T_hat, M3 workspace/T_hat,
M4 starts lost; the memory-share factor of S1.4 is not in the frozen prices, so M4 uses starts only; M5 needs SK).
analyze: joins measured log ratios {"<row>|<edit>|<pair>": ln(B/A)} and applies the frozen rule: Spearman with a
permutation p-value per (edit, mechanism), Bonferroni, the predicted sign, and the C1-C3 contrasts on the split
optimism s.
"""
import json
import math
import random
import subprocess
import sys
from collections import defaultdict

CUS = 304
HBM_BYTES_PER_CYCLE = 5.3e12 / 2.1e9   # MI300X peak HBM3 bandwidth (5.3 TB/s) per 2.1 GHz reference cycle; spec value
ARM_FIELDS = 13                         # arm mode parts wgm mask index uidnum workspace grid threads symbol packet helper_grid


def show(commit, path):
    return json.loads(subprocess.check_output(['git', 'show', f'{commit}:polymorphic-tensile/{path}']))


def parse_arms(command):
    tok = command.split()
    narms = int(tok[7])
    arms, i = {}, 8
    for _ in range(narms):
        f = tok[i:i + ARM_FIELDS]
        helper_grid = int(f[12])
        arm = dict(mode=int(f[1]), parts=int(f[2]), wgm=int(f[3]), mask=int(f[4]), workspace=int(f[7]),
                   grid=int(f[8]), helper_grid=helper_grid, dispatches=1 + (helper_grid > 0))
        arms[f[0]] = arm
        i += ARM_FIELDS + (3 if helper_grid > 0 else 0)
    return arms


def fill(grid):
    return min(1.0, grid / CUS)


def covariates(commit, out):
    plan = show(commit, 'graph/perfwave9/plan.json')
    prices = show(commit, 'graph/perfwave9/prices.json')
    jobs = show(commit, 'graph/perfwave9/jobs.json')
    rows = {r['id']: r for r in plan['rows']}
    recs = {}
    for rid, job in jobs['jobs'].items():
        row, price = rows[rid], prices['rows'][rid]
        arms = parse_arms(job['command'])
        for edit, pairs in job['pairs'].items():
            for kind, pair in pairs.items():
                if not pair:
                    continue
                a, b = pair[0], pair[1]
                if a not in arms or b not in arms:
                    continue
                ca, cb = price['cycles'][a], price['cycles'][b]   # [stock, ext]
                that = ca[1]
                split_b = arms[b]['parts'] or row['natural']
                split_a = arms[a]['parts'] or row['natural']
                rec = dict(row=rid, edit=edit, kind=kind, pair=pair, tranche=job['tranche'], ga=row['ga'],
                           natural=row['natural'], tiles=row['tiles'], band=row['band'], layout=row['layout'],
                           size_class=row['size_class'], novel_macro=row['novel_macro'], g_a=split_a, g_b=split_b,
                           grid_a=arms[a]['grid'], grid_b=arms[b]['grid'], disp_a=arms[a]['dispatches'],
                           disp_b=arms[b]['dispatches'], ws_a=arms[a]['workspace'], ws_b=arms[b]['workspace'],
                           ext_a=that, ext_b=cb[1], stock_a=ca[0], stock_b=cb[0],
                           pred_ext=math.log(cb[1] / that), pred_stock=math.log(cb[0] / ca[0]),
                           x1=fill(arms[b]['grid']) - fill(arms[a]['grid']),
                           x2=(arms[b]['dispatches'] - arms[a]['dispatches']) / that,
                           x3=2 * (arms[b]['workspace'] - arms[a]['workspace']) / (HBM_BYTES_PER_CYCLE * that),
                           x4=(row['starts'] - 1) if (edit in ('su0', 'uso1') and kind == 'edit') else 0,
                           split_is_b=split_b > split_a)
                recs[f'{rid}|{edit}|{kind}'] = rec
    json.dump(dict(commit=commit, cus=CUS, hbm_bytes_per_cycle=HBM_BYTES_PER_CYCLE, pairs=recs),
              open(out, 'w'), sort_keys=True)
    by = defaultdict(int)
    for r in recs.values():
        by[(r['edit'], r['kind'])] += 1
    print(json.dumps({f'{e}/{k}': n for (e, k), n in sorted(by.items())}))


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y):
    rx, ry = ranks(x), ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    return sxy / math.sqrt(sxx * syy) if sxx and syy else float('nan')


def perm_p(x, y, n=10000, seed=9419):
    rho = spearman(x, y)
    if math.isnan(rho):
        return rho, float('nan')
    rng = random.Random(seed)
    yy = list(y)
    hits = 0
    for _ in range(n):
        rng.shuffle(yy)
        if abs(spearman(x, yy)) >= abs(rho) - 1e-12:
            hits += 1
    return rho, (hits + 1) / (n + 1)


def median(v):
    s = sorted(v)
    n = len(s)
    return float('nan') if not n else (s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2)


def analyze(cov_path, meas_path, out):
    cov = json.load(open(cov_path))['pairs']
    meas = json.load(open(meas_path))
    joined = []
    for key, m in meas.items():
        if key in cov and m is not None:
            rec = dict(cov[key])
            rec['meas'] = m
            rec['r'] = m - rec['pred_ext']
            rec['s'] = rec['r'] * (1 if rec['split_is_b'] else -1)
            joined.append(rec)
    result = dict(n_joined=len(joined), n_measured=len(meas), tests={}, contrasts={})
    edits = sorted({(r['edit'], r['kind']) for r in joined if r['kind'] == 'edit'})
    tests = []
    for edit, kind in edits:
        sub = [r for r in joined if r['edit'] == edit and r['kind'] == kind]
        if len(sub) < 30:
            continue
        for mech, xk in (('M1', 'x1'), ('M2', 'x2'), ('M3', 'x3'), ('M4', 'x4')):
            rr = [r for r in sub if r[xk] != 0]
            if len(rr) < 30:
                continue
            y = [r['s'] if edit.startswith('gsu') else r['r'] for r in rr]
            x = [r[xk] if not edit.startswith('gsu') else abs(r[xk]) for r in rr]
            rho, p = perm_p(x, y)
            tests.append(dict(edit=edit, mech=mech, n=len(rr), rho=rho, p=p, median_r=median([r['r'] for r in sub]),
                              n_edit=len(sub)))
    m = max(1, len(tests))
    for t in tests:
        t['p_bonf'] = min(1.0, t['p'] * m)
        t['qualifies'] = (t['rho'] > 0) and (t['p_bonf'] < 0.01)
    result['tests'] = tests
    gsu = [r for r in joined if r['edit'] == 'gsu' and r['kind'] == 'edit']
    for ga in (2, 3):
        g = [r for r in gsu if r['ga'] == ga]
        sat = [r for r in g if min(r['grid_a'], r['grid_b']) >= CUS]
        uns = [r for r in g if min(r['grid_a'], r['grid_b']) < CUS]
        result['contrasts'][f'GA{ga}'] = dict(n=len(g), median_s=median([r['s'] for r in g]),
                                              saturated_n=len(sat), saturated_median_s=median([r['s'] for r in sat]),
                                              unsaturated_n=len(uns), unsaturated_median_s=median([r['s'] for r in uns]))
    score = defaultdict(float)
    for t in tests:
        if t['qualifies']:
            score[t['mech']] += t['n_edit'] * abs(t['median_r'])
    result['choice'] = max(score, key=score.get) if score else None
    result['choice_scores'] = dict(score)
    json.dump(result, open(out, 'w'), indent=1, sort_keys=True)
    print(json.dumps(dict(n=len(joined), choice=result['choice'], scores=result['choice_scores'],
                          contrasts=result['contrasts']), indent=None)[:1500])


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == 'covariates':
        covariates(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 5 and sys.argv[1] == 'analyze':
        analyze(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        sys.exit(__doc__)

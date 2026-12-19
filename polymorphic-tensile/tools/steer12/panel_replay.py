#!/usr/bin/env python3
"""Usage: python3 -B tools/steer12/panel_replay.py REF DIR PANEL[,PANEL...] ARM BASE --seed N [--select KEY=VALUE ...] [--need]
       [--release-min KEY=VALUE] [--plan-select KEY=VALUE ...] [--prices [--sf0-min CYCLES]]

Steering's independent replay of a revealed panel's magnitude primary (eval12-style files): reads, at git REF,
DIR/PANEL-plan.json (row order = plan order), DIR/PANEL-release.json (rows[case] = {method: percent}) and
DIR/PANEL-labels.jsonl (first-pass 'observed' percent, 'floor_pp'), writes the paired rows in plan order to a
temporary JSONL and runs tools/steer10/score_replay.py ARM BASE with the given seed (10,000 paired body draws,
percentile interval). Several comma-separated PANELs are concatenated in the order given (rows in plan order
within each), as for the cumulative D19 tests. DIR is relative to polymorphic-tensile/ (e.g. graph/codex-sweep12p). --need keeps only rows
whose release carries both ARM and BASE (for partial arms such as D19's F2+GA3 and Fp8). --release-min KEY=VALUE keeps
only rows with release[KEY][case] >= VALUE (e.g. D19_s_f0_cycles=262144). --plan-select KEY=VALUE keeps only rows whose
plan row has str(row[KEY]) == VALUE (e.g. scale_ab=Scalar, an independent D19 eligibility check). --prices reads
DIR/PANEL-prices.json instead of a release (sweep12s layout: rows[case].delta_pct plus P1 = rows[case].predicted_delta);
--sf0-min then keeps rows with rows[case].cycles.S.F0 >= CYCLES. Read-only.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = subprocess.check_output(['git', '-C', HERE, 'rev-parse', '--show-toplevel'], text=True).strip()


def show(ref, path):
    return subprocess.check_output(['git', '-C', TOP, 'show', f'{ref}:polymorphic-tensile/{path}'], text=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ref')
    ap.add_argument('dir')
    ap.add_argument('panel')
    ap.add_argument('arm')
    ap.add_argument('base')
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--select', nargs='*', default=[])
    ap.add_argument('--need', action='store_true')
    ap.add_argument('--release-min', default=None)
    ap.add_argument('--plan-select', nargs='*', default=[])
    ap.add_argument('--prices', action='store_true')
    ap.add_argument('--sf0-min', type=float, default=None)
    a = ap.parse_args()
    psel = [kv.split('=', 1) for kv in a.plan_select]
    rows, missing, nplan = [], 0, 0
    for panel in a.panel.split(','):
        stem = f'{a.dir}/{panel}'
        plan = json.loads(show(a.ref, f'{stem}-plan.json'))['rows']
        sf0 = {}
        if a.prices:
            prow = json.loads(show(a.ref, f'{stem}-prices.json'))['rows']
            release = {}
            rel = {k: {**r['delta_pct'], 'P1': r['predicted_delta']} for k, r in prow.items()}
            sf0 = {k: r['cycles']['S']['F0'] for k, r in prow.items()}
        else:
            release = json.loads(show(a.ref, f'{stem}-release.json'))
            rel = release['rows']
        gate = None
        if a.release_min:
            key, floor = a.release_min.split('=', 1)
            gate = (release.get(key) or {}, float(floor))
        labels = {}
        for line in show(a.ref, f'{stem}-labels.jsonl').splitlines():
            if line.strip():
                r = json.loads(line)
                labels[r['case']] = r
        for row in plan:
            case = row['id']
            if case not in rel or case not in labels:
                missing += 1
                continue
            if a.need and not (a.arm in rel[case] and a.base in rel[case]):
                continue
            if gate and not (case in gate[0] and gate[0][case] >= gate[1]):
                continue
            if any(str(row.get(k)) != v for k, v in psel):
                continue
            if a.sf0_min is not None and not sf0.get(case, -1) >= a.sf0_min:
                continue
            lab = labels[case]
            rows.append({'case': case, 'natural': lab.get('natural'), 'parts': lab.get('parts'), 'ga': lab.get('ga'),
                         'logic_file': lab.get('logic_file'), 'observed': lab['observed'], 'floor': lab.get('floor_pp'),
                         'prices': rel[case]})
        nplan += len(plan)
    print(f'{a.panel}: plan rows {nplan}, paired {len(rows)}, without release or label {missing}')
    with tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False) as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
        tmp = fh.name
    try:
        cmd = [sys.executable, '-B', os.path.join(TOP, 'polymorphic-tensile/tools/steer10/score_replay.py'), tmp,
               a.arm, a.base, '--seed', str(a.seed), '--floor', 'floor', '--cell', 'ga']
        if a.select:
            cmd += ['--select'] + a.select
        out = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, text=True).stdout
        print('\n'.join(l for l in out.splitlines() if l.startswith(('rows', 'all:', 'primary')) or 'sign hits' in l))
    finally:
        os.unlink(tmp)


if __name__ == '__main__':
    main()

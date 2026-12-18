#!/usr/bin/env python3
"""Usage: python3 -B tools/steer11/coverage.py [--base PATH ...] PANEL=[REF:]PATH ...

Steering's coverage count for the STATUS Summary: distinct held-out MI300X incumbents and gfx942 logic files covered
(out of the 859 hashed gfx942 logic files, review-12 R3). Each PANEL file is a plan or coverage JSON whose 'rows' (list
or dict) carry 'logic_file' (or 'filename') and an identity ('uid', 'body', 'id'). With REF:PATH the file is read with
`git show REF:PATH` (PATH relative to polymorphic-tensile/); otherwise from the working tree. --base files are the
earlier phases' panels: they count toward the cumulative file union but not toward this phase's incumbents.
Reports per panel rows, distinct bodies and files; the phase union; files new against the base; cumulative files.
Registered is not timed: pass only panels whose labels exist when reporting 'timed'.
"""
import argparse
import json
import os
import subprocess

TOP = subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], text=True).strip()
PREFIX = 'polymorphic-tensile/'


def load(spec):
    ref, _, path = spec.rpartition(':') if ':' in spec else ('', '', spec)
    if ref:
        text = subprocess.check_output(['git', '-C', TOP, 'show', f'{ref}:{PREFIX}{path}'], text=True)
    else:
        text = open(os.path.join(TOP, PREFIX, path)).read()
    data = json.loads(text)
    rows = data.get('rows', data) if isinstance(data, dict) else data
    if isinstance(rows, dict):
        rows = list(rows.values())
    return rows


def norm(name):
    return name or None


def summarize(rows):
    files = {norm(r.get('logic_file') or r.get('filename')) for r in rows} - {None}
    bodies = {r.get('body') or r.get('uid') or r.get('id') for r in rows}
    return files, bodies


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', nargs='*', default=[])
    ap.add_argument('panels', nargs='+')
    a = ap.parse_args()
    base_files = set()
    for spec in a.base:
        files, _ = summarize(load(spec))
        base_files |= files
    out = {'base_files': len(base_files), 'panels': {}}
    phase_files, phase_bodies, phase_rows = set(), set(), 0
    for item in a.panels:
        name, _, spec = item.partition('=')
        rows = load(spec)
        files, bodies = summarize(rows)
        out['panels'][name] = {'rows': len(rows), 'bodies': len(bodies), 'files': len(files),
                               'new_files': len(files - base_files)}
        phase_files |= files
        phase_bodies |= bodies
        phase_rows += len(rows)
    out['phase'] = {'rows': phase_rows, 'bodies': len(phase_bodies), 'files': len(phase_files),
                    'new_files': len(phase_files - base_files)}
    out['cumulative_files'] = len(base_files | phase_files)
    out['denominator'] = 859
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Usage: cd polymorphic-tensile && python3 -B tools/steer11/abi_census.py [--json OUT]

Steering cross-check (read-only, CPU): for the gfx942 logic files that the phase-10 census
(graph/eval10/l-census.json, reason() in tools/eval10/census.py) refuses for operand/output type
or for scale/aux ABI, read each file's ProblemType and group by operand family and the ABI flags
the frozen interface would also have to bind (UseScaleAB, UseScaleCD, OutputAmaxD, full epilogue,
converted MFMA). Prints files and ExactLogic keys per group. No prices, launches or labels.
"""
import argparse
import collections
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CENSUS = ROOT / 'graph/eval10/l-census.json'
FP8 = {'f8n', 'b8n', 'f8b8n', 'b8f8n'}


def section(raw, field):
    start = raw.index(b'\n' + field + b':\n') + len(field) + 2
    end = re.compile(rb'\n[A-Za-z][A-Za-z0-9_]*:').search(raw, start)
    return raw[start:end.start() if end else len(raw)]


def family(dtype):
    parts = dtype.split('/')
    if parts[0] in FP8 and parts[1] in FP8:
        return 'fp8xfp8'
    if FP8 & set(parts[:2]):
        return 'fp8xf16-mixed'
    if parts[0] in ('c32', 'c64'):
        return 'complex'
    return parts[0] + '/' + parts[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--json')
    args = parser.parse_args()
    census = json.loads(CENSUS.read_text())
    base = ROOT.parent / census['base']
    files, keys = collections.Counter(), collections.Counter()
    for name, row in census['files'].items():
        if row['reason'] not in ('input_or_output_type', 'scale_aux_amax_or_gradient'):
            continue
        problem = yaml.load(section((base / name).read_bytes(), b'ProblemType'), Loader=yaml.CSafeLoader)
        full = bool(problem.get('UseBias') == 1 and problem.get('BiasSrc') == 'D' and problem.get('UseScaleAlphaVec')
                    and problem.get('Activation') and problem.get('ActivationType') == 'hipblaslt_all')
        group = (row['reason'], family(row['dtype']), 'scaleAB=' + str(problem.get('UseScaleAB') or '-'),
                 'scaleCD=' + str(bool(problem.get('UseScaleCD'))), 'amax=' + str(bool(problem.get('OutputAmaxD'))),
                 'E/grad=' + str(bool(problem.get('UseE') or problem.get('Gradient'))), 'fullepi=' + str(full),
                 'conv=' + str(problem['DataType'] != problem.get('DataTypeA', problem['DataType'])),
                 name.split('/')[1])
        files[group] += 1
        keys[group] += row['keys']
    rows = sorted(files, key=lambda g: (g[0], -keys[g]))
    for group in rows:
        print(f'{files[group]:4d} {keys[group]:10d}  ' + ' '.join(group))
    if args.json:
        Path(args.json).write_text(json.dumps([dict(group=list(g), files=files[g], keys=keys[g]) for g in rows], indent=1))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.releases [--build] [--jobs 6] [--only TypeH]."""

import argparse
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import re
import shlex
import subprocess

import yaml

from cover11 import census
from graph_origami.evidence import ROOT, parse, require, sha


GENERATOR = Path.home() / 'pt-data/codex-splitcost/build-gfx942'
FP8 = {'f8n', 'b8n'}
CODES = {'f8n': 'F', 'b8n': 'B', 'f16': 'H', 'bf16': 'R', 'f32': 'S'}


def classify(problem):
    dtype, layout = census.axes(problem)
    left, right, dest = dtype.split('/')
    if {left, right} <= FP8 and problem['DataType'] == problem.get('DataTypeA', problem['DataType']):
        full = (problem.get('UseBias') == 1 and problem.get('BiasSrc') == 'D' and problem.get('UseScaleAlphaVec')
                and problem.get('Activation') and problem.get('ActivationType') == 'hipblaslt_all')
        if (problem.get('UseScaleAB') == 'Scalar' and full and
                not any(problem.get(key) for key in ('Gradient', 'UseE', 'OutputAmaxD'))):
            require(problem['ComputeDataType'] == 0 and bool(problem.get('UseScaleCD')) == (dest in FP8),
                    'unexpected scalar input/output contract')
            token = ''.join(CODES[key] for key in (left, right, dest))
            return ('TypeH' if token == 'FFH' else 'Type' + token), layout
    return None


@lru_cache(maxsize=1)
def groups():
    records = parse(census.OUTPUT.read_bytes())['files']
    historical = parse(census.prior.OUTPUT.read_bytes())['files']
    result = defaultdict(dict)
    for path, entry in records.items():
        if entry['reason'] != census.TYPES or entry['family'] != 'GridBased':
            continue
        raw = (census.prior.BASE / path).read_bytes()
        problem = yaml.load(census.prior.section(raw, b'ProblemType'), Loader=yaml.CSafeLoader)
        match = classify(problem)
        if not match:
            continue
        release, layout = match
        require(layout not in result[release] and census.axes(problem) == (entry['dtype'], entry['layout']),
                'ambiguous release or layout')
        digest = sha(raw)
        require(digest == historical[path]['sha256'], 'changed source: ' + path)
        result[release][layout] = dict(path=path, source=digest, **entry)
    require(sum(map(len, result.values())) == 79, 'incomplete X1 release population')
    return dict(result)


def folder(name):
    return census.DATA / name / 'Tensile/library/gfx942'


def build(name, group, jobs):
    """Use the verified wave-2 recipe with a different frozen file set, one compiler at a time."""
    target = census.DATA / name
    if not (target / 'device.sha256').exists():
        require(not target.exists(), 'incomplete earlier build: ' + name)
        recipe = (ROOT / 'tools/steer8/build_libs.sh').read_text()
        command = 'cp ' + shlex.join([str(census.prior.BASE / entry['path']) for entry in group.values()])
        recipe, changes = re.subn('for t in BBS HSS BSS; do.*?\ndone\n', command + ' "library/$family/"\n',
                                  recipe, flags=re.S)
        require(changes == 1, 'wave-2 recipe changed')
        with (census.DATA / (name + '.log')).open('xb') as log:
            subprocess.run(['bash', '-s', '--', target, GENERATOR, str(jobs)], input=recipe.encode(),
                           stdout=log, stderr=subprocess.STDOUT, check=True)
    files = {Path(key).name: digest for digest, key in (line.split() for line in
             (target / 'logic.sha256').read_text().splitlines())}
    require(files == {Path(entry['path']).name: entry['source'] for entry in group.values()}, 'changed logic list')
    subprocess.run(['sha256sum', '--check', '--quiet', target / 'device.sha256'], check=True, cwd=folder(name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true')
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--jobs', type=int, default=6)
    args = parser.parse_args()
    names = args.only or sorted(groups(), key=lambda name: (name not in ('TypeH', 'TypeBFB', 'TypeFBR', 'TypeBBS'), name))
    census.DATA.mkdir(exist_ok=True, parents=True)
    for name in names:
        group = groups()[name]
        print(name, next(iter(group.values()))['dtype'], census.totals(group), flush=True)
        if args.build:
            build(name, group, args.jobs)
            print('verified', name, flush=True)


if __name__ == '__main__':
    main()

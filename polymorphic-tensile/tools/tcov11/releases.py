#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.releases --build x4t --jobs 4."""

import argparse
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cover11 import census as base, releases as parent
from graph_origami.evidence import parse, require, sha
from tcov11 import census


GENERATOR = parent.GENERATOR
POPULATION = {'x4t': 1}


def explicit(problem):
    fields = ('DataType', 'DataTypeA', 'DataTypeB', 'MacDataTypeA', 'MacDataTypeB', 'DestDataType')
    if tuple(problem.get(key) for key in fields) != (13, 11, 12, 11, 12, 7):
        return False
    if (not problem.get('StridedBatched') or any(problem.get(key) for key in
            ('GroupedGemm', 'Sparse', 'SwizzleTensorA', 'SwizzleTensorB', 'UseE', 'OutputAmaxD', 'Gradient'))):
        return False
    pair_problem = dict(problem, DataTypeA=13, DataTypeB=13)
    return (base.axes(problem) == base.axes(pair_problem) == ('f8n/b8n/bf16', 'TN')
            and parent.classify(pair_problem) == ('TypeFBR', 'TN'))


@lru_cache(maxsize=None)
def groups(extension='x4t'):
    residual = parse(census.RESIDUAL.read_bytes())['files']
    baseline = parse(census.OUTPUT.read_bytes())['files']
    original = parse(census.prior.OUTPUT.read_bytes())['files']
    result = defaultdict(dict)
    for path, item in residual.items():
        if extension != 'x4t' or item['class_name'] != 'explicit_mixed_FN':
            continue
        raw = (census.prior.BASE / path).read_bytes()
        require(sha(raw) == item['source'] == original[path]['sha256'], 'changed YAML')
        problem, _, _ = census.sections(raw)
        require(item['family'] == 'GridBased' and explicit(problem), 'wrong X4t source')
        name, layout = 'TypeTNExplicit', item['layout']
        require(layout not in result[name], 'ambiguous table')
        result[name][layout] = dict(path=path, source=item['source'], **baseline[path])
    require(sum(map(len, result.values())) == POPULATION[extension], 'unexpected release count')
    return dict(result)


def folder(name):
    return census.DATA / name / 'Tensile/library/gfx942'


def extension(name):
    target, = [key for key in POPULATION if name in groups(key)]
    return target


def build(name, group, jobs):
    require(Path('/dev/dxg').samefile('/dev/null'), 'run under cover11/cpu.sh')
    target = census.DATA / name
    if not target.exists():
        with TemporaryDirectory(dir='/dev/shm', prefix='tcov11-') as scratch:
            with patch.object(base, 'DATA', Path(scratch)):
                try:
                    parent.build(name, group, jobs)
                finally:
                    shutil.copyfile(Path(scratch) / (name + '.log'), census.DATA / (name + '.log'))
            shutil.copytree(Path(scratch) / name, target)
    with patch.object(base, 'DATA', census.DATA):
        parent.build(name, group, jobs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', nargs='+', choices=POPULATION, required=True)
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    census.DATA.mkdir(parents=True, exist_ok=True)
    for tier in args.build:
        for release, tables in groups(tier).items():
            print(release, census.totals(tables), flush=True)
            build(release, tables, args.jobs)
            print('verified', release, flush=True)

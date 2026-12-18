#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.releases [--write] [--build x3f x3s] [--jobs 6]."""

import argparse
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

import yaml

from cover11 import census as base, releases as parent
from graph_origami.evidence import git, parse, require, sha
from perfwave9.panel import compact, save
from xcov11 import capacity, census


GENERATOR = parent.GENERATOR
REASONS = {'not_xfloat32_math': 'x3f', 'sparse_or_swizzled': 'x3s'}
EXPECTED = {'x3f': (23, 23181, 1633463), 'x3s': (20, 9231, 1723669),
            'x3d': (4, 10331, 11413), 'x3c': (1, 1001, 285319)}
FIELDS = ('DataType', 'DataTypeA', 'DataTypeB', 'DestDataType', 'ComputeDataType', 'F32XdlMathOp',
          'SwizzleTensorA', 'SwizzleTensorB', 'Sparse', 'UseBias', 'BiasSrc', 'UseScaleAlphaVec',
          'UseScaleAB', 'UseScaleCD', 'Activation', 'UseE', 'Gradient', 'OutputAmaxD')


def classify(problem, family, target):
    dtype, layout = base.axes(problem)
    if problem.get('Sparse'):
        return None, 'metadata_unbound'
    if family == 'Equality':
        return None, 'separate_equality_matcher'
    require(family == 'GridBased' and problem['StridedBatched'] and not problem.get('GroupedGemm'), 'matcher')
    if problem.get('Gradient') or problem.get('UseE') or problem.get('OutputAmaxD'):
        return None, 'additional_output'
    if target == 'x3f':
        require(dtype == 'f32/f32/f32' and problem['F32XdlMathOp'] == problem['ComputeDataType'] == 0,
                'expected native Float')
        return 'Single', None
    if target == 'x3d':
        return 'Double', None
    if target == 'x3c':
        return 'MixedTN', None
    operands = [side for side in 'AB' if problem.get('SwizzleTensor' + side)]
    require(target == 'x3s' and len(operands) == 1 and layout == 'TN', 'not a single TN swizzle')
    left, right, dest = dtype.split('/')
    require(left == right and problem['ComputeDataType'] == 0, 'swizzle types')
    mode = {'': '', 'Scalar': 'Scalar', 'Vector': 'Vector'}[problem['UseScaleAB']]
    return ('Pack' + operands[0] + parent.CODES[left] + parent.CODES[dest] + mode
            + ('Full' if problem['UseBias'] else 'Plain')), None


@lru_cache(maxsize=1)
def population():
    prior = parse(base.prior.OUTPUT.read_bytes())
    frozen = parse(census.OUTPUT.read_bytes())
    require(frozen['baseline_sha256'] == base.CENSUS == sha(base.prior.OUTPUT.read_bytes())
            and git('rev-parse', 'HEAD:' + prior['base']) == frozen['tree'] == base.prior.TREE, 'logic drift')
    files = defaultdict(dict)
    for path, entry in frozen['files'].items():
        target = REASONS.get(entry['reason'])
        if entry['reason'] == base.TYPES and entry['family'] == 'GridBased':
            if entry['dtype'] == 'f64/f64/f64':
                target = 'x3d'
            elif entry['dtype'] == 'f8n/b8n/bf16' and entry['layout'] == 'TN':
                target = 'x3c'
        if not target:
            continue
        raw = (base.prior.BASE / path).read_bytes()
        digest = sha(raw)
        require(digest == prior['files'][path]['sha256'], 'changed source ' + path)
        problem = yaml.load(base.prior.section(raw, b'ProblemType'), Loader=yaml.CSafeLoader)
        require(base.axes(problem) == (entry['dtype'], entry['layout']), 'source axes')
        name, refusal = classify(problem, entry['family'], target)
        files[target][path] = dict(**entry, source=digest, path=path, release=name, refusal=refusal,
                                  problem={key: problem.get(key) for key in FIELDS})
    for target, expected in EXPECTED.items():
        totals = base.totals(files[target])
        require(tuple(totals[key] for key in ('files', 'solutions', 'exact_keys')) == expected, 'population ' + target)
    return dict(files)


@lru_cache(maxsize=None)
def source_groups(extension):
    result = defaultdict(dict)
    for entry in population()[extension].values():
        name, layout = entry['release'], entry['layout']
        if name:
            require(layout not in result[name], 'duplicate typed table')
            result[name][layout] = entry
    return dict(result)


def groups(extension):
    """Evaluator boundary: all and only tables with legal split specimens before exposure."""
    candidates = source_groups(extension)
    if extension != 'x3s':
        return candidates
    supply = capacity.supply(candidates)
    return {name: group for name, group in candidates.items() if supply[name]['eligible']}


def extension(name):
    target, = [target for target in EXPECTED if name in source_groups(target)]
    return target


def folder(name):
    return census.DATA / name / 'Tensile/library/gfx942'


def audit():
    classes = {}
    for target, entries in population().items():
        counts = {reason: base.totals({key: value for key, value in entries.items()
                                      if (value['refusal'] or 'build') == reason})
                  for reason in {item['refusal'] or 'build' for item in entries.values()}}
        classes[target] = dict(total=base.totals(entries), by_disposition=counts, files=entries)
    return dict(schema='xcov11/source/1', census_sha256=sha(census.OUTPUT.read_bytes()), classes=classes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', choices=EXPECTED, nargs='+')
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--jobs', type=int, default=6)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = audit()
    save(census.OUT / 'source.json', compact(report), args.write)
    for target, counts in report['classes'].items():
        print(target, counts['by_disposition'], flush=True)
    if args.build:
        require(Path('/dev/dxg').samefile('/dev/null'), 'run with cover11/cpu.sh')
        census.DATA.mkdir(exist_ok=True, parents=True)
        for target in args.build:
            for name, group in source_groups(target).items():
                if args.only and name not in args.only:
                    continue
                print('build', name, base.totals(group), flush=True)
                with patch.object(base, 'DATA', census.DATA):
                    parent.build(name, group, args.jobs)
                print('verified', name, flush=True)


if __name__ == '__main__':
    main()

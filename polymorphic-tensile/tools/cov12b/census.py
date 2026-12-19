#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.census [--write]. Source contracts, not releases."""

import argparse
from collections import Counter, defaultdict

import yaml

from cov12 import census as parent
from cover11.census import axes, prior
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


PIN = 'd68c223e5e43a0f66f8ec6ad7a91c6512ce4c5ea'
OUT = ROOT / 'graph/codex-cov12b'
INDEX = OUT / 'census.json'
OUTPUTS = ('fp8_amax', 'auxiliary_E', 'fp8_E', 'fp8_gradient_B', 'gradient_B', 'gradient_A', 'gradient_D',
           'X3_additional_output')
LETTERS = '0123456789abcdef'


def target(reason):
    if reason.startswith('unreleased_'):
        return reason
    if reason.startswith('unbound_') and reason[8:] in OUTPUTS:
        return reason[8:]
    return None


def interface(problem):
    """Source intent only. Serialized types, scratch layout and actual packet bytes must still be checked."""
    inputs, outputs = {}, {'D': prior.TYPES[problem['DestDataType']]}
    gradient = problem.get('Gradient', False)
    if problem.get('UseE'):
        operand = inputs if gradient else outputs
        operand['E'] = prior.TYPES[problem.get('DataTypeE', problem['DestDataType'])]
    if problem.get('OutputAmaxD'):
        outputs['amaxD'] = prior.TYPES[problem.get('DataTypeAmaxD', problem['ComputeDataType'])]
    if problem.get('UseBias'):
        operand = outputs if gradient else inputs
        operand['bias'] = [prior.TYPES[number] for number in problem['BiasDataTypeList']]
    return dict(inputs=inputs, outputs=outputs, gradient=problem['BiasSrc'] if gradient else None,
                activation=problem['ActivationType'], scale_ab=problem.get('UseScaleAB') or '',
                scale_cd=bool(problem.get('UseScaleCD')), scale_alpha=problem.get('UseScaleAlphaVec', 0))


def source(path, item):
    require(all(item[field] == value for field, value in parent.partition(path).items()), 'changed path partition')
    raw = (prior.BASE / path).read_bytes()
    require(sha(raw) == item['source'], 'source drift: ' + path)
    document = yaml.load(raw, Loader=yaml.CSafeLoader)
    problem = document['ProblemType']
    require(axes(problem) == (item['dtype'], item['layout']) and path.split('/')[1] == item['family']
            and not item['bindable_now'] and len(document['ExactLogic']) == item['keys'] > 0, 'changed T0 contract')
    return document


def report():
    raw = verified(parent.OUTPUT, PIN)
    prior_cut = parse(raw)
    require(prior_cut['model'] == parent.MODEL and git('rev-parse', f'HEAD:{prior.BASE.relative_to(ROOT.parent)}')
            == prior_cut['tree'], 'source or model drift')
    files, classes = {}, defaultdict(list)
    for path, item in prior_cut['files'].items():
        name = target(item['first_reason'])
        if not name:
            continue
        document = source(path, item)
        contract = interface(document['ProblemType'])
        require((len(contract['outputs']) > 1) == (name in OUTPUTS), 'unexpected side output: ' + path)
        files[path] = dict(item, tranche=name, interface=contract, solutions=len(document['Solutions']))
        classes[name].append(files[path])
    counts = {}
    for name, group in classes.items():
        digits = Counter(item['digit'] for item in group)
        counts[name] = dict(files=len(group), solutions=sum(item['solutions'] for item in group),
                            keys=sum(item['keys'] for item in group), digits=[digits[digit] for digit in LETTERS],
                            owners=Counter(item['owner'] for item in group))
    require(classes.keys() >= set(OUTPUTS) and sum(counts[name]['files'] for name in OUTPUTS) == 98
            and len(files) == 145 and sum(item['keys'] for item in files.values()) == 860, 'changed assignment')
    return dict(schema='cov12b/source/1', pin=PIN, source_tree=prior_cut['tree'], t0=sha(raw), model=parent.MODEL,
                digit_order=LETTERS, classes=counts, files=files,
                scope='T0 paths and ExactLogic counts; not distinct problems, a registration or a price.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    result = report()
    OUT.mkdir(parents=True, exist_ok=True)
    save(INDEX, compact(result), cli.parse_args().write)
    print(sha(compact(result)))
    for name, counts in result['classes'].items():
        print(name, counts['files'], counts['keys'], counts['owners'].get('codex-sweep12p', 0), *counts['digits'])

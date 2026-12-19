#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.unkeyed grouped|streamk|experimental [--write]."""

import argparse
from collections import Counter
from math import prod

import yaml

from cover11 import census as typed, unkeyed
from eval10.census import BASE
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from sk11 import census as persistent

from cov12 import census, problems


LIST = '188dae4fb64'
KTOOLS = 'faa2e9485c1dc42b5087c4423e5c8a3a7f5bd998'
FAMILIES = {'streamk': 'StreamK', 'experimental': 'Experimental', 'grouped': 'FreeSize'}
REFUSAL = {'streamk': 'ExperimentalStreamK is not the production selector',
           'experimental': 'ExperimentalMLP is not a production selector',
           'grouped': 'one ordered group, not a strided batch-one P1 launch'}


def source(path, item, prior):
    raw = (BASE / path).read_bytes()
    require(sha(raw) == item['source'], 'source changed')
    data = yaml.load(raw, Loader=yaml.CSafeLoader)
    problem = data['ProblemType']
    require(data['ArchitectureName'] == 'gfx942' and data['LibraryType'] == item['library'] and
            data['PerfMetric'] == item['metric'] and len(data['Solutions']) == prior['solutions'] and
            typed.axes(problem) == (item['dtype'], item['layout']) and
            all(prior[key] == values for key, values in unkeyed.schedules(data).items()), 'different selector')
    return data


def inspect(group, path, item, prior):
    data = source(path, item, prior)
    problem = data['ProblemType']
    entry = dict(**item, solutions=len(data['Solutions']), source_policy=prior['policies'], source_gsu=prior['gsu'],
                 bindable_now=False, refusal=REFUSAL[group], selected_uid=None, serialized_launch=None,
                 p1_method=None, measured_delta=None)
    if group == 'grouped':
        require(problem['GroupedGemm'] and item['mode'] == 'grouped' and len(item['problems']) == 4, 'not a group')
        entry['witness'] = 'GroupedGemm=true; P1 scope lacks the group roster, offsets, aggregate grid and workspace'
        return entry
    require(prior['policies'] == {'StreamK/StaticGrid': entry['solutions']} and prior['gsu'] == {'0': entry['solutions']}
            and item['metric'] == {'streamk': 'ExperimentalStreamK', 'experimental': 'ExperimentalMLP'}[group],
            'changed production eligibility')
    normalize = unkeyed.normalizer()
    counts = Counter()
    potential = 0
    for state in data['Solutions']:
        config = normalize(state, data.get('DefaultSolution', {}))
        reason = persistent.capability(problem, config)
        counts[reason] += 1
        if (reason == 'static_uso_candidate' and config.get('MatrixInstruction') == [16, 16, 4, 1]
                and config.get('PrefetchGlobalRead') == 2 and prod(config['WorkGroup']) in (128, 256)):
            potential += 1
    entry.update(static_screen=counts, k2_geometry_upper_bound=potential,
                 witness='Default metric cannot enter this selector. StaticGrid assignment does not imply TPS=None.')
    return entry


def report(group):
    raw = verified(problems.OUTPUT, LIST)
    require(raw == compact(problems.frame()), 'changed problems')
    prior = verified('graph/cover11/unkeyed.json', census.EVAL)
    sources = parse(prior)['files']
    files = {path: inspect(group, path, item, sources[path]) for path, item in parse(raw)['files'].items()
             if item['family'] == FAMILIES[group] and (group != 'grouped' or item['mode'] == 'grouped')}
    require(len(files) == {'streamk': 100, 'experimental': 16, 'grouped': 39}[group], 'wrong tranche')
    counts = dict(files=len(files), solutions=sum(item['solutions'] for item in files.values()),
                  queries=sum(1 if item['mode'] == 'grouped' else len(item['problems']) for item in files.values()),
                  static_screen=sum((Counter(item.get('static_screen', {})) for item in files.values()), Counter()),
                  k2_geometry_upper_bound=sum(item.get('k2_geometry_upper_bound', 0) for item in files.values()),
                  bindable_files=0)
    guards = ['include/Tensile/ContractionProblem.hpp', 'include/Tensile/ContractionProblemPredicates.hpp',
              'include/Tensile/ExactLogicLibrary.hpp', 'tensilelite/create_library/run.py', 'tensilelite/ExecutionPolicy.py']
    prefix = 'projects/hipblaslt/tensilelite/'
    evidence = {prefix + file: sha(verified(ROOT.parent / prefix / file, LIST)) for file in guards}
    evidence.update(problems=sha(raw), unkeyed=sha(prior), source_pin=git('rev-parse', LIST),
                    ktools=KTOOLS, ktools_blob=git('rev-parse', KTOOLS + ':polymorphic-tensile/tools/model12/ga4.py'))
    return dict(schema='cov12/unkeyed/1', group=group, files=files, counts=counts, rows=[], inputs=evidence,
                registration=False, scope='First conclusive source guard on every listed problem. No launch, price or '
                                          'sweep. K2 counts check source capability, matrix, PGR and threads only.')


def publish(document, write):
    group = document['group']
    output = census.OUT / f'supply-{group}.json'
    save(output, compact(document), write)
    record = dict(schema='cov12/guard/1', id='codex-cov12-' + group, regime='C4 gfx942 304 CU USO=1, no overrides',
                  nodes=['TileProcessingStrategy', 'WorkAssignment', 'GlobalSplitU', 'GRID_FILL', 'TIME'],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'], structural_changes=[],
                  ops=['require an attributable production dispatch', 'reject an inapplicable schedule or ABI'],
                  graph_path='Problem -> selector -> incumbent -> protected split -> Origami(T) - Origami(S)',
                  predicted_delta=None, measured_delta=None,
                  evidence=dict(supply=str(output.relative_to(ROOT)), sha256=sha(compact(document)),
                                counts=document['counts'], inputs=document['inputs']))
    save(ROOT / 'graph/edits' / f'codex-cov12-{group}.json', encode(record), write)
    print(group, sha(compact(document)), document['counts'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('groups', nargs='+', choices=FAMILIES)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for name in args.groups:
        publish(report(name), args.write)

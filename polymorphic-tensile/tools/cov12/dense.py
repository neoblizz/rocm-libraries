#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.dense [--write]. C4 necessary workspace."""

import argparse
from collections import Counter
import re

from cov12 import census, problems, unkeyed
from eval10 import strata
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save


PREFERENCE = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/'
TENSILE = 'projects/hipblaslt/tensilelite/'
RULE = ROOT / 'graph/edits/codex-cov12-freesize-w-rule.json'


def inputs():
    raw = verified(problems.OUTPUT, unkeyed.LIST)
    require(raw == compact(problems.frame()), 'changed C4 list')
    files = {path: item for path, item in parse(raw)['files'].items()
             if item['family'] == 'FreeSize' and item['mode'] == 'dense'}
    require(len(files) == 156 and parse(raw)['problem']['preference'] == 'default', 'different preferences')
    prior = verified('graph/cover11/unkeyed.json', census.EVAL)
    return files, parse(prior)['files'], dict(problems=sha(raw), prior=sha(prior), source_pin=git('rev-parse', unkeyed.LIST))


def witnesses(paths):
    return {path: verified(ROOT.parent / path, unkeyed.LIST) for path in paths}


def minimum(shape):
    rows, cols, batch, depth = shape
    require(min(shape) > 0 and batch == 1 and depth % 2 == 0, 'not a C4 dense shape')
    return 4 * rows * cols * batch * 2


def default():
    files, prior, evidence = inputs()
    guards = witnesses([PREFERENCE + 'include/handle.h', PREFERENCE + 'rocblaslt_auxiliary.cpp',
                        TENSILE + 'src/ContractionSolution.cpp', TENSILE + 'include/Tensile/ContractionTaskPredicates.hpp',
                        'polymorphic-tensile/tools/perfwave9/protocol.py', 'polymorphic-tensile/tools/cover11/wire.py',
                        'polymorphic-tensile/tools/tcov11/mixed.py', 'polymorphic-tensile/tools/model12/pricing.py'])
    preference = guards[PREFERENCE + 'include/handle.h'].split(b'struct _rocblaslt_matmul_preference\n{', 1)[1]
    require(re.search(rb'uint64_t max_workspace_bytes\s*=\s*0;', preference.split(b'\n};', 1)[0])
            and b'*pref = new _rocblaslt_matmul_preference();' in guards[PREFERENCE + 'rocblaslt_auxiliary.cpp'],
            'not a zero-byte default')
    evidence['guards'] = {name: sha(data) for name, data in guards.items()}
    for path, item in files.items():
        data = unkeyed.source(path, item, prior[path])
        count = len(data['Solutions'])
        require(not data['ProblemType']['GroupedGemm'] and prior[path]['policies'] == {'None/StaticGrid': count},
                'not a static problem')
        bounds = [minimum(shape) for shape in item['problems']]
        item.update(solutions=count, source_gsu=prior[path]['gsu'], source_policy=prior[path]['policies'],
                    split_minimum_bytes=bounds, workspace_bytes=0, bindable_now=False, selected_uid=None,
                    refusal='split arm exceeds default workspace irrespective of ranked or top-up selection',
                    serialized_launch=None, p1_method=None, measured_delta=None)
    counts = dict(files=len(files), queries=sum(len(item['problems']) for item in files.values()),
                  solutions=sum(item['solutions'] for item in files.values()), bindable_files=0,
                  owners=Counter(item['owner'] for item in files.values()))
    return dict(schema='cov12/unkeyed/1', group='freesize', files=files, rows=[], counts=counts, inputs=evidence,
                registration=False, scope='Necessity for the pair, not a claim no unsplit dispatch exists. '
                                          'Every P1 static pair has one arm with at least 2 FP32 partial planes.')


def extended():
    files, _, evidence = inputs()
    return dict(schema='cov12/input/1', id='codex-cov12-freesize-w-rule',
                regime=dict(source='C4 dense FreeSize, all 156 files, same 624 queries', arch='gfx942', cus=304,
                            workspace_bytes=strata.PREFERENCE, uso=1, requested=1, alpha=1, beta=0, activation='None',
                            epilogue='native storage, compute A/B and scale flags; FP32 bias where present; '
                                     'no optional scale-alpha vector; dense strides, C=D, no user args'),
                ops=['change only preference workspace from zero to P1 fixed allowance',
                     'require a production FreeSize incumbent and an admissible protected GSU pair'],
                nodes=['GlobalSplitU', 'WORKSPACE', 'GRID_FILL', 'TIME'], structural_changes=[],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                graph_path='workspace -> selector -> incumbent -> protected GSU -> Origami(T) - Origami(S)',
                predicted_delta=None, measured_delta=None, evidence=dict(**evidence, queries=sha(compact(files)),
                    preference=sha(verified('tools/eval10/strata.py', unkeyed.LIST)), model=census.MODEL),
                stop='No eligible declared split or ABI, no top-up slot, not the first supported algorithm, '
                     'missing launch, nonzero hint, or no legal price: withhold. No timing or registration.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    unkeyed.publish(default(), args.write)
    save(RULE, encode(extended()), args.write)

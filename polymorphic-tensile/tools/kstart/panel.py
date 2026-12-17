#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m kstart.panel [--write]."""

from collections import Counter
import sys

from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from guard import utc
from kstart import acquire
from kstart.admission import check_exposure, preflight
from kstart.contrast import BLOCKS, DRAWS, MINIMUM
from kstart.frame import packets_for
from kstart.identify import reduce
from kstart.register import COMPILED, EDITS, FRAME, INPUTS, RUNTIME, graph
from kstart.registry import BASE, STORE, select
from kstart.statistics_panel import METHODS, SEED, TAIL
from kstart.worker import DRIVER, LANES, authorize, issued


CONSTANTS = 'a52657ebc6dbdb7f070ecc067525eeb8d4a65996'
SOURCES = sorted(set(INPUTS + list(DRIVER) + ['tools/' + name for name in (
    'kstart/identify.py', 'kstart/admission.py', 'kstart/panel.py', 'kstart/dispatch.py',
    'kstart/statistics_panel.py', 'demand/evaluate.py', 'graph_origami/score.py')]))


def calibration():
    raw = verified(STORE / 'constants.json', CONSTANTS)
    evidence = parse(raw)['evidence']
    result, edit = reduce(evidence['acquisition'], evidence['raw'])
    require(encode(result) == raw and result['rates'] == dict(M=None, N=None)
            and encode(edit) == verified(EDITS / 'codex-kstart-identification.json', CONSTANTS),
            'not the K4 decision')
    return result


def register():
    result = calibration()
    rows, kernels, device, exposure, candidates = select('panel')
    exposure.update(check_exposure(rows, kernels, device))
    exposure['support_sha256'] = sha(encode(sorted(row['id'] for row in rows)))
    counts = Counter()
    for row in rows:
        axis = 'MN'[row['launch'][8] >> 29]
        row.update(axis=axis, lane=LANES[counts[axis] % 2], packets=packets_for(row['launch'], False))
        counts[axis] += 1
        require(row['packets'][2] == row['packets'][0] and row['starts'] >= 2, 'not the incumbent spread')
    require(counts == {'M': 14, 'N': 5}, 'different prospective support')
    method = dict(units=['uid', 'problem'], models=list(METHODS), blocks=BLOCKS, roles=['S', 'A', 'C', 'R'],
                  primary='UID median absolute log error: kstart - zero; paired difference of medians',
                  timing='u=median(log(A/S)); v=median(log(R/C)); d=median(log(A/S)-log(R/C))',
                  matched='same incumbent, workload, hot calls, driver, shift; C starts at zero',
                  warm=4, slots_per_block=8, attempts_per_case_per_stage=1, minimum_log_floor=MINIMUM,
                  resolved='abs(center) > 1 or 2 own floors, no sign-count filter',
                  tail_absolute_pct=100 * TAIL, tail_reference='A active: 2/89; descriptive only',
                  bootstrap=DRAWS, seed=SEED, intervals='95% paired percentile; 95% Wilson on proportions',
                  strata=['all', 'M', 'N', 'bare', 'scheduled', 'distinct'],
                  baseline_commit=BASE, candidate_commit=BASE, pattern_check_result='skipped (no database)',
                  transfer='none outside this build and regime')
    plan = dict(schema='codex-kstart/panel/1', revision=BASE, constants=CONSTANTS, rates=result['rates'],
                constants_sha256=sha(encode(result)), rows=rows, kernels=kernels, device=device, exposure=exposure,
                binary=FRAME, compiled=COMPILED, runtime=RUNTIME, method=method,
                sources={name: sha((ROOT / name).read_bytes()) for name in SOURCES})
    require(len(preflight(plan)) == len(rows), 'incomplete registration')
    edit = graph('panel', dict(plan='graph/origami/kstart/panel.json', sha256=sha(encode(plan)),
                               constants=CONSTANTS, registration='notes/codex-kstart.md:K5'),
                 dict(path='USO1 -> zero mask -> Q=0; both signed rates null -> ext+kstart identical to ext',
                      incremental_pct=0., stage='registration only; model deltas await gate and freeze',
                      support_sha256=exposure['support_sha256']))
    return plan, candidates, edit


def reproduce(write=False):
    if write:
        approval = authorize({'constants': CONSTANTS}, acquire.STEERING.read_text().splitlines(), utc())
        require(acquire.revision_time(CONSTANTS) <= issued(approval['permits']['constants']['issued']),
                'premature approval')
    artifacts = register()
    paths = [STORE / 'panel.json', STORE / 'panel-candidates.json', EDITS / 'codex-kstart-panel.json']
    for path, item in zip(paths, artifacts, strict=True):
        publish(path, encode(item), write)
    return artifacts[0]


if __name__ == '__main__':
    require(sys.argv[1:] in ([], ['--write']), __doc__)
    plan = reproduce(bool(sys.argv[1:]))
    print(plan['exposure']['admission'], plan['exposure']['support_sha256'])
    for lane in LANES:
        print(lane, [(row['index'], row['axis'], row['starts']) for row in plan['rows'] if row['lane'] == lane])

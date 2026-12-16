#!/usr/bin/env python3
"""Usage: codex_review_issue_lag.py 63230e8e73e 92b1072857a. CPU structural fixtures only."""

import argparse
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_corefolds import load
from codex_review_graphrows import Snapshot
from codex_review_queue import require
from codex_review_retrograph import index, read, references
from codex_review_transpose import EDIT, FREEZE, compare, pressure, schedule
from codex_review_transpose_guard import HARDENED, export


PATTERN = 'patterns/col-transpose-issue-lag'
FIRST = '63230e8e73e'


def derived(cols, depth):
    iterations = depth // 32
    lags, ratios = {}, {}
    for arm in 'AEP':
        order = schedule(8, cols // 128, iterations, 2, arm, True)
        lag, volume, repeats = pressure(order, (8192, 16384), iterations, 2 * 1024 * cols)
        lags[arm] = lag // (len(order) // 64)
        if arm == 'A':
            baseline = volume + lag
        ratios[arm] = ((volume + lag) / baseline) ** ((1 + repeats) / 2)
    return lags, {pair: 100 * (ratios[pair[0]] / ratios[pair[2]] - 1) for pair in ('E/A', 'P/A', 'P/E')}


def check(snapshot, core, root):
    export(Snapshot(HARDENED), root)
    for script in ('pattern', 'forecast'):
        path = f'tools/col_transpose/{script}.py'
        require(snapshot.text(path) == Snapshot(FIRST).text(path), ('review changed matcher', path))
        (root / path).write_text(snapshot.text(path))
    matcher = import_module('pattern')
    pattern = read(snapshot, PATTERN)
    initial = read(Snapshot(FIRST), PATTERN)
    require(pattern['schema'] == 'recovery-pattern/1' and pattern['requirement'] == ['col'], 'catalogue only')
    for key in ('trigger', 'compensation', 'regime'):
        require(pattern[key] == initial[key], ('changed matcher inputs', key))
    frozen = read(Snapshot(FREEZE), EDIT)
    guard = pattern['handoff_guard']
    require(guard['uid'] == frozen['predicted']['kv8192']['uid'] and guard['shape'] == [1024, 8192, 4096]
            and guard['shape_match_is_host_eligibility'] is False, 'host boundary')
    graph = read(core, 'graph-v2')
    nodes = read(core, 'param-graph')['nodes'] | index(graph['nodes'])
    for key in ('trigger', 'compensation'):
        references(pattern[key], nodes, index(graph['edges']))
    combined = ';'.join(pattern[key]['edit'] for key in ('trigger', 'compensation'))
    require(frozen['predicted']['kv8192']['edit'] == combined, 'closure')
    matcher.PATTERN.parent.mkdir(parents=True, exist_ok=True)
    matcher.PATTERN.write_text(snapshot.text(f'graph/{PATTERN}.json'))
    baseline = dict(pattern['regime']['equals'], M=1024, N=8192, K=4096)
    with load(core) as model:
        require(not model.load_patterns(str(matcher.PATTERN.parent)), 'canonical pricing leak')
        state, _, refused = model.apply_edit(dict(baseline, transA='T', transB='N'), model.parse_edit(combined))
        require(not refused and [state[key] for key in ('WGM', 'shift', 'mapping', 'SU', 'GSU')] == [1, 1, 0, 32, 1],
                ('packed parameters', refused))
    for cols, depth in [(8192, 4096), (16384, 4096), (16384, 2048)]:
        answer = matcher.propose(pattern, dict(baseline, N=cols, K=depth))
        lags, prices = derived(cols, depth)
        require(answer['enable'] is False and answer['edit'] == pattern['compensation']['edit'] and
                answer['lag_bytes_per_window'] == lags, ('action', cols, depth))
        compare(answer['predicted_pct'], prices, 'synthetic pressure')
        print(cols, depth, 'structural only', answer['predicted_pct'])
    negatives = [{field: value for field, value in baseline.items() if field != key} for key in baseline]
    changes = [dict(uid=guard['uid']), dict(index=365), dict(WGM=-8), dict(WGM=1), dict(mapping=0), dict(M=2048),
               dict(N=2048), dict(N=8193), dict(N=8320), dict(N=32768, K=1280), dict(K=4097), dict(K=4096.),
               dict(N=2**31), dict(dense=1), dict(threads='128'), dict(GSU=True), dict(PGR=1), dict(GSU=2),
               dict(single_problem=False), dict(overrides=True), dict(dtype='bf16'), dict(loads_B=4), dict(shift=1)]
    negatives.extend(baseline | fields for fields in changes)
    for number, cell in enumerate(negatives):
        require(matcher.propose(pattern, cell) is None, ('structural guard', number, cell))
    print('rejected', len(negatives), 'off-regime or malformed cases; no automatic enable')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('core')
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        check(Snapshot(args.revision), Snapshot(args.core), Path(folder))

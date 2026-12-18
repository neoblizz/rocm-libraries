#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.problems [--write]. C4 fixed inputs only."""

import argparse
from collections import Counter

from cov12 import census
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save


RULE = '4f8659fc5d8'
OUTPUT = census.OUT / 'unkeyed-problems.json'
EDIT = ROOT / 'graph/edits/codex-cov12-unkeyed-problems.json'


def problems(ordinal):
    require(0 <= ordinal < 311, 'not a C4 file')
    return [[128 * (1 + ordinal % 32), 128 * (1 + ordinal // 32), 1, 4096],
            [4096, 128 * (1 + ordinal), 1, 1024], [128 * (1 + ordinal), 256, 1, 8192], [1024, 1024, 1, 1024]]


def frame():
    raw = verified(census.OUTPUT, RULE)
    entries = parse(raw)['files']
    files = {}
    for ordinal, path in enumerate(sorted((path for path, row in entries.items() if not row['keys']), key=str.encode)):
        row = entries[path]
        require(row['family'] in ('FreeSize', 'StreamK', 'Experimental'), 'new empty table')
        files[path] = dict(ordinal=ordinal, problems=problems(ordinal), **{key: row[key] for key in
                           ('source', 'family', 'mode', 'dtype', 'layout', 'library', 'metric', 'owner', 'digit')})
    require(len(files) == 311, 'changed frame')
    return dict(schema='cov12/problems/1', rule=git('rev-parse', RULE), source=sha(raw), files=files,
                by_family=Counter(row['family'] for row in files.values()), order='M,N,batch,K; dense strides',
                problem=dict(arch='gfx942', cus=304, alpha=1, beta=0, activation='None', uso=1, requested=1,
                             experimental=False, grouped='ordered quartet as one group', preference='default'),
                scope='Fixed candidate queries only. Not dispatches or registrations. No label or price input.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    document = frame()
    save(OUTPUT, compact(document), args.write)
    record = dict(schema='cov12/input/1', id='codex-cov12-unkeyed-problems', regime=document['problem'],
                  ops=['query top-1, including production top-up if needed', 'require attribution to the same file'],
                  nodes=['WorkAssignment', 'GlobalSplitU', 'GRID_FILL', 'TIME'], structural_changes=[],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                  graph_path='production selector -> attributable incumbent -> protected edit -> Origami(T)-Origami(S)',
                  predicted_delta=None, measured_delta=None,
                  evidence=dict(rule=document['rule'], inputs=sha(compact(document)), source=document['source']))
    save(EDIT, encode(record), args.write)
    print(sha(compact(document)), document['by_family'])

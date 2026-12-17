#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$HOME/pt-data/codex-splitx/ext/py python3 -B -m splitx.replay"""

from pathlib import Path

from graph_origami import extensions, switched
from graph_origami.evidence import GRAPH, OUT, encode, parse, require, sha, unique, verified


ANCHOR = 'b002ffea126d656ada192661957e644cb3018c71'


def replay():
    """Re-run the old switch matrix before attempting any prospective prices."""
    digests = {}

    def source(file):
        raw = verified(file, ANCHOR)
        digests[Path(file).name] = sha(raw)
        return parse(raw)

    def indexed(name):
        return unique((row['id'], row) for row in source(OUT / name)['rows'])

    graph = source(GRAPH)
    panel = source(OUT / 'panel.json')
    stock = indexed('stock.json')
    combined = indexed('switched.json')
    scores = indexed('switched-scores.json')
    matched = {}
    for case in panel['rows']:
        if case['cohort'] != 'STRUCT' or case['family'] not in ('under', 'full'):
            continue
        key = case['id']
        estimate = switched.switched_row(case, panel['kernels'][case['uid']], graph, stock[key])
        require(encode(estimate) == encode(combined[key]), f'{key}: native endpoint drift')
        for method in ('stock', 'fixup', 'all'):
            require(encode(estimate['delta_pct'][method]) == encode(scores[key]['prices'][method]),
                    f'{key}: published {method} delta drift')
        matched[key] = sha(encode(estimate))
    require(len(matched) == 16, 'incomplete historical split replay')
    return dict(revision=ANCHOR, native=extensions.NATIVE, source_sha256=digests, rows=matched)


if __name__ == '__main__':
    result = replay()
    print('STRUCT: 16/16 exact switched split replays;', sha(encode(result)))

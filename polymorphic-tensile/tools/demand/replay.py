#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m demand.replay NATIVE_SHA [--write]."""

from collections import Counter
from pathlib import Path
import re
import sys

from graph_origami import backend, extensions, switched
from graph_origami.evidence import GRAPH, OUT, encode, git, parse, publish, require, sha, unique, verified


SCORES = 'b002ffea126d656ada192661957e644cb3018c71'
FROZEN = '009712c7438c7b9857aa06fa9eafc743b46530cf'


def replay(native):
    require(re.fullmatch('[0-9a-f]{40}', native) and git('rev-parse', native) == native, 'revision')
    api = backend.binding(native)
    require(api.mechanisms_t().demand is None, 'non-neutral default')
    digests = {}

    def source(file, anchor=FROZEN):
        raw = verified(file, anchor)
        digests[Path(file).name] = sha(raw)
        return parse(raw)

    graph = source(GRAPH)
    scores = source(OUT / 'switched-scores.json', SCORES)
    published = unique((row['id'], row) for row in scores['rows'])
    original = extensions.NATIVE
    results, support = {}, Counter()
    try:
        extensions.NATIVE = native
        extensions.constants.cache_clear()
        for panel_name, control_name, archive_name in (
                ('panel', 'stock', 'switched'), ('fresh', 'fresh-controls', 'fresh-predictions')):
            panel = source(OUT / f'{panel_name}.json')
            controls = source(OUT / f'{control_name}.json')
            archive = source(OUT / f'{archive_name}.json')
            require(archive['receipt']['source_revision'] == original
                    and archive['receipt']['native_inputs_sha256'] == extensions.constants()[1],
                    'different calibration')
            for case, control, frozen in zip(panel['rows'], controls['rows'], archive['rows'], strict=True):
                key = case['id']
                require(key not in results and key in published, 'missing/duplicate forecast')
                kernel = None if case['refusal'] else panel['kernels'][case['uid']]
                result = switched.switched_row(case, kernel, graph, control)
                require(encode(result) == encode(frozen), f'{key}: extension endpoint drift')
                score = published[key]
                require(score['uid'] == case['uid'], 'UID mismatch')
                for name in switched.PRIMARY:
                    require(encode(score['prices'][name]) == encode(result['delta_pct'][name]),
                            f'{key}: published {name} delta changed')
                require(('sliding' in score) == ('sliding' in result['delta_pct']) == (score['arch'] == 'gfx1201')
                        and encode(score.get('sliding')) == encode(result['delta_pct'].get('sliding')),
                        f'{key}: sliding delta changed')
                support[case['cohort']] += 1
                results[key] = sha(encode(result))
    finally:
        extensions.NATIVE = original
        extensions.constants.cache_clear()
    require(results.keys() == published.keys() and len(results) == 339, 'incomplete score replay')
    return dict(native=native, previous=original, controls=FROZEN, scores=SCORES, support=dict(support),
                inputs_sha256=digests, exact_rows_sha256=sha(encode(results)),
                trees={name: git('rev-parse', f'{native}:{name}') for name in backend.TREES})


if __name__ == '__main__':
    receipt = replay(sys.argv[1])
    print('exact', receipt['support'], receipt['exact_rows_sha256'])
    publish(OUT / 'demand/replay.json', encode(receipt), sys.argv[2:] == ['--write'])

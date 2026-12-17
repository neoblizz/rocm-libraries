#!/usr/bin/env python3
"""Usage: tools/gfx1201_9/diagnose.sh [--write]. Observe frozen native traffic endpoints, not GPU outcomes."""

import argparse
from collections import Counter

from codex_review_library import read
from gfx1201_9.panel import BASE, CASES, INVENTORY, LIB, OUT, json_lines, read_lines
from gfx1201_9.predict import OPS, PRICES, regime
from graph_origami import backend, extensions
from graph_origami.decompose import binding
from graph_origami.evidence import GRAPH, encode, parse, publish, require, sha, unique, verified
from graph_origami.panel import local_kernel


def observe(case, item, tag, endpoint, graph):
    api = backend.binding(BASE)
    import _graph_terms

    _, cell, _, _ = backend.close(item, regime(case), '', OPS[tag], graph, revision=BASE)
    spec = backend.arguments(item, cell)
    launch, flags = extensions.resolved_launch(cell, item)
    if launch['strip_a']:
        launch['panel_gap_a_bytes'] = cell['panel_pitch']
    require(sha(encode([spec, launch])) == endpoint['input_sha256'] and flags == endpoint['flags'],
            'different native inputs')
    args = backend.native(spec, revision=BASE)
    result, tile = _graph_terms.observe(*args, extensions.options(api, launch, 'traffic'))
    require(result.cycles == endpoint['cycles']['traffic'] and result.stock_cycles == endpoint['cycles']['stock']
            and all(getattr(result, key) == value for key, value in endpoint['traffic'].items()), 'changed forecast')
    terms = binding(tile, cell['PGR'])
    return {key: terms[key] for key in ('l2', 'mall', 'dram', 'memory_max', 'binding', 'L_main', 'L_tile_total')}


def explain(before, after):
    require(before['L_tile_total'] == after['L_tile_total'] and before['l2'] == after['l2'], 'not a flat pair')
    if all(before[key] == after[key] for key in ('mall', 'dram')):
        return 'same_service'
    if before['memory_max'] == after['memory_max'] == 'l2':
        return 'l2_max'
    if before['binding'] == after['binding'] == 'compute':
        return 'compute_max'
    return 'other_overlap'


def diagnostics():
    graph = parse(verified(GRAPH, BASE))
    prices = unique((row['id'], row) for row in read_lines(PRICES))
    libraries = parse(INVENTORY.read_bytes())['tables']
    lookup = unique((record['index'], record) for info in libraries.values() for record in read(LIB / info['release'])['solutions'])
    for case in read_lines(CASES):
        if case['id'] not in prices:
            continue
        price = prices[case['id']]
        item = local_kernel(lookup[case['solution_index']])
        require(sha(encode(item)) == price['recipe_sha256'], 'incumbent mismatch')
        terms = {tag: observe(case, item, tag, endpoint, graph) for tag, endpoint in price['ends'].items()}
        causes = {}
        for pair in price['contrasts']:
            after, before = pair.split('/')
            causes[pair] = explain(terms[before], terms[after])
        yield dict(id=case['id'], terms=terms, flat=causes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    rows = list(diagnostics())
    publish(OUT / 'terms.jsonl', json_lines(rows), args.write)
    print('strict/on:', Counter(row['flat']['strict/on'] for row in rows))
    print('all contrasts:', Counter(cause for row in rows for cause in row['flat'].values()))

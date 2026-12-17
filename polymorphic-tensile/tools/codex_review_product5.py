#!/usr/bin/env python3
"""Usage: codex_review_product5.py EXT_REV BUILD [--witness | --frozen] — CPU launch and handoff checks."""

import argparse
from collections import Counter
from pathlib import Path
import sys

from codex_review_counterplan5 import PLAN
from codex_review_freeze5 import GRAPH, PANEL, STOCK, parse
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_stride5 import binding, setup
from codex_review_switched5 import ARCHIVE, FRESH, PREDICT, PRICES, ROOT, recipe


ORIGINAL = '79465d72e37'


def registered():
    panel = parse(published('codex-origami', PRICES).text(ARCHIVE))['rows']
    calls = [row[side]['launch'] for row in panel if 'before' in row for side in ('before', 'after')
             if row[side].get('launch', {}).get('reduction') == 'parallel']
    require(calls and all(not call.get('dp_only') and 'sk_tiles' not in call for call in calls), 'panel override')
    arms = parse(published('codex-origami-ext', ORIGINAL).text(PLAN))['dispatches']
    parallel = [key for key, arm in arms.items() if arm['helper'] and arm['pin'] != 'inc']
    require(parallel == ['gfx950:11:sk3'], 'changed static parallel counter scope')
    print('no explicit SK region/DP override in historical parallel launches:', len(calls))


def probe(api, witness):
    problem, hardware, config = setup(api)
    problem.size = api.dim3_t(128, 128, 256)
    config.mt = api.dim3_t(64, 64, 32)
    config.occupancy, config.stream_k = 1, 3

    def estimate(**fields):
        options = api.mechanisms_t()
        options.fixup, options.grid, options.reduction = True, 8, api.reduction_t.Parallel
        for field, value in fields.items():
            setattr(options, field, value)
        return api.estimate_with_mechanisms(problem, hardware, config, options)

    parallel = estimate(sk_tiles=4)
    implicit = estimate()
    persistent = estimate(grid=3, dp_only=True, reduction=api.reduction_t.Tree)
    require(parallel.grid == parallel.partial_writes == parallel.partial_reads == 8
            and parallel.partial_bytes == 2 * 8 * 64 * 64 * 4 and parallel.cycles == implicit.cycles
            and implicit.partial_writes == 8 and persistent.partial_bytes == 0 and persistent.rounds == 2,
            'coherent launch rejected or mispriced')
    print('parallel cycles, stock, bytes', parallel.cycles, parallel.stock_cycles, parallel.partial_bytes)
    accepted = []
    for label, request in [('empty', dict(sk_tiles=0)), ('dp', dict(dp_only=True)),
                           ('empty+dp', dict(sk_tiles=0, dp_only=True)), ('packed-not-region', dict(sk_tiles=2))]:
        try:
            result = estimate(**request)
        except ValueError:
            continue
        require(result.partial_writes == result.partial_reads == result.partial_bytes == 0, 'unexpected witness')
        print('admitted', label, result.cycles, result.partial_bytes)
        accepted.append(label)
    require(accepted == (['empty', 'dp', 'empty+dp'] if witness else []), 'invalid parallel split admission')


def frozen(api, revision):
    """Use the product build directly on the sealed inputs, without changing the forecasting model pin."""
    from graph_origami import backend, extensions
    from graph_origami.evidence import encode, sha, verified

    require(api is backend.binding(revision), 'product binding mismatch')
    for path in ('tools/graph_origami/backend.py', 'tools/graph_origami/extensions.py', 'tools/graph_core.py',
                 'graph/origami/constants.json'):
        verified(path, PRICES)
    graph = parse(verified(GRAPH))
    snapshot = published('codex-origami', PRICES)
    counts = Counter()
    for forecast, frame, control in ((ARCHIVE, PANEL, STOCK), (PREDICT, FRESH, ROOT + 'controls.json')):
        forecasts = recipe(snapshot, forecast, frame, control)
        panel = parse(snapshot.text(frame))
        for row, case in zip(forecasts, panel['rows'], strict=True):
            if case['refusal']:
                counts['excluded'] += 1
                continue
            kernel = panel['kernels'][case['uid']]
            require((kernel['uid'], kernel['index']) == (row['uid'], row['source_index']), 'incumbent mismatch')
            before, after, *_ = backend.close(kernel, case['cell'], case['base'], case['edit'], graph, revision=revision)
            for side, cell in (('before', before), ('after', after)):
                expected = row[side]
                spec = backend.arguments(kernel, cell)
                require(sha(encode(spec)) == expected['input_sha256'], 'changed endpoint')
                inputs = backend.native(spec, revision=revision)
                stock = api.compute_total_latency(*inputs)
                off = api.estimate_with_mechanisms(*inputs, api.mechanisms_t())
                require(stock == off.cycles == off.stock_cycles, 'non-stock default')
                if stock == sys.float_info.max:
                    require(set(expected['refusals'].values()) == {'stock_rejected'} and
                            all(cost is None for cost in expected['costs'].values()), 'changed stock refusal')
                    counts['sentinel'] += 1
                    continue
                require(stock == expected['costs']['stock'], 'stock drift')
                counts['finite'] += 1
                for method, price in expected['costs'].items():
                    if method == 'stock':
                        continue
                    options = extensions.options(api, expected['launch'], method)
                    try:
                        result = api.estimate_with_mechanisms(*inputs, options)
                    except ValueError as error:
                        require(price is None and str(error) == expected['refusals'][method], 'changed refusal')
                        counts['refused'] += 1
                        continue
                    require(result.stock_cycles == stock and result.cycles == price, 'mechanism drift')
                    counts['priced'] += 1
                    if method in expected['observables']:
                        actual = extensions.observations(result, cell, method, expected['launch'])
                        require(encode(actual) == encode(expected['observables'][method]), 'diagnostic drift')
                        counts['diagnostics'] += 1
    require(counts == Counter(excluded=95, finite=476, sentinel=12, priced=3234, refused=6, diagnostics=1334),
            'changed endpoint or switch support')
    print('frozen endpoint replay', dict(counts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('build', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--witness', action='store_true')
    mode.add_argument('--frozen', action='store_true', help='also compare every sealed endpoint and switch')
    args = parser.parse_args()
    source = published('codex-origami-ext', args.revision)
    require(not args.witness or source.rev.startswith(ORIGINAL), 'wrong witness revision')
    registered()
    product = binding(args.build.resolve(), source.rev)
    probe(product, args.witness)
    if args.frozen:
        frozen(product, source.rev)

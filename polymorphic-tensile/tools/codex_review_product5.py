#!/usr/bin/env python3
"""Usage: codex_review_product5.py EXT_REV BUILD [--witness] — CPU static parallel split contract."""

import argparse
from pathlib import Path

from codex_review_counterplan5 import PLAN
from codex_review_freeze5 import parse
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_stride5 import binding, setup
from codex_review_switched5 import ARCHIVE, PRICES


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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('build', type=Path)
    parser.add_argument('--witness', action='store_true')
    args = parser.parse_args()
    source = published('codex-origami-ext', args.revision)
    require(not args.witness or source.rev.startswith(ORIGINAL), 'wrong witness revision')
    registered()
    probe(binding(args.build.resolve(), source.rev), args.witness)

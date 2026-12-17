#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m split8.score [--write]. Replays S4/S5; no GPU or model fit."""

import argparse

import numpy as np

from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha
from graph_origami.score import bounds, median, spearman
from split8.archive import PIN, RAW
from split8.protocol import FREEZE, OUT
from split8.replay import ARCHIVE, replay
from splitx.register import PATHS, blob


SCORES = OUT / 'scores.json'
EDIT = ROOT / 'graph/edits/codex-split8-measured.json'
METHODS = ('ext', 'zero', 'stock', 'fixup')


def errors(predicted, observed):
    return abs(np.log1p(predicted / 100) - np.log1p(observed / 100))


def contrast(losses, inference):
    """Difference of two medians with the SAME bootstrap indices, not a median of differences."""
    count = len(losses['ext'])
    draws = np.random.default_rng(inference['seed']).integers(count, size=(inference['draws'], count))
    distribution = np.median(losses['ext'][draws], axis=1) - np.median(losses['zero'][draws], axis=1)
    return dict(ext=median(losses['ext']), zero=median(losses['zero']),
                gap=median(losses['ext']) - median(losses['zero']), ci95=bounds(distribution))


def resolution(observed, floor, prices):
    direction, size = abs(observed) > floor, abs(observed) > 2 * floor
    methods = {}
    for name, predicted in prices.items():
        hit = (observed * predicted > 0) & direction
        signed = abs(predicted - observed) <= floor
        absolute = abs(abs(predicted) - abs(observed)) <= floor
        methods[name] = dict(sign_hits=int(hit.sum()), sign_calls=int((direction & (predicted != 0)).sum()),
                             sign_accuracy=float(hit[direction].mean()) if direction.any() else None,
                             signed_within=int((signed & size).sum()), size_within=int((absolute & size).sum()),
                             signed_within_all=int(signed.sum()), size_within_all=int(absolute.sum()))
    return dict(direction=int(direction.sum()), direction_fraction=float(direction.mean()),
                faster=int((observed < -floor).sum()), slower=int((observed > floor).sum()),
                size=int(size.sum()), size_fraction=float(size.mean()), methods=methods)


def score(rows, inference):
    require(rows and len({row['body'] for row in rows}) == len(rows)
            and not any(row['refusal'] for row in rows), 'require one complete pair per body')
    observed = np.array([row['observed'] for row in rows])
    floor = np.array([row['floor'] for row in rows])
    deviation = np.array([row['sd_pp'] for row in rows])
    prices = {name: np.array([row['prices'][name] for row in rows]) for name in METHODS}
    losses = {name: errors(predicted, observed) for name, predicted in prices.items()}
    methods = {}
    for name, predicted in prices.items():
        methods[name] = dict(loss=median(losses[name]), spearman=spearman(predicted, observed),
                             sign_hits_all=int((predicted * observed > 0).sum()), ties=int((predicted == 0).sum()),
                             predicted_faster=int((predicted < 0).sum()),
                             below_by_over_a_floor=int((predicted < observed - floor).sum()),
                             above_by_over_a_floor=int((predicted > observed + floor).sum()))
    return dict(bodies=len(rows), methods=methods, ext_minus_zero=contrast(losses, inference),
                observed_faster=int((observed < 0).sum()), median_floor_pp=median(floor), median_sd_pp=median(deviation),
                at_least_one_sd=int((abs(observed) >= deviation).sum()),
                mirror=resolution(observed, floor, prices),
                max_sd_mirror=resolution(observed, np.maximum(floor, deviation), prices))


def cohort(rows):
    kept = [row for row in rows if row['refusal'] is None]
    result = dict(frozen=len(rows), completed=len(kept))
    if not kept:
        return result
    observed = np.array([row['observed'] for row in kept])
    floor = np.array([row['floor'] for row in kept])
    predicted = np.array([row['prices']['ext'] for row in kept])
    resolved = abs(observed) > floor
    return dict(result, sign_resolved=int(resolved.sum()), sign_hits=int(((observed * predicted > 0) & resolved).sum()),
                faster=int((observed < -floor).sum()), median_observed_pct=median(observed),
                median_ext_pct=median(predicted), ext_loss=median(errors(predicted, observed)),
                zero_loss=median(errors(0., observed)), spearman=spearman(predicted, observed))


def document():
    frozen, rows, run = replay()
    inference = frozen['inference']
    kept = [row for row in rows if row['refusal'] is None]
    overall = score(kept, inference)
    strict = score([row for row in kept if row['post_use_pct'] == 0], inference)
    primary = overall['ext_minus_zero']
    strata = {}
    for field in ('natural', 'fill', 'size_class', 'macro', 'gpu', 'dtype_layout'):
        groups = {}
        for row in rows:
            key = row['dtype'] + '/' + row['layout'] if field == 'dtype_layout' else str(row[field])
            groups.setdefault(key, []).append(row)
        strata[field] = {key: cohort(group) for key, group in groups.items()}
    evidence = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in
                (FREEZE, RAW, *(OUT / name for name in ('plan.json', 'wave2.json', 'cpu.json', 'peer.json', 'pool.json')))}
    return dict(schema='split8/scores/1', freeze_pin=PIN, archive_pin=ARCHIVE, evidence=evidence,
                units=frozen['units'], inference=inference, run=run, rows=rows, overall=overall,
                primary=dict(primary, bodies=len(kept), beats_zero=primary['ci95'][1] < 0),
                descriptive=dict(zero_post_load=strict, strata=strata))


def graph_record(result):
    frozen = parse(FREEZE.read_bytes())
    raw = blob(PIN, GRAPH)
    require(sha(raw) == frozen['model_sources'][GRAPH], 'wrong graph')
    graph = parse(raw)
    paths = ['clamp:USO1->StaggerU', 'clamp:USO1->StaggerUMapping', 'req:SummationSplit->WORKSPACE']
    paths += PATHS + ['perf:' + edge.split('->')[1] + '->TIME' for edge in PATHS]
    edges = {edge['id']: edge for edge in graph['edges']}
    nodes = sorted({edges[path][field] for path in paths for field in ('source', 'target')})
    rows = []
    for row in result['rows']:
        entry = {key: row[key] for key in ('id', 'uid', 'body', 'problem', 'macro', 'layout', 'fill', 'natural',
                                           'parts', 'edit', 'helper', 'allocation_bytes', 'gpu', 'refusal')}
        rows.append(dict(entry, predicted_delta_pct=row['prices'], measured_delta_pct=row['observed'],
                         floor_pp=row.get('floor'), sd_pp=row.get('sd_pp'), raw_line=row.get('raw_line')))
    evidence = result['evidence'] | {SCORES.relative_to(ROOT).as_posix(): sha(encode(result)),
                                     GRAPH: frozen['model_sources'][GRAPH]}
    return dict(schema='polymorphic-tensile/split8/1', id=EDIT.stem, freeze_pin=PIN, archive_pin=ARCHIVE,
                evidence=evidence, nodes=nodes, edges=paths, path=frozen['edit_path'], units=frozen['units'],
                base='add_node(USO,mode=1)', ops='add_node(SummationSplit,g={parts},GSUC=1,GA=2)',
                regime='gfx942 batch 1 FP16/BF16 NT/TT ExactLogic, GSUC=RR=1, no change of main text',
                weight='Origami(after) - Origami(before); ext native all vs zero; fixed incumbent',
                scope='USO1 both arms. Not the GSUC=0 spread substitution. No selection or enablement.',
                primary=result['primary'], busy=frozen['busy'], rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    data = document()
    record = graph_record(data)
    publish(SCORES, encode(data), args.write)
    publish(EDIT, encode(record), args.write)
    print('ext minus zero', data['primary'])
    print('zero post-load only (descriptive)', data['descriptive']['zero_post_load']['ext_minus_zero'])

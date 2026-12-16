#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2_score.py [--check] (retrospective, no GPU or model fitting)."""

import argparse
import json
import math
from collections import defaultdict
from statistics import median

from codex_graph2 import SPLITS
from codex_graph2_archive import joined
from codex_graph2_freeze import OUT, check, publish, table
from codex_graph_model import metrics, spearman


def paired(items, prices):
    check(len(items) == len(prices) > 0 and all(-100 < price < math.inf for price in prices), 'bad pair')
    result = metrics(items, prices)
    groups = defaultdict(list)
    better = equal = 0
    for item, price in zip(items, prices, strict=True):
        actual = math.log1p(item.delta_pct / 100)
        projected = math.log1p(price / 100)
        loss = abs(projected - actual)
        groups[item.regime.problem].append((actual, projected, loss, abs(actual)))
        better += loss < abs(actual)
        equal += loss == abs(actual)
    actual, projected, loss, zero = zip(*(tuple(map(median, zip(*group))) for group in groups.values()))
    changes = []
    if len(groups) > 1:
        for drop in groups:
            remaining = [row for problem, group in groups.items() if drop != problem for row in group]
            changes.append(median(row[2] for row in remaining) - median(row[3] for row in remaining))
    return dict(**result, problem_rho=spearman(actual, projected), problem_log=median(loss), problem_zero=median(zero),
                log_gap=result['med_abs_log'] - result['zero_med_abs_log'], problem_gap=median(loss) - median(zero),
                drop_one_min_gap=min(changes, default=None), drop_one_max_gap=max(changes, default=None),
                better=better, equal=equal, worse=len(items) - better - equal, predicted_zero=prices.count(0))


def groups(point, item, price):
    yield 'family', 'all'
    yield 'family', item.case
    if point.frame == 'predecessor':
        yield 'sensitivity', point.scope
        if item.case != 'policy':
            yield 'sensitivity', 'without-policy'
        if 'null CI fails' not in item.detail:
            yield 'sensitivity', 'no-flagged-null-failure'
        if point.pin >= 0 and not any(flag in item.detail for flag in ('null CI fails', 'CV incomplete', 'conflict')):
            yield 'support', 'indexed-no-flags'
        if item.case in ('removal', 'column'):
            yield point.scope, item.case
    if item.case == 'stream':
        yield 'stream-path', price['path']
        yield 'stream-arch', item.regime.arch
        yield 'stream-path-arch', price['path'] + ':' + item.regime.arch
        yield 'stream-gsu', 'g>1' if item.regime.gsu > 1 else 'g=1'
        if item.study == 'ws':
            yield 'sensitivity', 'ws-pinned-slots'
    if item.case == 'split':
        yield 'split', item.edit
        yield 'split-stride', 'at-risk' if item.edit in ('b8', 'b8rt', 'b16') else 'other'
    if item.case in ('column', 'removal'):
        yield item.case + '-path', price['path']


def scores(panel):
    grouped = defaultdict(list)
    for point, item, forecast, prices in panel:
        for axis, label in groups(point, item, forecast):
            grouped[point.frame, axis, label].append((item, prices))
    for (frame, axis, label), group in sorted(grouped.items()):
        items, values = zip(*group)
        for name in values[0]:
            yield dict(frame=frame, axis=axis, label=label, model=name,
                       **paired(items, [entry[name] for entry in values]))


def audit(panel):
    for point, item, forecast, prices in panel:
        if item.study == 'ws':
            proof = 'slot-pins'
        elif point.frame == 'transfer':
            proof = 'compiled-summary'
        else:
            proof = point.scope
        yield dict(frame=point.frame, line=point.line, key=point.key, family=item.case, path=forecast['path'],
                   problem=':'.join(map(str, item.regime.problem)), dtype=item.regime.dtype, pin=point.pin,
                   reference=item.reference, proof=proof, count=item.count, detail=item.detail,
                   observed_pct=item.delta_pct, noise_pct=item.noise_pct, interval_pct=prices.get('interval'),
                   prior_pct=prices['prior'], identified_pct=prices['identified'],
                   identified_error_pp=prices['identified'] - item.delta_pct,
                   measured_source=item.source, release_eligible=False)


def split_record(panel):
    lookup = {point.key: (line, item, prices['identified'])
              for line, (point, item, _, prices) in enumerate(panel, 2)}
    contrasts = []
    for point, item, forecast, prices in panel:
        if point.family != 'split':
            continue
        key = '/'.join((item.study, item.cell, 'clamp'))
        line, clamp, fallback = lookup[key]
        check(item.regime == clamp.regime and item.pin == clamp.pin and item.source == clamp.source
              and item.count == clamp.count == 2 and item.vs_clamp_pct is not None, 'wrong recovery reference')
        prediction = prices['identified']
        recovery = 100 * ((100 + prediction) / (100 + fallback) - 1)
        parts = SPLITS[item.edit]
        cell = item.regime
        contrasts.append(dict(key=item.key, problem=list(cell.problem), solution=point.pin,
                              gsu=parts, gsuc=int(item.edit == 'b4c'), workspace_bytes=cell.rows * cell.cols * 4 * parts,
                              predicted_delta=round(prediction, 8), measured_delta=round(item.delta_pct, 8),
                              predicted_vs_clamp=round(recovery, 8), measured_vs_clamp=round(item.vs_clamp_pct, 8),
                              evidence=[f'graph/codex-2/scored.csv:{lookup[item.key][0]}',
                                        f'graph/codex-2/scored.csv:{line}', item.source]))
    check(len(contrasts) == 12, 'split support')
    return dict(schema='polymorphic-tensile/graph-edit-record/1', id='codex-graph-2-split', session='codex-graph-2',
                overlay_of='graph/edits/codex-graph-2-service.json',
                purpose='Propose a split-stride cost edge, not a compensator or policy. Historical only.',
                edit_ops=[dict(op='remove_edge', src='StaggerU', dst='K_START_SPREAD'),
                          dict(op='rewire_edge', src='GlobalSplitU', dst='K_START_SPREAD'),
                          dict(op='add_node', node='cx2.Replay')],
                nodes=['GlobalSplitU', 'GlobalSplitUCoalesced', 'K_START_SPREAD', 'cx2.Replay', 'TIME'],
                edges=['cx2.split', 'cx2.stride', 'cx2.spill', 'cx2.reduce'],
                regime='gfx1201 TN f16 64x64x64 PGR2 MultipleBuffer 10613, two archive problems',
                graph_path='overlay_of:graph_path.split vs keep and separately divided by graph_path.address(clamp)',
                units='latency percent vs on; *_vs_clamp use USO1 GSU1 as denominator; positive slower',
                predicted_delta='contrasts[].predicted_delta from graph/codex-2/identified.csv',
                measured_delta='contrasts[].measured_delta from graph/codex/measurements.csv',
                recovery_pattern=dict(remove='StaggerU', try_same_kernel='change GSU and coalescing',
                                      price='interleaved g*DU*element_bytes > 512: +0.54754 passes on reusable operands',
                                      cost='one post pass; workspace per contrast; no packing',
                                      decision='no enable: split timing improves vs zero forecast but clamp recovery sign fails'),
                contrasts=contrasts, evidence=['graph/codex-2/scores.csv:30-33', 'tools/codex_graph2.py:split_terms',
                                              'tools/test_codex_graph2.py:Graph.test_incumbent_and_threshold'])


def split_content(panel):
    return json.dumps(split_record(panel), indent=2, allow_nan=False) + '\n'


def run(verify):
    panel = list(joined())
    summary = list(scores(panel))
    publish(OUT / 'scored.csv', table(list(audit(panel))), verify)
    publish(OUT / 'scores.csv', table(summary), verify)
    publish(OUT.parent / 'edits/codex-graph-2-split.json', split_content(panel), verify)
    for row in summary:
        if row['axis'] == 'family' and row['model'] == 'identified':
            print('{frame} {label} n={n} med={med_abs_log:.6f} zero={zero_med_abs_log:.6f} '
                  'equal-problem={problem_log:.6f} zero={problem_zero:.6f}'.format(**row))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    run(parser.parse_args().check)

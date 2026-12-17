#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m underfill.design [--write]. No measurement inputs."""

import argparse
from collections import defaultdict

from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, verified


DESIGN = '2bbbbea84ce359f57d831f64254f578f62aaed0a'
PLAN = '9183cf421ba7941ab1e7960c03a615d7584e41a7505e138f882aa97ddd0f4793'
ROOFS = '517dfc9e3dfd603312332ff8a1bb7137b55f532b2809425c6d3eb549c268182c'
OUT = ROOT / 'graph/underfill'
EDITS = ROOT / 'graph/edits'
CAP = 'ext+cost+cap'
UNCAPPED = 'ext+cost'
BASE = '6cec8bbf141795f115aba95fe9242cb18c6d28be'


def plan():
    raw = verified(OUT / 'plan.json', DESIGN)
    require(sha(raw) == PLAN, 'design drift')
    return parse(raw)


def roofs():
    raw = (OUT / 'roofs.json').read_bytes()
    require(sha(raw) == ROOFS, 'pre-timing diagnostics changed')
    return parse(raw)


def series(frame, arch):
    groups = defaultdict(list)
    for row in frame['rows']:
        if row['arch'] == arch and row['role'] == 'probe':
            groups[row['series']].append(row)
    require(len(groups) == 12, 'need all probe series')
    for rows in groups.values():
        require([row['level'] for row in rows] == list(range(7))
                and [row['reference'] for row in rows] == [False] * 6 + [True]
                and len({(row['body'], row['uid'], row['cell']['K']) for row in rows}) == 1
                and all(row['parts'] == 1 and row['activity'][0]['steps'] == 1 for row in rows)
                and rows[-1]['activity'][0]['fraction'] == rows[-1]['activity'][0]['fill'] == 1,
                'invalid within-body control')
    return groups


def identity(row):
    return {key: row[key] for key in ('id', 'arch', 'role', 'uid', 'index', 'body', 'symbol', 'source', 'problem',
                                       'stratum', 'workspace', 'padded', 'parts', 'activity')}


def edit(stage):
    previous = parse(verified('graph/edits/codex-splitcost-plan.json', BASE))
    result = {key: previous[key] for key in ('base', 'ops', 'nodes', 'edges', 'pattern')}
    result.update(id='codex-underfill-' + stage, regime='batch=1, USO1, same shipped source incumbent; '
                  'gfx942 FP16 NN transfers; gfx1201 BF16 TT descriptive only',
                  path='SummationSplit -> GRID_FILL -> active CUs -> L2 service -> TIME; '
                       'dense FP32 reduction and launch charged once by C11',
                  hypothesis='Additional per-CU L2 service only: min(peak, active * b_cu), peak/C <= b_cu <= peak',
                  evidence={'graph/underfill/plan.json': PLAN, 'graph/underfill/roofs.json': ROOFS}, rows=[])
    return result


def registration():
    frame, diagnostic = plan(), roofs()
    require(diagnostic['graph_sha256'] == sha(verified(GRAPH, BASE)) and diagnostic['plan_sha256'] == PLAN,
            'not registered graph')
    record = edit('probe-freeze')
    record.update(ops='USO1, GSU1 fixed; vary M,N from full-fill reference to underfill within body and K',
                  path='M,N -> GRID_FILL -> active CUs -> L2 service -> TIME; no split on probe',
                  fit='median of clipped per-level inverse b_cu, smallest matching service on plateau',
                  stop='Require >=4 bodies on >=2 tile shapes, >=6 sensitive levels per retained series. '
                       'Must strictly lower pooled median abs(log q) on leave-body-out predictions.',
                  primary='gfx942 transfer UID median abs(log ratio error); H1 cap-zero, then H2 cap-uncapped',
                  support=diagnostic['support'])
    for arch in frame['panels']:
        for rows in series(frame, arch).values():
            reference = rows[-1]['id']
            control, = diagnostic['rows'][reference]
            for row in rows:
                item, = diagnostic['rows'][row['id']]
                require(item['sensitive'] != row['reference'], 'unexpected probe sensitivity')
                predicted = {key: 100 * (item['cycles'][key] / control['cycles'][key] - 1)
                             for key in ('stock', UNCAPPED)}
                bound = 100 * (item['peak_bound_cycles'] / control['cycles'][UNCAPPED] - 1)
                record['rows'].append(identity(row) | dict(series=row['series'], level=row['level'],
                                                           reference=reference, predicted_delta_pct=predicted,
                                                           peak_service_bound_pct=bound, measured_delta_pct=None))
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    publish(EDITS / 'codex-underfill-probe-freeze.json', encode(registration()), options.write)

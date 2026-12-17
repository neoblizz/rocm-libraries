#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m kstart.register [--write]."""

import sys

from graph_origami.evidence import GRAPH, ROOT, encode, publish, require, sha
from kstart.contrast import BLOCKS, DRAWS, MINIMUM, SEED
from kstart.frame import packets_for
from kstart.model import price
from kstart.registry import BASE, STORE, select


EDITS = ROOT / 'graph/edits'
FRAME = 'da4ffce8ab70876fddc3a80eff9ce321724dac9065caeb21a3b905e0d78086f4'
COMPILED = 'ae0800cc2b03c2d408abac189d861cf7e41cda2680ce6e4d85d31a8c90693f58'
RUNTIME = '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d'
INPUTS = [GRAPH, 'tools/graph_core.py', 'tools/codex_review_library.py',
          'graph/origami/constants.json', 'graph/origami/constants-ext.json'] + [
    'tools/' + module + '/' + name for module, names in (
        ('graph_origami', 'backend.py extensions.py kstart.hpp panel.py fresh.py evidence.py fresh_probe.cpp'),
        ('demand', 'release.py forecast.py guard.py protocol.py'),
        ('kstart', 'registry.py model.py native.cpp contrast.py frame.py register.py frame.patch build.sh'))
    for name in names.split()]


def graph(step, evidence, prediction, measurement=None):
    return dict(schema='codex-kstart/edit/1', id='codex-kstart-' + step,
                edit_ops=['add_node(USO,mode=1)', 'cut StaggerU -> K_START_SPREAD',
                          'add optional performance edge K_START_SPREAD -> LATENCY'],
                nodes=['USO', 'StaggerU', 'StaggerUMapping', 'StaggerUStrideShift', 'K', 'DepthU',
                       'PrefetchGlobalRead', 'MacroTile', 'K_START_SPREAD', 'LATENCY'],
                edges=['USO -> StaggerU (clamp)', 'K, DepthU, PrefetchGlobalRead, shift -> effective count',
                       'effective count, driver extent -> K_START_SPREAD',
                       'K_START_SPREAD -> log LATENCY (optional -rate[axis] per unit spread)'],
                regime='MI300X gfx942, 304 CU, static GSU1 BF16 TN single batch, dense, buffer load, one body per pair',
                predicted_delta=prediction, measured_delta=measurement, evidence=evidence)


def register():
    rows, kernels, device, metadata, candidates = select('probe')
    forecasts = []
    for row in rows:
        row['lane'] = 'bare'
        packets = packets_for(row['launch'], True)
        row['packets'] = packets
        prices = price(row, kernels[row['uid']], packets)
        for axis, pair in prices.items():
            require(pair['refusal'] is None, 'probe baseline unavailable')
            endpoints = pair['endpoints']
            require(len(endpoints['spread']['starts']) >= 2 and all(
                item['starts'] == [(0, sum(count for start, count in item['starts']))]
                for item in (endpoints['on'], endpoints['control'])), 'unmatched start support')
            forecasts.append(dict(id=row['id'], uid=row['uid'], axis=axis,
                                  spread=endpoints['spread']['spread'], spread_to_on_pct=pair['delta_pct'],
                                  single_to_on_pct=0.))
        row['prices'] = prices
    plan = dict(schema='codex-kstart/probe/1', revision=BASE, device=device, exposure=metadata,
                binary=FRAME, compiled=COMPILED, runtime=RUNTIME, rows=rows, kernels=kernels,
                sources={name: sha((ROOT / name).read_bytes()) for name in INPUTS},
                method=dict(blocks=BLOCKS, warm=4, slots_per_axis=8, roles=['S', 'A', 'C', 'R'],
                            minimum_log_floor=MINIMUM, bootstrap=DRAWS, seed=SEED,
                            baseline_commit=BASE, candidate_commit=BASE, pattern_check_result='skipped (no database)'))
    edit = graph('probe', dict(plan='graph/origami/kstart/probe.json', sha256=sha(encode(plan)),
                               registration='notes/codex-kstart.md:K1'),
                 dict(path='USO1 cuts observed finite-driver spread; uncalibrated increment=0, signed residual test',
                      pairs=forecasts))
    return plan, candidates, edit


if __name__ == '__main__':
    require(sys.argv[1:] in ([], ['--write']), __doc__)
    paths = [STORE / 'probe.json', STORE / 'probe-candidates.json', EDITS / 'codex-kstart-probe.json']
    for path, item in zip(paths, register(), strict=True):
        publish(path, encode(item), bool(sys.argv[1:]))

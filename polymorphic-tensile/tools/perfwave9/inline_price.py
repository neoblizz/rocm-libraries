#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$HOME/pt-data/codex-busyrate9/native/py python3 -B -m perfwave9.inline_price [--write]"""

import argparse
from collections import Counter
import os
import subprocess
import sys

from graph_origami import backend, extensions
from graph_origami.evidence import BASE, GRAPH, ROOT, parse, require, sha
from perfwave9 import forecast, inline
from perfwave9.inventory import OUT
from perfwave9.panel import compact, save
from perfwave9.worker import INLINE_BOUND
from splitx.forecast import runtime


RATE = '596d61bbfae63276bbd7527735adaa2a9805e1f5'
CLOCK_SHA = '12f78bf2b9a880cb74410dbfcd5cc49889b93e56189d1ff763bfa561bceffcbc'
MODULE = 'perfwave9.inline_price'


def artifact(revision, filename):
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/graph/busyrate9/{filename}'], cwd=ROOT)


def baseline(frame, packets, graph, stock_only):
    stock = None if stock_only else forecast.independent(MODULE)
    result = {}
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]['recipe']
        result[case] = entries = {}
        for arm, item in packets[case].items():
            if stock_only:
                cell, _ = forecast.graph_input(row, kernel, item, graph, BASE)
                entries[arm] = backend.endpoint(kernel, cell)
            else:
                control = stock['rows'][case][arm]
                cost, flags, details = forecast.endpoint(row, kernel, item, graph, control)
                entries[arm] = dict(cycles=cost, flags=flags, launch=details[2], spec=control['input_sha256'])
    if stock_only:
        return dict(stock=runtime(BASE), rows=result)
    return dict(stock=stock['stock'], ext=runtime(forecast.NATIVE), rows=result)


def price(row, kernel, item, graph, control, clocks):
    api = backend.binding(RATE)
    cell, _ = forecast.graph_input(row, kernel, item, graph, RATE)
    spec = backend.arguments(kernel, cell)
    launch = control['launch']
    require(sha(backend.encode(spec)) == control['spec'] and launch['grid'] == item['launches'][0]['groups']
            and launch['parts'] == item['gsu'] and launch['warm'] and cell['SU'] == 0, 'wrong F0 packet')
    inputs = backend.native(spec, revision=RATE)
    options = extensions.options(api, launch, 'all')
    before = api.estimate_with_mechanisms(*inputs, options)
    options.compute_clocks_ghz = clocks
    after = api.estimate_with_mechanisms(*inputs, options)
    require([api.compute_total_latency(*inputs), before.cycles] == control['cycles']
            and after.stock_cycles == before.stock_cycles == control['cycles'][0]
            and after.grid == before.grid == launch['grid'] and after.partial_bytes == before.partial_bytes
            and after.l2_read_bytes == before.l2_read_bytes and backend.valid_cost(after.cycles)
            and min(clocks) <= after.compute_clock_ghz <= max(clocks), 'not the frozen F0 isolation')
    return [*control['cycles'], after.cycles], after.compute_clock_ghz


def calculate(stock_only=False, ext_only=False):
    frame = inline.population()
    raw = inline.PLAN.read_bytes()
    require(sha(raw) == INLINE_BOUND and compact(inline.registration(frame)) == raw, 'exposed registration changed')
    cases = parse(raw)['cases']
    text = inline.PACKED.read_text()
    packets = inline.packets(frame, text)
    graph = parse((ROOT / GRAPH).read_bytes())
    if stock_only or ext_only:
        return baseline(frame, packets, graph, stock_only)
    env = dict(os.environ, HIP_VISIBLE_DEVICES='-1', PYTHONPATH=f'tools:{forecast.PREVIOUS}/ext/py')
    controls = parse(subprocess.check_output([sys.executable, '-B', '-m', MODULE, '--ext'], cwd=ROOT, env=env))
    source = parse((OUT / 'release-c.json').read_bytes())
    clock_raw = artifact(source['revision'], 'clocks.json')
    clocks = parse(clock_raw)['compute_clocks_ghz']
    native = runtime(RATE)
    require(sha(clock_raw) == CLOCK_SHA, 'different F0 clock ladder')
    prior, peer = {}, {}
    for lane in ('', 'c-'):
        prior.update(parse((OUT / (lane + 'prices.json')).read_bytes())['rows'])
        release = parse((OUT / ('release-c.json' if lane else 'release-b.json')).read_bytes())
        original = artifact(release['revision'], 'held-c.json' if lane else 'held.json')
        held = parse(original)
        require(sha(original) == release['forecast_sha256'] and held['rate'] == native and held['ext'] == controls['ext']
                and held['stock'] == controls['stock'] and held['graph_sha256'] == sha((ROOT / GRAPH).read_bytes())
                and held['constants_sha256'] == extensions.constants()[1], 'model drift')
        peer.update(held['rows'])
    forecasts, flags = {}, Counter()
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]['recipe']
        sides = packets[case]
        cycles, rates = {}, {}
        for arm, item in sides.items():
            control = controls['rows'][case][arm]
            flags.update(control['flags'])
            cycles[arm], rates[arm] = price(row, kernel, item, graph, control, clocks)
        for arm, old in (('S', 'S'), (str(row['parts']), 'T')):
            require(cycles[arm][:2] == prior[case]['cycles'][old], 'original stock/extension drift')
            if row['origin'] in ('B', 'C'):
                require(cycles[arm] == peer[case]['cycles'][old][:3], 'original F0 drift')
        require(all(cycles[str(part)] == cycles['S'] for part in cases[case]['aliases']), 'alias repriced')
        deltas = {pair: forecast.delta(cycles[pair[0]], cycles[pair[1]]) for pair in cases[case]['pairs']}
        forecasts[case] = dict(cycles=cycles, clock_ghz=rates, delta_pct=deltas,
                               ops={arm: item['ops'] for arm, item in sides.items()},
                               packets_sha256=sha(compact(sides)))
    return dict(schema='perfwave9/inline-prices/1', plan_sha256=INLINE_BOUND, packets_sha256=sha(text.encode()),
                graph_sha256=sha((ROOT / GRAPH).read_bytes()), constants_sha256=extensions.constants()[1],
                stock=controls['stock'], ext=controls['ext'], F0=native, clock_source=source['revision'],
                clocks_sha256=CLOCK_SHA, compute_clocks_ghz=clocks, flags=flags, rows=forecasts,
                ordered_methods=['stock', 'ext', 'F0', 'zero'], units='100 * (after - before) / before; positive slower',
                graph_paths=dict(ext=forecast.GRAPH_PATHS['gsu_strict'], F0='ext + GRID_FILL -> compute clock -> TIME'),
                population='Previously exposed, not a prediction test. No fit or automatic enablement.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--ext', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = compact(calculate(args.stock, args.ext))
    if args.stock or args.ext:
        sys.stdout.buffer.write(result)
    else:
        save(inline.PRICES, result, args.write)
        print(sha(result), len(result))

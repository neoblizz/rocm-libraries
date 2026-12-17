#!/usr/bin/env python3
"""Usage: PYTHONPATH=FROZEN_PEER_TOOLS:tools:NATIVE/py python3 -B -m busyrate9.held [--write]. CPU only."""

import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys

from busyrate9 import peer
from busyrate9.meter import OUT, ladder
from busyrate9.predict import CLOCK_SHA, NATIVE, compact
from busyrate9.score import EDGE, EDITS, NODES, PATH
from graph_origami import backend, extensions
from graph_origami.evidence import BASE, GRAPH, ROOT, encode, parse, publish, require, sha
from perfwave9 import forecast, protocol
from splitx.forecast import runtime


HELD = OUT / 'held.json'
EDIT = EDITS / 'codex-busyrate9-forecast.json'
METHODS = ['stock', 'ext', 'rate', 'zero']
LOGICAL = dict(protocol.EDITS, su0='AXY')
PRIMARY = dict(edit='gsu_strict', contrast='edit', arms='ST', metric='median absolute log-ratio error',
               inference=dict(seed=9304, draws=10000), rule='paired percentile 95% CI upper(rate minus ext) < 0',
               population='all completed valid B pairs; one per body; never filter by SD, sign or floor')


def logical(physical):
    result = dict(physical)
    for alias, source in (('X', 'S'), ('Y', 'R')):
        if source in result:
            width = result[source]['wgm']
            ops = forecast.SU0 + (f'; set(WorkGroupMapping={width})' if width else '')
            result[alias] = dict(result[source], ops=ops)
    return result


def independent(mode, data=None):
    root = Path(os.environ.get('PT_' + mode.upper(), forecast.PREVIOUS / mode))
    modules = Path(forecast.__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=f'{modules}:tools:{root}/py', HIP_VISIBLE_DEVICES='-1')
    return parse(subprocess.check_output([sys.executable, '-B', '-m', 'busyrate9.held', '--lane', mode],
                                         cwd=ROOT, env=env, input=compact(data)))


def reference(mode, frame, images, graph, prices):
    revision = BASE if mode == 'stock' else peer.EXT
    require(runtime(revision) == prices['stock' if mode == 'stock' else 'native'], 'comparator tree or binary drift')
    stock = None if mode == 'stock' else parse(sys.stdin.buffer.read())
    rows = {}
    for row in frame['rows']:
        case = row['id']
        recipe = frame['kernels'][row['uid']]['recipe']
        terms = logical(images[case])
        if mode == 'stock':
            rows[case] = {arm: backend.endpoint(recipe, forecast.graph_input(row, recipe, item, graph, BASE)[0])
                          for arm, item in terms.items()}
            continue
        details, flags, cycles = {}, {}, {}
        for arm, item in terms.items():
            cycles[arm], concerns, details[arm] = forecast.endpoint(row, recipe, item, graph, stock[case][arm])
            if concerns:
                flags[arm] = concerns
        expected = prices['rows'][case]
        require(cycles == expected['cycles'] and flags == expected['flags']
                and sha(compact(details)) == expected['diagnostics_sha256'], 'peer endpoint drift: ' + case)
        rows[case] = {arm: dict(launch=detail[2], spec=detail[1]['input_sha256']) for arm, detail in details.items()}
    return rows


def price(row, recipe, item, graph, prior, control, profile):
    api = backend.binding(NATIVE)
    cell, _ = forecast.graph_input(row, recipe, item, graph, NATIVE)
    arguments = backend.arguments(recipe, cell)
    launch, main = control['launch'], item['launches'][0]
    require(sha(encode(arguments)) == control['spec'] and launch['grid'] == main['groups']
            and launch['mapping']['wgm'] == main['raw'][2] & 65535 and launch['warm']
            and launch['parts'] == (main['raw'][1] & 0x3fff) == item['gsu'], 'control mismatch')
    inputs = backend.native(arguments, revision=NATIVE)
    options = extensions.options(api, launch, 'all')
    ext = api.estimate_with_mechanisms(*inputs, options)
    options.compute_clocks_ghz = profile
    rate = api.estimate_with_mechanisms(*inputs, options)
    require(ext.stock_cycles == rate.stock_cycles == prior[0] == api.compute_total_latency(*inputs)
            and ext.cycles == prior[1] and backend.valid_cost(rate.cycles)
            and rate.grid == ext.grid == main['groups'] and ext.partial_bytes == rate.partial_bytes
            and ext.l2_read_bytes == rate.l2_read_bytes and min(profile) <= rate.compute_clock_ghz <= max(profile),
            'not the isolated compute term')
    return [*prior, rate.cycles], rate.compute_clock_ghz


def predict(lane):
    frame, prices, jobs, hashes = peer.roster()
    check = parse(peer.HISTORY.read_bytes())
    require(check['sources'] == hashes and check['history'] == frame['history'] and not any(check['intersections'].values())
            and check['packet_sha256'] == sha(peer.PACKETS.read_bytes()), 'exposure or packet audit drift')
    images = peer.bind(frame, prices, jobs, peer.PACKETS.read_bytes())
    graph = parse((ROOT / GRAPH).read_bytes())
    require(prices['graph_sha256'] == sha((ROOT / GRAPH).read_bytes())
            and prices['constants_sha256'] == extensions.constants()[1], 'graph or constants drift')
    if lane:
        return reference(lane, frame, images, graph, prices)
    controls = independent('ext', independent('stock'))
    profile = ladder()
    require(sha(encode(profile)) == sha((OUT / 'clocks.json').read_bytes()) == CLOCK_SHA, 'different instrument')
    clocks = profile['compute_clocks_ghz']
    rows = {}
    for row in frame['rows']:
        case = row['id']
        recipe = frame['kernels'][row['uid']]['recipe']
        prior = prices['rows'][case]
        terms = logical(images[case])
        cycles, rates = {}, {}
        for arm, item in terms.items():
            cycles[arm], rates[arm] = price(row, recipe, item, graph, prior['cycles'][arm], controls[case][arm], clocks)
        changes = {name: forecast.contrast(cycles, *arms) for name, arms in LOGICAL.items()}
        for name, contrasts in changes.items():
            for key, values in contrasts.items():
                require([values[index] for index in (0, 1, 3)] == prior['delta_pct'][name][key], 'baseline contrast')
        require(all(cycles[alias] == cycles[original] for alias, original in (('X', 'S'), ('Y', 'R')) if alias in terms),
                'two prices for identical launches')
        rows[case] = dict(uid=row['uid'], body=row['body'], natural=row['natural'], parts=row['parts'],
                          ga=row['ga'], tiles=row['tiles'], novel_macro=row['novel_macro'], flags=prior['flags'],
                          clock_ghz=rates, cycles=cycles, delta_pct=changes, comparisons=jobs['jobs'][case]['pairs'],
                          ops={arm: item['ops'] for arm, item in terms.items()}, packets_sha256=sha(compact(images[case])))
    sources = ['tools/busyrate9/' + name + '.py' for name in ('peer', 'held', 'score', 'predict', 'meter')]
    sources += ['tools/graph_core.py', 'tools/graph_origami/backend.py', 'tools/graph_origami/extensions.py',
                'tools/steer8/regime.py', 'tools/split8/score.py', 'tools/splitx/score.py']
    return dict(schema='busyrate9/held/1', peer=peer.PEER, tranche='B', peer_sha256=hashes, primary=PRIMARY,
                disjoint_sha256=sha(peer.HISTORY.read_bytes()), packets_sha256=check['packet_sha256'],
                sources={name: sha((ROOT / name).read_bytes()) for name in sources},
                stock=prices['stock'], ext=prices['native'], rate=runtime(NATIVE), switches=extensions.SWITCHES['all'],
                graph_sha256=prices['graph_sha256'], constants_sha256=prices['constants_sha256'],
                clocks_sha256=CLOCK_SHA, compute_clocks_ghz=clocks, reference_ghz=2.1,
                units='latency: 100 * (after - before) / before, positive slower; cycles omit zero comparator',
                graph_paths=dict(prices['graph_paths'], rate='GRID_FILL -> compute_clock_ghz -> compute -> overlap -> TIME'),
                contrasts=dict(edit='first to second', repaired='first to third', incremental='second to third'),
                arms=LOGICAL, methods=METHODS, rows=rows)


def forecast_record(document):
    return dict(schema='busyrate9/edit/1', status='prospective prediction, not an enable rule',
                regime='gfx942 static MI300X 750 W; held-out tranche B; 193 independent incumbent bodies',
                ops=[EDGE, 'rows[case].ops[arm]'], nodes=[*NODES, 'WorkGroupMapping', 'SHARED_OPERAND_REUSE'],
                edges=[*PATH, 'perf:WorkGroupMapping->SHARED_OPERAND_REUSE'], paths=document['graph_paths'],
                units=document['units'], primary=PRIMARY, comparisons=LOGICAL, measured_delta=None,
                predicted_delta='held.json:rows[case].delta_pct[edit][contrast][2]',
                evidence={HELD.relative_to(ROOT).as_posix(): sha(compact(document)),
                          peer.HISTORY.relative_to(ROOT).as_posix(): document['disjoint_sha256']})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane', choices=('stock', 'ext'), help=argparse.SUPPRESS)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = predict(args.lane)
    if args.lane:
        sys.stdout.buffer.write(compact(result))
    else:
        publish(HELD, compact(result), args.write)
        publish(EDIT, encode(forecast_record(result)), args.write)
        for name in LOGICAL:
            print(name, Counter((item['delta_pct'][name]['edit'][2] > 0, item['delta_pct'][name]['edit'][2] < 0)
                                for item in result['rows'].values()))

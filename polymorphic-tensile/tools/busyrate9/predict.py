#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:NATIVE/py python3 -B -m busyrate9.predict [--write]. Calibration only."""

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import subprocess
import sys

from busyrate9.meter import OUT, ladder
from detaxis.packet import controls
from graph_origami import backend, extensions
from graph_origami.evidence import BASE, GRAPH, ROOT, encode, parse, publish, require, sha
from split8.protocol import FREEZE as PRIOR, OUT as SPLIT, PLAN, plan
from splitx.forecast import runtime


NATIVE = '596d61bbfae63276bbd7527735adaa2a9805e1f5'
METHODS = ('stock', 'ext', 'rate')
PAIRS = dict(strict=('uso1', 'uso1_edit'), shipped=('off', 'off_edit'), stagger=('off', 'uso1'),
             stagger_edit=('off_edit', 'uso1_edit'))
IDENTITY = ('uid', 'body', 'symbol', 'problem')
CLOCK_SHA = '12f78bf2b9a880cb74410dbfcd5cc49889b93e56189d1ff763bfa561bceffcbc'


def frame():
    previous = plan()
    done = {row['id'] for row in parse((SPLIT / 'scores.json').read_bytes())['rows'] if not row['refusal']}
    previous['rows'] = [dict(row, natural=1) for row in previous['rows'] if row['id'] in done]
    require(len(previous['rows']) == 43, 'calibration panel')
    return previous


def endpoints(panel, row, graph, pin):
    item = panel['kernels'][row['uid']]
    recipe, cell = item['recipe'], row['cell']
    size = recipe['size']
    require(row['arch'] == recipe['arch'] == 'gfx942' and recipe['uid'] == row['uid']
            and row['index'] == recipe['index'] and row['body'] == item['abi']['body']
            and recipe['symbol_sha256'] == row['symbol'] and row['release'] == item['release']
            and row['natural'] == cell['GSU'] and row['parts'] != row['natural']
            and row['tiles'] == math.ceil(cell['M'] / cell['MT0']) * math.ceil(cell['N'] / cell['MT1'])
            and cell['batch'] == 1, 'incumbent mismatch')
    edit = f"set(GlobalSplitU={row['parts']})"
    arms = {}
    for strict, tag in enumerate(('off', 'uso1')):
        base = 'add_node(USO,mode=1)' if strict else ''
        left, right, *_ = backend.close(recipe, cell, base, edit, graph, revision=pin)
        require({key for key in left.keys() | right.keys() if not key.startswith('_') and left.get(key) != right.get(key)}
                == {'GSU'}, 'unexpected split closure')
        for name, closed, parts in ((tag, left, row['natural']), (tag + '_edit', right, row['parts'])):
            require(closed['GSU'] == parts and closed['GA'] == size['globalAccumulation']
                    and closed['GSUC'] == size['globalSplitUCoalesced']
                    and closed['GSUWGMRR'] == size['globalSplitUWorkGroupMappingRoundRobin']
                    and closed.get('uso', 0) == strict, 'wrong reduction or mode')
            arms[name] = closed
    return recipe, arms


def reference(panel, graph):
    rows = {}
    for row in panel['rows']:
        recipe, arms = endpoints(panel, row, graph, BASE)
        rows[row['id']] = {key: backend.endpoint(recipe, cell) for key, cell in arms.items()}
    return dict(runtime=runtime(BASE), rows=rows)


def price(recipe, cell, row, control, clocks):
    api = backend.binding(NATIVE)
    spec = backend.arguments(recipe, cell)
    require(control['input_sha256'] == sha(encode(spec)), 'different stock input')
    args = backend.native(spec, revision=NATIVE)
    plain = api.estimate_with_mechanisms(*args, api.mechanisms_t())
    require(backend.valid_cost(plain.cycles) and plain.cycles == plain.stock_cycles == control['cycles']
            and plain.cycles == api.compute_total_latency(*args), 'stock cost mismatch or refusal')
    launch, flags = extensions.resolved_launch(cell, recipe)
    launch['warm'] = True
    packed, strict, mapping = controls(recipe['size'])
    parts = cell['GSU']
    word = (strict if cell.get('uso') else packed) - 1 + parts
    domains = (mapping >> 16) & 63
    require(launch['grid'] == row['tiles'] * parts and launch['parts'] == parts
            and launch['mapping'] == dict(wgm=mapping & 65535, wgmxcc=domains,
                                          wgmxccchunk=(mapping >> 22) // domains if domains > 1 else 0,
                                          wgmxccsplitk=0)
            and launch['reduction'] == (None if parts == 1 else 'parallel' if cell['GA'] == 2 else 'tree')
            and set(flags) <= {'inline_reduction_proxy'} and not (cell.get('uso') and any(launch['stagger'].values())),
            'unresolved launch')
    options = extensions.options(api, launch, 'all')
    prior = api.estimate_with_mechanisms(*args, options)
    options.compute_clocks_ghz = clocks
    candidate = api.estimate_with_mechanisms(*args, options)
    require(prior.stock_cycles == candidate.stock_cycles == plain.cycles
            and backend.valid_cost(prior.cycles) and backend.valid_cost(candidate.cycles)
            and prior.grid == candidate.grid == launch['grid'] and prior.partial_bytes == candidate.partial_bytes
            and prior.l2_read_bytes == candidate.l2_read_bytes and candidate.compute_clock_ghz > 0,
            'rate changed the grid or traffic')
    return dict(word=word, mapping=mapping, grid=launch['grid'], parts=parts, su=control['effective_su'],
                flags=flags, stock_flags=control['launch']['flags'], spec=control['input_sha256'],
                clock_ghz=candidate.compute_clock_ghz, cycles=dict(stock=plain.cycles, ext=prior.cycles,
                                                                  rate=candidate.cycles))


def delta(before, after):
    cycles = {method: after['cycles'][method] - before['cycles'][method] for method in METHODS}
    pct = {method: 100 * amount / before['cycles'][method] for method, amount in cycles.items()}
    require(all(math.isfinite(value) and value > -100 for value in pct.values()), 'invalid cost')
    return dict(pct=dict(pct, zero=0.), cycles=cycles)


def document(stock_only=False):
    panel = frame()
    graph = parse((ROOT / GRAPH).read_bytes())
    if stock_only:
        return reference(panel, graph)
    profile = ladder()
    require(sha(encode(profile)) == sha((OUT / 'clocks.json').read_bytes()) == CLOCK_SHA, 'different profile')
    clocks = profile['compute_clocks_ghz']
    stock = Path(os.environ.get('PT_STOCK', Path.home() / 'pt-data/codex-splitx/stock')) / 'py'
    controls_by_case = parse(subprocess.check_output([sys.executable, '-B', '-m', 'busyrate9.predict', '--stock'],
                             cwd=ROOT, env=dict(os.environ, PYTHONPATH=f'tools:{stock}')))
    prices = {}
    historical = parse(PRIOR.read_bytes())['forecasts']
    for row in panel['rows']:
        case = row['id']
        recipe, arms = endpoints(panel, row, graph, NATIVE)
        costs = {key: price(recipe, cell, row, controls_by_case['rows'][case][key], clocks)
                 for key, cell in arms.items()}
        deltas = {key: delta(costs[left], costs[right]) for key, (left, right) in PAIRS.items()}
        for arm, side in (('uso1', 'before'), ('uso1_edit', 'after')):
            for method in ('stock', 'ext'):
                require(costs[arm]['cycles'][method] == historical[case][side]['cycles'][method], 'split8 drift')
        prices[case] = dict(uid=row['uid'], body=row['body'], ga=recipe['size']['globalAccumulation'],
                            edit=f"set(GlobalSplitU={row['parts']})", arms=costs, deltas=deltas)
    sources = [GRAPH, 'tools/graph_core.py', 'tools/busyrate9/predict.py', 'tools/busyrate9/meter.py',
               'tools/detaxis/packet.py', 'tools/graph_origami/backend.py', 'tools/graph_origami/extensions.py',
               'graph/origami/constants.json']
    return dict(schema='busyrate9/prices/1', panel='calibration', panel_sha256=PLAN,
                graph_sha256=sha((ROOT / GRAPH).read_bytes()),
                sources={path: sha((ROOT / path).read_bytes()) for path in sources}, clocks_sha256=CLOCK_SHA,
                constants_sha256=extensions.constants()[1], compute_clocks_ghz=clocks,
                stock=controls_by_case['runtime'], native=runtime(NATIVE), switches=extensions.SWITCHES['all'],
                path=['GlobalSplitU, USO -> resolved grid, stagger and reduction', 'grid / 304 -> compute clock',
                      'reference / clock -> tile compute before memory overlap -> fixed-launch cycles'],
                reference_ghz=2.1, comparisons=PAIRS, units='latency: 100*(after - before)/before; positive slower',
                warm=True, inference='exposed calibration only; forced g=1 to prescribed split',
                rows=prices)


def compact(document):
    return (json.dumps(document, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = document(args.stock)
    if args.stock:
        sys.stdout.buffer.write(compact(result))
    else:
        publish(OUT / 'calibration.json', compact(result), args.write)
        print(Counter((arm['ga'], arm['deltas']['strict']['pct']['rate'] > 0) for arm in result['rows'].values()))

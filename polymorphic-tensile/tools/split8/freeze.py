#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$HOME/pt-data/codex-splitx/ext/py python3 -B -m split8.freeze [--write]. CPU only."""

import argparse
from collections import Counter
import math
import os
from pathlib import Path
import subprocess
import sys

from graph_origami import backend, extensions
from graph_origami.evidence import BASE as STOCK, GRAPH, ROOT, encode, parse, publish, require, sha, verified
from split8.protocol import FREEZE, GPUS, OUT, PANEL, PLAN, command, packets, plan
from split8.screen import BASE
from split8.stage import GUARD, STAGED, guards
from splitx.forecast import runtime


AMENDMENT = 'f7855c9cc1b65819a5ea934ba47eb1f4d17d7826'
NATIVE = extensions.NATIVE
METHODS = {'ext': 'all', 'fixup': 'fixup'}
MODELS = (GRAPH, 'graph/origami/constants.json', 'tools/graph_core.py',
          *(f'tools/graph_origami/{name}.py' for name in ('backend', 'extensions', 'evidence', 'panel')),
          'tools/splitx/forecast.py', 'tools/splitx/probe.cpp', 'tools/detaxis/pack.cpp')
DRIVERS = ('build.sh', 'probe.patch', 'pack.patch', 'cpu.py', 'wave2.py', 'screen.py', 'stage.py', 'freeze.py')


def endpoint(kernel, cell, row, parts, stock, word):
    api = backend.binding(NATIVE)
    spec = backend.arguments(kernel, cell)
    inputs = backend.native(spec, revision=NATIVE)
    launch, warnings = extensions.resolved_launch(cell, kernel)
    launch['warm'] = True
    domains, group = word >> 16 & 63, word >> 22
    mapping = dict(wgm=word & 65535, wgmxcc=domains, wgmxccchunk=group // domains if domains > 1 else 0,
                   wgmxccsplitk=0)
    require(not warnings and cell['uso'] == cell['GSUC'] == cell['GSUWGMRR'] == 1 and cell['GA'] == 2
            and cell['GSU'] == launch['parts'] == parts and launch['grid'] == parts * row['tiles']
            and not any(launch['stagger'].values()) and launch['mapping'] == mapping
            and launch['reduction'] == ('parallel' if parts > 1 else None)
            and not launch['dynamic'] and not launch['work_stealing'], 'different graph closure')
    plain = api.estimate_with_mechanisms(*inputs, api.mechanisms_t())
    require(sha(encode(spec)) == stock['input_sha256'] and stock['effective_su'] == 0
            and plain.cycles == plain.stock_cycles == api.compute_total_latency(*inputs) == stock['cycles']
            and backend.valid_cost(plain.cycles), 'stock mismatch')
    cycles, observables = {'stock': plain.cycles}, {}
    for key, method in METHODS.items():
        estimate = api.estimate_with_mechanisms(*inputs, extensions.options(api, launch, method))
        require(estimate.stock_cycles == plain.cycles and backend.valid_cost(estimate.cycles), 'invalid native cost')
        info = extensions.observations(estimate, cell, method, launch)
        expected = parts * row['tiles'] if parts > 1 else 0
        require(info['partial_reads'] == info['partial_writes'] == expected and math.isclose(
            info['partial_bytes'], 2 * row['workspace'] if parts > 1 else 0, rel_tol=1.e-12), 'partial payload')
        cycles[key] = estimate.cycles
        observables[key] = info
    return dict(input_sha256=stock['input_sha256'], stock_launch=stock['launch'], cycles=cycles,
                launch=launch, observables=observables)


def price(frame, row, graph, control):
    kernel = frame['kernels'][row['uid']]['recipe']
    require(control['uid'] == kernel['uid'] == row['uid'] and not control['refusal']
            and control['changed'] == ['GSU'] and control['projected_tie']
            and 'dp_gsu_unmodeled' in control['after']['launch']['flags'], 'not a projected stock tie')
    left, right, *_ = backend.close(kernel, row['cell'], row['base'], row['edit'], graph, revision=NATIVE)
    args = command(frame, row, 'measure')
    word = int(args[13])
    before = endpoint(kernel, left, row, 1, control['before'], word)
    after = endpoint(kernel, right, row, row['parts'], control['after'], word)
    cycles = {key: after['cycles'][key] - value for key, value in before['cycles'].items()}
    pct = {key: 100 * change / before['cycles'][key] for key, change in cycles.items()}
    pct['zero'] = 0.
    require(pct['stock'] == control['delta_pct'] == 0 and all(math.isfinite(val) and val > -100
                                                           for val in pct.values()), 'invalid forecast')
    return dict(uid=row['uid'], body=row['body'], symbol=row['symbol'], problem=row['problem'],
                base=row['base'], edit=row['edit'], changed=control['changed'], closure=control['closure'],
                before=before, after=after, delta_cycles=cycles, delta_pct=pct,
                sign={key: (value > 0) - (value < 0) for key, value in pct.items()},
                natural_sign=1 if row['natural'] == 1 else -1,
                packets=packets(frame, row), argv_sha256=sha(encode(args)))


def shards(rows):
    work = Counter()
    groups = {str(gpu): [] for gpu in GPUS}

    def weight(row):
        cell = row['cell']
        return math.prod(cell[key] for key in 'MNK')

    for row in sorted(rows, key=weight, reverse=True):
        target = min(groups, key=lambda key: (work[key], len(groups[key]), key))
        groups[target].append(row['id'])
        work[target] += weight(row)
    return groups


def document(stock_only=False):
    frame = plan()
    graph = parse(verified(GRAPH, BASE))
    amendment = parse(verified(OUT / 'wave2.json', AMENDMENT))
    rows = [row for row in frame['rows'] if row['id'] in amendment['eligible']]
    require([row['id'] for row in rows] == amendment['eligible'] and len(rows) == 57
            and all(len({row[key] for row in rows}) == len(rows) for key in ('uid', 'body', 'symbol', 'problem')),
            'amended panel mismatch')
    if stock_only:
        return dict(build=runtime(STOCK), rows={row['id']: backend.predict(row['edit'],
                    frame['kernels'][row['uid']]['recipe'], row['cell'], base_edit=row['base'], graph=graph)
                    for row in rows})
    stock_lib = Path.home() / 'pt-data/codex-splitx/stock/py'
    stock = parse(subprocess.check_output([sys.executable, '-B', '-m', 'split8.freeze', '--stock'], cwd=ROOT,
                                          env=dict(os.environ, PYTHONPATH=f'tools:{stock_lib}')))
    forecasts = {row['id']: price(frame, row, graph, stock['rows'][row['id']]) for row in rows}
    return dict(schema='split8/freeze/1', panel=PANEL, plan_sha256=PLAN, amendment=AMENDMENT,
                excluded='wave2.json: UID, symbol, body, typed macro and shape union; no replacements',
                stock=stock['build'], native=runtime(NATIVE), constants_sha256=extensions.constants()[1],
                model_sources={name: sha(verified(name, BASE)) for name in MODELS},
                drivers={name: sha((ROOT / 'tools/split8' / name).read_bytes()) for name in DRIVERS},
                staged={name: sha((ROOT / name).read_bytes()) for name in STAGED}, guard_pin=GUARD,
                guards={name: sha(raw) for name, raw in guards().items()}, shards=shards(rows),
                edit_path=['USO1 -> clamp stagger', 'SummationSplit.g -> GSU, fixed GSUC=RR=1, GA2',
                           'grid, residency, traffic, parallel partials -> main + PostGSU -> latency'],
                switches={name: extensions.SWITCHES[mode] for name, mode in METHODS.items()},
                units='latency percent 100*(B/A-1); negative faster; A forced GSU1, B forced GSU2 or GSU4',
                cache='fixed buffers warm; same main, same bias, no packing',
                diagnostic='natural_sign votes for the automatic GSU; sign only, no fitted price',
                gate='require OFF and USO1 same top1, both exact and duplicate rows and columns twice per arm',
                busy=dict(price=None, reason='no dispatch clock or duty on CPU', plan='notes/codex-split8.md:S0'),
                inference=dict(primary='ext minus zero difference of medians of absolute log-ratio errors',
                               improvement='95% paired percentile upper endpoint strictly below 0',
                               cases='all valid; one problem per body; cuts descriptive; refuse rather than rerun',
                               seed=81057, draws=10000, repeats=8, order='alternating ABBA BAAB', warm=4, hot=48,
                               estimator='median of block B/A ratios of means', floor='larger median arm mirror pp',
                               resolution='abs(observed) > floor for sign; > 2*floor for size; max(floor,SD) sensitivity',
                               rank='Spearman midranks; constant undefined; ties do not forecast direction'),
                forecasts=forecasts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--write', action='store_true')
    actions.add_argument('--stock', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    result = document(args.stock)
    if args.stock:
        sys.stdout.buffer.write(encode(result))
    else:
        publish(FREEZE, encode(result), args.write)
        print('ext signs:', Counter(item['sign']['ext'] for item in result['forecasts'].values()))

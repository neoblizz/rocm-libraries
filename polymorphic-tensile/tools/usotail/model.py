#!/usr/bin/env python3
"""Usage: PYTHONPATH=polymorphic-tensile/tools:$BUILD/py python3 -B -m usotail.model local|probe [--write]."""

import argparse
from collections import Counter
from math import ceil, exp
from pathlib import Path

from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, verified
from usotail.frame import packet_args
from usotail.registry import BASE, EDITS, FIELDS, LOCAL, PRIMARY, RESULTS


DESIGN = '619fe78f46de7df8c31a0ea47af153370443c562'


def concentration(row, cell):
    count = ceil(cell['M'] / cell['MT0']) if cell['mapping'] == 0 else ceil(cell['N'] / cell['MT1'])
    starts = max(backend.resolved_stagger(cell), 1)
    require(not starts & (starts - 1), 'non-power-of-two mask')
    population = Counter((position % starts) << cell['shift'] for position in range(count))
    if cell['SU']:
        require(sorted(offset * cell['DU'] for offset in population) == row['placement']['starts'],
                'registered K placement changed')
    return sum(value**2 for value in population.values()) / count**2


def estimate(api, recipe, cell, row, scale=1., adjust=None):
    launch, flags = extensions.resolved_launch(cell, recipe)
    require(not flags and launch['parts'] == 1 and launch['grid'] == row['grid'], 'unknown physical launch')
    config = backend.arguments(recipe, cell)
    native = backend.native(config, revision=BASE)
    stock = api.compute_total_latency(*native)
    off = api.estimate_with_mechanisms(*native, api.mechanisms_t())
    require(stock == off.stock_cycles == off.cycles, 'nonneutral disabled mechanisms')
    result = dict(launch=launch, inputs_sha256=sha(encode(config)), scale=scale)
    if not backend.valid_cost(stock):
        return dict(result, refusal='stock_rejected')
    extended = api.estimate_with_mechanisms(*native, extensions.options(api, launch, 'all'))
    require(extended.stock_cycles == stock and backend.valid_cost(extended.cycles), 'invalid extension cost')
    costs = {'stock': stock, 'ext': extended.cycles}
    if adjust is not None:
        terms = adjust(*native, extended, scale)
        costs['balance'] = terms[0]
        require(backend.valid_cost(terms[0]) and (scale != 1 or terms[0] == extended.cycles), 'balance identity')
        result['l2_terms'] = list(terms[1:])
    return dict(result, refusal=None, cycles=costs,
                stock_context=backend.launch(cell, recipe, api.context_t(*native)),
                trace=extensions.observations(extended, cell, 'all', launch))


def forecast(row, kernel, graph, rate=None, adjust=None):
    launch = packet_args(row, kernel)
    require(encode(launch) == encode(row['launch']) and row['edit'] == 'add_node(USO,mode=1)' and row['base'] == '',
            'unexpected graph edit or launch')
    recipe = kernel['recipe']
    before, after, *_ = backend.close(recipe, row['cell'], row['base'], row['edit'], graph, revision=BASE)
    require(before['SU'] and after['SU'] == after['mapping'] == after['shift'] == 0
            and before['GSU'] == after['GSU'] == 1, 'not the USO1 clamp')
    change = concentration(row, after) - concentration(row, before)
    require(0 < change < 1, 'no K-start spread lost')
    if rate is not None:
        require(row['arch'] == PRIMARY and adjust is not None and row['cell']['DU'] in (64, 128),
                'rate outside registered regime')
    scale = 1. if rate is None else exp(change * rate)
    api = backend.binding(BASE)
    off = estimate(api, recipe, before, row, 1., adjust)
    on = estimate(api, recipe, after, row, scale, adjust)
    result = dict(key={key: row[key] for key in (*FIELDS, 'lane')}, lost_spread=change, off=off, on=on,
                  refusal=off['refusal'] or on['refusal'], delta_pct=None, delta_cycles=None)
    if not result['refusal']:
        delta = {method: on['cycles'][method] - value for method, value in off['cycles'].items()}
        result.update(delta_cycles=delta, delta_pct={method: 100 * value / off['cycles'][method]
                                                    for method, value in delta.items()} | {'zero': 0.})
    return result


def evaluate(name):
    require(name in ('local', 'probe'), 'hold-out reserved until constants freeze')
    git('merge-base', '--is-ancestor', DESIGN, 'origin/pt/codex-usotail')
    design = verified(RESULTS / (name + '.json'), DESIGN)
    plan = parse(design)
    graph = parse(verified(GRAPH, BASE))
    api = backend.binding(BASE)
    build = Path(api._pyorigami.__file__).resolve().parents[2]
    rows = [forecast(row, plan['kernels'][row['uid']], graph) for row in plan['rows']]
    return dict(schema='usotail/prospective/1', cohort=name, design=DESIGN, design_sha256=sha(design),
                native=BASE, trees=(build / 'trees').read_text().splitlines(),
                implementation_sha256=sha(Path(__file__).read_bytes()),
                constants_sha256=extensions.constants()[1], rows=rows)


def projection(result):
    name = result['cohort']
    return dict(schema='codex-usotail/pre/1', edit_ops=['add_node(USO,mode=1)'],
                nodes=['USO', 'StaggerU', 'K_START_SPREAD', 'L2_REQUEST_BALANCE', 'TIME'],
                edges=['clamp:USO1->StaggerU', 'perf:StaggerU->K_START_SPREAD', 'K_START_SPREAD -> TIME'],
                regime=dict(arch=LOCAL if name == 'local' else PRIMARY, cohort=name, dtype='f16', K=2048, GSU=1),
                predicted_delta=dict(path='USO1 -> clamp -> Origami(after) - Origami(before), same physical incumbent',
                                     percent={row['key']['id']: row['delta_pct'] for row in result['rows']}),
                measured_delta=None,
                evidence=dict(path=f'graph/origami/usotail/{name}-pre.json', sha256=sha(encode(result))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name', choices=['local', 'probe'])
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    result = evaluate(options.name)
    publish(RESULTS / (options.name + '-pre.json'), encode(result), options.write)
    publish(EDITS / f'codex-usotail-{options.name}-pre.json', encode(projection(result)), options.write)
    for item in result['rows']:
        print(item['key']['index'], item['refusal'] or item['delta_pct'])

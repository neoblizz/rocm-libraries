#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:~/pt-data/codex-gfx1201-9/native/py python3 -B -m gfx1201_9.predict [--write]."""

import argparse
from collections import Counter
import math

from codex_review_library import read
from detaxis.packet import uid_number
from gfx1201_9.panel import BASE, CASES, INVENTORY, LIB, OUT, json_lines, read_lines, recovery
from gfx1201_9.remap import GAP, MANIFEST
from gfx1201_9.screen import SCREEN
from graph_core import ceil_div, correctness
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, unique, verified
from graph_origami.panel import local_kernel


PRICES = OUT / 'predictions.jsonl'
METHODS = ('stock', 'traffic', 'reuse', 'camping', 'sliding')
STRICT = 'add_node(USO,mode=1)'
COLUMN = 'add_node(USO,mode=2)'
OPS = dict(on='', strict=STRICT, remove='remove_node(StaggerU)', col=COLUMN,
           row='rewire_edge(StaggerUMapping,wg1)', cap2=COLUMN + ';set(StaggerU=2)',
           cap8=COLUMN + ';set(StaggerU=8)', panel=STRICT + ';add_node(PanelPitchA,pitch=256)',
           strip=STRICT + ';add_node(StripA,pitch=256)')


def design(row):
    """One requested axis not covered by a multi-start incumbent. No model-dependent choice."""
    axis = 'col' if row['sum'] else 'row'
    arms = ['on', 'strict', 'remove', axis]
    proposal = axis if row['starts'] > 1 else None
    if row['cohort'].startswith('band'):
        require(recovery(row) == row['cohort'] and axis == 'col', 'inadmissible cap')
        proposal = 'cap' + row['cohort'][4:]
        arms.append(proposal)
    if row['cohort'].startswith('pack'):
        require(recovery(row) == row['cohort'], 'inadmissible pack')
        proposal = 'strip'
        arms.extend(['panel', 'strip'])
    contrasts = [arm + '/on' for arm in arms[1:]] + [arm + '/strict' for arm in arms[2:]]
    if proposal in ('cap2', 'cap8'):
        contrasts.append(proposal + '/col')
    if proposal == 'strip':
        contrasts.append('strip/panel')
    return arms, proposal, contrasts


def regime(row):
    height, width, step = row['mt']
    return dict(arch='gfx1201', dtype=row['dtype'], dtypeB=row['dtype'], transA=row['layout'][0],
                transB=row['layout'][1], M=row['M'], N=row['N'], K=row['K'], batch=1, GSU=1,
                MT0=height, MT1=width, DU=step, prepacked=row['cohort'].startswith('pack'))


def endpoint(incumbent, cell):
    api = backend.binding(BASE)
    spec = backend.arguments(incumbent, cell)
    args = backend.native(spec, revision=BASE)
    stock = api.compute_total_latency(*args)
    disabled = api.estimate_with_mechanisms(*args, api.mechanisms_t())
    require(disabled.stock_cycles == stock == disabled.cycles and backend.valid_cost(stock), 'stock unsupported')
    stock_plan = backend.launch(cell, incumbent, api.context_t(*args))
    launch, flags = extensions.resolved_launch(cell, incumbent)
    if launch['strip_a']:
        launch['panel_gap_a_bytes'] = cell['panel_pitch']
    require(launch['panel_gap_a_bytes'] == (GAP if cell.get('layoutA') in ('StripA', 'PanelPitchA') else 0)
            and set(flags) <= {'packing_unpriced'} and launch['parts'] == 1 and launch['warm'], 'mapping unsupported')
    costs = {'stock': stock}
    for method in METHODS[1:]:
        result = api.estimate_with_mechanisms(*args, extensions.options(api, launch, method))
        require(result.stock_cycles == stock and backend.valid_cost(result.cycles), 'invalid extension cost')
        costs[method] = result.cycles
        diagnostics = extensions.observations(result, cell, method, launch)
        if method == 'traffic':
            traffic = {key: diagnostics[key] for key in ('concentration', 'l2_miss_bytes', 'dram_read_bytes')}
    return dict(cycles=costs, traffic=traffic, stock_flags=stock_plan['flags'], flags=flags,
                input_sha256=sha(encode([spec, launch])), grid=launch['grid'])


def transition(ends, pair, methods=METHODS):
    after, before = (ends[tag]['cycles'] for tag in pair.split('/'))
    return dict(delta_cycles={key: after[key] - before[key] for key in methods},
                log_ratio=dict(zero=0.0, **{key: math.log(after[key] / before[key]) for key in methods}))


def predict(row, record, proof, graph, *, revision=BASE, price=endpoint, methods=METHODS, calls=None):
    incumbent, size = local_kernel(record), record['sizeMapping']
    require(sha(encode(size)) == row['size_sha256'] and row['uid'] == incumbent['uid']
            and uid_number(row['uid']) == record['solutionUid'] and row['solution_index'] == incumbent['index']
            and row['symbol'] == incumbent['symbol_sha256'] and row['logic_index'] == record['libraryLogicIndex'],
            'incumbent identity changed')
    traversal = 32 << 22 | size['workGroupMappingXCC'] << 16 | size['workGroupMapping']
    require(traversal == 134283272 and size['workGroupMappingXCCGroup'] == -1, 'unsupported traversal')
    arms, proposal, pairs = design(row)
    ends = {}
    for name in arms:
        _, cell, _, trace = backend.close(incumbent, regime(row), '', OPS[name], graph, revision=revision)
        require(cell['GSU'] == 1 and cell['WGM'] == 8 and cell['GA'] == 2, 'non-stagger schedule change')
        word = row['words'][1] | cell['SU'] << 16 | cell['shift'] << 24 | cell['mapping'] << 29
        verdict = correctness(cell)
        axes = [axis for axis in ('rows', 'cols') if verdict[axis[:-1].upper() + '_UNIFORM']]
        require(axes and verdict['ACCUMULATION'] == 'single', 'no protected axis')
        priced = price(incumbent, cell)
        require(priced['grid'] == row['grid'], 'native schedule differs')
        if name in ('panel', 'strip'):
            require(proof['dense']['code'] == row['code'] and proof[name]['symbol'] == row['symbol']
                    and len({proof[key]['code'] for key in ('dense', 'panel', 'strip')}) == 3, 'remap proof')
        ends[name] = dict(word=word, axes=axes, effective=backend.resolved_stagger(cell),
                          closure=[edge for edge, _ in trace if not edge.startswith('op:')], **priced)
    require([ends[name]['word'] for name in arms[:2]] == row['words']
            and ends['on']['axes'] == row['prediction']['axis_su_on']
            and ends['strict']['axes'] == ends['remove']['axes'] == ['rows', 'cols'], 'axis/packed mismatch')
    operations = 2 * row['M'] * row['N'] * row['K']
    if calls is None:
        calls = max(4, min(128, ceil_div(2**36, operations)))
    return dict(id=row['id'], uid=row['uid'], recipe_sha256=sha(encode(incumbent)), traversal=traversal,
                calls=calls, arms=arms, ends=ends, proposal=proposal,
                contrasts={pair: transition(ends, pair, methods) for pair in pairs})


def predictions():
    graph = parse(verified(GRAPH, BASE))
    require(extensions.constants()[1] == sha((ROOT / 'graph/origami/constants-ext.json').read_bytes()),
            'phase constants changed')
    inventory = parse(INVENTORY.read_bytes())
    require(inventory['sample_sha256'] == sha(CASES.read_bytes()), 'panel changed')
    proof = parse(MANIFEST.read_bytes())
    records = {}
    for info in inventory['tables'].values():
        library = LIB / info['release']
        require(sha(library.read_bytes()) == info['release_sha256'], 'replaced library')
        records.update(unique((item['index'], item) for item in read(library)['solutions']))
    screen = parse(SCREEN.read_bytes())
    require(screen['inventory'] == sha(INVENTORY.read_bytes()), 'wrong exposure audit')
    rows = [row for row in read_lines(CASES) if row['id'] not in screen['withheld']]
    require([row['id'] for row in rows] == screen['cleared'], 'screen not a partition')
    return [predict(row, records[row['solution_index']], proof.get(row['uid']), graph) for row in rows]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    prices = predictions()
    publish(PRICES, json_lines(prices), args.write)
    print('timing proposals:', Counter(item['proposal'] for item in prices))
    print('stock flags:', Counter(tuple(item['ends']['on']['stock_flags']) for item in prices))
    for method in METHODS:
        print(method, 'nonzero vs on:', Counter(tag for item in prices for tag, price in item['contrasts'].items()
                                              if tag.endswith('/on') and price['log_ratio'][method]))

#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m detaxis.forecast [--write]."""

import argparse
from pathlib import Path

import graph_core as core
from detaxis import acquire, gates
from detaxis.axis import predict
from detaxis.packet import FIELDS, NAMES
from detaxis.registry import BASE, OUT, blob
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, verified
from usotail import model


PANEL = 'd86a15c8791da199b0d04f933e6abf7a7be04ac9'
DRIVER = 'a1e5b0495dd59f9bda4ee55dfd300e6a58ffdfbe'
RAW = '6eb689764c55be90078dc32c0c59aad556ee264c'
GATES = '286ee3b35831520f8c53a3eb02405086af209a63'
GATE_EDIT = 'graph/edits/codex-detaxis-column.json'
PATTERN = 'graph/patterns/graph-core-uso2-keep-start-count.json'
PRE = ROOT / 'graph/edits/codex-detaxis-forecast.json'
ARMS = NAMES['column']
PAIRS = ('e1/off', 'e1/uso1', 'uso1/off')
METHODS = ('ext', 'stock', 'zero')
STRICT = 'add_node(USO,mode=1)'
EDGES = ['clamp:USO1->StaggerU', 'clamp:USO2->StaggerUMapping', 'der:StaggerUMapping->K_START_SPREAD',
         'perf:StaggerU->K_START_SPREAD', 'perf:SHARED_OPERAND_REUSE->TIME', 'perf:CHANNEL_CAMPING->TIME']


def admitted():
    acquire.revision(GATES)
    git('merge-base', '--is-ancestor', RAW, GATES)
    plan, results = acquire.checked('column', DRIVER, RAW)
    summary, arms = gates.score(plan, results)
    record = parse(verified(GATE_EDIT, GATES))
    require(record['evidence']['panel'] == PANEL and record['evidence']['publication'] == RAW
            and encode((summary, arms)) == encode((record['measured_delta'], record['arms']))
            and summary['verdict'] == 'passed' and summary['column']['accepted']
            and summary['tested'] == 16 and summary['protected_checks'] == 64, 'incomplete or failed D5 gates')
    return plan, results


def contrasts(endpoints):
    require(endpoints.keys() == set(ARMS), 'incomplete forecast')
    for item in endpoints.values():
        require(item['refusal'] is None and item['cycles'].keys() == set(METHODS) - {'zero'}
                and all(type(cost) in (float, int) and backend.valid_cost(cost) for cost in item['cycles'].values()),
                'unpriced or invalid endpoint')
    result = {}
    for pair in PAIRS:
        after, before = (endpoints[name]['cycles'] for name in pair.split('/'))
        delta = {method: after[method] - before[method] for method in before}
        percent = {method: 100 * value / before[method] for method, value in delta.items()}
        result[pair] = dict(delta_cycles=delta, delta_pct=dict(percent, zero=0.))
    return result


def price(row, recipe, graph, pattern, api):
    before, strict, _, trace = backend.close(recipe, row['cell'], '', STRICT, graph, revision=BASE)
    require(not core.check_predicates(pattern['applicability'], before)
            and not core.check_predicates(pattern['handoff_guard']['predicates'], before), 'outside E1g scope')
    cap = core.e1_start_count(before)
    require((cap is None) == (row['stratum'] == 'control'), 'wrong cap stratum')
    edit = pattern['trigger']['edit']
    if cap is not None:
        edit += ';' + core._bind(pattern['compensation']['edit'], before)
    reference, candidate, _, reaim = backend.close(recipe, row['cell'], '', edit, graph, revision=BASE)
    require(reference == before and strict['uso'] == 1 and candidate['uso'] == 2
            and candidate['SU'] == (cap or before['SU']), 'wrong mode or reference')
    endpoints = {}
    for name, cell, packet in zip(ARMS, (before, strict, candidate), row['launch'][12:], strict=True):
        word = int.from_bytes(bytes.fromhex(packet)[4:8], 'little')
        size = dict(recipe['size'], staggerU=cell['SU'], staggerStrideShift=cell['shift'],
                    staggerUMapping=cell['mapping'])
        prediction = row['predictions'][name]
        require(predict(cell, size, word) == prediction, 'closure differs from gated packet')
        endpoint = model.estimate(api, recipe, cell, row)
        launch = endpoint['launch']
        require(launch['stagger'] == dict(staggerU=prediction['effective'], staggerUMapping=cell['mapping'],
                                          staggerUStrideShift=cell['shift'])
                and launch['mapping']['wgm'] == cell['WGM'] and launch['parts'] == 1
                and not launch['dynamic'] and not launch['work_stealing'], 'wrong extended launch')
        endpoints[name] = dict(endpoint, word=word)
    return dict(edit=edit, cap=cap, closure=dict(uso1=trace, e1=reaim), endpoints=endpoints,
                contrasts=contrasts(endpoints))


def binding(row, receipt):
    validation = receipt['validation']
    require(receipt['refusal'] is None and validation and not validation['slots'], 'not an accepted gate')
    return dict(key={field: row[field] for field in FIELDS}, refusal=None, identity=validation['identity'],
                gate_sha256=receipt['receipt_sha256'], validation_sha256=sha(encode(validation)),
                layout=row['layout'], stratum=row['stratum'], calls=row['launch'][10])


def freeze():
    plan, receipts = admitted()
    graph = parse(blob(BASE, GRAPH))
    pattern = parse(blob(GATES, PATTERN))
    require(set(EDGES) <= {edge['id'] for edge in graph['edges']}, 'unknown graph path')
    api = backend.binding(BASE)
    trees = {path: git('rev-parse', f'{BASE}:{path}') for path in backend.TREES}
    require(all(git('rev-parse', f'{model.BASE}:{path}') == tree for path, tree in trees.items()),
            'estimator and native build disagree')
    sources = ['tools/graph_origami/backend.py', 'tools/graph_origami/extensions.py', 'tools/usotail/model.py',
               'graph/origami/constants.json', 'tools/graph_origami/build.sh']
    rows = [dict(binding(row, receipts[row['id']]),
                 **price(row, plan['kernels'][row['uid']]['recipe'], graph, pattern, api)) for row in plan['rows']]
    return dict(schema='codex-detaxis/forecast/1', panel=PANEL, plan_sha256=sha(encode(plan)),
                gates=GATES, gate_sha256=sha(verified(GATE_EDIT, GATES)), gate_publication=RAW,
                pattern=PATTERN, pattern_sha256=sha(blob(GATES, PATTERN)), graph_sha256=sha(blob(BASE, GRAPH)),
                native=BASE, trees=trees, constants_sha256=extensions.constants()[1],
                sources={name: sha(verified(name, BASE)) for name in sources},
                implementation_sha256=sha(Path(__file__).read_bytes()), switches=extensions.SWITCHES['all'],
                rows=rows)


def projection(result):
    return dict(schema='codex-detaxis/timing/1', edit_ops=[STRICT, 'add_node(USO,mode=2)',
                'set(StaggerU=$E1_SU) only when the cap applies'], edges=EDGES,
                nodes=['USO', 'StaggerU', 'StaggerUMapping', 'K_START_SPREAD', 'SHARED_OPERAND_REUSE',
                       'CHANNEL_CAMPING', 'TIME'], regime='MI300X FP16 TT/NT GridBased GSU1, D5 only',
                predicted_delta=dict(path='Gated word -> effective launch -> Origami(after) - Origami(before)',
                                     comparisons={row['key']['id']: row['contrasts'] for row in result['rows']}),
                measured_delta=None, evidence=dict(path='graph/detaxis/freeze.json', sha256=sha(encode(result)),
                                                    panel=PANEL, gates=GATES))


def approved_gates(plan, permits):
    pin = permits['freeze']
    require(permits == dict(panel=PANEL, freeze=pin, acquisition=pin), 'wrong timing grants')
    git('merge-base', '--is-ancestor', GATES, pin)
    original, receipts = admitted()
    frozen = parse(verified(OUT / 'freeze.json', pin))
    require(encode(original) == encode(plan) and frozen['plan_sha256'] == sha(encode(plan))
            and frozen['panel'] == PANEL and frozen['gates'] == GATES and frozen['gate_publication'] == RAW
            and frozen['gate_sha256'] == sha(verified(GATE_EDIT, GATES))
            and frozen['implementation_sha256'] == sha(verified(Path(__file__), pin))
            and encode(projection(frozen)) == verified(PRE, pin), 'wrong forecast or gate archive')
    for row, predicted in zip(plan['rows'], frozen['rows'], strict=True):
        expected = binding(row, receipts[row['id']])
        require(encode(expected) == encode({key: predicted[key] for key in expected})
                and all(predicted['endpoints'][name]['word'] == row['predictions'][name]['word'] for name in ARMS)
                and encode(contrasts(predicted['endpoints'])) == encode(predicted['contrasts']), 'forecast mismatch')
    return receipts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = freeze()
    publish(OUT / 'freeze.json', encode(result), args.write)
    publish(PRE, encode(projection(result)), args.write)
    for pair in PAIRS:
        print(pair, {method: sum(row['contrasts'][pair]['delta_pct'][method] != 0 for row in result['rows'])
                     for method in METHODS}, 'nonzero forecasts')

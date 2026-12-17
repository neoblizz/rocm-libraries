"""Usage: PYTHONPATH=tools:<ext>/py python3 -m graph_origami.examples [--write]. CPU, retrospective."""

import argparse

from graph_origami import bridge, menu
from graph_origami.evidence import OUT, ROOT, encode, parse, publish, require, sha, verified


DESTINATION = ROOT / 'graph/edits/codex-origami-d3.json'
EVIDENCE = 'b002ffea126d656ada192661957e644cb3018c71'
FREEZE = '009712c7438c7b9857aa06fa9eafc743b46530cf'
EXAMPLES = {
    'K1s': ('both', ['WORKSPACE', 'PREPACKED_WEIGHTS']),
    'C1': ('col', []),
    'm5f2598e925': ('none', ['WORKSPACE']),
    'mbc1f81d0d0': ('none', ['WORKSPACE']),
}


def lookup(key):
    case, incumbent = bridge.case_inputs(key)
    requirement, contracts = EXAMPLES[key]
    request = menu.propose(case['base'], incumbent, case['cell'], method='all',
                           requirement=requirement, available=contracts)
    marked = bridge.attach(request['prices'])
    lookup_edges = {edge['id']: edge for edge in marked['edges']}
    lookup_weights = marked['origami']['weights']
    references = {item['weight_id']: item for item in request['candidates']}
    proposals = []
    for price in request['prices'][1:]:
        weight_id = price['weight_id']
        candidate = references[weight_id]
        weight = lookup_weights[weight_id]
        targets = [lookup_edges[name] for name in price['edge_ids']]
        require(all(weight_id in edge['origami_weight_ids'] for edge in targets), 'annotation missing')
        rank = request['ranked'].index(weight_id) + 1 if weight_id in request['ranked'] else None
        proposals.append(dict(weight_id=weight_id, status=price['status'], rank=rank,
                              compensation=candidate['compensation'], replaces_trigger=candidate['replaces_trigger'],
                              edit=candidate['edit'], patterns=candidate['patterns'], needs=price['needs'],
                              nodes=sorted({edge[name] for edge in targets for name in ('source', 'target')}),
                              edges=price['edge_ids'], paths=price['paths'], closure=price['closure'],
                              predicted_delta=weight['delta_pct'], predicted_cycles=weight['delta_cycles'],
                              recovery_pct=candidate['recovery_pct'], refusals=price['refusals'],
                              measured_delta=None, evidence=None))
    return dict(id=key, uid=incumbent['uid'], index=incumbent['index'], trigger=case['base'],
                regime=case['cell'], requirement=requirement, available=contracts, matched_edit=case['edit'],
                ranked=request['ranked'], proposals=proposals, excluded=request['excluded'])


def document():
    examples = [lookup(key) for key in EXAMPLES]
    forecast = verified(OUT / 'switched.json', FREEZE)
    archive = {row['id']: row for row in parse(forecast)['rows']}
    results = verified(OUT / 'switched-scores.json', EVIDENCE)
    observations = {row['id']: row for row in parse(results)['rows']}
    for example in examples:
        price, observation = archive[example['id']], observations[example['id']]
        require(price['uid'] == observation['uid'] == example['uid'] and example['index'] == price['source_index']
                and price['base'] == example['trigger'] and price['edit'] == example['matched_edit'], 'wrong match')
        matched, = [option for option in example['proposals'] if not option['replaces_trigger']
                    and option['compensation'] == example['matched_edit']]
        require(matched['predicted_delta'] == price['delta_pct']['all'] == observation['prices']['all'],
                'fixed menu and preexisting contrast disagree')
        matched.update(measured_delta=observation['observed'], floor_pct=observation['floor'],
                       floor_kind=observation['noise'], evidence=observation['evidence'])
    return dict(schema='graph-origami/menu-examples/1', id='codex-origami-d3', status='retrodiction',
                model_commit=bridge.MODEL, method='all', forecast_commit=FREEZE, forecast_sha256=sha(forecast),
                scores_commit=EVIDENCE, scores_sha256=sha(results),
                units='predicted_delta and measured_delta in % vs trigger; negative is faster. Recovery has opposite sign.',
                scope='Illustrative cases after exposure. Quotes precede the join. Only exact archived contrasts joined.',
                costs='Worker context, traffic and fixup proxies; no packing, allocation or host timing. No new kernels.',
                limits='No discovery, menu accuracy or enabling claim. Null measurement is not zero.', edits=examples)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    publish(DESTINATION, encode(document()), parser.parse_args().write)

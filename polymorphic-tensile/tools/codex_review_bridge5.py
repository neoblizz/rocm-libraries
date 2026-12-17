#!/usr/bin/env python3
"""Usage: from target polymorphic-tensile/, PYTHONPATH=tools:<ext>/py python3 -B <review>/codex_review_bridge5.py [--witness]."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path('tools').resolve()))
import graph_core as core
from graph_origami import bridge, menu
from graph_origami.evidence import encode, require


EXAMPLES = 'graph/edits/codex-origami-d3.json'
DIGEST = '99e4f6e5f369c852a933c10c4fcc7752cea575fc93e7caa3dc8e21f54ec2b4d2'
CASES = {'K1s': ('both', 6), 'C1': ('col', 4), 'm5f2598e925': ('none', 1), 'mbc1f81d0d0': ('none', 1)}


def data(rev, filename, digest=None):
    blob = subprocess.check_output(['git', 'show', f'{rev}:polymorphic-tensile/{filename}'])
    require(blob == Path(filename).read_bytes() and (not digest or digest == sha256(blob).hexdigest()), 'input drift')
    return json.loads(blob)


def controls(witness):
    case, kernel = bridge.case_inputs('K1s')
    reference = bridge.predict(case['base'], kernel, case['cell'], method='all')
    bridge.attach([reference])
    admitted = []
    for label, ids in [('nonterminal', ['perf:SummationSplit->GRID_FILL']),
                       ('substitution', ['sub:SummationSplit~StaggerU']),
                       ('duplicate', reference['edge_ids'] * 2), ('summary', None)]:
        altered = deepcopy(reference)
        if ids is None:
            altered['delta_pct'] = 99
        else:
            altered['edge_ids'] = altered['weight']['edge_ids'] = ids
            altered['weight_id'] = sha256(encode(altered['weight'])).hexdigest()
        try:
            bridge.attach([altered])
        except ValueError:
            continue
        admitted.append(label)
    invalid, native = [], []
    for field, value in dict(SU=32., mapping=False, n_sum_idx=True, PGR=2., ws_bpe=4.).items():
        try:
            bridge.predict(case['base'], kernel, dict(case['cell'], **{field: value}), method='all')
        except ValueError:
            continue
        except TypeError:
            native.append(field)
        else:
            invalid.append(field)
    print('invalid routes admitted', admitted, 'invalid regimes admitted', invalid, 'native type errors', native)
    if witness:
        require(len(admitted) == 4 and len(invalid) == 3 and len(native) == 2, 'R114/115 control mismatch')
    else:
        require(not (admitted or invalid or native), 'bridge did not fail closed')


def coverage(request, graph):
    document = bridge.attach(request['prices'])
    weights = document.pop('origami')['weights']
    references = {key: set() for key in weights}
    for edge in document['edges']:
        ids = edge.pop('origami_weight_ids', [])
        require(len(ids) == len(set(ids)), 'multiple references on one edge')
        for key in ids:
            require((edge['type'] == 'perf' and edge['target'] == 'TIME') or
                    (edge['type'] == 'substitution' and weights[key]['role'] == 'recovery'), 'wrong edge type')
            references[key].add(edge['id'])
    require(encode(document) == encode(graph) and len(weights) == len(request['prices']), 'non-additive overlay')
    for price in request['prices']:
        key = price['weight_id']
        require(sha256(encode(weights[key])).hexdigest() == key and encode(weights[key]) == encode(price['weight'])
                and sorted(references[key]) == price['edge_ids'], 'inexact weight or target set')


def example(item, forecast, result, graph):
    key = item['id']
    case, incumbent = bridge.case_inputs(key)
    requirement, offer_count = CASES[key]
    require(item['requirement'] == requirement and item['regime'] == case['cell']
            and item['uid'] == forecast['uid'] == result['uid'] == incumbent['uid'] == case['uid']
            and item['index'] == forecast['source_index'] == case['source_index'] == incumbent['index']
            and item['trigger'] == forecast['base'] == case['base']
            and item['matched_edit'] == forecast['edit'] == case['edit'], 'not the archived contrast')
    inputs = encode([incumbent, case, graph])
    request = menu.propose(case['base'], incumbent, case['cell'], method='all', requirement=requirement,
                           available=item['available'], graph=graph)
    coverage(request, graph)
    require(inputs == encode([incumbent, case, graph]), 'mutated caller inputs')
    trigger, *prices = request['prices']
    baseline = trigger['weight']['after']
    require(offer_count == len(prices) and item['excluded'] == request['excluded'], 'candidate drift')
    prices_by_delta = []
    identities = {menu.action(trigger['edited'])}
    for quote, candidate, archived in zip(prices, request['candidates'], item['proposals'], strict=True):
        weight = quote['weight']
        require(weight['role'] == 'recovery' and weight['uid'] == item['uid'] and weight['source_index'] == item['index']
                and weight['before'] == baseline and 'KernelSubstitution' not in weight['edit']
                and weight['edit'] == archived['edit'] == candidate['edit']
                and quote['weight_id'] == candidate['weight_id'] == archived['weight_id'], 'not a same-recipe recovery')
        after = quote['edited']
        identity = menu.action(after)
        require(core.requirement_ok(after, requirement) and identity not in identities
                and set(quote['needs']) <= set(item['available']) and candidate['final_action'] == list(identity),
                'ineligible or duplicate action')
        identities.add(identity)
        require(quote['status'] == archived['status'] and quote['paths'] == archived['paths']
                and quote['edge_ids'] == archived['edges'] and encode(quote['closure']) == encode(archived['closure']),
                'route drift')
        delta = weight['after']['cycles'] - baseline['cycles']
        change = 100 * delta / baseline['cycles']
        require(archived['predicted_cycles'] == delta and archived['predicted_delta'] == change
                and candidate['recovery_pct'] == archived['recovery_pct'] == -change, 'wrong reference')
        if change:
            require(quote['status'] == 'priced_grid_proxy', 'unrankable')
            prices_by_delta.append((change, weight['edit'], quote['weight_id']))
        else:
            require(quote['status'] == 'projected_tie' and archived['rank'] is None, 'ranked tie')
    order = [entry[-1] for entry in sorted(prices_by_delta)]
    require(order == request['ranked'] == item['ranked'] and
            [key for value, _, key in sorted(prices_by_delta) if value < 0] == request['predicted_improvements'], 'rank')
    matched = []
    for proposal in item['proposals']:
        identity = proposal['weight_id']
        require(proposal['rank'] == (order.index(identity) + 1 if identity in order else None), 'rank index')
        if not proposal['replaces_trigger'] and proposal['compensation'] == case['edit']:
            require(proposal['predicted_delta'] == forecast['delta_pct']['all'] == result['prices']['all']
                    and proposal['measured_delta'] == result['observed'] and proposal['floor_pct'] == result['floor']
                    and proposal['evidence'] == result['evidence'] and proposal['floor_kind'] == result['noise'], 'join')
            matched.append(proposal)
        else:
            require(proposal['measured_delta'] is None and proposal['evidence'] is None, 'invented observation')
    row, = matched
    print(key, len(prices), 'candidates', len(order), 'ranked; match', row['rank'], row['predicted_delta'],
          row['measured_delta'], 'floor', row['floor_pct'])


def d3():
    examples = data('5843a0cf608', EXAMPLES, DIGEST)
    graph = data('e10dc962140', 'graph/graph-v2.json')
    raw = data('009712c7438', 'graph/origami/switched.json', examples['forecast_sha256'])
    scores = data('b002ffea126', 'graph/origami/switched-scores.json', examples['scores_sha256'])
    require([item['id'] for item in examples['edits']] == list(CASES), 'examples changed')
    patterns = core.load_patterns()
    for pattern in patterns:
        pattern.update(measured_recovery=object(), costs=object(), derived_from=object(), expected_recovery=object())
    with patch.object(core, 'load_patterns', return_value=patterns), patch.object(core, 'predict', side_effect=AssertionError):
        for item in examples['edits']:
            observed, = [row for row in scores['rows'] if row['id'] == item['id']]
            forecast, = [row for row in raw['rows'] if row['id'] == item['id']]
            example(item, forecast, observed, graph)
    case, kernel = bridge.case_inputs('C1')
    before = bridge.predict(case['base'], kernel, case['cell'], method='all')['edited']
    require(menu.action(dict(before, WGM=1)) != menu.action(dict(before, WGM=8)), 'R78 key collision')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--witness', action='store_true')
    args = parser.parse_args()
    controls(args.witness)
    if not args.witness:
        d3()

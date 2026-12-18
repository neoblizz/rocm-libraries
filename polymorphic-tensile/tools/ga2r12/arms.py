"""Usage: from ga2r12.arms import evaluate  # exposed, bound model12 removals only."""

from math import gcd, isfinite

from add11 import adapter
from busyrate9 import neighbors, post, predict, reduction, traffic
from ga3_10.frontier import CYCLES_PER_US
from graph_origami import backend
from graph_origami.evidence import encode, require, sha
from model12 import pricing
from perfwave9.forecast import graph_input


def geometry(row, packets):
    """Use only after pricing.bind has validated the entire ABI-specific packet."""
    cell = row['cell']
    elements = cell['M'] * cell['N']
    vector = gcd(cell['M'], 4) if elements > 2048 else 1
    main, helper = packets['S']['launches']
    unsplit, = packets['T']['launches']
    require((row['ga'], row['natural'], row['parts'], cell['batch']) == (2, 2, 1, 1)
            and main['raw'][1] & 0x3fff == helper['gsu'] == main['gsu'] == 2
            and unsplit['raw'][1] & 0x3fff == unsplit['gsu'] == 1 and unsplit['space'] == 0
            and main['groups'] == 2 * unsplit['groups'] == 2 * row['tiles']
            and main['space'] == helper['space'] == 8 * row['tiles'] * cell['MT0'] * cell['MT1']
            and helper['width'] == 256 and helper['groups'] == -(-elements // (vector * 256)),
            'not a bound two-plane removal')
    return dict(elements=elements, vector=vector, groups=helper['groups'], workspace=helper['space'])


def transfer(output, shape):
    """Hypothesis: same R17 slot by D and VW, NOT an assertion of helper identity."""
    _, stream, _, slots = reduction.profiles()
    elements = shape['elements']
    if output not in slots:
        return None, 'unprofiled_output'
    if shape['vector'] != 4:
        return None, 'not_vw4'
    slot = slots[output]['2']
    knots = slot['levels']
    if not knots[0]['elements'] <= elements <= knots[-1]['elements']:
        return None, 'outside_profile'
    service = post.estimate(slots, output, 2, elements, slot['symbol'])
    write = traffic.interpolate(stream, 'write', 8 * elements) - traffic.interpolate(stream, 'control', 8 * elements)
    return dict(post=service * CYCLES_PER_US, write=max(0., write) * CYCLES_PER_US), None


def replace(paid, service):
    """F2 service delta, on the currently active clock, without the GA3 refill."""
    require(0 < paid['post'] < paid['fp'] and paid['epilogue'] > 0 and not paid['tree'], 'invalid native post')
    if service is None:
        return paid['fp']
    require(service['post'] > 0 and service['write'] >= 0, 'invalid replacement')
    return paid['fp'] - paid['post'] + service['post'] + max(0., service['write'] - paid['epilogue'])


def delta(before, after):
    require(0 < before and 0 < after and isfinite(before + after), 'invalid endpoint')
    return 100 * (after / before - 1)


def evaluate(row, kernel, packets, price, bills, control):
    shape = geometry(row, packets)
    service, reason = transfer(row['out'], shape)
    _, _, graph, profiles = pricing.inputs()
    recipe = kernel['recipe']
    cell, _ = graph_input(row, recipe, packets['S'], graph, predict.NATIVE)
    arguments = backend.arguments(recipe, cell)
    before, after = (price['cycles'][arm] for arm in 'ST')
    clock = {cell['dtype'], cell['dtypeB']} <= pricing.FP8
    require(sha(encode(arguments)) == control['spec'] and cell['ws_bpe'] == 4
            and price['default'] == 'F0' and price['predicted_delta'] == delta(before['F0'], after['F0'])
            and price['native_fallback'] in ('unprofiled_output', 'different_helper')
            and all(bill['f1']['total'] == bill['f1']['original'] for bill in bills.values())
            and ('Fp8' in before) == ('Fp8' in after) == clock, 'wrong P1 route')
    curves = {'F0': reduction.profiles()[0]}
    if clock:
        curves['Fp8'] = neighbors.rates(profiles, bills['S']['fp8']['pressure'])
    paid = {}
    for method, curve in curves.items():
        terms = adapter.breakdown(arguments, control['launch'], curve, packets['S']['launches'][0]['width'])
        require(terms['fp'] == before[method], 'native S reconstruction drift')
        paid[method] = terms
    active = 'Fp8' if clock else 'F0'
    require(paid[active]['post'] == paid['F0']['post'], 'native post changed with the clock')
    cycles = dict(P1=[before['F0'], after['F0']], A=[replace(paid['F0'], service), after['F0']],
                  B=[before[active], after[active]], C=[replace(paid[active], service), after[active]])
    return dict(**shape, post_abstain=reason, clock_abstain=None if clock else 'not_two_fnuz',
                native_fallback=price['native_fallback'], native_post=paid['F0']['post'], service=service,
                paid_epilogue={method: terms['epilogue'] for method, terms in paid.items()},
                ghz={method: [bills[arm]['fp8']['ghz'] if method == 'Fp8' else bills[arm]['f1']['clock']
                              for arm in 'ST'] for method in curves},
                cycles=cycles, predicted_pct={key: delta(*pair) for key, pair in cycles.items()},
                frozen_F2=price['delta_pct']['F2'], frozen_refill=price['delta_pct']['F2+GA3'])

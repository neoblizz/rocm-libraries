"""Usage: from ga2r12.pricing import clock_quotes  # replay both arms, with no label inputs."""

from eval12.forecast import P1
from ga2r12 import arms
from graph_origami.evidence import require, sha, unique, verified
from model12 import pricing as parent
from perfwave9.panel import compact


def abstention(frame, row, kernel, price):
    if price['predicted_delta'] is None:
        return 'unpriced_parent'
    if (row['ga'], row['natural'], row['parts']) != (2, 2, 1):
        return 'not_ga2_removal'
    cell, recipe = row['cell'], kernel['recipe']
    if not {cell['dtype'], cell['dtypeB']} <= parent.FP8:
        return 'not_two_fnuz'
    if (frame.get('abi') != 'abi1' or frame.get('extension') != 'x1' or row.get('wire') != 'x1'
            or row['scale_ab'] != 'Scalar' or cell['layoutA'] != 'natural' or row.get('allocation') not in (None, 'X1-F')
            or recipe['swizzleA'] or recipe['swizzleB'] or recipe['size']['matrixInstruction'] != [16, 16, 32, 1]
            or recipe['types']['mi'] not in ('Float8_fnuz', 'BFloat8_fnuz')):
        return 'outside_x1_scalar'
    if price['native_fallback'] not in ('unprofiled_output', 'different_helper'):
        return 'different_post_contract'
    return None


def clock_projection(frame, row, packets, price):
    """Project B from one checked P1 bill. Invalid packets and price drift are errors, not abstentions."""
    kernel = frame['kernels'][row['uid']]
    require(all(row[key] == price[key] for key in ('uid', 'body', 'problem', 'ga', 'natural', 'parts'))
            and price['packets_sha256'] == sha(compact(packets)), 'wrong incumbent or launch')
    reason = abstention(frame, row, kernel, price)
    if reason:
        return None, reason
    shape = arms.geometry(row, packets)
    cycles = price['cycles']
    require(price['default'] == 'F0' and price['predicted_delta'] == arms.delta(cycles['S']['F0'], cycles['T']['F0'])
            and all(cycles[arm]['F0'] == cycles[arm]['F2'] == cycles[arm]['F2+GA3'] for arm in 'ST'),
            'unexpected parent route')
    before, after = (cycles[arm]['Fp8'] for arm in 'ST')
    predicted = arms.delta(before, after)
    require(predicted == price['delta_pct']['Fp8'], 'different clock projection')
    return dict(cycles=[before, after], predicted_pct=predicted, shape=shape), None


def clock_quote(frame, row, packets, price):
    projection, reason = clock_projection(frame, row, packets, price)
    require(price['predicted_delta'] is not None, 'missing P1 is not an abstention')
    baseline = [price['cycles'][arm][price['default']] for arm in 'ST']
    require(arms.delta(*baseline) == price['predicted_delta'], 'changed P1 bill')
    candidate = baseline if reason else projection['cycles']
    identity = {field: row[field] for field in ('uid', 'symbol', 'body', 'code', 'problem')}
    return dict(**identity, packets_sha256=price['packets_sha256'], abstain=reason,
                cycles=dict(P1=baseline, GA2R=candidate), P1=price['predicted_delta'], GA2R=arms.delta(*candidate),
                delta_cycles=dict(P1=baseline[1] - baseline[0], GA2R=candidate[1] - candidate[0]))


def clock_quotes(frame, text, *, power_cap_w, cus):
    """Use the bound parent, not forecasts supplied by a caller. D27 is an independent prerequisite."""
    verified('tools/model12/pricing.py', P1)
    verified(parent.CONFIG, P1)
    packets = parent.bind(frame, text)
    rows = unique((row['id'], row) for row in frame['rows'])
    estimates = parent.calculate(frame, packets, power_cap_w=power_cap_w, cus=cus)
    quotes = unique((case, clock_quote(frame, rows[case], packets[case], price)) for case, price, _, _ in estimates)
    require(list(rows) == list(quotes), 'incomplete or reordered P1 replay')
    return quotes

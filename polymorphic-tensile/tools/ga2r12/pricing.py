"""Usage: from ga2r12.pricing import clock_projection  # after model12.bind and calculate."""

from ga2r12 import arms
from graph_origami.evidence import require, sha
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

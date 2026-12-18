"""Usage: tools/fabric12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304"""

import argparse
from pathlib import Path
import sys

from add11 import adapter
from busyrate9 import neighbors, predict, reduction
from eval10 import panel
from fabric12 import calibrate, edge
from graph_origami import backend
from graph_origami.evidence import encode, parse, require, sha, verified
from model12 import pricing as parent
from perfwave9.forecast import graph_input
from perfwave9.panel import compact


PARENT = '671aebfb541c9d06cd49a7b6486f2d839fb74770'
CAPTURE = '86fa983422d108d0361e6fb786ad611d7b025e7e'


def inputs():
    verified('tools/model12/pricing.py', PARENT)
    policy = verified(parent.CONFIG, PARENT)
    raw = verified(calibrate.PROFILE, CAPTURE)
    record = parse(raw)
    profile = edge.identify(record['measured_delta']['24'])
    require(record['profile'] == profile, 'calibration drift')
    return profile, dict(policy_sha256=sha(policy), calibration_sha256=sha(raw))


def bind(frame, text, *, exposed=None):
    """Bind every launch before taking the predeclared GA2 addition subset on L7/L8 only."""
    require(exposed in (None, 'L7', 'L8') and frame['edit'] == 'gsu_strict', 'wrong edit')
    regime = ('x2g', 'abi2g') if exposed == 'L7' else ('x3f', 'abi3f')
    require((frame['extension'], frame['abi']) == regime, 'wrong fabric ABI')
    packets = parent.bind(frame, text)
    rows = [row for row in frame['rows'] if (row['ga'], row['natural'], row['parts']) == (2, 1, 2)]
    if exposed:
        require(frame['cohort'] == exposed, 'not the exposed replay panel')
        frame = dict(frame, rows=rows)
        packets = {row['id']: packets[row['id']] for row in rows}
    require(rows and len(rows) == len(frame['rows']), 'not a pure GA2 addition panel')
    return frame, packets


def components(row, recipe, item, control, graph, bill, cycles):
    """Reconstruct the exact warm Fp terms on the same native launch as the P1 bill."""
    cell, _ = graph_input(row, recipe, item, graph, predict.NATIVE)
    arguments = backend.arguments(recipe, cell)
    main = item['launches'][0]
    require(sha(encode(arguments)) == control['spec'] and cell['GA'] == 2 and cell['ws_bpe'] == 4
            and main['raw'][4:7] == [cell['M'], cell['N'], 1] and control['launch']['parts'] == item['gsu']
            and control['launch']['warm'], 'different fabric launch')
    clocks, _, table, _ = reduction.profiles()
    pressure = reduction.pressure(row, control['misses'])
    rates = clocks if pressure is None else neighbors.rates(table, pressure)
    detail = adapter.breakdown(arguments, control['launch'], rates, main['width'])
    active, refill = bill['f2'], bill['refill']
    require(pressure == bill['pressure'] and detail['fp'] == active['original'] == cycles['Fp']
            and detail['clock_ghz'] == active['clock'] and detail['tree'] == detail['service'] == 0
            and active['total'] == cycles['F2'] and active['total'] + refill['cycles'] == refill['total']
            == cycles[edge.BASELINE], 'P1 endpoint drift')
    return detail


def debit(direct, split, active, fallback):
    """Only a replaced post OR the native post is live. The store floor is an increment."""
    require(direct['post'] == 0 and split['post'] > 0, 'wrong native post count')
    if fallback is not None:
        require(not {'new', 'old', 'store_floor', 'epilogue'}.intersection(active)
                and active['total'] == split['fp'], 'fallback has a replacement')
        increment, post = 0., split['post']
    else:
        increment, post = active['store_floor'], active['new']
        require(active['epilogue'] == split['epilogue'] and active['old'] == split['post']
                and active['total'] == split['fp'] - split['post'] + post + increment, 'wrong post replacement')
    return dict(direct_epilogue=direct['epilogue'], split_epilogue=split['epilogue'],
                incremental_store=increment, active_post=post)


def extend(result, audit):
    """Append one experimental arm. Never change P1's default, prices or kernel."""
    before, after = result['cycles']['S'], result['cycles']['T']
    before[edge.METHOD] = before[edge.BASELINE]
    after[edge.METHOD] = after[edge.BASELINE] + audit['gap']
    require(backend.valid_cost(after[edge.METHOD]), 'unpriceable fabric bill')
    result['delta_pct'][edge.METHOD] = 100 * (after[edge.METHOD] / before[edge.METHOD] - 1)
    result['fabric'] = dict(audit, delta_cycles=after[edge.METHOD] - before[edge.METHOD])
    return result


def prices(frame, packets, profile, *, power_cap_w, cus):
    device = dict(power_cap_w=power_cap_w, cus=cus)
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        require(row['cell']['GSU'] == 1 and parent.default(row, kernel, abi=frame['abi'], **device) == edge.BASELINE,
                'outside the P1 GA2 addition regime')
    graph = parent.inputs()[2]
    rows = {}
    estimates = parent.calculate(frame, packets, **device)
    for row, (case, result, bills, controls) in zip(frame['rows'], estimates, strict=True):
        require(case == row['id'] and result['default'] == edge.BASELINE
                and result['packets_sha256'] == sha(compact(packets[case])), 'unbound P1 result')
        recipe = frame['kernels'][row['uid']]['recipe']
        direct, split = [components(row, recipe, packets[case][arm], controls[arm], graph, bills[arm],
                                    result['cycles'][arm]) for arm in 'ST']
        terms = debit(direct, split, bills['T']['f2'], result['native_fallback'])
        elements = row['cell']['M'] * row['cell']['N']
        audit = edge.charge(elements, profile, **terms)
        audit.update(elements=elements, native_post=split['post'], refill=bills['T']['refill']['cycles'])
        rows[case] = extend(result, audit)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('plan', 'kernels', 'packets'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--power-cap-w', required=True, type=int)
    parser.add_argument('--cus', required=True, type=int)
    args = parser.parse_args()
    profile, pins = inputs()
    raw, kernels, text = args.plan.read_bytes(), args.kernels.read_bytes(), args.packets.read_bytes()
    frame = parse(raw)
    panel.attach_kernels(frame, kernels)
    frame, packets = bind(frame, text.decode('ascii'))
    rows = prices(frame, packets, profile, power_cap_w=args.power_cap_w, cus=args.cus)
    sys.stdout.buffer.write(compact(dict(schema='model12/prices/1', plan_sha256=sha(raw), kernels_sha256=sha(kernels),
                                         packets_sha256=sha(text), deployment=False, rows=rows, **pins)))


if __name__ == '__main__':
    main()

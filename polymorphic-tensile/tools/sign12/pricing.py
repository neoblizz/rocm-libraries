"""Usage: tools/sign12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304."""

import argparse
from itertools import product
from math import isfinite
from pathlib import Path
import sys

from eval10 import panel
from ga3_10.frontier import CYCLES_PER_US, LAUNCH_CYCLES
from graph_origami import backend
from graph_origami.evidence import ROOT, parse, require, sha, unique, verified
from model12 import ga4, pricing as p1, replay, work
from perfwave9.panel import compact
from sign12 import join, rates


CALIBRATION = '21fdad3a2ea975ec2229aea01a90a96f57e13edb87de64eed69f676a55949539'
PLAN = '2a8409265ccb2ac44bb9a4674c2a236015a1cbdfb0e6c6a607cbb8e66153beb9'
BASE = '05bffd5c3fe'
POLICY = ROOT / 'graph/edits/codex-sign12-sign.json'
CONTROL = 'P1'
EDGE = 'P1+S'


class Premium:
    def __init__(self):
        raw = verified(rates.RATES, BASE)
        service = parse(raw)
        require(sha(raw) == CALIBRATION and service['admitted'] is True
                and service['evidence']['plan_sha256'] == sha(verified(join.PLAN, BASE)) == PLAN
                and all(service['gates'][gpu]['passed'] for gpu in join.DEVICES)
                and CYCLES_PER_US == 2100, 'unsealed or refused service')
        self.values = unique(((item['parts'], item['bytes'], item['tiles'], item['words']), item['H_us'])
                             for item in service['cells'])
        domain = {(parts, width, tiles, words) for parts, width, words in product(join.SPLITS, join.BYTES, join.WORDS)
                  for tiles in join.grids(parts)}
        require(domain == self.values.keys() and all(isfinite(value) and value > 0 for value in self.values.values()),
                'invalid premium grid')

    def lookup(self, parts, width, tiles, words):
        require(width in join.BYTES and all(isinstance(dim, int) for dim in (parts, width, tiles, words)),
                'discrete split geometry')
        return ga4.interpolate(join.grids(parts), tiles, lambda count: ga4.interpolate(
            join.WORDS, words, lambda payload: self.values[parts, width, count, payload]))


def schedule(row, kernel, arms):
    shape = work.schedule(row, kernel, arms)
    if isinstance(shape, str):
        return shape
    size = kernel['recipe']['size']
    if size['LocalSplitU'] != 4 or shape['threads'] != 256 or shape['waves'] != 4:
        return 'not the four-wave LSU4 suffix'
    if shape['output_bytes'] not in join.BYTES or shape['words'] not in range(1, 17):
        return 'unmeasured full-tile payload'
    cell = row['cell']
    if cell['K'] % (cell['DU'] * shape['parts']):
        return 'unequal or fractional K trips'
    require(256 * shape['words'] == cell['MT0'] * cell['MT1'] and shape['grid'] <= 304
            and shape['tickets'] == shape['tiles'] * 4, 'changed scheduled work')
    return shape


def apply(current, reason, *, old=None, premium_us=None):
    require(current['default'] == 'Fp8' and not current['native_fallback'], 'unsupported P1 route')
    before, after = (current['cycles'][arm]['Fp8'] for arm in 'ST')
    require(backend.valid_cost(before) and backend.valid_cost(after)
            and current['predicted_delta'] == 100 * (after / before - 1), 'P1 drift')
    if reason is None:
        require(old is not None and isfinite(old) and 0 < old < before - LAUNCH_CYCLES
                and premium_us is not None and isfinite(premium_us) and premium_us > 0, 'bad join bill')
        source = before - old + CYCLES_PER_US * premium_us
        require(backend.valid_cost(source), 'invalid source bill')
    else:
        require(isinstance(reason, str) and reason and old is None and premium_us is None, 'partial abstention')
        source = before
    deltas = {CONTROL: current['predicted_delta'], EDGE: 100 * (after / source - 1), 'zero': 0.}
    require(reason is None or deltas[EDGE] == deltas[CONTROL], 'P1 fallback changed')
    return dict(cycles={'S': {CONTROL: before, EDGE: source}, 'T': {CONTROL: after, EDGE: after}},
                delta_pct=deltas, abstain=reason, removed_cycles=old, premium_us=premium_us)


def calculate(frame, text, *, power_cap_w, cus):
    require((power_cap_w, cus) == (750, 304) and frame['abi'] == 'abi1' and frame.get('extension', 'x1') == 'x1',
            'not a protected MI300X X1 pair')
    verified('tools/model12/pricing.py', replay.FREEZE)
    verified(p1.CONFIG, replay.FREEZE)
    packets = p1.bind(frame, text)
    rows = unique((row['id'], row) for row in frame['rows'])
    require(rows.keys() == packets.keys(), 'partial packet set')
    service, result = Premium(), {}
    for case, current, bills, controls in p1.calculate(frame, packets, power_cap_w=power_cap_w, cus=cus):
        row, arms = rows[case], packets[case]
        kernel = frame['kernels'][row['uid']]
        require(current['packets_sha256'] == sha(compact(arms)) and row['ga'] == 3 and row['parts'] == 1
                and row['natural'] in join.SPLITS, 'not a serialized GA3 removal')
        shape = schedule(row, kernel, arms)
        if isinstance(shape, str):
            price = apply(current, shape)
        else:
            charge = {arm: work.native_charge(row, kernel['recipe'], arms[arm], current['cycles'][arm]['Fp8'],
                                               bills[arm]['fp8'], controls[arm]) for arm in 'ST'}
            require(charge['T'] == 0, 'unexpected unsplit tree')
            premium = service.lookup(shape['parts'], shape['output_bytes'], shape['tiles'], shape['words'])
            price = apply(current, None, old=charge['S'], premium_us=premium)
            price['proxy'] = {key: shape[key] for key in ('parts', 'output_bytes', 'words', 'tiles', 'tickets', 'grid')}
        identity = {key: current[key] for key in ('uid', 'body', 'problem', 'ga', 'natural', 'parts', 'packets_sha256')}
        result[case] = dict(price, **identity)
    require(list(result) == list(rows), 'missing or reordered endpoint bills')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('plan', 'kernels', 'packets'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--power-cap-w', type=int, required=True)
    parser.add_argument('--cus', type=int, required=True)
    args = parser.parse_args()
    require(Path('/dev/dxg').samefile('/dev/null'), 'mask HIP before price replay')
    policy_raw = POLICY.read_bytes()
    policy = parse(policy_raw)
    require(policy['method'] == EDGE and policy['calibration']['rates'] == CALIBRATION
            and all(sha((ROOT / path).read_bytes()) == expected for path, expected in policy['sources'].items()),
            'not the sealed P1+S source set')
    raw, packets = args.plan.read_bytes(), args.packets.read_bytes()
    frame = parse(raw)
    require(sha(packets) == frame['packets_sha256'], 'changed launch stream')
    panel.attach_kernels(frame, args.kernels.read_bytes())
    if frame['cohort'] == 'SG2':
        admission = policy['holdout']
        require(len(frame['rows']) == admission['n'] == 1000
                and sha(compact([row['id'] for row in frame['rows']])) == admission['ordered_ids']
                and sha(compact(frame['kernels'])) == admission['kernels'], 'changed SG2 order or D27 kernels')
    rows = calculate(frame, packets.decode('ascii'), power_cap_w=args.power_cap_w, cus=args.cus)
    sys.stdout.buffer.write(compact(dict(schema='sign12/prices/1', plan_sha256=sha(raw), packets_sha256=sha(packets),
                                         control=replay.FREEZE, calibration=CALIBRATION, policy_sha256=sha(policy_raw),
                                         deployment=False, rows=rows)))


if __name__ == '__main__':
    main()

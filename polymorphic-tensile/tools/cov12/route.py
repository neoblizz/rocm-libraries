#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.route PLAN KERNELS PACKETS --power-cap-w 750 --cus 304."""

import argparse
from math import isfinite
from pathlib import Path
import sys

from eval10 import panel
from graph_origami.evidence import parse, require, sha
from model12 import pricing
from perfwave9.panel import compact
from tcov11 import mixed


ABIS = {'x4e': 'abi4m', 'x4p': 'abi4p'}


def bind(frame, text):
    extension = frame['extension']
    require(extension in ABIS and mixed.extension(frame) == extension and
            mixed.abi(frame) == frame['abi'] == ABIS[extension], 'different Equality ABI')
    for row in frame['rows']:
        require(row.get('wire', extension) == extension and row['logic_file'].startswith('gfx942/Equality/')
                and row['ga'] == 2 and (row['natural'], row['parts']) in ((1, 2), (2, 1)), 'not a GA2 Equality edit')
        kernel = frame['kernels'][row['uid']]
        require(pricing.default(row, kernel, abi=frame['abi'], power_cap_w=750, cus=304) == 'F0',
                'not a GA2-other price')
    if extension == 'x4e':
        return mixed.bind(frame, text)
    return pricing.bind(frame, text)


def prices(frame, text, *, power_cap_w, cus):
    packets = bind(frame, text)
    result = {}
    for case, item, _, _ in pricing.calculate(frame, packets, power_cap_w=power_cap_w, cus=cus):
        forecast = item['predicted_delta']
        require(item['default'] == 'F0' and forecast == item['delta_pct']['F0'] and isfinite(forecast)
                and item['delta_pct']['zero'] == 0 and case not in result, 'missing or invalid P1 price')
        result[case] = item
    require(result.keys() == packets.keys(), 'incomplete P1 price set')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('plan', 'kernels', 'packets'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--power-cap-w', required=True, type=int)
    parser.add_argument('--cus', required=True, type=int)
    args = parser.parse_args()
    raw, stream = args.plan.read_bytes(), args.packets.read_bytes()
    plan = parse(raw)
    panel.attach_kernels(plan, args.kernels.read_bytes())
    rows = prices(plan, stream.decode('ascii'), power_cap_w=args.power_cap_w, cus=args.cus)
    sys.stdout.buffer.write(compact(dict(schema='model12/prices/1', plan_sha256=sha(raw), packets_sha256=sha(stream),
                                         policy_sha256=sha(pricing.CONFIG.read_bytes()), deployment=False, rows=rows)))

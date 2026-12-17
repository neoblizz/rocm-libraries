#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m splitcost.controls [--write]. Disabled term only."""

import argparse
import os
import subprocess
import sys
from unittest.mock import patch

import graph_core
from graph_origami import backend, extensions, switched
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, verified
from splitcost.inventory import BASE
from splitcost.model import native
from splitcost.protocol import DATA, OUT
from splitx import forecast, protocol, replay


def archived(path):
    return parse(verified(protocol.OUT / path, BASE))


def historical_stock():
    frame = protocol.plan()
    structure = parse(verified(GRAPH, BASE))
    passed = archived('primary/gate.json')['passed']
    return {row['id']: backend.predict(row['edit'], frame['panels'][row['arch']]['kernels'][row['uid']]['recipe'],
                                       row['cell'], base_edit=row['base'], graph=structure)
            for row in frame['rows'] if row['id'] in passed}


def controls(write=False):
    api = backend.binding(extensions.NATIVE)
    original = api.estimate_with_mechanisms
    module = native()
    calls = []

    def disabled(*args):
        baseline = original(*args)
        priced = module.estimate(*args)
        require(encode([priced.cycles, priced.stock_cycles]) == encode([baseline.cycles, baseline.stock_cycles]),
                'disabled rate affected price')
        calls.append(priced.cycles)
        return priced

    env = dict(os.environ, PYTHONPATH=f'{ROOT}/tools:{DATA}/stock/py')
    stock = parse(subprocess.check_output([sys.executable, '-B', '-m', 'splitcost.controls', '--stock'],
                                          cwd=ROOT, env=env))
    frame = protocol.plan()
    structure = parse(verified(GRAPH, BASE))
    constants = {name: entry['value'] for name, entry in graph_core.PRIOR_CONSTANTS.items()}
    constants.update(parse(verified(switched.P3, BASE))['p3_constants'])
    result = dict(schema='splitcost/disabled/1', base=BASE, ext=extensions.NATIVE, enabled=False, checks={})
    with patch.object(api, 'estimate_with_mechanisms', disabled):
        history = replay.replay()
        result['checks']['STRUCT'] = dict(rows=len(history['rows']), calls=len(calls), sha256=sha(encode(history)))
        require(len(calls) > 0, 'STRUCT did not exercise wrapper')
        for name, subdir, count in [('B8', '', 50), ('B11', 'primary/', 54)]:
            calls.clear()
            reference = archived(subdir + 'freeze.json')['forecasts']
            capture = archived(subdir + 'gate.json')['passed']
            rebuilt = {row['id']: forecast.price(frame, row, capture[row['id']], stock[row['id']], structure, constants)
                       for row in frame['rows'] if row['id'] in capture}
            require(encode(rebuilt) == encode(reference) and len(rebuilt) == count and len(calls) == count * 6,
                    'B5 forecast drift ' + name)
            result['checks'][name] = dict(rows=count, calls=len(calls), sha256=sha(encode(rebuilt)))
    publish(OUT / 'disabled.json', encode(result), write)
    print(result['checks'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write', action='store_true')
    group.add_argument('--stock', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.stock:
        sys.stdout.buffer.write(encode(historical_stock()))
    else:
        controls(args.write)

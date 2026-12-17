#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m splitcost.identity [--write]. Disabled equality only."""

import argparse
from collections import Counter
import sys

from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, encode, parse, publish, require, sha, verified
from splitcost.inventory import BASE
from splitcost.model import native
from splitcost.protocol import EXTRA, OUT, PLAN, stage_frame
from splitx.forecast import check_launch


def identity(write=False):
    frame = stage_frame('probe')
    structure = parse(verified(GRAPH, BASE))
    api = backend.binding(extensions.NATIVE)
    wrapper = native()
    controls = {}
    invalid = {}
    counts = Counter()
    for row in frame['rows']:
        recipe = frame['panels'][row['arch']]['kernels'][row['uid']]['recipe']
        before, after, *_ = backend.close(recipe, row['cell'], row['base'], row['edit'], structure,
                                         revision=extensions.NATIVE)
        hashes = []
        for cell, parts in ((before, 1), (after, row['parts'])):
            spec = backend.arguments(recipe, cell)
            inputs = backend.native(spec, revision=extensions.NATIVE)
            launch, flags = extensions.resolved_launch(cell, recipe)
            launch['warm'] = True
            check_launch(frame, row, cell, parts, launch)
            options = extensions.options(api, launch, 'all')
            reference = api.estimate_with_mechanisms(*inputs, options)
            disabled = wrapper.estimate(*inputs, options)

            def snapshot(result):
                if result.cycles == sys.float_info.max:
                    require(result.stock_cycles == sys.float_info.max and result.grid == 0, 'not a stock refusal')
                    diagnostics = {name: getattr(result, name) for name in extensions.OBSERVABLES}
                else:
                    diagnostics = extensions.observations(result, cell, 'all', launch)
                return encode(dict(cycles=result.cycles, stock=result.stock_cycles, diagnostics=diagnostics))

            require(not flags and snapshot(disabled) == snapshot(reference), 'term-off mismatch ' + row['id'])
            if reference.cycles == sys.float_info.max:
                invalid.setdefault(row['id'], []).append(parts)
            hashes.append(sha(snapshot(reference)))
            counts[row['arch'] + '/' + row['role']] += 1
        controls[row['id']] = hashes
    require(len(controls) == 187, 'missing term-off control')
    result = dict(schema='splitcost/identity/1', design=PLAN, supplement=EXTRA, native=extensions.NATIVE,
                  enabled=False, endpoints=counts, endpoint_hashes=controls, stock_refused=invalid,
                  fields=['cycles', 'stock', 'diagnostics'])
    publish(OUT / 'identity.json', encode(result), write)
    print(counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    identity(parser.parse_args().write)

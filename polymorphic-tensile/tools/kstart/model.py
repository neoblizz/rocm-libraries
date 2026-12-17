#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m kstart.model (probe only)."""

from collections import Counter
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from math import ceil, isclose
from pathlib import Path
import struct
import subprocess
import sysconfig
from tempfile import TemporaryDirectory

import nanobind

from demand.forecast import capture_launch
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, require, sha, verified
from kstart.registry import BASE, select


@lru_cache(maxsize=1)
def native():
    api = backend.binding(BASE)
    build = Path(api._pyorigami.__file__).resolve().parents[2]
    includes = [nanobind.include_dir(), sysconfig.get_path('include'), '/opt/rocm/include',
                build / 'install/include', ROOT / 'tools/graph_origami']
    with TemporaryDirectory() as folder:
        path = Path(folder) / '_kstart.so'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-std=c++17', '-shared', '-fPIC', '-fvisibility=hidden',
                        '-DORIGAMI_STATIC', '-DORIGAMI_ENABLE_OLC=0', '-DORIGAMI_ENABLE_NN=0',
                        '-D__HIP_PLATFORM_AMD__=1', '-DPy_LIMITED_API=0x030C0000', '-O3', '-DNDEBUG',
                        *['-I' + str(header) for header in includes], Path(__file__).with_name('native.cpp'),
                        build / 'py/libnanobind-static-abi3.a', build / 'install/lib/liborigami.a',
                        '-L/opt/rocm/lib', '-lamdhip64', '-o', path], check=True)
        spec = spec_from_file_location('_kstart', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


def spread(cell):
    count = backend.resolved_stagger(cell)
    axis = cell['mapping']
    require(axis in (0, 1) and not count & (count - 1), 'unresolved driver')
    extent = ceil(cell['MN'[axis]] / cell['MT' + str(axis)])
    histogram = Counter((driver & max(count - 1, 0)) << cell['shift'] for driver in range(extent))
    full = cell['K'] - cell['K'] % cell['DU']
    require(all(start * cell['DU'] < full for start in histogram), 'start outside full loop')
    lost = (1 - sum(freq ** 2 for freq in histogram.values()) / extent ** 2) * (full / cell['K'])
    return dict(starts=sorted(histogram.items()), spread=lost, full_k=full, count=count)


def endpoint(row, recipe, packet, cell, rate):
    api = backend.binding(BASE)
    decoded, physical, launch = capture_launch(packet, row['launch'], recipe, cell)
    arguments = backend.arguments(physical, cell)
    inputs = backend.native(arguments, revision=BASE)
    stock = api.compute_total_latency(*inputs)
    require(stock == api.estimate_with_mechanisms(*inputs, api.mechanisms_t()).cycles, 'stock drift')
    trace = spread(cell)
    result = dict(packet=decoded, launch=launch, arguments_sha256=sha(encode(arguments)),
                  packet_sha256=sha(bytes.fromhex(packet)), rate=rate, **trace)
    if not backend.valid_cost(stock):
        return dict(result, refusal='stock_rejected')
    options = extensions.options(api, launch, 'all')
    ext = api.estimate_with_mechanisms(*inputs, options)
    disabled = native().estimate(*inputs, options)
    active = native().estimate(*inputs, options, 0. if rate is None else rate)
    require(backend.valid_cost(ext.cycles) and ext.cycles == disabled.estimate.cycles
            and stock == ext.stock_cycles == disabled.estimate.stock_cycles == active.estimate.stock_cycles
            and isclose(active.spread, trace['spread'], rel_tol=1e-14, abs_tol=1e-15)
            and (rate is not None or active.estimate.cycles == ext.cycles), 'inconsistent native term')
    prices = dict(stock=stock, ext=ext.cycles, kstart=active.estimate.cycles)
    return dict(result, refusal=None, cycles=prices, observables=extensions.observations(ext, cell, 'all', launch),
                stock_launch=backend.launch(cell, physical, api.context_t(*inputs)))


def price(row, kernel, packets, rates=None):
    recipe = kernel['recipe']
    require((row['index'], row['uid'], row['symbol'], row['body']) ==
            (recipe['index'], recipe['uid'], recipe['symbol_sha256'], kernel['abi']['text_sha256']), 'kernel drift')
    before, after, *_ = backend.close(recipe, row['cell'], row['base'], row['edit'],
                                      parse(verified(GRAPH, BASE)), revision=BASE)
    axes = [0, 1] if rates is None else [before['mapping']]
    require(len(packets) == 2 + len(axes) * 2, 'wrong packet count')
    require(struct.unpack_from('<I', bytes.fromhex(packets[0]), 4)[0] == row['launch'][8], 'not OFF')
    results = {}
    for turn, axis in enumerate(axes):
        name = 'MN'[axis]
        rate = rates[name] if rates is not None else None
        cells = (dict(before, mapping=axis), after, dict(before, mapping=axis, SU=1))
        batch = packets[2 + turn * 2], packets[1], packets[3 + turn * 2]
        if axis == before['mapping']:
            require(batch[0] == packets[0], 'substitution or retune')
        pair = {key: endpoint(row, recipe, packet, cell, rate) for key, packet, cell in
                zip(('spread', 'on', 'control'), batch, cells, strict=True)}
        require(pair['spread']['spread'] > 0 and pair['on']['spread'] == pair['control']['spread'] == 0,
                'no effective change or non-null control')
        refusal = next((item['refusal'] for item in pair.values() if item['refusal']), None)
        record = dict(endpoints=pair, refusal=refusal)
        if not refusal:
            start, end = pair['spread']['cycles'], pair['on']['cycles']
            require(pair['control']['cycles'] == end, 'nonzero one-start price')
            delta = {method: end[method] - value for method, value in start.items()}
            record.update(delta_cycles=delta, delta_pct=dict({method: 100 * value / start[method]
                                                             for method, value in delta.items()}, zero=0.))
        results[name] = record
    return results


if __name__ == '__main__':
    from kstart.frame import packets_for
    rows, kernels, *_ = select('probe')
    for row in rows:
        prices = price(row, kernels[row['uid']], packets_for(row['launch'], True))
        print(row['id'], {axis: arm.get('delta_pct', arm['refusal']) for axis, arm in prices.items()})

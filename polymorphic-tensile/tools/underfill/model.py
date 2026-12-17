#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m underfill.model [--write]. CPU only."""

import argparse
from collections import Counter
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
import math
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

import nanobind

from graph_origami import backend, extensions
from graph_origami.evidence import BASE as STOCK, GRAPH, ROOT, encode, parse, publish, require, sha, verified
from splitcost.model import build
from splitcost.protocol import RATES
from splitx.forecast import check_launch
from underfill.design import DESIGN, PLAN, plan
from underfill.inventory import ARCHES, BASE, DATA, OUT


FIELDS = ('active', 'resident', 'rounds', 'peak_l2', 'peak_dram', 'dram_fraction', 'l2', 'mall', 'dram',
          'compute', 'mainloop', 'tile')


@lru_cache(maxsize=1)
def native():
    root = build()
    source = root / 'shared/origami/src/origami'
    for name in ('gemm_extensions.cpp', 'gemm_traffic.hpp'):
        require((source / name).read_bytes() == subprocess.check_output(
            ['git', 'show', f'{extensions.NATIVE}:shared/origami/src/origami/{name}'], cwd=ROOT), 'source drift')
    verified('tools/splitcost/service.hpp', BASE)
    includes = [nanobind.include_dir(), sysconfig.get_path('include'), '/opt/rocm/include',
                root / 'install/include', source, ROOT / 'tools/splitcost']
    with TemporaryDirectory() as folder:
        path = Path(folder) / '_roof.so'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-std=c++17', '-shared', '-fPIC', '-fvisibility=hidden',
                        '-DORIGAMI_STATIC', '-DORIGAMI_ENABLE_OLC=0', '-DORIGAMI_ENABLE_NN=0',
                        '-D__HIP_PLATFORM_AMD__=1', '-DPy_LIMITED_API=0x030C0000', '-O3', '-DNDEBUG',
                        *['-I' + str(header) for header in includes], Path(__file__).with_name('roof.cpp'),
                        root / 'py/libnanobind-static-abi3.a', root / 'install/lib/liborigami.a',
                        '-L/opt/rocm/lib', '-lamdhip64', '-o', path], check=True)
        spec = spec_from_file_location('_roof', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


@lru_cache(maxsize=1)
def constants():
    raw = verified('graph/splitcost/constants.json', BASE)
    require(sha(raw) == RATES, 'C11 rates drift')
    return parse(raw)['arches']


def cost(row, parts, ext, post):
    if parts == 1:
        require(post == 0, 'unsplit post')
        return ext
    rate = constants()[row['arch']]['rates']
    elements = row['cell']['M'] * row['cell']['N']
    require(rate['arch'] == row['arch'] and parts == row['parts'] and row['workspace'] == 4 * parts * elements
            and 0 < post < ext, 'wrong C11 transfer')
    return (ext - post + rate['F'] + rate['R'] * ((4 * parts + 2) * elements)
            + rate['W'] * ((4 * parts - 2) * elements))


def stock_prices():
    frame = plan()
    graph = parse(verified(GRAPH, BASE))
    controls = {}
    for row in frame['rows']:
        kernel = frame['panels'][row['arch']]['kernels'][row['uid']]['recipe']
        left, right, *_ = backend.close(kernel, row['cell'], row['base'], row['edit'] or [], graph)
        cells = [left] if row['role'] == 'probe' else [left, right]
        controls[row['id']] = [backend.endpoint(kernel, cell) for cell in cells]
    return controls


def stock_control():
    env = os.environ | {'PYTHONPATH': f'tools:{DATA}/stock/py'}
    return parse(subprocess.check_output([sys.executable, '-B', '-m', 'underfill.model', '--stock'], cwd=ROOT, env=env))


def endpoint(frame, row, kernel, cell, activity):
    api = backend.binding(extensions.NATIVE)
    options, flags = extensions.resolved_launch(cell, kernel)
    options['warm'] = True
    parts = cell['GSU']
    check_launch(frame, row, cell, parts, options)
    require(not flags and not backend.resolved_stagger(cell), 'unresolved launch')
    spec = backend.arguments(kernel, cell)
    args = backend.native(spec, revision=extensions.NATIVE)
    parameters = extensions.options(api, options, 'all')
    stock = api.compute_total_latency(*args)
    original = api.estimate_with_mechanisms(*args, parameters)
    wrapper = native()
    reference = wrapper.estimate(*args, parameters)
    disabled = api.estimate_with_mechanisms(*args, api.mechanisms_t())
    require(original.stock_cycles == reference.stock_cycles == disabled.stock_cycles == disabled.cycles == stock
            and original.cycles == reference.cycles,
            'native cost mismatch')
    record = dict(input_sha256=sha(encode(spec)), parts=parts, activity=activity, launch=options)
    if stock == sys.float_info.max:
        require(original.cycles == stock and not original.grid, 'inconsistent refusal')
        return record | dict(refusal='DBL_MAX'), None
    require(backend.valid_cost(stock) and backend.valid_cost(original.cycles), 'invalid cost')
    roof = wrapper.Roof(*args, parameters)
    post = wrapper.post(*args, parameters)
    terms = dict(zip(FIELDS, roof.terms(), strict=True))
    require(terms['active'] == activity['active'] and terms['resident'] == min(activity['grid'], activity['slots'])
            and terms['rounds'] == activity['steps'] and original.grid == activity['grid'], 'activity mismatch')
    uncapped = cost(row, parts, original.cycles, post)
    details = extensions.observations(original, cell, 'all', options)
    require(details['partial_reads'] == details['partial_writes'] == (activity['grid'] if parts > 1 else 0)
            and math.isclose(details['partial_bytes'], 2 * row['workspace'] if parts > 1 else 0, rel_tol=1.e-12),
            'not dense partials')
    share = terms['peak_l2'] / activity['cus']

    def snapshot(result, cycles):
        return encode(dict(stock=result.stock_cycles, ext=result.cycles, post=post, cost=cycles,
                           diagnostics=extensions.observations(result, cell, 'all', options)))
    control = snapshot(original, uncapped)
    require(control == snapshot(reference, roof.price(cost(row, parts, reference.cycles, post), None))
            == snapshot(reference, roof.price(uncapped, share)), 'disabled term drift')
    levels = ('l2', 'mall', 'dram')
    binding = max(levels, key=terms.get)
    slack = {key: terms[binding] - terms[key] for key in levels}
    details = record | dict(terms=terms, binding=binding, slack=slack, share=share, identity_sha256=sha(control),
                            stock_flags=backend.launch(cell, kernel, api.context_t(*args))['flags'],
                            cycles={'stock': stock, 'ext': original.cycles, 'ext+cost': uncapped}, native_post=post)
    return details, roof


def endpoints(frame, row, graph):
    kernel = frame['panels'][row['arch']]['kernels'][row['uid']]['recipe']
    left, right, *_ = backend.close(kernel, row['cell'], row['base'], row['edit'] or [], graph,
                                    revision=extensions.NATIVE)
    cells = [left] if row['role'] == 'probe' else [left, right]
    return [endpoint(frame, row, kernel, cell, activity)
            for cell, activity in zip(cells, row['activity'], strict=True)]


def diagnostic():
    frame = plan()
    controls = stock_control()
    raw = verified(GRAPH, BASE)
    graph = parse(raw)
    report, support = {}, {}
    for arch in ARCHES:
        counts, bodies = Counter(), set()
        for row in frame['rows']:
            if row['arch'] != arch:
                continue
            probe = row['role'] == 'probe'
            values = []
            for (item, roof), stock in zip(endpoints(frame, row, graph), controls.pop(row['id']), strict=True):
                require(stock['input_sha256'] == item['input_sha256'] and stock['effective_su'] == 0
                        and stock['gsu'] == item['parts'] and stock['cycles'] == item.get('cycles', {}).get('stock')
                        and stock.get('refusal') == item.get('refusal'), 'isolated stock mismatch')
                if roof is None:
                    counts[row['role'] + '/refused'] += 1
                else:
                    counts[row['role'] + '/' + item['binding']] += 1
                    if probe:
                        base = item['cycles']['ext+cost']
                        lower = roof.price(base, item['terms']['peak_l2'])
                        require(backend.valid_cost(lower) and lower <= base * (1 + 1.e-12), 'not monotone')
                        item['peak_bound_cycles'] = lower
                        item['sensitive'] = not math.isclose(base, lower, rel_tol=1.e-10)
                        if item['sensitive']:
                            require(not row['reference'], 'sensitive reference')
                            counts['sensitive'] += 1
                            bodies.add(row['body'])
                    else:
                        del item['cycles'], item['native_post']
                values.append(item)
            report[row['id']] = values
        counts['sensitive_bodies'] = len(bodies)
        support[arch] = dict(counts)
        print(arch, counts, flush=True)
    require(not controls, 'extra stock rows')
    return dict(schema='underfill/roofs/1', design=DESIGN, plan_sha256=PLAN, graph_sha256=sha(raw),
                rates_sha256=RATES, stock=STOCK, extension=extensions.NATIVE, support=support, rows=report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--stock', action='store_true')
    options = parser.parse_args()
    if options.stock:
        sys.stdout.buffer.write(encode(stock_prices()))
    else:
        publish(OUT / 'roofs.json', encode(diagnostic()), options.write)

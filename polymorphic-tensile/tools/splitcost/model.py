"""Usage: imported by splitcost.forecast or splitcost.controls in an isolated extension build."""

from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
import math
from pathlib import Path
import subprocess
import sysconfig
from tempfile import TemporaryDirectory

import nanobind

from graph_origami import backend, extensions
from graph_origami.evidence import encode, require, sha
from splitcost.trace import hashes
from splitx.forecast import check_launch


def build():
    return Path(backend.binding(extensions.NATIVE)._pyorigami.__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def native():
    root = build()
    includes = [nanobind.include_dir(), sysconfig.get_path('include'), '/opt/rocm/include', root / 'install/include']
    with TemporaryDirectory() as folder:
        path = Path(folder) / '_splitcost.so'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-std=c++17', '-shared', '-fPIC', '-fvisibility=hidden',
                        '-DORIGAMI_STATIC', '-DORIGAMI_ENABLE_OLC=0', '-DORIGAMI_ENABLE_NN=0',
                        '-D__HIP_PLATFORM_AMD__=1', '-DPy_LIMITED_API=0x030C0000', '-O3', '-DNDEBUG',
                        *['-I' + str(header) for header in includes], Path(__file__).with_name('native.cpp'),
                        root / 'py/libnanobind-static-abi3.a', root / 'install/lib/liborigami.a',
                        '-L/opt/rocm/lib', '-lamdhip64', '-o', path], check=True)
        spec = spec_from_file_location('_splitcost', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


def features(row):
    elements = row['cell']['M'] * row['cell']['N']
    payload = 4 * row['parts'] * elements
    require(payload == row['workspace'] and row['parts'] in (2, 4), 'expected D2 payload')
    return dict(dense_bytes=payload, post_bytes=payload + 2 * elements, excess_bytes=payload - 2 * elements,
                extra_rounds=math.ceil(row['parts'] * row['tiles'] / row['slots']) - math.ceil(row['tiles'] / row['slots']))


def cycles_per_us(arch):
    return backend.HARDWARE[arch]['compute_clock_khz'] / 1000


def endpoint(frame, row, recipe, cell, parts, stock, rates=None):
    api = backend.binding(extensions.NATIVE)
    spec = backend.arguments(recipe, cell)
    inputs = backend.native(spec, revision=extensions.NATIVE)
    launch, flags = extensions.resolved_launch(cell, recipe)
    launch['warm'] = True
    check_launch(frame, row, cell, parts, launch)
    disabled = api.estimate_with_mechanisms(*inputs, api.mechanisms_t())
    require(not flags and sha(encode(spec)) == stock['input_sha256'] and stock['effective_su'] == 0
            and disabled.cycles == disabled.stock_cycles == api.compute_total_latency(*inputs) == stock['cycles']
            and backend.valid_cost(disabled.cycles), 'stock endpoint drift')
    options = extensions.options(api, launch, 'all')
    ext = api.estimate_with_mechanisms(*inputs, options)
    check = native().estimate(*inputs, options)
    post = native().native_post(*inputs, options)
    details = extensions.observations(ext, cell, 'all', launch)
    split = parts != 1
    require(check.stock_cycles == ext.stock_cycles == stock['cycles'] and ext.cycles == check.cycles
            and backend.valid_cost(ext.cycles - post) and (post > 0 if split else post == 0)
            and details['partial_reads'] == details['partial_writes'] == (row['tiles'] * parts if split else 0)
            and math.isclose(details['partial_bytes'], 2 * row['workspace'] if split else 0, rel_tol=1.e-12),
            'invalid native decomposition')
    prices = dict(stock=stock['cycles'], ext=ext.cycles)
    if rates is not None:
        require(rates['arch'] == row['arch'], 'cross-architecture rates')
        service = native().split_service_t(getattr(api.architecture_t, rates['arch']),
                                           rates['F'], rates['R'], rates['W'])
        cost = native().estimate(*inputs, options, service)
        terms = features(row)
        replacement = rates['F'] + rates['R'] * terms['post_bytes'] + rates['W'] * terms['excess_bytes']
        require(cost.stock_cycles == stock['cycles'] and backend.valid_cost(cost.cycles)
                and (math.isclose(cost.cycles, ext.cycles - post + replacement, rel_tol=1.e-14) if split
                     else cost.cycles == ext.cycles), 'wrong native_post replacement')
        prices['ext+cost'] = cost.cycles
        if rates['round'] is not None:
            comparator = rates['F'] + rates['R'] * terms['post_bytes'] + rates['round'] * terms['extra_rounds']
            prices['ext+round'] = ext.cycles - post + comparator if split else ext.cycles
    return dict(input_sha256=stock['input_sha256'], cycles=prices, native_post=post, stock_launch=stock['launch'],
                launch=launch, diagnostics=details)


def price(frame, row, capture, control, graph, rates=None):
    recipe = frame['panels'][row['arch']]['kernels'][row['uid']]['recipe']
    expected = hashes(frame, row)
    require(all(capture[key] == row[key] for key in ('id', 'uid', 'index', 'body', 'symbol', 'source', 'problem',
                                                    'padded', 'lane')) and capture['packets'] == expected
            and control['uid'] == recipe['uid'] == row['uid'] and not control['refusal'], 'unbound endpoint')
    left, right, *_ = backend.close(recipe, row['cell'], row['base'], row['edit'], graph, revision=extensions.NATIVE)
    before = endpoint(frame, row, recipe, left, 1, control['before'], rates)
    after = endpoint(frame, row, recipe, right, row['parts'], control['after'], rates)
    delta = {key: value - before['cycles'][key] for key, value in after['cycles'].items()}
    changes = {key: 100 * value / before['cycles'][key] for key, value in delta.items()} | dict(zero=0.)
    require(changes['stock'] == control['delta_pct'] and 'dp_gsu_unmodeled' in after['stock_launch']['flags']
            and all(math.isfinite(value) and value > -100 for value in changes.values()), 'unpaired price')
    result = dict(uid=row['uid'], index=row['index'], symbol=row['symbol'], body=row['body'], packets=expected,
                  capture_sha256=sha(encode(capture)), closure=control['closure'], changed=control['changed'],
                  features=features(row), before=before, after=after, delta_cycles=delta, delta_pct=changes)
    if row['role'] == 'probe':
        require(rates is None, 'probe cannot see fitted constants')
        components = dict(D=before['cycles']['ext'], M=after['cycles']['ext'] - after['native_post'],
                          C=after['cycles']['ext'])
        result.update(component_cycles=components, predicted_us={name: value / cycles_per_us(row['arch'])
                                                                for name, value in components.items()})
    return result

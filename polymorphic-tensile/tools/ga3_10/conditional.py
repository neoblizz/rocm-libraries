#!/usr/bin/env python3
"""Usage: bash tools/ga3_10/blind.sh forecast --rehearse (conditional bill vs exposed C)."""

from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

from busyrate9 import predict, reduction
from graph_origami import backend, extensions
from graph_origami.evidence import ROOT, encode, require, sha
from perfwave9 import forecast
from perfwave9.panel import compact


CASE = 'pw10-8098acbaa57f1c63'
REFUSAL = {'S': 'DBL_MAX', 'T': 'DBL_MAX'}


@lru_cache(maxsize=1)
def native():
    import nanobind

    root = Path(backend.binding(predict.NATIVE)._pyorigami.__file__).resolve().parents[2]
    include = root / 'shared/origami/src/origami'
    implementation = include / 'gemm_extensions.cpp'
    raw = subprocess.check_output(['git', 'show', predict.NATIVE + ':shared/origami/src/origami/gemm_extensions.cpp'],
                                  cwd=ROOT)
    require(implementation.read_bytes() == raw and raw.count(b'compute_total_latency') == 1,
            'expected one stock call in the pinned estimator')
    source = Path(__file__).with_suffix('.cpp')
    headers = [nanobind.include_dir(), sysconfig.get_path('include'), '/opt/rocm/include', root / 'install/include', include]
    libraries = [root / 'py/libnanobind-static-abi3.a', root / 'install/lib/liborigami.a']
    with TemporaryDirectory() as scratch:
        path = Path(scratch) / '_dispatched.so'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-std=c++17', '-shared', '-fPIC', '-fvisibility=hidden',
                        '-DORIGAMI_STATIC', '-DORIGAMI_ENABLE_OLC=0', '-DORIGAMI_ENABLE_NN=0',
                        '-D__HIP_PLATFORM_AMD__=1', '-DPy_LIMITED_API=0x030C0000', '-O3', '-DNDEBUG',
                        *['-I' + str(directory) for directory in headers], source, *libraries,
                        '-L/opt/rocm/lib', '-lamdhip64', '-o', path], check=True)
        spec = spec_from_file_location('_dispatched', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module, {item.name: sha(item.read_bytes()) for item in [source, implementation, *libraries, path]}


def eligible(row, recipe):
    size = recipe['size']
    return (row['id'] == CASE and row['ga'] == 2 and row['uid'] == recipe['uid'] == '0uR2wBFTRsfC'
            and row['problem'] == 'gfx942|64|128|256|304' and row['cell']['dtype'] == 'f32'
            and (row['tiles'], row['natural'], row['parts'], size['CUOccupancy']) == (304, 1, 2, 2)
            and (backend.cache_hint(size, 'A'), backend.cache_hint(size, 'B')) == (0, 4))


def refusal(row, recipe, item, graph, stock):
    require(eligible(row, recipe) and stock.get('refusal') == 'DBL_MAX' and stock['cycles'] is None,
            'unregistered stock refusal')
    cell, trace = forecast.graph_input(row, recipe, item, graph, extensions.NATIVE)
    arguments = backend.arguments(recipe, cell)
    launch, flags = extensions.resolved_launch(cell, recipe)
    launch['warm'] = True
    api = backend.binding(extensions.NATIVE)
    inputs = backend.native(arguments, revision=extensions.NATIVE)
    active = api.estimate_with_mechanisms(*inputs, extensions.options(api, launch, 'all'))
    require(sha(encode(arguments)) == stock['input_sha256'] and launch['stagger']['staggerU'] == item['effective']
            and active.stock_cycles == active.cycles == api.compute_total_latency(*inputs) == sys.float_info.max,
            'not the same native refusal')
    context = backend.launch(cell, recipe, api.context_t(*inputs))
    return dict(spec=stock['input_sha256'], launch=launch, flags=[*flags, 'conditional_after_rank'],
                stock_flags=[*context['flags'], 'DBL_MAX'], refusal='DBL_MAX',
                diagnostic=sha(compact([trace, stock, launch, context])))


def rehearse(row, recipe, item, graph):
    """Turn a C F32 descriptor into a synthetic GA2 batch, not a forecast."""
    api = backend.binding(predict.NATIVE)
    module, _ = native()
    cell, _ = forecast.graph_input(row, recipe, item, graph, predict.NATIVE)
    require(row['ga'] == 3 and cell['dtype'] == 'f32', 'need exposed F32 input')
    cell.update(M=128, N=128, K=4096, batch=3, GA=2)
    launch, _ = extensions.resolved_launch(cell, recipe)
    launch['warm'] = True
    arguments = backend.arguments(recipe, cell)
    for hint in (0, 4):
        arguments['config']['cache_hints_b'] = hint
        inputs = backend.native(arguments, revision=predict.NATIVE)
        options = extensions.options(api, launch, 'all')
        for with_clock in (False, True):
            if with_clock:
                options.compute_clocks_ghz = reduction.profiles()[0]
            ordinary = api.estimate_with_mechanisms(*inputs, options)
            test = module.estimate(*inputs, options)
            require(backend.valid_cost(test.stock_cycles) and backend.valid_cost(test.cycles)
                    and test.grid == launch['grid'], 'invalid test bill')
            if hint:
                require(ordinary.stock_cycles == ordinary.cycles == sys.float_info.max, 'expected rank refusal')
            else:
                require((test.stock_cycles, test.cycles) == (ordinary.stock_cycles, ordinary.cycles),
                        'conditional bill disagrees with native control')


def costs(row, recipe, item, graph, control):
    cell, _ = forecast.graph_input(row, recipe, item, graph, predict.NATIVE)
    arguments = backend.arguments(recipe, cell)
    require(eligible(row, recipe) and control['refusal'] == 'DBL_MAX' and sha(encode(arguments)) == control['spec'],
            'wrong conditional launch')
    api = backend.binding(predict.NATIVE)
    inputs = backend.native(arguments, revision=predict.NATIVE)
    options = extensions.options(api, control['launch'], 'all')
    ordinary = api.estimate_with_mechanisms(*inputs, options)
    module, hashes = native()
    extended = module.estimate(*inputs, options)
    options.compute_clocks_ghz = reduction.profiles()[0]
    rate = module.estimate(*inputs, options)
    require(extended.stock_cycles == rate.stock_cycles and extended.l2_miss_bytes == rate.l2_miss_bytes
            and extended.grid == rate.grid == item['launches'][0]['groups'] and rate.compute_clock_ghz > 0
            and all(backend.valid_cost(value) for value in (rate.stock_cycles, extended.cycles, rate.cycles)),
            'invalid dispatched bill')
    require(ordinary.stock_cycles == ordinary.cycles == sys.float_info.max, 'not a ranking refusal')
    term = dict(original=rate.cycles, total=rate.cycles, clock=rate.compute_clock_ghz)
    return [rate.stock_cycles, extended.cycles, *([rate.cycles] * 3)], dict(
        f1=term, f2=term, pressure=None, stock_refusal='DBL_MAX', conditional=hashes, misses=rate.l2_miss_bytes)

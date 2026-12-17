#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:RATE/py python3 -B -m busyrate9.reduction (verify and build CPU diagnostic)."""

from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import sysconfig
from tempfile import TemporaryDirectory

from busyrate9 import meter, neighbors, post, predict, traffic
from graph_origami import backend, extensions
from graph_origami.evidence import ROOT, encode, parse, require, sha


FIELDS = ('total', 'original', 'old', 'new', 'store_floor', 'epilogue', 'sync', 'reads', 'adds', 'final_store')
TABLES = {meter.OUT / 'clocks.json': predict.CLOCK_SHA,
          traffic.TRAFFIC: '8a96059568b2e2498a275b811543dea0b05dd7e0756caaa1b17421ea88a1c30f',
          neighbors.ARRAY: '12d9a6d43bbb9f9a3611d6771400dd7ea9c1ccb78ce5a23648e442a59144e526',
          post.PROFILE: '16aa5657d418b54a0e336bd13363e6ad5678142e5b00aa2e4a8501e578bd610d'}


@lru_cache(maxsize=1)
def native():
    import nanobind
    root = Path(backend.binding(predict.NATIVE)._pyorigami.__file__).resolve().parents[2]
    include = root / 'shared/origami/src/origami'
    source = Path(__file__).with_suffix('.cpp')
    header = subprocess.check_output(['git', 'show', predict.NATIVE + ':shared/origami/src/origami/gemm_traffic.hpp'],
                                     cwd=ROOT)
    require(header == (include / 'gemm_traffic.hpp').read_bytes(), 'unpinned traffic interface')
    headers = [nanobind.include_dir(), sysconfig.get_path('include'), '/opt/rocm/include', root / 'install/include', include]
    libraries = [root / 'py/libnanobind-static-abi3.a', root / 'install/lib/liborigami.a']
    with TemporaryDirectory() as scratch:
        path = Path(scratch) / '_busyrate9.so'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-std=c++17', '-shared', '-fPIC', '-fvisibility=hidden',
                        '-DORIGAMI_STATIC', '-DORIGAMI_ENABLE_OLC=0', '-DORIGAMI_ENABLE_NN=0',
                        '-D__HIP_PLATFORM_AMD__=1', '-DPy_LIMITED_API=0x030C0000', '-O3', '-DNDEBUG',
                        *['-I' + str(directory) for directory in headers], source, *libraries,
                        '-L/opt/rocm/lib', '-lamdhip64', '-o', path], check=True)
        spec = spec_from_file_location('_busyrate9', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module, {item.name: sha(item.read_bytes()) for item in [source, include / 'gemm_traffic.hpp', *libraries, path]}


@lru_cache(maxsize=1)
def profiles():
    require(all(sha(path.read_bytes()) == digest for path, digest in TABLES.items()), 'unregistered profile')
    base, stream, array, helper = [parse(path.read_bytes()) for path in TABLES]
    require(array['profiles'][0]['ghz'] == base['compute_clocks_ghz'], 'different pressure anchor')
    return base['compute_clocks_ghz'], stream['stream_us'], array['profiles'], helper['slots']


def pressure(row, misses):
    cell = row['cell']
    if cell['dtype'] not in ('f16', 'bf16'):
        return None
    depth = ((cell['K'] + cell['DU'] - 1) // cell['DU']) * cell['DU']
    flops = 2 * row['tiles'] * cell['MT0'] * cell['MT1'] * depth
    return 512 * misses / flops


def inputs(row, item):
    _, stream, _, helpers = profiles()
    count = row['cell']['M'] * row['cell']['N']
    parts = item['gsu']
    require(1 < parts <= 8 and row['ga'] in (2, 3) and len(item['launches']) == (2 if row['ga'] == 2 else 1),
            'wrong split launch')
    if row['ga'] == 3:
        return 0., 0.
    helper = item['launches'][1]
    size = 4 * parts * count
    require(helper['width'] == 256 and helper['groups'] == (count + 1023) // 1024 and helper['raw'][25] == parts,
            'different helper launch')
    write = max(0., traffic.interpolate(stream, 'write', size) - traffic.interpolate(stream, 'control', size))
    return post.estimate(helpers, row['out'], parts, count, helper['symbol']), write


def price(row, cell, recipe, item, control, base, mbsk):
    api = backend.binding(predict.NATIVE)
    spec = backend.arguments(recipe, cell)
    launch = control['launch']
    main = item['launches'][0]
    require(sha(encode(spec)) == control['spec'] and main['groups'] == launch['grid']
            and launch['mapping']['wgm'] == main['raw'][2] & 65535 and launch['warm']
            and launch['parts'] == main['raw'][1] & 0x3fff == item['gsu'], 'launch mismatch')
    arguments = backend.native(spec, revision=predict.NATIVE)
    options = extensions.options(api, launch, 'all')
    prior = api.estimate_with_mechanisms(*arguments, options)
    require([prior.stock_cycles, prior.cycles] == base and prior.grid == main['groups'], '371a comparator mismatch')
    clocks, _, table, _ = profiles()
    options.compute_clocks_ghz = clocks
    rate = api.estimate_with_mechanisms(*arguments, options)
    load = pressure(row, rate.l2_miss_bytes)
    mixed = clocks if load is None else neighbors.rates(table, load)
    bills = []
    for selected in (clocks, mixed):
        options.compute_clocks_ghz = selected
        active = api.estimate_with_mechanisms(*arguments, options)
        require(active.grid == prior.grid and active.l2_miss_bytes == prior.l2_miss_bytes
                and active.partial_bytes == prior.partial_bytes and backend.valid_cost(active.cycles), 'non-rate change')
        if item['gsu'] == 1:
            bill = dict(total=active.cycles, original=active.cycles)
        else:
            values = native()[0].service(*arguments, options, main['width'], mbsk, *inputs(row, item))
            bill = dict(zip(FIELDS, values, strict=True))
            require(active.cycles == bill['original'] and backend.valid_cost(bill['total']), 'mispriced reduction')
        bills.append(dict(bill, clock=active.compute_clock_ghz))
    require(bills[0]['original'] == rate.cycles, 'different B price')
    return [*base, rate.cycles, bills[0]['total'], bills[1]['total']], dict(pressure=load, f1=bills[0], f2=bills[1])


if __name__ == '__main__':
    print(native()[1])

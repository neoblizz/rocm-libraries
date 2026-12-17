#!/usr/bin/env python3
"""Usage: PYTHONPATH=polymorphic-tensile/tools:$BUILD/py python3 -B tools/demand/roofs.py [--write]. CPU only."""

from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from math import isfinite
from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

import nanobind

from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, parse, publish, verified
from guard import HERE, check, encode, read, sha
from probe import OUT, pinned


FREEZE = '9ceb4d149623dfa6dbadf05515bdb44d078d9269'


def reader(api):
    build = Path(api._pyorigami.__file__).resolve().parents[2]
    includes = [nanobind.include_dir(), sysconfig.get_path('include'), '/opt/rocm/include',
                build / 'install/include', build / 'shared/origami/src/origami']
    with TemporaryDirectory() as folder:
        path = Path(folder) / '_demand_roofs.so'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-std=c++17', '-shared', '-fPIC', '-fvisibility=hidden',
                        '-DORIGAMI_STATIC', '-DORIGAMI_ENABLE_OLC=0', '-DORIGAMI_ENABLE_NN=0',
                        '-D__HIP_PLATFORM_AMD__=1', '-DPy_LIMITED_API=0x030C0000', '-O3', '-DNDEBUG',
                        *['-I' + str(header) for header in includes], HERE / 'roofs.cpp',
                        build / 'py/libnanobind-static-abi3.a', build / 'install/lib/liborigami.a',
                        '-L/opt/rocm/lib', '-lamdhip64', '-o', path], check=True)
        spec = spec_from_file_location('_demand_roofs', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


def explain():
    forecast = read(OUT / 'forecast.json')
    panel = read(OUT / 'panel.json')
    digest = sha(pinned(OUT / 'forecast.json', FREEZE))
    check(forecast['panel_sha256'] == sha(pinned(OUT / 'panel.json', FREEZE)), 'panel mismatch')
    native = forecast['model']
    api = backend.binding(native)
    trace = reader(api)
    graph = parse(verified(GRAPH, FREEZE))
    rows, counts = [], Counter()
    for case, price in zip(panel['rows'], forecast['rows'], strict=True):
        check(case['id'] == price['id'] and case['uid'] == price['uid'], 'wrong UID')
        row = dict(id=case['id'], uid=case['uid'], refusal=price['refusal'])
        rows.append(row)
        if price['refusal']:
            continue
        kernel = panel['kernels'][case['uid']]['recipe']
        cells = backend.close(kernel, case['cell'], case['base'], case['edit'], graph, revision=native)
        for arm, cell in zip(('off', 'on'), cells[:2], strict=True):
            endpoint = price[arm]
            inputs = backend.arguments(kernel, cell)
            check(sha(encode(inputs)) == endpoint['input_sha256'], 'changed inputs')
            args = backend.native(inputs, revision=native)
            launch = endpoint['launch']
            result = api.estimate_with_mechanisms(*args, extensions.options(api, launch, 'all'))
            check(result.cycles == endpoint['cycles']['ext'] and result.stock_cycles == endpoint['cycles']['stock']
                  and extensions.observations(result, cell, 'all', launch) == endpoint['observables'], 'price drift')
            values = trace.terms(*args, result)
            check(all(isfinite(value) and value >= 0 for value in values) and values[3] == max(values[:3]) > 0,
                  'inactive or invalid memory maximum')
            row[arm] = dict(zip(('l2', 'mall', 'dram', 'service'), values, strict=True))
            row[arm]['dominant'] = [name for name in ('l2', 'mall', 'dram') if row[arm][name] == values[3]]
            counts['+'.join(row[arm]['dominant'])] += 1
    return dict(schema='codex-demand/roofs/1', freeze=FREEZE, forecast_sha256=digest, native=native,
                units='native cycles per K iteration; unscaled extension only', dominant_endpoints=counts, rows=rows)


if __name__ == '__main__':
    check(sys.argv[1:] in ([], ['--write']), __doc__)
    document = explain()
    print(document['dominant_endpoints'])
    print('differences', Counter(name for row in document['rows'] if not row['refusal']
                                 for name in row['off'] if row['off'][name] != row['on'][name]))
    publish(OUT / 'roofs.json', encode(document), bool(sys.argv[1:]))

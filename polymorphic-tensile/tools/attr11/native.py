#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.native [--write]. T6 CPU identity only."""

import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

from attr11 import plan, released
from busyrate9 import neighbors, predict, reduction
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, verified
from perfwave9 import forecast
from perfwave9.panel import compact


def helper(api):
    """Use the existing native_post reader, linked to the actual phase-11 backend, not splitcost's older pin."""
    import nanobind

    source = ROOT / 'tools/splitcost/native.cpp'
    header = source.with_name('service.hpp')
    root = Path(api._pyorigami.__file__).resolve().parents[2]
    includes = [nanobind.include_dir(), sysconfig.get_path('include'), '/opt/rocm/include', root / 'install/include']
    libraries = [root / 'py/libnanobind-static-abi3.a', root / 'install/lib/liborigami.a']
    hashes = {path.name: sha(verified(path, released.PIN)) for path in (source, header)}
    hashes.update({path.name: sha(path.read_bytes()) for path in libraries})
    with TemporaryDirectory() as scratch:
        path = Path(scratch) / '_splitcost.so'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-std=c++17', '-shared', '-fPIC', '-fvisibility=hidden',
                        '-DORIGAMI_STATIC', '-DORIGAMI_ENABLE_OLC=0', '-DORIGAMI_ENABLE_NN=0',
                        '-D__HIP_PLATFORM_AMD__=1', '-DPy_LIMITED_API=0x030C0000', '-O3', '-DNDEBUG',
                        *['-I' + str(folder) for folder in includes], source, *libraries,
                        '-L/opt/rocm/lib', '-lamdhip64', '-o', path], check=True)
        spec = spec_from_file_location('_splitcost', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
    return module.native_post, hashes


def endpoint(api, native_post, graph, row, recipe, packet, bill, frozen, rates):
    cell, _ = forecast.graph_input(row, recipe, packet, graph, predict.NATIVE)
    launch, _ = extensions.resolved_launch(cell, recipe)
    launch['warm'] = True
    arguments = backend.arguments(recipe, cell)
    main, *post = packet['launches']
    require(cell['GA'] == 2 and launch['parts'] == main['raw'][1] & 0x3fff == packet['gsu'] and
            len(post) == int(packet['gsu'] > 1) and launch['grid'] == main['groups'] == frozen['grid'] and
            launch['stagger']['staggerU'] == packet['effective'] == 0 and
            sha(encode(arguments)) == bill['input_sha256'], 'unbound graph')
    options = extensions.options(api, launch, 'all')
    inputs = backend.native(arguments, revision=predict.NATIVE)
    costs = {}
    for method, curve in rates.items():
        options.compute_clocks_ghz = curve if method == 'F0' else neighbors.rates(curve, frozen['pressure'])
        result = api.estimate_with_mechanisms(*inputs, options)
        require(result.compute_clock_ghz == frozen['ghz'][method] and result.l2_miss_bytes == bill['misses'] and
                result.grid == main['groups'] and result.cycles == frozen['cycles'][method], 'frozen cost drift')
        costs[method] = result.cycles
    charge = native_post(*inputs, options)
    require(0 <= charge < min(costs.values()) and (charge > 0) == bool(post), 'wrong native post')
    return dict(post=charge, total=costs)


def extract(write):
    require(os.environ['HIP_VISIBLE_DEVICES'] == '-1' and os.path.samefile('/dev/null', '/dev/dxg'), 'use cpu.sh')
    sys.path.append(str(Path.home() / 'pt-data/codex-busyrate9/native/py'))
    api = backend.binding(predict.NATIVE)
    native_post, hashes = helper(api)
    frame, _, images, _, _, bills, _, peer, _, evidence = plan.inputs('L4')
    forecast_rows, _ = released.prices('L4')
    require(evidence == parse(verified(released.FORECAST, released.PIN))['predicted_delta']['L4']['evidence'],
            'not the frozen components')
    graph = parse(verified(GRAPH, released.PIN))
    fill, _, reuse, _ = reduction.profiles()
    fp8 = parse(plan.blob(plan.COVER, 'graph/cover11/fp8-array-rates.json'))['profiles']
    rates = {'F0': fill, 'Fp-reuse': reuse, 'Fp8': fp8}
    rows = []
    for row in frame['rows']:
        if row['ga'] != 2:
            continue
        case = row['id']
        recipe = frame['kernels'][row['uid']]['recipe']
        frozen = forecast_rows[case]
        require(sha(compact(images[case])) == frozen['packets_sha256'], 'serialized launch')
        record = dict(case=case, packets_sha256=frozen['packets_sha256'])
        for arm in 'ST':
            costs = dict(zip(peer['methods'][:-1], peer['rows'][case]['cycles'][arm], strict=True))
            end = dict(frozen['arms'][arm], cycles=costs)
            record[arm] = endpoint(api, native_post, graph, row, recipe, images[case][arm], bills[case][arm], end, rates)
        rows.append(record)
    require(len(rows) == 1000, 'incomplete GA2 panel')
    raw = b''.join(map(compact, rows))
    receipt = dict(revision=predict.NATIVE, reader=hashes, peer=evidence['forecast'], rows=sha(raw),
                   methods=list(rates), verified_endpoints=len(rows) * len(rates) * 2)
    publish(released.OUT / 'l4-native.jsonl', raw, write)
    publish(released.OUT / 'l4-native.json', encode(receipt), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    extract(parser.parse_args().write)

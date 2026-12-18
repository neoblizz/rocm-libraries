#!/usr/bin/env python3
"""Usage: bash tools/add11/cpu.sh adapter (masked CPU; check A's comparator and epilogue accounting)."""

from collections import Counter
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import sysconfig
from tempfile import TemporaryDirectory

from add11 import admission
from busyrate9 import neighbors, predict, reduction
from ga3_10 import forecast, frontier
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, require, sha
from perfwave9.forecast import graph_input


NAMES = ['F0', 'Fp', 'F2', 'F2+GA3']


@lru_cache(maxsize=1)
def native():
    import nanobind

    root = Path(backend.binding(predict.NATIVE)._pyorigami.__file__).resolve().parents[2]
    source = Path(__file__).with_name('components.cpp')
    include = root / 'shared/origami/src/origami'
    headers = [nanobind.include_dir(), sysconfig.get_path('include'), '/opt/rocm/include', root / 'install/include', include]
    libraries = [root / 'py/libnanobind-static-abi3.a', root / 'install/lib/liborigami.a']
    with TemporaryDirectory() as scratch:
        path = Path(scratch) / '_add11.so'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-std=c++17', '-shared', '-fPIC', '-fvisibility=hidden',
                        '-DORIGAMI_STATIC', '-DORIGAMI_ENABLE_OLC=0', '-DORIGAMI_ENABLE_NN=0',
                        '-D__HIP_PLATFORM_AMD__=1', '-DPy_LIMITED_API=0x030C0000', '-O3', '-DNDEBUG',
                        *['-I' + str(directory) for directory in headers], source, *libraries,
                        '-L/opt/rocm/lib', '-lamdhip64', '-o', path], check=True)
        spec = spec_from_file_location('_add11', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module, {item.name: sha(item.read_bytes()) for item in [source, include / 'gemm_traffic.hpp', *libraries, path]}


def breakdown(arguments, launch, rates, width):
    api = backend.binding(predict.NATIVE)
    inputs = backend.native(arguments, revision=predict.NATIVE)
    options = extensions.options(api, launch, 'all')
    options.compute_clocks_ghz = rates
    result = native()[0].components(*inputs, options, width)
    return dict(zip(('fp', 'epilogue', 'post', 'tree', 'service', 'clock_ghz'), result, strict=True))


def endpoint(row, recipe, item, graph, control, reason, profile):
    require('refusal' not in control, 'unsupported native endpoint')
    main = item['launches'][0]
    forecast.protected(row, recipe, item, control['launch']['grid'])
    cell = graph_input(row, recipe, item, graph, predict.NATIVE)[0]
    arguments = backend.arguments(recipe, cell)
    require(sha(encode(arguments)) == control['spec'] and cell['GA'] == row['ga'] and
            arguments['problem']['batch'] == main['raw'][6] == cell['batch'] and
            control['launch']['parts'] == item['gsu'] and control['launch']['warm'], 'different endpoint')
    clocks, _, table, _ = reduction.profiles()
    intensity = reduction.pressure(row, control['misses'])
    mixed = clocks if intensity is None else neighbors.rates(table, intensity)
    detail = breakdown(arguments, control['launch'], mixed, main['width'])
    typed = cell['dtype'] in ('fp8', 'bf8')
    if cell['batch'] == 1 and not typed:
        values, bill = forecast.endpoint(row, recipe, item, graph, control, reason, profile['refill_us'], False)
        cycles = [values[index] for index in (2, 3, 5, 6)]
        require(cycles[1] == detail['fp'] and detail['clock_ghz'] == bill['f2']['clock'], 'different Fp')
        if row['ga'] == 3:
            require(cycles[2] == detail['fp'] - detail['tree'] + detail['service'], 'inline comparator drift')
        if 'epilogue' in bill['f2']:
            require(bill['f2']['epilogue'] == detail['epilogue'] and
                    bill['f2']['old'] == detail['tree'] + detail['post'], 'reduction debit drift')
    else:
        if typed:
            require(intensity is None and cell['batch'] == 1 and cell['ws_bpe'] == 4
                    and cell['dtypeB'] in ('fp8', 'bf8') and recipe['size']['matrixInstruction'] == [16, 16, 32, 1]
                    and (reason is None) == (row['ga'] == 3), 'unsupported scalar FNUZ launch')
        else:
            require(row['ga'] == 3 and reason is None, 'not A-batch')
        base, native_post = forecast.native_post(row, recipe, item, graph, control)
        require(detail['fp'] == native_post['f2']['original'] and (not typed or detail['fp'] == base[2]),
                'different native Fp or unexpected fp8 pressure')
        service = detail['fp'] - detail['tree'] + detail['service']
        term = frontier.price(service, row['tiles'], recipe['size']['CUOccupancy'], main['groups'],
                              item['gsu'], profile['refill_us'])
        cycles = [base[2], detail['fp'], service, term['total']]
    require(all(backend.valid_cost(value) for value in cycles), 'invalid comparator')
    detail.update(packet_sha256=[launch['sha'] for launch in item['launches']], input_sha256=control['spec'],
                  intensity=intensity, misses=control['misses'], flags=control['flags'])
    return cycles, detail


def evaluate(frame, images, reasons):
    parent, profile = forecast.model()
    inputs = [(row, frame['kernels'][row['uid']]['recipe'], images[row['id']]) for row in frame['rows']]
    controls = forecast.references(parent, inputs)
    graph = parse((ROOT / GRAPH).read_bytes())
    require(controls.keys() == images.keys(), 'different endpoint reference set')
    for row, recipe, arms in inputs:
        case = row['id']
        cycles, bills = {}, {}
        for arm in 'ST':
            cycles[arm], bills[arm] = endpoint(row, recipe, arms[arm], graph, controls[case][arm], reasons.get(case), profile)
        yield row, cycles, bills


if __name__ == '__main__':
    frame, images, proof = admission.material()
    require(encode(proof) == admission.PROOF.read_bytes(), 'unsealed admission')
    print('supported:', Counter((row['ga'], row['panel_stratum']) for row, _, _ in evaluate(frame, images, proof['fallback'])))

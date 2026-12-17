"""Usage: usotail.design and usotail.freeze import bridge and predict. Analytical Origami, no selector."""

from importlib.util import module_from_spec, spec_from_file_location
import math
from pathlib import Path
import subprocess
import sysconfig
from tempfile import TemporaryDirectory

import nanobind

from graph_origami import backend
from graph_origami.evidence import require
from usotail import model
from usotail.registry import BASE


def bridge():
    api = backend.binding(BASE)
    build = Path(api._pyorigami.__file__).resolve().parents[2]
    includes = [nanobind.include_dir(), sysconfig.get_path('include'), '/opt/rocm/include',
                build / 'install/include', build / 'shared/origami/src/origami']
    with TemporaryDirectory() as directory:
        module_path = Path(directory) / '_usotail_service.so'
        subprocess.run(['/opt/rocm/bin/amdclang++', '-std=c++17', '-shared', '-fPIC', '-fvisibility=hidden',
                        '-DORIGAMI_STATIC', '-DORIGAMI_ENABLE_OLC=0', '-DORIGAMI_ENABLE_NN=0',
                        '-D__HIP_PLATFORM_AMD__=1', '-DPy_LIMITED_API=0x030C0000', '-O3', '-DNDEBUG',
                        *['-I' + str(header) for header in includes], Path(__file__).with_name('service.cpp'),
                        build / 'py/libnanobind-static-abi3.a', build / 'install/lib/liborigami.a',
                        '-L/opt/rocm/lib', '-lamdhip64', '-o', module_path], check=True)
        spec = spec_from_file_location('_usotail_service', module_path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.price


def roof(estimate):
    base, adjusted, total, memory, before, after, mall, dram, loop, iterations, prologue = estimate['l2_terms']
    other = max(mall, dram)
    require(iterations > 0 and max(base, other) == total and max(adjusted, other) == memory
            and math.isclose(base * estimate['scale'], adjusted, rel_tol=1e-12), 'L2-only price')
    require(memory != total or before == after, 'tile change with invariant memory roof')
    return dict(l2_cycles=adjusted, mall_cycles=mall, dram_cycles=dram, binding=adjusted >= other,
                slack_cycles=other - adjusted, main_cycles_per_iteration=loop / iterations,
                prologue_cycles=prologue, service_delta_cycles=memory - total, tile_delta_cycles=after - before)


def predict(row, kernel, graph, placement, adjust):
    require(row['arch'] == 'gfx942' and row['cell']['DU'] in (64, 128), 'outside scope')
    recipe = kernel['recipe']
    before, after, *_ = backend.close(recipe, row['cell'], row['base'], row['edit'], graph, revision=BASE)
    require(before['SU'] and after['SU'] == after['mapping'] == after['shift'] == 0
            and before['GSU'] == after['GSU'] == 1, 'not USO1 on same body')
    api = backend.binding(BASE)
    for cell in (before, after):
        cell.update(lda=placement['lda'], ldb=placement['ldb'])
    scale = placement['on'] / placement['off']
    require(math.isfinite(scale) and scale == placement['slowdown'], 'maximum load ratio')
    off = model.estimate(api, recipe, before, row, 1., adjust)
    on = model.estimate(api, recipe, after, row, scale, adjust)
    for estimate in (off, on):
        if estimate['refusal'] is None:
            estimate['cycles']['alias'] = estimate['cycles'].pop('balance')
            estimate['roof'] = roof(estimate)
    result = dict(off=off, on=on, refusal=off['refusal'] or on['refusal'],
                  delta_pct=None, delta_cycles=None)
    if result['refusal'] is None:
        require(off['launch']['lda'] == on['launch']['lda'] == placement['lda']
                and off['launch']['ldb'] == on['launch']['ldb'] == placement['ldb'], 'lost pitch')
        delta = {name: on['cycles'][name] - value for name, value in off['cycles'].items()}
        result.update(delta_cycles=delta, delta_pct={name: 100 * value / off['cycles'][name]
                                                    for name, value in delta.items()} | {'zero': 0.})
    return result

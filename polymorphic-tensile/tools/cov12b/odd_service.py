"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m cov12b.odd_service [--preview|--write]."""

import argparse
from collections import Counter
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from codex_review_library import LLVM, unbundle
from cov12b import aux_control, aux_link, census, checks, directory, odd, odd_price, odd_scan, outputs, route
from eval12 import forecast, history
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from sk11 import fresh
from tcov11 import limits


B3 = '9d039a876ebe08576c1c6a312a1d97b909ad7480'
SCREEN = census.OUT / 'b9-screen.json'
EDIT = checks.EDIT / 'codex-cov12b-b9-service.json'
MODULES = ('odd.py', 'odd_scan.py', 'odd.sh', 'odd.patch', 'odd-selector.patch', 'odd_price.py', 'odd_service.py',
           'route.py', 'aux_control.py', 'aux_link.py', 'outputs.py')


def reserve(blocked, entries):
    previous = {}
    for name, pin in (('unreleased_allocation_bound', B3), ('unreleased_multiple_key_guards', B3),
                      ('auxiliary_E', aux_link.B8), ('fp8_E', aux_link.B8)):
        raw = verified(census.OUT / f'supply-{name}.json', pin)
        seal = aux_control.seal(checks.EDIT / f'codex-cov12b-{name}.json', pin)
        require(sha(raw) == seal['sha256'], 'changed prior offer')
        rows = parse(raw)['rows']
        fresh.include(blocked, rows)
        previous[name] = dict(pin=pin, supply=sha(raw), cases=[row['id'] for row in rows])
    fresh.close(blocked, entries)
    return dict(prior=previous, closed=history.digest({key: blocked[key] for key in fresh.packets.KEYS}))


def selection(frame, blocked, entries):
    eligible = [row for row in frame['rows'] if fresh.fresh(row, blocked)]
    by_depth = {depth: sorted((row for row in eligible if row['cell']['K'] == depth), key=lambda row: row['layout'])
                for depth in (511, 1023)}
    require(len(by_depth[511]) == 1 and by_depth[511][0]['uid'] == odd.CONTROL and by_depth[1023]
            and by_depth[1023][0]['uid'] == odd.OFFER, 'missing predeclared problem; do not redraw')
    return route.confirm(odd_scan.subset(frame, odd.CONTROL, odd.OFFER), blocked, entries)


def instructions(kernel):
    path = odd.folder(odd.RELEASE) / (kernel['table'] + '.co')
    with TemporaryDirectory() as temporary:
        work = Path(temporary)
        bodies = unbundle(path, 942, work)
        name, = [key for key in bodies if sha(key.encode()) == kernel['recipe']['symbol_sha256']]
        require(sha(bodies[name]) == kernel['abi']['body'], 'changed gradient main')
        image = work / 'bundle.hsaco'
        symbols = subprocess.check_output([LLVM / 'llvm-readelf', '-Ws', image], text=True).splitlines()
        starts = {int(line.split()[1], 16) for line in symbols if line.endswith(' ' + name)}
        start, = starts
        raw = subprocess.check_output([LLVM / 'llvm-objdump', '-d', '--mcpu=gfx942', '--start-address=' + hex(start),
                                       '--stop-address=' + hex(start + len(bodies[name])), image], text=True)
    counts = Counter(line.split()[0] for line in raw.splitlines() if line.strip())
    keys = ('v_dot2_f32_f16', 'v_mfma_f32_32x32x8_f16', 'ds_write_b32', 'ds_read_b64', 'v_add_f32_e32')
    require(counts[keys[0]] == counts[keys[1]] > 0 and all(counts[key] for key in keys), 'unverified reduction')
    return {key: counts[key] for key in keys}


def inputs():
    record = checks.inputs(*MODULES)
    record['model_builder'] = aux_control.seal(ROOT.parent / forecast.EDIT, forecast.P1)['builder_sha256']
    native = record['backend'] = limits.backend()
    hardware = 'shared/origami/src/origami/hardware.cpp'
    native['blobs'][hardware] = git('rev-parse', native['revision'] + ':' + hardware)
    profile = odd_price.rates()
    require(native['revision'] == profile['native'] and record['model'] == forecast.P1, 'different model source')
    markers = {'include/origami/hardware.hpp': ('get_lds_read_bytes_per_clk', 'default: return 128;',
               'get_wavefront_size(arch) / get_simd_lanes(arch)', 'std::make_tuple(0, 0.015, 0), 1.5, 4',
               'matrix_instruction(32, 32, 8, data_type_t::Half)'),
               'include/origami/heuristics.hpp': ('CACHE_LINE_BYTES       = 128;',),
               'src/origami/hardware.cpp': ('1e9 * constants.mem3_perf_ratio', '1.e6 / constants.mem_clock_ratio'),
               'src/origami/gemm.cpp': ('compute_mem_bw_from_occupancy', 'std::min(bw_limited, 1.0)')}
    for path, fragments in markers.items():
        source = git('show', native['revision'] + ':shared/origami/' + path)
        require(all(key in source for key in fragments), 'different device service specification')
    sources = ('tools/cover11/prepare.sh', 'tools/cover11/gradient.patch', 'tools/eval10/build.sh',
               'tools/eval10/strided.patch', 'tools/tcov11/selector.patch', 'tools/perfwave9/build.sh',
               'tools/perfwave9/pack.patch', 'tools/perfwave9/probe.patch', 'tools/split8/build.sh',
               'tools/split8/pack.patch', 'tools/split8/probe.patch', 'tools/splitx/probe.cpp', 'tools/detaxis/pack.cpp',
               'tools/detaxis/pack.sh', 'tools/cover11/wire.py', 'tools/codex_review_library.py', 'tools/tcov11/limits.py')
    record['pinned'].update({key: sha(verified(key, directory.BASE)) for key in sources})
    writer = outputs.TENSILE + 'tensilelite/'
    contracts = [*outputs.SOURCES, writer + 'Components/SumUnroll.py', writer + 'KernelWriterAssembly.py']
    record['source_contract'] = {key: sha(verified(ROOT.parent / key, directory.BASE)) for key in contracts}
    record['original'] = dict(pin=aux_control.SCREEN, report=sha(verified(outputs.OUT, aux_control.SCREEN)),
                              refusal=sha(verified(census.OUT / 'supply-gradient_B.json', aux_control.SCREEN)))
    return record


def report(revisions):
    blocked, entries, closure = route.closure(revisions)
    closure['plus_offers'] = reserve(blocked, entries)
    frame = odd_scan.scan(blocked)
    closure['joint'] = selection(frame, blocked, entries)
    _, receipt = odd_scan.packets(frame)
    return dict(schema='cov12b/odd-screen/1', diagnostic=frame, preflight=receipt, registration=False, closure=closure,
                static_opcodes={uid: instructions(kernel) for uid, kernel in frame['kernels'].items()}, inputs=inputs(),
                profile=odd_price.rates(), scope='Native D27 + P1 constructors + service specification. No forecasts or runs.')


def record(screen):
    return dict(schema='cov12b/service/1', id=EDIT.stem, regime='gfx942 304 CU 750 W, batch 1, odd Half B gradient',
                ops=['price dot2 and LDS fold in main', 'charge final bias vs partials and PostGSU'], structural_changes=[],
                nodes=['GlobalSplitU', 'WORKSPACE', 'POSTGSU', 'EPILOGUE', 'TIME'],
                edges=['req:GSU->WORKSPACE', 'perf:EPILOGUE->TIME'], graph_path=odd_price.PATH,
                predicted_delta=dict(rule='100*((F0_T+B_T)/(F0_S+B_S)-1)', comparisons=['F0', 'zero'],
                                     implementation='tools/cov12b/odd_price.py:endpoint', concrete_predictions=None),
                measured_delta=None, evidence=dict(screen=sha(compact(screen)), inputs=screen['inputs'],
                d27=screen['preflight']['d27'], profile=screen['profile'], closure=screen['closure']['closed'],
                assumptions='Critical WG; additive VALU + symmetric LDS + memory, no overlap; one sector per masked access.'))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--preview', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = cli.parse_args()
    result = report(checks.tips() if args.preview or args.write else parse(SCREEN.read_bytes())['closure']['tips'])
    print(result['closure']['closed'], result['closure']['joint'], result['preflight']['d27']['flags'])
    for file, data in ((SCREEN, compact(result)), (EDIT, encode(record(result)))):
        if not args.preview:
            save(file, data, args.write)
        print(file.name, sha(data), len(data))

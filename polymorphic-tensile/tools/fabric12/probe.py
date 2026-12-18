"""Usage: tools/fabric12/cpu.sh probe [--write] (local compile only; never execute)."""

import argparse
import re
import subprocess

from add11.price import bandwidth
from busyrate9 import reduction, traffic
from fabric12 import control, edge, sign
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


PREMISE = '7ece29dd770fa43fb71c04b8001b8681543e5994'


def compile_only():
    directory = control.DATA
    directory.mkdir(parents=True, exist_ok=True)
    flags = ['/opt/rocm/bin/hipcc', '-O3', '-std=c++17', '-x', 'hip', '--offload-arch=gfx942']
    source = 'tools/fabric12/chain.cpp'
    subprocess.run([*flags, source, '-o', directory / 'chain'], cwd=ROOT, check=True)
    assembly = directory / 'chain.s'
    subprocess.run([*flags, '--offload-device-only', '-S', source, '-o', assembly], cwd=ROOT, check=True)
    instructions = re.findall(r'^\s+((?:global|flat|buffer)_(?:store|load)\w+|v_pk_add_f32) ',
                              assembly.read_text(), re.MULTILINE)
    require(instructions == ['global_store_dwordx4', 'global_load_dwordx4', 'global_load_dwordx4',
                             'v_pk_add_f32', 'v_pk_add_f32', 'global_store_dwordx4'], 'unexpected memory operations')
    return dict(compiler=flags, assembly_sha256=control.digest(assembly), assembly_ops=instructions,
                binary_sha256=control.digest(directory / 'chain'))


def registration():
    support = verified(sign.OUT / 'sign.json', PREMISE)
    require(parse(support)['panels']['L8A']['sign']['positive'], 'native Float premise not met')
    stream = verified(traffic.TRAFFIC, sign.BASE)
    require(sha(stream) == reduction.TABLES[traffic.TRAFFIC], 'different synthetic reference')
    rate = bandwidth(parse(stream)['stream_us'][-1])
    forecast = {}
    for elements in (edge.CALIBRATION, edge.TRANSFER):
        forecast[str(elements)] = dict(groups=[elements // 1024, elements // 512, elements // 1024],
            outside_requests=edge.demand(elements, edge.widths()),
            delta_us=edge.LAUNCH / edge.CYCLES_PER_US + 16 * elements / rate)
    return dict(schema='fabric12/synthetic/1', deployment=False,
        ops=['Replace one direct FP32 store by a two-plane producer and a dependent vector-four consumer'],
        nodes=['REDUCTION_TRAFFIC', 'POSTGSU', 'OUTPUT_EA_REQUESTS', 'TIME'],
        edges=['perf:REDUCTION_TRAFFIC->OUTPUT_EA_REQUESTS', 'perf:POSTGSU->OUTPUT_EA_REQUESTS',
               'perf:OUTPUT_EA_REQUESTS->TIME'], structural_changes=[],
        regime='Independent gfx942 304 CU 750 W synthetic, no GEMM or library kernels',
        predicted_delta=dict(path='Two planes -> coalesced requests outside main reads -> joint service + one launch',
            prior='16N / bandwidth + launch; stream.json largest independent control; prior only, not a price input',
            reference_bytes_per_us=rate, launch_cycles=edge.LAUNCH, cycles_per_us=edge.CYCLES_PER_US, sizes=forecast),
        measured_delta=None, evidence=dict(premise=PREMISE, sign_sha256=sha(support), stream_sha256=sha(stream),
            origami='596d61bbfae:shared/origami/include/origami/heuristics.hpp:POSTGSU_KERNEL_LAUNCH_OVERHEAD',
            contract='notes/codex-fabric12.md:F0,F1', phase12_label_inputs=[]),
        acquisition=dict(lanes=[2, 3], order=[24, 22], same_lane=True, metrics=control.METRICS,
            commands=['tools/fabric12/pool.sh ' + mode for mode in ('stage', 'run 24', 'run 22')],
            gate='all S, T and both planes exact before timing; 256 threads, four contiguous elements per thread',
            events='12 STTS/TSST blocks, each slot 8 warm and 48 hot; median paired mean(T)-mean(S) in us',
            counts='6 ST/TS blocks, fifth call of five each. All six required, reject wrong waves or geometry.',
            width_rule='Only 2^24. If median paired Q != nominal (no tolerance), replace 64 and 128 with 8N/median(T.W-S.W+Tp.W) and 8N/median(Tp.R), respectively. No substitution on failure.',
            rate='(2100*median(paired us)-3520) / median(T.W-S.W+Tp.W+Tp.R) on 2^24 only; require positive service and request medians. 2^22 is transfer only.'),
        staged={name: control.digest(ROOT / name) for name in control.STAGED}, **compile_only())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record = registration()
    publish(control.FROZEN, encode(record), args.write)
    print(record['predicted_delta']['sizes'])

"""Usage: tools/cover11/cpu.sh python3 -B -m ga2r12.probe [--write]. Compile only on the workstation."""

import argparse
from collections import defaultdict
import re
import subprocess

from busyrate9 import post, reduction
from ga2r12 import control
from ga3_10.frontier import CYCLES_PER_US
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


H0 = '74278c8463c463fe9dbec9c6173515f8d22dff7f'
SOURCE = 'graph/codex-ga2r12/h0-rows.jsonl'


def select(rows):
    """Geometry only. No identity, input values, K, timing, sign, resolution or residual enters the draw."""
    strata = defaultdict(dict)
    profiles = reduction.profiles()[3]
    low, *_, high = [level['elements'] for level in profiles['f32']['2']['levels']]
    for row in rows:
        if row['site'] != 'pool' or row['allocation'] not in ('X1', 'X1-F') or row['vector'] != 4:
            continue
        count, output = row['elements'], row['out']
        if output in profiles and not low <= count <= high:
            continue
        geometry = (count, *row['mnk'][:2], row['workspace'])
        require(count == geometry[1] * geometry[2] and geometry[1] % 4 == 0 and count > 2048
                and row['groups'] == -(-count // 1024) and 8 * count <= row['workspace'], 'bad shape')
        cell = strata[output, 'small' if count < low else 'nominal']
        require(cell.setdefault(geometry, row['native_post']) == row['native_post'], 'inconsistent native post')
    result = []
    for (output, size), price in sorted(strata.items()):
        keys = sorted(price)
        require(len(keys) >= 3, 'insufficient control shapes')
        for index in (0, (len(keys) - 1) // 2, len(keys) - 1):
            count, rows_m, columns, workspace = keys[index]
            r17 = None
            if output in profiles:
                r17 = post.estimate(profiles, output, 2, count, profiles[output]['2']['symbol'])
            result.append(dict(id=len(result), out=output, band=size, M=rows_m, N=columns, workspace=workspace,
                               groups=[-(-2 * count // 1024), -(-count // 1024)], width=256,
                               native_us=price[keys[index]] / CYCLES_PER_US, R17_us=r17))
    require(len(result) == 21 and sum(item['R17_us'] is not None for item in result) == 9, 'unexpected roster')
    return result


def build():
    directory = control.DATA
    directory.mkdir(parents=True, exist_ok=True)
    compiler = ['/opt/rocm/bin/hipcc', '-O3', '-std=c++17', '-x', 'hip', '--offload-arch=gfx942']
    source, assembly, binary = 'tools/ga2r12/post.cpp', directory / 'post.s', directory / 'post'
    subprocess.run([*compiler, source, '-o', binary], cwd=ROOT, check=True)
    subprocess.run([*compiler, '--offload-device-only', '-S', source, '-o', assembly], cwd=ROOT, check=True)
    text = assembly.read_text()
    operations = re.findall(r'^\s+((?:flat|global|buffer)_(?:store|load)\w+) ', text, re.MULTILINE)
    expected = ['global_store_dwordx4']
    for suffix in ('x2', 'x2', 'x4', '', ''):
        expected.extend(['global_load_dwordx4'] * 2 + ['global_store_dword' + suffix])
    require(operations == expected, 'wrong number or width of loads/stores')
    for key, value in [('sgpr_spill_count', '0'), ('vgpr_spill_count', '0'), ('private_segment_fixed_size', '0'),
                       ('wavefront_size', '64')]:
        require(re.findall(r'\.' + key + r':\s*(\d+)', text) == [value] * 6, 'unexpected ISA: ' + key)
    return dict(compiler=compiler, operations=operations, assembly_sha256=control.digest(assembly),
                binary_sha256=control.digest(binary))


def registration():
    raw = verified(SOURCE, H0)
    shapes = select(map(parse, raw.splitlines()))
    return dict(schema='ga2r12/post-probe/1', deployment=False,
                regime='Synthetic 2 FP32 planes, packed 256x4 consumer, warm gfx942 304 CU 750 W; no library kernel.',
                ops=['Remove only the post stage after identical two-plane writes. Keep the producer fixed.'],
                nodes=['GlobalSplitU', 'POSTGSU', 'REDUCTION_TRAFFIC', 'TIME'], structural_changes=[],
                edges=['perf:REDUCTION_TRAFFIC->TIME', 'perf:POSTGSU->TIME'],
                predicted_delta=dict(path='Packed payload 8MN -> independent R17 typed helper, or native parallel '
                                     'reduction bill with its launch. Incremental service P-W is positive; removal '
                                     'W-P predicts minus the listed microseconds. No main-store floor on identical W.',
                                     shapes=shapes, cycles_per_us=CYCLES_PER_US), measured_delta=None,
                evidence=dict(source=SOURCE, input_sha256=sha(raw), commit=H0, source_fields=[
                    'site', 'allocation', 'vector', 'elements', 'out', 'mnk[:2]', 'workspace', 'groups', 'native_post'],
                    R17_sha256=reduction.TABLES[post.PROFILE],
                    references=['tools/busyrate9/post.py:estimate', 'tools/ga2r12/arms.py:evaluate',
                                '596d61bbfae:shared/origami/src/origami/gemm.cpp:compute_parallel_reduction_latency']),
                capture=dict(schedule_sha256=sha(control.schedule(shapes)), counters=control.METRICS,
                    lanes=list(control.LANES), max_lanes=1, max_seconds=300, contract='notes/codex-ga2r12.md:H1a',
                    commands=['tools/ga2r12/pool.sh stage', 'tools/ga2r12/pool.sh run'],
                    events='Twelve rotating WPPW/PWWP blocks; 8 warm + 32 hot each, exact pre/post gates. '
                    'Median of block mean(P)-mean(W) and sample SD. P=planes+post. No counter/trace timing as price.',
                    attribution='8 pairs on trace (last 7 diagnostic), 2 pairs on SQ_WAVES; validate every launch, '
                    'one capture-local role bijection, all waves exact. Any violation rejects the entire acquisition.',
                    transfer='On 9 represented shapes: median absolute log error R17 < native overall AND per D. '
                    'Others diagnostic only. No fitting and no retries.'), build=build(),
                staged={name: control.digest(ROOT / name) for name in control.STAGED})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.write:
        publish(control.FREEZE, encode(registration()), True)
    else:
        frozen = parse(control.FREEZE.read_bytes())
        require(frozen['predicted_delta']['shapes'] == select(map(parse, verified(SOURCE, H0).splitlines()))
                and frozen['staged'] == {name: control.digest(ROOT / name) for name in control.STAGED}, 'probe drift')
        print('verified 21 shapes and staged sources')

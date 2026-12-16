#!/usr/bin/env python3
"""Usage: codex_review_b8.py NEW_DIR [--check [--reported REV]] (gfx1201, internal GPU lock).

Compare the scoped GSU8 default with the GSU1 incumbent + splitK=8, byte for
byte, with the same pinned C++ calls, inputs, two axes and three prefills.
--check reads existing logs only. With --reported, audit the column-mode
session's optb_bytes directory at all three splits instead of our g8 replay.
"""

import argparse
from array import array
import csv
import hashlib
import os
from pathlib import Path
import re
import subprocess

from codex_review_column import OPT_B, SHAPES_COL, split_launches, verify_build
from codex_review_evidence import RESULTS, table
from codex_review_fp8 import require


PROJECT = Path(__file__).resolve().parents[1]
REVISION = 'b531acd3b17'
BUILD = Path.home() / 'pt-build/uso-column-mode'
LIB = BUILD / 'release/library'


def digest():
    with (LIB / 'libhipblaslt.so').open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare(out):
    path = 'polymorphic-tensile/bench/gfx1201/rowcol_equivalence_harness.cpp'
    source = subprocess.check_output(['git', 'show', REVISION + ':' + path], text=True)
    support = r'''
        const bool runtime = std::getenv("REVIEW_SPLIT") != nullptr;
        hipblaslt_ext::Gemm instance(handle, matmul, &alpha, dA, matA, dB, matB,
                                    &beta, dD, matD, dD, matD);
        hipblaslt_ext::GemmTuning tuning;
        if(runtime)
            tuning.setSplitK(8);
        const hipblasStatus_t status = runtime ? instance.isAlgoSupported(result.algo, tuning, ws)
                                               : instance.isAlgoSupported(result.algo, ws);
        printf("CONFIG %d %d %zu %016llx %016llx\n", index, int(runtime), ws,
               (unsigned long long)fnv1a(hA.data(), hA.size()),
               (unsigned long long)fnv1a(hB.data(), hB.size()));
        instance.setMaxWorkspaceBytes(ws);
'''
    launch = r'''
            if(runtime)
                CHECK_HIPBLASLT(instance.initialize(result.algo, tuning, dWorkspace, true, stream));
            else
                CHECK_HIPBLASLT(instance.initialize(result.algo, dWorkspace, true, stream));
            const hipblasStatus_t mm = instance.run(stream);
'''
    save = r'''
            FILE* output = std::fopen(std::getenv("REVIEW_D"), "ab");
            if(!output || std::fwrite(hD.data(), 1, hD.size(), output) != hD.size() || std::fclose(output))
                return 4;
'''
    start = source.index('const hipblasStatus_t status = hipblaslt_ext::matmulIsAlgoSupported(')
    source = source[:start] + support + source[source.index('if(status != HIPBLAS_STATUS_SUCCESS)', start):]
    start = source.index('const hipblasStatus_t mm = hipblasLtMatmul(')
    source = source[:start] + launch + source[source.index('if(mm != HIPBLAS_STATUS_SUCCESS)', start):]
    copy = 'CHECK_HIP(hipMemcpy(hD.data(), dD, hD.size(), hipMemcpyDeviceToHost));'
    create = 'CHECK_HIPBLASLT(hipblasLtCreate(&handle));'
    for before, after in [(copy, copy + save), ('hipMemset(dD, 0,', 'hipMemset(dD, 0x35 * r,'),
                          (create, create + '\n    CHECK_HIPBLASLT(hipblasLtSetUniformSummationOrder(handle, 1));')]:
        require(source.count(before) == 1, before)
        source = source.replace(before, after)
    cpp = out / 'replay.cpp'
    cpp.write_text(source)
    rocm = Path(os.getenv('ROCM_PATH', '/opt/rocm'))
    subprocess.run([rocm / 'bin/hipcc', '--offload-arch=gfx1201', '-O2', '-std=c++17', '-DROCM_USE_FLOAT16',
                    '-I', PROJECT.parent / 'projects/hipblaslt/library/include', '-I', rocm / 'include', cpp,
                    '-L', LIB, '-lhipblaslt', '-Wl,-rpath,' + str(LIB), '-o', out / 'replay'], check=True)


def run(out):
    script = r'''
source "$1/bench/gfx1201/gpu_busy_check.sh"
rocm-smi --showuse || test -e /dev/dxg
gpu_busy_check 2>/dev/null || { echo 'GPU busy; aborting' >&2; exit 3; }
export TENSILE_DB=0x8040 LD_LIBRARY_PATH="$2/release/library"
unset TENSILE_FIXED_STAGGERU TENSILE_FIXED_STAGGERU_MAPPING TENSILE_FIXED_STAGGERU_STRIDE
date -Is
for spec in '4096 14336' '3584 18944'; do
    read -r height depth <<< "$spec"
    for axis in row col; do
        for variant in gsu8 control; do
            unset REVIEW_SPLIT
            if [[ $variant == control ]]; then export REVIEW_SPLIT=8; fi
            stem="$3/${height}_${axis}_${variant}"
            export HIPBLASLT_TENSILE_LIBPATH="$2/optb/$variant/library/gfx1201" REVIEW_D="$stem.bin"
            "$3/replay" "$height" "$depth" 128 --mode "$axis" --dtype f16 --layout TN --uso 1 \
                --solution 729 --repeat 3 --fill narrow --seed 1 > "$stem.log" 2>&1
        done
    done
done
date -Is
'''
    subprocess.run([PROJECT / 'orchestration/gpu-lock.sh', '-w', '90', 'timeout', '240',
                    'bash', '-euo', 'pipefail', '-s', PROJECT, BUILD, out], input=script, text=True, check=True)


def plane(stem, height, axis, expected_hash):
    raw = stem.with_suffix('.bin').read_bytes()
    stride = height * 2
    first = raw[:stride * 128]
    require(len(first) == stride * 128 and raw == first * 3, (stem.name, 'prefills'))
    replicated = (first[:stride] * 128 if axis == 'col' else
                  b''.join(first[offset:offset + 2] * height for offset in range(0, len(first), stride)))
    require(first == replicated, (stem.name, 'nonuniform'))
    bits = array('H', first)
    require(not any(value & 0x7c00 == 0x7c00 for value in bits) and
            any(value & 0x7fff for value in bits), (stem.name, 'nonfinite or all zero'))
    fingerprint = 1469598103934665603
    for value in first:
        fingerprint = ((fingerprint ^ value) * 1099511628211) & 0xffffffffffffffff
    require(f'{fingerprint:016x}' == expected_hash, (stem.name, 'saved output vs gate'))
    return first


def published(out, kernel, revision):
    rows = table(revision, RESULTS + 'uso_col_optb_bytes_gfx1201.csv')
    gates = table(revision, RESULTS + 'uso_col_optb_gate_summary_gfx1201.csv')
    require(len(rows) == 24, 'expected two arms per split, shape and axis')
    mismatches, pairs, total = [], {}, 0
    for shape, _, pin in sorted(OPT_B):
        height, depth = SHAPES_COL[shape]
        for axis in ('row', 'col'):
            for split in (4, 8, 16):
                gate, = [row for row in gates if (row['shape'], row['arm'], row['clause']) ==
                         (shape, f'b{split}', axis)]
                key = shape, axis, split
                for arm in ('regen', 'runtime'):
                    record, = [row for row in rows if (row['shape'], row['axis'], int(row['g']), row['arm']) ==
                               (*key, arm)]
                    stem = out / f'g{split}_{height}_{axis}_{arm}'
                    log = stem.with_suffix('.log').read_text()
                    variant = 'control' if arm == 'runtime' else f'gsu{split}'
                    frames = split_launches(log, stem.name, variant, kernel, height, depth, split, split)
                    total += len(frames)
                    workspace = height * 128 * split * 4
                    override = split if arm == 'runtime' else 0
                    require(re.findall(r'^CONFIG .+$', log, re.M) == [f'CONFIG {pin} {override} {workspace}'], stem.name)
                    saved = plane(stem, height, axis, gate['hash'])
                    fields = dict(M=height, N=128, K=depth, index=pin, split=override, workspace=workspace,
                                  harness_hash=gate['hash'], d_sha256_16=hashlib.sha256(saved).hexdigest()[:16])
                    require(all(record[field] == str(value) for field, value in fields.items()), stem.name)
                    require((saved, frames) == pairs.setdefault(key, (saved, frames)), (stem.name, 'unequal arms'))
                    count = height if axis == 'row' else 128
                    evidence = re.findall(r'^ALGO (\d+) (\d+) of (\d+) first_diff=(-?\d+) hash=(\w+)', log, re.M)
                    require(evidence == [(pin, '1', str(count), '-1', gate['hash'])] * 3 and
                            'ALGO_REFUSED' not in log and 'ran=1 uniform=1 nonuniform=0 refused=0' in log, stem.name)
                    if int(record['kernel_launches']) != len(frames):
                        mismatches.append((record['kernel_launches'], len(frames)))
    equal = [(shape, axis) for shape, axis, split in pairs if split == 8 and
             pairs[shape, axis, 8][0] == pairs[shape, axis, 16][0]]
    print('equal arm pairs', len(pairs), 'actual kernel launches', total, 'same D for 8 and 16', equal)
    if mismatches:
        raise SystemExit(f'Wrong kernel counts in {len(mismatches)} rows, (reported, observed): {set(mismatches)}')


def check(out, kernel, offline=False):
    previous = (out / 'host.sha256').read_text().strip()
    if previous != digest():
        require(offline, 'host build changed during replay')
        print('Offline: live library changed; checking saved outputs from host', previous)
    gates = table(REVISION, RESULTS + 'uso_col_optb_gate_summary_gfx1201.csv')
    rows = []
    for shape, _, pin in sorted(OPT_B):
        height, depth = SHAPES_COL[shape]
        for axis in ('row', 'col'):
            gate, = [row for row in gates if (row['shape'], row['arm'], row['clause']) == (shape, 'b8', axis)]
            count = height if axis == 'row' else 128
            reference = None
            for variant in ('gsu8', 'control'):
                stem = out / f'{height}_{axis}_{variant}'
                log = stem.with_suffix('.log').read_text()
                frames = split_launches(log, stem.name, variant, kernel, height, depth, 8, 8)
                config, = re.findall(r'^CONFIG (\d+) ([01]) (\d+) (\w+) (\w+)$', log, re.M)
                require(config[:2] == (pin, str(int(variant == 'control'))) and
                        int(config[2]) == height * 128 * 8 * 4, stem.name)
                launches = re.findall(r'^ALGO (\d+) (\d+) of (\d+) first_diff=(-?\d+) hash=(\w+)', log, re.M)
                require(launches == [(pin, '1', str(count), '-1', gate['hash'])] * 3 and
                        'ALGO_REFUSED' not in log and 'ran=1 uniform=1 nonuniform=0 refused=0' in log, stem.name)
                first = plane(stem, height, axis, gate['hash'])
                result = (first, config[2:], frames)
                if reference is None:
                    reference = result
                else:
                    require(result == reference, (stem.name, 'arms differ'))
            rows.append([height, 128, depth, pin, axis, 8, 3, *config[2:], gate['hash'], hashlib.sha256(first).hexdigest()])
    with (out / 'bytes.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow('M N K pin axis internalArg0 repeats_per_arm workspace_bytes A_hash B_hash D_hash D_sha256'.split())
        writer.writerows(rows)
    print('b8 vs b8rt: 4 paired byte comparisons, 24 launches, all accepted, finite, uniform and equal')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--reported')
    args = parser.parse_args()
    if args.reported and not args.check:
        parser.error('--reported requires --check')
    main_kernel = verify_build(BUILD)
    if args.reported:
        raise SystemExit(published(args.out, main_kernel, args.reported))
    if not args.check:
        args.out.mkdir()
        (args.out / 'host.sha256').write_text(digest() + '\n')
        prepare(args.out)
        run(args.out)
    check(args.out, main_kernel, args.check)

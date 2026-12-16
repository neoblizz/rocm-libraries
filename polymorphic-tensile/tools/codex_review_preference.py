#!/usr/bin/env python3
"""Usage: codex_review_preference.py NEW_DIR [--check] (gfx1201; internal GPU lock).

Same Gemm and descriptor across four heuristic calls. Each call is followed
by a pinned support check and three launches. --check reads saved data only.
Exit 1 if returning to a default GemmPreference fails to restore the descriptor.
"""

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess

import numpy as np

from codex_review_b8 import BUILD, LIB, PROJECT, digest
from codex_review_column import verify_build
from codex_review_evidence import RESULTS, ROOT, table
from codex_review_fp8 import require


REVISION = 'b12a66e7470fd86ca5d7b22bb795d304ef7fbff1'


def prepare(out):
    headers = 'projects/hipblaslt/library/include'
    archive = subprocess.check_output(['git', 'archive', REVISION, headers], cwd=ROOT)
    subprocess.run(['tar', '-xf', '-', '-C', out], input=archive, check=True)
    harness = 'polymorphic-tensile/bench/gfx1201/rowcol_equivalence_harness.cpp'
    source = subprocess.check_output(['git', 'show', f'{REVISION}:{harness}'], text=True, cwd=ROOT)
    create = 'CHECK_HIPBLASLT(hipblasLtCreate(&handle));'
    instance = r'''
        if(index != 10613 || ws || repeat != 12)
            return 3;
        hipblaslt_ext::Gemm instance(handle, matmul, &alpha, dA, matA, dB, matB,
                                    &beta, dD, matD, dD, matD);
        const int modes[] = {-1, std::atoi(std::getenv("REVIEW_MODE")), -1, 1};
        printf("INPUT %016llx %016llx\n", (unsigned long long)fnv1a(hA.data(), hA.size()),
               (unsigned long long)fnv1a(hB.data(), hB.size()));
'''
    loop = 'for(int r = 0; r < repeat; ++r)'
    launch = r'''
            if(r % 3 == 0)
            {
                hipblaslt_ext::GemmPreference preference;
                preference.setMaxWorkspaceBytes(128ull << 20);
                const int mode = modes[r / 3];
                if(mode != -1)
                    preference.setUniformSummationOrder(mode);
                std::vector<hipblasLtMatmulHeuristicResult_t> picks;
                CHECK_HIPBLASLT(instance.algoGetHeuristic(1, preference, picks));
                CHECK_HIPBLASLT(instance.isAlgoSupported(result.algo, ws));
                if(picks.size() != 1 || ws || hipblaslt_ext::getIndexFromAlgo(result.algo) != index)
                    return 4;
                printf("LOOKUP pref=%d pick=%d pin=%d uid=%llu ws=%zu\n",
                       preference.getUniformSummationOrder(), hipblaslt_ext::getIndexFromAlgo(picks[0].algo),
                       index, (unsigned long long)hipblaslt_ext::getUidFromAlgo(handle, result.algo), ws);
                CHECK_HIPBLASLT(instance.initialize(result.algo, dWorkspace, true, stream));
            }
            CHECK_HIP(hipMemset(dD, 0x35 * (r % 3), hD.size()));
            const hipblasStatus_t mm = instance.run(stream);
'''
    copy = 'CHECK_HIP(hipMemcpy(hD.data(), dD, hD.size(), hipMemcpyDeviceToHost));'
    save = r'''
            FILE* output = std::fopen(std::getenv("REVIEW_D"), "ab");
            if(!output || std::fwrite(hD.data(), 1, hD.size(), output) != hD.size() || std::fclose(output))
                return 5;
'''
    for token in (create, loop, copy):
        require(source.count(token) == 1, token)
    source = source.replace(create, create + '\n    CHECK_HIPBLASLT(hipblasLtSetUniformSummationOrder(handle, 1));')
    source = source.replace(loop, instance + loop).replace(copy, copy + save)
    start = source.index('CHECK_HIP(hipMemset(dD, 0,', source.index(loop))
    source = source[:start] + launch + source[source.index('if(mm != HIPBLAS_STATUS_SUCCESS)', start):]
    cpp = out / 'reset.cpp'
    cpp.write_text(source)
    rocm = Path(os.getenv('ROCM_PATH', '/opt/rocm'))
    subprocess.run([rocm / 'bin/hipcc', '--offload-arch=gfx1201', '-O2', '-std=c++17', '-DROCM_USE_FLOAT16',
                    '-I', out / headers, '-I', rocm / 'include', cpp, '-L', LIB, '-lhipblaslt',
                    '-Wl,-rpath,' + str(LIB), '-o', out / 'reset'], check=True)


def run(out):
    script = r'''
source "$1/bench/gfx1201/gpu_busy_check.sh"
if ! use=$(rocm-smi --showuse 2>&1) || [[ $use == *ERROR* ]]; then
    [[ -c /dev/dxg && ! -e /dev/kfd ]] || exit 3
    echo 'WSL: rocm-smi unavailable; checking device and workloads'
elif grep -Eiq 'GPU use.*: *[1-9]' <<<"$use"; then exit 3; fi
gpu_busy_check >/dev/null 2>&1 || exit 3
command -v fuser >/dev/null
if fuser /dev/dxg >/dev/null 2>&1; then exit 3; fi
export TENSILE_DB=0x8040 LD_LIBRARY_PATH="$2/release/library:$2/release/tensilelite:$2/release/origami:/opt/rocm/lib"
export HIPBLASLT_TENSILE_LIBPATH="$2/release/Tensile/library/gfx1201"
date -Is
for mode in 0 2; do
    for axis in row col; do
        stem="$3/${mode}_${axis}"
        REVIEW_MODE="$mode" REVIEW_D="$stem.bin" "$3/reset" 4096 4096 128 --mode "$axis" --dtype f16 \
            --layout TN --uso 1 --solution 10613 --repeat 12 --fill narrow --seed 1 > "$stem.log" 2>&1
    done
done
date -Is
'''
    env = {key: value for key, value in os.environ.items() if not key.startswith(('TENSILE_', 'HIPBLASLT_'))}
    subprocess.run([PROJECT / 'orchestration/gpu-lock.sh', '-w', '60', 'timeout', '120',
                    'bash', '-euo', 'pipefail', '-s', PROJECT, BUILD, out], input=script, text=True, check=True, env=env)


def check(out, kernel):
    rows = table(REVISION, RESULTS + 'uso_col_gate_heur_summary_gfx1201.csv')
    gates = {(row['arm'], row['clause']): row['hash'] for row in rows
             if row['shape'] == 'llama3-8b-q' and row['tokens'] == '128' and row['algo'] == '10613'}
    failed, inputs = [], {}
    for mode in (0, 2):
        for axis in ('row', 'col'):
            stem = out / f'{mode}_{axis}'
            log = stem.with_suffix('.log').read_text()
            require('ALGO_REFUSED' not in log and re.findall(r'^Kernel (\S+)', log, re.M) == [kernel] * 12, stem.name)
            hashes, = re.findall(r'^INPUT (.+)$', log, re.M)
            require(hashes == inputs.setdefault(axis, hashes), 'different input')
            modes = [-1, mode, -1, 1]
            require(re.findall(r'^LOOKUP .*$', log, re.M) ==
                    [f'LOOKUP pref={pref} pick=10613 pin=10613 uid=366143595342083825 ws=0' for pref in modes], stem.name)
            raw = np.memmap(stem.with_suffix('.bin'), dtype='<u2', mode='r').reshape(4, 3, 128, 4096)
            require(np.isfinite(raw.view('<f2')).all() and (raw == raw[:, :1]).all(), (stem.name, 'repeats'))
            words, errors = [], []
            for frame in log.split('\nKernel ')[1:]:
                fields = re.findall(r'^\[\d+\.\.\d+\] (\w+): ([0-9a-f ]+) \(', frame, re.M)
                args = {key: int.from_bytes(bytes.fromhex(value), 'little') for key, value in fields}
                expected = dict(internalArgs1=0x08010008, numWorkGroups=128, size_0=4096, size_1=128, size_2=1,
                                size_3=4096, strideA1=4096, strideB1=4096, strideD1=4096, alpha=0x3f800000, beta=0)
                require(expected.items() <= args.items() and len(args) == len(fields), (stem.name, 'args'))
                words.append(args['internalArgs'])
            require(words == [word for value in words[::3] for word in [value] * 3], 'unstable launch')
            words = words[::3]
            require(words[0] == words[3] == 1 and words[1] == 0x01200001, 'control words')
            for output in raw[:, 0]:
                ref = output[:, :1] if axis == 'row' else output[:1]
                errors.append(int(np.count_nonzero(output != ref)))
            require(not errors[0] and not errors[3] and bool(errors[1]) == (axis == 'row'), 'control axes')
            require(np.array_equal(raw[0], raw[3]) and not np.array_equal(raw[0], raw[1]), 'control D')
            observed = re.findall(r'^ALGO 10613 .*? hash=(\w+)', log, re.M)
            require(len(observed) == 12 and observed[:6] == [gates[arm, axis] for arm in ('uso1', 'base')
                                                            for _ in range(3)], 'original gates')
            restored = np.array_equal(raw[0], raw[2]) and words[2] == 1
            if not restored:
                failed.append(stem.name)
            print(stem.name, 'words', [hex(value) for value in words], 'unequal elements', errors,
                  'reset = explicit override', np.array_equal(raw[1], raw[2]), 'restored', restored,
                  'reset D', hashlib.sha256(raw[2, 0]).hexdigest()[:16])
    return failed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    kernel = verify_build(BUILD)
    stamp = args.out / 'host.sha256'
    if not args.check:
        args.out.mkdir()
        stamp.write_text(digest() + '\n')
        prepare(args.out)
        run(args.out)
        require(stamp.read_text().strip() == digest(), 'library changed during replay')
    print('saved library', stamp.read_text().strip())
    failed = check(args.out, kernel)
    if failed:
        raise SystemExit(f'Preference reset failed: {failed}')


if __name__ == '__main__':
    main()

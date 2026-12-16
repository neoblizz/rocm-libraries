#!/usr/bin/env bash
# Usage: codex_review_colbytes.sh NEW_OUTPUT_DIR (gfx1201 column-mode release)
set -euo pipefail
project=$(cd "$(dirname "$0")/.." && pwd)
lib=${COL_LIB:-$HOME/pt-build/uso-column-mode/release/library}
out=${1:?supply a new output directory}
mkdir "$out"
sha256sum "$lib/libhipblaslt.so" > "$out/library.sha256"
python3 -I - <<'PY' > "$out/finite.cpp"
import subprocess

source = subprocess.check_output(['git', 'cat-file', 'blob', 'da09ce32e6692c1e40fe5217920ac88c2d2d48c8'], text=True)
scan = r'''
            size_t different = 0, nonfinite = 0, nonzero = 0;
            int64_t firstByteDiff = axisCount;
            if(esD != 2 && esD != 4)
                return 2;
            const uint32_t exponent = esD == 2 ? 0x7c00u : 0x7f800000u;
            for(size_t offset = 0; offset < nD; ++offset)
            {
                const auto* value = hD.data() + offset * esD;
                uint32_t bits = 0;
                std::memcpy(&bits, value, esD);
                nonfinite += (bits & exponent) == exponent;
                nonzero += (bits & (esD == 2 ? 0x7fffu : 0x7fffffffu)) != 0;
                const int64_t row = offset % M, col = offset / M;
                const auto* ref = hD.data() + (rowMode ? col * M : row) * esD;
                if(std::memcmp(value, ref, esD) != 0)
                {
                    ++different;
                    firstByteDiff = std::min(firstByteDiff, rowMode ? row : col);
                }
            }
            if(r == 0)
                original = hD;
            printf("BYTES %d %zu %zu %zu %lld %d\n", r, nonfinite, nonzero, different,
                   (long long)(different ? firstByteDiff : -1), int(original == hD));
'''
anchor = 'CHECK_HIP(hipMemcpy(hD.data(), dD, hD.size(), hipMemcpyDeviceToHost));'
for before, after in [('alpha = 1.0f', 'alpha = 0x1p-10f'),
                      ('for(int r = 0;', 'std::vector<uint8_t> original;\n        for(int r = 0;'),
                      ('hipMemset(dD, 0,', 'hipMemset(dD, r * 0x11,'), (anchor, anchor + scan)]:
    if source.count(before) != 1:
        raise ValueError(before)
    source = source.replace(before, after)
print(source)
PY
rocm=${ROCM_PATH:-/opt/rocm}
"$rocm/bin/hipcc" --offload-arch=gfx1201 -O2 -std=c++17 -DROCM_USE_FLOAT16 \
    -I"$project/../projects/hipblaslt/library/include" -I"$rocm/include" "$out/finite.cpp" \
    -L"$lib" -lhipblaslt -Wl,-rpath,"$lib" -o "$out/finite"
"$project/orchestration/gpu-lock.sh" -w 120 timeout 240 bash -euo pipefail -s "$project" "$lib" "$out" <<'RUN'
source "$1/bench/gfx1201/gpu_busy_check.sh"
rocm-smi --showuse || test -e /dev/dxg
gpu_busy_check 2>/dev/null || { echo 'GPU busy; aborting' >&2; exit 3; }
export TENSILE_DB=0x40 LD_LIBRARY_PATH=$2
unset TENSILE_FIXED_STAGGERU TENSILE_FIXED_STAGGERU_MAPPING TENSILE_FIXED_STAGGERU_STRIDE
out=$3
for spec in '10132 f16 f16 2048' '9468 f8 f32 512'; do
    read -r pin input output tokens <<< "$spec"
    for mode in 0 2; do
        for axis in col row; do
            "$out/finite" 1024 4096 "$tokens" --layout TN --a-type "$input" --b-type "$input" \
                --d-type "$output" --mode "$axis" --uso "$mode" --solution "$pin" --fill wide \
                --seed 1 --repeat 3 > "$out/${pin}_${mode}_$axis.log" 2>&1
        done
    done
done
RUN
sha256sum -c --status "$out/library.sha256"
python3 -I - "$out" <<'PY' | tee "$out/bytes.csv"
import hashlib
import itertools
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
print('pin,N,uso,axis,internalArg0,kernel_sha256,repeats,nonfinite,nonzero,unequal_elements,first_diff,stable,D_hash')
for pin, tokens, shift in [(10132, 2048, 2), (9468, 512, 1)]:
    names = set()
    for mode, axis in itertools.product((0, 2), ('col', 'row')):
        path = root / f'{pin}_{mode}_{axis}.log'
        text = path.read_text()
        names.update(re.findall(r'^Kernel (\S+)', text, re.M))
        kernel, = names
        expected = 1 | (32 << 16) | (shift << 24) | ((mode == 0) << 29)
        words = re.findall(r'internalArgs: (.*?) \((\d+)\)', text)
        checks = re.findall(r'^BYTES (\d+) (\d+) (\d+) (\d+) (-?\d+) (\d+)$', text, re.M)
        algo = re.findall(r'^ALGO (\d+) \d+ of (\d+) first_diff=(-?\d+) hash=(\w+) name=(\S+)', text, re.M)
        if (not len(words) == len(algo) == len(checks) == text.count('alpha: 00 00 80 3a') == 3
                or text.count('Kernel ' + kernel + '\n') != 3 or 'ALGO_REFUSED' in text
                or 'ran=1 ' not in text or 'refused=0' not in text):
            raise ValueError(path.name)
        for rep, ((encoded, word), check, result) in enumerate(zip(words, checks, algo)):
            if (not int.from_bytes(bytes.fromhex(encoded), 'little') == int(word) == expected
                    or int(check[0]) != rep or int(check[1]) or not int(check[2]) or check[-1] != '1'
                    or result[:3] != (str(pin), str(tokens if axis == 'col' else 1024), check[4])
                    or result[-1] != kernel or result != algo[0] or check[1:] != checks[0][1:]):
                raise ValueError((path.name, rep, word, check))
        print(pin, tokens, mode, axis, hex(expected), hashlib.sha256(kernel.encode()).hexdigest(),
              len(checks), *checks[0][1:], algo[0][3], sep=',')
PY

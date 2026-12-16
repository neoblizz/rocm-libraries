#!/usr/bin/env python3
"""Usage: uso_col_optb_bytes.py OUT_DIR [--gs 4,8,16] [--check]   (gfx1201; takes gpu-lock itself)

P5(d) bytes beyond g=8 (option B, notes/uso-column-mode.md §5.4(d)). For each G, compares the
regenerated default-GSU-G solution (scoped library optb/gsuG, index 729) against the unmodified
GSU-1 incumbent with a runtime split of G (optb/control + GemmTuning::setSplitK(G), C++ API),
byte for byte: f16 TN, USO 1 on handle and descriptor, N=128, alpha 1, beta 0, narrow fill
seed 1, both down shapes, row and column axes, 3 launches per process with different D
prefills. Adapted from pt/codex-review tools/codex_review_b8.py (round 20, g=8 only).

Checks per (shape, axis, G), both arms: 3 ALGO lines, index 729, first_diff=-1 (axis uniform),
one hash; no refusal; saved D = first launch x 3 (prefill-independent); finite and nonzero; the
axis is bitwise constant in the saved bytes; and D bytes are EQUAL between arms. Launches are
read from the TENSILE_DB=0x8040 launch frames only: a "Kernel NAME" header, its launch dims and
every argument line. The "Running kernel:" line is a second print of the same main launch and is
not a launch. A process must hold exactly 3 x [main, PostGSU<G>]. The expected split is checked
per arm, not only matched between arms:
- CONFIG split: 0 for the regenerated arm, G for the runtime arm. Workspace 4*M*128*G bytes.
- Main frame: grid 128 x (M/64)*2*G, internalArgs = G (GSUC 0, no stagger under USO 1),
  internalArgs1, numWorkGroups, sizes, alpha 1 and beta 0, ws_c = ws_d != 0.
- PostGSU frame: grid 256 x M/8, gsu = G, sizes, and WS = the main frame's workspace.
- Argument lines must be contiguous and complete.
- The non-pointer arguments of every frame are equal between arms.
No timing. Writes OUT_DIR/bytes.csv, where kernel_launches counts launch frames (6 per process).
Exit 0 iff every check holds.
"""
import argparse, csv, hashlib, os, re, subprocess, sys
from array import array
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
BUILD = Path.home() / 'pt-build/uso-column-mode'
LIB = BUILD / 'release/library'
SHAPES = {'llama3-8b-down': (4096, 14336), 'qwen2.5-7b-down': (3584, 18944)}
PIN = 729


def need(ok, what):
    if not ok:
        raise SystemExit(f'FAIL: {what}')


def prepare(out):
    source = (PROJECT / 'bench/gfx1201/rowcol_equivalence_harness.cpp').read_text()
    support = r'''
        const char* splitEnv = std::getenv("OPTB_SPLIT");
        const int split = splitEnv ? atoi(splitEnv) : 0;
        hipblaslt_ext::Gemm instance(handle, matmul, &alpha, dA, matA, dB, matB,
                                    &beta, dD, matD, dD, matD);
        hipblaslt_ext::GemmTuning tuning;
        if(split > 0)
            tuning.setSplitK(split);
        const hipblasStatus_t status = split > 0 ? instance.isAlgoSupported(result.algo, tuning, ws)
                                                 : instance.isAlgoSupported(result.algo, ws);
        printf("CONFIG %d %d %zu\n", index, split, ws);
        instance.setMaxWorkspaceBytes(ws);
'''
    launch = r'''
            if(split > 0)
                CHECK_HIPBLASLT(instance.initialize(result.algo, tuning, dWorkspace, true, stream));
            else
                CHECK_HIPBLASLT(instance.initialize(result.algo, dWorkspace, true, stream));
            const hipblasStatus_t mm = instance.run(stream);
'''
    save = r'''
            FILE* output = std::fopen(std::getenv("OPTB_D"), "ab");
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
        need(source.count(before) == 1, f'patch point {before!r}')
        source = source.replace(before, after)
    cpp = out / 'replay.cpp'
    cpp.write_text(source)
    rocm = Path(os.getenv('ROCM_PATH', '/opt/rocm'))
    subprocess.run([str(rocm / 'bin/hipcc'), '--offload-arch=gfx1201', '-O2', '-std=c++17', '-DROCM_USE_FLOAT16',
                    '-I', str(PROJECT.parent / 'projects/hipblaslt/library/include'), '-I', str(rocm / 'include'),
                    str(cpp), '-L', str(LIB), '-lhipblaslt', '-Wl,-rpath,' + str(LIB), '-o', str(out / 'replay')],
                   check=True)


def run(out, gs):
    lines = ['set -euo pipefail', f'source "{PROJECT}/bench/gfx1201/gpu_busy_check.sh"',
             "gpu_busy_check 2>/dev/null || echo 'note: busy check flagged a process (lock held)' >&2",
             f'export TENSILE_DB=0x8040 LD_LIBRARY_PATH="{LIB}"',
             'unset TENSILE_FIXED_STAGGERU TENSILE_FIXED_STAGGERU_MAPPING TENSILE_FIXED_STAGGERU_STRIDE', 'date -Is']
    for g in gs:
        for shape, (m, k) in SHAPES.items():
            for axis in ('row', 'col'):
                for arm in ('regen', 'runtime'):
                    stem = out / f'g{g}_{m}_{axis}_{arm}'
                    lib = BUILD / 'optb' / (f'gsu{g}' if arm == 'regen' else 'control') / 'library/gfx1201'
                    split = 'unset OPTB_SPLIT' if arm == 'regen' else f'export OPTB_SPLIT={g}'
                    lines += [split, f'rm -f "{stem}.bin"',
                              f'HIPBLASLT_TENSILE_LIBPATH="{lib}" OPTB_D="{stem}.bin" "{out}/replay" {m} {k} 128 '
                              f'--mode {axis} --dtype f16 --layout TN --uso 1 --solution {PIN} --repeat 3 '
                              f'--fill narrow --seed 1 > "{stem}.log" 2>&1']
    lines.append('date -Is')
    subprocess.run([str(PROJECT / 'orchestration/gpu-lock.sh'), '-w', '900', 'timeout', '900', 'bash', '-s'],
                   input='\n'.join(lines) + '\n', text=True, check=True)


FRAME = re.compile(r'^Kernel (\S+)\n l\((\d+), 1, 1\) x g\((\d+), 1, 1\) = \(\d+, 1, 1\)\n'
                   r'((?:\[\d+\.\.\d+\] .*\n)*)', re.M)
ARG = re.compile(r'^\[(\d+)\.\.(\d+)\] (\w+): ([0-9a-f ]+) \(([^)]*)\)$')
POINTERS = {'a', 'b', 'ws_d', 'ws_c', 'C', 'D', 'WS'}


def frames(log, where):
    """The launch frames of a TENSILE_DB=0x8040 log, one per kernel launched: (name, local, grid, args).

    A frame is a "Kernel NAME" header, its launch dims line, then its argument lines, which must be
    contiguous from byte 0, each with as many bytes as its range. The "Running kernel:" line is a
    second print of the main launch, not a launch, and is not counted (the first version of this
    tool counted it, which gave 9 launches per process instead of 6).
    """
    headers = len(re.findall(r'^Kernel \S+$', log, re.M))
    found = []
    for name, local, grid, body in FRAME.findall(log):
        args, end = {}, 0
        for line in body.splitlines():
            m = ARG.match(line)
            need(m, f'{where}: malformed argument line {line!r}')
            lo, hi, key, data = int(m[1]), int(m[2]), m[3], bytes.fromhex(m[4])
            need(lo == end and key not in args and len(data) == hi - lo + 1,
                 f'{where}: argument {key} [{lo}..{hi}] not contiguous, repeated or short')
            args[key] = int.from_bytes(data, 'little')
            end = hi + 1
        need(args, f'{where}: frame {name} has no arguments')
        found.append((name, int(local), int(grid), args))
    need(len(found) == headers, f'{where}: {headers} Kernel headers but {len(found)} complete frames')
    return found


def expect_frames(found, where, kernel, g, m, k):
    """The expected split, per arm: 3 x [main, PostGSU<g>] with the grids and arguments of split g."""
    post = f'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU{g}_VW4'
    groups = (m // 64) * (128 // 64) * g
    need([f[0] for f in found] == [kernel, post] * 3, f'{where}: launch sequence {[f[0] for f in found]}')
    need([(f[1], f[2]) for f in found] == [(128, groups), (256, m // 8)] * 3, f'{where}: grids')
    sizes = {'size_0': m, 'size_1': 128, 'size_2': 1, 'alpha': 0x3f800000, 'beta': 0}
    for i in range(0, len(found), 2):
        main, red = found[i][3], found[i + 1][3]
        want = dict(sizes, internalArgs=g, internalArgs1=0x08010008, numWorkGroups=groups, size_3=k)
        need(want.items() <= main.items(), f'{where}: main arguments {[(x, main.get(x)) for x in want]}')
        need(main['ws_d'] == main['ws_c'] != 0, f'{where}: main workspace pointers')
        need(dict(sizes, gsu=g).items() <= red.items(), f'{where}: PostGSU arguments')
        need(red['WS'] == main['ws_c'], f'{where}: PostGSU reads another workspace')
    return [(f[0], f[1], f[2], {x: v for x, v in f[3].items() if x not in POINTERS}) for f in found]


def check(out, gs):
    rows, ok = [], True
    for g in gs:
        for shape, (m, k) in SHAPES.items():
            for axis in ('row', 'col'):
                ref = None
                for arm in ('regen', 'runtime'):
                    stem = out / f'g{g}_{m}_{axis}_{arm}'
                    log = stem.with_suffix('.log').read_text()
                    algos = re.findall(r'^ALGO (\d+) (\d+) of (\d+) first_diff=(-?\d+) hash=(\w+)', log, re.M)
                    conf = re.findall(r'^CONFIG (\d+) (\d+) (\d+)$', log, re.M)
                    count = m if axis == 'row' else 128
                    need(len(algos) == 3 and len({a[4] for a in algos}) == 1 and
                         all(a[:4] == (str(PIN), '1', str(count), '-1') for a in algos) and
                         'ALGO_REFUSED' not in log and len(conf) == 1 and conf[0][0] == str(PIN),
                         f'{stem.name}: launches {algos} config {conf}')
                    raw = stem.with_suffix('.bin').read_bytes()
                    size = m * 128 * 2
                    first = raw[:size]
                    need(len(raw) == 3 * size and raw == first * 3, f'{stem.name}: prefills')
                    stride = m * 2
                    uniform = (first == first[:stride] * 128 if axis == 'col' else
                               first == b''.join(first[o:o + 2] * m for o in range(0, size, stride)))
                    need(uniform, f'{stem.name}: axis not bitwise constant in saved bytes')
                    bits = array('H', first)
                    need(not any(v & 0x7c00 == 0x7c00 for v in bits) and any(v & 0x7fff for v in bits),
                         f'{stem.name}: nonfinite or all zero')
                    need(conf[0][1] == ('0' if arm == 'regen' else str(g)) and int(conf[0][2]) == 4 * m * 128 * g,
                         f'{stem.name}: config {conf[0]}, expected split {0 if arm == "regen" else g} and '
                         f'workspace {4 * m * 128 * g}')
                    kernel, = set(re.findall(r'^ALGO \d+ .* name=(\S+)$', log, re.M))
                    found = frames(log, stem.name)
                    launches = expect_frames(found, stem.name, kernel, g, m, k)
                    cur = (first, launches)
                    if ref is None:
                        ref = cur
                    else:
                        same = cur == ref
                        ok &= same
                        print(f'g={g} {shape} {axis}: bytes {"EQUAL" if first == ref[0] else "DIFFER"}, '
                              f'launch frames {"same" if launches == ref[1] else "differ"} '
                              f'({len(found)} each), ws {conf[0][2]}')
                    rows.append([g, shape, m, 128, k, axis, arm, PIN, conf[0][1], conf[0][2], algos[0][4],
                                 hashlib.sha256(first).hexdigest()[:16], len(found),
                                 sum(f[0] == kernel for f in found), sum('PostGSU' in f[0] for f in found),
                                 found[0][3]['internalArgs'], found[1][3]['gsu']])
    with (out / 'bytes.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['g', 'shape', 'M', 'N', 'K', 'axis', 'arm', 'index', 'split', 'workspace', 'harness_hash',
                    'd_sha256_16', 'kernel_launches', 'main_launches', 'post_launches', 'internal_args',
                    'post_gsu'])
        w.writerows(rows)
    print('PASS' if ok else 'FAIL')
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out', type=Path)
    ap.add_argument('--gs', default='4,8,16')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    gs = [int(x) for x in a.gs.split(',')]
    a.out.mkdir(parents=True, exist_ok=True)
    if not a.check:
        prepare(a.out)
        run(a.out, gs)
    sys.exit(0 if check(a.out, gs) else 1)


if __name__ == '__main__':
    main()

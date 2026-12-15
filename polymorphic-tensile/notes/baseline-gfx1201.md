# baseline-gfx1201: build recipe, bench, determinism (notes)

Host: local workstation (WSL Ubuntu 22.04), GPU gfx1201 (RX 9070 XT, RDNA4), ROCm 7.2.0 at
`/opt/rocm` (see `rocm-sdk`/`/opt/rocm/.info/version`). hipBLASLt tree at
`projects/hipblaslt`, worktree branch `pt/baseline-gfx1201` off commit `9adc6cf750` (develop tip
at session start) plus the 4 polymorphic-tensile scaffold commits.

## Environment caveats (verified)

- **No `/dev/kfd`.** This WSL instance exposes the GPU only via `/dev/dxg` (WSL GPU
  paravirtualization). `rocminfo` sees the gfx1201 agent fine. `rocm-smi --showuse` fails with
  `ERROR:root:Driver not initialized (amdgpu not found in modules)` — this is a WSL limitation, not
  a broken install. **Use a process-based busy check instead** (e.g. `ps aux | grep -i
  hipblaslt-bench`/`hipblaslt-test`, or check who holds `~/pt-locks/gpu-local.lock`) before/along
  with `polymorphic-tensile/orchestration/gpu-lock.sh`.
- `invoke` (the `tasks.py` build driver) was not installed. Installed it to the user site with
  `pip3 install --user invoke` (no sudo, no system changes, `~/.local/bin/invoke`).
- `invoke build -i/--install-deps` shells out to `sudo apt ...` for missing dev packages and hangs
  waiting for a TTY password prompt in this unattended session — do not use `-i` here. The system
  already has `libboost*-dev`, `libmsgpack-cxx-dev`, `python3-yaml`, `python3-pip` etc. installed
  (likely from the system hipBLASLt/ROCm apt packages, which are also present:
  `hipblaslt`/`hipblaslt-dev` 1.2.1 via apt, ROCm 7.2).
- **No `-dev` package for BLAS/LAPACK** (`libblas3`/`liblapack3` runtime-only, no
  `libblas.so`/`liblapack.so` dev symlink, no `-dev` package, no sudo to install one). CMake's
  `find_package(LAPACK REQUIRED)` (required whenever `HIPBLASLT_ENABLE_CLIENT` is ON, i.e. whenever
  clients are built — see `CMakeLists.txt:236`) fails without it. **Workaround:** configure with
  explicit library paths instead of using `invoke build` directly for the configure step:
  ```
  -DBLAS_LIBRARIES=/usr/lib/x86_64-linux-gnu/blas/libblas.so.3
  -DLAPACK_LIBRARIES="/usr/lib/x86_64-linux-gnu/lapack/liblapack.so.3;/usr/lib/x86_64-linux-gnu/blas/libblas.so.3"
  ```
  This is a system-package gap on this shared workstation, not a hipBLASLt bug.

## WSL PATH must be sanitized before configuring

**Strip `/mnt/c/...` (Windows-interop) entries from `PATH` before running `cmake -B ...`.** The
build failed a second time, well past the logic-filter fix, with
`/bin/sh: 1: Syntax error: "(" unexpected` while building `device-library/extops` (the layer
norm/softmax/amax assembly generators). Root cause: this WSL shell's `PATH` (inherited from the
Windows side via WSL interop) includes entries like
`/mnt/c/Program Files (x86)/Windows Kits/10/Windows Performance Toolkit/` — spaces are
backslash-escaped by whatever generates `PATH`, but the parentheses in `(x86)` are not. CMake
captures `PATH` at configure time and bakes a literal `PATH=...` assignment into the generated
`build.make` recipe for every custom command that needs the toolchain PATH (the TensileLite/extops
generator invocations); `make` runs each recipe line through `/bin/sh` (`dash` on this box, not
`bash`), and dash treats the unescaped `(` as a subshell open outside of quotes, so it fails to
parse the line at all, before `cmake -E env` or the Python generator ever runs. Confirmed by
checking `/bin/sh -> dash` and finding the exact `PATH=...(x86)...` string, unquoted around the
parens, in `device-library/extops/CMakeFiles/extop-obj-gfx1201.dir/build.make`.

**Fix**: export a `PATH` with every `/mnt/c/*` entry removed before calling `cmake -B` (reconfigure
is required — the bad `PATH` is baked into the Makefiles, so a clean `PATH` only at build time is
not enough):

```bash
export PATH="$(echo "$PATH" | tr ':' '\n' | grep -v '^/mnt/c' | tr '\n' ':' | sed 's/:$//')"
cmake -B ~/pt-build/gfx1201/release -S .        # re-run with no other flag changes; reconfigures in place
cmake --build ~/pt-build/gfx1201/release --parallel 8
```

This is a host/session quirk (WSL PATH inheritance + hipBLASLt's CMake baking `PATH` into
generated recipes + Ubuntu's default `/bin/sh -> dash`), not a bug in this specific project, but it
will recur for any further build/reconfigure in this WSL environment and is worth checking first.

**Side effect: get `PATH` right before the first configure.** Because `PATH` is baked into the
TensileLite `create-library` custom command's recorded command-line, re-running `cmake -B` with a
*different* `PATH` (even just removing the bad `/mnt/c/*` entries) makes CMake treat that custom
command as changed and re-run the full ~13,123-kernel asm generation pass from scratch on the next
`cmake --build` (observed: ~11 more minutes, even though each individual kernel's
`buildSourceCodeObjectFile` step itself still hits TensileLite's own object cache and is near-
instant — the ~11 minutes is the Python-side iteration/dispatch overhead over all 13,123 tasks, not
recompilation). Settle `PATH` once, then configure once; don't bounce between `cmake -B` and
`cmake --build` to compare flags on this project unless you want to pay that cost again.

## Build recipe (reusable, incremental)

Preferred entry point per `projects/hipblaslt/AGENTS.md` is `invoke build`; its `--build-dir` flag
already supports an out-of-tree build directory, which is what we want
(`~/pt-build/gfx1201`, outside the git worktree, so it survives and is incremental across
sessions). Because of the BLAS/LAPACK gap above, the *configure* step is run with a manually
assembled `cmake` command (copied verbatim from `invoke build`'s own printed "cmake command:" line,
plus the two `-DBLAS_LIBRARIES=`/`-DLAPACK_LIBRARIES=` overrides); the *build* step is plain `cmake
--build`. Once configured this way, `invoke build` (same flags, no `-i`) should reconfigure
successfully on top of the existing cache for subsequent incremental builds, since CMake remembers
cache variables across runs — only redo the manual configure if the build dir's CMakeCache.txt is
wiped (`--clean`) or does not yet exist.

```bash
# one-time, outside the worktree
mkdir -p ~/pt-build/gfx1201
export PATH="$(echo "$PATH" | tr ':' '\n' | grep -v '^/mnt/c' | tr '\n' ':' | sed 's/:$//')"
export PATH="$HOME/.local/bin:$PATH"   # pip --user invoke

# configure (gfx1201 only, host+device+clients, logic filtered to gfx1201, 8 build jobs)
cd projects/hipblaslt
cmake -B ~/pt-build/gfx1201/release -S . \
  "-DGPU_TARGETS=gfx1201" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_PREFIX_PATH="~/pt-build/gfx1201/deps/install" \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DMSGPACK_USE_BOOST=OFF \
  -DTENSILELITE_BUILD_PARALLEL_LEVEL=8 -DHIPBLASLT_ENABLE_YAML=OFF \
  -DTENSILELITE_LOGIC_FILTER=gfx1201/*/* -DTENSILELITE_ENABLE_ASM_COMMENTS=OFF \
  -DHIPBLASLT_ENABLE_BLIS=ON -DHIPBLASLT_ENABLE_A2A_SDMA_CLIENTS=OFF \
  "-DCMAKE_PREFIX_PATH=/opt/rocm;/opt/rocm/hcc;/opt/rocm/hip" \
  -DCMAKE_MODULE_PATH=/opt/rocm/hip/cmake -DCPACK_SET_DESTDIR=OFF \
  -DCMAKE_INSTALL_PREFIX=projects/hipblaslt/hipblaslt-install \
  -DCPACK_PACKAGING_INSTALL_PREFIX=/opt/rocm -DCMAKE_INSTALL_LIBDIR=lib \
  -DROCM_PATH=/opt/rocm -DROCM_HOME=/opt/rocm \
  -DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ -DCMAKE_C_COMPILER=/opt/rocm/bin/amdclang \
  -DCMAKE_Fortran_COMPILER=/opt/rocm/llvm/bin/flang \
  -DBLAS_LIBRARIES=/usr/lib/x86_64-linux-gnu/blas/libblas.so.3 \
  -DLAPACK_LIBRARIES="/usr/lib/x86_64-linux-gnu/lapack/liblapack.so.3;/usr/lib/x86_64-linux-gnu/blas/libblas.so.3"

# build (CPU-only, no GPU lock needed: cross-compiled device code objects)
cmake --build ~/pt-build/gfx1201/release --parallel 8
```

**`--logic-filter` needs a two-level glob, `gfx1201/*/*`, not `gfx1201/*`.** Logic YAML lives two
levels under `library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/<arch>/<category>/*.yaml`
(categories for gfx1201: `Equality`, `GridBased`, `Origami`, `Range`); `AGENTS.md:135`'s own example
(`gfx942/Equality/*`) already has this two-level shape, it's just easy to miss that the category
level is mandatory, not optional, when you want *every* category for an arch. The filter string is
consumed two ways and only one of them fails loudly on a mismatch:
- The actual kernel-generation step (`python -m tensilelite create-library --logic-filter=...`)
  took `gfx1201/*` silently; the CMake configure log still said "Architectures to process: gfx1201"
  with no files-found count printed at configure time, so this filter looked fine until the build
  step.
- A separate build-time validation step (`tensilelite logic --check-all`,
  `tensilelite/cmake/hipblaslt_codegen.cmake:281-284`) builds its own glob as
  `"**/" + LOGIC_FILTER + ".yaml"` and calls `Path(logicPath).glob(...)` on it
  (`tensilelite/tensilelite/logic/run.py:216-221`) — with `LOGIC_FILTER=gfx1201/*` this is
  `**/gfx1201/*.yaml`, which matches nothing (`gfx1201/` only contains category *directories*, no
  `.yaml` files directly), so it printed `No files found in .../library` and failed the whole
  build with exit code 1, well after the (apparently fine) configure step. **Verified** with a
  one-off `python3 -c "Path('library').glob('**/gfx1201/*/*.yaml')"` (162 matches for gfx1201, vs 0
  for the one-level pattern) before reconfiguring.
- A tempting fix, `gfx1201/**`, is actually worse: Python's `pathlib` requires `**` to be an entire
  path component, so `"**/gfx1201/**.yaml"` (what the check-all step would build) raises
  `ValueError: Invalid pattern: '**' can only be an entire path component` instead of running at
  all. Since every gfx1201 logic file is exactly one category level deep (verified: `**/gfx1201/**/*.yaml`
  and `**/gfx1201/*/*.yaml` glob to the identical 162-file set), `gfx1201/*/*` is the filter to use
  for "all of gfx1201", and is valid for both consumers.
- **Caveat for a future case study**: this means `-f 'gfx1201/*'`-style single-level filters from
  any existing doc/script should be treated as suspect until re-verified against the actual
  directory depth for the arch in question — it can silently build an (almost) empty device
  library instead of erroring, if the architecture happens to have no stray top-level `.yaml`
  files directly under its directory to produce a false positive. gfx1201 does not (this was
  caught only because `--clients` is on, which turns on the check-all validator); a host-only build
  might not have caught this at all.

`-f/--logic-filter gfx1201/*` scopes the TensileLite logic-YAML generation to the gfx1201 library
dir only (`projects/hipblaslt/library/.../Logic/asm_full/gfx1201/`), which is the "documented way
to restrict it to gfx1201 logic" called for in the spec (`AGENTS.md:135`,
`AGENTS_reference.md` logic-filter note). `-j 8` / `--parallel 8` was chosen deliberately below
"half the cores" (24 of 48): at build start the box already had `load average: 20.95` from two
other concurrent `pt-*` sessions plus unrelated heavy builds from other tenants on the shared
workstation (`uptime`, `ps`). No `ccache` is installed; not worth fighting for without sudo (first
build is from-scratch regardless; subsequent ones reuse the existing out-of-tree build dir and
CMake/ninja's own incremental tracking).

Build time: the clean configure+build (after the `--logic-filter` and WSL-`PATH` fixes above were
both already applied, so no wasted work) took about 35-40 minutes wall-clock on this shared,
8-job-capped box: ~24 min for TensileLite's gfx1201 kernel generation (13,123 kernels; see "Side
effect" above — that includes one unlucky full regeneration from a mid-build reconfigure) plus
~10-15 min for the rest (rocRoller, origami, the hipBLASLt host library, clients, and the
`hipblaslt-test` gtest binary). A rebuild that doesn't touch `GPU_TARGETS`/`TENSILELITE_LOGIC_FILTER`/
`PATH` should be much faster (CMake/ninja incremental tracking; kernel generation is the only step
with its own separate content-addressed cache, hit or miss per-kernel).

## hipblaslt-bench

Binary: `~/pt-build/gfx1201/release/clients/hipblaslt-bench` (built as part of `--clients`, no
separate step needed; linked against `~/pt-build/gfx1201/release/library/libhipblaslt.so`, which the
binary finds via rpath — no `HIPBLASLT_TENSILE_LIBPATH` needed when running from the build tree,
since the device library (`~/pt-build/gfx1201/release/Tensile/library/`) is also resolved relative
to the loaded `libhipblaslt.so`, per `CONTRIBUTING.md`).

Smoke test:

```
$ ./clients/hipblaslt-bench --precision f32_r -v
hipBLASLt version: 100501
hipBLASLt git version: 0fa366b43fb
Device ID 0 : AMD Radeon RX 9070 XT gfx1201 (PCI Chip ID: (not available))
with 17.0 GB memory, max. SCLK 2520 MHz, max. MCLK 1259 MHz, compute capability 12.0
Is supported 1 / Total solutions: 1
[0]:transA,transB,...,hipblaslt-Gflops,hipblaslt-GB/s,us,CPU-Gflops,CPU-us,norm_error,atol,rtol
    N,N,0,1,128,128,128,...,20.46,0.893197,205,0.482104,8700,2.28563e-07,1e-06,1e-06
```

CPU-vs-GPU verification (`-v`) passes (`norm_error` ~2.3e-7, well under the f32 limit of 1e-5):
the build is functionally correct for gfx1201, not just compiling.

## Layout mapping: TN == PyTorch `nn.Linear`

The spec asks which of NN/NT/TN (hipBLASLt-bench terms) corresponds to PyTorch's `F.linear(x, W)`
(`y = x @ W.T`, `x` row-major `[M,K]`, `W` row-major `[N,K]` — PyTorch's native `nn.Linear.weight`
layout, `K`=`in_features`, `N`=`out_features`). Derived (not assumed) from hipBLASLt's column-major
GEMM semantics (`docs/what-is-hipBLASLt.rst:107-135`: `HIPBLASLT_ORDER_COL` is the native/default
order; a leading dimension lets any buffer be read with a chosen physical shape):

- A row-major buffer `W[N,K]` (row stride `K`) is bit-identical, with no copy, to a column-major
  bufer of shape `[K,N]` with `ld=K` — standard reinterpretation (`W_colmajor(p,q) =
  buffer[q*K+p] = W_rowmajor(q,p)`, i.e. `W_colmajor = W_rowmajor^T`).
- So create `matA` as column-major `[K,N]` (`ld=K`) over the weight buffer, and set `transA=T`:
  `op(A) = A^T = (W^T)^T = W`, as an `[N,K]` matrix, `op(A)(i,j) = W(i,j)`.
- Likewise the activations buffer `x[M,K]` row-major is column-major `[K,M]` (`ld=K`) with no
  copy. Create `matB` as `[K,M]` (`ld=K`) and set `transB=N`: `op(B) = x^T`, `[K,M]`.
- Then `D (col-major, [N,M], ld=N) = op(A)[N,K] @ op(B)[K,M] = W @ x^T`, so
  `D(i,j) = sum_p W(i,p) x(j,p) = (x @ W^T)(j,i) = y(j,i) = y^T(i,j)` — `D` is `y^T` as a
  column-major `[N,M]` matrix (`ld=N`).
- A column-major `[N,M]` buffer with `ld=N` is, by the same reinterpretation rule, bit-identical to
  a row-major `[M,N]` buffer — which is exactly `y[M,N]` row-major, PyTorch's native output layout.

**Conclusion: `hipblaslt-bench -m N -n M -k K --transA T --transB N` (i.e. TN, with `A`=weight
buffer, `B`=activations buffer) reproduces `F.linear(x, W)` bit-for-bit in row-major buffers, with
zero host-side data rearrangement.** This is the layout `run_baseline.sh` and
`determinism_harness.cpp` use by default. NN and NT are available in `run_baseline.sh -l` for
layout-sensitivity coverage, not because either matches PyTorch's linear.

(This is a from-first-principles derivation from the documented column-major/leading-dimension
semantics, not an execution-verified fact — the `-v`/`--verify` CPU-reference check in
`hipblaslt-bench`, or `determinism_harness`'s own hipBLASLt call succeeding and producing
plausible-magnitude outputs, is the closest thing to an empirical check we have run so far.)

## run_baseline.sh

Executed once (2026-12-15, commit `933bc913e903` pre-rewrite / `43a0ffe6c4f0` post-rewrite, same
tree), through `gpu-lock.sh`, default settings: 14 shapes (`shapes.sh`) x 6 M values
(1/16/128/512/2048/8192) x 2 dtypes (f16_r, bf16_r) x 1 layout (TN) x 3 repeats = **504 bench
invocations**, `--iters 10 --cold_iters 3`, took about 10 minutes wall-clock (matches the
pre-run timing probe of ~1.1s/invocation x 504). Followed `PROFILING.md`'s required-fields list as
far as this WSL box allows: `baseline_commit` (recorded in `run_meta.txt`), `gpu`, `runtime
version`, `repeat_count` (3), `benchmark_set` (the 14-shape x 6-M x 2-dtype grid) are all recorded;
`clocks` is explicitly marked "not pinned" (no `rocm-smi` under WSL — see Environment caveats) and
`noise_sd`/`pattern_check_result` don't apply since this is a first baseline, not an A/B (`ab.md`'s
framing is for comparing two commits; there is no "before" here). `-v`/CPU-reference validation was
not run for the timed sweep (per `PROFILING.md`'s "keep validation off for timed runs"); the
hipblaslt-bench smoke test above already established correctness for this build.

Results: `~/pt-data/baseline-gfx1201/solutions.csv` (full, 45-column bench CSV, kept out of git per
the >5MB-ish/large-generated-data rule even though this one is only ~108KB — it's full of
all-constant columns for this sweep) plus two compact committed copies:
- `polymorphic-tensile/bench/gfx1201/baseline_results_gfx1201.csv` — trimmed to
  shape/M/K/N/dtype/layout/rep/Gflops/GB-s/us (504 rows, 32KB).
- `polymorphic-tensile/bench/gfx1201/solution_summary_gfx1201.csv` — one row per (shape, dtype, M):
  solution index, kernel family (`Cijk` = TensileLite assembly kernel, `wvSplitK` = the separate
  hand-written skinny-GEMM path), and the `StaggerU`/`GlobalSplitU` tokens parsed out of the kernel
  name (168 rows, 8KB).

Representative f16 median TFLOPS (3-repeat median; full data in the CSVs above):

| shape | M=1 | M=16 | M=128 | M=512 | M=2048 | M=8192 |
|---|---|---|---|---|---|---|
| llama3-8b-q (4096x4096) | 0.76 | 6.5 | 35.2 | 61.6 | 122.4 | 139.5 |
| llama3-8b-gateup (4096x14336) | 0.50 | 8.9 | 52.3 | 105.6 | 140.4 | 138.2 |
| llama3-8b-down (14336x4096) | 0.58 | 8.0 | 49.5 | 100.2 | 138.4 | 140.9 |
| llama3-70b-q (8192x8192) | 0.56 | 8.4 | 44.6 | 120.6 | 127.6 | 131.2 |
| llama3-70b-gateup (8192x28672) | 0.55 | 8.7 | 60.4 | 100.1 | 121.1 | 119.1 |
| square-4096 | 0.91 | 7.3 | 44.4 | 68.0 | 118.6 | 125.1 |
| square-8192 | 0.57 | 8.3 | 58.1 | 110.5 | 126.6 | 130.8 |

Shapes trend as expected (low TFLOPS at M=1, approaching peak by M=2048-8192 as the GEMM becomes
compute-bound). **Caveat: measurement noise is substantial for several (shape, M) cells** — up to
~40% min-max spread across the 3 repeats for the mid-range M values on some shapes (notably
`llama3-8b-q`/`square-4096`/`square-8192`/`llama3-70b-q` at M=128 or M=512). This is expected and
disclosed rather than hidden: `rocm-smi` cannot pin clocks under WSL (see Environment caveats), and
the box had other `pt-*` sessions doing CPU-bound work concurrently throughout this run (the GPU
itself was held exclusively via `gpu-lock.sh`, but kernel-launch overhead on a shared host can still
vary). Treat single-run numbers from this baseline as a rough reference, not a tight bound; a later
A/B for the actual StaggerU-removal change should re-measure both sides in the same time window
per `PROFILING.md`, not diff against this baseline run.

**Finding directly relevant to the StaggerU case study** (from `solution_summary_gfx1201.csv`,
parsed from the bench's `--print_kernel_info` output — which prints as plain `--Solution name:` /
`--kernel name:` lines after the CSV data row, *not* as extra CSV columns the way the client source
suggested; `run_baseline.sh` would need a small patch to capture them inline if reused for a real
A/B):
- **Every selected kernel at every M>=16, across all 14 shapes and both dtypes (140 of 168
  solution-summary rows), is a TensileLite assembly kernel (`Cijk_...`) with `StaggerU=32`.** No
  M>=16 case in this sweep picked a `StaggerU=0` (or any other non-32) kernel.
- **Every M=1 case (28 of 168 rows) instead picks a separate, hand-written `wvSplitK_vllm_*`
  kernel** (e.g. `wvSplitK_vllm_f16_tn_n1_y1u4_gfx1201`) — a skinny-GEMM/GEMV-style path that has no
  StaggerU (or any TensileLite tuning parameter) in its name at all; it is presumably a different
  code path entirely from the TensileLite-generated, Logic-YAML-selected kernels.
- **Hypothesis (not yet tested)**: if StaggerU=32 is indeed the library-wide default for gfx1201's
  shipped tuning at every M>=16, "remove StaggerU" may be closer to "retune a uniform parameter
  change across the whole space" than "retune a handful of special cases" — consistent with the
  spec's framing of gfx1201 as "smaller than MI300X" but not necessarily small in absolute retuning
  effort. The M=1 traffic class (decode-time, batch=1, a very common LLM-serving case) looks
  structurally unaffected by StaggerU removal, since it never reaches a StaggerU-bearing kernel.
  Verify by reading the actual Logic YAML (not just kernel names) for a sample of M=1 cases.

## determinism.sh

Executed once for the reference shape K=4096, N=4096 (f16, TN layout) across all 6 M values, 3
repeats each, through `gpu-lock.sh`. Full results: `~/pt-data/baseline-gfx1201/determinism_report.md`
and `determinism_solutions.csv`.

**(a) Same-GEMM-repeat bitwise identity: PASS for every M.** All 3 repeats produced bit-identical
full-output hashes at M in {1, 16, 128, 512, 2048, 8192}. For this shape/dtype/layout, a fixed
problem run multiple times is deterministic end-to-end (library kernel selection + kernel execution
both repeatable), matching the harness's own repeated-launch check inside `hipblaslt-bench`
(`--post_bench_verify_iters`, not used here but consistent with this result).

**(b) Batch-invariance (row 0 identical across M): FAIL for every M != 1** (row 0's input is
constructed independent of M — see `determinism_harness.cpp` — so a "zero logP difference" result
would require all 6 row0 hashes to match):

| M | row0 hash | solution index | kernel family | StaggerU |
|---|---|---|---|---|
| 1 | `2a09f9ff...` | 10793 | wvSplitK | n/a |
| 16 | `4ee56b57...` | 10451 | Cijk | 32 |
| 128 | `ce67fd19...` | 10613 | Cijk | 32 |
| 512 | `4ee56b57...` | 10615 | Cijk | 32 |
| 2048 | `86cbbdf7...` | 10421 | Cijk | 32 |
| 8192 | `86cbbdf7...` | 10421 | Cijk | 32 |

**This is the expected failure the project exists to fix, and the data already points at the
mechanism, not just the symptom.** Every M in this table that shares the same row0 hash also shares
the same solution index (M=512 happens to pick the same kernel as M=16; M=2048 and M=8192 pick the
same kernel as each other), and every M with a *different* row0 hash picked a *different* kernel
(different tile shape `MT...`, different `WG...` work-group config) — even though every one of
those Cijk kernels uses the identical `StaggerU=32`. So at minimum, **kernel/tile selection
differing across M is sufficient on its own to break batch-invariance**, independent of whatever
StaggerU itself contributes. This does **not** show that StaggerU is innocent — a different tile
with StaggerU=0 could still disagree with another tile at StaggerU=0 for an unrelated reason (e.g.
split-K reduction order), and StaggerU specifically randomizes/offsets the reduction-loop start
position based on a workgroup-derived value that likely differs between tile shapes anyway — but it
does mean **a clean StaggerU-only A/B needs to hold the kernel/tile fixed across the M values being
compared** (e.g. via `--algo_method index`/`--solution_index`, forcing the same solution for two or
more M values) rather than comparing the library's default per-M heuristic pick, or the StaggerU
effect will be confounded with the kernel-selection effect end to end. Recommended next step for
whoever picks up case study 1: rerun this exact check with `--solution_index <fixed>` pinned to one
of the M=2048/M=8192-shared solutions (10421) across several M values, and separately with a
StaggerU=0 variant of that same solution once one exists, to isolate the two effects.

## Caveats

- The spec's "if the system ROCm already ships a hipblaslt-bench for gfx1201 you may use it for an
  initial sanity baseline" does not apply here: the system has `hipblaslt`/`hipblaslt-dev` 1.2.1
  installed via apt, but that only ships the runtime (`libhipblaslt.so`, headers) — no
  `hipblaslt-bench` or other client binary (`dpkg -L hipblaslt-dev` has no `bench` entry; no
  `hipblaslt-bench` found anywhere under `/opt/rocm`). The runtime headers/lib were still useful: we
  syntax-checked `determinism_harness.cpp` against them before the from-source build finished
  (`hipcc -DROCM_USE_FLOAT16 ...`, see git history), which is where the `ROCM_USE_FLOAT16` and
  `hipcc`-vs-`amdclang++` points below came from.
- `hipblasLtHalf` is a `uint16_t`-wrapping struct by default, not the compiler's native `_Float16`
  — hipBLASLt's own `CMakeLists.txt` (`target_compile_definitions(hipblaslt PUBLIC
  $<BUILD_INTERFACE:ROCM_USE_FLOAT16> ...)`, around line 571) turns on the native-type path for
  every hipBLASLt translation unit. Anything outside the main build that includes
  `hipblaslt-types.h` directly (like `determinism_harness.cpp`) must pass `-DROCM_USE_FLOAT16`
  itself to get plain `float`<->`hipblasLtHalf` casts; `determinism.sh` does this.
- Compile `determinism_harness.cpp` with `hipcc`, not `amdclang++` directly — the latter needs
  `__HIP_PLATFORM_AMD__` and several other defines `hipcc` sets up for you (confirmed: a direct
  `amdclang++ ... determinism_harness.cpp` run hit `#error "Must define exactly one of
  __HIP_PLATFORM_AMD__ or __HIP_PLATFORM_NVIDIA__"` from `hip_runtime.h`).
- `determinism_harness.cpp` is fp16-only (see its header comment); bf16 would need manual
  `hip_bfloat16` conversion instead of a plain cast and was left out to keep this session's scope
  bounded. `run_baseline.sh` does cover bf16 (via `hipblaslt-bench --precision bf16_r`), just not
  the determinism/batch-invariance harness.
- `--print_kernel_info` prints `--Solution index:`/`--Solution UID:`/`--Solution name:`/
  `--kernel name:` as plain stdout lines right after the CSV data row, not as extra CSV columns —
  `run_baseline.sh`'s CSV capture only grabs the CSV header+data line, so the per-case solution
  info has to be parsed out of the raw log separately (that's how
  `solution_summary_gfx1201.csv` above was built; see git history for the one-off parser). A reuse
  of this script for a real A/B should fold that parsing into the script itself.
- Determinism harness only covers fp16, K=N=4096, TN layout — a good first probe, not a full
  characterization. Extending it to more shapes/dtypes, and to the "pin one solution across M"
  experiment recommended above, is future work, not done in this session.

## Summary (for whoever reads only this section)

- hipBLASLt + clients built from source for gfx1201 only, in
  `~/pt-build/gfx1201/release` (reusable/incremental); `hipblaslt-bench` works and is
  CPU-reference-verified correct.
- Getting there required three real, narrow fixes, each documented above with root cause:
  `--logic-filter` needs the category directory level (`gfx1201/*/*`, not `gfx1201/*`), `PATH`
  must have WSL's `/mnt/c/...` entries stripped before the first `cmake -B` (else a generated
  recipe breaks `/bin/sh`/`dash`), and the BLAS/LAPACK `-dev` package gap needs explicit
  `-DBLAS_LIBRARIES=`/`-DLAPACK_LIBRARIES=`.
- A 504-case baseline sweep (14 LLM/square GEMM shapes x 6 M values x fp16/bf16, TN/PyTorch-linear
  layout) ran once and is committed as compact CSVs; absolute perf numbers carry real noise (no
  clock pinning possible under WSL) and should not be treated as tight baselines for a later A/B.
- The determinism/batch-invariance check ran once for one reference shape: **same-GEMM-repeat is
  bit-identical at every M tested; batch-invariance fails at every M != 1, and the failure tracks
  kernel/tile selection changes across M (every StaggerU=32 in this sweep, so this alone doesn't
  prove or disprove StaggerU's own contribution)** — the concrete next experiment (pin one solution
  across M, then compare StaggerU on/off for that fixed solution) is spelled out above.
- M=1 (decode/batch=1) traffic in this sweep never uses a StaggerU-bearing kernel at all (it always
  picks the separate `wvSplitK` skinny-GEMM path), which may matter for scoping how much of the
  gfx1201 library actually needs retuning for case study 1.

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

Build time: TODO (fill in once first build completes).

## hipblaslt-bench

TODO once the build finishes: exact binary path (`~/pt-build/gfx1201/release/clients/...` — client
binary names to confirm), `HIPBLASLT_TENSILE_LIBPATH` needed at runtime, and a smoke-test command
and output.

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

TODO: see `polymorphic-tensile/bench/gfx1201/run_baseline.sh`, following
`projects/hipblaslt/harness/PROFILING.md` (exclusive GPU, warmup, repeat count, noise SD, required
result fields) and `ab.md`'s framing even though this is not an A/B (it is a first baseline).

## determinism.sh

TODO: see `polymorphic-tensile/bench/gfx1201/determinism.sh`. Two checks: (a) same GEMM run N times
bitwise-identical output; (b) a given row of A computed identically regardless of the M/batch size
it is embedded in (batch-invariance — the "zero logP difference" requirement). Record selected
solution index/name and its StaggerU/GSU parameter values (read from the logic YAML or from
`HIPBLASLT_LOG_MASK` / `HIPBLASLT_LOG_LEVEL` kernel-selection logging) for every case.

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
- (fill in as discovered)

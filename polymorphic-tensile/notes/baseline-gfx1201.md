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
export PATH="$HOME/.local/bin:$PATH"   # pip --user invoke

# configure (gfx1201 only, host+device+clients, logic filtered to gfx1201, 8 build jobs)
cd projects/hipblaslt
cmake -B ~/pt-build/gfx1201/release -S . \
  "-DGPU_TARGETS=gfx1201" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_PREFIX_PATH="~/pt-build/gfx1201/deps/install" \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DMSGPACK_USE_BOOST=OFF \
  -DTENSILELITE_BUILD_PARALLEL_LEVEL=8 -DHIPBLASLT_ENABLE_YAML=OFF \
  -DTENSILELITE_LOGIC_FILTER=gfx1201/* -DTENSILELITE_ENABLE_ASM_COMMENTS=OFF \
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

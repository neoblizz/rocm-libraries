# Rechecking the product ranges

**December 17 update.** [Use the `-r9` host tips](codex-handoff9.md) for
the corrected grouped reference. The commands below also apply to those
exports. The original results below are historical. `tools/handoff_series.py:check_hint_fix`
verifies that every old → new host diff, including intermediate pairs, is
the same seven-line change to the grouped client test.

2026-12-16, local gfx1201, ROCm 7.2.0. **Correctness and build checks,
not new timings.** Commands below are Bash, starting in `polymorphic-tensile/`.
No private files needed for the first block. Use Python 3.10+.

```bash
git fetch origin
python3 tools/handoff_series.py
python3 tools/handoff_columns.py
python3 tools/test_handoff.py
```

`tools/handoff_series.py:check` binds each implementation/test pair to
its parent and to the old product-only before/after blob IDs, modes and
paths. There are no research files or merges in these product ranges.
The retired branch notes are in `db6dd744142:polymorphic-tensile/handoff/`.
The old `tools/codex_review_struct_limits4.py:102` and
`tools/codex_review_pub4.py:166` test historical ancestry, **not** these
replacement refs. Do not recreate a research parent to satisfy them.

## Which pattern snapshot to replay

`tools/test_handoff.py:PatternChecks` regenerates the native patterns in a
temporary directory, compares the previous IDs, lookup inputs and ledger
pairs, and checks evidence references and product links. The viewer uses
the updated [catalogue](handoff-index.md). Its qualification panels are
not new price functions, training examples or held-out forecasts.

`tools/graph_mag_patterns.py:manifest_sha` binds the **old ten** native
patterns. Do not refresh that digest to make a historical score accept
the new catalogue. The original output reproduced byte for byte with:

```bash
old=$(mktemp -d)
git -C .. archive db6dd744142 -- polymorphic-tensile/graph polymorphic-tensile/tools | tar -xC "$old"
(
  cd "$old/polymorphic-tensile"
  python3 -B tools/graph_mag_patterns.py --out "$old/replayed.json"
  cmp graph/eval/graph-mag-patterns.json "$old/replayed.json"
)
```

## Host checks

Use a **separate clean source export and build directory per pin**.
From a full clone, set `tip` to one of the pins below. The build needs
the component prerequisites, system BLAS/LAPACK and gtest. Device
generation is off; this checks the host patches, not a full library rebuild.

```bash
set -euo pipefail
pt=$PWD
tmp=$(mktemp -d)
mkdir "$tmp/src"
git -C .. archive "$tip" -- CMakeLists.txt CMakePresets.json cmake shared \
  projects/hipblas-common projects/hipblaslt ':(exclude)**/Tensile/Logic/asm_full/**' | tar -xC "$tmp/src"
project=$tmp/src/projects/hipblaslt
host=$tmp/handoff
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin" ROCM_PATH=/opt/rocm
blas=/usr/lib/x86_64-linux-gnu/blas/libblas.so.3
cmake -S "$project" -B "$host" -DGPU_TARGETS=gfx1201 -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DMSGPACK_USE_BOOST=OFF -DHIPBLASLT_ENABLE_YAML=OFF \
  -DHIPBLASLT_ENABLE_DEVICE=OFF -DHIPBLASLT_ENABLE_CLIENT=ON -DHIPBLASLT_ENABLE_ROCROLLER=OFF \
  -DHIPBLASLT_ENABLE_A2A_SDMA_CLIENTS=OFF -DHIPBLASLT_ENABLE_BLIS=OFF \
  '-DCMAKE_PREFIX_PATH=/opt/rocm;/opt/rocm/hcc;/opt/rocm/hip' -DCMAKE_MODULE_PATH=/opt/rocm/hip/cmake \
  -DCPACK_SET_DESTDIR=OFF -DCMAKE_INSTALL_PREFIX="$host/install" -DCPACK_PACKAGING_INSTALL_PREFIX=/opt/rocm \
  -DCMAKE_INSTALL_LIBDIR=lib -DROCM_PATH=/opt/rocm -DROCM_HOME=/opt/rocm \
  -DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ -DCMAKE_C_COMPILER=/opt/rocm/bin/amdclang \
  -DCMAKE_Fortran_COMPILER=/opt/rocm/llvm/bin/flang -DBLAS_LIBRARIES="$blas" \
  -DLAPACK_LIBRARIES="/usr/lib/x86_64-linux-gnu/lapack/liblapack.so.3;$blas"
cmake --build "$host" --parallel 4 --target tensilelite-host hipblaslt
size -A "$host/tensilelite/libtensilelite-host.so.1.0" | grep '^\.text '
```

| Product pin | Release `.text` bytes (host only) | Focused local result |
|---|---:|---|
| `3d1da8200b1` common column mode + reset | 4,746,568 | built; cap negative control |
| `5ecc792883c` E1g | 4,746,984 | built; 6/6 client tests; transpose negative control |
| `9640a3857e1` band cap | 4,747,240 | built; 31/31 CPU tests |
| `f64e8be3839` transpose | 4,748,536 | built; 31/31 CPU tests |

`nm -D --defined-only -C "$host/tensilelite/libtensilelite-host.so.1.0" | grep 'calculateAutoStaggerU('`
showed the four-parameter symbol on common and cap, **only** the new
five-parameter symbol on E1g and transpose. The default `bool` in
`tensilelite/include/Tensile/ContractionSolution.hpp:calculateAutoStaggerU`
does not protect prebuilt C++ callers. Rebuild or preserve the old overload
before adoption. This is not a claim of public C API symbol removal.

Cap and transpose: compile the actual `tensilelite/tests/ContractionSolutionCoverage_test.cpp`
from the export, using the `coverage` command in `tools/col_ring/build.sh`.

```bash
mkdir -p "$tmp/src/polymorphic-tensile/tools/col_ring"
cp tools/col_ring/build.sh "$tmp/src/polymorphic-tensile/tools/col_ring/"
COL_BUILD_ROOT="$tmp" COL_DATA_ROOT="$tmp" bash "$tmp/src/polymorphic-tensile/tools/col_ring/build.sh" coverage
LD_LIBRARY_PATH="$host/tensilelite:$host:/opt/rocm/lib" "$host/coverage"
```

Substituting only the **parent** host library via `LD_LIBRARY_PATH` failed
`SolutionHeuristics.ColumnBandUsesTwoStartsOnlyOnQualifiedLaunches` (cap)
and `MainKernelArguments.ShortColumnStaggerIsLocalToOneLaunch` (transpose),
respectively. The independent [swizzle check](../handoff/feature-enable-p3-cell38-dtv-swizzle.md)
is Python + targeted assembly, not a host patch.

## E1g client and column replay

Use the `5ecc792883c` build with `dev` set to the absolute path of the
**original full gfx1201** `Tensile/library/gfx1201` directory used for
`notes/uso-col-parity.md` (not a reduced logic build). Check
`rocm-smi --showuse` first and defer if busy. Here WSL did not report
utilization; no competing benchmark was visible, short locked batches only.

```bash
cmake --build "$host" --parallel 4 --target hipblaslt-test hipblaslt-test-tuning-store
lock=$pt/orchestration/gpu-lock.sh
libs=$host/library:$host/tensilelite:$host:/opt/rocm/lib
(
  cd "$host/clients"
  export LD_LIBRARY_PATH="$libs" HIPBLASLT_TENSILE_LIBPATH="$dev"
  "$lock" -w 5 ./hipblaslt-test '--gtest_filter=*UsoColumnOnlyKeepsTheShippedStartCount:*UsoGroupedColumnStaggerIgnoresMemberOrder:*UsoGroupedMixedModesTwoSidedDominates:GroupedMatmul.smoke_UsoExt*'
  "$lock" -w 5 ./hipblaslt-test-tuning-store
)
BUILD_DIR="$host" bench/gfx1201/build_uso_r2_gate_harness.sh -o "$tmp/gate"
mkdir "$tmp/columns"
tail -n+2 bench/gfx1201/results/uso_col_parity_cells_gfx1201.csv | tr -d '\r' |
while IFS=, read -r label atype btype dtype rows cols depth index; do
  sel=()
  if [ "$index" != -1 ]; then sel=(--solution "$index"); fi
  "$lock" -w 3 env -i PATH=/opt/rocm/bin:/usr/bin:/bin HOME="$HOME" LD_LIBRARY_PATH="$libs" \
    HIPBLASLT_TENSILE_LIBPATH="$dev" TENSILE_DB=0x8040 "$tmp/gate" "$rows" "$depth" "$cols" \
    --mode col --a-type "${atype%_r}" --b-type "${btype%_r}" --d-type "${dtype%_r}" --layout TN \
    --uso 2 "${sel[@]}" --fill wide --alpha 0.0009765625 --repeat 3 --audit-columns \
    >"$tmp/columns/$label" 2>"$tmp/columns/$label.err"
done
python3 tools/handoff_columns.py --logs "$tmp/columns" "$dev"
```

* `clients/tests/src/grouped_matmul_gtest.cpp:smoke_UsoExt*`: 2/2
  descriptor cases and 12/12 single restore cases discriminated; grouped
  state restored. `clients/tests/src/row_uniformity_gtest.cpp:UsoGrouped*`
  checks host decisions, not grouped GPU timing or grouped byte equality.
  Tuning store: 42 passed, one skipped (`NumericLocaleDoesNotChangeReadTiming`,
  no comma-decimal locale). The client and gates emitted the known
  `SharedSignalPool` two-signal warning on teardown. Not a leak clearance.
* `bench/gfx1201/uso_r2_gate_harness.cpp:main --audit-columns` compares
  **every byte** of each replicated column with column zero, not just hashes.
  `data/codex_handoff_columns_gfx1201.csv:2–31`: all 30 launches passed;
  `graph/edits/codex-handoff-qualification.json:measured_delta` records
  the binary and receipt digests. These are not claims about row equality,
  agreement with StaggerU-on, arbitrary inputs, or speed.
* `tools/handoff_columns.py:reference,log_rows` joins the original AB gate by
  cell, not line number, to the immutable `db6dd744142` inputs and words.
  Its seven UID/symbol bindings came from the archived AB kernel sidecar
  (`uso_col_parity_ab.kernels.csv`, 32 slots/cell). The new index, UID,
  kernel SHA-256, grid, words and full-D hash agree. `gate128` is a heuristic
  control that must actually select 10475. The raw paths and device dumps
  stay private; offline checks verify the receipts, **not** those original
  logs or the UID of every historical timing. Use `--logs` to check loaded
  paths, packets, summaries and full repeat count on a replay.

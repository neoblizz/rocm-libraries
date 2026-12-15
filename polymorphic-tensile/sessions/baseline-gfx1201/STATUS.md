# STATUS: baseline-gfx1201

## Phase
BUILD

## Done
- Read all required agent guidance: repo AGENTS.md, polymorphic-tensile/{README,AGENTS,CLAUDE}.md,
  notes/{compute,existing-agentic-flows}.md, projects/hipblaslt/{AGENTS,AGENTS_reference}.md,
  tensilelite/AGENTS.md, harness/{HARNESS,PROFILING,ab}.md.
- Confirmed environment: WSL Ubuntu 22.04, ROCm 7.2.0 at /opt/rocm, GPU gfx1201 (RX 9070 XT) visible
  to rocminfo via /dev/dxg (WSL paravirt — no /dev/kfd, and `rocm-smi` fails with "Driver not
  initialized (amdgpu not found in modules)" under WSL; this is expected, not a fault. Using
  process-based busy checks instead of rocm-smi --showuse for the gpu-lock precheck; see notes.
- `invoke` was not installed; installed to user site with `pip3 install --user invoke` (no sudo,
  no system changes). CMake raw-build path (CONTRIBUTING.md) confirmed as a fallback and for mapping
  `--logic-filter` -> `-DTENSILELITE_LOGIC_FILTER=`.
- Build directory: ~/pt-build/gfx1201 (outside worktree, reusable/incremental), via
  `invoke build --build-dir ~/pt-build/gfx1201`.
- Two other pt- sessions (pt-param-graph, pt-staggeru) are running concurrently on this shared
  workstation; observed external unrelated heavy CPU load too (load avg ~21 on 48 cores from
  unrelated "demigod" builds). Chose --jobs 8 (not half of 48) to be conservative; will revisit if
  the machine is quieter.
- No ccache available on the box; proceeding without it (noted as a caveat).

## Next
- `invoke build -i` (install-deps) hung on a sudo password prompt (no TTY) — do not use `-i`
  unattended. Found no `-dev` package for BLAS/LAPACK either (runtime-only `libblas3`/`liblapack3`,
  no sudo to add `-dev`), which made `find_package(LAPACK REQUIRED)` fail for `--clients`.
  Worked around by configuring with cmake directly (same flags `invoke build` would generate, copied
  from its printed "cmake command:" line) plus explicit `-DBLAS_LIBRARIES=`/`-DLAPACK_LIBRARIES=`
  pointing at `/usr/lib/x86_64-linux-gnu/{blas,lapack}/lib{blas,lapack}.so.3`. Configure succeeded;
  build (`cmake --build ~/pt-build/gfx1201/release --parallel 8`) launched in background, log at
  `~/pt-logs/baseline-gfx1201-build2.log`. Full details in notes/baseline-gfx1201.md.
- Once built: locate/run hipblaslt-bench; write run_baseline.sh and determinism.sh per spec; run once
  through gpu-lock.sh; write notes/baseline-gfx1201.md (skeleton already committed, fill in TODOs).
- `notes/staggeru.md` (mentioned in the spec's addendum for "experiment requests") does not exist in
  this worktree yet — presumably owned by the concurrent pt-staggeru session. Will check again
  before declaring DONE.

- While the build runs (CPU-only, no GPU lock held), wrote (not yet run, build not finished):
  - `polymorphic-tensile/bench/gfx1201/shapes.sh`: shared shape table (LLM decoder-block
    projections for Llama-3-8B/70B, Qwen2.5-7B, plus 2 square references).
  - `polymorphic-tensile/bench/gfx1201/run_baseline.sh`: drives `hipblaslt-bench` per
    shape/M/dtype/layout/repeat, following PROFILING.md fields where applicable (records
    commit, bench binary, iters/cold_iters, repeats; clocks explicitly marked "not pinned, no
    rocm-smi under WSL"). Derived and documented the TN layout <-> PyTorch `nn.Linear` mapping
    analytically from hipBLASLt's column-major semantics (see notes/baseline-gfx1201.md "Layout
    mapping"); NN/NT are available via `-l` for coverage but TN is the one that reproduces
    `F.linear` bit-for-bit.
  - `polymorphic-tensile/bench/gfx1201/determinism_harness.cpp` +
    `polymorphic-tensile/bench/gfx1201/determinism.sh`: `hipblaslt-bench` has no option to dump
    the raw output buffer, so per the spec's documented fallback this is a small hipBLASLt C-API
    program (fp16 only for now) that hashes (FNV-1a) the full output and "row 0" of the output,
    where row 0's input is constructed independent of M. `determinism.sh` compiles it against the
    build tree and runs: (a) N repeats per M, compare full-output hash (run-to-run determinism),
    (b) row-0 hash across all M (batch-invariance / "zero logP difference"), and records the
    selected solution index/name/kernel name per M.
  - None of these have been executed yet — build is still in progress (rocRoller, ~60% at last
    check); will run once `hipblaslt-bench` and `libhipblaslt.so` exist.

## Blockers
None yet. Build is the long pole; rocRoller (a large dependency, also used by gfx942/gfx950, not
just gfx1201) is a significant fraction of the build time even with `--logic-filter gfx1201/*`
restricting TensileLite's own logic generation.

- Verified `determinism_harness.cpp` compiles (object-file syntax check, `hipcc -DROCM_USE_FLOAT16`,
  against system ROCm 7.2 headers, before the from-source libhipblaslt.so existed to link against).
  Found and fixed two issues this way: needs `hipcc` (not raw `amdclang++`) and
  `-DROCM_USE_FLOAT16` (hipblaslt's own CMakeLists.txt sets this for its own TUs; without it
  `hipblasLtHalf` is a `uint16_t`-wrapping struct, not the native `_Float16`, and plain
  float<->half casts don't compile). Also found the system apt `hipblaslt-dev` package ships no
  `hipblaslt-bench`/client binaries at all (runtime only) — the spec's "use the system
  hipblaslt-bench for an initial sanity baseline" fallback does not apply on this box; noted in
  notes/baseline-gfx1201.md caveats.
- Build is slow: rocRoller (a large C++ library, shared with gfx942/gfx950, not specific to
  gfx1201) is most of the wall-clock time so far. At the last two checks it moved from ~60% to
  ~67% over about 20 minutes of wall-clock (shared machine, --jobs 8). TensileLite's own
  gfx1201-only logic generation (the actual --logic-filter payoff) has not started yet as of this
  update.

- **Build failed at 67%** (after rocRoller finished) with `No files found in .../library`, from
  TensileLite's library-logic `--check-all` validator. Root cause: `--logic-filter gfx1201/*` is
  wrong — logic YAML is two directory levels under `asm_full/<arch>/<category>/*.yaml`
  (categories: Equality/GridBased/Origami/Range for gfx1201), so a one-level filter matches nothing
  for the validator's glob (confirmed with a one-off `python3 -c "Path('library').glob(...)"`,
  162 vs 0 matches). Fixed to `gfx1201/*/*` (full derivation and the "why this nearly silently
  built an empty device library instead of erroring" story in
  notes/baseline-gfx1201.md's "`--logic-filter` needs a two-level glob" section — worth a second
  read before any other gfx1201-filtered build in this project). Reconfigured and resumed the
  build; it reused the already-built rocRoller/stinkytofu/origami objects and jumped straight to
  62% within seconds. Running again as of this update.

- **Build failed a third time** (after the TensileLite device-library write succeeded, 13123
  kernels) with `/bin/sh: 1: Syntax error: "(" unexpected` building `device-library/extops`.
  Root cause: this WSL shell's inherited `PATH` has Windows-interop entries like
  `/mnt/c/Program Files (x86)/...` (parens not escaped), which CMake bakes verbatim into a
  generated Makefile recipe; `/bin/sh` here is `dash`, which chokes on the bare `(`. Fixed by
  stripping all `/mnt/c/*` entries from `PATH` and reconfiguring (full derivation in
  notes/baseline-gfx1201.md's "WSL PATH must be sanitized before configuring" section — needed
  again for any future reconfigure in this environment). Rebuild resumed and reused essentially
  everything already built (rocRoller, TensileLite's gfx1201 kernels from cache) — jumped straight
  to 70% building the main `hipblaslt` library target within ~15s.
- Also fixed two `set -e`/`pipefail` bugs in `run_baseline.sh`/`determinism.sh`: a
  `var=$(cmd | grep -m1 pattern)` assignment with no match exits 1 and (verified empirically) kills
  the whole script under `set -e`, not just that iteration. Added `|| true` guards.

## Blockers
None yet. Build is the long pole; rocRoller (a large dependency, also used by gfx942/gfx950, not
just gfx1201) is a significant fraction of the build time even with a correct
`--logic-filter gfx1201/*/*` restricting TensileLite's own logic generation. Two real (if narrow)
bugs found and fixed so far in getting this far: the logic-filter depth, and the WSL-PATH-into-dash
issue — both documented in notes/baseline-gfx1201.md in case gfx950/gfx942 sessions on different
hosts hit variants of either.

## Last-updated
2026-12-15T12:30:00-00:00

Summary: Setup/research complete; source build of hipBLASLt+clients for gfx1201 hit a real bug in
our first `--logic-filter` value (one level too shallow, see Done section) that would have silently
produced a near-empty device library; fixed to `gfx1201/*/*`, documented, and the build is running
again (reusing already-built rocRoller etc., ~62%+ now). run_baseline.sh,
determinism.sh/determinism_harness.cpp (compile-verified against system headers), and shapes.sh are
written and committed (PyTorch-linear TN-layout mapping derived and documented) but not yet executed
against the real build. Next: once hipblaslt-bench/libhipblaslt.so exist, run a quick bench smoke
test, then run_baseline.sh and determinism.sh once each through gpu-lock.sh, then fill in
notes/baseline-gfx1201.md TODOs.

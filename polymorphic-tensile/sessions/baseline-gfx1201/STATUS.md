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

## Blockers
None yet.

## Last-updated
2026-12-15T11:05:00-00:00

Summary: Setup/research complete; source build of hipBLASLt+clients for gfx1201 (logic-filtered,
BLAS/LAPACK dev-package workaround applied) is running in the background into ~/pt-build/gfx1201.
GPU present (gfx1201 via rocminfo/WSL /dev/dxg; rocm-smi unusable under WSL, using process checks
instead). Shared machine busy (2 other pt- sessions + unrelated heavy builds); using --jobs 8. Next:
await build, then hipblaslt-bench smoke test, run_baseline.sh, determinism.sh, fill in notes.

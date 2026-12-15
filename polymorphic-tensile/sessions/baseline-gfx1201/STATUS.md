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
- Kick off `invoke build -ca gfx1201 -c -i --build-dir ~/pt-build/gfx1201 -j 8 -f 'gfx1201/*'` (host +
  device libs + clients, gfx1201 only, install deps first time).
- Once built: locate/run hipblaslt-bench; write run_baseline.sh and determinism.sh per spec; run once
  through gpu-lock.sh; write notes/baseline-gfx1201.md.

## Blockers
None yet.

## Last-updated
2026-12-15T10:52:00-00:00

Summary: Setup/research complete, starting incremental source build of hipBLASLt+clients for gfx1201
into ~/pt-build/gfx1201 via `invoke build`. GPU present (gfx1201, rocminfo-only, no rocm-smi under
WSL). Shared machine is busy (other pt- sessions + unrelated heavy builds); using --jobs 8. Next:
build, then hipblaslt-bench, run_baseline.sh, determinism.sh, notes.

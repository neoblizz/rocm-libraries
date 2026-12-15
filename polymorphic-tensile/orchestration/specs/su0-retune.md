# Spec: su0-retune (measured StaggerU=0 retune of gfx1201; phase 2, case study 1)

## Objective
Produce a candidate gfx1201 library in which every shipped entry has StaggerU=0 (StaggerUStride/Mapping 0) with no
performance regression beyond measurement noise, spending GPU time only where the analysis says it can matter. Phase 1
(notes/staggeru.md) classified the shipped gfx1201 size entries: Class 0 = stagger already clamped to nothing (26.2%,
provable no-op), Class 1 = origami refuses to stagger (30.6%, model-based), Classes 2/3 = origami wants some stagger or
disagrees with the shipped triple (the rest, ~51%). The remaining uncertainty is whether the analytical exclusions are
right and what the best replacement is for entries that really benefit from stagger.

## Read first (phase-1 results are merged into this branch)
- polymorphic-tensile/notes/staggeru.md (esp. sections 0, 3, 4.5, 4.6, 6, 8 = experiments E0-E4) and tools/staggeru_*.py
- polymorphic-tensile/notes/baseline-gfx1201.md (build recipe, bench layout mapping, determinism findings) and bench/gfx1201/*
- polymorphic-tensile/notes/param-graph.md (sections 5, 7) and tools/param_graph_query.py; graph/param-graph.json
- projects/hipblaslt/harness/{HARNESS.md,ab.md,PROFILING.md}; shared/origami

## Tasks (in order; checkpoint after each)
0. Verify the phase-1 headline independently, because the whole plan leans on it: "StaggerU is a runtime kernel
   argument, SU=0 changes no assembly." (a) Generate the kernels for two solutions that differ only in
   StaggerU/StaggerUStride/StaggerUMapping (CPU only, TensileLite generator; also follow shared/stinkytofu/harness
   compare.md for the CPU assembly diff) and diff the assembly / code objects. (b) Confirm on hardware that
   TENSILE_FIXED_STAGGERU / TENSILE_DISABLE_STAGGERU change behavior with no rebuild (experiment E3 control).
   If the claim is false in any way, say so first in STATUS.md and replan the rest around the true cause.
1. Run E1 and E3 from notes/staggeru.md section 8 (premise + camping mechanism, long-K boundary at numMT_K 64,
   stride-shift sweep, Class-0 null controls). Short batches under the GPU lock. Record results in
   polymorphic-tensile/notes/su0-retune.md.
2. Run E2 (A/B of the whole library via TENSILE_DISABLE_STAGGERU=1 on data/benchset_gfx1201.csv, 550 shapes, plus a
   small Class-0 null-control set). Produce per-class and per-stratum deltas against the noise floor. This is an upper
   bound on the regression of "same solution, no stagger".
3. For strata where SU=0 regresses beyond noise, search for compensation with the minimal number of measurements:
   rank candidate replacement solutions with origami and the param graph (same logic file entries that already have
   SU=0, WorkGroupMapping, tile shape, prefetch), then measure only the top few candidates per stratum. Keep a
   running count of GPU benchmark runs versus a brute-force re-tune of the same entries (the project's key metric).
4. Build the candidate: tools/su0_convert.py deterministically converts the shipped gfx1201 logic to SU=0 and applies
   the selected replacements from a compact decisions table (committed as data/su0_decisions_gfx1201.csv). Commit the
   actual YAML diff only if it is compact (< 5 MB); otherwise commit the script plus decisions so it is reproducible.
   Rebuild the gfx1201 library with it in your own build dir (E4) and fairpair-A/B it against the shipped library on the
   benchmark set and on the baseline LLM set (bench/gfx1201/run_baseline.sh). Check nothing appears/disappears in the
   built kernel list.
5. Write the final report in notes/su0-retune.md: verified-vs-hypothesis list, per-class results, benchmark count vs
   brute force, final candidate perf delta (geomean + worst-case + fraction within noise), what could not be settled.
   Be truthful; if the evidence says removal costs performance that cannot be recovered, say so and quantify it.

## Deliverables
notes/su0-retune.md, tools/su0_convert.py, data/su0_decisions_gfx1201.csv, scripts for each experiment under
bench/gfx1201/ (resumable), compact result CSVs, and a Proposed-changes section with the exact logic changes.

## Done criteria
Tasks 0-5 complete or explicitly blocked with reasons; everything committed and pushed to pt/su0-retune;
STATUS.md with the canonical line "Phase: DONE".

## GPU etiquette (this phase has several sessions sharing one RX 9070 XT)
- Every GPU command goes through polymorphic-tensile/orchestration/gpu-lock.sh. Hold the lock for one short batch at a
  time (<= ~10 min), never across a whole sweep; release it between batches so the other session can interleave.
  Write sweeps as resumable scripts (skip rows already in the output CSV) so lock hand-offs lose nothing.
- Before a batch, run polymorphic-tensile/bench/gfx1201/gpu_busy_check.sh. The WSL GPU has no clock pinning and no
  rocm-smi: noise is real. Use ABBA interleaving, >= 3 repeats, and measure the noise floor first (same arm vs itself);
  report deltas relative to that floor and never claim a regression or win inside it.
- Reuse the baseline build in ~/pt-build/gfx1201/release (read-only for benchmarking). If you must rebuild with
  modified logic, use your own build directory (~/pt-build/<your-name>) following notes/baseline-gfx1201.md
  (sanitize PATH, logic filter with the category level, BLAS/LAPACK flags, ~8 jobs) and never modify the shared one.
- Raw data goes to ~/pt-data/@NAME@/ ; commit only compact summaries (< 5 MB).

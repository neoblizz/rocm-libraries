# Spec: uniform-summation-order (QUEUED; launch only when the GPU is idle or su0-retune is DONE)

## Objective
Phase 1 (notes/param-graph.md sections 5.2/5.3, line ~677) found that the problem-level flag
problem.getParams().uniformSummationOrder() already forces StaggerU / StaggerUStride / StaggerUMapping to 0 at dispatch,
so a no-generator-change A/B exists. Establish what that flag does exactly and what it costs on gfx1201, as an
alternative or complement to rewriting the logic with StaggerU=0.

## Read first (phase-1 results are merged into this branch)
- polymorphic-tensile/notes/staggeru.md (esp. sections 0, 3, 4.5, 4.6, 6, 8 = experiments E0-E4) and tools/staggeru_*.py
- polymorphic-tensile/notes/baseline-gfx1201.md (build recipe, bench layout mapping, determinism findings) and bench/gfx1201/*
- polymorphic-tensile/notes/param-graph.md (sections 5, 7) and tools/param_graph_query.py; graph/param-graph.json
- projects/hipblaslt/harness/{HARNESS.md,ab.md,PROFILING.md}; shared/origami

## Tasks
1. Find every use of uniformSummationOrder (host API, hipblaslt-bench flag or matmul-desc attribute, TensileLite
   ProblemType/params, solution validity). Cite file:line. Does it also restrict solution selection (e.g. rejecting
   GSU>1, Stream-K) or only zero the stagger? Is it reachable from hipblaslt-bench / the PyTorch-visible API?
2. Compare against TENSILE_DISABLE_STAGGERU=1 (same effect? same bits?) and against pt/su0-retune results, if available
   (notes/su0-retune.md, if merged or readable on the branch pt/su0-retune via git show).
3. A/B on data/benchset_gfx1201.csv and the baseline LLM shapes (run_baseline.sh): perf deltas vs noise floor; bitwise
   checks that the flag removes the shape/solution dependence phase 1 described (row/column uniformity,
   clients/tests/src/row_uniformity_gtest.cpp).
4. Write notes/uniform-summation-order.md: semantics, reachability from user-facing APIs, perf cost, relation to the
   su0 library change and to batch invariance, recommendation.

## Done criteria
Tasks 1-4 done; pushed to pt/uniform-summation-order; STATUS.md with the canonical line "Phase: DONE".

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

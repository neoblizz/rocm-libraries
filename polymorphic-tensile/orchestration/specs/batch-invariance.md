# Spec: batch-invariance (deterministic kernel selection policy on gfx1201; phase 2)

## Objective
The RL use case needs batch invariance ("zero logP difference"): the output row for a given input must be bitwise
identical regardless of how many other rows (M, the token/batch dimension) share the GEMM. Phase 1 found: repeats of
the same GEMM are bit-identical; but batch invariance fails at every M != 1 in the reference sweep, and the failures
track the library picking a different kernel/tile per M. M=1 always takes the separate wvSplitK skinny path. StaggerU
is run-to-run deterministic (notes/staggeru.md section 2) but its stagger depends on workgroup id, so it may break
invariance even for a fixed solution. Characterize exactly what makes the result M-dependent, and prototype a selection
policy that is M-invariant per (N, K) and measure its performance cost on gfx1201.

## Read first (phase-1 results are merged into this branch)
- polymorphic-tensile/notes/staggeru.md (esp. sections 0, 3, 4.5, 4.6, 6, 8 = experiments E0-E4) and tools/staggeru_*.py
- polymorphic-tensile/notes/baseline-gfx1201.md (build recipe, bench layout mapping, determinism findings) and bench/gfx1201/*
- polymorphic-tensile/notes/param-graph.md (sections 5, 7) and tools/param_graph_query.py; graph/param-graph.json
- projects/hipblaslt/harness/{HARNESS.md,ab.md,PROFILING.md}; shared/origami

## Hypotheses to test (mark each verified / refuted with data)
H1. For a FIXED solution, row r's bits do not depend on M if the K-summation order for that row does not depend on M.
    The order is determined by (DepthU, MatrixInstruction K-width/accumulation pattern, GSU/GlobalAccumulation, PLR/
    unroll structure, LdsPad-independent) and, with stagger, by the workgroup id. Test with --solution_index pinned across
    several M, with and without TENSILE_DISABLE_STAGGERU=1.
H2. Two DIFFERENT solutions (different macro-tile in M/N, e.g. MT64x64 vs MT128x128) produce identical row bits if they share a
    "summation-order signature" (same DepthU, same MI shape, GSU=1, stagger off, same epilogue conversion). Find
    which parameters actually enter the signature by experiment, using the parameter graph (graph/param-graph.json) to
    pick candidate pairs systematically instead of by hand. Express the result as a concrete signature function.
H3. Split-K / GSU>1 and Stream-K variants are excluded from any invariant policy (atomics / reduction order); verify
    which shipped solutions for the baseline LLM shapes fall in each group.
H4. wvSplitK (M=1 path) has a different reduction order, so invariance between M=1 and M>1 requires either disabling
    it or choosing Cijk solutions of a matching signature for M=1; quantify the perf cost of that on gfx1201.

## Tasks (checkpoint after each)
1. Reproduce phase-1 determinism results with bench/gfx1201/determinism.sh (short, via gpu-lock) and extend the harness
   to take a pinned solution index and to emit per-row hashes for rows 0..k, so invariance is checked for several rows
   and several tile positions, not just row 0.
2. Run H1 (pinned solution, many M, stagger on/off), then H2 (pairs of solutions), then H3/H4. Keep every experiment
   resumable and under the GPU lock in short batches. Record the signature function and evidence in
   polymorphic-tensile/notes/batch-invariance.md.
3. Policy prototype, CPU-side analysis first: for each (N, K) of the baseline LLM shape set (bench/gfx1201/shapes.sh) and
   M in {1,16,128,512,2048,8192} (extend with odd M such as 3, 17, 100, 1000), enumerate shipped solutions valid for all
   M that share one signature; the policy picks one per (N, K) (and says how it handles M=1). Implement the selection as
   a script producing a table, and make hipblaslt-bench able to apply it (solution index per M).
4. Measure: perf of the policy's choice vs the library default per (N, K, M) with ABBA, noise floor, and report the
   cost distribution (geomean, worst case, by M bucket). Verify invariance end-to-end for the policy picks. Evaluate
   whether the cost is small enough that a "deterministic mode" selection is practical, and what it would take to
   implement inside hipBLASLt (where the heuristic lives, e.g. the origami/gemm selection code path; cite file:line).
5. Final report in notes/batch-invariance.md: verified-vs-hypothesis list, the signature, policy, perf cost, how
   StaggerU removal (the sibling pt-su0-retune session) interacts with it, open questions. Truthful about negatives.

## Deliverables
notes/batch-invariance.md, scripts under bench/gfx1201/ (extended determinism harness, policy table generator, A/B
runner), compact result CSVs, policy table for the baseline shape set.

## Done criteria
Hypotheses H1-H4 each resolved or blocked with reasons; policy prototype measured; everything committed and pushed to
pt/batch-invariance; STATUS.md with the canonical line "Phase: DONE".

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

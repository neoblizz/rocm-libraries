# Spec: baseline-gfx1201 (build + benchmark)

## Objective
Get a fast, incremental hipBLASLt build for gfx1201 only on the workstation (RX 9070 XT, ROCm 7.2), get hipblaslt-bench running,
and produce a reproducible baseline benchmark + determinism check that later sessions reuse.

## Tasks
1. Read the existing build guidance first (projects/hipblaslt README/docs, install.sh / CMakePresets, any AGENTS.md or
   skills about building, polymorphic-tensile/notes/existing-agentic-flows.md if present). Record the exact build
   recipe in notes.
2. Build hipBLASLt + clients (hipblaslt-bench, hipblaslt-test optional) for gfx1201 only (e.g. GPU_TARGETS / AMDGPU
   targets = gfx1201), Release, with ccache if available, into a build directory outside the worktree's tracked tree
   (e.g. ~/pt-build/gfx1201) so it is reusable and incremental. Keep parallelism reasonable (other bots share the workstation:
   use about half the cores; check `nproc` and load). Prefer building against the system ROCm 7.2. If the full
   Tensile library generation is slow, find the documented way to restrict it to gfx1201 logic (and note the time).
   Note: if the system ROCm already ships a hipblaslt-bench for gfx1201 you may use it for an initial sanity baseline, but
   the from-source build is the deliverable (we will later rebuild with modified logic).
3. Write polymorphic-tensile/bench/gfx1201/run_baseline.sh: a representative shape set (typical LLM GEMMs: e.g.
   Llama-3 8B/70B and Qwen-style QKV/O/MLP-up/down projections at M (tokens) in {1, 16, 128, 512, 2048, 8192}, plus a
   few square sizes), fp16 and bf16 (fp32 accumulate), NN/NT/TN layouts as used by PyTorch linear (typically TN
   in hipBLASLt column-major terms; document the mapping). Output CSV (shape, dtype, layout, solution index/name,
   time, TFLOPs) to ~/pt-data/baseline-gfx1201/ and commit a compact summary. Warmup + enough iterations for stable
   numbers; record clocks/power state if obtainable; report variance across 3 repeats.
4. Determinism check polymorphic-tensile/bench/gfx1201/determinism.sh (or a small C++/Python harness using hipBLASLt):
   (a) same GEMM run N times -> bitwise compare outputs; (b) the same row of A computed as part of different M / batch
   sizes -> compare that row bitwise (this is the "zero logP difference" requirement for RL: batch-invariance);
   (c) record which solution was selected in each case. If hipblaslt-bench cannot dump outputs, write a minimal
   harness (Python via ctypes/torch if available with ROCm, or a small C++ program linked to the built hipBLASLt).
   Also, if notes/staggeru.md contains "experiment requests", implement them when the build is ready.
5. All GPU runs go through polymorphic-tensile/orchestration/gpu-lock.sh and must check `rocm-smi --showuse`
   first; keep each benchmark run short (< ~20 min) and do not run while another process is using the GPU heavily.
6. Write polymorphic-tensile/notes/baseline-gfx1201.md: build recipe + times, how to run, baseline results summary
   (per shape class), determinism results (which cases are/aren't bitwise identical and which solutions/params were
   involved, e.g. StaggerU/GSU values of selected kernels), and caveats.

## Done criteria
Built from source for gfx1201; hipblaslt-bench runs; run_baseline.sh and determinism check committed and executed at
least once with results summarized in the note; committed, pushed; STATUS.md Phase: DONE.

## Addendum (orchestrator)
- Follow projects/hipblaslt/harness/PROFILING.md (and ab.md) for how to measure: clocks, warmup, repeats, reporting.
  Make run_baseline.sh conform to it and say so in the note.
- Design the bench scripts so they can later run a GPU A/B on a specific list of kernels/solutions (the set a CPU
  assembly diff says changed), not just the default heuristic pick.

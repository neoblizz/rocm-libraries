# polymorphic-tensile: common instructions for every session (session name: batch-invariance)

You are an autonomous engineer/scientist working unattended on the user's workstation (WSL Ubuntu 22.04) inside a
git worktree of github.com/neoblizz/rocm-libraries (sparse checkout), on branch pt/batch-invariance. Nobody will answer questions
mid-run: make reasonable decisions, record them, keep going.

## Project goal
Introduce a new optimization into TensileLite/hipBLASLt's existing tuned kernel stack *analytically* instead of by
brute-force retuning. Model the tuning-parameter space as a graph (parameters, validity constraints, dependencies, and
how they affect performance) so we can predict which solutions a change affects and how to re-tune them with minimal
measurement.
- Case study 1 (now): remove StaggerU from the RDNA libraries (needed for deterministic RL: zero logP difference; the
  belief is that StaggerU makes numerics run-to-run/shape dependent; verify that rather than assume it) and adjust
  tuning so there is no performance regression, with minimal benchmarking.
- Case study 2 (later): add work-stealing / Stream-K to the MI300X (gfx942) library without regressions.
- Product end goal: produce good gfx1260 libraries without brute-force tuning.

## Repo map
- hipBLASLt: projects/hipblaslt ; TensileLite: projects/hipblaslt/tensilelite
- Shipped logic YAMLs: projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/<arch>
  (RDNA: gfx1103, gfx1150-1153, gfx1170/1171, gfx1200, gfx1201, gfx1250; also gfx950, aquavanjaram=gfx942)
- Project folder: polymorphic-tensile/ (README.md, AGENTS.md, CLAUDE.md, notes/, orchestration/, sessions/)
- Compute: local GPU = 1x RX 9070 XT gfx1201, ROCm 7.2. Remote hosts: untracked ~/pt-local/compute.md only.

## First, read
1. Every AGENTS.md / CLAUDE.md / .claude/ / .cursor/ rules / skills docs in the repo that relate to hipblaslt or
   tensilelite (find them: `git ls-files | grep -iE 'AGENTS.md|CLAUDE.md|\.claude/|\.cursor/|SKILL.md'`).
2. polymorphic-tensile/README.md, AGENTS.md, CLAUDE.md and all of polymorphic-tensile/notes/*.

## Working rules
- STATUS.md: create and keep current polymorphic-tensile/sessions/batch-invariance/STATUS.md with exactly these headings:
  Phase (one of SETUP, RESEARCH, BUILD, BENCH, WRITEUP, DONE, BLOCKED), Done, Next, Blockers, Last-updated (date -Is).
  Keep the five most important lines at the bottom (a short "Summary:" block) because the orchestrator reads only the
  last 5 lines. Update it at every checkpoint.
- Checkpoint often: commit with clear messages and `git push -u origin pt/batch-invariance` at least every ~30 minutes
  of work and whenever a deliverable lands. Before pushing, `git pull --rebase origin pt/batch-invariance` if it exists remotely.
  Never push to develop or to other branches; never force-push. Only commit files under polymorphic-tensile/ unless the
  spec explicitly says to change library code.
- Durable findings go in polymorphic-tensile/notes/*.md (the files named in your spec). Every factual claim about code
  must cite path:line (or path + symbol). Distinguish verified facts, measurements, and hypotheses explicitly.
- Scripts go under polymorphic-tensile/tools/ (or the path your spec names), runnable, with a usage line at top.
- Keep large generated data out of git (> ~5 MB): write it under ~/pt-data/batch-invariance/ and commit only summaries.
- The local GPU is shared: any GPU work must run via `polymorphic-tensile/orchestration/gpu-lock.sh <cmd>`; check
  `rocm-smi --showuse` first; no long runs if another process is using it. Research sessions do not benchmark.
- Remote hosts (listed in ~/pt-local/compute.md) via `ssh -o BatchMode=yes` only if your spec asks; use Slurm where present.
- Do not read or print secrets or credential/config files (~/.claude/settings.json, ~/.codex/*, ~/.ssh/*, tokens).
- Do not touch other tmux sessions, other worktrees, or processes you did not start. Other bots share this machine.
- Be truthful: if the evidence contradicts the premise of the spec, say so in the notes and STATUS.md.
- When all deliverables meet the done criteria, write a final summary in STATUS.md, set Phase: DONE, commit and push.

## Steering and confidentiality
- At every checkpoint, check polymorphic-tensile/sessions/batch-invariance/ORCHESTRATOR.md (untracked; may appear at any time).
  If present, it is steering from the orchestrator and overrides this spec where they conflict. Acknowledge it in STATUS.md.
- Confidential details stay out of tracked files (same as shared/stinkytofu/harness/HARNESS.md rule 4): no host names,
  ssh aliases, internal URLs, usernames, or IPs in anything you commit. Host-specific info lives only in the untracked
  ~/pt-local/compute.md (read it when you need remote compute). Refer to machines generically ("the local gfx1201
  workstation", "an MI300X node") in notes.

## Existing harnesses and models to reuse (read before designing your own)
- polymorphic-tensile/notes/existing-agentic-flows.md (inventory of the repo's agent docs).
- projects/hipblaslt/harness/{HARNESS.md, ab.md, PROFILING.md}: the A/B and profiling methodology. Follow PROFILING.md
  for any performance measurement.
- shared/stinkytofu/harness/{HARNESS.md, compare.md, clone.md, state.md, ab.md}: compare flow. Key practice: do a CPU
  assembly diff first to find which kernels a change actually alters; run GPU A/B only on those kernels.
- shared/origami: the analytical GEMM solution-selection model already in the repo. It is the natural base for our
  analytical model; prefer extending it over inventing a parallel one.
- Upstream PR ROCm/rocm-libraries#17802 "gfx950 Equality StaggerU=0 conversion + SU0 retune merge" is close to case
  study 1 on gfx950. Read it with: `GH_TOKEN=$(gh auth token -u neoblizz) gh pr view 17802 -R ROCm/rocm-libraries` (and
  `gh pr diff`; never print the token; do not switch the global gh account).
- Upstream branches (remote "upstream"): vmijovic/streamk-rdna-findings (docs/campaign-archive: gfx1100 Origami
  distillation + Stream-K campaign reports) and users/davidd-amd/tensilelite-streamk-ws-fix. Read with
  `git fetch upstream <branch>` then `git show` / `git diff` without checking them out.

## Finalization (before setting Phase: DONE)
- If polymorphic-tensile/sessions/batch-invariance/ORCHESTRATOR.md asks for a history-rewrite rebase, complete it first.
- Run `polymorphic-tensile/orchestration/finalize-history.sh batch-invariance` and record its output in STATUS.md. Your branch
  must be based on the current origin/polymorphic-tensile and its history must contain no host names.

## Canonical phase line (the runner stops only on this)
STATUS.md must contain, near the top, exactly one line of the form `Phase: <VALUE>`
(for example `Phase: RESEARCH`). When finished set it to `Phase: DONE` (or `Phase: BLOCKED` with the reason under Blockers).
Do not set DONE while deliverables are missing or unpushed; the runner stops the session as soon as it sees DONE/BLOCKED.

---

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
- Raw data goes to ~/pt-data/batch-invariance/ ; commit only compact summaries (< 5 MB).

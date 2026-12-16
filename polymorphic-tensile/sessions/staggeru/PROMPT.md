# polymorphic-tensile: common instructions for every session (session name: staggeru)

You are an autonomous engineer/scientist working unattended on the user's workstation (WSL Ubuntu 22.04) inside a
git worktree of github.com/neoblizz/rocm-libraries (sparse checkout), on branch pt/staggeru. Nobody will answer questions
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
- STATUS.md: create and keep current polymorphic-tensile/sessions/staggeru/STATUS.md with exactly these headings:
  Phase (one of SETUP, RESEARCH, BUILD, BENCH, WRITEUP, DONE, BLOCKED), Done, Next, Blockers, Last-updated (date -Is).
  Keep the five most important lines at the bottom (a short "Summary:" block) because the orchestrator reads only the
  last 5 lines. Update it at every checkpoint.
- Checkpoint often: commit with clear messages and `git push -u origin pt/staggeru` at least every ~30 minutes
  of work and whenever a deliverable lands. Before pushing, `git pull --rebase origin pt/staggeru` if it exists remotely.
  Never push to develop or to other branches; never force-push. Only commit files under polymorphic-tensile/ unless the
  spec explicitly says to change library code.
- Durable findings go in polymorphic-tensile/notes/*.md (the files named in your spec). Every factual claim about code
  must cite path:line (or path + symbol). Distinguish verified facts, measurements, and hypotheses explicitly.
- Scripts go under polymorphic-tensile/tools/ (or the path your spec names), runnable, with a usage line at top.
- Keep large generated data out of git (> ~5 MB): write it under ~/pt-data/staggeru/ and commit only summaries.
- The local GPU is shared: any GPU work must run via `polymorphic-tensile/orchestration/gpu-lock.sh <cmd>`; check
  `rocm-smi --showuse` first; no long runs if another process is using it. Research sessions do not benchmark.
- Remote hosts (listed in ~/pt-local/compute.md) via `ssh -o BatchMode=yes` only if your spec asks; use Slurm where present.
- Do not read or print secrets or credential/config files (~/.claude/settings.json, ~/.codex/*, ~/.ssh/*, tokens).
- Do not touch other tmux sessions, other worktrees, or processes you did not start. Other bots share this machine.
- Be truthful: if the evidence contradicts the premise of the spec, say so in the notes and STATUS.md.
- When all deliverables meet the done criteria, write a final summary in STATUS.md, set Phase: DONE, commit and push.

## Steering and confidentiality
- At every checkpoint, check polymorphic-tensile/sessions/staggeru/ORCHESTRATOR.md (untracked; may appear at any time).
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
- If polymorphic-tensile/sessions/staggeru/ORCHESTRATOR.md asks for a history-rewrite rebase, complete it first.
- Run `polymorphic-tensile/orchestration/finalize-history.sh staggeru` and record its output in STATUS.md. Your branch
  must be based on the current origin/polymorphic-tensile and its history must contain no host names.

## Canonical phase line (the runner stops only on this)
STATUS.md must contain, near the top, exactly one line of the form `Phase: <VALUE>`
(for example `Phase: RESEARCH`). When finished set it to `Phase: DONE` (or `Phase: BLOCKED` with the reason under Blockers).
Do not set DONE while deliverables are missing or unpushed; the runner stops the session as soon as it sees DONE/BLOCKED.

## Scope decision (2026-12-15, user)
Batch-size (across-M) invariance is EXPLICITLY OUT OF SCOPE. Do not spend effort on it. The determinism target for the
RL "zero logP difference" goal is row-wise or column-wise equivalence via USO (uniform summation order) in the
hipBLASLt/TensileLite kernels: identical rows/columns of the inputs give bitwise identical output rows/columns.
See notes/decisions.md. notes/batch-invariance.md (branch pt/batch-invariance) is reference material only.

## Standing directive (2026-12-15 18:11 PST, user)
Frame every optimization as a GRAPH EDIT: remove a node, add a node, or rewire edges of the tuning-parameter graph, with a
PREDICTED performance delta derived from the graph structure, not from brute-force search. NO RETUNING: do not sweep or
brute-force the tuning space; GPU measurements are used only to validate specific predictions. Keep all sessions in their
tmux sessions and worktrees.

---

# Spec: graph-edit-procedure (StaggerU line, phase 3; session pt-staggeru)

## Standing framing
Every optimization is a GRAPH EDIT: remove a node, add a node, or rewire edges of the tuning-parameter graph, with a
PREDICTED performance delta derived from the graph structure rather than brute-force search. NO RETUNING. GPU
measurements only validate specific predictions.
Scope: batch-size (across-M) invariance is out of scope. The determinism target is row-wise/column-wise equivalence via
USO (uniform summation order). See notes/decisions.md.

## Read first
Repo AGENTS.md/CLAUDE.md files, polymorphic-tensile/notes/* (especially notes/su0-retune.md Task 3 "compensation",
notes/staggeru.md, notes/param-graph.md, graph/param-graph.json, and notes/batch-invariance.md as reference for USO
behaviour), graph/param-graph.json, tools/param_graph_query.py, bench/gfx1201/su0_compensate.py, tools/su0_convert.py.

## Coordination with pt-uso
pt-uso owns USO row/column-equivalence correctness and the perf cost of USO itself (notes/uniform-summation-order.md,
branch pt/uniform-summation-order). You own the reusable graph-edit procedure and the compensation for USO-mandatory /
StaggerU-off. Do not redo pt-uso's correctness work; read its branch read-only (git fetch origin pt/uniform-summation-order;
git show FETCH_HEAD:polymorphic-tensile/notes/uniform-summation-order.md) and cite it. Share the GPU politely.

## Part (a): formalize the procedure
Formalize the algorithm that produced su0-retune's analytical top-3 selection into a reusable, documented procedure:
- polymorphic-tensile/notes/graph-edit-procedure.md with pseudocode, and
- polymorphic-tensile/tools/graph_edit.py implementing it (inputs: arch, logic files or entry set, the edit; outputs:
  per-entry predicted replacement candidates, predicted delta, and the guard decision).
The procedure must cover:
1. How parameters map to kernel traits: graph nodes (parameters, runtime args, solution identities) and edges
   (constraints, derivations, codegen coupling, trait/performance effects). Say which edges are causal/structural versus
   mere co-occurrence: su0-retune found the empirical WGM co-occurrence edge was NOT a useful substitution signal
   (median winner rank ~550/780), while tile geometry (DepthU descending, then MacroTile0 ascending) was (median rank 24).
2. Candidate generation: which existing solutions (or runtime-arg settings) are reachable neighbours after the edit.
3. Scoring and traversal: how candidates are ranked from graph structure, with the predicted-delta model.
4. Incumbent guard: keep the incumbent unless a candidate is predicted (and later validated) better; su0-retune showed
   this caps the downside (its guard arm went from +16.09% to +6.28% on the worst-case set).
5. Predicted delta: an explicit prediction per entry/stratum, so validation compares measurement to prediction.
Express "remove StaggerU" and "USO-mandatory" as graph edits (remove/clamp the StaggerU node and its edges, rewire the
selection edges that depended on it) and describe how the same procedure generalizes to other edits (e.g. adding a node
such as work-stealing), so pt-streamk can reuse it.
Back-test the procedure offline against su0-retune's recorded compensation data (bench/gfx1201/results, data/) if
available, reporting the fraction of achievable gain captured versus brute force, without new GPU sweeps.

## Part (b): apply to USO-mandatory / StaggerU-off on gfx1201
Derive compensatory parameter settings without retuning: pick existing solutions or runtime args such as
WorkGroupMapping, based on the procedure's predictions. Produce a decisions table
(polymorphic-tensile/data/graph_edit_uso_gfx1201.csv) with predicted deltas.
Validate ONLY the predictions: a small GPU A/B via polymorphic-tensile/orchestration/gpu-lock.sh (short resumable
batches, bench/gfx1201/gpu_busy_check.sh first, ABBA, >= 3-4 repeats, measured noise floor; never ship on one-shot
timings). Compare measured vs predicted, and report honestly where the prediction fails.
Reuse the baseline build ~/pt-build/gfx1201/release read-only; raw data to ~/pt-data/staggeru/.

## Deliverables
notes/graph-edit-procedure.md, tools/graph_edit.py, data/graph_edit_uso_gfx1201.csv, validation scripts and compact CSVs.

## Done criteria
Parts (a) and (b) complete or explicitly blocked with reasons; committed and pushed to pt/staggeru; STATUS.md has the
canonical line "Phase: DONE".

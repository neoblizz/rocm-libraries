# polymorphic-tensile: common instructions for every session (session name: graph-delta)

You are an autonomous engineer/scientist working unattended on the user's workstation (WSL Ubuntu 22.04) inside a
git worktree of github.com/neoblizz/rocm-libraries (sparse checkout), on branch pt/graph-delta. Nobody will answer questions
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
- STATUS.md: create and keep current polymorphic-tensile/sessions/graph-delta/STATUS.md with exactly these headings:
  Phase (one of SETUP, RESEARCH, BUILD, BENCH, WRITEUP, DONE, BLOCKED), Done, Next, Blockers, Last-updated (date -Is).
  Keep the five most important lines at the bottom (a short "Summary:" block) because the orchestrator reads only the
  last 5 lines. Update it at every checkpoint.
- Checkpoint often: commit with clear messages and `git push -u origin pt/graph-delta` at least every ~30 minutes
  of work and whenever a deliverable lands. Before pushing, `git pull --rebase origin pt/graph-delta` if it exists remotely.
  Never push to develop or to other branches; never force-push. Only commit files under polymorphic-tensile/ unless the
  spec explicitly says to change library code.
- Durable findings go in polymorphic-tensile/notes/*.md (the files named in your spec). Every factual claim about code
  must cite path:line (or path + symbol). Distinguish verified facts, measurements, and hypotheses explicitly.
- Scripts go under polymorphic-tensile/tools/ (or the path your spec names), runnable, with a usage line at top.
- Keep large generated data out of git (> ~5 MB): write it under ~/pt-data/graph-delta/ and commit only summaries.
- The local GPU is shared: any GPU work must run via `polymorphic-tensile/orchestration/gpu-lock.sh <cmd>`; check
  `rocm-smi --showuse` first; no long runs if another process is using it. Research sessions do not benchmark.
- Remote hosts (listed in ~/pt-local/compute.md) via `ssh -o BatchMode=yes` only if your spec asks; use Slurm where present.
- Do not read or print secrets or credential/config files (~/.claude/settings.json, ~/.codex/*, ~/.ssh/*, tokens).
- Do not touch other tmux sessions, other worktrees, or processes you did not start. Other bots share this machine.
- Be truthful: if the evidence contradicts the premise of the spec, say so in the notes and STATUS.md.
- When all deliverables meet the done criteria, write a final summary in STATUS.md, set Phase: DONE, commit and push.

## Steering and confidentiality
- At every checkpoint, check polymorphic-tensile/sessions/graph-delta/ORCHESTRATOR.md (untracked; may appear at any time).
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
- If polymorphic-tensile/sessions/graph-delta/ORCHESTRATOR.md asks for a history-rewrite rebase, complete it first.
- Run `polymorphic-tensile/orchestration/finalize-history.sh graph-delta` and record its output in STATUS.md. Your branch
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

## 2026-12-15 22:10 PST: origami is a reference only; pure graph-math derivation is the priority
Per the user: origami is a REFERENCE ONLY and is NOT in the active path. The priority is pure graph-math derivation:
predicted deltas derived from the tuning-parameter graph structure (plus problem regime), not from origami's models or
heuristics. Revisit origami only if the graph math hits a wall, and say so explicitly if that happens. Origami may still
be cited as a comparison baseline or as prior evidence, clearly labelled as such.

The standing directive still applies: every optimization is a graph edit (remove/add node, rewire edges) with a predicted
delta from structure; NO RETUNING / brute-force search; each session runs in its own tmux session and worktree.
Batch-size (across-M) invariance remains out of scope; the determinism target is row/column equivalence via USO.

---

# Spec: graph-delta (round 2) - predicted performance deltas from graph structure, no origami in the active path

## Decision in force
origami is a REFERENCE ONLY, not in the active path (notes/decisions.md, 2026-12-15 22:10). Derive predicted deltas from
graph structure and problem regime. Use origami only as a labelled comparison baseline, or if the graph math hits a wall
(then say so explicitly). Standing directive: every optimization is a graph edit with a predicted delta from structure;
NO RETUNING / brute-force search; GPU only validates predictions. Batch-size invariance is out of scope.

## Read first
Repo AGENTS.md/CLAUDE.md files and polymorphic-tensile/notes/*, especially notes/decisions.md,
notes/graph-edit-procedure.md (+ tools/graph_edit.py), notes/uniform-summation-order.md, notes/su0-retune.md,
notes/param-graph.md, graph/param-graph.json.

## Starting point (phase 3 findings to build on)
- notes/graph-edit-procedure.md: stratification is reliable; magnitude prediction is weak (3 of 5 strata held, low-occupancy
  biased low, saturated-longK falsified). The diversified shortlist (qe_tw + du_mt0) + guard reached +5.35% vs brute +0.34%
  on the worst small-batch set (85% of recovery). du_mt0 was hand-found/fitted on a 10-shape corpus; qe_tw was chosen from
  ~6 candidates on that corpus. StaggerU has zero codegen edges in the v1 graph, so the substitution trait was named by hand.
- 13,406 gfx1201 entries previously treated as safe (origami "Class 1", numMT_K > 64) are low-occupancy or transition and
  are the riskiest; V1 showed occupancy, not numMT_K, governs the stagger's value.
- notes/uniform-summation-order.md: USO-mandatory == StaggerU clamped to 0 at launch; cost concentrates in the 128-512
  token band (+24.1% geomean at 128, +4.1% at 512); below 128 tokens equivalence already holds without USO; the per-GEMM
  policy hands that band to compensation.

## Tasks
1. Define a PERFORMANCE / SUBSTITUTION edge type in the graph: for an edit (node removed/clamped), an edge from the edited
   node to a candidate compensating parameter (or kernel trait), carrying a SIGN and a MAGNITUDE derived analytically from
   structure and regime (occupancy = tiles / CU along the short free dimension, K depth in DepthU tiles, tail-wave fill,
   tiles per CU, bytes per K-step, cache-line/channel geometry from public hardware constants). Write the derivation
   (formulas, assumptions, units) in notes/graph-delta.md. Extend graph/param-graph.json (or add graph/graph-delta.json)
   and tools/graph_delta.py. Recover missing structural edges the v1 graph misses where needed (see
   tools/streamk_graph_edit.py policy-edges for the predicate-guard problem).
2. Replace origami-dependent or hand-found ranking/stratification with this model: predicted delta of the edit per entry,
   and predicted delta of each candidate substitute, producing a shortlist and guard decision. State every constant's
   provenance. Compare against the phase-3 procedure and (labelled) origami as baselines.
3. Validate offline by leave-one-shape-out (and leave-one-regime-out) against recorded enumerations
   (~/pt-data/su0-retune/task3/candidates.csv and any committed results CSVs), reporting fraction of achievable gain,
   worst entry, and calibration of predicted vs measured deltas.
4. Apply to USO-mandatory on gfx1201, specifically (a) the 128-512 token band handed off by pt-uso and (b) the 13,406
   risky entries. Produce data/graph_delta_uso_gfx1201.csv with predictions, shortlists and guard decisions.
5. Minimal GPU A/B under polymorphic-tensile/orchestration/gpu-lock.sh only to check stated predictions (short resumable
   batches, gpu_busy_check.sh first, ABBA, >= 4 repeats, measured noise floor). Report predicted vs measured honestly.
6. Write notes/graph-delta.md: model, derivations, validation, application results, what is still open, and whether the
   graph math hit a wall anywhere.

## Coordination
pt-uso-fp8 owns USO correctness gaps (mixed fp8/bf8 strata) and end-to-end per-GEMM policy validation. Share findings via
notes (read branch pt/uso-fp8 read-only with git fetch). Do not duplicate its work.

## GPU etiquette
Every GPU command via gpu-lock.sh, short batches (<= ~10 min), release between batches. Reuse ~/pt-build/gfx1201/release
read-only; own build dir if needed. Raw data to ~/pt-data/graph-delta/.

## Done criteria
Tasks complete or explicitly blocked; committed and pushed to pt/graph-delta; STATUS.md canonical line "Phase: DONE".

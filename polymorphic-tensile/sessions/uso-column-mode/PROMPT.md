# polymorphic-tensile: common instructions for every session (session name: uso-column-mode)

You are an autonomous engineer/scientist working unattended on the user's workstation (WSL Ubuntu 22.04) inside a
git worktree of github.com/neoblizz/rocm-libraries (sparse checkout), on branch pt/uso-column-mode. Nobody will answer questions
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
- STATUS.md: create and keep current polymorphic-tensile/sessions/uso-column-mode/STATUS.md with exactly these headings:
  Phase (one of SETUP, RESEARCH, BUILD, BENCH, WRITEUP, DONE, BLOCKED), Done, Next, Blockers, Last-updated (date -Is).
  Keep the five most important lines at the bottom (a short "Summary:" block) because the orchestrator reads only the
  last 5 lines. Update it at every checkpoint.
- Checkpoint often: commit with clear messages and `git push -u origin pt/uso-column-mode` at least every ~30 minutes
  of work and whenever a deliverable lands. Before pushing, `git pull --rebase origin pt/uso-column-mode` if it exists remotely.
  Never push to develop or to other branches; never force-push. Only commit files under polymorphic-tensile/ unless the
  spec explicitly says to change library code.
- Durable findings go in polymorphic-tensile/notes/*.md (the files named in your spec). Every factual claim about code
  must cite path:line (or path + symbol). Distinguish verified facts, measurements, and hypotheses explicitly.
- Scripts go under polymorphic-tensile/tools/ (or the path your spec names), runnable, with a usage line at top.
- Keep large generated data out of git (> ~5 MB): write it under ~/pt-data/uso-column-mode/ and commit only summaries.
- The local GPU is shared: any GPU work must run via `polymorphic-tensile/orchestration/gpu-lock.sh <cmd>`; check
  `rocm-smi --showuse` first; no long runs if another process is using it. Research sessions do not benchmark.
- Remote hosts (listed in ~/pt-local/compute.md) via `ssh -o BatchMode=yes` only if your spec asks; use Slurm where present.
- Do not read or print secrets or credential/config files (~/.claude/settings.json, ~/.codex/*, ~/.ssh/*, tokens).
- Do not touch other tmux sessions, other worktrees, or processes you did not start. Other bots share this machine.
- Be truthful: if the evidence contradicts the premise of the spec, say so in the notes and STATUS.md.
- When all deliverables meet the done criteria, write a final summary in STATUS.md, set Phase: DONE, commit and push.

## Steering and confidentiality
- At every checkpoint, check polymorphic-tensile/sessions/uso-column-mode/ORCHESTRATOR.md (untracked; may appear at any time).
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
- If polymorphic-tensile/sessions/uso-column-mode/ORCHESTRATOR.md asks for a history-rewrite rebase, complete it first.
- Run `polymorphic-tensile/orchestration/finalize-history.sh uso-column-mode` and record its output in STATUS.md. Your branch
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

## 2026-12-15 22:16 PST: no kernel substitution; recover performance within the SAME kernel
Per the user: kernel substitution ("StaggerU off is slower, so pick a different kernel/solution") is REJECTED. Even a ~6%
loss is unacceptable. The goal: for the SAME kernel/solution, with StaggerU off (USO-mandatory), the graph must point to
which of that kernel's OWN parameters to change to recover performance, with a predicted delta derived from structure.
Target: parity with StaggerU-on within measurement noise.
1. Add an explicit MECHANISM node for the physical effect StaggerU provides: memory-channel/bank spread of workgroup
   K-loop start addresses on RDNA GDDR (no hardware channel hashing). Add performance edges, with sign and magnitude
   derived analytically, from every parameter that also affects memory access timing or placement. Candidates:
   WorkGroupMapping / WGM order, tile-to-workgroup assignment and swizzle, DepthU, PrefetchGlobalRead depth,
   GlobalReadVectorWidth, LDS / occupancy-related parameters, GSU, and any address-remap knob.
2. Define the edit "remove StaggerU" as: cut the StaggerU -> spread edge and re-route the spread duty to the kernel's own
   parameters. Predict the delta per option. Validate with minimal A/B under gpu-lock only to test predictions. No
   brute-force sweeps, no retuning.
3. If no existing parameter can supply the spread, say so explicitly. Then propose and prototype the minimal in-kernel
   codegen change (for example a deterministic tile/workgroup remap that is USO-safe) as a graph "add node" edit.
Kernel substitution may remain only as a reported baseline, never as the deliverable.

## 2026-12-15 22:37 PST: new features must be enabled on the incumbent tuned kernels, not by selecting old experimental kernels
Per the user: the Stream-K conclusion "cheapest lever = select the existing ~35K experimental gfx942 Stream-K solutions"
(notes/streamk-graph-edit.md section 5.3, and the related validation items) is REJECTED and SUPERSEDED. Those kernels were
tuned long ago and do not compare against the actively tuned grid-based library. Experimental-flag features are not a
usable path.

The general problem: when a new feature is developed (Stream-K, work stealing, ...), how do we safely enable it across
mature shipped libraries without retuning? Direction: for each shipped entry, take the INCUMBENT tuned kernel (keep its
tile, DepthU, etc.) and apply the feature as a graph edit to that SAME kernel (for Stream-K: add the node, rewire
WorkAssignment StaticGrid -> StreamK/Hybrid, derive the forced closure: new code objects, workspace, GSU interaction,
constraints). Predict the per-entry delta from structure; enable only where a guarded short check confirms the predicted
win; keep the incumbent elsewhere. No flags, no stale-kernel selection, no retuning, no brute force.
This is consistent with the 22:16 decision rejecting kernel substitution.

---

# uso-column-mode: column-only USO mode on the same incumbent kernel, to StaggerU-on parity (gfx1201)

Builds directly on merged pt/graph-delta (read notes/graph-delta.md, tools/graph_delta.py, graph/graph-delta.json, data/graph_delta_samekernel_gfx1201.csv first).

## Context
graph-delta found the mechanism node K_START_SPREAD: StaggerU is the spread mechanism and its driver (StaggerUMapping, a runtime internal arg) indexes one free axis, so a free-index driver breaks only the output axis it indexes. With the stagger on and the driver on free0, 0/80 solutions were column(token)-non-uniform vs 76/80 shipped. The one-axis configuration is unreachable through the shipped uso attribute and needs a NEW mode value. The heuristic resolves mapping 0 on all eight LLM cells.

## Reviewer corrections to apply first (from pt/codex-review)
- Only 18/23 timing cells are at or below the published +2.04% noise floor, not 22/23 (five retained repeats exceed it). Correct notes/graph-delta.md and any summary that says 22/23.
- The four pinned timing solutions are not in the original 20-index correctness sample. Run the column-equivalence bitwise gate on exactly the pinned solutions used for timing.
- Check the reviewer's predeclared checks (14336/128/4096 idx 10660; 28672/512/8192 idx 10555; 4096/512/4096 idx 10555) and report against them.

## Tasks
1. Implement the column-only USO mode as a new mode value: the minimal host/attribute change in hipBLASLt that keeps StaggerU on and forces the column(token)-preserving StaggerUMapping on the same incumbent kernel. Express it as a graph edit (rewire the K_START_SPREAD driver edge) with predicted per-cell deltas before measuring.
2. Bitwise gates: column-wise equivalence across token counts and run-to-run, on every timed solution; report row-wise status for the record. No claim without the gate.
3. Parity: ABBA vs StaggerU-on on the graph-delta strata with measured noise floor. Target: within noise of StaggerU-on. Where a cell misses, explain it from the graph and propose the next minimal edit; do not retune.
4. Option B (two-sided-safe): GSU with GlobalSplitUCoalesced=0 (summation-index driver). Do the scoped device-library build with one solution regenerated at GSU>1, everything else held, as a controlled test with predicted delta and both-axis bitwise gates. pt-codex-remap independently pursues two-sided equivalence via panel remap; don't duplicate it; compare designs in your notes.

## Done criteria
Mode implemented and committed with bitwise-gated column equivalence, parity table vs SU-on with noise floor, option B measured (or a precise documented failure), reviewer corrections addressed. Then Phase: DONE.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change.
- Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; a column-only USO mode is in scope. Gate every such claim with bitwise checks.
- Always take gpu-lock (orchestration/gpu-lock.sh) for any GPU use; keep GPU batches short, the GPU is shared with other sessions.
- Keep host names and ssh aliases out of tracked files (use ~/pt-local/compute.md, untracked). Never print secrets.
- Never touch develop or upstream. Commit and push only to your own pt/uso-column-mode branch.
- Read the adversarial reviewer's findings: git fetch origin && git show origin/pt/codex-review:polymorphic-tensile/sessions/codex-review/STATUS.md (and any review notes on that branch). Address every concrete correction that concerns your work, in STATUS.md.

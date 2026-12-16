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

---

# Spec: graph-delta (round 2, revised 2026-12-15 22:16) - recover StaggerU's performance WITHIN THE SAME kernel, from graph structure

## Decisions in force
- origami is a REFERENCE ONLY, not in the active path (notes/decisions.md, 22:10). Pure graph-math derivation is the priority.
- Kernel substitution is REJECTED (notes/decisions.md, 22:16): "StaggerU off is slower, so pick a different kernel" is not an
  acceptable answer, and even a ~6% loss is unacceptable. Goal: for the SAME kernel/solution, with StaggerU off
  (USO-mandatory), the graph points to which of THAT kernel's own parameters to change to recover performance, with a
  predicted delta from structure. Target: parity with StaggerU-on within measurement noise.
- Standing directive: every optimization is a graph edit (remove/add node, rewire edges) with a predicted delta from
  structure; NO RETUNING / brute-force search; GPU only validates predictions. Batch-size invariance is out of scope.

## Read first
Repo AGENTS.md/CLAUDE.md files and polymorphic-tensile/notes/*, especially notes/decisions.md, notes/graph-edit-procedure.md
(+ tools/graph_edit.py), notes/uniform-summation-order.md, notes/staggeru.md (sections 1, 5: stagger semantics and the
channel-camping mechanism), notes/su0-retune.md, notes/param-graph.md, graph/param-graph.json.

## Starting point
- Phase 3 (notes/graph-edit-procedure.md) stratified gfx1201 reliably but predicted magnitudes weakly; its compensation
  chose DIFFERENT solutions (diversified shortlist + guard: +5.35% vs shipped on the worst small-batch set). That is the
  substitution baseline only, not the deliverable.
- 13,406 gfx1201 entries previously treated as safe are low-occupancy/transition and the riskiest; occupancy, not
  numMT_K, governs the stagger's value.
- notes/uniform-summation-order.md: USO-mandatory == StaggerU clamped to 0 at launch; cost peaks in the 128-512 token band
  (+24.1% geomean at 128, +4.1% at 512).

## Tasks
1. MECHANISM NODE. Add an explicit mechanism node for the physical effect StaggerU provides: memory-channel/bank spread of
   workgroup K-loop start addresses on RDNA GDDR (no hardware channel hashing). Document the mechanism from source
   (stagger offset/stride/mapping computation, file:line) and public hardware facts (GDDR channel count, burst/interleave
   granularity, L2). Derive analytically how the spread depends on StaggerU, StaggerUStride, StaggerUMapping, DepthU, tile
   geometry, workgroup ordering and problem regime.
2. PERFORMANCE EDGES. Add performance edges, with SIGN and MAGNITUDE derived analytically, from every parameter of the same
   kernel that also affects memory access timing or placement. Candidates: WorkGroupMapping / WGM order, tile-to-workgroup
   assignment and swizzle, DepthU, PrefetchGlobalRead depth, GlobalReadVectorWidth, LDS / occupancy-related parameters,
   GSU, StaggerUStride/Mapping variants, and any address-remap knob. Distinguish runtime-arg parameters (changeable without
   new code objects, e.g. internal args) from codegen parameters (change the kernel but keep the same solution identity /
   algorithm); state which is which, citing Naming.py. Extend graph/param-graph.json or add graph/graph-delta.json, with
   tools/graph_delta.py.
3. THE EDIT. Define "remove StaggerU" as: cut the StaggerU -> spread edge and re-route the spread duty to the kernel's own
   parameters. For each option (a same-kernel parameter change, possibly combined), predict the delta relative to the
   StaggerU-on baseline per regime (occupancy, K depth, tiles/CU), with provenance for every constant. Rank options by
   predicted recovery. Keep an incumbent guard: do not apply an option predicted to hurt.
4. OFFLINE VALIDATION where recorded data exists (committed CSVs, ~/pt-data/*), e.g. stagger stride/mapping sweeps from
   su0-retune E3b, to check the analytic predictions without new sweeps.
5. MINIMAL GPU A/B under polymorphic-tensile/orchestration/gpu-lock.sh only to test stated predictions: same solution
   pinned, StaggerU on vs off vs off + the predicted same-kernel parameter change(s). Short resumable batches,
   bench/gfx1201/gpu_busy_check.sh first, ABBA, >= 4 repeats, measured noise floor. Focus on the 128-512 token band and the
   13,406 risky entries. Where a parameter is a runtime arg, use env levers; where it is codegen, build only the few
   predicted variants in your own build dir ~/pt-build/graph-delta.
6. IF NO EXISTING PARAMETER CAN SUPPLY THE SPREAD, say so explicitly with evidence. Then propose and prototype the minimal
   in-kernel codegen change (for example a deterministic tile/workgroup remap that is USO-safe, i.e. does not change
   per-row/column summation order) as a graph "add node" edit, and predict and validate its delta the same way.
7. Produce data/graph_delta_samekernel_gfx1201.csv: per entry/regime, chosen same-kernel parameter change(s), predicted
   delta, measured delta where validated, and guard decision.
8. Write notes/graph-delta.md: mechanism model, edges, edit definition, predictions, validation, results vs the parity
   target, the substitution baseline for comparison only, and what remains open. Report honestly if parity is not reached.

## Coordination
pt-uso-fp8 owns USO correctness gaps (mixed fp8/bf8) and end-to-end per-GEMM policy validation. Share findings via notes
(read branch pt/uso-fp8 read-only with git fetch). The GPU is shared; keep lock holds short.

## Done criteria
Tasks complete or explicitly blocked; committed and pushed to pt/graph-delta; STATUS.md canonical line "Phase: DONE".

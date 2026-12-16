# polymorphic-tensile: common instructions for every session (session name: streamk)

You are an autonomous engineer/scientist working unattended on the user's workstation (WSL Ubuntu 22.04) inside a
git worktree of github.com/neoblizz/rocm-libraries (sparse checkout), on branch pt/streamk. Nobody will answer questions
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
- STATUS.md: create and keep current polymorphic-tensile/sessions/streamk/STATUS.md with exactly these headings:
  Phase (one of SETUP, RESEARCH, BUILD, BENCH, WRITEUP, DONE, BLOCKED), Done, Next, Blockers, Last-updated (date -Is).
  Keep the five most important lines at the bottom (a short "Summary:" block) because the orchestrator reads only the
  last 5 lines. Update it at every checkpoint.
- Checkpoint often: commit with clear messages and `git push -u origin pt/streamk` at least every ~30 minutes
  of work and whenever a deliverable lands. Before pushing, `git pull --rebase origin pt/streamk` if it exists remotely.
  Never push to develop or to other branches; never force-push. Only commit files under polymorphic-tensile/ unless the
  spec explicitly says to change library code.
- Durable findings go in polymorphic-tensile/notes/*.md (the files named in your spec). Every factual claim about code
  must cite path:line (or path + symbol). Distinguish verified facts, measurements, and hypotheses explicitly.
- Scripts go under polymorphic-tensile/tools/ (or the path your spec names), runnable, with a usage line at top.
- Keep large generated data out of git (> ~5 MB): write it under ~/pt-data/streamk/ and commit only summaries.
- The local GPU is shared: any GPU work must run via `polymorphic-tensile/orchestration/gpu-lock.sh <cmd>`; check
  `rocm-smi --showuse` first; no long runs if another process is using it. Research sessions do not benchmark.
- Remote hosts (listed in ~/pt-local/compute.md) via `ssh -o BatchMode=yes` only if your spec asks; use Slurm where present.
- Do not read or print secrets or credential/config files (~/.claude/settings.json, ~/.codex/*, ~/.ssh/*, tokens).
- Do not touch other tmux sessions, other worktrees, or processes you did not start. Other bots share this machine.
- Be truthful: if the evidence contradicts the premise of the spec, say so in the notes and STATUS.md.
- When all deliverables meet the done criteria, write a final summary in STATUS.md, set Phase: DONE, commit and push.

## Steering and confidentiality
- At every checkpoint, check polymorphic-tensile/sessions/streamk/ORCHESTRATOR.md (untracked; may appear at any time).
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
- If polymorphic-tensile/sessions/streamk/ORCHESTRATOR.md asks for a history-rewrite rebase, complete it first.
- Run `polymorphic-tensile/orchestration/finalize-history.sh streamk` and record its output in STATUS.md. Your branch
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

# Spec: streamk-graph-edit (case study 2: MI300X work-stealing / Stream-K as a graph edit; ANALYSIS-ONLY for now)

## Standing framing
Every optimization is a GRAPH EDIT: remove a node, add a node, or rewire edges of the tuning-parameter graph, with a
PREDICTED performance delta derived from the graph structure rather than brute-force search. NO RETUNING. See
notes/decisions.md. Batch-size (across-M) invariance is out of scope.

## Mode
ANALYSIS-ONLY. Do NOT run anything on remote GPU hosts and do NOT use the local GPU in this phase. Remote MI300X runs come
later, after the analysis phase is reviewed by the orchestrator. When that happens: remote hosts are listed only in the
untracked ~/pt-local/compute.md, they need the VPN, jobs go through the scheduler where one exists, check GPU usage first,
and be a good citizen on shared machines.

## Read first
Repo AGENTS.md/CLAUDE.md files; polymorphic-tensile/notes/* (param-graph.md section 6 Stream-K/work stealing,
param-streamk-policy.md, staggeru.md, su0-retune.md); graph/param-graph.json. Prior art: upstream branches
vmijovic/streamk-rdna-findings (campaign archive) and users/davidd-amd/tensilelite-streamk-ws-fix (read via
git fetch upstream <branch> and git show/diff, no checkout); shared/origami; projects/hipblaslt/harness/*.
If polymorphic-tensile/notes/graph-edit-procedure.md or tools/graph_edit.py exist (being written by pt-staggeru), use them;
otherwise read that session's branch read-only later: git fetch origin pt/staggeru.

## Objective
Extend the graph-edit framing to adding work-stealing / Stream-K to the MI300X (gfx942, aquavanjaram) library without
regressions. WorkQueueStealing (and the Stream-K variant parameters) is an "add node / rewire edges" edit. gfx950 ships
Hybrid Stream-K widely; gfx942 ships no dynamic work assignment. Explain why, from the code and logic.

## Tasks
1. Semantics with file:line: Stream-K variants, WorkQueueStealing, dynamic tile assignment, fixup/partials paths, host
   dispatch and workspace, arch guards (which archs allow which variants), and how selection decides Stream-K vs data
   parallel vs GSU.
2. Graph: add the relevant nodes/edges to the parameter graph view; express "enable work stealing on gfx942" as an edit
   and list the constraints it touches and the parameters that co-vary.
3. Corpus comparison: gfx942 vs gfx950 (and gfx1201 if informative) shipped logic: which solutions/size entries use
   Stream-K/Hybrid/WQS, by shape regime. CPU-only tools under tools/.
4. CPU/asm analysis: for representative gfx942 solutions, what changes in generated code when Stream-K / WQS is enabled
   (extra fixup kernels, workspace traffic, VGPR/SGPR), using the TensileLite generator on CPU if feasible.
5. Predicted deltas: using origami and the graph, predict for which (M,N,K,batch) regimes enabling WQS/Stream-K wins or
   loses on gfx942, and propose compensatory selection rules (existing solutions or runtime args) with an incumbent guard.
6. Write polymorphic-tensile/notes/streamk-graph-edit.md and a validation plan: the minimal set of MI300X measurements that
   would test the predictions (not a retune), with expected outcomes.

## Done criteria (analysis phase)
Tasks 1-6 written, committed and pushed to pt/streamk-graph-edit; STATUS.md canonical line "Phase: DONE" with a summary of
predictions and the proposed remote validation plan. No remote or local GPU runs.

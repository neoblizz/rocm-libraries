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

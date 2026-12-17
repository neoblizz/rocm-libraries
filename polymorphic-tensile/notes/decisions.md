# NORTH STAR (2026-12-16 21:59-22:06 PST, user)
The GRAPH of optimizations is the core deliverable. Every optimization is a graph edit, and its delta is predicted BEFORE
measurement. The aim is to enable features on incumbent tuned kernels without retuning; end goal gfx1260. The graph is
judged by held-out prediction. Structural edges (constraint, derivation, codegen) are fixed. Origami is only the
performance backend: delta = Origami(after) - Origami(before) on the same incumbent kernel; never for selection or
substitution. StaggerU/USO and Stream-K are case studies.

PRIMARY TARGET: MI300X (gfx942) and its large tuned hipBLASLt/TensileLite library. Center the stock-Origami baseline and
its extensions on gfx942. Measure on the 8x MI300X bare node and the MI300X Slurm partition (see untracked
~/pt-local/compute.md). The MI355X cluster and the local gfx1201 GPU are secondary.
TWO TRACKS IN PARALLEL: while MI300X is primary, the local gfx1201 GPU must keep making progress and not sit idle.
gfx1201 timing runs locally under orchestration/gpu-lock.sh, using Origami's analytical gfx1201 path (supported per
shared/origami/README.md and hardware.hpp; Origami's trained NN data exists only for gfx1250/gfx950 and is not used).
All rocprofv3 counter work runs on the allowed remote MI300X/MI355X machines, never on the local machine (counters are
unavailable under WSL). The retired mi355x cluster stays banned. gpu-lock and fair-share etiquette apply everywhere.

# Decisions log

## 2026-12-15 18:05 PST: batch-size (across-M) invariance is out of scope
Per the user: batch-size invariance, i.e. bitwise equality of a row's output when the same row is computed as part of
GEMMs with different M (batch / token count), is EXPLICITLY OUT OF SCOPE for this project.

The determinism target for the RL "zero logP difference" goal is row-wise or column-wise equivalence via USO (uniform
summation order) in the hipBLASLt / TensileLite kernels: identical rows or columns of op(A)/op(B) must give bitwise
identical output rows/columns.

The pt-batch-invariance session was stopped. Its branch pt/batch-invariance is kept for reference (it finished its own
plan and was pushed before the stop); its notes are in notes/batch-invariance.md (summation-order signatures, USO mode
behaviour, harnesses in bench/gfx1201/). Findings there that bear on row/column equivalence and USO may be reused; the
across-M invariance question itself should not be pursued further.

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

- 2026-12-15 ~22:45 PST (clarification of the 18:05 scope): the column-only (one-axis) USO variant is in scope, since the target is row-wise OR column-wise equivalence; it is a defined graph edit (a one-sided USO mode that clamps only the StaggerU fields breaking the column axis and keeps the stagger and mapping that preserve it), it differs from upstream's two-sided USO contract and would need a new mode or flag in hipBLASLt, its gate is bitwise column equivalence on the exact launch config across the strata, and a two-sided-safe same-kernel edit (deterministic remap with fixed K order) is pursued in parallel.

## 2026-12-16 06:20 PST - the GRAPH is the deliverable (user)
The core deliverable is the graph of optimizations: nodes = parameters/features/mechanisms/regime variables; edges =
constraint, derivation, codegen AND performance/substitution (sign, magnitude, regime conditions). Any optimization is a graph
edit (remove/add node, rewire edges) with predicted delta and compensating changes read off the graph; no retuning; end goal
gfx1260. StaggerU/USO and Stream-K/work stealing are case studies; overnight work had drifted into case-study engineering.
Actions: specs/graph-core.md (pt-graph-core, Claude) and specs/codex-graph.md (pt-codex-graph, Codex, independent model then
adversarial check); _common.md gains "THE GRAPH IS THE DELIVERABLE"; running sessions must express fixes as graph edits with a
graph-derived predicted delta committed before measurement, recorded under graph/edits/. Calibration baseline: occ_roof
(Spearman 0.475, ~2.6x magnitude error), phase-3 strata 3/5 held; evaluated by leave-one-case-study-out and
leave-one-stratum-out; success = the graph points to the fix for a held-out case.

## 2026-12-16 06:29 PST - case-study engineering is also a product-team deliverable; every fix lands in two forms (user)
PanelPitchA/strip remap, uso=2 column mode, the preference-reset fix, work-stealing enablement (and later fixes) are
deliverables for the hipBLASLt/TensileLite product teams as well as graph content. Every fix is kept in two forms, current
as the fix improves: (a) a clean, reviewable, upstream-style patch series on its own pt/* branch with a short handoff note
(what it changes, bitwise and perf evidence, costs, limitations, tests); (b) a "remove X => add/modify Y" recovery pattern
in the graph (e.g. remove StaggerU => add remap node, with measured recovery and packing cost) that the graph should later
propose on its own for held-out cases. Recorded in _common.md and specs/graph-core.md; steered to pt-graph-core,
pt-codex-graph, pt-uso-col-parity, pt-codex-col-parity and pt-feature-enable-p3 via ORCHESTRATOR.md.

## 2026-12-16 06:38 PST - future phase: visualize the graph space (user)
Future goal: an interactive, self-contained viewer built in the repo (e.g. tools/graph_viz/) producing a static HTML file
opened locally, with no internal data leaving AMD machines. It shows nodes by kind, edges by type (constraint, derivation,
codegen, performance/substitution with sign and magnitude), recovery patterns, regime filters, and an "apply edit" mode
highlighting propagation and predicted delta for remove/add/rewire (e.g. removing StaggerU). For now, graph-core and
codex-graph must keep the graph in a stable, documented, visualization-ready JSON schema. No visualization session launched.
Recorded in specs/graph-core.md "Future phase: visualization".

## 2026-12-16 20:22-20:23 PST - solve the prediction problem with Origami as edge-weight backend (user)
Top priority before productizing the graph/viewer: solve prediction (held-out rank ~0.55 but magnitude not beating the zero
predictor; missing reuse term flips the M4 cap sign). 20:23 change of plan: do not build a new analytical model; use
Origami as the backend: delta = Origami(after) - Origami(before) on the same incumbent kernel. Extend Origami minimally for
missing mechanisms (StaggerU/USO/remap/channel camping, traversal-order L2/MALL reuse, split-K/Stream-K fixup, work
stealing), constants from specs/microbenchmarks. Counter validation on MI300X/MI355X (allowed clusters only). Kernel-disjoint
held-out, frozen predictions, rank + median |log| vs zero, noise-floor-resolved fraction; first baseline stock Origami.
Overrides 2026-12-15 22:10 "origami is a reference only". Origami not used for selection/substitution.

## 2026-12-16 20:25 PST - scope and role flip (user)
Structural edges fixed; Origami only for performance estimates on perf/substitution edges. Codex does the bulk of the engineering (pt-codex-origami, pt-codex-origami-ext); Claude (pt-graph-reuse) becomes the steering session, not the main implementer; pt-codex-handoff and pt-codex-review-5 continue.

## 2026-12-16 21:59-22:06 PST - north star, MI300X primary, parallel gfx1201 track, counters on clusters (user)
North star recorded at the top of _common.md and this file. MI300X (gfx942) is the primary target; MI355X and local gfx1201
are secondary, with gfx1201 kept progressing in parallel (local timing via gpu-lock, Origami analytical gfx1201 path,
counter checks on the clusters). All rocprofv3 counter work on allowed remote machines only. Retired cluster banned.
Reachability/counter check 22:00-22:06 PST: the 8x MI300X node, the MI300X Slurm partition and the MI355X Slurm partition
reachable; tiny rocprofv3 jobs returned SQ_WAVES, TCC_HIT_sum, TCC_MISS_sum on all three.
The phase-4 "MI300X primary refused" was neither a Slurm nor a policy refusal: an evidence-validation refusal. The
serialized sizeMapping showed XCC8 while the prediction assumed XCC1 from the kernel name (_WGMXCC1); the frame was
correctly not scored. Fix going forward: derive launch identity from the actual serialized mapping/packet, not names.

## 2026-12-17 09:55 PST - phase 8 launched (user 09:50)
Phase 8 from steer-7 verdicts and specs/phase8-mi300x-pool.md: (a) codex-split8 split-K sign/magnitude on kernel-disjoint MI300X panel; (b) codex-poolbatch pool utilization; (c) codex-gfx1201-axis replication; (d) claude-steer-8 steering plus determinism-edge regime condition and wave 2; (e) codex-review-9 tooling/ledger check.
- 2026-12-17 12:10 PST: phase 8 merged (4beef46c977); phase 9 = library-scale perf-delta prediction (perfwave9), Origami busy-rate term (busyrate9), tooling/smoke (graphfix9), gfx1201 perf deltas (gfx1201-9), handoff refresh (handoff9), steer-9, review-10.
- 2026-12-17 12:10 PST: phase 8 merged (4beef46c977); phase 9 = library-scale perf-delta prediction (perfwave9), Origami busy-rate term (busyrate9), tooling/smoke (graphfix9), gfx1201 perf deltas (gfx1201-9), handoff refresh (handoff9), steer-9, review-10.

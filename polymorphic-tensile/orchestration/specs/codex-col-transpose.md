# @NAME@: column-only USO, close the transpose kv8192 gap as a graph edit (Codex track)

Context: read specs/uso-col-parity.md, specs/codex-col-parity.md and the merged results on polymorphic-tensile: notes and graph/patterns for col-band-cap (pt/codex-col-parity, handoff pt/handoff-col-band-cap) and E1/E1g keep-start-count (pt/uso-col-parity, handoff pt/handoff-uso2-start-count). Column-only USO (uso=2) is at parity with StaggerU-on on most gfx1201 incumbents, but the transpose case at kv8192 is still +3.453% slower vs SU-on, and four other real repairs were too noisy to resolve. This is the remaining case-study gap, and the fix must also become a graph recovery pattern.

## Tasks
1. Using the graph (graph/graph-v2.json, tools/graph_core.py and the codex-graph model on origin/pt/codex-graph), identify which nodes/edges carry the transpose kv8192 cost under uso=2 with E1g and the band cap applied. Write the graph edit (remove/add node or rewire edges), the compensating parameter change read off the graph, and the predicted delta per cell, and commit them BEFORE any measurement.
2. Implement the minimal change on the same incumbent kernel (its own parameters or a minimal in-kernel/host codegen change). Prove the observed kernel/path at runtime and that column gates stay bitwise.
3. Measure locally under gpu-lock (short batches; the GPU is shared): ABBA vs SU-on with an A/A floor, fail-closed tooling. Re-measure the four unresolved repairs with enough repeats to resolve or bound them. Report predicted vs measured.
4. Deliver in two forms: (a) an upstream-style patch series on pt/handoff-col-transpose with a short handoff note for the hipBLASLt/TensileLite teams (change, bitwise and perf evidence, costs, limitations, tests); (b) a "remove X => add/modify Y" recovery pattern in graph/patterns/ plus a graph/edits/ record, stated so the graph can propose it for held-out cases.

## Done criteria
Edit and predictions committed first, then implementation, measured table with predicted vs measured, handoff branch and pattern. Then Phase: DONE with finalize-history output. If the graph predicts no parameter-level fix within noise, say so with evidence and set DONE with that negative result rather than searching.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change. Target is parity with StaggerU-on within noise.
- Origami is a reference only. Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; gate every such claim with bitwise checks.
- Always take gpu-lock for local GPU use; short batches. Keep host names/ssh aliases out of tracked files. Never print secrets.
- Never touch develop or upstream; push only to pt/@NAME@ and pt/handoff-col-transpose. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP.
- Evidence tooling must fail closed: reject missing/mismatched UID or index, failed validation, wrong grid/path, partial repeats, malformed records.
- Read the adversarial reviewer: git fetch origin && git show origin/pt/codex-review-2:polymorphic-tensile/sessions/codex-review-2/STATUS.md and its notes. Address corrections tagged with your session.

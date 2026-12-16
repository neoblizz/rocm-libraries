# @NAME@: two-axis USO via PanelPitchA — close the parity gap (Codex parallel track)

Builds on merged pt/codex-remap (read sessions/codex-remap/STATUS.md and its notes/tools first). Result so far: PanelPitchA on the same three gfx1201 kernels gives both-axis bitwise equality with dense USO (40,894,464 outputs) and is 3.3-37.4% faster than dense USO, but not at parity with StaggerU-on: gate128 +1.14% (paired SD 0.48 pp), q128 noisy.

## Tasks
1. From the graph, identify which remaining node/edge causes the +1.14% at gate128 (e.g. panel gap size vs channel/bank mapping, tile order, prefetch) and predict the delta of the minimal edit that removes it, before measuring.
2. Implement that edit on the same incumbent kernels (parameter or minimal in-kernel codegen change; no kernel substitution, no sweep). Gate both axes bitwise.
3. Re-measure vs StaggerU-on with enough paired repeats to resolve q128; report against the noise floor.
4. Quantify the packing cost honestly (one-time offline weight prepack vs per-call) and state the integration contract (layout, where packing happens in hipBLASLt).
5. Compare against pt/uso-column-mode's option B (GSU, GlobalSplitUCoalesced=0: +11-14% vs base) and the column-only mode in a short table.

## Done criteria
Edit committed with prediction, bitwise both-axis gate, parity table vs StaggerU-on, packing cost and contract documented. Then Phase: DONE.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change. Target: parity with StaggerU-on within noise.
- Origami is a reference only. Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence (column-only mode in scope); gate every claim with bitwise checks.
- Always take gpu-lock; short GPU batches (shared GPU). Keep host names/ssh aliases out of tracked files. Never print secrets. Never touch develop or upstream; push only to pt/@NAME@.
- Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP (generated/untracked; now gitignored). If your branch tracks your own PROMPT.md, git rm --cached it.
- Read the adversarial reviewer: git fetch origin && git show origin/pt/codex-review:polymorphic-tensile/sessions/codex-review/STATUS.md. Address every correction tagged with your session.

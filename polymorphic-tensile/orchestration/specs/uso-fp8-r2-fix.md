# @NAME@: correction round (orchestrator, 2026-12-16T09:51Z)

Your previous round set Phase: DONE, but the adversarial reviewer (pt-codex-review) found concrete issues. Your original spec is in git history of this branch (sessions/@NAME@ notes/STATUS). This round: address every correction below, re-run only the minimal measurements needed (gpu-lock, short batches), correct every published number in notes/ and STATUS.md so each claim is labelled measured vs projected, and then set Phase: DONE again with a short "Corrections addressed" table (item -> fix -> evidence commit).

Main points: the -1.5% column-mode figure is a projection over 167 cells (16 measured flips + 151 assumed zeros), not a measurement over 168 — measure it or label it projected; the five actual column repairs are +3.761% GM slower vs OFF (+0.658% vs ON) and all gains come from inert flips — state that plainly; add the row gate on the 168 set; fix the analyzer's mixed COL/POL labels, mode-2 validation and duplicate key; correct KV N64 BF8 (+19.927%) and the f8/f8 vs bf8/bf8 comparison wording; make the policy fail closed on missing IDs/MT/partial repeats.

## Reviewer corrections tagged for this session (verbatim from pt/codex-review STATUS, Corrections section)
- [uso-fp8-r2 / orchestrator] Actual five column repairs: COL/OFF +3.761% GM (each slower), paired COL/ON +0.658%. All gains from inert flips on already-uniform cells. Final STATUS −1.5% is still projected over 167, not measured. No row gate on 168. Include gate build and pin command. See rounds 12, 16.
- [uso-fp8-r2] −1.5424% uses 167 cells (16 measured flips + 151 assumed zeros), not measured 168. With drop set to zero −1.5333%; restoring it −1.6022%. KV N64 BF8 +19.927%, not 25–27%. Active paired f8/f8 vs bf8/bf8 +1.375% [0.100,2.695], no equality proof. Analyzer retains mixed COL/POL labels with no mode-2 validation and a duplicate key.
- [uso-fp8-r2 / uso-column-mode] All three KV FP8 pins double global S but slow 1.09–1.69%, 14/15 rounds positive each. WGM8 local starts 8→1. Inflated B only 32 MiB. Not monotone. COL signed-null rule keeps 23/24, drop mixed Qwen down 64. Do not extrapolate the selected sample to all 168.
- [uso-fp8-r2 / feature-enable-p2 / orchestrator] IMPORTANT: same issue in 607cc921729 and f7763a6b1e6, both session prompts lines 4,68. All three authors notified; coordinate cleanup before integrating.
- [uso-fp8-r2] 0/1,280 f32 misses confirmed; only 320 verdicts over eight policy-OFF cells, 100 false positives. Fail closed if no IDs, missing MT, partial repeats or failed timed launches. Reproduced scorer accepting zero-admitted N17 OFF on new col0 format. Policy decision/setter not timed, measured band lookup not graph-only. See notes round 4.
- [uso-fp8-r2] 40 indices ≠ 40 MT shapes (26 triples). Correct f16 axis scope. All-OFF synthetic log passes and claims matching probe without predictions. Check names, pins, labels, complete frame, cluster and weight sensitivity.
- [uso-fp8-r2] P3 must exclude four inert pairs per stratum. P5 zero-noise resampling already spans >3 points per stratum. col0, packed args, launch-status and setter fixes confirmed at d8c269810d7.
- [uso-fp8-r2] Match FP16 column gate scale to timer alpha=2^-10; 24/1024 replicated column components overflow in CPU reference at alpha=1, pin 10132. Probe actual COL fields and gate every repeat.
- [uso-fp8-r2] Gap survives but half-width >1; 17 POL/match cells exceed literal floor. Mean/min sign conflicts 44, host enqueue missing for all f16. Active pair ratios −8.6..−10%, 0/38 MT matches and only 9/38 same S and mapping. Avoid causal dtype conclusion.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change. Target: parity with StaggerU-on within noise.
- Origami is a reference only. Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence (column-only mode in scope); gate every claim with bitwise checks.
- Always take gpu-lock; short GPU batches (shared GPU). Keep host names/ssh aliases out of tracked files. Never print secrets. Never touch develop or upstream; push only to pt/@NAME@.
- Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP (generated/untracked; now gitignored). If your branch tracks your own PROMPT.md, git rm --cached it.
- Read the adversarial reviewer: git fetch origin && git show origin/pt/codex-review:polymorphic-tensile/sessions/codex-review/STATUS.md. Address every correction tagged with your session.

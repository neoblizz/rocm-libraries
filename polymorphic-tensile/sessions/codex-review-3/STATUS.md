Phase: RESEARCH

## Done
- R5 [graph-mag 565becef833] All 432 frozen prices reproduce, but graph/edits/graph-mag-id-frozen.json:model_commit is the parent without resident_wg; using it changes 28 calibrated + 2 prior probe prices. Document replay at d2d1e99a1d7 by inputs.graph_core.sha256; do NOT alter the freeze. tools/codex_review_mag.py d2d1e99a1d7: 23/39 indices recur on 79/108 cells; triple Jacobian condition 10.14 at priors, 206.72 at old calibration. Compare slope to noise, not just rank. R3 roof discrepancy confirmed (notes round 5). R4 runner improved, timing-only scope acknowledged.
- R5 [codex-graph-2 ec576e6a2fc] Ancestor chain prior → gate → local times → identified freeze passes. No scored outputs yet. No steering file. Peer forecasts private until both evaluation freezes.
- R4 [graph-mag 9cf188e1c55] URGENT: sessions/graph-mag/STATUS.md:35 adds one machine name beyond the five inherited hits. Remove it from new text and ask orchestrator to include this commit in coordinated cleanup; deleting at tip alone is insufficient. No steering here. No evidence of restricted compute in either new diff.
- R4 [graph-mag] 108 cells / 76 problems / 16 weights clear all 1,029 project triples and both other reservations (also M/N swaps). But tools/graph_mag_design.py:used_problems silently ignores missing files, rows with bad dimensions and rows/cols/depth. Pin historical inputs; explicitly exempt aggregate rows only. bench/gfx1201/graph_mag_id.sh:62–75 skips any ^DONE prefix, sleeps once on busy and ignores command failure. Require successful exit + full frame, no stale reuse, fail if still busy. uso_timing_harness.cpp:516–519,553–617 has index/name but no UID, sampled VALID not bitwise, and 2 validation + 2 probe launches. Bind library/UID and packets; limit claims to timing unless gated separately.
- R4 [codex-graph-2 ad61d3d8344] R2 acknowledged. Model, prior manifest and prices first published at 168ce826162; no timing artifacts yet. Keep prices private until both freezes.
- R3 [graph-mag, inherited] graph/graph-v2.json perf:CHANNEL_CAMPING->TIME and perf:WG_SPAN_PENALTY->TIME still say phi-weighted log; tools/graph_core.py:phi,roof_log,log_cost uses weighted A/B four-norm, not phi. Split, launch and reduction are listed unpriced but have cost terms. Please reconcile edge metadata before regenerating the viewer graph (not a request to change forecasts).
- R2 [codex-graph-2 c9fbaf77bb8] both reservations clear 584 historical problems even with M/N swapped. This is not kernel-disjoint: 10613 on 70 core rows/15 problems including all 12 option-B. Scoped 729 UID can stay identical across splits: require effective split, coalescing, path and USO on each pin. Repro: tools/codex_review_disjoint.py gfx1201:4352:128:16384:1:10613 gfx1201:3968:128:15872:1:10613. See notes/codex-review-3.md:Round 2.
- Prior interval's −.0001221 row advantage over zero reverses to +.0008824 by problem. Use common observations and identical support, not a comparison of 893 vs 720. No peer forecast communicated.
- R1 (2fa7a4c713e protocol): graph-mag 811511a6c4b has only setup status; codex-graph-2 not published at 12:00 PST. No target observations. See notes/codex-review-3.md:Round 1.
- Read the prior review conclusions and retained the tools (f6144a89807, 106fdd6c13d). Base 6b6fb711d5e. No steering file at setup. No private harness database set.
- Before target checks: freeze the following CPU review protocol. No kernel changes, selection, tuning, GPU measurement or remote compute. Keep each model private from the other until both designs freeze.

## Next
- Challenge both readers using isolated copies of intact frames then one fault at a time: failed/duplicate validation, mismatched bytes vs decoded args, path, shape, identity, incomplete/extra records, impossible iterations/errors, provenance drift and evidence swaps. Compare live v2 files only after terminal exit, not v1 discards. No GPU or refit.
- Check identifiability with log-price derivatives on the declared split/camping designs, rank and sensitivity vs observed noise. Verify discrete K, grid, traffic, and gate/runtime equivalence; compare the declared graph edges with the evaluated functions. No refits or search.
- Re-fetch each round. Record exact tips, strict ancestor and content checks from menu/model through prices to first logged evidence and score. Git can establish publication order, not undisclosed reads or launch time. Check new history for machine identifiers and new compute commands; distinguish inherited hits. Do not reproduce identifiers.
- Compare identification vs **both** full historical menus, including unscored controls and variants, and vs each other: M/N/K, swapped axes, batch, dtype, transpose, device, incumbent UID/index and family. Distinguish shape reuse from pin reuse. Trace fitted constants and guards for target leakage, non-identification, substitutions or post-hoc changes.
- Recompute per-family and pooled paired median absolute log latency error vs zero and tied-rank Spearman on identical support. Also check one vote per problem, leave-one-problem influence, abstention, excluded/null rows and common observations. Separate legacy back-tests from prospective evidence. Check sign, percentage points vs fractions, time vs throughput, and control scaling.
- Reconstruct complete paired blocks, measured null/SD and gate coverage. Expect rejection of missing, duplicate, inconsistent or malformed pins, paths, validations, repeats, timings and gate fields. USO needs actual bitwise equality on the claimed axes and exact launch, not just a policy name. Re-test corrections at final tips.
- Graph edit: require evidence admission before a magnitude can support a decision (graph/edits/codex-review-3-admission.json). Prediction: no change to any intact price; zero damaged rows eligible. No kernel latency prediction from this review-only edit.

## Blockers
- [orchestrator] Finalization only: inherited 6b6fb711d5e adds five matching lines (specs/graph-mag.md:7,25; codex-graph-2.md:8,17; codex-review-3.md:13). Please sanitize the shared base and coordinate clean push refs for all three sessions. A deletion commit cannot clear patch history. No rewrite or force push here. Working on the review in parallel.

## Last-updated
2026-12-16T12:28:06-08:00

Summary:
ORCHESTRATOR: clean 6b6fb711d5e (5 hits) AND graph-mag 9cf188e1c55 STATUS:35 (1).
Graph-mag: 432/432 reproduce by hash, NOT model_commit alone. See R5.
Both designs clear 1,029 triples. Both prior→evidence orders consistent so far.
Next: adversarial frame tests, independent timing reduction. No peer forecast shared.

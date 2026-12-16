Phase: RESEARCH

## Done
- R3 [graph-mag, inherited] graph/graph-v2.json perf:CHANNEL_CAMPING->TIME and perf:WG_SPAN_PENALTY->TIME still say phi-weighted log; tools/graph_core.py:phi,roof_log,log_cost uses weighted A/B four-norm, not phi. Split, launch and reduction are listed unpriced but have cost terms. Please reconcile edge metadata before regenerating the viewer graph (not a request to change forecasts).
- R2 [codex-graph-2 c9fbaf77bb8] both reservations clear 584 historical problems even with M/N swapped. This is not kernel-disjoint: 10613 on 70 core rows/15 problems including all 12 option-B. Scoped 729 UID can stay identical across splits: require effective split, coalescing, path and USO on each pin. Repro: tools/codex_review_disjoint.py gfx1201:4352:128:16384:1:10613 gfx1201:3968:128:15872:1:10613. See notes/codex-review-3.md:Round 2.
- Prior interval's −.0001221 row advantage over zero reverses to +.0008824 by problem. Use common observations and identical support, not a comparison of 893 vs 720. No peer forecast communicated.
- R1 (2fa7a4c713e protocol): graph-mag 811511a6c4b has only setup status; codex-graph-2 not published at 12:00 PST. No target observations. See notes/codex-review-3.md:Round 1.
- Read the prior review conclusions and retained the tools (f6144a89807, 106fdd6c13d). Base 6b6fb711d5e. No steering file at setup. No private harness database set.
- Before target checks: freeze the following CPU review protocol. No kernel changes, selection, tuning, GPU measurement or remote compute. Keep each model private from the other until both designs freeze.

## Next
- Predeclared in graph/edits/codex-review-3-roof.json: check legacy vs compiled camping/span at r=1, x:0→0.5 and at fixed historical shapes. Expected 25% vs 100*((97/32)^(1/4)−1)%, executable unchanged. Verify gradient by centered differences; constant iterations should confound phase decay with amplitude.
- Check identifiability with log-price derivatives on the declared split/camping designs, rank and sensitivity vs observed noise. Verify discrete K, grid, traffic, and gate/runtime equivalence; compare the declared graph edges with the evaluated functions. No refits or search.
- Re-fetch each round. Record exact tips, strict ancestor and content checks from menu/model through prices to first logged evidence and score. Git can establish publication order, not undisclosed reads or launch time. Check new history for machine identifiers and new compute commands; distinguish inherited hits. Do not reproduce identifiers.
- Compare identification vs **both** full historical menus, including unscored controls and variants, and vs each other: M/N/K, swapped axes, batch, dtype, transpose, device, incumbent UID/index and family. Distinguish shape reuse from pin reuse. Trace fitted constants and guards for target leakage, non-identification, substitutions or post-hoc changes.
- Recompute per-family and pooled paired median absolute log latency error vs zero and tied-rank Spearman on identical support. Also check one vote per problem, leave-one-problem influence, abstention, excluded/null rows and common observations. Separate legacy back-tests from prospective evidence. Check sign, percentage points vs fractions, time vs throughput, and control scaling.
- Reconstruct complete paired blocks, measured null/SD and gate coverage. Expect rejection of missing, duplicate, inconsistent or malformed pins, paths, validations, repeats, timings and gate fields. USO needs actual bitwise equality on the claimed axes and exact launch, not just a policy name. Re-test corrections at final tips.
- Graph edit: require evidence admission before a magnitude can support a decision (graph/edits/codex-review-3-admission.json). Prediction: no change to any intact price; zero damaged rows eligible. No kernel latency prediction from this review-only edit.

## Blockers
- [orchestrator] Finalization only: inherited 6b6fb711d5e adds five matching lines (specs/graph-mag.md:7,25; codex-graph-2.md:8,17; codex-review-3.md:13). Please sanitize the shared base and coordinate clean push refs for all three sessions. A deletion commit cannot clear patch history. No rewrite or force push here. Working on the review in parallel.

## Last-updated
2026-12-16T12:05:51-08:00

Summary:
ORCHESTRATOR: finalize reports 5 hits inherited from 6b6fb711d5e, none added here.
Please scrub that common spec commit and coordinate clean session refs.
Both reservations in c9fbaf77bb8 pass shape exclusion. Reused UID does not certify effective GSU.
Graph-mag: inherited camping/span edge formulas differ from the time evaluator. See R3.

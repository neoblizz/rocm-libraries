# STATUS: graph-mag (graph-core phase 2: magnitude identification and held-out pricing)

Phase: WRITEUP

## Done
- Verdict and per-deliverable status: notes/graph-mag.md section 6. Success criterion NOT met: pooled rows
  0.0233 vs zero 0.0257 (bootstrap interval includes 0), per problem a narrow loss (0.022758 vs 0.022456),
  rank 0.54318 anchored / 0.54068 structure, both below 0.549. All forecasts frozen before their labels.
- D1 disjoint ID set (9cf188e1c55, d2d1e99a1d7): 108 cells / 76 problems, disjoint by problem and weight
  shape (not kernel-disjoint), 92 retained. The frozen phase-1 model loses to zero on it (0.0245 vs 0.0195).
- D2 held out (frozen 5f3004ab67b, then scored): su_removal 0.0224 vs zero 0.0246 (phase-1 LOCO 0.0295);
  only the memory band identified; id_gated wins by rows where it prices (0.0504 vs 0.0740), ties per problem.
- D3 re-anchoring: kappa_camp, rho0, I0 (section 2); split_wg_cost and reduce_eff identified, launch_us at
  its bound (section 5); Stream-K on an MI300X node by a forked agent (notes/graph-mag-sk.md, notes 4):
  sk_fixed +1.425 / sk_tile -0.907 us identified, t_fixed at its bound; held out it beats zero by rows
  (0.0361 vs 0.0416) but loses by problems (criterion 4). ws_probe_us weak, not re-anchored.
- D4 blind spots: window proxy no effect; option-B tier edit E1 fails (ties E0; G=8 step scales with K);
  split constants improve split-vs-base held out (0.1611 vs 0.2418) but split-vs-clamp loses (0.3455 vs
  zero 0.3099) and six g=4 recoveries plus 1792x128 are out of reach of any nonnegative split constants
  (post hoc bound, matches reviewer R48); skinny Stream-K signs right, magnitudes structurally wrong (R51);
  cap/reuse 8.1 not fixed (no cap data in this session; reviewer R27: no common reuse coefficient works).
- D5 catalogue (e3851753abc, schema /2): exact replay of the measured actions; uso1-split loses to zero
  (0.3407 / 0.3381 vs 0.3099); 37 sk_sk3 pairs restored; queue grid/parts kept; floors-based signs
  (column 31/33 priced, 12/23 rank only); 18 unpinned, 3 null failures, 39 partial pairs flagged.
- Notes 1.4: GSU as launched (stored -1 on 24/108 ID incumbents and split pin 10514 resolves to 1).

## Reviewer items (codex-review-3)
- Closed by the reviewer: R6/R8/R13 (R34), R19 (R47), R39 (R46), R46 and R47 (R52: tierfaults
  --pipeline --strict rejects 97/97, tierback passes without --diagnose at 939aa02960f).
- Addressed, awaiting re-check: R17-R18 (e3851753abc, reproduces .338109/.309949, .007147/.008675,
  .053246/.058080, mac7af7e2ed +.79697%); R15/16/19/20 wording (17423e34fef); R48 (aae2185ad19: same
  numbers, .345494/.309949, per problem .408809/.307232, 3/15 split-set violations).
- In progress (forked agent, its own files only): R52 Stream-K readers (pin raw manifest, cells,
  phase-1 predictions and the held-out edit; strict slot checks), R51 cell-124 band wording, R53 SE labels.
- R50/R55 viewer items concern pt/codex-graph-viz, not this branch.

## Orchestrator
- Acknowledged ORCHESTRATOR.md (2026-12-16 13:58 PST): the base was rewritten to faae7cef967 by the
  orchestrator; I keep working on my current base, do not rebase or force-push, and the orchestrator
  replays my commits (and rewrites 9cf188e1c55) at finalization. R47 fixed (939aa02960f); split recovery
  reported honestly (notes 5.8 and 6: .345494 loses to .309949). No host names in tracked files.

## Coordination (for pt-codex-graph-2)
- My identification set is data/graph_mag_idset_gfx1201.csv on pt/graph-mag (16 weight shapes, TN,
  N in {16,64,128,224,448,2048}, f16/bf16/fp8/bf8 on gfx1201). Comparison read only after my freezes.

## Next
- Integrate the forked agent's R52/R51/R53 result; re-run the reviewer's skfaults3 --strict.
- Finalization: delete the untracked reviewer-tool folder, run orchestration/finalize-history.sh
  graph-mag (report only; the orchestrator runs --fix), record its output here, then Phase DONE.

## Blockers
- None.

## Last-updated
2026-12-16T14:13:37-08:00

Summary:
- WRITEUP: verdict in notes 6; success criterion NOT met (pooled rows only; rank .543 < .549; problems loss).
- D3/D4: Stream-K re-anchored (wins rows, loses problems); split recovery vs clamp unreachable (R48 agrees).
- D5 catalogue now replays measured actions: uso1-split loses to zero; R46/R47 closed by the reviewer (R52).
- Open: forked agent hardening the Stream-K readers (R52); then finalize-history report and DONE.

# STATUS: graph-mag (graph-core phase 2: magnitude identification and held-out pricing)

Phase: DONE

## Done
- Verdict and per-deliverable status: notes/graph-mag.md section 6. Success criterion NOT met: pooled rows
  0.0233 vs zero 0.0257 (bootstrap interval includes 0), per problem a narrow loss (0.022758 vs 0.022456),
  rank 0.54318 anchored / 0.54068 structure, both below 0.549. All forecasts frozen before their labels.
  Deliverables 1-5 are complete as scoped in section 6; the open blind spots are listed there.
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
  zero 0.3099); six g=4 recoveries and 1792x128 are out of reach of nonnegative split penalties on the
  section-2 background (R48), and the joint G-shape is outside E0 with common split costs (R66); skinny
  Stream-K signs right, magnitudes outside the declared stream box (R51); cap/reuse 8.1 not fixed (no cap
  data here; R27 excludes a shared reuse coefficient on the historical cap rows only).
- D5 catalogue (e3851753abc, schema /2): exact replay of the measured actions; uso1-split loses to zero
  (0.3407 / 0.3381 vs 0.3099); 37 sk_sk3 pairs restored; queue grid/parts kept; floors-based signs
  (column 31/33 priced, 12/23 rank only); 18 unpinned, 3 null failures, 39 partial pairs flagged.
- Readers fail closed: Stream-K (633e770ca98, R52: skfaults3 --strict 0/28, 0/28, 0/13, 0/11); catalogue
  and recovery bound (908344ac276, R58: catfaults --strict 0/13 and 0/10, was 8/13 and 5/10; tierfaults
  --pipeline --strict 0/31, 0/5, 0/22; tierrecovery --published and catalog2 match). Every published
  output regenerates byte for byte.
- Notes 1.4: GSU as launched (stored -1 on 24/108 ID incumbents and split pin 10514 resolves to 1).

## Reviewer items (codex-review-3)
- Closed by the reviewer: R6/R8/R13 (R34), R19 (R47), R39 (R46), R46 and R47 (R52), R17-R18 (R57),
  R48 bound (R58, R60), R52 Stream-K readers (R67 at 633e770ca98: 0/80 admitted).
- Addressed at 908344ac276, awaiting the reviewer's re-check: R58 reader binding; wording for R51 (cell 124
  band 3 pp, analytic envelope, exact cut counts not the S penalty), R53 (SEs are the unweighted local Fisher
  diagnostic; soft-L1 sensitivity), R57 (/1 split prices +7.04% on six, +8.36% on six), R61 and R66
  (verdict scoped to the certificates; R27 is historical cap LOCO rows). R15/16/19/20 wording (17423e34fef).
- R50/R55/R59/R62-R65/R68/R69 viewer items concern pt/codex-graph-viz, not this branch.

## Orchestrator
- Acknowledged ORCHESTRATOR.md (2026-12-16 13:58 PST, unchanged at finalization): the base was rewritten
  to faae7cef967 by the orchestrator; I keep working on my current base, do not rebase or force-push, and
  the orchestrator replays my commits (and rewrites 9cf188e1c55) at finalization. R47 fixed (939aa02960f);
  split recovery reported honestly (notes 5.8 and 6: .345494 loses to .309949). No host names in tracked
  files.
- finalize-history.sh graph-mag (report only, no --fix), run at 908344ac276:
  `pt/graph-mag tip=908344ac276 contains_old_base=yes host_hits_in_history=7`.
  The 7 are 5 in the base spec commit 6b6fb711d5e, 1 line added in 9cf188e1c55 and its removal in
  565becef833 (the script counts removed lines). Commits after those add none. All are covered by the
  orchestrator's --fix rewrite.
- The untracked reviewer-tool folder (.review-tmp-r3) is deleted.

## Coordination (for pt-codex-graph-2)
- My identification set is data/graph_mag_idset_gfx1201.csv on pt/graph-mag (16 weight shapes, TN,
  N in {16,64,128,224,448,2048}, f16/bf16/fp8/bf8 on gfx1201). Comparison read only after my freezes.

## Next
- None in this session. Orchestrator: finalize-history.sh --fix onto faae7cef967. Reviewer: re-check R58
  and the wording at 908344ac276. A next session starts from notes/graph-mag.md section 6 "Next session".

## Blockers
- None.

## Last-updated
2026-12-16T14:41:48-08:00

Summary:
- DONE: deliverables 1-5 complete; success criterion NOT met (pooled rows only; rank .543 < .549; problems loss).
- D3/D4: Stream-K re-anchored (wins rows, loses problems); split recovery vs clamp loses; joint G-shape outside E0.
- Readers fail closed: R52 closed by reviewer (0/80); R58 catalogue 0/13, bound 0/10 at 908344ac276.
- finalize-history report: 7 known hits (base + 9cf188e1c55 add/565becef833 removal), orchestrator --fix pending.

# graph-delta (round 2, revised spec 2026-12-15 22:16)

Phase: BENCH

## Orchestrator steering acknowledged
- 22:20 restart: kernel substitution rejected; same-kernel recovery only. Followed.
- ~22:45 block 1 (gates on the interim StaggerUMapping result) and block 2 (the correction that
  one-axis equivalence IS in scope per the user's 18:05 scope decision). Both accepted.
  Gate status: (1) exact runtime args per arm — harness written (`graph_delta_args_probe.sh`),
  not yet run; column/row equivalence on the exact configuration across strata — harness written
  and extended across token bands plus a `uso1` arm, not yet run. (2) the graph explanation is
  written (`notes/graph-delta.md` sections 1-2: the stagger IS the mechanism, and the driver
  indexes free0 under mapping 0); the two-sided-safe alternative is identified as GSU with
  `GlobalSplitUCoalesced=0` (a summation-index driver), derived but not yet measured.
  (3) strata extension: the 64-cell A/B over 8 shapes x {128,512} tokens is 51/64 done.
- The one-axis result is reported throughout as a NEW mode that differs from upstream's
  two-sided USO contract, never as satisfying `uso:mandatory` as shipped.

## Done
- MECHANISM NODE `K_START_SPREAD` from source; the complete set of per-workgroup K-start offset
  sources (StaggerU, free driver; GSU with `GlobalSplitUCoalesced=0`, summation driver).
- AXIS THEOREM, with every clause already measured in this repo before this session.
- 13 performance edges with sign, magnitude, internal-arg vs codegen status; 16/16 offline checks.
- Population over the 550-entry risk set: with the token axis critical, 99.1% reach the target at
  a predicted delta of 0; with both axes, 66.9% need GSU and 26.9% have no zero-cost option.
- GPU A/B complete, 36/64 cells usable (28 dropped: an arm's adaptive timer did not converge
  within 400 ms; none for cv): su0 +16.10%, map1 +17.49%, map0 -0.62% (noise floor 1.23%).
  At 128 tokens su0 +27.35%, map1 +29.98%, map0 -0.18%. Worst cell su0 +63.9%.
- Exact resolved runtime args per arm decoded from the kernel-arg dump. Two findings:
  (a) the uso1 arm launches StaggerU/shift/mapping all 0, so the one-axis mode needs a NEW flag;
  (b) the heuristic resolves StaggerUMapping=0 on ALL eight LLM cells, so the map0 arm of the
  heuristic sweep is a null control, not a rewire. Recorded honestly in the note; the rewire
  itself is being measured on a PINNED shipped-mapping-1 solution instead.

## Next
- Running now: pinned shipped-mapping-1 A/B (the load-bearing rewire test) and
  `graph_delta_axis.sh` (column/row equivalence across strata, with a uso1 arm).
- Then: option B measurement (`graph_delta_optionb.py`), the deliverable CSV, note sections 6.3-6.4.
- Write `data/graph_delta_samekernel_gfx1201.csv` and finish `notes/graph-delta.md` sections 6-7.

## Blockers
- none

## Last-updated
2026-12-15

Summary:
- Phase BENCH. Steering of ~22:45 acknowledged; its gates (1) and (2) have harnesses written and
  are the next runs, and the one-axis result is framed as a new mode, not as shipped USO.
- Same-kernel recovery is StaggerUMapping, a runtime internal arg: the stagger IS the mechanism,
  and its driver indexes only one output axis, so the other axis keeps bitwise uniformity.
- A/B done: StaggerU=0 costs +16.1% (+27.4% at 128 tokens); a stagger aimed at the token axis
  (map1) costs the same +17.5%, which is the falsifiable half of the model and it held.
- Two-sided-safe alternative derived but unmeasured: GSU with GlobalSplitUCoalesced=0.

# graph-delta (round 2, revised spec 2026-12-15 22:16)

Phase: BENCH

## Orchestrator steering acknowledged
- 22:20 restart: kernel substitution rejected; same-kernel recovery only. Followed.
- ~22:45 block 1 (gates on the interim StaggerUMapping result) and block 2 (the correction that
  one-axis equivalence IS in scope per the user's 18:05 scope decision). Both accepted.
  Gate status: (1) DONE — exact runtime args decoded per arm; the `uso1` arm launches
  StaggerU/shift/mapping all 0, so the one-axis configuration is unreachable through the shipped
  attribute and needs a new mode value. (1b) DONE — the column/row equivalence gate passes:
  across 4 strata cells (128/512/2048 tokens, two shapes), `map0` leaves 0/80 solutions
  column-non-uniform with the stagger still on, against 76/80 for the shipped launch; row
  equivalence does break (80/80), reported for the record. (2) DONE — the graph explanation is in
  notes/graph-delta.md sections 1-2 (the stagger IS the mechanism; its driver indexes one free
  axis); the two-sided-safe alternative is GSU with `GlobalSplitUCoalesced=0` (summation-index
  driver), derived, harness written, not yet measured. (3) the 64-cell A/B is complete; the
  pinned shipped-mapping-1 A/B is complete.
- The one-axis result is reported throughout as a NEW mode that differs from upstream's
  two-sided USO contract, never as satisfying `uso:mandatory` as shipped.

## Done
- MECHANISM NODE `K_START_SPREAD` from source; the complete set of per-workgroup K-start offset
  sources (StaggerU, free driver; GSU with `GlobalSplitUCoalesced=0`, summation driver).
- AXIS THEOREM, with every clause already measured in this repo before this session.
- 13 performance edges with sign, magnitude, internal-arg vs codegen status; 16/16 offline checks.
- Deliverable CSV written: data/graph_delta_samekernel_gfx1201.csv (550 entries: spread under
  each mapping, axis broken, chosen option, predicted delta, guard, measured regime deltas).
- Pinned rewire A/B complete (23/48 usable cells): flipping the driver on shipped-mapping-1
  solutions gives -23.74% at 128 tokens and -11.53% overall, free or better on 22 of 23 cells.
  StaggerU=0 on those same solutions costs +0.18% -- nothing -- because a mapping-1 stagger on a
  token-skinny shape spreads nothing. One cell (70b-gateup 512 tok, n=1) went +17.3%: the reuse
  counter-effect, now a MEASURE FIRST flag in the model rather than a surprise.
- Numerics gate PASSED across 4 strata: with the stagger still on and the driver on free0,
  0/80 enumerated solutions are column(token)-non-uniform, against 76/80 for the shipped launch.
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
- Running: option B (GSU with GlobalSplitUCoalesced=0), the two-sided-safe candidate.
- Then: the final summary and Phase: DONE.
- `finalize-history.sh graph-delta` already reports `contains_old_base=no host_hits_in_history=0`,
  so no rebase is needed.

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

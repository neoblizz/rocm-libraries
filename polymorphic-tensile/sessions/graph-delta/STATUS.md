# graph-delta (round 2, revised spec 2026-12-15 22:16)

Phase: BENCH

## Done
- Orchestrator steering read and acknowledged: kernel substitution is a baseline only.
- MECHANISM NODE `K_START_SPREAD` defined from source, with every per-workgroup K-start offset
  source enumerated (tools/graph_delta.py `mechanism`, graph/graph-delta.json).
- AXIS THEOREM derived: a free-index offset driver breaks that output axis; a summation-index
  driver breaks neither. The kernel has exactly two offset sources: StaggerU (free driver) and
  GlobalSplitU with GlobalSplitUCoalesced=0 (summation driver, KernelWriterAssembly.py:6198-6212).
- 13 performance edges into the mechanism, with sign, magnitude and internal-arg vs codegen status.
- Per-entry option model + guard; 16/16 offline checks pass against recorded data.
- Over data/benchset_gfx1201.csv with the token axis critical: 99.1% of entries reach the target at
  a predicted delta of 0 (60.7% no change at all, 32.2% a runtime mapping flip, 6.2% already inert).
- GPU A/B running: base vs su0 vs map0 vs map1, ABBA, 4 repeats, LLM shapes at 128/512 tokens.
  Interim (5 cells): map0 +0.45% (noise floor 0.87%), su0 +14.65%, map1 +23.90%. All three
  predictions holding.

## Next
- Finish the 64-cell A/B sweep; run graph_delta_axis.sh (numerics: map0 must restore column
  uniformity with the stagger still on); write data CSV and notes/graph-delta.md.

## Blockers
- none

## Last-updated
2026-12-15

Summary:
- Phase BENCH. Same-kernel recovery found: it is StaggerUMapping, a runtime internal arg.
- Axis theorem: StaggerU breaks only the axis its driver indexes, so aiming the driver at the
  non-critical free axis keeps the full channel spread and the needed bitwise uniformity.
- Interim GPU A/B: map0 = +0.45% vs the StaggerU-on baseline (floor 0.87%); StaggerU=0 = +14.65%.
- For the two-sided contract the only safe spread source is GSU with GlobalSplitUCoalesced=0.

# graph-delta (round 2, revised spec 2026-12-15 22:16)

Phase: DONE

## Orchestrator steering acknowledged
- 22:20 restart: kernel substitution rejected; same-kernel recovery only. Followed throughout.
- ~22:45 block 1 (gates on the interim result) and block 2 (the correction that one-axis
  equivalence IS in scope). Both accepted and discharged:
  - **(1) exact runtime args per arm — DONE.** Decoded from the kernel-arg dump
    (`graph_delta_args_probe.sh` + `graph_delta_args_parse.py`). The `uso1` arm launches
    StaggerU/strideShift/mapping all 0, so the one-axis configuration is **unreachable through
    the shipped attribute** and needs a new mode value. Also found: the heuristic resolves
    mapping 0 on all eight LLM cells, which made the first A/B's `map0` arm a null control —
    recorded as such, and the rewire re-measured on pinned mapping-1 solutions instead.
  - **(1b) column/row equivalence gate — PASSED.** 4 strata cells (128/512/2048 tokens, two
    shapes): with the stagger still on and the driver on free0, **0/80** solutions are
    column(token)-non-uniform, against **76/80** for the shipped launch. Row equivalence does
    break (80/80), reported for the record as asked.
  - **(2) the graph explanation — DONE** (notes/graph-delta.md sections 1-2). The stagger IS the
    mechanism; its driver indexes one free axis. The two-sided-safe alternative is GSU with
    `GlobalSplitUCoalesced=0` (summation-index driver): derived from source, **not measured** —
    the attempt failed as a controlled test and is reported as a failure, not a result.
  - **(3) strata extension — DONE.** 64-cell A/B over 8 shapes x {128,512} tokens plus a
    48-cell pinned A/B, ABBA, 4 repeats, measured noise floor, all under gpu-lock in short batches.
- The one-axis result is framed throughout as a NEW mode, never as satisfying `uso:mandatory`.

## Done
- MECHANISM NODE `K_START_SPREAD` from source, with the complete set of per-workgroup K-start
  offset sources: StaggerU (free driver) and GSU+`GlobalSplitUCoalesced=0` (summation driver).
- AXIS THEOREM: a free-index offset driver breaks only the output axis it indexes; a
  summation-index driver breaks neither. Every clause already measured in this repo.
- 13 performance edges with sign, magnitude and internal-arg vs codegen status
  (`tools/graph_delta.py`, `graph/graph-delta.json`); 16/16 offline checks pass.
- Deliverable `data/graph_delta_samekernel_gfx1201.csv` (550 entries): spread under each mapping,
  axis broken, chosen option, predicted delta, guard, measured regime deltas. With the token axis
  critical: 60.7% need no change, 31.8% a free runtime mapping flip, 6.2% already inert, 0.4%
  flagged MEASURE FIRST, 0.9% need option B. Nothing falls back to eating the loss.
- Measured: `StaggerU=0` costs +16.1% geomean (+27.4% at 128 tokens, worst cell +63.9%); a
  stagger aimed at the token axis costs the same +17.5%; on pinned mapping-1 solutions the flip
  gains -23.7% at 128 tokens and -11.5% overall, free or better on 22 of 23 cells.
- notes/graph-delta.md: mechanism, theorem, edges, edit, population, validation, the proposed
  axis-aware mode, limitations, and a predicted-vs-measured scorecard (6 of 8 hold, 1 partly
  falsified and folded back into the guard, 1 unmeasured and labelled).
- `finalize-history.sh graph-delta`: `contains_old_base=no host_hits_in_history=0`. No rebase needed.

## Next
- Option B (GSU with `GlobalSplitUCoalesced=0`) needs a device-library build with one solution
  regenerated at GSU>1, everything else held. Written up as the open item, not as a result.

## Blockers
- none

## Last-updated
2026-12-15

Summary:
- Phase DONE. Same-kernel recovery is `StaggerUMapping`, a runtime internal arg: the stagger IS
  the spread mechanism, and its driver indexes only one output axis.
- Measured: StaggerU=0 costs +16.1% (+27.4% at 128 tokens); the flip gains -23.7% at 128 tokens
  on pinned mapping-1 solutions and is free or better on 22 of 23 cells.
- Numerics gate passed: 0/80 column(token)-non-uniform with the stagger still on, vs 76/80 shipped.
- Stated plainly: this is a NEW one-sided mode, not shipped uso:mandatory; and option B (the
  two-sided-safe GSU route) is derived from source but unmeasured - the attempt failed and says so.

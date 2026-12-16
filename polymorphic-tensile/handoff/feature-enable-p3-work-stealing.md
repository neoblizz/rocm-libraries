<!--
Copyright Advanced Micro Devices, Inc., or its affiliates.
SPDX-License-Identifier: MIT
-->
# Handoff: work stealing on the incumbent (logic-level edit; no library patch)

**No patch series.** Enabling work stealing needs no host or codegen change, so there is no
library code to hand off. The edit is a solution-parameter (logic) change on the incumbent's
Stream-K variant. It also measured no production win, so we recommend **not** shipping it.

The one library fix found while enabling it, swizzled-A Stream-K correctness, is handed off
separately: `handoff/feature-enable-p3-cell38-dtv-swizzle.md`, branch
`pt/handoff-cell38-dtv-swizzle`.

Research record: `polymorphic-tensile/notes/feature-enable.md` §12 on `pt/feature-enable-p3`.
Graph records:
- `graph/edits/feature-enable-p3-ws-dynamic-rewire.json`;
- `graph/edits/feature-enable-p3-persistent-fixed-cost.json`;
- `graph/edits/feature-enable-p3-sk3-static-streamk.json`;
- the pattern `graph/patterns/feature-enable-p3-ws-enable.json`.

## What the edit is, and why phase 2 never ran stealing

Phase 2 requested `WorkAssignment = Hybrid` with `WorkQueueStealing = 1`. The host ran every such
launch as `StaticGrid` [V]:

- **Hybrid stays static unless asked.** For Hybrid, `streamK5EffectiveDynamic`
  (`tensilelite/src/ContractionSolution.cpp:6278-6330`) chooses dynamic only through the API
  tile-scheduling mode, or an SM-count target. That mode defaults to OFF:
  - `tensilelite/include/Tensile/ContractionProblem.hpp:272`,
    `m_streamKTileSchedulingMode = 0`;
  - `library/src/amd_detail/rocblaslt/src/include/handle.h:467`,
    `streamk_tile_scheduling_ext = 0`.

  With it OFF, the result is "api-off-static" (6307-6313).
- **The effective assignment follows.** At `ContractionSolution.cpp:6717-6726`, the effective
  work assignment is DynamicWorkQueue only if `hasDynamicAssignment()` or that dynamic result
  holds. Otherwise it is StaticGrid, which has no queue and no stealing.

So the edge was missing in the phase-2 graph ("Hybrid + WQS = 1 → stealing"), not in the host. The
edit:
- sets `WorkAssignment = DynamicWorkQueue`, dynamic by construction (`hasDynamicAssignment`), on
  the incumbent's Stream-K variant;
- adds `WorkQueueStealing = 1` for the stealing arm.

Stealing is valid only with DynamicWorkQueue or Hybrid.

## Evidence

**The path ran [M].** The launch summaries report `EffectiveWorkAssignment = DynamicWorkQueue` on
every sk4 and sk4_ws arm.

Certified per-XCC MFMA counts (rocprofv3, profiler contract v8) were taken on a synthetic
tail-imbalance case: cell 11's kernels at M = 304, N = 1024, K = 16384, f8, with the persistent
grid capped at G. With stealing on, whole tiles move between XCDs compared with the arm without
stealing:
- At G = 14, 13–14 tiles net in each of three repeats. The placement-free lower bound is 7/6/7
  (codex-review-2 round 48), and only G = 14 gives one.
- Larger counts, such as 19–21 ring steals at G = 14 or 13–18 at G = 15, assume that XCC q runs
  queue q. They stay conditional.
- The counters come from separate profiled launches. They show that stealing runs on this kernel
  at that cap, not that it ran in each timed block below.

**Fingerprint [M], ABBA.** Predictions frozen at 445f17d9415 before measuring.
Sources: `data/feature_enable_p3_fingerprint_{pred,measured}.csv`.

| cap G | predicted S/Q | measured S/Q (mean) |
|---:|---:|---:|
| 14 | −15.79% | −15.94% |
| 15 | −31.58% | −31.58% |
| 16 | 0 | −0.11% (within the floor) |

**Production [M].** There are 23 S/Q pairs on the incumbents, from the v5 ABBA recording with
compiled identities (`analyze --ids`): 13 on gfx942 and 10 on gfx950. Sources:
`data/feature_enable_p3_measured_gfx{942,950}.csv`, column `ws_vs_q_*`.
- **Wins:** none.
- **Losses:** S is slower than Q on every metric on 6 gfx950 cells: 5, 8, 9, 10, 28 and 30, by
  +1.8% to +7.7%.
- **As predicted:** 16 pairs have a mean within the floor (S/Q = 0 for balanced queues). On 4 of
  them other metrics still leave the floor: gfx942 cell 41 (matched +1.74% and two blocks, against a
  1.69% floor) and one block each on gfx950 cells 11, 25 and 26.
- **Unresolved:** 1 pair, gfx942 cell 14: +2.08% mean, +2.03% min-call and +2.32% matched against
  a 1.73% floor, but one of its six blocks, +1.39%, is inside the floor.

The six cells where an edit is enabled all pick the **static** Stream-K edit (sk3), not a dynamic
arm. Changes vs the incumbent:
- gfx942 cells 11, 12 and 15: −86.0%, −42.1% and −26.2%;
- gfx950 cells 11, 25 and 26: −63.4%, −38.1% and −38.7%.

**When stealing helps.** Only when the per-queue work is unequal at the tail, as in the capped
fingerprint grids. At cap 304, the production cells' queues carry equal work per XCC (S == Q per
XCC), except cells 3 and 26, where Q itself is unequal per queue. So in production, stealing only
adds cost.

## Costs

The costs are per launch, inside the persistent loop: queue pops (atomics) and, with stealing, the
neighbour-queue probes.

Device time [M], from certified rocprofv3 traces on the five gfx950 cells whose decomposition
equals the incumbent's (S0):
- sk4_ws over sk4: +0.34 to +0.81 µs;
- sk3 → sk4 → sk4_ws: +0.16 to +3.61 µs over the incumbent, in the order sk3 < sk4 < sk4_ws in
  every cell.

This is +2% to +17% on 8–20 µs kernels. Source: `data/feature_enable_p3_devtime_gfx950.csv`.

Workspace: dynamic partial-tile slots appear only when tiles split
(`ContractionSolution.cpp:8208-8213`, `idealWorkspace = partialTileSize(dyn.partialSlots())`).

## Limitations

- Two architectures (gfx942 and gfx950) and 23 production pairs.
- On gfx942 the S0 cost is resolved on cell 3 only: sk4 +1.17% and sk4_ws +1.47%, against the
  1.0% A/A floor. Cell 8's 6.1% floor is too wide to see it.
- The per-XCC counts beyond the G = 14 lower bound depend on the logical-to-physical XCC mapping.
- The production enables (sk3) are logic edits on specific entries, and this note does not
  include them as a library patch. Their guarded evidence is the `cell_enable = sk3` rows of the
  measured tables.

## Tests

No library tests: there is no library change. The evidence tooling is tested in
`polymorphic-tensile/tools/test_fe_guard.py` (13 tests: reducer, `--ids` contract, profiler
frames, reviewer harnesses).

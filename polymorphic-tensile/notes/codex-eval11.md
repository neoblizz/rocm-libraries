# Phase 11: independent MI300X evaluation

Paths below are relative to `polymorphic-tensile/` unless otherwise noted.
This session registers and measures **one forced edit on the same incumbent**.
It does not produce forecasts, choose a kernel, change a price or tune a parameter.

## E1. Proposed claim and command, December 17, 2026, before drawing

**Proposed to steering and builders.** Keep `notes/codex-eval10.md:E1,E24,E34`:
304-CU gfx942, static grid, both axes protected by USO1, S (automatic
split) → T (GSU = 1 if S > 1, else GSU = 2). Keep the main body, tile,
DepthU, layout, strides and problem. Bind GSU, grid, workspace and any
helper to the serialized launch, **not** the symbol spelling. No assembly
edit: compare CPU launch packets, then gate every arm untimed, then gate
again in the locked suite. Refusals are visible, never replaced after
registration. No local GPU, including during CPU replays.

* **GA2 confirmation** (S28 row 4): batch 1, 1 → 2 only. Propose
  F2+GA3 minus F0; also F2+GA3 minus Fp and minus F2, and the restriction
  to in-profile post helpers. Request `codex-add11` as forecaster.
* **P3**: 1 → 2 only. One independent additions price minus the locked
  comparator (Fp for GA3, F2+GA3 for GA2). Cross a pre-timing base-time
  proxy with the T allocation, not observed latency or transferred bytes.
  Report GA × batch, each margin, and the joint cells. Do not use
  required workspace as a measurement of partial traffic.
* **P2 extensions**: separate L-style draws by type, layout, tile area and
  size, including both directions where eligible. Request `codex-cover11`
  supply the releases, typed packer/probe, validation interface and
  forecasts as in `b0309d26486:notes/codex-cover11.md:C1`. Report GA3
  Fp versus F0, GA2 F2+GA3 versus F0, and each versus zero. Show both
  directions and the L margins. Do not interpret identical forecasts as
  independent evidence for a pressure effect.

**Measure** median absolute natural-log ratio error of the candidate minus
the comparator, and versus the zero-change predictor, on the same first
passes. No filtering by measured effect size. Recompute both medians in
10,000 paired body draws with replacement; percentile 95% interval,
upper endpoint strictly below 0 for improvement. Report Spearman rank
correlation (undefined for a constant) and fraction resolved under
`tools/eval10/score.py:resolve`, including the small-effect repeat rule.
Use the same-GPU, fresh-process repeat barrier and 8 × ABBA/BAAB blocks
with 4 warm and 48 hot per slot (`tools/perfwave9/worker.py:dispatch`,
`tools/perfwave9/trace.py:slots`). Show S9.4 by cell, not as a dispatch
authorization. Lock each panel's inference seed, exact restrictions and
repeat IDs with the plan/jobs before timing. Secondaries are marginal
diagnostics, never an alternative primary.

**P7.** Propose `graph/eval11/<panel>-{plan.json,kernels.json,packets.tsv}`
using L2's separate kernel directory (hash the plan **without** expansion).
Request peer `ptq freeze` + push with plan hash, packet-stream hash,
method order and one UID/body-bound `delta_pct.gsu_strict.edit` vector
per ID in `rows`, expressed as 100 × (T/S − 1); no implicit zero fill.
Verify the origin commit, registry and bytes, then freeze and push a
separate evaluator receipt. Use `orchestration/bin/ptq timed` on all eight
pool devices via `tools/perfwave9/worker.py:pool`. The **first** publication
after acquisition is a SHA-256 commitment to the exact label file, not a
score or trace. No durations, results or qualitative hints to peers with
open forecasts. Reveal only after witnessing **all** open peer freezes on
origin, not just the forecast on the timed panel. Require commitment
replay before publishing labels, traces, scores and graph evidence.

## E2. Supply warning [CPU inventory, no measurement]

Initial continuation of `tools/eval10/library.py:history,after_l,schedule,candidate`
with `tools/detaxis/registry.py:expand` through L2: 21,395 UIDs, 11,779
symbols, 10,996 bodies, 10,922 problems excluded. In the 30 old L files
the unchanged L screen leaves **no** fresh GA2 additions. Among otherwise
eligible batch-one additions, 11 GA2 bodies have nonzero cache hints,
four fall outside L's matrix/workgroup contract. 309 GA3 bodies remain
before problem conflicts. This is a capacity check, not a registration.
Investigate scope with steering before declaring GA2 or batch support.

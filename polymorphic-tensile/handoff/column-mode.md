# Column-only uniform summation and preference reset

The common prefix of `pt/handoff-uso2-start-count-r9`, `pt/handoff-col-band-cap-r9`
and `pt/handoff-col-transpose-r9` is one series, not three independent copies:

| Range (code, tests) | What to review |
|---|---|
| `9adc6cf7502..0aabd58851b` (`750d09174d6`, `0aabd58851b`) | Column-only mode 2, not a change of default. |
| `0aabd58851b..3d1da8200b1` (`054fadc91aa`, `3d1da8200b1`) | Undo an explicit C++ preference on a reused object. Take both ranges. |
| `3d1da8200b1..61f681ea6d0` (test only) | Initialize size hints on the fresh grouped reference, never clear the cache under test. |

**December 17 refresh.** All [three host series](../notes/codex-handoff9.md#workstation-replays)
reproduced 12/12 discriminating single resets and both descriptor precedence
checks on gfx1201. See `graph/edits/codex-handoff9-refresh.json:measured_delta`
(`clients_gfx1201` for the original tips, `r9.local` for their replacements).
The [phase 8 OFF/USO1 check](../notes/codex-handoff9.md#what-phase-8-qualifies)
found no protected-axis breaks across 2,002 MI300X incumbents; on gfx1201,
391/391 active f32 driver axes **broke**. That distinction explains why
mode 2 removes the N dependency. It does not test reset or qualify an
explicit mode-2 request for substitution by OFF.

**Grouped test correction.** The [first MI300X retry](../notes/codex-handoff9.md#grouped-cache-reference--original-failure)
found eight rejected fresh calls. **Withdraw 8/8 discrimination** in that
run: it compared written output with an unwritten reference. This test
changes an effective mode on a reused C descriptor. It does not test
the separate C++ preference reset below. `61f681ea6d0` adds one test-only
query per transition and keeps the same `result.algo` for every launch
(`projects/hipblaslt/clients/tests/src/grouped_matmul_gtest.cpp:smoke_UsoModeChangeRebuildsCachedLaunch`).
On the MI300X parent, all eight fresh references failed. On the corrected
prefix and each `-r9` tip, 8/8 reused outputs matched valid fresh outputs,
but **0/8** first and second outputs differed. The packed launches had no stagger. Only the
[separate CPU probe](../notes/codex-handoff9.md#grouped-cache-reference--original-failure)
distinguished stale cache logic; the GPU fixture cannot establish that.
See `graph/edits/codex-handoff9-refresh.json:measured_delta.grouped_gfx942.reference_repair,r9.series`.

**Contract.** Mode 1 retains both axes. Mode 2 promises only identical
output columns for identical columns of op(B), with other inputs uniform
along that axis. It permits different rows and different output bytes
from mode 1. The host keeps K rotation but drives it from the M tile.
See `projects/hipblaslt/library/include/hipblaslt/hipblaslt.h:HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT`
and `tensilelite/src/ContractionSolution.cpp:calculateAutoStaggerU,calculateGroupedAutoStaggerU`
under the same component. The mode must survive cache keys, routing and
mixed groups. The strictest member wins (1 before 2 before 0).

**Why the reset matters.** A default preference (−1) after a 0 or 2
override used to retain the override. Restore the last `setProblem`
mode **and** key, or each grouped problem's own mode. Cost: two saved
integers per single object and a vector of member modes for grouped
objects, with an O(group size) copy. No extra GPU code, packing, launch
or tensor workspace. See `library/src/amd_detail/rocblaslt/src/tensile_host.cpp:recordSetProblemUniformSummationOrder,applyUniformSummationOrder`.
No speed claim for restoring required semantics.

**Evidence** (gfx1201, ROCm 7.2; `db6dd744142`, paths under `polymorphic-tensile/`):

* `bench/gfx1201/results/uso_col_gate_{pin,heur}_summary_gfx1201.csv:2–193,2–97`:
  three repeats; mode 2 passed columns on 24/24 pinned and 16/16 heuristic
  cases but rows on just 1/24 and 1/16. These are hash checks. On the
  heuristic panel the modes can already have identical launch words.
* `notes/uso-column-mode.md:353–377` and `bench/gfx1201/results/uso_col_ab_heur_summary_gfx1201.csv:2–65`:
  mode 2 vs shipped StaggerU-on +0.75% geomean with strict filtering
  (39/64 repeat-cells, null SD 4.60 pp on 39 controls), +1.64% with slot
  filtering (SD 7.75 pp on 57 nonempty controls). Too noisy for equivalence.
  On the distinct stress panel,
  unbounded mode 2 costs +11.543% on 10555 at 28672×512×8192
  (`data/uso_col_parity_inproc_summary_gfx1201.csv:8`, floor 1.437 pp).
* `notes/uso-column-mode.md:800–831`: reset failed before the fix;
  afterwards all 12 single cases distinguished the override, restored
  the fresh output bytes and key, and grouped state returned to [1,2].
  Grouped state is not a grouped GPU run. The [clean-stack check](../notes/handoff-verification.md)
  reproduced 12/12 and the descriptor-over-handle controls; run
  `GroupedMatmul.smoke_UsoExt*` and `hipblaslt-test-tuning-store` there.

Graph: `graph-core-uso1-col-rewire` requires a column-only contract;
`graph-core-uso-preference-reset` is correctness only. Use the graph for
guarded checks on the same incumbent, not automatic promotion (`notes/codex-review-4.md:R68`).

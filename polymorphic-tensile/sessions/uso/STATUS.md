# uso session status

Phase: DONE

## Done

Orchestrator steering (sessions/uso/ORCHESTRATOR.md) acknowledged: branch is
`pt/uniform-summation-order` (never `pt/uso`); the graph-edit / no-retuning standing directive is
applied in notes/uniform-summation-order.md §"Graph-edit framing"; compensation and the reusable
graph-edit procedure are left to `pt/staggeru` and not duplicated.

**The edit, framed as the directive asks.** `E = (clamp, StaggerU, 0)`, applied at runtime via
`HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT`. Four deltas predicted from graph structure
before measuring, all four validated on GPU; no re-tuning performed:
- **P1** edit is codegen-inert, so USO == StaggerU removal numerically -> confirmed (control arm).
- **P2** selection edge is inert on gfx1201, so the filter removes nothing -> confirmed, 0 refusals
  across 780 algos, 8 dtype x layout cells and 120 benchset cases.
- **P3** breaks iff stagger issued AND mapping selects that axis AND axis spans >=2 macro-tiles
  -> confirmed 180/180.
- **P4** perf delta == phase-2 StaggerU-removal delta -> +5.87% vs su0-retune's +6.81%/+7.92%.

**Q1 (semantics)** USO is an existing, publicly exposed mode: matmul-desc attribute 105, handle
setter, ext GemmPreference. Documented contract (hipblaslt.h:442) is exactly row AND column
equivalence, within-run (not run-to-run). One gate shared by selection and launch
(ContractionSolution.cpp:7122-7369). Clamps StaggerU/Mapping/StrideShift (:1705-1710), steers the
Stream-K grid.

**Q2 (does it work)** Yes, and it is not optional. With USO off **every** runnable solution breaks
exactly one axis (780/780 at 4096x2048x4096; 589 col / 191 row; none breaks both, none safe on
both) - so row/column equivalence is unobtainable by selection alone. With USO on: 100% uniform on
both axes in all 8 dtype x layout cells. Layout picks the axis (TN -> columns, TT -> rows). For a
PyTorch nn.Linear the broken axis is the TOKEN axis.

**Q3 (which parameters)** 19-clause refusal taxonomy + origami's 8 stagger-free conditions +
consolidated per-parameter verdict table. Only StaggerU actually breaks equivalence on gfx1201
(proven by control). Split-K per se does not; *atomic* split-K does. Mapping 0 breaks rows only,
mapping 1 columns only; first difference lands on the staggered axis's macro-tile boundary.

**Q4 (cost)** 87 usable cells, measured noise floor 0.80%, ABBA + adaptive timing. Geomean +5.87%,
strongly non-monotonic: -2.9% @1 token, +9.5% @16, **+24.1% @128** (worst cell +65.5%), +4.1% @512,
+0.6% @2048, +1.0% @8192.

**Q5 (policy)** Cost and need are anti-correlated: below 128 tokens gfx1201 is already uniform yet
the edit still costs up to 9.5%; from 512 up the defect is universal and the edit costs <4%.
Proposes per-GEMM enablement driven by the P3 predictor rather than a global switch or converting
the logic files. Contributes one constraint to pt/staggeru: USO refuses nothing, so the
compensation search space is unrestricted and constraining su0 candidates to USO-compliant ones
costs zero.

**Deliverables** notes/uniform-summation-order.md (all five questions, [V]/[M]/[H] tagged, file:line
cited); new harness rowcol_equivalence_harness.cpp + build script; drivers uso_rowcol_sweep.sh,
uso_mechanism.sh, uso_perf_ab.sh, uso_gate_coverage.py; analyzer analyze_uso_perf.py; 8 result CSVs
under bench/gfx1201/results/. Repo's own RowUniformity gtest suite run on gfx1201: 108 passed,
0 failed, 45 skipped.

**Finalization** `finalize-history.sh uso` -> `tip=fb276c7f96e contains_old_base=no
host_hits_in_history=0`. Branch merged onto current origin/polymorphic-tensile and pushed.

## Next
- `pt/staggeru` owns compensation for the 128-512 token band (search space is unrestricted, per P2).
- Unmeasured: mixed fp8 strata (288/550 benchset rows, no unambiguous bench dtype mapping).
- Not built: a USO-gated framework integration; the Q5 policy is argued from measurements, not
  validated end to end.

## Blockers
- None.

## Last-updated
2026-12-16T00:05:00-06:00

Summary:
- Phase DONE. All five questions answered, committed and pushed to pt/uniform-summation-order.
- USO already exists and its documented contract IS this phase's row/column target; it refuses
  nothing on gfx1201, so the edit's only live wire is the StaggerU clamp.
- Without it every gfx1201 solution breaks one axis; with it, none does, across all dtypes/layouts.
- Four graph-structure predictions stated before measuring and all four validated; no re-tuning.
- Cost +5.87% geomean but peaks at +24.1% at 128 tokens and is ~free above 2048 - most expensive
  exactly where it is least needed, which is what the proposed per-GEMM policy exploits.

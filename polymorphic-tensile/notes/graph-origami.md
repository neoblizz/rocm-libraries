# Can a fixed graph use Origami for edit costs?

Paths are relative to `polymorphic-tensile/`; `O/` = `shared/origami/`,
`T/` = `projects/hipblaslt/tensilelite/` at repo root. **[V]** source or
metadata, **[P]** protocol, **[R]** reduction of prior measurements, **[H]**
hypothesis. Positive deltas mean slower. No library, kernel or dispatch change.

## 1. Registration, before generating or scoring predictions [P]

This is a retrospective, **not blind**, back-test. The assignments and
existing notes already report outcomes, including the M4 sign and the
earlier models' errors (`notes/codex-review-4.md:R68`, `notes/graph-mag-2.md:6`).
Use the existing panels and instruments; do not train on any of them.
Commit the model, then commit all predictions with model revision, support,
input digests and rejected cases, **then** score, first stock alone, then any
extension separately. No timing anchors, search, winner selection, learned
correction, per-family switches chosen by results, or constants fit here.

* **E**: all 305 MIDs of `graph/eval/graph-mag2-split.csv`, in order.
  Audit against `graph/eval/graph-mag2-sets.json` identification attempts by
  macro (arch, A type, MT0, MT1, DU), source solution and available physical
  identities, not a bare integer across libraries. Keep both substitution
  records in the ledger, **never** call the model on them. Keep unknown
  identities visible, not filled using a chooser. Report separately the
  full historical frame with zero *fallback* and the common supported
  same-incumbent set. Distinguish index/recipe provenance from launch proof.
* **STRUCT**: all and only 22 `role=test` records in
  `graph/codex-struct/panel.json`, separated from design and ID, cap F/C
  and split/clamp (`tools/codex_struct/panel.py:Case`); the local split
  contrast is absent from E. No pooling with E. **M4**: three F/C pairs
  on 10555 from `data/graph_mag2_m4_set_gfx1201.csv` as an overlapping
  diagnostic only (`notes/graph-mag-2.md:6.1`).
* Fixed-model leave-one-case-study-out = partition E into local USO and
  Stream-K including queue/stealing. No training rows, so the predictions
  must be invariant to what other rows or studies are present. Report
  families and architectures too. This is not evidence of transfer to a
  new architecture: study and architecture are confounded. Historical P3
  is a fixed comparison, not refit as a study-disjoint model.
* Use `tools/graph_core.py:apply_edit` twice: reference ops on incumbent,
  then edit ops on closed reference. Keep both endpoints. Map to stock
  **estimation** via `O/src/origami/gemm.cpp:compute_total_latency` and
  `O/src/origami/hardware.cpp:hardware_t::get_hardware_for_arch`. Subtract
  cycles and report `100*(after/before - 1)`. Reject gates, unknown pins,
  mismatched identities, nonpositive/nonfinite latency and `DBL_MAX` even
  when both sides reject. Label ignored coordinates and launch differences
  separately: a finite tie on an invisible mechanism is a projection,
  **not** measured parity. Report support before and after requiring a
  compatible modeled launch. Never change a grid, WGM, GSU or kernel to get
  a price. A method's missing price is null, not a successful zero forecast.
* Compare against zero and prior unanchored P3 on identical IDs
  (`graph/eval/graph-mag2-p3-e-predictions.csv:p3_structure_pct`,
  `graph/edits/codex-struct-frozen.json:predictions`,
  `graph/edits/graph-mag2-m4-frozen.json`). Retain gated and anchored P3
  as labelled controls where present. Report paired stock/extended support,
  no replacing a stock refusal with a favorable subset.
* Primary statistic: median across physical problems (arch,M,N,K,batch)
  of within-problem median `abs(ln((100+pred)/(100+measured)))`.
  Also report row median and Spearman on signed row deltas (average
  ranks; undefined for constant or singleton). Paired problem bootstrap,
  model median **minus** zero median, 10,000 resamples with replacement of
  first-seen problems, NumPy `default_rng(20261216)`, 95% linear percentile
  intervals. Also check weighting one vote per incumbent. No treating
  repeated edits on one problem as independent tests.
* Noise: E uses case-specific repeat/null floors only (definition in
  `tools/graph_core_eval.py:FLOOR_PREFIX`, report provenance and unknowns;
  no fixed or pooled proxies or treatment SD as measured null). STRUCT
  uses the larger of its two within-arm median absolute nulls on seven
  complete interleaved blocks (`tools/codex_struct/identify.py:reduce_blocks`);
  M4 uses its registered repeat floor (`tools/graph_mag2_cap.py:reduce_cells`).
  Freeze eligibility, not the numeric outcomes. Report both counts over
  total and over cases with measured floors. **Sign resolved** = absolute
  observed delta > one floor; **magnitude resolved** = > two floors (a
  one-floor band is then narrower than half the effect). These are
  resolution conventions, not 95% intervals. On those subsets report
  direction accuracy (ties count as misses), one-floor magnitude hits
  (`abs(pred-measured) <= floor` in percentage points) and log errors.
  Keep small samples, missing floors and noise-limited cases visible.
* Success requires better magnitude than zero with the paired gap CI
  strictly negative and resolved-sign accuracy clearly above chance
  (problem bootstrap lower limit above 1/2), plus independent counter
  agreement by mechanism. No claim of enablement from predictions alone.

### Coordination

The main branch owns `tools/graph_origami/`, `graph/origami/mapping.json`,
stock hardware inputs, panel, freeze, scoring and the graph bridge. Extension
code, constants and counters belong to codex-origami-ext. The intended
interface is one closed endpoint at a time (flat graph cell, fixed native
problem/config/hardware arguments, stock cycles and optional intermediates),
never a choice among kernels. Any extension must be explicitly selected and
versioned separately. No product patch is implied by a CPU back-test.

## 2. Panel and provenance [V]

`tools/graph_origami/panel.py:build,logic_solution,audit_identity,test_groups`
produces `graph/origami/panel.json` with **no outcomes or incumbent times**.
The original ledger mixes outcomes with structure. The reader projects
`E_FIELDS` only, joining on MID to the structure-only split and checking
eligibility. The SHA-256s cover whole files, including ignored columns.
`tools/graph_origami/evidence.py:verified` checks Git blob identity at
`e10dc962140`, including 29 exact logic files. The local release check is
optional for replay, mandatory for regenerating the panel. The input
registration is not evidence that unknown historical devices ran these
exact code objects.

* E, before stock rejection: **210/305** attempts. 121 local pinned and
  37 local heuristic references with matching indices, 27 gfx942 and 25
  gfx950. 87 missing references, six synthetic 1×1×1 wvSplitK records on
  10793 (`tools/graph_core_ingest.py:src_uso_perf`) and two substitutions
  remain in the denominator but never enter Origami. Even where the reference
  matches, the graph's g=1 for all local rows is not an observed launch:
  49/158 have auto-GSU in the reference. Keep that limitation on their prices.
* `tools/codex_review_r2pins.py:metadata` resolves the local compressed
  release tables and reverse index/UID. No release symbol or UID aliases
  between the mapped test references and 46 ID pins. STRUCT's 11 test pins
  also match the symbol digests and UIDs in its original registration.
  The 48 E UIDs counted in the panel include the refused custom kernel.
* For CDNA the key is the **file, source index, exact shape and solution
  UID**, not a build-local integer. `data/feature_enable_p2_frozen_gfx*.csv`
  binds the shipped recipes and planned grid. `data/codex_ws_plan.json:arms.A`
  verifies all three `ws-cell*` aliases against those same incumbents. No
  second identity for the nine queue contrasts. Use the *executed* static
  path for both phase-two arms (`tools/graph_core_ingest.py:src_streamk`),
  not stealing because the arm name says so. `src_ws` instead records the
  queue grid and parts for each Q/A, S/A and S/Q.
* Historical ID exclusions use every attempt in `graph/eval/graph-mag2-sets.json:identification_union`;
  no calibration inputs here. A UID is not proof of global symbol uniqueness
  across builds. Unindexed rows cannot establish physical disjointness.

From `polymorphic-tensile/`, `tools/graph_origami/build.sh` builds the two
stock trees via `git archive` (also works with sparse bindings), linking
the official Python extension statically against the analytical library.
Requires CMake 3.26+, a ROCm compiler/SDK, Python 3.11+ with headers and
nanobind (`bindings/python/rocm-origami/CMakeLists.txt:find_package`).
`tools/origami_eval.py panel --release <gfx1201-release-library-directory>`
checks the panel against a matching release, with PyYAML, msgpack and the
existing CPU audit tools. No benchmark, device detection or assembly change.

## 3. Stock estimate, before scoring [V, P]

`tools/graph_origami/backend.py:close,arguments,native,endpoint,predict`
uses only `compute_total_latency` in estimation mode. `config_t.stream_k`
defaults to 5 (`O/include/origami/types.hpp:config_t`); set it explicitly to
0 for DP, 3 for static SK, 4 for queue, 5 for hybrid. The native input hash
covers both the supplied stock fields and fields the stock estimator may
ignore. `T/include/Tensile/UtilsOrigami.hpp:makeOrigamiConfig` and
`T/include/Tensile/PredictionLibrary.hpp:323` are the mapping references.
The two unbound buffer switches have to equal their native true defaults
(`O/include/origami/types.hpp:tensile_params_t`). Unresolved occupancy is
floored at one as in `makeOrigamiConfig`; this is not measured occupancy.
The workspace budget is unbounded with the recipe's partial bytes per element.
Hardware inputs and provenance: `graph/origami/constants.json:source,profiles`.

* `O/src/origami/gemm.cpp:3401` can return finite `DBL_MAX` as a rejection.
  Both endpoints checked **before** subtraction (`test_backend.py:test_rejected_side_is_not_a_tie`).
  Missing predictions stay null. No unconditional substitution of the
  incumbent time, no model for changing the kernel chosen by the library.
* Stock can project a real edit onto the same latency. In estimation mode
  `O/src/origami/gemm.cpp:compute_launch_parameters` starts DP with one
  worker per tile; GSU is only forwarded in `compute_formocast_latency`.
  SK derives its own grid/reduction. On the three tested architectures
  `predict_workgroup_mapping:391` estimates the order internally, **not**
  the assigned WGM. Stagger is a separate `staggerU_t`, not a field of
  `config_t` (`O/include/origami/types.hpp:config_t,staggerU_t`). No direct
  estimate of the column cap, K-ring, strip, pitch or stealing overhead.
* `backend.py:launch` records the modeled `context_t` and discrepancies.
  Report all finite projections (own input on each side), the paired
  grid-compatible subset and the strict flag-free subset. The latter
  also demands literal WGM/XCC equality and no occupancy floor. This is
  conservative: even XCC=0 vs 1 is a field discrepancy, **not** proof of
  different addressing. Neither subset certifies identical device launches.
  A queue is not treated as a verified static split. An assumed local
  auto-GSU of 1 cannot enter the grid-compatible subset. No variant is
  selected based on which has lower error.
* Noise eligibility in the panel is *source* eligibility. Numeric values
  and availability are checked only at score time. Break out N/A
  qualification SD from repeat nulls, as in `tools/codex_review_escore4.py:67`.

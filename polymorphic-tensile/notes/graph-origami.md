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

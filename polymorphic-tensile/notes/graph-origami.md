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

## 4. Stock result: no magnitude win [R]

Model `05f09ec9d01`, freeze `11dcdbbaeb1` (`graph/origami/stock.json`),
**before** joining outcomes. CPU replay from `polymorphic-tensile/`:

```sh
export PYTHONPATH="tools:$HOME/pt-data/codex-origami/stock/py"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
tools/origami_eval.py freeze
tools/origami_eval.py score
python3 -m pytest -q -p no:cacheprovider tools/graph_origami
```

The score command doesn't need the native build. It verifies the freeze
against Git, preserves row identity and nulls, verifies the E ledger and P3
files, reruns the original STRUCT and M4 CPU gate/slot verifiers and
compares with the archived reductions (`tools/graph_origami/outcomes.py:stock_archive,forecast_join,historical_e,historical_struct,historical_m4`).
This does **not** remeasure E or verify all E raw traces. `graph/origami/stock-scores.json:receipt,rows`
has digests, MID or case, source lines, floor, observation and prices, in
percent. For M4 the unanchored comparator is F/A divided by C/A from the
frozen P3 endpoints; not a difference of two percentages. `score.py:panels,evaluation`
implements §1; the equal-UID sensitivity is a median of per-UID row medians,
undefined on frames with unknown UIDs. Intervals are paired problem
resamples, not independent trials across edits, calibration or architectures.

`graph/origami/stock-scores.json:panels` (same rows in each line).
Errors are the primary problem median, **not percentages**. Ranks are
signed row Spearman; a dash = undefined, including zero throughout.
P3 = unanchored structure, not a new fit. E.ledger is a separate policy
with zero **fallback** on all 101 missing stock rows; not model coverage.

| Frame | Rows / problems | Zero | P3 | Stock | ρ P3 | ρ stock |
|---|---:|---:|---:|---:|---:|---:|
| E.paired | 204 / 56 | .02685 | .02338 | **.03486** | .281 | .187 |
| E.ledger | 305 / 145 | .02231 | .02260 | .02309 | .274 | .144 |
| E.paired.pinned | 167 / 54 | .02691 | .02322 | .03649 | .263 | .206 |
| E.grid_match | 127 / 32 | .02595 | .02389 | .02595 | .235 | .241 |
| LOCO: local USO | 158 / 32 | .01145 | .01172 | .01145 | .406 | – |
| ∟ su_removal | 96 / 32 | .01216 | .01276 | .01216 | .528 | – |
| ∟ column_mode | 42 / 12 | .03656 | .03515 | .03656 | .216 | – |
| ∟ codegen_kring | 10 / 5 | .02047 | .02047 | .02047 | −.259 | – |
| ∟ col_stagger_cap | 10 / 5 | .01342 | .01342 | .01342 | – | – |
| LOCO: Stream-K incl. queue | 46 / 24 | .07333 | .06825 | **.18213** | .063 | .465 |
| ∟ gfx942 | 26 / 17 | .04197 | .09113 | .22135 | .052 | .228 |
| ∟ gfx950 | 20 / 7 | .09282 | .03613 | .09282 | −.006 | .451 |
| STRUCT.paired | 22 / 22 | .23419 | .11018 | .23419 | .840 | – |
| ∟ cap | 6 / 6 | .13412 | .12681 | .13412 | .543 | – |
| ∟ under | 10 / 10 | .57747 | .07062 | .57747 | .576 | – |
| ∟ full | 6 / 6 | .21229 | .17454 | .21229 | .657 | – |
| M4 F/C diagnostic | 3 / 3 | .09076 | .09264 | .09076 | 1 | – |

* **E.paired:** stock minus zero +.00801, 95% interval [−.00006,+.04391];
  P3 −.00347 [−.02008,+.01034]. Neither beats zero convincingly. Row medians
  .02700 vs .02671; equal vote per 43 UIDs .09282 vs .07506 (stock vs zero).
  Gated+anchored P3 has ρ .569 and .02082 error on these same rows; its
  interval reaches zero. It uses extra inputs and abstentions; it is **not**
  a stock comparator fed only structure. On STRUCT alone P3 *does* beat
  zero (gap −.12400 [−.45528,−.02181]); stock loses this useful split signal.
* **178/204 finite ties**, including all 158 local prices; six have no
  effective field change. No strictly flag-free pair. 184 have different
  modeled WGM, 184 different XCC, 40 occupancy floors, 22 grid differences,
  19 DP GSU>1 ignored and nine queue paths unverified (overlap;
  `graph/origami/stock.json:rows[*].before/after.launch.flags`). Grid-only
  restriction has gap CI [−.00399,+.00415]. No evidence of exact-launch
  prediction on the unobserved cases. `test_score.py:test_loco_is_invariant_without_other_study`
  replays each study alone in reverse order with only that study's kernels.
* **Noise:** `E.paired` has 139 numeric repeat floors (130 repeat, nine WS
  with an additional SD guard; `tools/graph_core_ingest.py:1070`), ten N/A
  qualification SD and 55 unknown/other. **88/204 (43.1%; 88/139 with
  floor)** resolve sign and **70/204 (34.3%; 70/139)** resolve magnitude.
  Stock gets **14/88 (15.9%; CI 3.5–32.3%)** directions right and **1/70**
  within one floor on the respective subsets; P3 gets 50/88 and 4/70.
  Dropping the nine composite floors gives 12/81 and 0/65. Adding the
  ten qualification SD instead gives 14/93 and 1/74. No pure treatment SD
  is a null. Full ledger 158/305 repeat floors (six eligible blanks excluded),
  97/305 and 78/305 resolved, 14/97 and 1/78 stock hits. The 22 STRUCT
  pairs have 21 and 20 resolved; M4 has two and one. Stock has no hits
  on either. Ties are direction misses, **not** incorrect signed bets.
* **Failure localization:** on Stream-K, 14/32 resolved signs despite
  ρ .465, gap +.10880 [−.00791,+.32930]. The nine queue contrasts on
  three problems are not nine independent tests. S/Q is always a stock
  tie. Example `m5f2598e925` (`graph/origami/{stock,stock-scores}.json:rows`):
  −87.56% predicted vs −6.91% measured even though the modeled *edited*
  grid is 288 parallel as planned. Check **both** endpoint decompositions
  before attributing this to SK fixup. [H] An unmodeled split on the
  reference can manufacture a large apparent benefit. [V] The zero
  movement on cap, USO, strip/ring and STRUCT split cannot price those
  mechanisms; an extension must supply activated edges, not merely improve
  absolute GEMM time. No kernel enablement follows from this baseline.

## 5. Mapping and its boundary [V]

`tools/origami_eval.py mapping` regenerates `graph/origami/mapping.json`
from `tools/graph_origami/mapping.py:fields,inventory` and verifies both
graph blobs. `fields` gives graph keys, source (`cell` = closed graph
cell, `size` = incumbent SizeMapping, `kernel` = bound recipe), native
target and code reference. `parameters.not_consumed` explicitly lists
**424/456** keys of `graph/param-graph.json`; `nodes.not_consumed` lists
**71/83** v2 nodes without a direct read (includes outputs, gates, etc.).
This is a direct-input audit, **not** a count of irrelevant parameters:
changing a generator knob may change a derived input or invalidate the
kernel. Likewise a read may be conditional, constant, or cost-neutral.
`test_mapping.py:test_every_serialized_input_documented_and_no_shape_leak`
checks both endpoint key sets for every attempt, including refusals.

* `T/tensilelite/Contractions.py:SizeMapping.FromOriginalState` distinguishes
  StoreVectorWidth from GlobalReadVectorWidth, MIWaveGroup from WorkGroup,
  and stores the *shift*, not raw stagger stride. `O/src/origami/gemm.cpp:1443,1474,1482,2887,2934`
  uses VectorWidthA/B, LDS layout and PGR. A supplied GRVW or WGM need
  **not** affect these costs. `O/include/origami/hardware.hpp:1163` gates
  the special CDNA5 branch on gfx1250, **not** gfx950.
* Preserve memory types, transpose and compute A separately, not merely
  the graph's short dtype token (`panel.py:local_kernel,logic_kernel`;
  `T/tensilelite/Contractions.py:_computeInputsFromOperandTypes`). Narrow
  domain: dense archived recipes, unit clusters, validated shapes, no
  general reconstruction of arbitrary custom/MX kernels, conversion
  pipelines, beta paths, activation or epilogue variants. `hardware.cpp:cus_per_multiProcessorCount`
  distinguishes WGP reports from CUs: the gfx1201 stock profile uses
  **64 physical CUs**, not 32 WGPs as a CU count.
* In the §4 example the pinned reference requires 32 × 7 = 224 workers,
  stock uses 32 (`stock.json:m5f2598e925.before.launch`). A reference-side
  split is a first-class edit cost even when the edited grid is right.
  Five of the 26 E movers pass the grid check (`stock.json:rows`, also
  independently replayed at `pt/codex-review-5:notes/codex-review-5.md:R86`).

## 6. S1 steering amendment: stock support, not coverage by ties [R, P]

After the stock score was public, S1 (`pt/graph-reuse:notes/claude-steer.md:S1.2`)
requires that the Stream-K grid match, not just that the input was assigned.
Keep the §4 historical tables unchanged as **retrospective projection and
fallback diagnostics only**, not evidence for stock vs zero. Use
`tools/origami_eval.py support` (`tools/graph_origami/support.py:classify`,
`graph/origami/stock-support.json:cases,cohorts.E`). Of 305 E:

* **129 unsupported** = 101 missing/refused + 28 SK/queue mismatches or
  unverified launches (including seven numeric ties). **171 projected
  ties** = 158 local plus 13 SK. Do not convert either into signed forecasts.
* **Five** grid-compatible movers, four problems. Stock error .07267 vs
  zero .42905 and P3 .52201; ρ .975, 4/5 signs, gap CI [−.91850,+.02579].
  Retrospective conditional slice, tiny, selected on movement, still **no**
  strict flag-free launch. Neither the apparent win on five nor the §4
  apparent loss on 204 establishes predictive skill. STRUCT and M4: ties only.

### Switch and panel registration before extension prices [P]

Use a **separate build/process** of the native opt-in branch, pinned by
commit and both tree IDs. For stock replay the compatibility adapter reads
historical recipe bytes by revision and checks **every** regenerated forecast
byte (not just input hashes); `freeze.py:receipt` still requires current
working bytes at creation. No silent change to stock forecasts or scores.
Do not price the prototype `a7d64584811`: R87 found a stride/sector issue
and R88 identified DP GSU split-Y vs K-fast. Start from the corrected
`55644bc0ac3` or its reviewed successor. Use `backend.py:resolved_stagger`
including valid observed overrides, after forced closure (S1.4).

* Freeze **stock, reuse, camping, traffic (reuse+camping), fixup, stealing,
  all** on each supported pair; include the off-switch equality control.
  No chooser, not even to complete a missing field. The primary traffic
  contrast is **both** mechanisms vs zero; the singles are ablations, not
  candidates to select. Use 8 MiB on gfx1201, no outcome-informed L2 size,
  no nonzero phase price without independent probe admission. Preserve all
  forecasts even if a later revision is needed. Keep matched-support ties
  for comparison; show the supported mover slice separately and no claim
  from abstention. No local E split claim; use STRUCT. Leave KRing scalar
  work unpriced. Report static and queue separately; no verified exact
  launch claim from an estimated schedule. Use the repeat-buffer convention
  on the workstation and no warm replay for the rotating CDNA records
  (`notes/codex-struct.md:72`, `notes/uso-fp8-r2.md:46`,
  `notes/feature-enable.md:812`, `notes/codex-ws.md:224`).
* Fresh **F** on the local workstation: dense batch-one gfx1201 Equality
  rows, no dispatch search. Use the library's own exact pick identified by
  UID and require the OFF heuristic to agree. One edit, `add_node(USO,mode=1)`
  vs the unmodified descriptor. Block by structurally active or inactive
  K-start change, exclude known problems, macro keys and UIDs. Publish the
  exact finite frame, minimum detectable gap and gates in advance; no
  adding cells after timing. Freeze all arms including unanchored P3, zero,
  model and mapping digests **before any F launch**, not merely before the
  score. Rank a fixed proposal menu only after the weights are frozen. No
  discovery, re-tuning or release enablement claim.

## 7. F preregistration — fresh local, CPU only to this point [P, V]

**S3 decision (b), before any F forecast or launch:** F alone **cannot
establish the magnitude success criterion**, even with an encouraging
interval. It can expose sign failures and challenge the mechanism on new
hardware dispatches. Its planning MDE (.017 overall, .020 active) is too
large for gains on the scale of the earlier gaps (§4). Do not grow F or
pool it with exposed E. No F2 in this run: the verified exact, no-chooser
frame has only nine distinct cases; broadening to implicit library fallbacks
would change the estimand. Any larger confirmatory study needs a separate
prospective rule. The nine problems are not nine independent kernels.

S1/R90: fix the frame before forecasts, probes or timings. The mechanism
choice is informed by exposed E/STRUCT/M4. F labels have not been collected.
The **public rule** is structural, taking exact decisions (not recorded
efficiencies) in `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201/Equality/*.yaml`
at `e10dc962140`. I inspected sizes, counts, identity and structural
eligibility before fixing the rule; no model price or timing was a filter.

* `tools/graph_origami/fresh.py:build,candidates,equality` takes all
  four-coordinate, single-batch dense exact entries, same-type half or
  float, all layouts. min(M,N,K) ≥ 64, K multiple of 16, 2MNK ≥ 2^27,
  A+B+D ≤ 768 MiB. Fixed GSU 1, non-auto WGM, positive XCC, buffer loads
  and stores, mapping 0 or 1. SHA-256 order of canonical candidate JSON,
  first per physical problem and at most two per UID, not by duration.
  `graph/origami/fresh.json:attempts` records all 12 post-exclusion
  candidates before caps, including three duplicate problems not used.
* `fresh.py:exclusions` unions all gfx1201 cells of the mag2 registry
  (including attempts and M4), E, all STRUCT roles including design,
  and even the full historical local ledger. Exclude physical problem,
  macro (arch,A type,MT0,MT1,DU), known UID and same-release index or
  symbol digest. `fresh.json:exclusions` lists keys, `sha256` binds inputs.
  Unindexed history has no UID/symbol guarantee beyond available macro
  and shape. An exact pick in the public logic is not yet launch evidence.
* Fixed **nine** distinct problems on **eight** UIDs (all half; eight NN,
  one TN), in committed order. `fresh.py:case_for`: **seven active**
  (`min(effective_su, tiles_along) > 1`), **two inactive** (one driver
  tile). Inactive is an explicit negative control, not a training sample.
  Edit: OFF descriptor → USO1 only, same algo. Report all attempts, gate
  failures and nulls. **No replacement, no growth**, including after failed
  bindings. F does not validate CDNA or provide a local split contrast.
* Planning, not a guarantee: extrapolate a .003 log-unit half-width at
  145 problems (`notes/graph-mag-2.md:611-614`) as .003√(145/n). A normal
  two-sided 5%, 80%-power planning MDE is that × (1 + .841621/1.959964),
  **.01721** overall, **.01952** active, **.03651** controls
  (`fresh.json:planning_half_width,planning_gap`). Medians, repeated pins,
  tiny strata and new noise need not obey this approximation. Use §1
  paired problem intervals and UID sensitivity; report all, active and
  control separately. No inference from just two controls. Primary =
  traffic (both) vs zero, not best ablation. Any missing binding precludes
  a full-panel success claim. Ties count as misses on resolved signs.
* Pin the stock and switched adapters, unanchored historical P3, zero,
  mapping and binaries before any F launch. One unmodified release binary
  for both arms (`notes/baseline-gfx1201.md:171-182`). Rebuild the probe,
  not the shared library. No generated instruction change; packet-level
  differential, not product tier-2 certification. Require normal OFF
  top-1 to match exact index/UID/symbol, both descriptors supported,
  same compiled entry and grid, only stagger bits differ. Verify exact
  input products, finite outputs and bitwise row/column equivalence on
  repeated inputs under ON. No timed case without a passing gate. Capture
  actual packets, replay without patching bytes, verify replay vs API.
* Shared GPU lock, SMI and process-idle checks, gap between cases. Ten
  interleaved blocks alternating ABBA and BAAB. Per slot four warm launches
  then `max(4,min(128,ceil(2^36/(2MNK))))` event-timed calls. Same buffers,
  stream, clock policy and compiled kernel within a pair. Require all
  mirrors and finite positive times. Ratio of within-block means, median
  across blocks, report block SD. Same two within-arm median absolute
  mirror nulls as STRUCT, take the larger. No time-based trimming or
  refitting. Flag host-exposure risk; no claim of clock pinning on WSL.

### S2 unit lock before any extension freeze [V, P]

`T/tensilelite/KernelWriterAssembly.py:getOccupancy` counts resident WGs per
**WGP** on RDNA, per **CU** on CDNA. `graph/origami/mapping.json:occupancy_units`
fixes the traversal window at min(workers, **32** × occupancy) on the local
device, not 64 × occupancy (`notes/graph-mag.md:280`). This is a metadata
ceiling, not measured concurrency. Keep physical stock hardware and stock
occupancy unmodified. The native preview at `55644bc0ac3:O/src/origami/gemm_extensions.cpp:188`
uses n_cu without this conversion. Do not freeze that preview; require the
  extension-side unit fix. No post-score choice of window size.

### F probe [V, P]

`tools/origami_eval.py device build` compiles the single local harness;
`graph/origami/fresh-build-v2.json` binds its source, executable, release host
libraries, exact tables, code objects and command tuples. Adapted the
packed-dispatch interposition in `tools/codex_graph2_device/incumbent.cpp:hipExtModuleLaunchKernel`.
`tools/graph_origami/fresh_probe.cpp:main,Packet::replay,timeBlocks` takes
the OFF top-1 only, checks both supports, captures the actual launch on the
same handle, checks the kernel name and UID and compares every packet byte
outside internalArg0. It checks both internalArg0s independently, including
their identical split bits. No packet rewriting, no search on the edit.
All nine parsed release records map to the supported NN or TN ABI. The
runtime check can still refuse any of them.

`device.py:run,locked,verify` requires published fingerprints before running
`device gate --freeze <commit>`, and the committed gate as well for
`device measure --freeze <commit> --gate <commit>`. The same four probes
run before each timing: all-ones exact, repeated A rows, repeated B columns,
general (timed), alpha 2^-10, beta 0. Compare every output bit on API vs
unmodified packet replay from different prefills. Record OFF differences;
require both ON comparisons to be uniform. `hipEventElapsedTime` measures
hot kernel replay, **not** descriptor or selection latency. SMI and the
repository's WSL busy-process fallback are inside the workstation GPU lock.
The probe does not require a performance result to pass its gates.

R94–95/R97 preflight amendment, before F prices or launches: the original
v1 build record is **superseded**, no v1 data. `device.py:packet_abi` checks
both read-only release code objects via the AMDGPU metadata of each UID:
**152 bytes**, including the pointer, dimension and stride offsets (not
the earlier test's placeholder 208). The full expected mapping word is
`(32 << 22) | (1 << 16) | 8` (`T/src/ContractionSolution.cpp:2089-2110`).
Both C++ and the verifier require `(128 × tiles,1,1)` global, `(128,1,1)`
local. `test_fresh.py:test_packet_and_timing_verifier` covers the review's
oversize, malformed Unicode, geometry and impossible uniformity witnesses.
The registration, device plan, exact release, forecast bytes, phase, case,
start/end UTC, transcript, gate and publication history are checked on
replay (`device.py:verify_plan,receipt,validate`).

## 8. Native switches and comparison rules [V, P, H]

Source **371a329f7b60774e6f71a7dd1459b8ef8b9a6f05** on the extension
branch, including R87/R88 and S2; paths in this section starting `O/` or
`graph/origami/constants-ext.json` refer to that revision. Fetch the branch
to obtain the object, **do not check it out**. From `polymorphic-tensile/`:

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="tools:$HOME/pt-data/codex-origami/stock/py"
tools/origami_eval.py fresh-controls
ext="$HOME/pt-data/codex-origami/ext-371a329f7b6"
# First build only, into a fresh directory:
tools/graph_origami/build.sh "$ext" 371a329f7b60774e6f71a7dd1459b8ef8b9a6f05
export PYTHONPATH="tools:$ext/py"
python3 -m pytest -q -p no:cacheprovider tools/graph_origami/native_checks.py
tools/origami_eval.py switched
```

* `tools/graph_origami/switched.py:metadata,controls,assemble` pins the
  recipe and reference blobs, source trees, original build and the complete
  native inputs. `previous_price` uses the existing unanchored P3 costs
  (`tools/graph_mag2_p3.py:cmd_freeze`, `tools/graph_core.py:log_cost`) on
  F only as a control. `extensions.py:endpoint,transition` checks stock
  identity on **both** sides against the independent stock executable and
  against the disabled extension. No scoring-time choice of mechanism.
* `extensions.py:resolved_launch,options` takes the closed GSU, RR, WGM,
  XCC and group divided by XCC, clamp-adjusted stagger driver/count/shift,
  natural pitch unless specified, optional A gap or strip; no B remap,
  packing time or KRing local work price. `O/src/origami/gemm_extensions.cpp:trace_panels,gsu_rank,stagger_start`
  traces aligned logical panels, LRU by XCD and last-level cache, a shared
  K-step wave, not measured issue order. `sliding` is the preregistered
  local traversal sensitivity, **not** an alternative to pick by error.
  `observations` checks window units and traffic conservation.
* `graph/origami/constants-ext.json:devices,address_phase,queue` pins
  8/64 MiB L2/last-level for the workstation, 4 MiB/XCD and 256 MiB
  last-level for those CDNA devices. On gfx1201 only, 32 row-start bins
  per 4 KiB; normalized concentration C prices MALL and DRAM service at
  **1 + .2877755321 C** and **1 + .1342477881 C**. Independent private
  strided-reader medians, not GEMM residuals. R95: probe acquisition order
  operator-attested, not independently timestamp-bound. Pitch and footprint
  are confounded; controls near zero for private, not shared. These are
  size/service proxies, **not** isolated levels, an address hash, a counter
  validation or evidence that C suffices. Both excesses zero by exclusion
  on CDNA. Queue ticket = .458401133078125 µs × 2100 cycles/µs / 38,
  MI300X atomics; equal cycles elsewhere a transfer hypothesis only.
* `O/src/origami/gemm_extensions.cpp:schedule,missing_fixup,estimate_with_mechanisms`:
  the **fixup** switch is required to replace the stock split/schedule
  context. Passing `grid` alone is not sufficient. DP uses tiles × GSU,
  GA2 parallel or GA3 inline/tree proxy. Static SK uses the recorded
  grid/reduction, modeled static region; queue uses executed grid and
  parts and a tree/arrival proxy. `stealing` adds ticket and idle-round
  accounting, not a switch to another SK kernel. `all` is the fixed
  combined contrast for split and queue, `traffic` the primary local
  stagger contrast. Report ablations and projections on common support,
  the moving grid proxies separately, and **no** exact-launch inference
  from nonzero estimates. A native refusal stays missing; no imputation
  as a correct answer. The switch replaces internal cost components;
  summing the single-switch deltas would double count interactions.

## 9. Sealed forecasts, support, device log [P, V]

`graph/origami/fresh-controls.json` at `dcc13e3a69b` uses `5f9db2aa6ca`.
The switched **model** is `dcc13e3a69b`. **Freeze** `009712c7438`:
`graph/origami/{switched,fresh-predictions}.json` and
`graph/edits/codex-origami-frozen.json` (CPU replay via
`PYTHONPATH=tools python3 -m graph_origami.record`). F traffic: seven
literal ties and two movers (+.01597%, −.00405%); no change of protocol.

* R101, after freeze but before switched scoring: **all 25** historical
  gfx950 E cases are USO-off *projections*. No USO proof in
  `data/feature_enable_p2_measured_gfx950.csv:1`. The bench arguments in
  `tools/feature_enable_p2.py:bench_args` and `bench/remote/fe2_run.py:776,834`
  don't establish an off override. Current `projects/hipblaslt/clients/common/src/hipblaslt_arguments.cpp:193`
  defaults to inherit, `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/include/handle.h:165`
  defaults on with exceptions including gfx942, **not** gfx950
  (`src/handle.cpp:121-128` in the same component). Neither current
  defaults nor different, explicitly off FE3 counter probes prove old
  P2 launches. Keep the frozen off-mode values, report no-950 separately,
  exclude gfx950 from supported claims, no repaired prices. SK
  `effective_su` is **pre-partial**: `trace_panels` suppresses stagger on
  uniform multi-part SK (not all static regions have uniform parts).
* Keep all paired projections for comparison with §4, not as evidence of
  matching schedules. In the conservative support diagnostic distinguish
  missing, off-mode, unverified local auto-GSU, absent mechanism (KRing
  local work, B pitch), and stock grid mismatch when `fixup` is off.
  Separate projected ties from nonzero grid proxies. No price-dependent
  treatment selection. Include static, queue and split contrasts separately.
* Local gfx1201 workstation, ROCm 7.2, `tools/origami_eval.py device gate
  --freeze 009712c7438c7b9857aa06fa9eafc743b46530cf`, **gate** `5f7f80c5e92`.
  `graph/origami/fresh-gate.json:cases`: 9/9 fixed picks, 9/9 exact and
  bitwise API/replay; OFF nonuniform columns on **7/7** active and 0/2
  inactive, no nonuniform rows. ON uniform in both tests on all nine.
  This is axis equivalence, **not** run-to-run randomness or RL logP.
* Same command with `measure` in place of `gate` and
  `--gate 5f7f80c5e924229ea0aced1ca62465c500bf5062`. All invocations
  under `device.py:locked`. WSL SMI: `ERROR:root:Driver not initialized
  (amdgpu not found in modules)`; used `/dev/dxg` and workload fallback.
  Stderr also reported `Warning: Resource leak detected by SharedSignalPool,
  2 Signals leaked.` on probe exits. **Interrupted acquisition** at about
  21:16 PST Dec 16: three complete cases cached; fourth (`F-6636724d3ff1`)
  refused `device busy` (guard exit 3, apparently on final idle check).
  No receipt or timing fields retained or inspected for the refused
  attempt; cannot audit its slots. Resume at this *same* case, without
  touching the three accepted receipts or any device settings. This is
  a whole-attempt isolation failure, not outlier removal. No case growth,
  no retry on an unfavorable signal. Report the sensitivity excluding
  the interrupted case in addition to the fixed frame.

## 10. How close? Switched result [R]

**Not a reliable general weight yet.** There is useful information in
the fixed-schedule split model, especially on the separate underfilled
STRUCT cases. That does not rescue the overall test, or recover performance
on unobserved incumbents. Rerun `tools/origami_eval.py extended-score` on
CPU. `tools/graph_origami/extended_score.py:archive,verify_price,fresh_rows`
checks the recipe, graph and endpoint identities, chronological publications
and traces. Scorer `abf468c96c0`; accepted F receipts `3dc76ff81ff`.
`native_checks.py:test_frozen_reversed_loco` reran each E study alone in
reverse order with the Python selector entry points trapped. No other
study, labels, price masks or clock calibration supplied to the model.

### Same-support estimates, not proof of launch support

Source: `graph/origami/switched-scores.json:panels`, particularly `E.paired`,
`E.loco.*`, `STRUCT.paired.split`, `M4.paired`, `F.paired`. **All** =
combined model, equal to the primary traffic method on these local g=1
contrasts. `ρ` is signed row Spearman for **all**. Errors are median
absolute log, one vote per problem. Last two columns: correct/resolved,
within one floor/resolved. Same cases for all columns within a row.

| Frame | rows / problems | zero | P3 | stock | all | ρ | sign | magnitude |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E paired projections | 203 / 55 | .02260 | .02260 | .03481 | .02528 | .421 | 48/88 | 5/70 |
| E without gfx950 | 183 / 48 | .01799 | .01813 | .02194 | .02082 | .315 | 36/72 | 3/54 |
| LOCO local USO | 158 / 32 | .01145 | .01172 | .01145 | .01355 | .324 | 25/56 | 2/42 |
| ∟ SU removal | 96 / 32 | .01216 | .01276 | .01216 | .01216 | .571 | 18/31 | 0/22 |
| ∟ column mode | 42 / 12 | .03656 | .03515 | .03656 | .04176 | −.485 | 6/22 | 2/18 |
| ∟ KRing (work unpriced) | 10 / 5 | .02047 | .02047 | .02047 | .02047 | −.395 | 0/0 | 0/0 |
| ∟ cap | 10 / 5 | .01342 | .01342 | .01342 | .01198 | .033 | 1/3 | 0/2 |
| LOCO Stream-K | 45 / 23 | .07506 | .05754 | .14291 | .07439 | .606 | 23/32 | 3/28 |
| ∟ gfx942 | 25 / 16 | .04357 | .08505 | .18213 | .05645 | .364 | 11/16 | 1/12 |
| ∟ gfx950 off projection | 20 / 7 | .09282 | .03613 | .09282 | .07894 | .865 | 12/16 | 2/16 |
| ∟ static | 36 / 23 | .07506 | .05754 | .14291 | .07094 | .671 | 16/25 | 2/23 |
| ∟ queue | 9 / 3 | .06563 | .04518 | .03186 | .04636 | .533 | 7/7 | 1/5 |
| STRUCT | 22 / 22 | .23419 | .11018 | .23419 | .11974 | .837 | 18/21 | 2/20 |
| ∟ split | 16 / 16 | .39709 | .10041 | .39709 | .11974 | .897 | 12/15 | 2/15 |
| ∟ cap | 6 / 6 | .13412 | .12681 | .13412 | .11603 | .029 | 6/6 | 0/5 |
| M4 (overlapping) | 3 / 3 | .09076 | .09264 | .09076 | .12353 | −1 | 0/2 | 0/1 |
| F (new diagnostic) | 9 / 9 | .01315 | .01411 | .01315 | .01315 | .730 | 2/2 | 0/2 |

* Changes vs §4: one further rejection, gfx942 `m46b2966ba5`, DP reference
  GSU 65 > 8192/128 = 64 iterations (`graph/origami/{panel,switched}.json:rows`;
  native `estimate_with_mechanisms` rejects invalid part count). This one
  problem changes even zero's median. Do not subtract unpaired tables.
  On the **same 203** rows: P3 ρ .277 (50/88, 4/70), stock .202 (14/88,
  1/70), reuse .153 (19/88, 1/70), camping .315 (40/88, 3/70), traffic
  .343 (39/88, 3/70), fixup .319 (20/88, 3/70), stealing .202 (19/88,
  1/70). Their errors in that order: .02260, .03481, .03481, .04317,
  .03481, .03109, .03156. **No single or combined mechanism wins E.**
* E paired: 138/203 accepted floors. Sign resolved **88/203 = 43.3%**
  (63.8% of floored); magnitude **70/203 = 34.5%** (50.7% of floored).
  Combined correct direction 54.5% [37.6%,70.7%], within-floor 7.1%.
  Error gap **+.00268 [−.01161,+.01558]**, no-950 [−.00620,+.01173].
  Row error .02709 vs .02654 zero; equal-UID .07266 vs .07700 (42 UIDs).
  The full E fallback policy, **not** coverage: .02279 vs .02231,
  [−.00037,+.00316], 48/97, 5/78 (`E.ledger`).
* Support (`receipt.support.E.all`, `extended_score.py:support`): **179
  unsupported** (101 stock missing, one native refusal, 20 off-mode,
  49 auto-GSU and eight remaining unpriced-coordinate cases), **68 ties**,
  **58 moving** grid proxies on just **15 problems / 13 UIDs**. Moving
  error .07439 vs .06563, gap CI [−.17845,+.14362], ρ .097, 20/31 signs,
  3/22 magnitudes. Local `traffic` movers 41 rows on **five problems / three
  UIDs**: ρ .00026, 9/17 and 2/11. After the §9 qualifications, stock has
  just three comparable movers (vs S1's five); no stock inference from
  projected ties. This support check, and dropping 950, are retrospective.

### Where the graph helps, and where it fails

* **Split:** `STRUCT.paired.split` 16/16 floors, 15/16 resolved both ways.
  Combined gap CI **[−.55889,−.03267]**, sign interval [60%,100%] vs zero.
  Underfilled error .09004 vs .57747 zero, full .17423 vs .21229 (latter
  gap interval straddles zero). Traffic alone .39709, fixup .19508, joint
  .11974. Changing the worker schedule is necessary in this comparison;
  traffic changes alone miss the signal. But P3 already gave .10041,
  14/15 signs. Only two combined estimates are within one floor. Small,
  exposed, nine UIDs, no independent split replication on E or F. Not an
  enabling rule.
* **Queue:** gfx942 `E.proxy.all.static` 16 rows, .04363 vs .04357 zero,
  4/9 signs; `E.proxy.all.queue` spans just three problems. The only
  resolved direct S/Q is `mcf75b74273`: +.546% predicted vs +3.847% seen,
  floor 1.762 pp (`switched-scores.json:rows`). Q/A and S/A are not
  independent evidence for the incremental benefit of stealing. No
  demonstrated win; arrival/serialization remains approximate.
* **Cap:** M4 `cap8192x512x8192`, `cap28672x512x8192` change by −8.68%
  and −11.31%, while reuse alone predicts +1.36% on each, camping +2.76%
  and joint +3.33%, +3.34% (`switched-scores.json:rows`). This is a sign
  failure despite apparently good STRUCT cap signs. Sliding instead
  predicts −2.70% and −3.21% (M4 error .06335), but worsens local E to
  .02011 and flips a resolved F sign. [H] Relative arrival phase could
  matter; outcome-based traversal selection would leak. Keep both frozen.

### F: two resolved observations, **one** kernel [R]

Evidence: `graph/origami/fresh-measure.json:cases`,
`graph/edits/codex-origami-measured.json:predictions` and
`switched-scores.json:F.paired,F.uninterrupted,rows`. 9 × 10 × 4 = 360
accepted slots. No accepted host submission per call exceeded event time
(maximum ratio .220 rounded up); this doesn't prove absence of stalls.
9/9 floors, **2/9** resolved for both sign and magnitude, both active
(2/7). Traffic and zero tie at .01314867 (gap [−.00015968,0]).

| UID 0uR2wL17OJ7R (10773) | predicted % | measured % | mirror floor pp | SD pp | sliding % |
|---|---:|---:|---:|---:|---:|
| F-6636724d3ff1 | +.01597 | +5.19022 | 1.39603 | .67756 | −.00106 |
| F-e9f9a3dd5742 | −.00405 | −10.44003 | 1.24941 | 1.83156 | −.01563 |

The other seven prices are ties; **both predicted moves are themselves
far below a floor**. On the first case the trace changes DRAM reads from
602,423,296 to 690,487,296 bytes and C from .021 to .556, yet changes
7,220,739 cycles by only ~1,153 (`fresh-predictions.json:rows[].before/after`).
On the second, DRAM bytes stay constant at 268,435,456; C .051→.040.
These are modeled, not counters. [H] Even if the trace is right, stock's
overlap/critical path can make its latency contribution nearly invisible.
On the interrupted-case exclusion 1/1 direction, 0/1 magnitude, gap
[0,0]. R103–104 **post-hoc** exclusion of 10773 (`rows` joined by UID to
`fresh.json:kernels`): 7/7 ties and **zero resolved**. The [1,1] sign
bootstrap from two hits is degenerate, not evidence above chance; even
two *independent* fair guesses would both hit with probability .25.
No power claim, no extra cells, no promotion of a sensitivity arm.

## 11. S4/S5: which term bound the price? [V, R]

Post-score diagnostic, **not** a new forecast. S4 (`999ecb97814`) was
committed after `b002ffea126`; not counting a possible pre-read expectation
as preregistration. No coefficient, overlap function, traversal or forecast
changed. `graph/origami/binding-terms.json:rows` carries every E, F, STRUCT
and M4 ID including refusals, both endpoints and signed changes. Reproduce
from §8's build with no GPU or label input:

```sh
obs="$HOME/pt-data/codex-origami/observer"
tools/graph_origami/observer/build.sh "$ext" "$obs"
PYTHONPATH="tools:$ext/py:$obs" python3 -m graph_origami.decompose
```

`tools/graph_origami/observer/terms.cpp:observe_tile` copies the return
of the **actual** `detail::price_tile` in a separate diagnostic compilation
of `371a329f7b6:O/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`.
Calling stock `compute_memory_latency_terms` would omit the hits/scales
override. `tools/graph_origami/decompose.py:observe,binding,decompose`
checks the exact frozen input hashes, native options, stock and switched
cycles, observable fields, refusals and deltas. It also reconstructs
`L_main` (including efficiency, utilization and conversion) to roundoff.
All 339 rows byte-replay. No counter or physical occupancy claim.

* `O/src/origami/gemm.cpp:2068,2105-2136,2914-2943,2964-2965` at that
  revision: one iteration takes the **maximum** of L2, MALL and DRAM for
  memory. The steady main loop adds memory and compute when PGR ≤ 1;
  otherwise takes their maximum on these devices. `binding` describes
  that stage, **not** the entire GEMM. Prologue, drain, tail, epilogue,
  rounds, partials and queue charges can move while the winner stays put.
* `gemm_extensions.cpp:trace_panels` counts C only on modeled L2 misses;
  only MALL and DRAM service get scaled. R108 correction: exactly **3/7**
  active F cases have zero L2 misses on both ends, plus **one inactive**
  (4/9 total). The other two active ties, `F-9401…` and `F-9dbc…`, have
  misses and ΔC +.0010 and +.1935; **L2** wins the memory maximum on
  both ends. On **158** local E projections, 97 traffic ties = ten
  resident + 20 other unchanged C + **67 with C movement**. Every one
  of the 67 has L2 as both memory maxima (37 main compute, 28 additive
  compute+L2, two L2). No L2 concentration term. See
  `test_decompose.py:test_concentration_is_not_a_direct_price`.
* `binding-terms.json:F-6636724d3ff1` goes from L2 474.74 to DRAM 579.56
  cycles on the memory maximum but **compute 769.5 wins twice** for
  510 main iterations. `L_main` = 392,445 cycles on both. `F-e9f9a3dd5742`:
  DRAM 750.89→749.79, below compute 864, `L_main` = 12,096 twice. In
  both cases Δ`L_mainloop` = 0; Δ`L_prologue` +104.83 and −1.10 cycles
  per tile still reach the total. The small price is explained by
  composition; that does not prove the modeled hit rates or the overlap
  match hardware.
* **M4 cap:** on both resolved rows the specification-capacity traversal
  **does** see fewer L2 misses (−8.13 and −28.44 MB, decimal), but predicts
  **more** DRAM reads (+6.23 and +21.79 MB), ΔC +.447 and additive
  compute+DRAM (DRAM 1213.60→1341.29 cycles). It misses the *beneficial*
  reuse signal rather than being invariant to the cap. Different failure
  from F: here memory is exposed and the direction is wrong. No post-hoc
  amplification, smaller cache or timing choice.

**Split qualification (R106–107).** The fixed-schedule model captures a
split signal comparable to P3's without fitting GEMM constants, **per
problem only**: §10 registered all minus zero interval **[−.559,−.033]**.
Post-hoc equal weight per kernel (median within UID then across nine UIDs):
.20200 vs .27742, **[−.585,+.007]**, not conclusive. Sorted keys with
10,000 paired resamples and seed 5105 reproduce per-problem [−.558,−.031]
vs zero and [−.065,+.133] vs P3 (`test_decompose.py:test_posthoc_split_unit_sensitivity`).
Not a superiority or statistical equivalence claim. Neither the evidence
unit nor seed replaces the registration.

## 12. Using the weights, including D3 [V]

`graph/schema-v2.md:Optional Origami weights and fixed menu` documents the
API, units, provenance and optional visualization fields. The frozen
`graph/origami/mapping.json` remains the stock contract. Its additive
companion `graph/origami/switch-mapping.json:mechanisms_t` inventories the
native fields (`native_checks.py:test_switch_mapping_is_additive`).
With the extension environment from §8:

```sh
tools/origami_eval.py predict --case K1s --method all
tools/origami_eval.py propose --case K1s --base-edit '' --edit 'add_node(USO,mode=1)' \
  --method all --available WORKSPACE
tools/origami_eval.py propose --case m858bd1c2ad --method all --requirement none \
  --available WORKSPACE --as-graph
```

* `tools/graph_origami/bridge.py:closed,predict,joint,attach` calls the
  **existing** `tools/graph_core.py:apply_edit` twice through `backend.close`.
  It prices those two configurations, not any library winner. It exposes
  supported movement, a projected tie or unsupported (null). A raw price
  with incompatible schedule remains audit-only. A `perf` or `substitution`
  annotation points to **one joint delta**: not additive effects allocated
  across the paths, not a graph-core term cut, not a value on a structural
  edge. `native_checks.py:test_bridge_replays_every_combined_price` compares
  all attempted E, STRUCT, M4 and F combined prices to the sealed archive.
  Caller-supplied raw recipes are not authentication or proof of launch.
* `menu.py:menu,match,action,propose` reuses graph candidates, pattern
  triggers, fixed variants, shape predicates, host-guard unknowns and the
  final-action key (plus resolved grid, WGM, accumulation, and active pitch).
  It refuses unavailable contracts and inadmissible alternatives before
  pricing; the USO policy cannot be discarded. No `measured_recovery`,
  empirical threshold, fitted edge magnitude or P3 term informs the order.
  `test_bridge.py:test_fixed_menu_ignores_all_empirical_contents` poisons
  the empirical pattern payloads. D3 is **lookup plus price rank**, after
  exposure; holding out a pattern file would not establish discovery when
  its operation is already a substitution edge. The committed proposals
  are the entire menu, not a generator of new values. No automatic grid,
  GSU, mapping, layout, feature selection, re-tuning or GPU follow-up.
* `--available PREPACKED_WEIGHTS` assumes prepacked A; no packing, code
  generation, workspace allocation or setup price. `WORKSPACE` means the
  caller explicitly offers the contract, **not** a memory-fit proof. A
  shape-only guard is not host support. These predictions do not license
  a kernel change. R111 independently reproduced the diagnostic replay:
  F movement is **attenuated, not zero** (§11). That is a model-path fact.
* R114–115 diagnostic hardening, no price or evidence changes:
  `bridge.py:validate,applies,check_annotation` requires exact host types
  before binding and validates terminal routes, recovery-only substitutions,
  summary/payload consistency and unique IDs before attachment. See
  `test_bridge.py:test_raw_types_before_binding,test_rehashed_but_inapplicable_routes_and_contradictory_summary`.

### D3 lookup examples [V, R]

`python3 -m graph_origami.examples` in the extension environment replays
`graph/edits/codex-origami-d3.json:edits` (bridge `5fa0b58f7be`). Four
illustrations selected **after exposure**, not new test cases. All options
are quoted before joining observations; `tools/graph_origami/examples.py:document`
checks each matched price against both the freeze and its score. The unit
is % latency vs the trigger, so a negative delta means recovery.

| case | fixed trigger → action | predicted | measured | interpretation |
|---|---|---:|---:|---|
| K1s | USO1 → deterministic split 2 | −48.745 | −46.323 | only this split measured here; ranked fourth among signed options |
| C1 | USO2 → cap at 2 | +.017 | +1.915 | two templates reduce to this one action; no predicted improvement |
| m5f2598e925 | DP → static Stream-K | −16.696 | −6.910 | fixed planned grid, not stock's −87.56% estimate |
| mbc1f81d0d0 | executed queue → add stealing | +2.347 | +.197 | observed change below its 1 pp floor |

The K1s g=16 model rank is **not** a measurement, launch proof, optimum or
recommendation; its observed delta is null, like every unmatched template.
The prepacked strip and panel estimates tie on this example. An explicit
workspace or packing contract doesn't guarantee any particular implementation
exists. No extrapolation from these four joins to menu accuracy.

## 13. Counter cross-check and scope [R, V]

Acquisition and native changes are owned by `pt/codex-origami-ext`.
This section reports that branch's results, **not** a second acquisition
or evidence for matching historical E launches. References below use
`7d52d08c789:notes/codex-origami-ext.md:Counter agreement` and its
`graph/edits/codex-origami-ext-{counters,layout,exposure}.json:measured_delta`.

* **MI355X primary, explicit off**, 11 endpoints. Waves/grid, MFMA and
  aggregate atomics match 11/11. TCC hit fraction within 10 pp on 10/11;
  fabric read proxy and busy cycles within 20% on **0/11 each**. Work
  counts do not validate service, overlap or the old P2 mode. No arbitrary
  correction for request sizes or differing requester scopes.
* **MI300X primary refused**: `internalArgs1 expected 1275133960, got
  1275592712` (five XCC8 vs XCC1 mismatches; see that note's *Primary
  MI300X frame refused*). Serialized-mapping **post-acquisition diagnostic**
  only: nine endpoints, exact waves/grid, MFMA and aggregate atomics;
  3/9 L2, 8/9 fabric and 3/9 busy within the above thresholds. No merging
  that diagnostic into a primary score. Example slab: +78.26% predicted vs
  +79.83% observed fabric, but ~0 vs +3.47% busy. Not an RDNA pitch test.
* Neither the wave proxy nor the fabric request proxy gives true occupancy,
  MALL hit rate or post-MALL HBM bytes. Those remain **unknown**. The
  L2-level omission in §11 suggests a possible independent test, not a
  license to add a constant. On the separate gfx1201 exposure probe **0/6**
  no-math contrasts passed the registered signal gate; exposure unresolved,
  not a measured zero (`cd3fa297ed7:notes/codex-origami-ext.md:S4 result`).
  That null applies to its proxy support only. No revision evaluated on
  newly exposed E or F would be an independent result.

**Boundary.** This work adds a graph adapter, validation tools and evidence,
not a change to hipBLASLt/TensileLite or a production dispatch policy. The
native opt-in API used here is pinned to `371a329f7b6`, independently of any
later handoff packaging; fetch `origin pt/codex-origami-ext` to obtain that
source object. The handoff series and its product note belong to that
session, not the present graph-only branch. No patch here changes the
incumbent selected at runtime.

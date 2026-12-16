# Independent delta projection: `codex.delta/1`

Artifact: `graph/edits/codex-graph-recovery.json`. Regenerate from the project
directory with `python3 tools/codex_graph_evidence.py` then
`python3 tools/codex_graph_model.py`; `--check` on either verifies the output.
This is a linked, retrospective **projection**, not a second authority on
legality or calibration. It requires no viewer or network. Paths are relative
to `polymorphic-tensile/`.

## Mapping to graph v2 concepts

* `schema_version` is a string. IDs are stable within each collection; prefix
  with `codex.delta/1:` when overlaying independent estimates. Never join by
  display label or array index. A renamed ID, changed unit or changed meaning
  requires a new major version. Additive fields may be ignored.
* `nodes[]`: `id`, `kind`, `label` map to node ID, category and display label.
  `parameter` = tuning parameter, `runtime` = internal/runtime argument,
  `feature` = feature or mode, `mechanism` = service or physical effect,
  `regime` = problem or device input. E.g. `GlobalSplitU`/`GlobalSplitUCoalesced`
  are GSU/GSUC, `Grid` is proposed, not observed workers. `K_START_SPREAD`
  is a shared duty, not a guarantee that logical or physical offsets improve
  performance. `Latency` is an output, not a measured feature.
* `edges[]`: `id`, `source`/`target` node IDs, `type` (constraint, derivation,
  codegen, performance, substitution), `regime` guard, `magnitude` expression,
  `provenance` code symbol. A performance/substitution `sign` is the direction
  of a **component** of latency (+ slower, − faster, +/- conditional), not a
  guaranteed sign for the entire edit. Confidence is hypothetical. `pairs`
  and `reuse`, for example, can oppose each other. These are display formulas;
  do not evaluate as scripts. `tools/codex_graph_model.py:trace` implements
  the arithmetic; `Path.log_ratio` combines terms **once**. Do not add up
  every displayed edge. Structural edges describe the subset needed for this
  back-test, not the complete codegen closure.
* `edits[]`: stable `id`, operation `op`, action key `edit`, `node_ids`,
  `edge_ids` and human path. `remove_node` cuts the requested duty, `add_node`
  exposes a feature and `rewire_edge` changes an existing parameter or driver.
  `baseline_only` is **not admissible**. The affected edges include both
  sides of the contrast; follow the displayed `path` and contributions in
  `graph/codex/predictions.csv` for a cell, not the array ordering.
* `patterns[]`: apply `trigger_edge_id` as the fallback (`clamp`: remove
  stagger; `tail`: replace static tile ownership; `dynamic`: test stealing on
  the queue). `compensation_edit_id` joins the proposed edit, its costs and
  evidence; `node_ids`/`edge_ids` highlight the affected paths. Match the
  `regime_filter` from `tools/codex_graph_model.py:pattern` **and** the actual
  required axis, architecture and capabilities. `admissible_edit_templates`
  maps each requirement to allowed action keys plus its fallback. `keep` is
  a synthetic zero, not a measured edit. An archived pattern is not a win or
  a dispatch rule. `tools/codex_graph_model.py:propose` ranks independently
  of all recorded outcomes. See `graph/codex/decisions.csv` for these rankings.

## Evidence and denominators

`row_keys` partition `graph/codex/predictions.csv:key`; join to the **literal**
concatenation `study + '/' + cell + '/' + edit` in `measurements.csv` (a
dtype in `cell` may contain `/`). See `tools/codex_graph_evidence.py:Regime`
for shape, device and dtype fields; `tools/codex_graph_model.py:strata` for
regime filters. `source` and `geometry` give physical rows and join provenance.

`predicted_pct`/`measured_pct` are **medians of cell latency percentages**
against the experiment's declared reference, preserving failed nulls
(`null_failed`) and negative results. They are not independent samples.
Pattern `*_vs_fallback_pct` is the median of within-cell normalized ratios
`100*((100+option)/(100+fallback)-1)` with both predictions evaluated under
the option's fold. `n` counts matched cells only; two confirmation windows
have no clamp. For stream/queue measurements the declared reference is the
fallback. `paired_vs_clamp_pct` instead uses paired block or replicate ratios
where recorded (`paired_vs_clamp_n`; null if absent). These estimands differ.
Do not ratio the two medians, subtract percentages, or impute a pack from a
different run. The standalone pack estimate is in microseconds; `+withA`,
`+withB`, `+withAB` already include conversion in the observed latency.

`evidence.replication` links the optional external phase-3 replay. Its
`edit_id` references the **planned** edit path. Exclude `intent` from
matched-path claims. `proposed`/`enabled` are the graph minimum and the source
guard choice, repeated on every row of a menu. Count one per `(study,cell)`.
`steal_increment` uses queue as denominator; the other three use the incumbent.
External revision and physical lines are recorded per row; do not add these
to the fitted ledger or count the graph and the source as separate trials.

`evidence.recovery` and `evidence.recovery_folds` are additive decision views.
Reproduce with `python3 tools/codex_graph_checks.py --check`. Resolve
`decision_line` as a physical line in `evidence.rankings`. For a stratum use
the **set** of actions on that line, not the ranking or fitted price from
its case fold. `pattern` and `best_pattern` reference `patterns[].id`; blank
for the menu fallback, semicolon-separated for multiple observed winners.
`predicted_pct` and `observed_pct` are the chosen action vs the declared
reference. The `*_increment_pct` pair instead uses the fallback as divisor:
`paired` is a measured within-block or within-repeat ratio, `normalized` a
ratio of reduced arm estimates, `direct` already uses the fallback, and
`identity` means the fallback was chosen. For `priced_both` require the
exact unique winner and both errors ≤1 pp on a >1 pp opportunity without
a recorded null failure. `active_hits` excludes the two policy and the
identity/already-safe mapping contexts. No new measurements or model choice.

`evidence.reachability` joins the same decision lines and the **observed**
winner's pattern and measurement key. No forecasts are changed. `arm`,
`increment`, `both`, `ranking` encode necessary closed intervals for the
exposure as JSON pairs, blank for the empty set. `ranking` allows ties.
`viable_min,max` delimit the intersection of all requirements. This is
an impossibility diagnostic using the outcome, not a new action policy.

## Concrete overlay crosswalk

`a5dd3377f7b:graph/graph-v2.json` (`polymorphic-tensile/graph-v2/1`) calls
the edge endpoints `src,dst`, classification `kind`, and performance `perf`.
Independent names are local; use the following **concept** joins. Never import
our constants as calibrated canonical coefficients.

| Independent ID(s) | V2 ID or relationship |
|---|---|
| StaggerU, StaggerUMapping, strideShift, GlobalSplitU, GlobalSplitUCoalesced | same IDs; v2 `runtime_arg` takes precedence over parameter categorization |
| USO, StripA, PanelPitchA, StreamK, WorkQueueStealing, K_START_SPREAD | same IDs, even where feature vs tunable classification differs |
| DepthU, MacroTile0, MacroTile1, WorkAssignment | look up the corresponding base parameter, not a new optimized kernel |
| PitchB, Pack, DynamicWorkQueue | PanelPitchB; PACKING_COST / PREPACKED_WEIGHTS; WorkAssignment value, not an additional stealing arm |
| Extent, K, Dtype, CU, Grid | N_out / tokens / batch; Ksize; dtype_bpe; cu_count; proposed workers, not a CU count |
| TileGrid, OperandBytes, WorkspaceBytes | tiles0/tiles1 with batch; volumes computed by `regime`; bytes per workspace element, not allocation capacity |
| Coincidence, Reuse, Locality | CHANNEL_DIVERSITY → CHANNEL_CAMPING; SHARED_OPERAND_REUSE; WG_CHANNEL_SPAN → WG_SPAN_PENALTY. Related paths, **different formulas** |
| Traffic, Critical, Tickets, Latency | PACKING_COST or REDUCTION_TRAFFIC; TAIL_WAVE_FILL with PARTIAL_TILE_FIXUP; QUEUE_ATOMIC; TIME |
| edges `clamp`, `driver`, `pitchA`, `strip`, `split` | `clamp:USO1->StaggerU`, `sub:StaggerUMapping(free0)~StaggerU` (column direction only), `sub:PanelPitchA~StaggerU`, `sub:StripA~StaggerU`, `sub:SummationSplit~StaggerU` |
| edges `tail`, `steal` | `sub:StreamK~GlobalSplitU`, `sub:WorkQueueStealing~StaticGrid` as conceptual links only. The independent increment uses **queue**, not StaticGrid, as baseline |

For other components follow `node_ids` and the cost path. There is no exact
one-to-one correspondence for critical bytes, stall exposure or strip layout.
V2's `sub:KernelSubstitution~StaggerU` has **no admissible analogue** here.

## Version history

`codex.delta/1` (2026-12-16) replaces the unversioned catalogue at
`1106cdc70c9` with linked nodes, guarded edges, matched recovery patterns,
exact row keys and distinct repeated-clamp/bypass records. It adds available
paired R2 contrasts without changing predictions, fold scores or decisions.

Additive `scope` field (same day): `intent` marks a grid mismatch, `repeat`
a historical pick equal to the incumbent, `history` an actual cross-kernel
control. Only `test` records may contribute to patterns. Preserve the priced
controls for auditing but exclude grid mismatches from recovery menus.

`definition_revision=2` adds the previously implicit tile-grid, per-operand
volume and partial-width dependencies. This is an additive definition update,
not a change to IDs, schema fields, model arithmetic or measurements. The
`pitchA`, `pitchB`, `pairs` and `split` sign estimates are now conditional:
physical origins and offsets can cancel. The paths name structural inputs,
not every algebraic use of a shared intermediate. Trace the applicable
subset in `edits[].edge_ids` or the extension's `edge_ids` to `Latency`.

## Linked extension: `codex.delta/1:extension/1`

`graph/edits/codex-graph-cap.json` is an out-of-ledger replay, not a second
measurement of the source session. Resolve `node_ids`, `edge_ids` and the
`ops[].edge_id` references against `base`. `cells[].id` is stable; `shape`
is M,N,K and `starts` is native/column/capped. Evidence paths other than the
independent pin geometry refer to `source_revision`. `predicted_pct` and
`measured_pct` have explicit treatment/reference suffixes: `off` = native,
`col` = ordinary column-only mode, `e1` = capped variant. `log_pressure`
already includes `alpha`; the two log terms give the incremental E1/COL
price. `e1_col_envelope_pct` is its image over the allowed scalar domain,
**not** a confidence interval. `disjoint_matched_interval` compares this
range with ranks 2 and 8 of the nine matched-process ratios, not the median
of 81 pairings shown as `e1_vs_col_pct`. `propose` uses only the incremental
price, never a timing threshold. Reproduce with `python3 tools/codex_graph_cap.py --check`.

`graph/edits/codex-graph-external.json` uses the same extension contract.
Resolve links against the **union** of `base` and the additive `nodes` and
`edges` arrays. `ops` describes the family of alternatives, **not** an
instruction to apply all at once. `edge_ids` includes old edges cut by
rewrites. For an individual contrast, highlight only the affected component
set in `paths[]` joined on `option` (IDs `cx.external.<option>`), not every
edge at once. For incremental references cancel terms common to both paths.
`band.pressure` replaces `pressure`, `band.lag` and `band.time` replace
`reuse` and `rtime`; the old terms are **not additive**. `WorkGroupMapping`
and `PrefetchGlobalRead` denote the base parameters; `LoopOps` is static
instruction metadata. `PanelLag` refines `SHARED_OPERAND_REUSE`.
`SquareTranspose` is the `WGMExchange` in `graph/edits/codex-col-parity-square.json`.
`KRing` is the alternative address update in the ring experiment, not a cap.

The composite `key` identifies a forecast or result. `forecast_line` is a
physical line of `predicted_delta` at `forecast_revision`; `evidence` gives
physical lines in `source_revision` unless prefixed with another SHA. Result
`primary` selects matched native/incumbent comparisons only, including the
flagged `noisy` rows. Keep `intent`, `diagnostic`, same-word `control` and
all incremental denominators for audit. `proposal` is the unrestricted
minimum **within the experiment's modeled capability set**, not necessarily
an action measured in that acquisition. It repeats across the menu, except
the separate queue/steal decision. For instance square `column` is not an
observed arm. `external-device.csv` uses the same forecast lines but reports
a separate kernel-clock sensitivity; it is not extra primary evidence.
Run `python3 tools/codex_graph_external.py --check` and then
`python3 tools/codex_graph_external_score.py --check` from the project root.

`graph/edits/codex-graph-window.json` is a comparison view of the **same**
`cx.external.cap` path, not a new action or acquisition. Follow `base` twice
to resolve node/edge IDs. Join `forecast_line` to the independent forecast
and `peer_line` to the pinned peer ledger. `reference` distinguishes the
native launch from uncapped column USO. `reuse` and `diversity` give the
peer state for native, column and cap, in that order; each diversity pair
is A then B. `matched_interval_pct` is only available for E1/COL. `bound`
describes a **quotient of two ratios** (dimensionless). `probes` records
counterexamples to closure at the named snapshot; these are not candidate
edits. In graph-v2/2 at `33466f469a0` `CONCURRENCY_WINDOW` corresponds to the
WGM and CU inputs to `band.cohort`, `KRing` to `KRing`; `SHARED_OPERAND_REUSE`
is ambiguous until the peer's two definitions are consolidated. Don't merge
the two models' edge weights. Reproduce: `python3 tools/codex_graph_window.py --check`.

`graph/edits/codex-graph-repeat.json` links the **same** `clamp` control
across two different treatment panels, in R2 then R2-column order. Use
`row_keys` for the full edit and `peer_lines` for the physical lines at
`peer:peer_table`. The highlighted edges are the common changed paths.
`max_error_at_least_pp` is half the separation of the two observed effects,
a lower bound for any one structure-only price. `disjoint_*` tests two
closed observed-effect bands for empty intersection. `wide` denotes the
larger of 1 pp and three times each arm's own floor. Do not use the ceilings
as calibration data. Reproduce: `python3 tools/codex_graph_revised.py --check`.

## Graph-v2/3 comparison

`8ac4c8e47ea:graph/schema-v2.md` now serializes `source,target,type` as in
this projection; canonical `perf` corresponds to `performance`. Use the
concept mapping above, not label-based joins. The duplicate reuse node
has been consolidated. `v3-prices.csv` joins `key` to the independent
edit via `edits[].row_keys`, `mid` to the peer's current content key and
`prior_mid` to its legacy ID. Join `family` to `v3-common.csv:case`; only
the **structure** arm is compared there. `v3-folds.csv` checks the peer's
own scoring frames (including proxies where specified), not this common
subset. These are cross-checks of existing prices, not another experiment.

`v3-profiles.csv` is the equal-problem sensitivity of those rows. `rho`
uses the within-problem median of each log ratio; `median_abs_log` uses
the within-problem median of **errors**. `omit_one` is a leave-one-problem
rank sensitivity on the same predictions, not a refit or confidence interval.

`v3-menus.csv` audits `8ac4c8e47ea:graph/eval/success.json`. One row per
closed menu and arm; `arm_mids` joins the cited peer ledger. The `pick`
and `best` include the closed fallback, but `trigger` is the **open**
reference for `*_vs_trigger_pct` (COL on the cap, queue on stealing).
`proposed` and `no_prepack` refer to canonical pattern IDs, first with
both contracts, then with workspace alone. Empty means no proposal.
`observed_action` is set only for a matching final action in that panel;
`exact_winner` requires that action to beat every other observed option
beyond the larger of their individual floors. Apply `failed_null` separately.
`rank_gap_pp` compares predictions; `*_price_error_pp` compares a prediction
and an observation. Positive percentages mean **more latency**, including
the incremental recovery columns, unlike `pattern_lookup`'s positive-gain
return value. Reproduce with `python3 tools/codex_graph_final.py --check`
and `python3 tools/codex_graph_patterns.py --check`.

## Canonical cost-path diagnostic: `codex.graph-zero/1`

`graph/edits/codex-graph-zeros.json` uses the canonical graph at
`peer_revision`, **not** `codex.delta/1`, for `node_ids` and `edge_ids`.
Resolve each `mid` against that revision's `ledger`. `base_edit` precedes
the ordered array of graph-core `ops`; empty base means the incumbent.
`problem` is the typed problem key; `regime` is the common cost signature
of both sides. The `*_reciprocal` fields are exact rational strings, not
evaluated expressions. `proved` counts all signature equalities; `cells`
contains only the non-identity, non-KRing-only edits over the published
miss threshold. `measured_floor=false` means that the numeric cutoff may
be a treatment SD, a proxy, or the 1 pp fallback rather than measured
noise. The proof is about the model, **not** the precision of a timing.

`coverage-common.csv` is the `v3-common.csv` comparison at this later
revision: the same locked keys minus the one newly excluded singleton
`m23298ba0c4`. Regenerate or check both with
`python3 tools/codex_graph_zeros.py [--check]`. No new measurement or fit.

Additive `pressure_envelope` diagnostic: `bounds` are the peer's coefficient
box. For equal non-pressure inputs, `before` and `after` give the arguments
of the three cost terms **before** applying their named coefficients and
the global phase-decay factor. `limits_pct` are attainable per-record
extrema; `gap_pp` is the distance of the observation to that closed interval.
Only nonzero-capable records with `gap_pp > threshold_pp` appear in
`conflicts`. They are disjoint from the zero proof's `cells`. A bound is
not a proposed new weight or a statistical prediction interval.

## Launch identity: `codex.graph-binding/1`

`graph/edits/codex-graph-bindings.json` is a correction overlay on the named
canonical snapshot, not an additional sample. Join `repairs` by `mid`.
Replace `old = [base_edit, edit]` with the record's `base_edit` and ordered
`ops`, leaving both prices unchanged. Resolve the affected `node_ids` and
`edge_ids` in the peer graph. They denote possible outgoing edges of the
same operation names, **not** a path trace. The correction changes arguments
or a reference, not the operation names. `tools/codex_graph_bindings.py:bind`
binds **all** usable prices to their row even when the header agrees.

The additive `handoff` object in `codex-graph-cap.json` separates the former
launch-word reconstruction from the conditional host rule. `fires` is an
effect on that recorded word, **not** a guard result. For a new request use
`tools/codex_graph_cap.py:handoff_cap` with a complete normalized proof. Only
a positive integer means structural match. `None` includes unknown, outside
the tested regime and explicit refusal. Never substitute a measured pin,
predicted gain, host qualification or nominal template for another.

## Overlap extension

`graph/edits/codex-graph-overlap.json` extends `codex.delta/1` as above.
Replace the edges named in `ops` on the stated RDNA domain only. `paths`
enumerate the resulting dependencies by action. `overlap-plan.csv:line`
indexes the physical ledger line; check `key` and the ledger SHA as well.
`native` and `edited` are memory service relative to one compulsory pass,
`compute` the concurrent arithmetic floor in the same units. `serial_log`
is a signed log-ratio increment outside the max (the entire unchanged path
for CDNA). Recover `predicted_pct` with `tools/codex_graph_model.py:Overlap.delta`
before display rounding. `scope=control` contributes denominators only.

`overlap-scores.csv` reports held sets, not new fit results. `purged`
uses the frozen original case prices or stratum exposures (published
precision), `prior` the original half exposure, `overlap` the frozen new
point, `zero` no edit cost. `better,equal,worse` count absolute log errors
relative to zero. `problem_rho` correlates the medians of log ratios per
problem; `problem_log,problem_zero` take the median of per-problem median
absolute log errors. `overlap-decisions.csv:decision_line` joins the old
menus, excluding the removal replay. Same two-denominator score as
`recovery-prices.csv`. Reproduce with `python3 tools/codex_graph_overlap_score.py --check`.

`graph/edits/codex-graph-footprint.json` extends the overlap overlay in
turn. Resolve IDs through both ancestors; replace only the two incoming
edges to `Coincidence` named in this edit. Full action paths include their
unchanged ancestors. `footprint-plan.csv` uses the same columns and keys;
pass `--footprint` to the plan generator to verify this separate snapshot.
`footprint-scores.csv` and `footprint-decisions.csv` use the same definitions
and frozen menus as the overlap tables; pass `--footprint` to the score
script as well. Do not treat the paired controls as independent acquisitions.

`graph/edits/codex-graph-interval.json` is a third linked overlay. Apply
to the footprint graph only. The `--interval` flag selects its separate
`interval-plan.csv`. `lower_pct,upper_pct` already include the serial terms;
project zero onto the closed interval once for `predicted_pct`. Intervals
are conditional on the structural scenario, not statistical error bars.
The CDNA path is unchanged and hence repeated as a degenerate interval.
`interval-scores.csv` and `interval-decisions.csv` have the overlap columns;
in the latter `worst_gap_pp = min(other.lower_pct) − choice.upper_pct`,
`dominates` requires a strictly positive gap and a valid null. The coverage
table counts RDNA observations inside the closed interval and within one
available noise allowance of it. `direction_agrees` is a raw sign count
on intervals excluding zero. `interval-stability.csv` drops one complete
problem per calculation, without retraining; `gap` is the row-weighted
median absolute log error minus that of predicting zero. Regenerate these
four tables with `tools/codex_graph_overlap_score.py --interval`.

## Peer scoreboard audit

`tools/codex_graph_scorecard.py --check` verifies the peer snapshot
`ba543d92523` using immutable Git objects. `scorecard-core.csv` uses the
peer ledger and floor eligibility. Each arm is evaluated separately;
`-printed` denotes peer predictions rounded to .001 pp before scoring.
`all` and `null-clean` overlap. `scorecard-common.csv` uses the independent
ledger and noise rule on the `v3-prices.csv:key,mid` intersection minus
`m23298ba0c4` (singleton). `core` is structure only, `independent` the
original purged LOCO arm, `interval` the later fixed extension. Both tables
use the problem weighting defined above. Summaries reference earlier
forecasts; they introduce no edits or new measured observations.

`scorecard-menus.csv` joins `decisions.csv:decision_line` to the set of
peer measured IDs `mids` and a shared fallback (synthetic `keep` has no
MID). Each exact matched menu appears once per price model. Use the
`core_fold` coefficients for the *whole* peer menu, including the fallback.
All choice, opportunity and hit fields have the independent
`recovery-prices.csv` semantics. Pattern IDs here always refer to the
independent graph's equivalent action, not a peer open-menu proposal.

## Peer gate audit (`codex.peer-gate/1`)

`graph/edits/codex-graph-gates.json` references the pinned **peer** graph's
node and edge IDs. Each op is a conditional multiplier on an already
computed log delta. `STREAMK` names a group, **not** a new node: multiply
the composed result once, not the inputs to its critical-path max. Resolve
`gates-training.csv` by `(fold,arm,term,regime)`; `regime` is `rho_band`,
`n_active` counts rows and `problems` counts distinct training problems.
Missing support cuts the term. `gates-core.csv`, `gates-common.csv` and
`gates-menus.csv` extend their corresponding scorecard tables with these
diagnostic prices. No gated deployment policy is implied.

In `gates-selection.csv` each axis is pooled over disjoint tests except
`in_sample`. Masks are overlapping: `any_raw` / `any_live` any nonzero term
before / after gates, `active` any surviving term exceeding 1e-6 in absolute
log, `printed` a nonzero rounded net price, `above_display` a rounded net
magnitude strictly over .001 pp. `active_same` omits historical selection
controls from `active`; `eligible` omits those controls and failed nulls
from `all`. Scores use unrounded forecasts on the stated subset. Check all
tables with `python3 tools/codex_graph_gates.py --check`.

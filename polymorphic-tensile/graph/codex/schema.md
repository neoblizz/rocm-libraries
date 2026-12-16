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

## Version history

`codex.delta/1` (2026-12-16) replaces the unversioned catalogue at
`1106cdc70c9` with linked nodes, guarded edges, matched recovery patterns,
exact row keys and distinct repeated-clamp/bypass records. It adds available
paired R2 contrasts without changing predictions, fold scores or decisions.

Additive `scope` field (same day): `intent` marks a grid mismatch, `repeat`
a historical pick equal to the incumbent, `history` an actual cross-kernel
control. Only `test` records may contribute to patterns. Preserve the priced
controls for auditing but exclude grid mismatches from recovery menus.

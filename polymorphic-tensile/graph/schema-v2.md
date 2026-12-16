# Graph v2 schema (`polymorphic-tensile/graph-v2/3`)

Graph v2 is the optimization graph used by graph-core. Each optimization is a graph edit, and
its predicted delta is read off the graph. The JSON is ready for visualization: every node and
edge has a stable id, and patterns and edit records refer to nodes and edges by those ids. No
viewer is part of this deliverable.

| File | Content | Writer |
|---|---|---|
| `graph/param-graph.json` | v1 parameter graph: 456 nodes, 4023 edges (unchanged; referenced by sha256) | pt/param-graph |
| `graph/graph-v2.json` | v2 overlay: nodes, edges, arch constants, prior constants | `tools/graph_core.py build` |
| `graph/constants-v2.json` | calibrated constants (in-sample fit) with bounds and provenance | `tools/graph_core_eval.py` |
| `graph/measurements.csv` | every ingested measured delta, cited by file:line or file#key | `tools/graph_core_ingest.py` |
| `graph/patterns/graph-core-*.json` | recovery patterns (`graph-v2-pattern/1`) | `tools/graph_core_patterns.py` |
| `graph/patterns/*.json` (others) | patterns from other sessions in their own schemas (catalogue) | those sessions |
| `graph/edits/graph-core-*.json` | edit records: predictions committed before measurement | graph-core |
| `graph/eval/*` | folds, predictions, success menus, ledger, P3 transfer, ablation | `tools/graph_core_eval.py`, `graph_core_freeze.py`, `graph_core_ablate.py` |

## Top-level keys of `graph-v2.json`

`schema`, `schema_doc` (this file), `generated_by`, `overlay_of` (the v1 path, sha256 prefix and
counts), `folded` (edges folded from `graph-delta.json` and `streamk-graph-edit.json`), `arch`
(public constants for each architecture), `constants_prior`, `counts`, `nodes` and `edges`.

The v1 graph is not copied. `graph_core.Graph` merges v1 and v2, and on a shared id the v2 node
fields override the v1 node.

## Nodes

Every node has `id` (stable and unique; the build rejects duplicates), `kind`, `label` and
`in_v1`. A node may also carry these fields:

| Field | Meaning |
|---|---|
| `expr` | the mechanism's formula |
| `symbol` | its short symbol |
| `at` | code locations (`path:line`) |
| `meaning` | a description |
| `packed` | the bit field of the launch word (runtime args) |
| `api` | the API attribute |
| `modes` | the feature modes |
| `predicate` | the gate predicate |
| `empirical` | the node is fitted from data, not derived |
| `hypothesis` | the node is a labelled hypothesis |

| kind | n | What it is | Examples |
|---|---:|---|---|
| `runtime_arg` | 5 | launch-word parameters the host may change per call | StaggerU, StaggerUMapping, strideShift, GlobalSplitU, GlobalSplitUCoalesced |
| `derived_runtime` | 2 | quantities the device or host derives from others | SU_eff (device clamp), CONCURRENCY_WINDOW |
| `feature` | 10 | nodes an edit may add or remove, plus the Stream-K dynamic queue mode | USO, StripA, PanelPitchA, PanelPitchB, SummationSplit, StreamK, StreamKDynamicQueue, WorkQueueStealing, KRing, KernelSubstitution |
| `contract` | 2 | caller obligations a compensation may need | PREPACKED_WEIGHTS, WORKSPACE |
| `correctness` | 3 | uniformity clauses | ROW_UNIFORM, COL_UNIFORM, RUN_TO_RUN (see below) |
| `gate_clause` | 5 | host refusals of USO | GATE_ATOMIC_GSU, GATE_STREAMK, GATE_PACKED_INDEX, GATE_MX, GATE_HANDWRITTEN |
| `mechanism` | 26 | performance mechanisms on the path to TIME | K_START_SPREAD, CHANNEL_CAMPING, SHARED_OPERAND_REUSE, TAIL_WAVE_FILL, PERSISTENT_TILE_OVERHEAD, ... |
| `regime` | 14 | regime variables | tokens, N_out, Ksize, dtype_bpe, rho, occupancy, tiles0, tiles1, ... |
| `external` | 13 | endpoints of folded policy and dispatch edges that are not v1 nodes; `declared_by` and `referenced_by` say why | `api.streamKTileSchedulingMode`, `archCaps.NumXCD`, ... |

## Edges

Every edge has `id` (stable and unique), `source`, `target` and `type`. In memory the tools use
`src`, `dst` and `kind`; `graph_core._internal` and `_external` convert between the two, so
either spelling loads. Most edges also carry `provenance`, a list of
`{"type": "code"|"measurement"|"derivation", "at": "path:line"}`.

| type | n | Semantics and extra fields |
|---|---:|---|
| `clamp` | 5 | forced closure: when every field in `when` matches, the closure writes `set`. The edit algebra runs clamps to a fixed point on the effective layer |
| `gate` | 5 | the host refuses USO when `refuse_if` holds. `status: conservative` marks an approximation of the real launch predicate |
| `derivation` | 28 | structural derivation (codegen or host): the target is computed from the source |
| `breaks` | 5 | `predicate` under which the source breaks a correctness clause |
| `requires` | 5 | the source needs the target (a contract or another feature) |
| `perf` | 49 | performance edge (see below); every priced term has a `perf:<M>->TIME` edge |
| `substitution` | 8 | the source can supply the duty the target supplied (see below) |
| `policy_constraint`, `policy_derivation` | 96 | folded from `graph/streamk-graph-edit.json` recovered policy edges |
| `dispatch_*` | 7 | folded Stream-K dispatch edges: reachability, control, validity, codegen, capability |

`perf` and `substitution` edges always carry these four fields; blanks are never written:

- **`sign`**: `+` (time goes up when the source goes up), `-`, `+/-`, or `0`.
- **`magnitude`**: `{"form": "<formula>", "params": ["<constant>", ...]}`, or
  `{"form": "unpriced"}`.
- **`regime`**: an object of conditions such as `{"rho_lt": 0.5, "k_bytes_in": [16384, 32768]}`,
  or `{"unconditional": true}`.
- **`provenance`**: as above.

They also carry `confidence`: `high`, `medium`, `low` or `unrated`.

Edges folded from `graph-delta.json` have ids `gd:<i>:<param>->K_START_SPREAD` and also carry
`supply`.

A `substitution` edge also carries:

- `duty`: the mechanism the target supplied;
- `edit` and `proposal`: `{"ops": "<edit>", "replaces_trigger": bool, "needs": [contracts],
  "params": {"g": [2, 4, 8, 16]}, "unpriced": bool}`;
- `cost` and `admissible`. `admissible: false` keeps KernelSubstitution as a baseline only.

Every performance substitution edge carries a proposal. `sub:StreamK~GlobalSplitU` proposes
`add_node(StreamK)` and needs `WORKSPACE` (codex-review-2 09:09).

## Edit algebra (`tools/graph_core.py`)

An edit is a `;`-separated list of operations.

```
add_node(<Node>[, k=v ...])   USO(mode=1|2); StripA|PanelPitchA(pitch=); PanelPitchB;
                              SummationSplit(g|GSU, GSUC, GA); StreamK(WA=static|hybrid|queue,
                              grid=, parts=); WorkQueueStealing; KRing;
                              KernelSubstitution(MT0, MT1, DU)
remove_node(<Node>)           StaggerU, USO, StripA, PanelPitchA, PanelPitchB, SummationSplit,
                              StreamK, WorkQueueStealing, KRing
rewire_edge(StaggerUMapping, wg0|wg1|wg2|wgSerial|free0|free1|0..3)
set(k=v, ...)                 StaggerU (0 or a power of two), strideShift 0..7,
                              StaggerUMapping 0..3, GlobalSplitU >= 1, GSUC 0/1,
                              DepthU (a positive multiple of 8), MT0, MT1, prepacked,
                              panel_pitch
```

**Fails closed.** The algebra raises an error instead of guessing when an edit has any of:

- an unknown node, op, keyword or requirement;
- a duplicate keyword, or a parameter named twice through an alias;
- a node added twice;
- an invalid value, including StreamK `grid` or `parts` below 1, SummationSplit `g` below 2,
  or both `g` and `GSU`;
- two different final values for one field in ONE edit: `set(SU=4);set(SU=8)`,
  `add_node(StreamK);remove_node(StreamK)`, `add_node(StripA);add_node(PanelPitchA)`,
  `add_node(SummationSplit,g=4);set(GSU=8)`;
- a contradiction such as WorkQueueStealing with an explicit `WA=static`, in either order.

Separate edits still compose; the later one wins.

**Two layers.** Ops write the requested layer, and the forced closure derives the effective layer
from it. `cell["_req"]` keeps the requested values of every field a clamp writes. As a result:

- edits compose: `apply_edit(apply_edit(c, A), B) == apply_edit(c, A + B)`;
- removing a feature restores what its clamps overwrote.

**Requires to a fixed point.** `requires` edges are applied until nothing changes: stealing
implies StreamK with `WA=queue`. The edge `req:WorkQueueStealing->StreamK` is read from the
supplied graph. With it cut, the closure cannot supply Stream-K or the queue, so
`add_node(WorkQueueStealing)` is refused on a data-parallel or static Stream-K cell. It is kept
only on a cell that is already a queue Stream-K cell. `remove_node(StreamK)` clears `WA`, the
grid and the parts, so a later bare `add_node(StreamK)` starts from `WA=static` again. These
changes answer codex-review-2 09:20 and 09:21.

**Uniformity.** `correctness(cell)` separates the structural start invariance
(`START_ROW_INVARIANT`, `START_COL_INVARIANT`) from validated uniformity, following
codex-review-2 09:16:

- `ACCUMULATION` is one of four values:
  - `single`: GSU 1;
  - `deterministic`: GA 2, 3 or 4, or the Stream-K partials buffer;
  - `atomic`: GA 0 or 1 with GSU > 1;
  - `unresolved`: GSU is not a positive integer (for example -1, auto), or GA is absent or
    unknown while GSU > 1.
- `RUN_TO_RUN` holds only for `single` or `deterministic`.
- `ROW_UNIFORM` and `COL_UNIFORM` hold only when the start is invariant AND `RUN_TO_RUN`
  holds.

An unresolved accumulation fails closed. The USO gate refuses it, as it refuses atomic.
Column uniformity means that identical input columns give identical output columns. Row
uniformity is the same statement for rows. Neither means "the rows of one column agree".

**Override validity.** A host-observed `SU_eff_override` applies only at the
`(SU, shift, K, DepthU, GSU, PGR)` signature where it was observed (`SU_eff_at`).

**What a supplied graph changes.** Clamp, gate, requires and substitution edges are read from
the supplied graph at run time. Perf edges act at term level only: removing
`perf:<M>->TIME` zeroes price term M in `predict` (`time_terms`, `cut_terms` in the result).
The formula inside a term, meaning which derivations and upstream perf edges feed it, is a
compiled projection of the graph. Cutting an upstream perf edge such as
`perf:StaggerU->K_START_SPREAD` does not change a price.

**Prediction.** `predict(base_cell, ops)` returns the delta and the mechanism paths it went
through.

**Edits that start from a Stream-K cell** (`_sk_transition`, codex-review-2 09:18–09:21):

- **Probe-only change** (adding or removing stealing at the same work assignment and
  geometry). With the base configuration's time given, the change is anchored on that time.
- **Every other transition**, which also covers every unanchored change:
  - adding stealing to a static grid, which implies WA static -> queue;
  - changing the grid or parts;
  - removing Stream-K.

  These are priced as the composition `(1 + edited/A)/(1 + base/A) - 1` of the two Stream-K
  prices against the data-parallel incumbent A. Both prices use the SAME term mask, so
  `S/Q == (1 + S/A)/(1 + Q/A) - 1` holds under every cut.
- **Refusals.** An anchored non-probe transition is refused (`delta_pct: None` plus `error`)
  rather than priced at a silent 0. So is a composition in which either side clips at -99%.

**Compensation.** `compensate()` ranks substitution proposals for a trigger, with the trigger
itself ("keep") as a candidate.

- **Candidates are filtered before pricing** (`candidate_compensations`):
  - The destination must be a node whose duty the trigger removes or a node it adds
    (`trigger_effect`: StaggerU SU_eff to 0, GlobalSplitU GSU to 1, StaggerUMapping rewired,
    added features).
  - The edge's computable regime must hold: `requirement_in`, `tiles0_ge`,
    `iters_per_split_ge`.
  - None of the candidate's requested fields may be overwritten by a clamp. A split under
    Stream-K, for example, is not eligible.
  - It must not be the trigger itself.
  - Filtered candidates are listed under `ineligible` with the reason.
- **Exclusion.** A keep that a gate refuses is excluded like a refused candidate.
- **Infeasible.** An empty ranked set is reported as `infeasible` with the reasons.
- **The USO policy.** When the trigger enables USO, a candidate that drops USO does not meet
  the requirement. An explicit SU 0 is not the USO policy.
- **Unpriced.** Unpriced proposals carry `None` prices, never NaN.
- **Unpriced trigger.** `predict` may refuse a trigger and return `delta_pct` None with an
  `error`; an anchored Stream-K transition from a Stream-K base is one case. Then:
  - keep is excluded as `unpriced: <error>`;
  - the result carries `trigger_pred_pct: null` and `trigger_error`;
  - no `recovery_ratio_pct` or `recovery_pp` is computed against the undefined trigger. Both
    are null, and candidates keep only their price against the base;
  - each unpriced candidate carries its own `error`;
  - `pattern_lookup` applies the same rule: `trigger_error` is set on every row, and nothing
    is proposable.

**Pattern lookup.** `pattern_lookup()` re-prices the recovery patterns on a new cell.

## Recovery patterns (`polymorphic-tensile/graph-v2-pattern/1`)

```json
{
 "schema": "polymorphic-tensile/graph-v2-pattern/1",
 "id": "graph-core-uso1-col-rewire", "label": "...", "kind": "performance|correctness",
 "trigger": {"edit": "add_node(USO,mode=1)", "node_ids": [...], "edge_ids": [...],
             "removes_duty": "..."},
 "requirement": ["col"],
 "compensation": {"edit": "add_node(USO,mode=2)", "replaces_trigger": true,
                  "params": {"b": [2, 4, 8, 16]}, "node_ids": [...], "edge_ids": [...]},
 "needs": ["PREPACKED_WEIGHTS"], "admissible": true, "unpriced": false,
 "expected_recovery": {"sign": "...", "magnitude": "graph path ...", "regime": {...}},
 "applicability": {"single_problem": true, "GSU_eq": 1, "TPS_ne": "SK", "K_mod_DU_eq": 0},
 "handoff_guard": {"patch": "...", "edit": "set(StaggerU=2)",
                   "predicates": {"arch_in": [...], "MK_in": [[M, K], ...], ...}},
 "shared_node_rule": "...", "limits": ["..."],
 "costs": {...}, "handoff": {"status", "commits", "patch_series", "note", "gaps", "conflicts"},
 "derived_from": [...],
 "measured_recovery": [{"trigger", "compensation", "label", "n",
                        "median_recovery_vs_trigger_pct", "range_pct",
                        "n_paired", "faster_than_trigger", "slower_than_trigger",
                        "pairs": [{"trigger_mid", "compensation_mid",
                                   "derived_vs_trigger_pct", "paired_vs_trigger_pct",
                                   "recovery_vs_trigger_pct", "recovery_basis", ...}]}],
 "measured_recovery_use": "reported only"
}
```

Lookup rules:

- **Trigger match.** A pattern matches when the op sequence and positional arguments agree, and
  every keyword the pattern names has the same value. Keywords the pattern leaves out are
  wildcards, so `add_node(StreamK)` matches every Stream-K arm.
- **Parameters.** A parameterized compensation is expanded, and its best predicted variant stands
  for the pattern. `$NAME` binds a cell field or a derived rule (`DERIVED`: `$E1_SU` is
  `e1_start_count`). An unbound placeholder, or a rule whose guard does not hold, fails closed.
- **Applicability.** The `applicability` predicates must hold on the cell (`check_predicates`).
  Unknown predicate keys fail closed.
- **Three separate answers** (codex-review-2 08:25):
  - the **structural** proposal, from the graph's price;
  - `handoff_guard_shape_match`: a PARTIAL SHAPE MATCH, never a claim that the host patch
    fires. It holds when the guard's shape clauses and the pattern's own applicability all
    hold on the cell (Codex 09:05, codex-review-2 09:09). Host-identity clauses the cell
    cannot carry, such as the solution UID, beta, bias, leading dimensions and explicit
    overrides, are listed in `handoff_guard_unverified`. Derived variables (`$E1_SU`) are always
    computed and never read from cell metadata.
  - `measured_support`: same-problem measured pairs, reported only.
- **Candidate-local failures.** A compensation that contradicts the trigger, such as stealing
  under an explicit `WA=static`, is recorded as a refusal on that pattern. It does not abort
  the lookup (codex-review-2 09:23).
- **Trigger distinction.** `pattern_lookup` matches the TRIGGER EDIT as written:
  `add_node(USO,mode=1)` matches the USO1 patterns, while `remove_node(StaggerU)` matches none of
  them. `compensate` instead works from the trigger's EFFECT, the duties lost and added, so it
  serves both spellings (Codex 09:05).
- **Sign conventions.** `pred_recovery_ratio_pct` and `pred_recovery_pp` are positive when the
  compensation is FASTER than the trigger. The stored `recovery_vs_trigger_pct` and
  `median_recovery_vs_trigger_pct` are time ratios minus one, so they are NEGATIVE when faster
  (Codex 09:05).
- **One action per final word.** Proposals with the same `final_action` (SU_eff, shift,
  mapping and feature state) are one action, and later ones carry `same_final_action_as`.
  Handoff actions are deduplicated the same way (`handoff_same_final_action_as`).
- **Proposal.** The lookup proposes a pattern only when all of these hold: the requirement is
  met, no gate refuses, the needed contracts are offered, the pattern is priced and admissible,
  and it beats the trigger by more than the caller's decision threshold.
- **Measured data.** `measured_recovery` never enters the ranking. Every `trigger_mid` and
  `compensation_mid` resolves in `graph/measurements.csv`.
  - When the compensation row carries a direct ratio against the trigger (`e1_vs_col`), the
    recovery uses it. The field is `paired_vs_trigger_pct`, and `recovery_basis` states what
    the ratio is. For E1/COL it is the median of 9x9 cross-library ratios. It is not
    rep-matched pairs, and it is not paired in time (Codex 09:05; codex-review-2 09:29).
  - Otherwise the recovery is derived as a ratio of two deltas against a shared base. It is
    labelled `recovery_basis: derived` and is not a paired price.
- **Catalogue only.** Correctness patterns (`kind: correctness`) and foreign-schema patterns
  are never priced.

## Edit records (`graph/edits/graph-core-*.json`)

```json
{"schema": "polymorphic-tensile/graph-v2-edit-record/1", "id": "...", "model_commit": "<sha>",
 "frozen_at": "<ISO time>", "status": "frozen before measurement|retrodiction",
 "edit": "<ops>", "nodes": [...], "edges": [...],
 "predictions": [{"cell", "arm", "pred_pct", "paths", ...}]}
```

A retrodiction (a prediction made after the data existed) is labelled as one. The P3 record
(`graph-core-p3-frozen.json`) is a problem-purged historical transfer with prior aggregate
disclosure; see `notes/graph-core.md`.

**Retrodiction records** (`graph-core-retro-<family>.json`, written by
`tools/graph_core_records.py`) are nested. Each record holds:

- the fold and its constants;
- `edits`, one entry per CONCRETE action `(edit_id, base_edit, edit)`. Each entry carries its
  node and edge ids and its `predictions`.

Every prediction repeats its MID's own `edit` and `base_edit`. A label such as `ucp_E1` or
`ws_QA` therefore never assigns the first row's operations to unlike actions (codex-review-2
09:48).

```json
{"schema": "polymorphic-tensile/graph-v2-edit-record/1", "id": "graph-core-retro-<family>",
 "fold": "LOCO:<family>", "constants": {"anchored": {...}, "structure": {...}},
 "edits": [{"edit_id", "edit", "base_edit", "node_ids", "edge_ids", "base_node_ids",
            "base_edge_ids", "n",
            "predictions": [{"mid", "edit", "base_edit", "shape", "N", "dtype",
                             "pred_anchored_pct", "pred_structure_pct", "meas_pct",
                             "noise_pct", "noise_is_floor"}]}]}
```

## `measurements.csv`

There is one row per measured delta of an edit against its base.

**Identity.** `mid` is a content hash of the source, the case, the edit, the problem and the pin.
`mid_a5dd3377f7b` is the positional id the same row had at that commit, so review citations
still resolve.

**Columns by group.**

| Group | Columns |
|---|---|
| Case and edit | `case`, `edit_id`, `edit`, `base_edit` |
| Problem | `arch`, `dtype`, `dtypeB`, `bpe_d`, `transA`, `transB`, `shape`, `M`, `N`, `K`, `batch` |
| Pin | `selection`, `solution` |
| Kernel | `MT0`, `MT1`, `DU`, `PGR`, `WGM`, `SU`, `shift`, `mapping`, `GSU_inc`, `SU_eff_override`, `layoutA`, `ws_bpe`, `occupancy` |
| Measurement | `meas_pct`, `meas_min_pct`, `noise_pct`, `noise_kind`, `n`, `coverage`, `base_us`, `base_ref` |
| Status | `valid` (yes, unvalidated or FAIL), `exclude` (a non-empty reason keeps the row out of fitting and scoring) |
| Labels and derived | `tags`, `cell_key`, `problem_key`, `rho`, `token_band`, `k_band`, `rho_band`, `S_base`, `D_g_base` |
| Citation | `source` (file:line, file:line-range or file#key; sources pinned to other branches start with `origin/<branch>@<rev>:`), `note` |

**Noise.** `noise_kind` separates four kinds of noise value. Only measured floors count for the
"within one floor" metric.

| Kind | Examples | Counts as a floor |
|---|---|---|
| Measured null or A/A floors | A/A floor, null pair, median null | yes |
| Fixed proxies | 0.7%, 4.35% | no |
| Treatment variation | paired SD of the edit's own block deltas | no |
| None | no recorded noise | no |

**Quality tags.** A row tagged `null_failed` comes from a run whose null arm failed parity
(the q128 R2 and strip rounds). It is scored as a test row and reported, but it never enters
a fit or a band (`graph_core_eval.trainable`, codex-review-2 09:15). A menu containing such a
row gets no success credit.

**Evidence binding.** `graph/measurements.sources.json` pins the sha256 of every byte the
ingest reads, including the two remap CPU gate sidecars. The ingest fails closed in three
cases:

- a pinned byte changes;
- a source is new or missing;
- the manifest is absent or empty (codex-review-2 09:27).

Only `--repin` accepts any of these.

Each remap bench row's `gate` must equal `sha256(json.dumps(record, sort_keys=True))[:20]` of
its case's gate record. Every scored USO arm must also meet three conditions:

- it runs `uso=1`;
- it runs on the `on` arm's kernel (same UID and scoped index);
- it passes bitwise, with all four mismatch counts zero.

Otherwise the row is ingested invalid (`remap_gate_faults`).

## Changelog

- **graph-v2/1** (a5dd3377f7b): the overlay, the edit algebra, the delta model and
  `measurements.csv`.
- **graph-v2/2** (11a5b57e9ee): ready for visualization.
  - Every undeclared endpoint is declared as `external`.
  - `perf` and `substitution` edges carry an explicit regime and magnitude
    (`unconditional`, `unpriced`).
  - The noise-kind split.
- **graph-v2/3** (this commit):
  - Edges are serialized as `source`, `target` and `type`.
  - The build rejects duplicate node or edge ids; the stale unpriced `SHARED_OPERAND_REUSE`
    duplicate is removed.
  - New nodes `CONCURRENCY_WINDOW`, `SHARED_OPERAND_REUSE` (priced) and
    `PERSISTENT_TILE_OVERHEAD`.
  - Recovery patterns `graph-v2-pattern/1`.
  - Algebra validation for keywords, values and contradictions; the override signature.
  - Split-stride and GSU-aware residency.
  - S/Q composition through the predicted Q.
  - Same schema version, content additions after the 08:14–08:25 reviews:
    - nine `perf:<M>->TIME` and PACKING_COST edges, so every priced term is an edge;
    - term-level cut semantics;
    - node `StreamKDynamicQueue` and the queue and stealing proposals;
    - duty, regime and clamp filtering before pricing;
    - refused keep excluded, and the `infeasible` flag;
    - contradiction checks on final assignments;
    - the pattern fields `applicability`, `handoff_guard`, `shared_node_rule` and `limits`;
    - final-action deduplication;
    - native adapters `graph-core-col-band-cap` and `graph-core-uso2-keep-start-count`,
      which replace `graph-core-uso2-stagger-cap`.
  - Content additions after the 08:59–09:29 reviews:
    - `handoff_guard_qualified` is renamed `handoff_guard_shape_match`, and
      `handoff_guard_unverified` is added;
    - derived variables cannot be overridden by a cell;
    - candidate-local lookup failures;
    - the accumulation-aware uniformity clauses (`ACCUMULATION`, `START_*_INVARIANT`), with
      the USO gate failing closed on an unresolved accumulation;
    - the live `req:WorkQueueStealing->StreamK` edge;
    - `remove_node(StreamK)` clears WA;
    - Stream-K transitions from a Stream-K base are composed under one mask, and anchored
      reverse transitions are refused;
    - the `sub:StreamK~GlobalSplitU` proposal.
  - Content additions after the 09:31–09:59 reviews:
    - edit records are grouped by the concrete action (edit_id, base_edit, edit);
    - handoff guards are three-valued (True, False, "unknown"), and the E1g and band-cap guard
      clauses are explicit;
    - an unpriced trigger propagates through `compensate` and `pattern_lookup` with its
      reason.

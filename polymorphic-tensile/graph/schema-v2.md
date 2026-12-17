# Graph v2 schema (`polymorphic-tensile/graph-v2/3`)

Graph v2 is the optimization graph used by graph-core. Each optimization is a graph edit, and
its predicted delta is read off the graph. The JSON is ready for visualization: every node and
edge has a stable id, and patterns and edit records refer to nodes and edges by those ids. No
viewer is part of this deliverable.

| File | Content | Writer |
|---|---|---|
| `graph/param-graph.json` | v1 parameter graph, schema 2: 456 nodes, 4023 edges, each edge with a stable id and a confidence rating (referenced by sha256) | `tools/param_graph_build.py`; `tools/param_graph_migrate.py` (schema 1 to 2) |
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

## `param-graph.json` schema 2: edge ids and confidence

Schema 2 adds three fields to every v1 edge and changes nothing else (`tools/param_graph_build.py`
`edge_id`, `rate_edge`, `annotate_edges`):

| Field | Value |
|---|---|
| `id` | exactly `v1:{kind}:{src}->{dst}`. An undirected edge keeps the builder's `(min, max)` order, so the id is the one consumers derived locally from schema 1. Unique. |
| `confidence` | `high`, `medium`, `low` or `unrated` |
| `confidence_basis` | the rule tag, a colon, and the counts the rating was decided on |

The rating says how directly the edge's own evidence shows that the two parameters are related.
It is not a rating of how much the relation matters for performance. Counts are for the
committed graph (4023 edges):

| Kind | Rule | Confidence | Basis tag | Edges |
|---|---|---|---|---:|
| derivation | every site is recorded (`weight` sites) and is a pure expression over solution fields (re-evaluable; `_is_pure`) | high | `derivation-pure` | 658 |
| derivation | otherwise (189 with no pure site, 22 with some) | medium | `derivation-not-pure` | 211 |
| constraint | always: a static reject site, but guard attribution can name a parameter the guard reads without deciding it (the builder's `constraint_derivation` caveat) | medium | `constraint-static` | 618 |
| codegen | always: two parameters read in the same kernel-generation function | low | `codegen-cooccurrence` | 2116 |
| empirical | class-conditioned NMI verdict `survives` on at least one arch (the basis lists the arches) | low | `empirical-survives` | 312 |
| empirical | no arch survives: every verdict is `weakened` (60 edges at best) or `family-structure` (48) | unrated | `empirical-no-survivor` | 108 |

Totals: high 658, medium 829, low 2428, unrated 108. The planned rule held on the data. Every
derivation edge records all of its sites (no derivation edge reaches the 12-item evidence cap),
and every empirical evidence item carries a verdict. The rule still requires all sites to be
recorded before it says `high`, and it rates an empirical item without a verdict
`unconditioned`, so a later rebuild cannot inflate a rating.

**Migration.** The committed file was migrated, not rebuilt (a rebuild needs the TensileLite
source and the shipped-logic statistics). `tools/param_graph_migrate.py --check` reads the
schema-1 bytes at c477dc8dae1 (sha256 `9520120628b7…`, pinned in the tool) and proves:

- every v1 edge is kept, in order, with identical `src`, `dst`, `kind`, `directed`, `weight` and
  `evidence`;
- the ids are unique and equal the derived ids;
- each confidence and basis equals the rule applied to the schema-1 edge;
- every other top-level field is unchanged, and `schema` goes from 1 to 2;
- the file is byte-identical to migrating the pinned bytes again.

`--self-test` makes 16 tampered copies (an evidence value, a weight, an id, an extra field, a
dropped or reordered edge, a top-level field and others) and requires the verifier to refuse each.

**Readers.** `graph_core.Graph` reads only `src`, `dst`, `kind` and `weight`, so schema 2 is
transparent to pricing. The viewer accepts schema 1 or 2 and refuses anything else:

- with schema 1 it derives the ids;
- with schema 2 it uses the stored ids and ratings;
- it refuses a missing, duplicate or non-derived id;
- it refuses a confidence outside the four levels, or an empty basis;
- it refuses a schema-1 edge that carries schema-2 fields.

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
| `mechanism` | 28 | performance mechanisms on the path to TIME | K_START_SPREAD, CHANNEL_CAMPING, SHARED_OPERAND_REUSE, GRID_FILL, TAIL_WAVE_FILL, PERSISTENT_TILE_OVERHEAD, ... |
| `regime` | 14 | regime variables | tokens, N_out, Ksize, dtype_bpe, rho, occupancy, tiles0, tiles1, ... |
| `external` | 14 | endpoints of folded policy and dispatch edges that are not v1 nodes; `declared_by` and `referenced_by` say why | `api.streamKTileSchedulingMode`, `archCaps.NumXCD`, `archCaps.FillSlots`, ... |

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

## Predict output (`polymorphic-tensile/graph-core-predict/1`)

`predict()` returns `structured` with every result, on every return path (`tools/graph_core.py`
`_structured`, `MECH_EDGES`, `UNPRICED_NODES`, `PREDICT_SCHEMA`). It is the machine-readable
companion of the `paths` text, so a consumer never parses path strings.

| Field | Meaning |
|---|---|
| `schema` | `polymorphic-tensile/graph-core-predict/1` |
| `priced_terms` | `[{mechanism, dlog, edge_ids}]`, one per priced term, in pricing order: each mechanism with a non-zero contribution, or for Stream-K one `STREAMK` term. A priced edit that switches work-queue stealing on or off (the `WQS` flag, or the active stealing of a Stream-K cell), or that enters Stream-K with stealing on, adds a zero-dlog `QUEUE` term that names the stealing edges: the queue's price, if any, is inside `STREAMK`, so the total is unchanged. This holds on every return path: entering Stream-K, Stream-K to Stream-K transitions (adding or removing stealing, anchored or structural) and the generic branch. The ids are the edges from the knobs the term reads to TIME (`MECH_EDGES`; a mechanism without an entry gets `perf:<M>->TIME`). A term that reads `MEMORY_BOUNDNESS` also gets `der:mall_bytes->MALL_RESIDENCY` and `perf:MALL_RESIDENCY->MEMORY_BOUNDNESS` when the base or the edited cell is MALL-resident. Only edges of the supplied graph are listed (see `cut_edge_ids`). |
| `unpriced_nodes` | `[{feature, node, edge_ids, reason}]`: nodes the edit reaches that carry no price. Today only `KRing -> SCALAR_LOOP_OVERHEAD` (`perf:KRing->SCALAR_LOOP_OVERHEAD`), listed when the edit switches KRing on **or off**, alone or inside a composite edit. The path text names it too: `add_node(KRing) -> ...` or `remove_node(KRing) -> SCALAR_LOOP_OVERHEAD -> TIME (unpriced: 0)`. A node none of whose edges is in the supplied graph is not reached. |
| `closure_edge_ids` | the clamp and gate edges the closure fired (`clamp:*`, `gate:*`) |
| `mechanism_edge_ids` | the sorted union of the three lists above: only ids of the supplied graph, so every id links |
| `cut_terms` | the result's `cut_terms`: terms the supplied graph cuts (no `perf:<M>->TIME`) |
| `cut_edge_ids` | the ids a reached term would link but the supplied graph lacks: `perf:<M>->TIME` for each cut term, and any other canonical id of a priced term or unpriced node that is absent. Empty on the compiled graph and on the committed overlay. |
| `partial` | the total omits at least one reached mechanism: `unpriced_nodes` is non-empty, or there is no price (`dlog` null) |
| `unpriced` | no price at all: `dlog` is null, or no term is priced and an unpriced node is reached |

A `delta_pct` of 0 means two different things, told apart by the flags. With `unpriced` true
(for example `remove_node(KRing)` alone) it is a pure unknown: only unpriced nodes are reached
and the 0 is not a price. With `partial` and `unpriced` false (for example `remove_node(USO)` on
a cell where no term moves) it is a numerical zero: a priced 0. A refused or unpriced Stream-K
transition (`dlog` null) lists no priced term, `QUEUE` included. Schema `/1` is unchanged: the
fields are additive and no price moved (graph-mag-2 D0, codex-review-4 R32, R44, R45).

**Viewer.** `tools/graph_viz/replay.py` requires this schema. It abstains with "Unpriced path"
when `unpriced_nodes` is non-empty; a test checks that this flag matches the old path-text test
on every ledger case. It refuses a `mechanism_edge_ids` entry that is absent from
`graph-v2.json` (a stale graph). The edit panel shows the coverage (complete, partial or
unpriced), each priced term with its Δlog and edge links, each unpriced node with its reason,
and the full id list. Menus show `compensate()` rows, which keep their own `unpriced` flag but do
not carry `structured`.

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
 "qualification": {"source_commit": "...", "sources": ["path:rows", ...],
                   "result": "...", "measurements": {"..._pct": ..., "..._pp": ...}},
 "verification": {"source": "path:symbol", "result": "..."},
 "measured_recovery": [{"trigger", "compensation", "label", "n",
                        "median_recovery_vs_trigger_pct", "range_pct",
                        "n_direct", "faster_than_trigger", "slower_than_trigger",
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
- **Supplemental evidence.** `qualification` is optional, fixed historical evidence by
  `source_commit` (paths under `polymorphic-tensile/`). Its measurements keep their own
  denominators: `_pct` is percent latency change, negative faster, `_pp` percentage points;
  parallel arrays follow the listed case order. A `verification` may separately cite a
  current check by path and symbol. Neither field enters lookup, filters, ledger joins or
  proposal scores. Never fabricate MIDs or replace native pairs with external record keys.
  In particular, the original cap ledger has **no** same-source F/C pair; the later M4 host
  F/C measurements are not a repair of that historical ledger. The STRUCT amendments in
  `graph/edits/codex-struct-recovery.json:pattern_updates` change signs/limits only.
- **Catalogue only.** Correctness patterns (`kind: correctness`), event triggers with
  `trigger.edit: null`, and foreign-schema patterns are never priced. A foreign record may
  name its v2 adapter in `native_pattern` (the adapter has its own ID, not another trial).
  `graph-core-col-transpose-issue-lag` needs both WGM and shift: `final_action` alone does
  not distinguish WGM1 from WGM8. `graph-core-cell38-dtv-swizzle` records validation norms,
  not bitwise USO. See `tools/graph_core.py:pattern_lookup` and `tools/graph_viz/details.js:measuredGroups`.

## Optional Origami weights and fixed menu

`tools/graph_origami/bridge.py:predict,attach` is a separate, additive
adapter for the **fixed** v2 graph. It does not replace `graph_core.predict`,
rewrite `graph-v2.json`, or interpret term cuts. It accepts a bound incumbent
recipe, not a list of kernels. Example from `polymorphic-tensile/`, with
`PYTHONPATH=tools:<isolated-build>/py` (`notes/graph-origami.md:§8`):

```sh
tools/origami_eval.py predict --case F-6636724d3ff1 --method traffic
tools/origami_eval.py propose --case K1s --base-edit '' --edit 'add_node(USO,mode=1)' \
    --method all --available WORKSPACE --as-graph
```

The stock build uses `--method stock` (default); native switches need the
separate extension build. `--case` binds a `panel.json` or `fresh.json` ID
to its declared UID, release/source index, regime and operations. The Python
entry point `predict(edit, incumbent, regime, *, method='stock', base_edit='',
graph=None)` accepts the corresponding `kernels[uid]` and `rows[i].cell`
objects. External callers are responsible for the authenticity of their
recipes. Graph, recipe and switch identities are in the weight. Invalid
inputs, substitutions of kernels and failed structural gates raise
`ValueError`, not a forecast. Regime integers must be integers (not
booleans, floating-point values or strings), including `n_sum_idx`, PGR,
workspace bytes and stagger fields. `grouped`, `fusedA2A`, `persistent`
and `prepacked` are booleans. The reference `base_edit` is closed before
`edit`. `reference` and `edited` include the requested `_req` layer;
`closure` holds the original trace pairs returned by `apply_edit`.

`polymorphic-tensile/graph-origami-weight/1` prediction fields:

| field | meaning |
|---|---|
| `uid`, `graph_schema`, `changed`, `needs` | Same incumbent on both sides, changed effective fields, required host contracts (not proof of availability). |
| `status` | `priced_grid_proxy` (signed change), `projected_tie` (literal estimator tie, not measured parity), `unsupported` (no usable cost). No status certifies a physical schedule. |
| `delta_cycles`, `delta_pct` | After minus before; percent of before, positive = slower. Both null for unsupported. `refusals` explains why. |
| `weight_id`, `weight` | SHA-256 of `evidence.py:encode(weight)` and its payload. Includes method, source revision, regime, edit, both endpoint cycles, flags, stock launch audit, and where available native launch/observables. `effective_su_pre_partial` precedes SK partial suppression. `projection` preserves even a mismatched numerical estimate for auditing; **never** rank that field. |
| `paths`, `edge_ids` | Mechanism names and routing edges from `graph_core.MECH_EDGES` (explanatory, not a claim that every link has a native term); separately, the actual annotation targets. Only `perf` edges to TIME and applicable `substitution` edges can carry refs. Packing time and KRing local work have no numerical edge. |

`--as-graph` returns **the existing graph schema** with only
`origami: {schema, weights: {weight_id: weight}}` and selected
`edges[].origami_weight_ids: [weight_id, ...]` added. Resolve references in
the top-level dictionary. `aggregation: joint_once` means **one endpoint
difference for the entire transition**. Display it once, not per incident
edge; never sum annotations or add ablation prices. No-op transitions can
have no targets. Dropping these two optional fields recovers the input.
No extra value on constraint, derivation, gate, clamp, requires or codegen
edges (`test_bridge.py:test_one_joint_price_no_structure_changes_or_selector`).
`attach` requires complete prediction objects, one per distinct weight ID.
Duplicate targets, inconsistent top-level summaries or changed routes are
errors even when the caller recomputes the content hash. A substitution
target is only available for a recovery transition matching its admissible
proposal. The hash is a content key, not an authentication mechanism.

`tools/graph_origami/menu.py:propose` returns
`polymorphic-tensile/graph-origami-menu/1`. Same arguments, with a
`trigger` instead of `edit`, `requirement` (`both` by default), `available`
(empty by default; `WORKSPACE`, `PREPACKED_WEIGHTS`). `prices` contains
the trigger price against the closed base, then **recovery** prices for
final actions against the trigger. For role `recovery`, apply `trigger`
and `edit` **separately** on the same closed `base_edit`; `edit` already
includes any retained trigger. `delta_vs_trigger_pct` is positive slower,
`recovery_pct` is its negative. `candidates` lists eligible template IDs,
shape-only guard information, costs by `weight_id`, ties and unsupported
variants; `excluded` lists local structural/contract failures. `ranked`
orders distinct signed actions by increasing latency, `predicted_improvements`
keeps strictly positive recovery only. Neither list includes mere ties or
missing prices. These are model orderings, **not** enabled actions. The
fixed catalogue is not withheld, discovered, or expanded by measurement.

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

**P3 record schema key.** The P3 freeze (880050e8a71, sha256 `6b3f88e1…`) wrote no schema. The
metadata-only commit 3a01f1bedde added one line, the first key, and changed no other byte:
`"schema": "polymorphic-tensile/graph-core-p3-frozen/1"` (new sha256 `cc632cc5…`). Every reader
goes through one verifier, `tools/graph_viz/p3_record.py`. Its `frozen_bytes()` accepts the
frozen bytes, or the frozen bytes plus exactly that line, and returns the frozen bytes. It
compares bytes and digests, then repeats the check on canonical JSON: the record minus the key
equals the frozen record, with the same key order and no duplicate key.

- `p3_record.py --check` verifies the working file and every commit that touched it since the
  freeze.
- `graph_core_freeze.py score-p3` (`verify_trusted`) uses it. Its `TRUSTED` pin is
  (3a01f1bedde, `cc632cc5…`), and the record's history must be exactly that commit and the
  freeze.
- The viewer uses it too (`replay.p3_scores`): the frozen digest, or the current one after a
  re-score, must equal the pin in `graph/eval/p3_heldout.json`.
- `codex_graph_peer_p3.py` and `codex_review_external.py` use `same_record()` where they compared
  the record at the score commit with the record at the freeze commit.
- `graph/eval/p3_heldout.json` keeps the pins it verified when it was scored. Its
  `trusted_snapshot.rule` names the metadata-only commit and the verifier.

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

## Rebuild

`tools/graph_viz/rebuild.sh [-o OUT.html] [--no-browser]` is the one rebuild command. It works
from `polymorphic-tensile/` and stops at the first failure. In order:

1. `python3 tools/graph_core.py build` writes `graph/graph-v2.json`. Its `overlay_of` pins
   `param-graph.json` by sha256 prefix and by node and edge counts.
2. **Pins.** It checks that `overlay_of` binds the param graph and prints the digests of both
   live files. It refreshes any `evidence.sha256` line for those two files; today there is none,
   because the viewer treats them as live inputs. It runs `p3_record.py --check` and
   `additions.py --check` (the graph additions ledger against git, below). It never rewrites
   the historical pins: a mismatch there is a finding. The viewer refuses a malformed line in
   `evidence.sha256`, and a second line for the same file even with the same digest (R42).
3. It regenerates the viewer (`tools/graph_viz/generate.py -o OUT`, by default outside the
   repository).
4. It runs `tools/graph_viz/test_graph_viz.py`, then `check_browser.py` when Playwright and a
   Chromium are installed.

The rebuilt `graph-v2.json` is a tracked file: review its `git diff` before committing it. A
viewer test requires the committed `graph-v2.json` to equal what `tools/graph_core.py` builds
today, and a witness prices a nonzero `GRID_FILL` term through it: the M2 cell
`m2-f16-2048x128x11008` at the frozen `graph-mag2-p3-constants.json` p3 constants, `USO=1; g=2`,
-47.789463% through the overlay and the compiled graph alike. The stale overlay, which lacked
`perf:GRID_FILL->TIME`, priced +4.421074% with `cut_terms=['GRID_FILL']` (codex-review-4 R32).

## Graph additions ledger (`polymorphic-tensile/graph-additions/1`)

The retrodiction records (`graph/edits/graph-core-retro-*.json`) are evidence-pinned and are
never re-minted. Each action stores the node and edge ids that `touched()`
(`tools/graph_core_records.py`) returned against the overlay of its day. Later commits added
overlay nodes and edges, among them `perf:SummationSplit->GRID_FILL`, an edge sourced at an
option-B edit root. `graph/graph-additions.json` records them:

```json
{"schema": "polymorphic-tensile/graph-additions/1",
 "doc": "graph/schema-v2.md, section 'Graph additions ledger'",
 "records": "graph/edits/graph-core-retro-*.json",
 "historical": {"commit": "4b7f69db69d", "path": "graph/graph-v2.json", "sha256": "fe082c97...",
                "nodes": 80, "edges": 208, "topology_sha256": "28a4b3d5..."},
 "additions": [{"commit": "e5091c57a69", "what": "...", "nodes": ["MALL_RESIDENCY"],
                "edges": ["der:mall_bytes->MALL_RESIDENCY", "..."]}, "..."]}
```

- `historical` is the overlay the records were written against: `graph/graph-v2.json` at the
  newest commit that wrote a record. `topology_sha256` is the sha256 of the overlay's topology
  text (`tools/graph_viz/replay.py:topology`): one JSON array per line, `["node", id]` for each
  node, then `["edge", id, type, source, target]` for each edge, each sorted by id.
- `additions` lists, per commit and in commit order, every overlay node and edge added since:
  `MALL_RESIDENCY` and two edges (`e5091c57a69`, M1); `GRID_FILL` and four edges
  (`a203ffda77e`, M2); `archCaps.FillSlots` and two edges (`368b0573440`, the fill_wgp form).
  Nothing was removed or retyped.

**Viewer** (`replay.py:additions`, offline). It refuses a missing or malformed ledger, a
duplicate commit or id, and an id absent from `graph-v2.json`. It forms today's overlay minus
the listed ids and checks every record action against it: the stored ids must equal
`touched(edit, today minus additions)`, and no stored id may be a listed one. That overlay may
not have more nodes or edges than `historical` (an addition missing from the ledger); with the
same counts it must have `topology_sha256`. Fewer is a live what-if cut, such as a removed
`perf:<M>->TIME`, and the records still decide.

**Git** (`tools/graph_viz/additions.py --check`, run by `rebuild.sh`). The historical commit
must be the newest commit writing a record. The blob there must have the ledger's sha256, counts
and topology digest. The committed overlay minus the additions must have exactly its node ids
and edge (id, type, source, target). Each entry's commit must descend from the previous one and
be on HEAD's history. Each entry must list exactly what its commit added: `tools/graph_core.py
build` at the commit minus the same build at its parent, each from that commit's graph inputs.
`--self-test` runs a positive control and refuses six damaged ledgers that the offline check
accepts.

A later overlay change needs a ledger entry in the same commit, and the ledger's pin in
`tools/graph_viz/evidence.sha256` must be updated with it. A change to a historical node or edge
fails both checks.

### Measurement provenance without topology changes

`tools/graph_core.py:uso1_observation` appends a SHA256-bound `measurement`
to the three USO1 clamps and `breaks:row` / `breaks:col`. Its `observed`,
`scope`, `regime`, `receipts` and `qualification` fields describe the
**post-clamp** duplicate-axis checks in `graph/edits/codex-usotail-determinism.json`.
Only `facts.<scope>.cases` count as observations. The B observations use
USO1 on both sides of a split edit, with no OFF comparison at g>1.
These fields are not predicates, a time price or an amendment to gate
logic. No topology ids were added; the additions ledger and its pin are
unchanged.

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
- **graph-mag-2 D0** (no graph-v2 schema change):
  - `param-graph.json` schema 2 (edge `id`, `confidence`, `confidence_basis`; the rule above);
  - the P3 record's schema key and its verifier;
  - `predict()['structured']` (`graph-core-predict/1`);
  - `rebuild.sh`;
  - `graph-v2.json` rebuilt to bind schema 2 and to carry the M1 `MALL_RESIDENCY` node, its
    two edges, the `mall_bw_ratio` prior and the gfx1201 `mall_tier_camping` flag.
- **graph-mag-2 D0, codex-review-4 R30, R32, R42, R44, R45** (no graph-v2 schema change, no
  price change):
  - `graph-v2.json` rebuilt at the final `tools/graph_core.py`: 83 nodes and 216 edges, with
    `GRID_FILL`, `archCaps.FillSlots` and the fill edges (R30). A test requires the committed
    file to equal today's build, and the M2 witness prices a nonzero `GRID_FILL` term (R32).
  - The graph additions ledger `graph/graph-additions.json`, its offline check in the viewer
    and its git check `tools/graph_viz/additions.py`. The retrodiction records and their pins
    are unchanged.
  - `predict()['structured']`: a zero-dlog `QUEUE` term on every priced stealing toggle
    (R32, R44); `KRing` unpriced in both directions, alone or in a composite edit (R32); only
    live edge ids, with `cut_terms` and `cut_edge_ids` for a supplied cut graph (R45).
    Schema `/1` is unchanged: the fields are additive. No `dlog`, `delta_pct` or other result
    field moved on any of the 1,026 ledger rows (anchored and structural, overlay and
    compiled). The path text gains `remove_node(KRing) -> ... (unpriced: 0)` for a removal,
    which no ledger row has.
  - `evidence.sha256` refuses a malformed line and a duplicate filename (R42).

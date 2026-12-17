# graph-core: the graph of optimizations (schema, edit algebra, held-out results)

Session pt/graph-core, 2026-12-16. Spec: `specs/graph-core.md`. No GPU was used: every
measurement cited here was taken by another session and is ingested read-only.

Labels follow the repo convention:

- **[F]** fact, read from code or derived exactly;
- **[M]** measured, by the session cited;
- **[H]** hypothesis.

Paths are relative to `polymorphic-tensile/`.

## 0. Verdict

The graph is the deliverable, and it exists in these files:

- `graph/graph-v2.json`: 80 nodes and 208 edges, every edge with a stable id.
- `graph/schema-v2.md`: the schema.
- The edit algebra in `tools/graph_core.py`.
- 1026 measured rows that cite file and line: `graph/measurements.csv`, whose source bytes are
  pinned in `graph/measurements.sources.json`.
- 10 graph-native recovery patterns in `graph/patterns/graph-core-*.json`.
- Held-out evaluations in `graph/eval/`.

What it does well, and where it fails:

- **Structure works.** [F] Forced closure, gates, requires, contradictions and duty-filtered
  compensation search fail closed. They are self-tested (`python3 tools/graph_core.py check`,
  all passing).
- **Ranking transfers moderately; magnitude does not beat zero in most families.** [M]
  - Leave-one-case-family-out (LOCO), anchored arm: Spearman 0.52–0.89 in all six priced
    families with more than three rows.
  - The median |log ratio| beats the zero predictor in four families: col_stagger_cap,
    column_mode, option_b and codegen_kring.
  - It loses to zero in four: layout_remap (by 0.0002), streamk+ws, su_removal and
    kernel_substitution. stride_shift ties.
  - On a quality-screened subset, zero wins outright. codex-review-2 09:15 screened on the
    recorded floor metadata and kept n=399 rows, then ran fixed LOCO. The structure arm scored
    median |log| 0.02410 against zero's 0.01709, and 118 floor hits against 137. This is
    reported by the reviewer; I have not reproduced it.
  - The su_removal and streamk+ws folds measure transfer of PRIORS for those mechanisms, not
    learned improvements (codex-review-2 09:00). After purging, su_removal trains on only 61
    rows, and streamk+ws trains on non-stream rows only.
  - **Pooled, held out, the magnitudes lose to zero** (orchestrator 09:52; section 7.6). LOCO
    over 893 rows: median |log| 0.0309 anchored and 0.0312 structure, against zero's 0.0257.
    Weighting each of the 208 problems once: 0.0304 and 0.0315 against 0.0225. In sample the
    graph beats zero (0.0225 anchored against 0.0257), so the loss is transfer.
  - **Identification is one cause** (it is not shown to be the only one; Codex 10:25). [F]
    In the su_removal fold, all 61 training rows are Stream-K rows, so the camping constants
    stay at their priors:
    `kappa_camp` 1.0, `rho0` 2.0 and `I0` 64, against 0.321, 1.414 and 8192 in sample. Within
    the family (LOSO), su_removal roughly ties zero across token bands (0.0244 against 0.0246).
    It loses across K bands (0.0262), fill bands (0.0255) and rho bands (0.0255).
  - **Evidence-gated edge regimes do not fix it.** [M] This arm was designed after the LOCO
    table was seen. Each fold keeps a term in a roofline band only if the fold's own training
    rows support it; the constants are unchanged.
    - It abstains on 757 of 893 rows.
    - Row-weighted it loses to zero by a hair: 0.025800 against 0.025656. Problem-weighted it
      wins: 0.021940 against 0.022456.
    - Pooled ρ falls from 0.552 to 0.241.
    - It prices 118 non-substitution rows on 20 problems. There the ORDINARY graph beats zero,
      0.0452 against 0.0775, and gating makes it worse (0.0536).
- **Success criterion: met as RANK PROXIMITY only, not as decision quality or pricing.** [M]
  These are anchored LOCO results on closed same-run menus (section 7.3).
  - **Ranking.**
    - column_mode: the measured best lies within the band of the graph's top in 56/56 menus.
    - layout_remap: 10/10 credited menus.
    - streamk+ws: 37/41.
  - **The band test is often vacuous.** Every option lies within the band of the top in
    37/56 column menus, 3/10 layout menus and 24/41 Stream-K menus (codex-review-2 09:29).
  - **Pricing is worse than ranking.** The measured best is priced within the band in:
    - column_mode: 39/56, and within one floor in 20/56;
    - layout_remap: 9/10, and 4/10;
    - streamk+ws: 36/41, and 30/41, where most of those are keeps priced at 0.
  - **No priced actions.** No measured Stream-K enable is priced within one floor. Of the
    31 column actions the graph picked, 2 have both the arm and the increment priced within
    one floor.
  - **Not met.** option_b (0/4) and col_stagger_cap. The cap menu is scored against its
    actual trigger, COL. There E1 is never picked, and 0/7 E1/COL increments are priced within
    one floor.
  - Two q128 layout menus whose null arm failed parity get no credit.
- **Held-out proposals are a family tag, not the right fix.** [M] On unseen problems the graph
  proposed, on its own:
  - **Layout.** `graph-core-uso1-panelpitch` on 7 of the 10 credited layout menus, plus 2 of
    the null-failed menus. It never proposed StripA, which was the measured best in 3 menus.
  - **Stream-K.** `graph-core-streamk-enable` on 10 Stream-K menus. 7 are strict wins, none of
    them priced within one floor. 3 are wrong-direction enables on gfx942 (8×3840×2048,
    2×8448×1024, 12×11776×4096). The 5 Stream-K misses are those 3 enables plus 2 false keeps
    (gfx942 464×2432×8192, gfx950 240×512×1280).
  - **Never proposed.** No E1 recovery and no work-stealing recovery.
  - This is retrospective retrieval with the measured arrays removed. It is not a verified
    blind discovery (codex-review-2 09:24).
- **P3 transfer.** [M] P3 is a problem-purged historical transfer with prior aggregate
  disclosure, not blind.
  - The frozen anchored predictions rank P3 at Spearman 0.641 (n=69).
  - Their median |log| of 0.101 is about the same as zero's 0.106.
  - At the P3 guard floor, matched grid, 31.3% are within one floor against zero's 28.4%.
  - S/Q magnitude is much worse than zero: |log| 0.087 vs 0.018.
- **The cap path stays a model error.** [M] The cap/occupancy path (`kappa_reuse` and the
  resident window) cannot price the column-stagger cap:
  - Three fp8 E1/COL cells are structurally zero.
  - No single nonnegative `kappa_reuse` fits the 10555 pins (section 8.1).
  - It is reported as a model limit, not absorbed by refitting (orchestrator 07:53).

## 1. Files

| File | What |
|---|---|
| `graph/schema-v2.md` | node and edge kinds, edge fields, edit grammar, pattern and record schemas, changelog |
| `graph/graph-v2.json` | v2 overlay on the v1 parameter graph (456 nodes, referenced by sha256): 80 nodes, 208 edges |
| `tools/graph_core.py` | build, edit algebra, delta model, compensation search, pattern lookup, `check` |
| `tools/graph_core_ingest.py` | 1026 measured rows -> `graph/measurements.csv`; source manifest |
| `tools/graph_core_eval.py` | calibration, LOCO/LOSO folds, evidence-gated arm, success menus, open-menu proposals, identification |
| `tools/graph_core_scoreboard.py` | held-out ρ and magnitude against zero, per family and pooled (section 7.6) |
| `tools/graph_core_freeze.py` | P3 freeze (before measurement) and the validated P3 scoring |
| `tools/graph_core_patterns.py` | the graph-native recovery patterns with same-run evidence |
| `tools/graph_core_records.py` | retrodiction edit records `graph/edits/graph-core-retro-*.json` |
| `tools/graph_core_ablate.py` | cap-path ablation (`graph/eval/cap_ablation.json`) |
| `tools/graph_core_zeros.py` | structural zeros of the price (`graph/eval/structural_zeros.json`) |

Reproduce, from `polymorphic-tensile/`, CPU only:

```
python3 tools/graph_core.py build && python3 tools/graph_core.py check
python3 tools/graph_core_ingest.py            # fails closed if a pinned source byte changed
python3 tools/graph_core_eval.py --folds all  # ~5 min
python3 tools/graph_core_patterns.py && python3 tools/graph_core_records.py
python3 tools/graph_core_freeze.py score-p3
python3 tools/graph_core_ablate.py && python3 tools/graph_core_zeros.py
python3 tools/graph_core_scoreboard.py        # --prefix loco | in_sample | loso_<axis>; --selective
```

## 2. Schema (summary; the full text is `graph/schema-v2.md`)

[F] **Nodes.** Every node has `id`, `kind` and `label`. The kinds are:

- `runtime_arg` (StaggerU, StaggerUMapping, ...);
- `derived_runtime` (SU_eff, CONCURRENCY_WINDOW);
- `feature`: the nodes an edit adds or removes, plus `StreamKDynamicQueue`;
- `contract` (PREPACKED_WEIGHTS, WORKSPACE);
- `correctness` (ROW_UNIFORM, COL_UNIFORM, RUN_TO_RUN). Validated uniformity needs a
  structurally invariant start AND a resolved deterministic accumulation; an atomic or
  unresolved split earns no axis (codex-review-2 09:16; schema "Uniformity");
- `gate_clause`;
- `mechanism`, which includes TIME;
- `regime`;
- `external`, for endpoints of folded policy and dispatch edges.

[F] **Edges.** Every edge has `id`, `source`, `target` and `type`. The build rejects duplicate
ids (`tools/graph_core.py:866`). The types:

- `clamp` (5);
- `gate` (5);
- `derivation` (28);
- `breaks` (5);
- `requires` (5);
- `perf` (49);
- `substitution` (8);
- folded `policy_*` (96) and `dispatch_*` (7).

Every `perf` and `substitution` edge carries `sign`, `magnitude` (form and constants), `regime`,
`provenance` and `confidence`. Every term the model prices has a `perf:<M>->TIME` edge.

[F] **What a supplied graph changes** (Codex 08:14):

- Clamp, gate, requires and substitution edges are read from the graph passed in, so editing
  them changes the algebra. The requires edge `req:WorkQueueStealing->StreamK` became live at
  0f454eb8040: cutting it refuses stealing wherever the closure would have to supply Stream-K
  or the queue (codex-review-2 09:21).
- Perf edges act at term level. Removing `perf:<M>->TIME` zeroes term M in `predict`
  (`time_terms`, `tools/graph_core.py:1919`).
- The formula inside a term is a compiled projection of the upstream edges. Cutting, say,
  `perf:StaggerU->K_START_SPREAD` does not change a price.
- Self-test: the full graph equals the compiled price; with no perf edges the price is 0; with
  the camping edge cut, CHANNEL_CAMPING is reported as cut.

## 3. Edit algebra

[F] **Edits and layers.** An edit is a `;`-list of `add_node`, `remove_node`, `rewire_edge` and
`set` (grammar in `graph/schema-v2.md`). `apply_edit` (`tools/graph_core.py:1146`) keeps two
layers:

- The **requested** layer: the incumbent's tuned values plus what earlier ops asked for, stored
  in `cell["_req"]`.
- The **effective** layer: the forced closure runs every clamp edge whose `when` holds, to a
  fixed point, then every gate of every active feature.

As a result:

- edits compose (`apply(apply(c, A), B) == apply(c, A + B)`);
- removing a feature restores what its clamps overwrote;
- a host-observed `SU_eff_override` applies only at the `(SU, shift, K, DU, GSU, PGR)` signature
  where it was observed.

[F] **Fails closed.** The algebra raises instead of pricing silently on:

- an unknown node, op, kwarg or requirement;
- a duplicate kwarg or alias;
- a node added twice;
- an invalid value: SU 0 or a power of two; shift 0..7; mapping 0..3; GSU ≥ 1; DU a positive
  multiple of 8 (a measured kernel has DepthU 192); StreamK `grid` and `parts` ≥ 1;
  SummationSplit g ≥ 2;
- two different final values for one field in one edit (codex-review-2 07:53, Codex 08:14);
- WorkQueueStealing with an explicit non-queue WA, in either order.

Self-tests: `tools/graph_core.py:2728`.

[F] **Compensation search** (`compensate`, `tools/graph_core.py:2186`).

1. `trigger_effect` (`:2076`) reads off the effective layers which duties the trigger removes:
   - StaggerU: SU_eff to 0;
   - GlobalSplitU: GSU to 1;
   - StaggerUMapping: the driver rewired.

   It also lists which features the trigger adds.
2. `candidate_compensations` (`:2123`) keeps a substitution edge only if:
   - its destination is one of those nodes;
   - its computable regime holds;
   - no clamp overwrites a field it requests (a split under Stream-K is not eligible);
   - it is not the trigger itself.

   This happens **before** pricing (Codex 08:14).
3. The trigger alone ("keep") is ranked with the candidates. A refused keep is excluded, and an
   empty set is reported as `infeasible`.

   Example: USO1 on a handwritten kernel is infeasible. An explicit SU 0 does not satisfy a USO
   requirement.
4. **An unpriced trigger is excluded, with its reason** (codex-review-2 09:53). `predict` refuses
   some triggers, for example an anchored Stream-K transition from a Stream-K base. Then keep
   is excluded as `unpriced: <reason>`, `trigger_error` carries the reason, and no candidate's
   recovery is computed against the undefined trigger. Candidates keep their price against the
   base. `pattern_lookup` follows the same rule: with an unpriced trigger, nothing is
   proposable. There is a self-test.

Stream-K now has a queue template and a stealing template (`sub:StreamKDynamicQueue~StaticGrid`,
`sub:WorkQueueStealing~StaticGrid`).

[F] **Pattern lookup** (`pattern_lookup`, `:2493`) re-prices every graph-native pattern on a new
cell with the graph's own prediction. Stored measurements are never ranked. It reports, separately
(codex-review-2 08:25):

- the structural proposal;
- whether the cell is a partial shape match for a handoff guard
  (`handoff_guard_shape_match`, with the unverifiable host clauses in
  `handoff_guard_unverified`; never a claim that the patch fires);
- same-problem measured support.

Proposals with the same final launch word are one action (`final_action`, `:2458`). This holds
for host patches too: on 10555 M8192/K8192 and M28672/K8192 the band cap and E1g write the same
word (StaggerU 2), so the lookup reports one action.

## 4. The delta model

[F] **Mechanism model.**

- **CHANNEL_CAMPING.** `dlnT = ln(smax(r(1 + kappa_camp·sigma(I)·h(D_g)), 1)/smax(r, 1))`, with
  - `r = rho/rho0`;
  - `sigma(I) = I0/(I0 + I)`;
  - `h(D) = (C/D − 1)/(C − 1)`;
  - D_g the channel diversity of the resident window's K starts
  (`log_cost`, `tools/graph_core.py:1740`; `_mechanism_state`, `:1624`).
- **SHARED_OPERAND_REUSE.** `kappa_reuse × reuse_excess` over A groups (x, z) and B groups
  (y, z) of the resident (tile, split) pairs.
- **WG_SPAN_PENALTY** (`kappa_local`).
- **Split terms:** REDUCTION_TRAFFIC, EXTRA_LAUNCH, SPLIT_OVERHEAD.
- **POW2_K_ALIAS:** empirical.
- **PACKING_COST:** zero under PREPACKED_WEIGHTS.

[F] **Stream-K and work stealing** (`streamk_structure`, `:1799`; `streamk_from_structure`,
`:1879`):

- The critical path is in mainloop iterations, plus a partial-tile fixup when a workgroup
  boundary falls inside a tile.
- It is floored by tier bandwidth.
- On top come `sk_fixed_us` per launch, `sk_tile_us` per segment and `ws_probe_us` per stealing
  worker.
- S/Q composes from the incumbent: predicted `S/Q = (1 + S/A)/(1 + Q/A) − 1`, never an observed
  Q time (Codex 08:05).

[F] **Resident window** (`resident_pairs`, `:1567`):

- It is the first CUs × occupancy workgroups of the GSU-expanded grid in DefaultWGM order, each
  a (tile, split) pair.
- The split index is decoded before WGM (codex-review-2 08:09).
- The K offset is `DU·(split + GSU·(j<<shift))` for GSUC=0 (codex-review-2 08:13;
  `Components/GSU.py:492-499,551-565`, `KernelWriterAssembly.py:8596-8609`).

**This window is a proxy** (codex-review-2 08:55). Occupancy defaults to 1, so it is the first
64 workgroups on gfx1201. Generated RDNA `CUOccupancy` counts workgroups per WGP (two CUs,
`KernelWriterAssembly.py:394,3104`), so a metadata-based set would be 32 × CUOccupancy.
Neither is the measured concurrent set. Per codex-review-2, using 32 × metadata changes 4 of 214
unanchored R2 priors by at most 0.085 pp.

## 5. Ingestion

[F] **What is in `graph/measurements.csv`.** 1026 rows, from:

- R2 USO cells;
- graph-delta;
- uso-column-mode, including option B;
- codex-remap rounds 1, 2 and strip, with costs;
- feature-enable P2 (gfx942 and gfx950);
- codex-ws;
- feature-enable P3 (held out);
- graph-edit V1, V1b and V2;
- E2, E3 and fairpair;
- uso_perf;
- codex-col-parity, read-only at c6ed3a616b3;
- uso-col-parity, read-only at dd1c03e7ec3.

[F] **Row rules.**

- Every row cites file and line (or a git `rev:path:line`).
- `mid` is a content hash of source, edit and problem.
- A row is fitted or scored only if `valid == yes` and `exclude` is empty.
- Noise kinds are split. Measured floors (null or A/A) count for the within-one-floor metric;
  `proxy`, `treatment` and `none` do not.
- P3 rows carry an exclude reason, so they never calibrate (orchestrator 07:53).

[F] **Evidence binding** (codex-review-2 08:42). The ingest records the sha256 of every byte it
reads in `graph/measurements.sources.json`:

- 42 sources: working-tree files by path, and git objects as `rev:path`.
- A changed byte fails the run closed unless `--repin` (`verify_sources`,
  `tools/graph_core_ingest.py:86`).
- P2 rows also get semantic checks (`p2_semantic_faults`, `:849`):
  - the edit launched;
  - the arm is known;
  - both kernels are named;
  - timings are finite and positive.

[F] **Reviewer fixes to the ingest.** These keep meas_pct unchanged unless stated.

- **E2.** The output byte width was dropped; 66/111 rows were wrong (Codex 08:05).
- **Mixed fp8 B types now carried** (codex-review-2 08:01, 08:40):
  - P2 sk3, 8 rows, expanding DTYPE_MIXED as in `feature_enable_p2.py:1703-1715`;
  - P3;
  - R2, 42 + 8 rows. `cell_key` and `problem_key` include the B type.
- **P3 planned grid.** Per arm: sk_grid, sk4_dyn_grid or sk4_ws_dyn_grid.
  - The guard floor is tagged separately from the verdict floor.
  - `meas_min_pct` comes from the min-call column.
  - Intent misses are tagged.
- **S/Q base.** The S/Q base is the Q row's time, citing the Q and S rows, with the A anchor in a
  tag. Before the fix, all 23 p3_SQ rows used A (Codex 08:09). Their `mid`s changed with the
  citation.
- **R2 q128.** Now tagged `null_failed`.
- **Combined pitch paths.** The 8 combined +B and +AB pitch paths are ledgered and not scored.
- **Treatment SD.** RA/FA paired SD is labelled as treatment variation.
- **Pooled ON.** USO col-parity ON is n = runs_e1 + runs_col (18 pooled processes); the shared
  OFF base is tagged.
- **Coverage** is judged against the campaign's design (codex-review-2 08:57):
  - V1/V1b design 4+4; fairpair design 3+3 (`notes/su0-retune.md:474`);
  - 20 rows with a singleton arm after the cv > 20% filter are excluded: 19 fairpair and 1 V1.

## 6. Calibration

[M] **The fit.**

- Anchored arm; 849 rows (the six `null_failed` rows are not trained on); soft-L1 on `(pred − meas)/sqrt(noise² + 0.01²)` in log time
  (`tools/graph_core_eval.py:257`).
- Two starts; bounds are listed in `graph/constants-v2.json`.
- **Identification.** For each constant, the rows and problems whose prediction moves under a
  1e-3 step (`identification`, `tools/graph_core_eval.py:830`). It is weak below three problems
  or with a single source.

| constant | anchored | structure-only | at bound | exposed rows/problems/sources | prior kind |
|---|---:|---:|---|---|---|
| `kappa_camp` | 0.321 | 0.321 | | 547/108/23 | historical: its scale is the su0 cost of this same campaign (codex-review-2 08:57) |
| `rho0` | 1.41 | 1.41 | | 560/138/23 | hardware (public peaks) |
| `I0` | 8192 | 8192 | **yes (upper)** | 387/64/21 | historical |
| `kappa_reuse` | 0.0139 | 0.0139 | | 553/152/22 | untrained prior 0 |
| `kappa_local` | 0 | 0 | **yes (lower)** | 7/4/2 | 0 |
| `launch_us` | 0 | 0 | **yes (lower)** | 12/2/2, **weak** | typical launch gap |
| `split_wg_cost` | 0.0325 | 0.0366 | | 12/2/2, **weak** | 0 |
| `sk_fixed_us` | −0.38 | 0.556 | | 56/33/3 | 0 |
| `t_fixed_us` | 8.17 | 1.11 | | 32/20/3 | 0 |
| `sk_tile_us` | 0.423 | **−1.0 (lower bound)** | | 56/33/3 | 0 |
| `ws_probe_us` | 0.451 | 0.018 | | 8/4/1, **weak** | 0 |
| `pow2_alias` | 0.0046 | 0.0046 | | 42/8/6 | empirical |

What the table says:

- **I0 at its upper bound.** The phase-lock decay is not identified. The model wants camping not
  to decay with loop length.
- **kappa_local at 0.** The WG span penalty is not supported by the data.
- **launch_us at 0.** The option-B launch cost is not identified (two problems).
- **ws_probe_us.**
  - In the current fit it is exposed by one source experiment (codex-ws).
  - In the frozen P3 fit (19 rows) it was exposed on **one** training problem (WS24, three
    dependent ratios). It is not identified across workloads (Codex 08:14).
- **Structure-only sk_tile_us** sits at its lower bound.

## 7. Held-out evaluation

[F] **Design** (`tools/graph_core_eval.py` docstring).

- **Arms.**
  - anchored: each row's own incumbent time may be used;
  - structure-only: no measured time anywhere; the roofline stands in.
- **Folds.**
  - LOCO over case families (Stream-K and work stealing held out together);
  - LOSO over token band, rho band, K band and grid fill.
- **Purge.** Before fitting, every fold purges training rows that share a problem
  (arch, M, N, K, batch) or any cited source span with a test row.
- **Metrics.**
  - Spearman;
  - median |log((100+p)/(100+m))|;
  - within one measured floor;
  - sign accuracy on resolved rows.
- **Baselines.**
  - zero;
  - legacy: frozen phase predictions or the graph-delta token rule;
  - untrained: prior constants.
- **Legacy figures** (orchestrator 06:33):
  - occ_roof +0.475 is cited as "legacy reported" only. On 7800 records the pooled value is
    +0.760, the ratio value +0.510 and |log| 0.946.
  - The 3/5 phase scorecard is qualitative.

### 7.1 LOCO (anchored; `graph/eval/folds.csv`)

| held-out family | n test | n fit (purged) | Spearman | med abs log | zero med abs log | in floor (n) | zero in floor | legacy Spearman |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| su_removal | 602 | 61 (241) | 0.589 | 0.0295 | **0.0246** | 0.292 (312) | 0.343 | 0.516 |
| column_mode | 135 | 408 (365) | 0.521 | **0.0260** | 0.0269 | 0.366 (131) | 0.351 | 0.674 |
| streamk+ws | 61 | 794 | 0.549 | 0.0774 | **0.0656** | 0.262 (61) | 0.311 | 0.469 |
| layout_remap | 26 | 713 (136) | 0.678 | 0.0135 | **0.0133** | 0.192 (26) | 0.115 | −0.024 |
| col_stagger_cap | 16 | 652 (224) | 0.887 | **0.0109** | 0.0120 | 0.571 (7) | 0.571 | 0.632 |
| option_b | 12 | 791 (58) | 0.608 | **0.233** | 0.357 | 0.083 (12) | 0.000 | — |
| kernel_substitution (scored only) | 18 | 702 (170) | 0.615 | 0.193 | **0.140** | — | — | −0.148 |
| codegen_kring (scored only) | 20 | 652 (223) | −0.318 | **0.0081** | 0.0112 | 0.800 (10) | 0.800 | 0.583 |
| stride_shift | 3 | 847 (5) | — | 0.0556 | 0.0556 | — | — | — |

Structure-only gives the same values except for streamk+ws (Spearman 0.512, |log| 0.101) and
option_b (0.598, 0.245).

su_removal is the honest weak spot:

- After purging its problems only 61 training rows remain.
- Spearman 0.589 beats legacy (0.516), but |log| is worse than zero.

[F] **Reading the su_removal and streamk+ws rows.** They measure transfer of PRIORS for those
mechanisms, not learned improvements (codex-review-2 09:00):

- su_removal trains on 61 rows;
- streamk+ws trains on non-stream rows only, which is why its untrained and trained arms
  coincide.

[M] **Fold audit (codex-review-2 09:00).** The reviewer's audit at 8ac4c8e47ea reproduces the
pooled structure-arm LOCO over 913 rows: Spearman 0.55080, median |log| 0.03146, and 174 of
559 within one floor. Zero scores 0.02580 and 187 on the same rows. Pooled, the graph loses to
zero on magnitude.

[M] **Stream magnitude (codex-review-2 09:07).** Weighted by problem, stream |log| is 0.14813
against zero's 0.05834.

[F] **Quality-tagged rows.** The six `null_failed` rows (q128 R2 and strip) are scored but
never trained on. Before this commit they were admitted to the K-ring, cap, option B, stream
and stride training folds (codex-review-2 09:15). Excluding them leaves every LOCO metric above
unchanged to four decimals. The in-sample fit now has n_fit 849, down from 855.

### 7.2 LOSO (anchored)

The model's |log| beats zero in:

- token bands t1, t64, t128, t512 and t2048 (t2048 only by 0.0002);
- the memory rho band;
- K bands K4-8k and K>8k;
- fill bands fill<1, fill1-4 and fill4-16.

It loses in:

- t16 and t8192;
- the transition rho band (compute ties);
- K2-4k and K<2k;
- fill>=16.

In other words, it adds value where camping and reuse matter: memory-bound, deep K, low fill.
It adds nothing in compute-bound or saturated regimes (compute, t8192, fill>=16), where zero is
already within the floor 50–63% of the time. It loses badly at t16, where |log| is 0.185 against
zero's 0.103. When t16 is held out, stagger removal is over-priced: median prediction +30.9%
against +10.8% measured.

[M] **Scope of those counts** (codex-review-2 09:40, `tools/codex_review_corev3.py --regimes`;
reported by the reviewer, not rerun here):

- **The t16 overshoot.** 61 of the 70 t16 rows overshoot in absolute magnitude. 58 overshoot
  signed. Of the 60 su_removal rows, 50 overshoot; the other 10 of the 70 are four stream rows
  and six substitution rows.
- **The joint memory regime** (rho ≥ 2, K > 4096, fill < 16, no substitution rows). It has 156
  rows on 19 problems.
  - On the K-axis LOSO, anchored scores a median |log| of 0.04394 against zero's 0.10723.
  - Weighting each problem equally, it scores 0.10521 against 0.09470.
  - It has 31 recorded floor hits against zero's 34.
  - So the marginal win is carried by a few row-heavy problems. It is not a regime-wide win.

### 7.3 Success: ranking the successful compensation (`graph/eval/success.json`)

[F] **Menus and rule.**

- A menu holds candidates measured in the SAME run on the same problem and pin, with the
  trigger ("keep") as one candidate.
- The graph picks its lowest prediction, but displaces keep only when it predicts a gain of more
  than 1 pp. That threshold was fixed before testing.
- **Band.** The 80th percentile of the fold's training |pred − meas|, 6–12 pp.
- **Outcomes.**
  - strict: the pick is the unique measured best;
  - near: the pick is within one floor of the measured best;
  - miss: otherwise.
- **Credit.** A menu containing a `null_failed` row is scored but gets no credit (Codex 08:59).
  This affects the two q128 layout menus, R2 and strip.

[F] **Ranking is not pricing** (Codex 08:59, 09:24; codex-review-2 09:29). Two kinds of number
are reported separately:

- **RANK GAP.** pred(measured best) − pred(graph top). It says whether the measured best sat
  near the top of the graph's order.
- **PRICE ERROR.** |pred − meas| of the measured best and of the pick, against the band and
  against one floor.

A rank gap of 0 with a 10 pp price error is a lucky order, not a forecast. "All options within
band of top" counts the menus where the band test cannot fail.

Anchored LOCO results (structure-only in parentheses where it differs):

| family | menus (credited) | strict | near | miss | best ranked 1st (top tied ≤0.05 pp) | rank gap ≤ band | all options ≤ band | best price ≤ band | best price ≤ floor | pick price ≤ band | pick price ≤ floor |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| column_mode | 56 (56) | 23 | 14 | 19 | 40 (10) | 56 | 37 (42) | 39 (40) | 20 | 35 (39) | 16 |
| layout_remap | 12 (10) | 3 | 2 | 5 | 5 (1) | 10 | 3 | 9 | 4 | 10 | 3 |
| streamk+ws | 41 (41) | 15 | 21 | 5 | 31 (13) | 37 (36) | 24 (20) | 36 (32) | 30 | 35 (31) | 30 |
| col_stagger_cap | 7 (7) | 1 | 0 | 6 | 1 (0) | 4 | 4 | 4 | 2 | 6 | 1 |
| option_b | 4 (4) | 0 | 0 | 4 | 0 | 0 | 0 | 2 | 1 (2) | 0 | 0 |

[M] **What the table says.**

- **column_mode.** The measured best is always near the top: rank gap within the band in
  56/56. But in 37 of those menus every option is within the band, so the test could not fail.
  - The measured best is priced within the band in 39 menus and within one floor in 20.
  - Of the 31 picks that are actions, 3 have the increment over keep priced within one floor.
    Only 2 have both the arm and the increment within one floor.
  - **All 21 strict action picks are CONTROLS** (Codex 09:50). They are rows whose
    `col_class` is `identity` or `safe_flip`, for example m26737d0047 at pin 1514 (safe_flip)
    and mf826f846c4 at pin 9477 (identity; `data/uso_r2_colmode_cells_gfx1201.csv:6,13`).
    - None is a shipped live-axis repair (`axis_repair`). The two arm-plus-increment hits are
      also controls, so active column evidence priced in both is 0.
    - `pick_col_class` and `best_col_class` are stored per menu.
- **layout_remap.** The rank gap is within the band in 10/10, but every option is within the
  band in only 3/10.
  - Strip down128 has rank gap 0, yet the strip arm is priced −0.71% against −10.67% measured.
    That error of 9.96 pp is larger than the 7.90 pp band.
  - Panel and strip tie at the pick in 4 menus.
- **streamk+ws.** The 15 strict outcomes are 8 keeps and 7 enables. The 30 picks priced within
  one floor are all keeps, the synthetic incumbent at 0 (Codex 09:50). None of the 7 enables
  is priced within one floor; the errors are 4.7–23.7 pp. Examples:
  - 2×512×25600: −90.6 predicted, −85.9% measured;
  - 128×128×640: −66.1 predicted, −42.5% measured.

  The 5 misses are three wrong enables and two false keeps:
  - wrong enables on gfx942: 8×3840×2048, 2×8448×1024 and 12×11776×4096;
  - false keeps: gfx942 464×2432×8192 and gfx950 240×512×1280.
- **The WS triad (A, Q, S; 4 menus).** These are a different decision from S/Q. Each menu
  compares the incumbent A, the queue arm Q and stealing S against A. S/Q is the increment of
  stealing over the queue, which the P3 validation scores (section 7.5). The triad's open menu
  makes no offer, so no work-stealing recovery is proposed.
- **col_stagger_cap, scored against its actual trigger.** The closed menu compares ON (keep),
  COL and E1, but the open-menu trigger is COL. So the menu is scored again with COL as keep
  (`vs_trigger`), using the same LOCO constants for E1 and COL (codex-review-2 09:10).
  - The one strict success picks ordinary COL, not E1.
  - Against COL the graph never picks E1. It predicts E1/COL at 0 to +2.1%, while the measured
    E1/COL is −0.9 to −10.6% on six of seven pins.
  - **0/7 E1/COL increments are priced within one floor.** The increments are ratios of the
    two arms against ON in the same run, which reproduces the reviewer's paired 0/7.
  - Keep the arm price, COL/ON, apart from the incremental recovery, E1/COL. The graph prices
    COL/ON at 0 to −2.2% against −2.8 to +11.5% measured. It is opposite in sign on three pins
    and exactly 0 on three, which are structural zeros (8.2).
- **option_b.** The trigger is under-priced and the reduction over-priced (section 8.3).

### 7.4 Held-out proposals (orchestrator 07:53: "show at least one held-out proposal")

[F] **What a match means.** A matching pattern is a FAMILY TAG, not the right fix (Codex 08:59).
`proposal.matching_proposed` says the graph's top proposal belongs to the family's patterns. It
does not say that the proposed compensation was the measured best, or that its price was
right. The exact compensation and its predicted recovery are stored in `success.json` under
`proposal`.

The replay strips the measured arrays from the patterns, so this is retrospective retrieval,
not a verified blind discovery (codex-review-2 09:24).

- **Structure arm** (codex-review-2 09:24, at 8ac4c8e47ea). 61 offers on 21 problems. 19 of
  them match an action measured in the same run, on 11 problems; 12 are wins, on eight
  problems.
- **The other 30 offers.** Their problem is absent from the proposed pattern, and they have no
  same-run match. They are untested, not losses.

[M] **Layout (fold LOCO:layout_remap).** Trigger `add_node(USO,mode=1)`, requirement both.
`pattern_lookup` with the fold's constants proposed `graph-core-uso1-panelpitch` =
`add_node(PanelPitchA)` in 9 of 12 menus: 7 credited plus the 2 null-failed q128 menus. It made
no proposal on the three 14336×512 menus. It never proposed StripA, which was the measured best
in three strip-round menus.

Every price below is the change against KEEP, the USO1 trigger, with the same denominator for
prediction and measurement: `100*((100+arm)/(100+keep)-1)` (Codex 09:24).

Each measured cell lists the candidates as measured vs keep.

| problem | predicted vs keep (every candidate) | r1 measured | r2 measured | strip-round measured | outcomes r1 / r2 / strip |
|---|---:|---|---|---|---|
| 14336×128×4096 (gate128) | −14.73% | panel −31.86% | panel −30.90%, pitch −30.04% | panel −32.19%, strip −32.38% | strict / near / miss (strip best) |
| 4096×128×4096 (q128) | −14.85% | panel −34.19% | panel −32.40%, pitch −30.06% | panel −33.75%, strip −33.17% | strict / near, no credit / near, no credit |
| 4096×128×14336 (down128) | −9.59% | panel −24.74% | panel −24.13%, pitch −24.27% | panel −24.82%, strip −31.78% | strict / near / miss (strip best) |
| 14336×512×4096 (gate512) | −0.21%, no proposal | panel −3.40% | panel −3.93%, pitch −4.03% | panel −5.76%, strip −6.26% | miss / miss / miss (keep picked) |

The graph proposes the right family but less than half the magnitude, and it cannot separate
strip from panel. Expressed as pp against the stagger-on base, the 14336 gate proposal is
17.21 pp against 45.08–47.75 pp measured.

[M] **Stream-K (fold LOCO:streamk+ws).** `graph-core-streamk-enable` was proposed on 10 menus.
Seven are strict wins and three are wrong-direction enables, listed in 7.3. None of the 10 is
priced within one floor:

- 2×512×25600: −90.6 vs −85.9%;
- gfx950 128×128×1024: −73.4 vs −63.2%;
- 8×3840×2048: −49.0 vs +30.1%.

[M] **Column mode.**

- **With prepacked weights offered** (the default), the open-menu top proposal is PanelPitchA
  in 35 menus and StripA in 3. The col rewire is proposable in 31 menus, but never top.
- **Without prepacked weights** (`available=("WORKSPACE",)`, Codex 08:59), the top proposal is
  the col rewire `add_node(USO,mode=2)` in 31/56 menus. The proposed action is the measured
  best in 23 of those 31. In the other 8 the measured best is the `wg0` rewire (4) or keep (4).
- There is no proposal in 25 menus without prepacked weights, and in 18 with them.

[M] **Option B.** The split pattern is never proposable, with or without prepacked weights.
b4 is priced at +41% where +12% was measured (llama-down). Without prepacked weights the open
menu makes no proposal in 4/4 menus, while the measured best was b4 or b4c.

[M] **Cap and E1.** The open menu never proposes E1 or the band cap (section 8.1).

### 7.5 P3: a problem-purged historical transfer (`graph/eval/p3_heldout.json`)

[F] **Status.**

- Predictions were frozen at 880050e8a71 before the measured rows were read, and are
  unchanged.
- The 07:53 steering disclosed aggregate P3 outcomes before scoring, so this is **not a blind
  test** (codex-review-2 08:01).
- **Trusted snapshot**, enforced before anything is scored (codex-review-2 09:03).
  `score-p3` refuses to run unless three things hold:
  - The working bytes of five files equal pins committed in `tools/graph_core_freeze.py`
    (`TRUSTED`). The files are the frozen forecast at its freeze commit 880050e8a71, and the
    two plan tables and two measured tables at 8f4c2e40182, the rev the freeze read.
  - The bytes at those commits equal the same pins, and the tables also match the ingest
    manifest.
  - Only the freeze commit has ever touched the frozen record.

  Recording digests after the fact, as before, proved nothing. Re-scoring with the pins
  reproduces `p3_heldout.json` exactly, apart from the added `trusted_snapshot` block. A frozen
  record at any other path is refused.
- **What the pins do and do not cover.** The reviewer's negative suite at 8ac4c8e47ea
  (`codex_review_external_guard.py`) still accepted 10 of 21 corrupted inputs (missing or wrong
  UID, not launched, one block, broken citation and similar). Each of those corruptions changes
  pinned bytes, so with the pins each one now refuses to score. I have not rerun the reviewer's
  tool. The pins certify bytes, not semantics: the per-row checks below remain the semantic
  guard.
- Validation then fails closed on:
  - completeness: 23 cells × 3 arms plus explicit absence;
  - identity: path, solution and grid;
  - finite, positive timings and floors.
- Absent: gfx942:20 (all arms).
- Intent misses: gfx942:3 sk4, sk4_ws and S/Q were priced at grid 304 but launched at 912.
- Verdict floors differ from guard floors in 31 of 69 rows, so both are reported.

| P3 rows | predictor | n | Spearman | med abs log | within verdict floor | within guard floor |
|---|---|---:|---:|---:|---:|---:|
| all arms, all valid | graph anchored | 69 | 0.641 | 0.101 | 0.217 | 0.304 |
| | graph structure-only | 69 | 0.265 | 0.099 | 0.188 | 0.203 |
| | P3 session frozen | 69 | 0.424 | 0.113 | 0.232 | 0.290 |
| | zero | 69 | — | 0.106 | 0.203 | 0.290 |
| matched grid | graph anchored | 67 | 0.648 | 0.101 | 0.224 | **0.313** |
| | graph structure-only | 67 | 0.266 | 0.104 | 0.194 | 0.209 |
| | zero | 67 | — | 0.109 | 0.209 | 0.284 |
| S/Q, matched grid | graph structure-only | 22 | 0.740 | 0.087 | 0.364 | 0.364 |
| | graph anchored | 22 | 0.723 | 0.128 | 0.364 | 0.364 |
| | coherent anchored (S/Q composed from the same frozen S and Q) | 22 | 0.814 | 0.165 | 0.273 | 0.273 |
| | zero | 22 | — | **0.018** | **0.682** | **0.682** |

**Decisions** use point predictions with no guard. Point enables are not guard enables
(codex-review-2 08:04).

- Anchored, all arms: 25 point enables. 18 gained, 5 were clear losses, and 2 of 20 measured
  gains were missed.
- Structure-only: 22 enables. 14 gained, 6 were clear losses, and 6 gains were missed.

**Incremental denominator** (Codex 08:05). The frozen S/Q scores used A as the denominator, so
predicted S/Q ≠ (S/A)/(Q/A). The frozen numbers are kept and qualified, and the coherent row
above composes S/Q exactly.

Future composition goes through `_sk_transition` in `tools/graph_core.py` (codex-review-2
09:18–09:21). It composes `(1 + S/A)/(1 + Q/A)` with the SAME term mask on both arms, so the
identity holds under every cut. The self-test cuts BW_SATURATION and KERNEL_FIXED_LATENCY on a
skinny cell.

- At the reviewer's commit, adding stealing to a static Stream-K base priced only the probe:
  +0.04% direct against −2.91% implied. The base now also pays its WA static -> queue
  transition.

### 7.6 Magnitude against the zero predictor (orchestrator 09:52)

**Frame.** [M] Training uses 849 rows: the six rows whose null arm failed parity are left out
(`trainable` in `tools/graph_core_eval.py`). Scoring uses all 893 usable rows. codex-review-2
09:56 reproduced the structure figures in this frame (ρ 0.54931, median |log| 0.03115
against 0.02566). With the six left out of scoring as well (n=887), the reviewer gets
0.03034 against 0.02542; same direction. The table is printed by
`python3 tools/graph_core_scoreboard.py` from `graph/eval/predictions.csv`.

| family (LOCO) | n | ρ structure | ρ anchored | ρ gated | med abs log structure | anchored | gated | zero |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| su_removal | 602 | 0.589 | 0.589 | — | 0.0295 | 0.0295 | 0.0246 | 0.0246 |
| column_mode | 135 | 0.521 | 0.521 | 0.475 | 0.0260 | 0.0260 | 0.0265 | 0.0269 |
| streamk+ws | 61 | 0.512 | 0.549 | — | 0.1011 | 0.0774 | 0.0656 | 0.0656 |
| layout_remap | 26 | 0.678 | 0.678 | 0.324 | 0.0135 | 0.0135 | 0.0135 | 0.0133 |
| codegen_kring | 20 | −0.318 | −0.318 | 0.318 | 0.0081 | 0.0081 | 0.0125 | 0.0112 |
| kernel_substitution | 18 | 0.615 | 0.615 | 0.212 | 0.1937 | 0.1932 | 0.1318 | 0.1396 |
| col_stagger_cap | 16 | 0.887 | 0.887 | 0.887 | 0.0110 | 0.0110 | 0.0110 | 0.0120 |
| option_b | 12 | 0.598 | 0.721 | 0.598 | 0.2451 | 0.2333 | 0.3254 | 0.3571 |
| stride_shift | 3 | −0.866 | −0.866 | — | 0.0556 | 0.0556 | 0.0556 | 0.0556 |
| **pooled (rows)** | 893 | 0.549 | 0.552 | 0.241 | 0.0312 | 0.0309 | 0.0258 | 0.0257 |
| **pooled (208 problems)** | 893 | | | | 0.0315 | 0.0304 | 0.0219 | 0.0225 |

The gated column is the gated anchored arm. Gated structure gives the same figures in every
row.

- ρ is not defined (—) where the gated arm abstains, because a constant prediction has no rank.
- stride_shift's ρ rests on three rows.
- ρ is computed from full-precision prices. `predictions.csv` now stores 6 decimals in pp.
  At 3 decimals, the pooled structure ρ read 0.55058 against the full-precision 0.54931; only
  ties changed (Codex 10:07).
- **The scoreboard validates its input before scoring** (`load_validated`; Codex 10:35,
  codex-review-2 10:42). It checks:
  - one row per MID, and exactly the MIDs of `measurements.csv`;
  - the usable flag, recomputed from the measurement (valid yes, no exclusion, numeric delta);
  - case, family, edit, N, dtype, delta, noise and source, joined per MID;
  - the exact arm schema of each frame, with no duplicate header and no row with a different
    field count (codex-review-2 10:51);
  - shape and `noise_is_floor`, as well as the fields above;
  - finite prices above −100% on every usable row;
  - activity flags that are 0 or 1.
- [F] Every corruption the reviewers listed now exits 1 with a reason: a deleted, duplicated
  or swapped row; a reactivated or deactivated row; a dropped gated column; nan, empty or
  −100 prices; a mismatched delta, family, source, edit or N. The intact file passes.
- **The prediction values and flags are trusted output of `tools/graph_core_eval.py`.** The
  eval writes their sha256 to `graph/eval/predictions.csv.sha256`. The scoreboard refuses
  every other file, because a flipped activity flag cannot be recomputed from the stored
  prices (codex-review-2 10:49).
- It lists every arm below zero and does not pick one.

**Why LOCO loses (one cause).** [F] The su_removal fold is a prior transfer. Purging same-problem rows
removes every non-Stream-K training row, because each column, layout, cap and ring cell sits
on a problem that su_removal also measures. The fold then fits only the four Stream-K
constants on 61 rows. Camping is priced with the priors `kappa_camp` 1.0, `rho0` 2.0 and `I0`
64, about three times the fitted `kappa_camp` of 0.321. [M] The over-pricing shows where
camping is large (su_removal LOCO, anchored; bias is the median signed log error):

- memory band, 277 rows: 0.0923 against zero's 0.0845, bias +0.029;
- t16, 60 rows: 0.1579 against 0.1027, bias +0.156;
- compute band, 167 rows: 0.0072, a tie with zero;
- t128, 122 rows: the graph wins, 0.1028 against 0.1392.

**Scope of the holdout: problems and families, not kernel labels** (codex-review-2 10:53;
descriptive, reported by the reviewer, not rerun here).

- Of the 832 scored RDNA rows, 89 have the same reference UID label among the eligible
  different-problem LOCO training rows: all 26 layout, all 12 option B and 13 of 16 cap. 551
  have a label not in training, and 192 are unlabelled.
- Excluding identities, substitutions and null failures:
  - pin-to-pin label matches: 66 rows on 10 problems, structure 0.011986 against zero's
    0.013017;
  - absent labels: 372 rows on 56 problems, 0.029815 against 0.022045.
- The family mix differs between the two groups. This is not a fit leak and not proof of
  historical binary identity.

**Within the family (LOSO).** [M] Pooled over rows and then for su_removal (602 rows):

| LOSO axis | pooled anchored | pooled zero | su_removal anchored | su_removal zero |
|---|---:|---:|---:|---:|
| token band | 0.0269 | 0.0257 | 0.0244 | 0.0246 |
| K band | 0.0281 | 0.0257 | 0.0262 | 0.0246 |
| fill band | 0.0255 | 0.0257 | 0.0255 | 0.0246 |
| rho band | 0.0269 | 0.0257 | 0.0255 | 0.0246 |

The camping magnitude does not carry across K, fill or rho regimes even inside its own family.

**Evidence-gated edge regimes** (`learn_gates`, `predict_gated` in
`tools/graph_core_eval.py`). This was the structural attempt the orchestrator asked for:
improve through edge regimes, not by refitting.

- [F] Each fold learns, from its own training rows only, which priced terms stay on in which
  roofline band (`rho_band`). A Stream-K or stealing price counts as one term.
- A term stays priced in a band if both of these hold:
  - it is active on at least GATE_MIN = 5 training rows there;
  - the median |log error| over those rows is lower with the term than without it.
- Otherwise the edge is cut in that band, like a term-level cut. The constants are the fold's
  ordinary fit; nothing is refit.
- GATE_MIN was fixed before the first run and was not tuned. The arm itself was designed
  AFTER the LOCO table above was seen, so it is post hoc.
- The gates for every fold are in `graph/eval/folds.json` (`arms.<arm>.gates`), and the priced
  terms in `graph/eval/folds.csv`.

[M] **Result: not a fix.**

- Row-weighted, it loses to zero by a hair: 0.025800 against 0.025656. Problem-weighted, it
  wins: 0.021940 against 0.022456. It hits the floor in 191 of 559 rows against zero's 187.
  The reversal comes from where it abstains, not from better prices.
- It abstains on 757 of the 893 LOCO rows. With no in-fold support for camping or Stream-K, it
  prices nothing in su_removal or streamk+ws. Its pooled ρ is 0.241, against 0.552.
- It helps kernel_substitution (0.1318 against zero's 0.1396; ungated 0.1932). Those are
  baseline-only rows.
- It hurts codegen_kring (0.0125 against 0.0081 ungated) and option_b (0.3254 against
  0.2333).
- In sample, the gates cut camping in the transition band (0.02907 with, 0.02706 without) and
  keep it in the memory band (0.07511 against 0.14148).
- GATE_MIN counts rows, not problems. 95 of the 440 retained gates, out of 685 gate cells in
  28 folds, rest on fewer than five distinct training problems. `n_problems` is reported in
  each gate (Codex 10:25).
- **The rho-band LOSO gates price nothing, by construction.** The gates are keyed by rho band,
  and a held-out band has no training rows.
- Two replays found no leakage of held-out responses into gate learning: codex-review-2 10:25
  (`tools/codex_review_gatefit.py`) and Codex 10:25 (`tools/codex_graph_gates.py`).

**Selective view** (post hoc; `python3 tools/graph_core_scoreboard.py --selective`).

- The rows are those on which at least one RETAINED term is active, that is |term dlog| >
  1e-6, the threshold `learn_gates` uses (`*_gated_<arm>_active` in `predictions.csv`).
- An earlier version of this table counted |printed 3-decimal prediction| > 0.001 pp instead.
  That display cut gave different counts in three frames (codex-review-2 10:26).
- Medians are |log| for the anchored arm. "Ordinary" is the ungated anchored arm on the same
  rows.

| frame | rows | problems | gated | ordinary | zero |
|---|---:|---:|---:|---:|---:|
| LOCO | 136 | 21 | 0.07207 | 0.08587 | 0.09850 |
| LOCO without kernel_substitution | 118 | 20 | 0.05364 | **0.04522** | 0.07746 |
| LOSO token band | 579 | 165 | 0.05979 | 0.06721 | 0.06089 |
| LOSO K band | 670 | 186 | 0.03702 | 0.03627 | 0.03267 |
| LOSO fill band | 647 | 173 | 0.03696 | 0.03587 | 0.03644 |
| LOSO rho band | 0 | 0 | — | — | — |
| in sample | 757 | 199 | 0.02965 | 0.02965 | 0.03359 |

What it shows:

- **Out-of-family support exists on only 21 problems.** That is the LOCO rows; once the
  baseline-only substitution rows are dropped, 20 problems.
- **There the ordinary graph beats zero clearly**: 0.04522 against 0.07746. Gating makes it
  worse: 0.05364.
- **Within a family, on these selective subsets**, the results differ by axis (codex-review-2
  10:48). These figures are for the active rows only, not all 893:
  - **K axis (670 rows):** neither arm beats zero.
  - **Fill axis (647 rows, 173 problems):** the ordinary arm narrowly beats zero (0.03587
    against 0.03644), and the gated arm does not (0.03696).
- **Problem sensitivity** (codex-review-2 10:48, `tools/codex_review_influence.py`;
  descriptive, not a significance test).
  - Under LOCO, the ordinary arm misses zero on both the row and problem weightings, whichever
    single problem is deleted.
  - The gated arm's problem-weighted win (0.021940 against 0.022456) rests on 10 problems
    that improve. 196 tie and 2 worsen.
  - Deleting any one problem leaves the gated arm winning by problem in 207 of 208 cases. By
    row it loses in 207 of 208.
- So gating explains the fallback to zero. It does not show whether the camping family can
  transfer across families (Codex 10:25).

**Verdict on magnitude.** [M]

- The graph's held-out ranking is real: LOCO ρ 0.55, and LOSO ρ 0.47–0.61 (anchored, pooled).
- Its held-out magnitudes are not better than predicting zero, pooled. The exception is the
  20 problems with out-of-family support, where the ordinary graph is clearly better.
- [H] Testing whether camping magnitude transfers needs its constants identified on problems
  disjoint from those being predicted. Every camping family shares its problems with
  su_removal, so the ingested measurements cannot do that without leakage.
- Whether more than identification is wrong stays open.
- No GPU was used in this session, so no new measurement was taken. Section 11, step 5 lists
  the measurement that would decide it.

## 8. Failures and model limits

### 8.1 The cap/occupancy path is a model error (orchestrator 07:53; Codex 08:17)

[M] **Ablation** (`graph/eval/cap_ablation.json`). Total soft-L1 loss and the per-family loss in
the anchored in-sample fit, with `kappa_reuse` pinned. The ablation was rerun after the six
`null_failed` rows left training.

| kappa_reuse | total loss | col_stagger_cap | column_mode | layout_remap | option_b | su_removal |
|---|---:|---:|---:|---:|---:|---:|
| 0.0 (pinned) | 5579.4 | 15.9 | 966.1 | 94.7 | 115.2 | 3931.1 |
| 0.05 (pinned) | 5744.0 | 14.6 | 916.0 | 173.4 | 111.1 | 4072.7 |
| 0.1 (pinned) | 6351.0 | 15.3 | 903.7 | 220.7 | 109.3 | 4645.6 |
| 0.3 (pinned) | 8070.9 | 15.9 | 1256.7 | 121.7 | 91.9 | 6128.5 |
| 0.6 (pinned) | 7806.6 | 15.9 | 1439.3 | 93.5 | 96.7 | 5704.9 |
| window, free (0.0139) | 5528.1 | 15.4 | 950.6 | 101.9 | 113.7 | 3890.1 |
| rectangle concurrency, free (0.0282) | 5496.3 | 31.5 | 949.5 | 117.5 | 105.3 | 3836.3 |

- The families want different values of `kappa_reuse`:
  - column_mode prefers about 0.1 (loss 904 vs 966 at 0);
  - su_removal prefers 0 (3931 vs 4646 at 0.1);
  - option_b prefers 0.3;
  - the cap family is flat at 15–16 for every value, which is the structural insensitivity
    shown below.
- No single value serves all of them. The free fit (0.0139) is a compromise dominated by
  su_removal's 602 rows.
- The rectangle concurrency model fits slightly better in total (5496 vs 5528), but it doubles
  the cap family's loss (31.5 vs 15.4).

[M] **Arm vs increment** (codex-review-2 09:10). Each cap pin's cap LOCO fold uses the same
constants for E1 and COL (section 7.3, `vs_trigger`):

- predicted E1/COL: 0 to +2.1%;
- measured E1/COL, as same-run ratios against ON: −0.9 to −10.6% on six pins and +1.0% on the
  seventh;
- 0/7 increments priced within one floor;
- the reviewer's structure-arm values: 10555 gate +0.587 vs −9.918%; 70b q +0.682 vs −5.485%;
  8b q +1.024 vs −3.442%.

The −9.918% E1/COL for the 70b gate is the median of 9x9 cross-library ratios, not rep-matched
pairs and not paired in time (codex-review-2 09:29; `dd1c03e7ec3:tools/uso_col_parity.py:932`).
The same-run ratio of the two arms against ON gives −10.55% for that pin.

[F] **Structural bound.** With the current window, the three fp8 kv512 E1/COL changes are
predicted **0 for every `kappa_reuse`** (tried 0–2):

- the first window sees only 8 M tiles;
- D_g = 8 and reuse_excess are equal in both arms.

Measured E1/COL there is −0.90, −1.00 and −1.10% (paired).

[F] **The 10555 pins.** On 70b gate/up, 70b q and 8b q, predicted E1/COL falls monotonically with
`kappa_reuse`. The fits it would need disagree:

| pin | measured E1/COL | `kappa_reuse` needed (about) |
|---|---:|---:|
| 70b gate/up | −9.92% | 0.25 |
| 70b q | −5.49% | 0.18 |
| 8b q | −3.44% | 0.12 |
| 10614 kv512 | +1.03% | 0.01 |

Worse, the model orders gate and q the wrong way for every coefficient. Codex 08:17 proved the
fixed-prior bound: (F/C)_gate/(F/C)_Q ≥ 0.9998 under the model, where the measured intervals
need ≤ 0.98496.

[H] Missing wave-to-wave panel lifetimes, or a capacity- or tier-gated reuse penalty (L2 reuse
distance; MALL vs DRAM re-fetch), could separate gate (224 M tiles) from q (64). Neither is
tested; nothing was refit to these pins.

### 8.2 Structural zeros (codex-review-2 08:45; `graph/eval/structural_zeros.json`)

[M] A row is a structural zero when the price is exactly 0 for every one of 32 constant draws
(nonnegative penalties, knees and decay scales).

| family | usable rows | identity zeros (correct controls) | unpriced feature (KRing) | active zeros | **actionable** (meas > max(1 pp, floor)) |
|---|---:|---:|---:|---:|---:|
| column_mode | 135 | 52 | — | 2 | **13** |
| su_removal | 602 | 1 | — | 35 | **6** |
| col_stagger_cap | 16 | — | — | 6 | **2** |
| codegen_kring | 20 | — | 11 | — | **5** (USO2 + KRing combined) |
| stride_shift | 3 | — | — | — | **1** |

Examples:

- m6360e4a338 (10132 kv2048, USO2): S_stagger goes 16 → 8, but the window still sees 8 starts,
  with D_g 8/8 and reuse_excess equal. Predicted 0, measured +8.27%.
- m227f8e5fac (kv8192): +6.85%.

These are retrospective model limits, not evidence of a particular hardware mechanism.

[M] **Floor kinds** (Codex 09:28, `7e32cac024c:tools/codex_graph_zeros.py`). The peer proves
all 134 of the 832 RDNA structural zeros analytically, with no constant draws. Equal
concurrency ratio R, rho, iterations, reuse and alias/split/pack inputs give equal `log_cost`
for every admissible coefficient. Of the 27 actionable zeros above (non-identity, not
ring-only, over max(1 pp, the reported noise)):

- 18 have measured floors;
- 7 use the treatment SD;
- 1 uses a proxy;
- 1 has no floor: mfbc40f7a7c, +44.974% with zero STRICT repetitions. It is not a qualified
  effect.

[M] **Wrong signs beyond zero** (codex-review-2 09:31, `tools/codex_review_corebounds.py`;
Codex 09:33). Reported by the reviewers, not rerun here.

- The search covers the 757 matched-pressure cases in which every other term cancels.
- No admissible coefficient box can produce the measured sign in 15 records, at max(1 pp,
  reported noise). Four of them have recorded floors. Examples:
  - m34c3a8cc1e: +6.51% measured, where the graph can only give [−60, 0];
  - mfbd46a0fd2: −5.407% measured, where the graph can only give [0, +200].
- Three more records lie outside the achievable magnitude:
  - m9cb0ca698b: +68.155% against an achievable [−37.975, +32.171]. It has a 4-rep null and a
    geometry proxy.
  - m41e4ad4767 and m57077f1d7e, both with proxy noise.
- The three R2 18944×16×3584 pins cost +2.51 to +3.41%, where the graph permits only
  [−8.45, 0].
- The bound needs no search. A term's signed log difference is monotone in its own
  nonnegative coefficient at a common r = rho/rho0.

These are model limits: refitting cannot reach them. They are not proof of a hardware
mechanism.

### 8.3 Other failures

- **[M] Option B.** The USO1 trigger is badly under-predicted: qwen K=18944 is priced at +0.84%
  where +65–69% was measured. b4 is priced at +41% where +12% was measured on llama-down.
  [H] The reduction traffic is priced at DRAM, but likely stays in MALL.
- **[M] Skinny Stream-K on gfx942.** Predicted −48%, measured +5..+32% on three P2 cells. The
  critical-path model has no term for per-tile partial overhead at N ≫ M with few iterations.
- **[M] S/Q magnitude.** Zero predicts stealing better than the graph does (section 7.5).
  `ws_probe_us` is weakly identified.
- **[M] su_removal |log|.** Worse than zero held out: 0.0295 vs 0.0246.
- **[F] I0 at its upper bound, kappa_local and launch_us at 0.** These parts of the model are not
  identified (section 6).
- **[F] F/A (codex-col-band band arm) is calibration data, not an external test** (Codex 09:11).
  - The nine `ccp_band_FA` rows (`tools/graph_core_ingest.py:src_codex_col_band`) enter the
    full calibration and the bands.
  - They also enter the LOCO training of every fold except col_stagger_cap, which holds them
    out with no same-problem overlap.
  - No forecast was frozen before they were read. Unlike the 92 P3 rows, F/A is not an
    untouched external test across fits, and it is not reported as one.

## 9. Recovery patterns and the handoff inventory

**Historical snapshot.** For current product ranges, later paired cap measurements,
guard limits and the two unpriced adapters, see the [handoff index](handoff-index.md).

[F] **What a pattern is.** Patterns are in `graph/patterns/graph-core-*.json`
(`polymorphic-tensile/graph-v2-pattern/1`). Each carries:

- a trigger edit, and compensation edit(s) with node and edge ids;
- applicability predicates, plus a handoff guard where a patch exists;
- costs and limits;
- same-run measured evidence. Where the row carries a direct ratio (E1/COL), the evidence uses
  it. That ratio is the median of 9x9 cross-library ratios, not rep-matched pairs and not
  paired in time (Codex 09:05). Otherwise the evidence is a labelled derived ratio, not a paired
  price (codex-review-2 08:25).

Patterns from other sessions stay in place as catalogue entries in their own schemas:
`col-band-cap.json`, `feature-enable-p3-*.json`. Their P3 fields are fractions, not pp
(codex-review-2 08:21).

| pattern | trigger -> compensation | same-run evidence vs trigger [M] | handoff status and gaps |
|---|---|---|---|
| uso1-col-rewire | USO1 -> USO2 (replaces) | n=30 med −16.6% (22 faster, 3 slower); R2 n=23 −6.1%; ucp n=10 +1.0% | USO=2 is in PT at 2f5fb23f55e; no patch series, no note |
| uso1-panelpitch | USO1 -> + PanelPitchA (needs PREPACKED_WEIGHTS) | about −28% in all three rounds, 4/4 faster each; the per-call cost +60.6..185.3% is StripA plus a pack, a PROXY (notes/codex-remap-r2.md:648-662) | private prototype; no handoff |
| uso1-strip | USO1 -> + StripA (needs PREPACKED_WEIGHTS) | −32.1% (4/4) | private prototype; no handoff |
| uso1-split | USO1 -> + SummationSplit(g) (needs WORKSPACE) | b4 −24.5% (4/4); b8 +31%; b16 +48%; b4c −23.6% | measured only; no note, no parity statement |
| **col-band-cap** (adapter) | USO2 -> set(StaggerU=b), b by the graph; handoff word b=2 | **no paired F/C** (the F/A and C/A panels are separate) | c2208e89851, 63e38335903 on pt/handoff-col-band-cap (6a55be3ebd7); qualified pins only: M14336/K4096, M8192/K8192, M28672/K8192 at N512 |
| **uso2-keep-start-count** (E1g adapter) | USO2 -> set(StaggerU=$E1_SU) | n=7 direct E1/COL ratios (9x9 cross-library medians, not paired in time), med −1.10% (6 faster, 1 slower) | note `423a131c1c6:handoff/uso2-start-count.md`; grouped fix and test 125838c1b7b / af099456dec; also 29e8fa4d23b, f827c2749b4 on pt/handoff-uso2-start-count. The host rule `423a131c1c6:ContractionSolution.cpp:1734-1765` applies across arch, but the evidence is gfx1201 only; ≤8 clamp steps; an ABI change. Single problems only (shared_node_rule, de541ef3806) |
| streamk-enable | + StreamK | P2 sk3 n=37, med +1.73% (9 faster, 15 slower) | edit record only (S1/S4) |
| streamk-ws | + WorkQueueStealing on the queue arm | n=4, +0.87% (0 faster) | complete negative (handoff/feature-enable-p3-work-stealing.md) |
| kernel-substitution | baseline only (inadmissible, unpriced) | V2 picks: −22% and −18% on picks 2 and 3 | NO KERNEL SUBSTITUTION directive |
| uso-preference-reset | correctness (never priced) | — | 6cc68261afc; no branch, no note |

[F] **The E1 rule.** `e1_start_count` (`tools/graph_core.py:2305`) sets
`StaggerU := ceil_pow2(S_ship)` when `S_ship ≥ 2` and `ceil_pow2(S_ship) < S_col`, where
`S_ship = min(SU_eff, tiles of the incumbent driver)` and `S_col = min(SU_eff, tiles0)`.

- It reproduces all 10 measured launch words of uso-col-parity: 7 fire, 3 are identities.
- That is a consistency check of the port, not a validation of the rule's performance.

**Action identity** (codex-review-2 08:25):

- The two host patches 423a131c1c6 and 6a55be3ebd7 (common base 85cccfff5a5) conflict at
  `ContractionSolution.cpp:1607` in either order.
- On the overlapping qualified pins (M8192/K8192 and M28672/K8192) they write the same word, so
  they are **one action, not two gains**. The lookup reports `handoff_same_final_action_as`.
- M4096/K4096 is an E1 pin but not a band-cap input; M14336/K4096 is the reverse.

**Limits.**

- The grouped-latency bound in `uso2-keep-start-count.json:111` (de541ef3806) is an untested
  hypothesis, not a timing guarantee.
- E1's recovered pp vs OFF is not a paired incremental price: 70b gate +11.77 pp against the
  measured E1/COL −9.918%.

**What the lookup can propose.** `pattern_lookup` can propose the ADMISSIBLE performance
patterns on an unseen cell (Codex 09:24). Three kinds never come out as a proposal:

- **Kernel substitution.** It is inadmissible and unpriced, a baseline only.
- **Stealing on the queue (`streamk-ws`).** Its only price is the probe `ws_probe_us`.
  - The published constants (in-sample fits 0.451 anchored, 0.019 structure) and the
    streamk+ws fold (0.5 prior) are all nonnegative. Under them, stealing never beats its
    trigger.
  - The fit bound allows −5 to 20 µs (`BOUNDS` in `tools/graph_core_eval.py`).
  - [M] `graph/eval/folds.json` holds three negative structure fits:
    - LOCO su_removal: −0.318;
    - LOSO rho transition: −0.747;
    - LOSO K>8k: −1.949.
  - Codex 09:33 counted four at e6bef3f4fed; one fewer remains after the null-failed rows
    left training.
  - Under a negative probe, stealing would be priced as a gain. So "never proposed" holds only
    while the probe is ≥ 0. It is not a structural guarantee.
  - Those fits are not decision folds, and they do not show stealing wins.
- **The cap adapters.** They are proposable, but the graph never prices them above the 1 pp
  threshold (section 8.1).

Section 7.4 shows actual held-out proposals for panelpitch, the col rewire (without prepacked
weights) and streamk-enable. Those are family tags, with the misses cited there.

**Priceable is not the same as demonstrated** (codex-review-2 09:45,
`tools/codex_review_coremenus.py --reach`; reported by the reviewer, not rerun here).

- The split, band-cap, E1g and stealing patterns match their triggers and are priced. None of
  them has ever come out as a held-out proposal.
- Of 120 structure queries, 41 change the top action relative to the frozen prior.
  - All 41 prior endpoints were measured.
  - Under LOCO, none of the 41 is matched: 38 are unmatched and 3 have no offer.
  - These are coverage counts, not head-to-head wins or losses.
- After the null veto, the prior's only dual-priced active win is m923c07f5dd, and that row is
  unpinned.

So "the lookup can propose X" means X is priceable and admissible. A demonstrated proposal is
only one that section 7.4 shows on a held-out menu.

**Handoff guards are partial shape matches** (Codex 09:05; codex-review-2 09:09).

- `handoff_guard_shape_match` is true only when two things hold:
  - the guard's shape clauses hold;
  - the pattern's own applicability holds.
- **Example.** The band-cap guard now checks:
  - dtypeB equal to dtypeA;
  - TN;
  - DU 32 and WGM 8;
  - a single problem.

  So grouped, NN, DU64, WGM4 and mixed-B cells are no longer matches.
- **E1 guard.** It follows the complete handoff branch, pt/handoff-uso2-start-count at
  423a131c1c6 (`handoff/uso2-start-count.md`; grouped fix and test 125838c1b7b and
  af099456dec), not the early 4280dfdf3f8.
  - [F] The host patch and its test are on polymorphic-tensile since the pt/uso-col-parity
    merge (0b9ed7ad655). `ContractionSolution.cpp` (blob fbfd355ac9a) and
    `row_uniformity_gtest.cpp` (blob c4c880b1281) are identical at 423a131c1c6, 0b9ed7ad655
    and this branch (Codex 10:07).
  - The patch is not in develop.
  - There is no arch clause, because the host rule is arch-agnostic.
  - It needs a single problem, batch 1, GSU 1, no Stream-K, K divisible by DU, StaggerU
    mapping 1 and SU > 1.
  - It explicitly rejects fused A2A, persistent and multi-summation launches (Codex 09:50).
  - `$E1_SU` is always derived and never read from cell metadata. [F] With a stale `E1_SU=8`
    on a mapping-1 cell, the binding still uses the derived value. Mapping 0 and mapping 2
    with two batches now fail the guard (codex-review-2 09:42).
  - The host cost is a clamp loop of at most 8 steps per launch, from the handoff's Costs
    section.
- **Band-cap guard.** Besides the clauses above, it requires SU 32, shift 2, mapping 1, no
  fused A2A (Codex 09:50) and no persistent launch. `useTwoTileColumnBand` rejects
  `mapping.isPersistent()` (Codex 10:07).
- **Integer fields are read exactly** (`_host_int` in `tools/graph_core.py`; codex-review-2
  10:14, Codex 10:07).
  - The reviewers found that `n_sum_idx` 0 or 1.5, batch 0 or GSU 0 each still matched the
    E1g shape. The cause was `or 1` and `int()` truncation.
  - Now the value must be an int that is not a bool, or a decimal-integer string. 0 stays 0;
    1.5, True or text fail the clause as malformed.
  - An absent field is "unknown" in a guard. In applicability it takes the host default the
    clause names: batch 1, GSU 1, mapping 0, SU 0, shift 0, one summation index.
  - One missing-field test (`_absent`: None, empty or whitespace-only) serves the guard, the
    integer read and placeholder binding. A blank `n_sum_idx` or GSU is therefore "unknown"
    in a guard, never defaulted into a True match (Codex 10:35, codex-review-2 10:42).
  - The E1 derivation reads mapping and batch the same way.
  - These are CPU tests of malformed inputs. No such cell was measured.
- **Three values.** `handoff_guard_shape_match` is True, False or "unknown" (Codex 09:50).
  - A clause whose field the cell does not state is "unknown" and goes in
    `handoff_guard_unknown`. An absent host field is never taken as proof of dispatch.
  - A stated field that violates a clause is False.
- **Unverified clauses.** Host-identity clauses the cell cannot carry are listed in
  `handoff_guard_unverified`, so a match never claims that the host patch fires. They include
  the solution UID, beta, bias, the leading dimensions, explicit overrides, fused A2A and
  persistent kernels.

**Trigger spelling and signs** (Codex 09:05).

- `pattern_lookup` matches the trigger EDIT as written. `add_node(USO,mode=1)` finds the USO1
  patterns, but `remove_node(StaggerU)` finds none.
- `compensate` works from the trigger's EFFECT, the duties lost and added, so it serves both
  spellings.
- `pred_recovery_ratio_pct` and `pred_recovery_pp` are positive when the compensation is
  faster. The stored `recovery_vs_trigger_pct` is negative when faster.

**Other handoff items.**

- cell38 DTV swizzle: complete (catalogue `feature-enable-p3-cell38-dtv-swizzle.json`).
- codex-ws: complete negative.
- Option B: no note.

## 10. Reviews: responses

| entry | item | status |
|---|---|---|
| 06:29 | patterns, lookup, handoff inventory, held-out proposals | done (sections 7.4 and 9) |
| 06:33 | legacy baselines, duplicate V1/V1b pins in one fold, E3 inverted for removal | done (tags and fold handling; section 7) |
| 06:38 | visualization-ready JSON | done (ids on every node and edge; schema-v2.md) |
| 07:06–07:53 | GSUC, PanelPitchB, leakage purge, structure-only arm, success audit, compositional counterexamples, Fp8 D width, WS queue geometry | done (earlier commits) |
| 07:53 | closure holes, cap path, held-out proposals, P3 as held-out | done; the cap path is reported as a model error (8.1) |
| 07:58 | 926-row audit (pooled ON n, shared OFF base) | done |
| 08:01 | mixed fp8 B in P2/P3; P3 labelled as not blind | done |
| 08:04 | P3 guard-floor reporting, validation, intent misses | done (7.5) |
| 08:05 | S/Q denominator; E2 widths; q128 null_failed; combined pitch; treatment SD | done |
| 08:09 | S/Q base Q; planned grid; memo key; GSU window | done |
| 08:11 | duplicate node id | done (the build rejects duplicates) |
| 08:13 | split stride with GSUC=0 | done (self-test) |
| 08:14 | refused keep; duty filtering; arg validation; ws_probe identification; perf cut semantics | done (sections 3, 2 and 6) |
| 08:17 | duplicate SHARED_OPERAND_REUSE; window structural bound | done; the bound is reproduced in 8.1 |
| 08:21 | native adapters for col-band-cap and E1g; P3 fractions; nonfinite placeholder | done |
| 08:25 | action identity, untested grouped bound, unpaired recovered pp | done (section 9) |
| 08:40 | mixed R2 B labels | done (50 rows) |
| 08:42 | evidence binding | done (sha256 manifest, fail closed; P2 semantic checks) |
| 08:45 | structural zeros | done (8.2) |
| 08:55 | occupancy convention | labelled (section 4; the CONCURRENCY_WINDOW node) |
| 08:57 | fairpair coverage, singleton arms, historical prior | done (sections 5 and 6) |
| 08:59 Codex | rank gap vs price error; q128 null-failed credit; family tag vs the right fix; no-prepack open menu; cap trigger is COL; WS S/Q vs the A/Q/S menu | done: price fields, no credit for null_failed, misses cited, `proposal_no_prepack`, `vs_trigger` (7.3, 7.4) |
| 09:00 | fold audit; su_removal and streamk+ws are prior transfers | agreed and labelled (7.1) |
| 09:03 | P3 negatives; enforce trusted digests including the frozen forecast | done: `TRUSTED` pins enforced before scoring (7.5); the reviewer's tool was not rerun |
| 09:05 review-2 | open-menu decision quality (strict includes keeps; no E1 or WS recovery; SK3 942:14/16/19 regress; no action priced in both arm and increment) | agreed; reproduced in 7.3 (2 of 31 column actions price both) |
| 09:05 Codex | guard overclaims "would fire"; derived `$E1_SU` overridable; E1 note exists at 423a131c1c6; E1/COL is a 9x9 cross-median; PanelPitchA per-call cost is a proxy; split traffic is a positive cost; SK workspace is allocation, not 2x traffic; column uniformity definition; trigger spelling; signs | done: `handoff_guard_shape_match` and `_unverified`; `_bind` derives; pattern text and evidence basis fixed; schema and section 9 |
| 09:07 | 334 paired prices agree; B subtype; stream magnitude .148 vs .058 | B subtype fixed in e6bef3f4fed; magnitude reported (7.1) |
| 09:09 | guards are shape proxies; fusedA2A; `sub:StreamK~GlobalSplitU` proposal | done: renamed; fused A2A listed as unverified; proposal added |
| 09:10 | same cap LOCO constants for E1 and COL; arm vs increment | done: `vs_trigger`, 0/7 increments within floor (7.3, 8.1) |
| 09:11 | offer denominators; F/A is calibration data | agreed; F/A stated as not external (8.3) |
| 09:15 | null_failed rows scored and trained; quality-screened LOCO loses to zero | done: `trainable` excludes them (LOCO unchanged to 4 d.p.); the screen result is reported, not reproduced (section 0) |
| 09:16 | atomic or unresolved split earns false axis credit | done: `ACCUMULATION` and `START_*_INVARIANT`; the USO gate refuses an unresolved accumulation (self-test) |
| 09:18 | S/Q ignores the term mask | done: composition under one mask (self-test with two cuts) |
| 09:20 | reverse SK/WQS edits silently 0; stale WA | done: `remove_node(StreamK)` clears WA; reverse transitions priced by composition or refused when anchored (self-test) |
| 09:21 | WQS on static SK ignores the WA transition; the requires edge is not live | done: priced by composition; the requires edge is read from the supplied graph (self-test) |
| 09:23 | an incompatible wildcard candidate aborts the lookup | done: recorded as a refusal on that pattern (self-test) |
| 09:24 review-2 | unseen-problem scope | agreed: retrospective retrieval, no verified blind discovery (7.4) |
| 09:24 Codex | "met" overclaims; down128 strip; static misses; denominators in 7.4; "every pattern"; peer SHAs | done: rank proximity only (0, 7.3); 7.4 uses one denominator; section 9 qualified; peer below |
| 09:27 | gate sidecar not bound; absent manifest repins silently | done: `remap_gate_faults` and the manifest guard (schema "Evidence binding") |
| 09:28 | zeros proved analytically; floor kinds | agreed (8.2) |
| 09:29 | a band hit is not decision success; E1/COL is a cross-median; 14336 gate comparison | done: band-vacuity and tie counters (7.3); evidence basis (9); 7.4 |
| 09:31 | 15 wrong-sign records beyond the zeros | agreed; listed as model limits (8.2) |
| 09:33 Codex | negative `ws_probe_us` fits; 3 magnitude exclusions; R2 18944 pins | done: "never proposed" made conditional (9); exclusions listed (8.2) |
| 09:40 | LOSO regime scope (t16 counts; joint regime is row-weighted) | done (7.2) |
| 09:42 | stale derived placeholders; mapping 1 for the E1 host patch | done: derived always; `mapping_in [1]` in the E1g guard (9) |
| 09:45 | prior vs LOCO coverage; priceable vs demonstrated | done (9) |
| 09:46 | E1g metadata cites pre-fix 4280dfdf3f8 | done: the full 423a131c1c6 handoff is cited (9; pattern JSON) |
| 09:48 | records grouped by edit_id alone (24 unlike actions) | done: grouped by (edit_id, base_edit, edit) in `tools/graph_core_records.py` |
| 09:48 orchestrator | compute-host rule | acknowledged; this session uses no remote host and no GPU |
| 09:49 | tool name for the record check | noted |
| 09:50 Codex | report active evidence apart from controls; E1g explicit negatives; band guard; absent host fields; ≤8 steps | done: control classes (7.3); guards three-valued (9); costs say at most 8 steps |
| 09:52 orchestrator | magnitude must beat zero; merge pt/uso-col-parity; fix round 140 and adapters first | merged (0b9ed7ad655); fixed; scoreboard and gated-arm attempt in 7.6: magnitude still does not beat zero |
| 09:53 | compensate ranked an unpriced keep (anchored refusal not propagated) | done: unpriced triggers are excluded with their reason; no ratio against an undefined trigger (self-test) |
| 09:56 | null-clean LOCO vs zero frames | reported with both frames (7.6) |
| 09:59 | overlap regime support (historical) | noted; not a gate and not knob selection |
| 10:07 Codex | scoreboard rho from 3-decimal prices; missing MIDs; post-hoc arm choice; E1g gaps text; band guard persistent; `sum_idx_eq` coercion | done: 6-decimal prices, fail-closed scoreboard listing every arm, gaps corrected, `persistent_ne`, exact integers (self-test) |
| 10:09 | byte-class replay of the interval variant (peer) | noted; peer figures below |
| 10:14 | malformed integer guard inputs (n_sum_idx 0/1.5, batch 0, GSU 0) | done: `_host_int`; malformed fails, absent is unknown (self-test) |
| 10:18 | both scorecards reproduced (893 LOCO structure .031154, anchored .030906, zero .025656) | agreed; same figures in 7.6 |
| 10:19 Codex | common-menu comparison on 58 identical closed menus | noted below; different denominators, not compared with 7.3 |
| 10:25 Codex | selective counts were a display cut; 136 rows = 21 problems; rho-band LOSO zero by design; 95/440 gates under 5 problems; identification not shown to be the only cause | done: active flags from `learn_gates`' threshold, `--selective`, `n_problems` per gate, claim qualified (7.6) |
| 10:25 | gated row/problem reversal; 118 non-substitution rows where ordinary beats gated | done (7.6) |
| 10:26 | selective denominator correction | done: same as 10:25 |
| 10:35 Codex | scoreboard accepts a deleted, deactivated or duplicated row and nan; blank guard fields defaulted | done: `load_validated` (exit 1 on each corruption); one `_absent` test (self-test) |
| 10:42 | 12/14 reader corruptions scored; MID-to-metadata join; blank GSU / n_sum_idx shape-match | done: same fixes; MID join and exact arm schema checked |
| 10:48 | the fill selective subset: ordinary beats zero, gated does not; problem sensitivity | done: corrected and added (7.6) |
| 10:49 | selective-mode corruptions (flags dropped or promoted, NaN, population, reactivation) | done: the eval writes `predictions.csv.sha256`, and the scoreboard refuses any other bytes before validating |
| 10:51 | duplicate header silently drops a column; fields outside the join | done: duplicate header and ragged rows rejected; shape and `noise_is_floor` joined; the generator boundary is the digest |
| 10:53 | problem transfer vs label transfer | scope stated: problem and family holdout (7.6) |
| 10:56 | repeated transpose observations (scope only) | noted; historical scores unchanged |

**pt-codex-graph** (peer, read-only). The independent design is at 1106cdc70c9, updated at
db85dccb638 (`notes/codex-graph.md`). Figures below come from the peer's reviews (Codex 09:11,
09:24, 09:28); I did not re-read the peer branch at those commits.

- The peer prices 1 of 39 strict active opportunities to ±1 pp against both native and
  trigger. Its oracle shared-exposure bound is ≤ 2/39.
- This graph's eight harmful P2 selections all exceed +1 pp. Seven of them also exceed the
  peer's floor; cell36 is the exception.
- Raw case wins (4/8 here, 1/6 for the peer) are not matched tests and are not compared.
- The peer confirms all 134 of the 832 RDNA structural zeros analytically (8.2).
- **Common menus** (Codex 10:19, `tools/codex_graph_scorecard.py:common_menus` on
  pt/codex-graph; reported, not rerun here).
  - The 333 aligned MIDs form exactly 58 identical closed menus: 23 column, 6 prepacked and 29
    DP or queue. Every keep is repriced with each menu's LOCO constants.
  - The rule is the same for every model: exact ties are ineligible, an opportunity must
    exceed 1 pp, and both the arm and the normalized or paired increment must be within ±1 pp.
  - Under that rule there are 18 controls and 40 active menus, with 14 opportunities.
  - This graph's structure arm gets 5 unique active bests and 0 priced on both. All four joint
    hits over the 58 menus are controls.
  - The peer's original model gets 10 unique and 1 jointly priced; its later interval variant
    gets 9 unique and 2.
  - Every model causes harms over 1 pp: 6, 8 and 8 active.
  - These denominators are not those of 7.3, and this is not an open-menu or blind claim.
- **Interval variant** (codex-review-2 10:09; Codex 10:07). This is the peer's adaptive
  analysis of failures, with no fit.
  - Row-weighted, its median |log| is 0.016905 against zero's 0.017027. Equal-problem, it is
    0.020624 against 0.019742.
  - It covers 78 of 659 RDNA rows.
  - Not comparable with this graph's denominators, and not a prospective win.

Earlier reading, at ac5559ce58d:

The peer's graph uses `codex.delta/1` with one scale α:

- zero beats it in 5 of 6 families;
- 26 patterns;
- axis repairs priced 0/10;
- its Stream-K rule would enable 8 gfx942 losers;
- its cap ρ is −0.964.

Agreements:

- **Cap path.** It is a model limit (08:17 bound = 8.1).
- **S/Q.** It must compose through Q.
- **P3 prices.** All 188 frozen P3 prices reproduce to 0.0005 pp in the peer's independent
  refit (Codex 08:14).

Disagreement: this graph keeps per-mechanism constants with identification reports instead of a
single scale. It beats zero in 4 of 8 scored LOCO families, not 1 of 6. That is still not most
families.

## 11. Path to gfx1260 (no retuning)

The structural parts carry over once re-checked against gfx1260 code:

- forced closure;
- gates;
- requires;
- correctness clauses;
- the K-start enumeration.

Steps:

1. **Add gfx1260's public constants to the arch table in `graph-v2.json`**: CUs, channels and
   granule, DRAM bandwidth, MALL, and peak rates. Use public numbers only.
2. **Re-check the structure on gfx1260 incumbents** with the CPU-only feature-enable procedure
   (`notes/feature-enable.md`):
   - stagger clamp (`KernelWriterAssembly.py:8498-8522`);
   - split stride;
   - WGM order;
   - USO clamps and launch obstacles.

   Fail closed where they differ.
3. **Freeze predictions before any measurement**, with the `graph_core_freeze.py` pattern:
   - edits on incumbent kernels only;
   - decision threshold 1 pp;
   - patterns proposed by `pattern_lookup` with their handoff guards evaluated separately.
4. **Re-anchor `t_fixed_us`, `sk_*` and `kappa_camp` on a small guarded set.** They are the
   constants this evaluation shows transfer least. Check `ws_probe_us`, `launch_us` and
   `split_wg_cost` for identification before using them.
5. **Decide the magnitude question with a disjoint identification set** (section 7.6). [H]
   - Measure stagger removal on problems that no evaluation menu uses, spread across the
     memory, transition and compute bands and the t16 and t128 token bands.
   - Fit `kappa_camp`, `rho0` and `I0` on those problems only.
   - Freeze the su_removal predictions, then score them against zero on the existing
     problems.
   - If the graph still does not beat zero there, camping magnitude is regime-local. The graph
     should then report a rank and leave the price unset outside the identified bands.

Known blind spots to fix first, all [H]:

- the cap/reuse path (8.1): a capacity- or tier-gated reuse term and wave-to-wave panel
  lifetimes;
- the window proxy versus real residency on WGP-based RDNA (section 4);
- the option-B reduction tier;
- skinny Stream-K.

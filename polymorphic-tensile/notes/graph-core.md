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
- **Success criterion met in three families, not in two.** [M] On closed same-run menus:
  - column_mode: the measured best is ranked first in 40/56 and within the band in 56/56.
  - layout_remap: within the band 12/12, strict or near 7/12.
  - streamk+ws: strict or near 36/41.
  - Not met: option_b (0/4) and col_stagger_cap (1/7).
- **Held-out proposals exist.** [M] On unseen problems the graph proposed, on its own:
  - `graph-core-uso1-panelpitch` on 9/12 layout menus;
  - `graph-core-streamk-enable` on 10 Stream-K menus, 7 of them right and 3 wrong on skinny
    gfx942 cells.
- **P3 transfer.** [M] P3 is a problem-purged historical transfer with prior aggregate
  disclosure, not blind.
  - The frozen anchored predictions rank P3 at Spearman 0.641 (n=69).
  - Their median |log| of 0.101 is about the same as zero's 0.106.
  - At the P3 guard floor, matched grid, 31.3% are within one floor against zero's 28.4%.
  - S/Q magnitude is much worse than zero: |log| 0.087 vs 0.018.
- **The cap path stays a model error.** [M] The cap/occupancy path (`kappa_reuse` and the
  resident window) cannot price the column-stagger cap:
  - Three fp8 E1/COL cells are structurally zero.
  - No single nonnegative `kappa_reuse` fits the 10555 pins (section 7).
  - It is reported as a model limit, not absorbed by refitting (orchestrator 07:53).

## 1. Files

| File | What |
|---|---|
| `graph/schema-v2.md` | node and edge kinds, edge fields, edit grammar, pattern and record schemas, changelog |
| `graph/graph-v2.json` | v2 overlay on the v1 parameter graph (456 nodes, referenced by sha256): 80 nodes, 208 edges |
| `tools/graph_core.py` | build, edit algebra, delta model, compensation search, pattern lookup, `check` |
| `tools/graph_core_ingest.py` | 1026 measured rows -> `graph/measurements.csv`; source manifest |
| `tools/graph_core_eval.py` | calibration, LOCO/LOSO folds, success menus, open-menu proposals, identification |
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
```

## 2. Schema (summary; the full text is `graph/schema-v2.md`)

[F] **Nodes.** Every node has `id`, `kind` and `label`. The kinds are:

- `runtime_arg` (StaggerU, StaggerUMapping, ...);
- `derived_runtime` (SU_eff, CONCURRENCY_WINDOW);
- `feature`: the nodes an edit adds or removes, plus `StreamKDynamicQueue`;
- `contract` (PREPACKED_WEIGHTS, WORKSPACE);
- `correctness` (ROW_UNIFORM, COL_UNIFORM, RUN_TO_RUN);
- `gate_clause`;
- `mechanism`, which includes TIME;
- `regime`;
- `external`, for endpoints of folded policy and dispatch edges.

[F] **Edges.** Every edge has `id`, `source`, `target` and `type`. The build rejects duplicate
ids (`tools/graph_core.py:863`). The types:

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
  them changes the algebra.
- Perf edges act at term level. Removing `perf:<M>->TIME` zeroes term M in `predict`
  (`time_terms`, `tools/graph_core.py:1871`).
- The formula inside a term is a compiled projection of the upstream edges. Cutting, say,
  `perf:StaggerU->K_START_SPREAD` does not change a price.
- Self-test: the full graph equals the compiled price; with no perf edges the price is 0; with
  the camping edge cut, CHANNEL_CAMPING is reported as cut.

## 3. Edit algebra

[F] **Edits and layers.** An edit is a `;`-list of `add_node`, `remove_node`, `rewire_edge` and
`set` (grammar in `graph/schema-v2.md`). `apply_edit` (`tools/graph_core.py:1143`) keeps two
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

Self-tests: `tools/graph_core.py:2540`.

[F] **Compensation search** (`compensate`, `tools/graph_core.py:2093`).

1. `trigger_effect` (`:1983`) reads off the effective layers which duties the trigger removes:
   - StaggerU: SU_eff to 0;
   - GlobalSplitU: GSU to 1;
   - StaggerUMapping: the driver rewired.

   It also lists which features the trigger adds.
2. `candidate_compensations` (`:2030`) keeps a substitution edge only if:
   - its destination is one of those nodes;
   - its computable regime holds;
   - no clamp overwrites a field it requests (a split under Stream-K is not eligible);
   - it is not the trigger itself.

   This happens **before** pricing (Codex 08:14).
3. The trigger alone ("keep") is ranked with the candidates. A refused keep is excluded, and an
   empty set is reported as `infeasible`.

   Example: USO1 on a handwritten kernel is infeasible. An explicit SU 0 does not satisfy a USO
   requirement.

Stream-K now has a queue template and a stealing template (`sub:StreamKDynamicQueue~StaticGrid`,
`sub:WorkQueueStealing~StaticGrid`).

[F] **Pattern lookup** (`pattern_lookup`, `:2323`) re-prices every graph-native pattern on a new
cell with the graph's own prediction. Stored measurements are never ranked. It reports, separately
(codex-review-2 08:25):

- the structural proposal;
- whether a handoff guard qualifies the cell (`handoff_guard_qualified`);
- same-problem measured support.

Proposals with the same final launch word are one action (`final_action`, `:2288`). This holds
for host patches too: on 10555 M8192/K8192 and M28672/K8192 the band cap and E1g write the same
word (StaggerU 2), so the lookup reports one action.

## 4. The delta model

[F] **Mechanism model.**

- **CHANNEL_CAMPING.** `dlnT = ln(smax(r(1 + kappa_camp·sigma(I)·h(D_g)), 1)/smax(r, 1))`, with
  - `r = rho/rho0`;
  - `sigma(I) = I0/(I0 + I)`;
  - `h(D) = (C/D − 1)/(C − 1)`;
  - D_g the channel diversity of the resident window's K starts
  (`log_cost`, `tools/graph_core.py:1692`; `_mechanism_state`, `:1576`).
- **SHARED_OPERAND_REUSE.** `kappa_reuse × reuse_excess` over A groups (x, z) and B groups
  (y, z) of the resident (tile, split) pairs.
- **WG_SPAN_PENALTY** (`kappa_local`).
- **Split terms:** REDUCTION_TRAFFIC, EXTRA_LAUNCH, SPLIT_OVERHEAD.
- **POW2_K_ALIAS:** empirical.
- **PACKING_COST:** zero under PREPACKED_WEIGHTS.

[F] **Stream-K and work stealing** (`streamk_structure`, `:1751`; `streamk_from_structure`,
`:1831`):

- The critical path is in mainloop iterations, plus a partial-tile fixup when a workgroup
  boundary falls inside a tile.
- It is floored by tier bandwidth.
- On top come `sk_fixed_us` per launch, `sk_tile_us` per segment and `ws_probe_us` per stealing
  worker.
- S/Q composes from the incumbent: predicted `S/Q = (1 + S/A)/(1 + Q/A) − 1`, never an observed
  Q time (Codex 08:05).

[F] **Resident window** (`resident_pairs`, `:1519`):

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
- P2 rows also get semantic checks (`p2_semantic_faults`, `:793`):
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

- Anchored arm; 855 rows; soft-L1 on `(pred − meas)/sqrt(noise² + 0.01²)` in log time
  (`tools/graph_core_eval.py:251`).
- Two starts; bounds are listed in `graph/constants-v2.json`.
- **Identification.** For each constant, the rows and problems whose prediction moves under a
  1e-3 step (`identification`, `tools/graph_core_eval.py:653`). It is weak below three problems
  or with a single source.

| constant | anchored | structure-only | at bound | exposed rows/problems/sources | prior kind |
|---|---:|---:|---|---|---|
| `kappa_camp` | 0.325 | 0.325 | | 553/108/23 | historical: its scale is the su0 cost of this same campaign (codex-review-2 08:57) |
| `rho0` | 1.41 | 1.41 | | 566/138/23 | hardware (public peaks) |
| `I0` | 8192 | 8192 | **yes (upper)** | 389/64/21 | historical |
| `kappa_reuse` | 0.0148 | 0.0148 | | 559/152/22 | untrained prior 0 |
| `kappa_local` | 0 | 0 | **yes (lower)** | 8/4/2 | 0 |
| `launch_us` | 0 | 0 | **yes (lower)** | 12/2/2, **weak** | typical launch gap |
| `split_wg_cost` | 0.0326 | 0.0367 | | 12/2/2, **weak** | 0 |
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
against +10.8% measured, overshooting in 61 of 70 rows.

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

| family (LOCO fold) | menus | strict | near | miss | best ranked 1st | best within band of top | success criterion |
|---|---:|---:|---:|---:|---:|---:|---|
| column_mode | 56 | 23 | 14 | 19 | 40 | 56 | **met**: at or near the top in every menu |
| layout_remap | 12 | 3 | 4 | 5 | 7 | 12 | **met** within the band; strip vs panel ties at the pick (6) |
| streamk+ws | 41 | 15 | 21 | 5 | 31 | 37 (structure 36) | **met** except 5 skinny gfx942 misses |
| col_stagger_cap | 7 | 1 | 0 | 6 | 1 | 4 | **not met**: the cap is never predicted (section 8.1) |
| option_b | 4 | 0 | 0 | 4 | 0 | 0 | **not met**: trigger under-priced and reduction over-priced |

### 7.4 Held-out proposals (orchestrator 07:53: "show at least one held-out proposal")

[M] **Layout (fold LOCO:layout_remap).** Trigger `add_node(USO,mode=1)`, requirement both. On
all three problems of all three remap rounds (9/12 menus), `pattern_lookup` with the fold's
constants proposed `graph-core-uso1-panelpitch` = `add_node(PanelPitchA)`.

| problem | predicted recovery | measured pick vs keep (three rounds) | outcomes |
|---|---:|---|---|
| 14336×128×4096 | 17.2 pp | −31.9%, −30.9%, −32.2% | strict, near, and a miss (strip measured best) |
| 4096×128×4096 | 17.3 pp | −34.2%, −32.4%, −33.7% | strict, near, near |
| 4096×128×14336 | 10.5 pp | −24.7%, −24.1%, −24.8% | strict, near, and a miss (strip) |

The graph proposes the right family, under-predicts the magnitude by about half, and cannot
separate strip from panel.

[M] **Stream-K (fold LOCO:streamk+ws).** `graph-core-streamk-enable` was proposed on 10 menus.

- 7 are strict wins, e.g. gfx942 2×512×25600: predicted −90.6 pp, measured −85.9%; gfx950
  128×128×1024: −63%.
- 3 are wrong-direction enables on skinny gfx942 cells:
  - 8×3840×2048: predicted −49 pp, measured +30.1%;
  - 2×8448×1024: predicted −47.5 pp, measured +4.6%;
  - 12×11776×4096: predicted −49.3 pp, measured +32.5%.

[M] **Column mode.** The col rewire (`graph-core-uso1-col-rewire`) is proposable in 31/56 held-out
menus, but never the top open-menu proposal there. PanelPitchA wins the open menu in 35, which is
a valid but heavier option (it needs PREPACKED_WEIGHTS).

[M] **Option B.** The split pattern is never proposable: b4 is priced at +41% where +12% was
measured (llama-down).

### 7.5 P3: a problem-purged historical transfer (`graph/eval/p3_heldout.json`)

[F] **Status.**

- Predictions were frozen at 880050e8a71 before the measured rows were read, and are
  unchanged.
- The 07:53 steering disclosed aggregate P3 outcomes before scoring, so this is **not a blind
  test** (codex-review-2 08:01).
- Validation fails closed on:
  - the plan digest;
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
above composes S/Q exactly. Future composition uses the predicted Q
(`tools/graph_core.py:1884`).

## 8. Failures and model limits

### 8.1 The cap/occupancy path is a model error (orchestrator 07:53; Codex 08:17)

[M] **Ablation** (`graph/eval/cap_ablation.json`). Total soft-L1 loss and the per-family loss in
the anchored in-sample fit, with `kappa_reuse` pinned:

| kappa_reuse | total loss | col_stagger_cap | column_mode | layout_remap | option_b | su_removal |
|---|---:|---:|---:|---:|---:|---:|
| 0.0 (pinned) | 5613.2 | 15.9 | 964.8 | 120.4 | 115.3 | 3940.5 |
| 0.05 (pinned) | 5757.5 | 14.6 | 914.7 | 178.8 | 111.3 | 4081.8 |
| 0.1 (pinned) | 6365.8 | 15.3 | 901.3 | 224.3 | 109.6 | 4659.0 |
| 0.3 (pinned) | 8126.1 | 15.8 | 1252.0 | 134.6 | 91.8 | 6175.5 |
| 0.6 (pinned) | 7878.7 | 15.9 | 1439.3 | 116.5 | 96.7 | 5754.0 |
| window, free (0.0148) | 5554.7 | 15.4 | 948.6 | 121.2 | 113.7 | 3899.5 |
| rectangle concurrency, free (0.0294) | 5522.0 | 32.4 | 947.5 | 136.9 | 105.2 | 3843.7 |

- The families want different values of `kappa_reuse`:
  - column_mode prefers about 0.1 (loss 901 vs 965 at 0);
  - su_removal prefers 0 (3941 vs 4659 at 0.1);
  - option_b prefers 0.3;
  - the cap family is flat at 15–16 for every value, which is the structural insensitivity
    shown below.
- No single value serves all of them. The free fit (0.0148) is a compromise dominated by
  su_removal's 602 rows.
- The rectangle concurrency model fits slightly better in total (5522 vs 5555), but it doubles
  the cap family's loss (32.4 vs 15.4).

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

## 9. Recovery patterns and the handoff inventory

[F] **What a pattern is.** Patterns are in `graph/patterns/graph-core-*.json`
(`polymorphic-tensile/graph-v2-pattern/1`). Each carries:

- a trigger edit, and compensation edit(s) with node and edge ids;
- applicability predicates, plus a handoff guard where a patch exists;
- costs and limits;
- same-run measured evidence. That evidence uses a paired measurement when the row carries one
  (E1/COL); otherwise it is a labelled derived ratio, not a paired price (codex-review-2 08:25).

Patterns from other sessions stay in place as catalogue entries in their own schemas:
`col-band-cap.json`, `feature-enable-p3-*.json`. Their P3 fields are fractions, not pp
(codex-review-2 08:21).

| pattern | trigger -> compensation | same-run evidence vs trigger [M] | handoff status and gaps |
|---|---|---|---|
| uso1-col-rewire | USO1 -> USO2 (replaces) | n=30 med −16.6% (22 faster, 3 slower); R2 n=23 −6.1%; ucp n=10 +1.0% | USO=2 is in PT at 2f5fb23f55e; no patch series, no note |
| uso1-panelpitch | USO1 -> + PanelPitchA (needs PREPACKED_WEIGHTS) | about −28% in all three rounds, 4/4 faster each | private prototype; no handoff |
| uso1-strip | USO1 -> + StripA (needs PREPACKED_WEIGHTS) | −32.1% (4/4) | private prototype; no handoff |
| uso1-split | USO1 -> + SummationSplit(g) (needs WORKSPACE) | b4 −24.5% (4/4); b8 +31%; b16 +48%; b4c −23.6% | measured only; no note, no parity statement |
| **col-band-cap** (adapter) | USO2 -> set(StaggerU=b), b by the graph; handoff word b=2 | **no paired F/C** (the F/A and C/A panels are separate) | c2208e89851, 63e38335903 on pt/handoff-col-band-cap (6a55be3ebd7); qualified pins only: M14336/K4096, M8192/K8192, M28672/K8192 at N512 |
| **uso2-keep-start-count** (E1g adapter) | USO2 -> set(StaggerU=$E1_SU) | n=7 paired E1/COL, med −1.10% (6 faster, 1 slower) | 29e8fa4d23b, f827c2749b4 on pt/handoff-uso2-start-count (4280dfdf3f8); single problems only (shared_node_rule, de541ef3806); note only on pt/uso-col-parity |
| streamk-enable | + StreamK | P2 sk3 n=37, med +1.73% (9 faster, 15 slower) | edit record only (S1/S4) |
| streamk-ws | + WorkQueueStealing on the queue arm | n=4, +0.87% (0 faster) | complete negative (handoff/feature-enable-p3-work-stealing.md) |
| kernel-substitution | baseline only (inadmissible, unpriced) | V2 picks: −22% and −18% on picks 2 and 3 | NO KERNEL SUBSTITUTION directive |
| uso-preference-reset | correctness (never priced) | — | 6cc68261afc; no branch, no note |

[F] **The E1 rule.** `e1_start_count` (`tools/graph_core.py:2204`) sets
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

The graph can propose every performance pattern on an unseen cell through `pattern_lookup`.
Section 7.4 shows actual held-out proposals for panelpitch and streamk-enable. The cap adapters
are proposable, but the graph does not price them above the 1 pp threshold (section 8.1).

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

**pt-codex-graph** (peer, read-only at ac5559ce58d earlier today; not re-read at 7161a530afa).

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

Known blind spots to fix first, all [H]:

- the cap/reuse path (8.1): a capacity- or tier-gated reuse term and wave-to-wave panel
  lifetimes;
- the window proxy versus real residency on WGP-based RDNA (section 4);
- the option-B reduction tier;
- skinny Stream-K.

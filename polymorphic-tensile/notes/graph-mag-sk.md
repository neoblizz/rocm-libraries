# graph-mag-sk: re-anchoring the gfx942 Stream-K constants on a disjoint identification set

Session pt/graph-mag, 2026-12-16, deliverable 3 (and the "skinny Stream-K" blind spot of
deliverable 4). Parent notes: `notes/graph-mag.md`. Tool: `tools/graph_mag_sk.py`.

Labels: **[F]** fact (read from code or derived exactly), **[M]** measured, **[H]** hypothesis.
Paths are relative to `polymorphic-tensile/`.

## 1. Predeclared protocol (committed before any timing of the set)

Everything in this section is fixed by the commit that adds it. Before it, only
configuration-only probes ran (`--no-time`: identity, launch summary, validation; ~~no time was
recorded~~ no ABBA timing ran; the probe's single-iteration bench calls do print times into
their logs, see the correction in 1.3). After it, nothing here changes. Any later analysis not described here is labelled
post hoc.

### 1.1 Why: the three constants are confounded on phase 1's rows

[F] The Stream-K price (`tools/graph_core.py:1902-1924`, `streamk_from_structure`), anchored on the
measured incumbent time T_base, when not floor-bound and not degraded, is

    delta * T_base = sk_fixed_us + segs * sk_tile_us + (T_base - t_fixed_us) * (ratio - 1)

Here ratio = (sk_path + fix) / dp_path, and for the same whole-tile decomposition ratio = 1 and
the last term is 0. So sk_fixed_us and sk_tile_us separate only when segs varies at comparable
T_base. t_fixed_us enters only through cells with ratio != 1.

**Correction (codex-review-3 R43-R45; written after the timing and the ID fit, before any held-out freeze or score; the decisions of section 1 are unchanged).** The equation above, and "t_fixed cancels" for W in 1.2, hold only while
no floor is active. `graph_core.streamk_structure` sets whole = False on the S2w cells (no
interior cut, so fix = 0), so on those cells the tier floor can bind:

- When traffic / bandwidth exceeds work x ratio, t_sk = floor and t_fixed re-enters.
- When T_base - t_fixed < 0.05 x T_base, the work floor applies.

At the frozen illustrative anchors of 0.5x T_est the tier floor does bind. For example, cell
102 under phase 1 prices +30.42% at 18.89 us, not the overhead-only +2.46% (R45). At the
measured anchors no floor is active in any of the 23 primary cells, under either the fitted
or the phase-1 constants (`graph/graph-mag-sk-constants.json`,
`active_floors_at_measured_anchors` and per-row `floors_*`). The primary Jacobian has rank 3.

[M] CPU, `python3 tools/graph_mag_sk.py diagnose`, anchored Jacobian of phase 1's trainable
Stream-K rows (`graph/measurements.csv`) at the phase-1 calibration:

| rows | problems | segs distribution | cond(JᵀJ) | corr(sk_fixed, sk_tile) |
|---|---:|---|---:|---:|
| gfx942: 36 | 24 | {1: 22, 2: 8, 3: 1, 5: 1, 6: 4} | 74.5 | -0.918 |
| gfx950: 25 | 10 | {1: 24, 6: 1} | 1.6e16 | -1.000 |
| both: 61 | 34 | {1: 46, 2: 8, 3: 1, 5: 1, 6: 5} | 166 | -0.988 |

On gfx950, 24 of 25 rows have segs = 1, so the data see only the sum sk_fixed + sk_tile. That
sum, and not either constant alone, is what phase 1 learned: sk_fixed_us = -0.381, sk_tile_us =
0.423, sum 0.042 us (`graph/constants-v2.json`). t_fixed_us = 8.17 sits near its upper bound
of 9.

### 1.2 The identification set (`data/graph_mag_sk_idset_gfx942.csv`, 30 cells)

**Kernels [F].** Five shipped gfx942 incumbents, each with its Stream-K edit (StreamK=3, same
tuned parameters), taken from the scoped feature-enable phase-3 build. The build is reused
read-only; its solutions are the 14 phase-3 incumbents and their edits, so no other incumbent
can be timed without a rebuild.

| id | phase-3 source cell | types | layout | macro tile | GSU (logic) |
|---|---:|---|---|---|---|
| K8 | 8 | bf16 | NT | MT160x256x32 | auto (resolves to 1 here) |
| K26 | 26 | fp8 (fnuz) | NT | MT192x384x64 | auto (resolves to 1 here) |
| K19 | 19 | f32 | TN | MT16x96x128 | 1 |
| K11 | 11 | fp8 (fnuz) | NT | MT16x64x256 | 1 |
| K14 | 14 | f32 | NN | MT16x32x128 | 1 |

**Strata [F]** (host strata from `feature_enable.predict_entry` through
`graph_core.streamk_structure`; `design` refuses any cell whose structure is not the declared
one):

- **W**, 10 cells, the whole-tile ladder. T = n x 304 tiles with n = 1, 2, 4, 8, 16 per kernel
  (K8, K26). The grid is 304 and segs = n. The path ratio is 1, so delta x T_base =
  sk_fixed + n x sk_tile and t_fixed cancels (while no floor is active; correction in 1.1). K is chosen with I >= 8 so that T_base(est) is
  about 30 us at small n; at n = 16 the C write sets the floor (est 110-200 us).
- **P**, 10 cells, partial-tile streaming (S2, host grid < tiles). The path ratio runs from 0.77
  to 1.81, on both sides of 1. segs is 3 to 4. T_base(est) runs from 16 to 613 us. These are the
  only cells that identify t_fixed.
- **C**, 3 cells, inert controls (S0b: grid == tiles, K too short to split). They are
  sk_fixed + sk_tile probes at the smallest T_base (est 7-24 us).
- **S**, 7 cells, the skinny k-split (S1: tiles < 304, grid = f x tiles, f = 2, 4, 8, 16 on K19
  and f = 2, 4, 16 on K11). They have their own frozen prediction and are **not in the primary
  fit** (1.6). This is the skinny Stream-K blind spot: on the evaluation rows, k-split by 2
  measured about +30% (cells 14 and 19) where the graph prices a large speedup.

**Disjointness [F].** `design` fails closed. It checks every cell against these sources:

- `graph_mag_design.used_problems()` at its pinned base: 185 csv files, both axis orders.
- The weight pairs (M, K) and (N, K).
- The gfx1201 ID set (`data/graph_mag_idset_gfx1201.csv`, 108 rows).
- Every tracked csv of the current tree with an M/N/K triple or a problem key (16,208 rows in
  192 files).

Together these are 1936 problems and 571 weight pairs. No cell shares a problem or a weight
pair with any of them.

**Correction (codex-review-3 R43-R45; written after the timing and the ID fit, before any held-out freeze or score; the decisions of section 1 are unchanged).**

- **Which tree the count describes.** The 192-file count is of the tracked tree at
  6a80d3a64f0, the HEAD when `design` ran, not of the freeze parent.
- **Skips are now counted.** The supplemental working-tree scan skipped unreadable files and
  unparseable rows silently. `graph_mag_sk.py disjoint-recheck --rev e62129940a2` re-runs it
  on git blobs at the freeze commit and counts every skip:
  - It finds 73 csv files with dimensions, 16,332 rows, 1,936 problems and 571 weight pairs.
  - It skips 9 rows, all aggregate rows with placeholder dimensions: 5 blank rows in
    `data/graph_edit_uso_gfx1201.csv` and 4 `*` rows in `data/su0_decisions_gfx1201.csv`.
    These are the files that `graph_mag_design.AGGREGATE_ROWS` exempts.
  - It finds no collision (`graph/eval/graph-mag-sk-disjoint-recheck.json`).
- **Weight pairs shared inside the set (R45).** Cells 103:104, 108:109, 109:110 and 112:116
  share a weight pair, and each kernel serves several cells. LOPO is therefore leave-one-problem
  out, not weight- or kernel-disjoint.

**Sizes [F].** The sizes were chosen on the CPU before any timing, by a fixed enumeration. The
rule was the first disjoint candidates that give the declared stratum, with a target
T_base(est) and a path-ratio side.

**Caveats (declared).**
1. The kernels are the shipped incumbents of the phase-3 source problems, run at new sizes. At
   these sizes they are not necessarily the library's top-1. The graph prices
   add_node(StreamK) on a given incumbent configuration, so this is a configuration claim, not
   a selection claim.
2. The five kernels are the same incumbents as in the gfx942 evaluation rows of cells 8, 11,
   14, 19 and 26. The problems and weights are disjoint; the kernels are not.
3. ws_probe_us is not re-anchored. Only the StreamK=3 arm is timed, and ws_probe_us stays at
   phase 1's value.

### 1.3 Measurement

- **Host.** An MI300X node (gfx942, 304 CUs), one GPU pinned with HIP_VISIBLE_DEVICES. Before
  each launch the wrapper checks three times that the GPU reports 0% use, and it takes the
  node's per-GPU lock file. The wrapper is untracked because it carries host paths.
- **Build provenance.** First 16 hex digits of each sha256, checked by the wrapper at every
  launch:

  | artifact | sha256 prefix |
  |---|---|
  | hipblaslt-bench | f35e9102abdd5f4c |
  | libhipblaslt | 2577e057961c6c44 |
  | tensilelite host library | f12b705082f2704a |
  | device-library tree | 3115933601e95115 |
  | runner `bench/remote/fe2_run.py` | 5a504a459005a4d8 (the tracked file) |

- **Probe** (configuration only, before the freeze): `fe2_run.py --no-time --max-validate 3e10`.
  It binds identity by exact kernel name and reads the Stream-K launch summary
  (TENSILE_DB=0x200000: final grid, tiles, sk_ran, dpOnly). It runs `--verify_strict`
  validation of both arms when M x N x K <= 3e10. Larger cells (~~12~~ **9** of 30: 105,
  108-110, 114-115, 118-120; R44) are recorded as skipped(size), and 21 cells are validated
  per arm. Each skipped cell shares its kernel and stratum with a validated cell, but that is
  not validation of the skipped shape.

  **Correction (codex-review-3 R43-R45; written after the timing and the ID fit, before any held-out freeze or score; the decisions of section 1 are unchanged).**
  - **What the probe logs hold.** `--no-time` does not stop the bench from timing. The probe's
    discovery, launch-summary and validation calls run hipblaslt-bench with `-i 1 -j 0`: one
    cold iteration, no warm-up. `fe2_run.py` writes their full stdout to `probe1/logs/cell*.log`
    before it checks `--no-time` (`bench/remote/fe2_run.py:844-846, 911-913, 947-960`). That
    stdout includes the bench's printed us and Gflops columns. R44 counts 152 positive us fields
    (50 discovery, 60 summary, 42 validation); these are printed rows, not 152 independent
    timings.
  - **Nothing reads those times.** `graph_mag_sk.py probe` reads only `meta.csv` (identity,
    launch summary, validation), and no step used a printed probe time.
  - **One time seen.** While checking the pipeline I saw one such time, for smoke cell 901
    (3040x4096x512, cell 8's kernel). That cell is not in the set.
  - **What ABBA means here.** The timing phase is the dedicated six-block interleave of the run
    `time1`. Each call is its own process, sized to about 60 ms with warm-up. Only accepted,
    log-bound calls enter the reduction of 1.4.
- **Timing** (after this commit): `fe2_run.py --repeats 6 --max-validate 0`. The validation of
  record is the probe's, on the same digests and solution UIDs.
  - ABBA blocks: even blocks run inc, sk3, sk3, inc and odd blocks run sk3, inc, inc, sk3.
    That is 24 calls per cell.
  - Every call is its own hipblaslt-bench process, sized to 60 ms, with
    `--rotating 512 --workspace 134217728`.
- **Storage.** Raw output stays untracked on the workstation. The reduced table
  `data/graph_mag_sk_cells_gfx942.csv` is tracked and carries the provenance.

### 1.4 Reduction, null and floor, retention

- **delta** = mean(12 sk3 calls) / mean(12 inc calls) - 1. This is
  `feature_enable_p2._contrast` (`tools/feature_enable_p2.py:981`), re-implemented in
  `graph_mag_sk.contrast`.
- **T_base** (anchored arm) = the median of the 12 incumbent calls.
- **A/A null** = max over blocks of |inc second / inc first - 1|.
- **floor** = max(1%, A/A null). This is the measured-floor rule of feature-enable phases 2 and
  3. The fit's residual scale is sqrt(floor² + 0.01²).
- **Retention.** All of the following must hold:
  - The probe is complete: identity, sk_ran = 1, StaticGrid, not changed, not dpOnly, and the
    launched grid and tiles equal the structural prediction.
  - Both arms pass validation or are skipped(size).
  - Timing is complete: 24 of 24 accepted calls, every timing row bound to its log line.
  - The UIDs and indices equal the probe's.
  - The A/A null is at most 5%.
- A dropped cell is listed with its reason and never repaired or re-run. Re-running a cell
  would be a new run with a new directory, and it would be reported.

### 1.5 Frozen predictions (`graph/edits/graph-mag-sk-frozen.json`)

- **What is priced.** For every probe-complete cell, the record holds the structure (tiles,
  iters, grid, whole, segs, dp_path, sk_path, fix, traffic, tier, t_est, degraded, stratum)
  and the price of add_node(StreamK) under two sets of constants:
  - (a) phase 1's calibration (`graph/constants-v2.json`);
  - (b) the priors.
- **Two arms.**
  - The structure arm is frozen in full.
  - The anchored arm is frozen as its closed form,
    `graph_core.streamk_from_structure(structure, constants, False, base_us)`. Its only
    measured input is the cell's incumbent time. Illustrative values at 0.5x, 1x and 2x the
    structural T_base are recorded too.
- **Pinned by sha256:** `tools/graph_core.py`, `tools/feature_enable.py`,
  `graph/constants-v2.json`, the set, and `tools/graph_mag_sk.py`.

### 1.6 Fit, identification, LOPO

- **Primary fit.** The fit covers t_fixed_us, sk_fixed_us and sk_tile_us only, on the retained
  W + P + C cells. Every other constant stays at phase 1's calibration.
  - **Objective.** The same as phase 1's (`tools/graph_core_eval.py:259-296`): soft-L1 least
    squares of (pred_log - meas_log) / sqrt(floor² + 0.01²), on the anchored arm, from two
    starts (the priors and ALT_START), with max_nfev 200.
  - **Bounds.** These are `graph_core_eval.BOUNDS`: t_fixed (0, 9), sk_fixed (-2, 10) and
    sk_tile (-1, 5). sk_fixed_us is **not** bounded at 0.
- **Identification.** At the optimum, from the Fisher matrix JᵀJ of the scaled residuals:
  - the nominal SE and the correlations, with the max |corr|;
  - the condition number;
  - the rows, problems and strata on which each constant moves the price.

  These are local curvature at one point of a bounded robust fit, not sampling uncertainty.
- **LOPO.** Leave out one problem at a time (every cell is its own problem), refit, and predict
  it. Score by median |log((100+p)/(100+m))| against zero.
- **Declared secondaries.** These never feed the held-out freeze:
  - (i) a fit on all strata, including S;
  - (ii) a fit of sk_fixed and sk_tile on W + C only, with t_fixed held at phase 1.
- **Skinny stratum.** Its cells are scored against their frozen prediction (phase 1 and the
  priors) and against the primary fit's prices.

### 1.7 Held out

- **Panels.**
  - **eval_gfx942, the primary panel.** The 36 trainable gfx942 Stream-K rows of
    `graph/measurements.csv` (28 add_node(StreamK) on sk, 4 work-stealing on sk, 4 work-stealing
    on ws), on 24 problems.
  - **eval_gfx950.** 25 rows on 10 problems, a transfer check only, because the constants are
    measured on gfx942.
  - **p3_heldout_gfx942.** The 52 valid phase-3 "held-out only" rows (39 Stream-K and 13
    work-stealing), on 13 problems. Phase 1 never trained on them.
- **Freeze.** The ID-fitted constants price every row in both arms, with every other constant
  at phase 1's calibration. The files are `graph/eval/graph-mag-sk-predictions.csv`, its
  `.sha256`, and `graph/edits/graph-mag-sk-heldout-frozen.json`. They are committed and pushed
  before `score` runs.
- **Score.**
  - The metric is median |log| by rows, and by problems (the median within a problem, then the
    median over problems), against zero.
  - Comparisons run on identical support: phase 1's LOCO anchored prices
    (`graph/eval/predictions.csv`, `loco_anchored_pct`) and the frozen graph-mag held-out prices
    (`graph/eval/graph-mag-predictions.csv`, `id_anchored_pct`, sha256 d0b00ace…).
  - The phase-1 in-sample price (`p1cal_anchored`) is shown only as a reference. It was fit on
    these rows.

**Correction (codex-review-3 R43-R45; written after the timing and the ID fit, before any held-out freeze or score; the decisions of section 1 are unchanged).**

- **Labels are copied (wording fix).** `cmd_heldout_freeze` copies each row's meas_pct and
  noise_pct from `graph/measurements.csv` into the frozen predictions file for the scorer. So
  it does read labels, although no price uses them. The edit record's note now says so.
- **ws_probe_us sensitivity.** The primary prices keep phase 1's ws_probe_us = 0.4507. That
  value was fitted on the historical rows themselves (`graph/constants-v2.json`) and is used on
  the stealing paths (`tools/graph_core_eval.py:239-246`). The mixed panel is therefore not
  fully held out under the primary price. The freeze adds the declared sensitivity
  `*_ws0_pct`, with ws_probe_us at its prior of 0.
- **Pure Stream-K rows are reported separately.** These are the kind-sk rows without stealing,
  which use only the three ID constants:

  | panel | pure Stream-K rows | all rows | problems |
  |---|---:|---:|---:|
  | eval_gfx942 | 28 | 36 | 24 |
  | eval_gfx950 | 25 | 25 | 10 |
  | p3_heldout_gfx942 | 26 | 52 | 13 |

- **Unchanged.** The primary columns, panels and metric of 1.7 are as frozen.

### 1.8 What counts against the graph (decided now)

1. **The phase-1 constants do not transfer.** This holds if the frozen phase-1 anchored prices
   lose to zero on the W + P + C cells (median |log|).
2. **The re-anchored constants still miss unseen problems.** This holds if the LOPO median
   |log| of the primary fit does not beat zero.
3. **A constant is not identified.** This holds if it lands at a bound or has max |corr| > 0.9
   at the optimum. Its value is then reported but not claimed.
4. **Re-anchoring does not rescue Stream-K.** This holds if, on eval_gfx942, the ID-anchored
   prices do not beat zero both by rows and by problems. The remaining loss is then structural,
   not a constant.
5. **The skinny blind spot is confirmed.** This holds if, on the S stratum, the frozen phase-1
   sign is wrong on at least half of the resolved cells (|meas| > max(1, 3 x floor) pp). ~~The
   S1 k-split structure is then wrong, and the three constants cannot fix it.~~
   **Softened (codex-review-3 R43, before any held-out score):** this tests the frozen sign at
   one constant vector, phase 1's. A wrong sign shows that the frozen price is wrong there; on
   its own it cannot prove that no constant vector works. Whether the three constants can
   carry the S stratum is read from the declared secondary (i), the all-strata fit, and from
   the S prices under the primary fit (2.3). Neither test proves a structural cause.

### 1.9 Probe facts and frozen numbers (summary of 1.5)

**Probe [M], configuration only, no time recorded.** The run was `probe1`; its meta.csv sha256
is e502d3b0e2b74fa4… and the cells file sha256 is 7d10ddaf2f96c77e…, both recorded in the
frozen record.

- **All 30 cells are probe-complete.** Both arms bound by exact name, Stream-K ran
  (StaticGrid, not dpOnly), and both arms pass validation or are skipped(size). In every cell
  the launched grid and tile count equal the structural prediction (G and T below).
- **Three P cells run a DP + Stream-K hybrid:** 112 streams 428 of 714 tiles, 115 streams 384
  of 640, and 118 streams 389 of 648. In each, the non-streamed tiles are exactly one
  data-parallel wave of G tiles. [F] The critical path in iterations, one wave of I plus
  ceil(skTiles x I / G), equals the graph's L = ceil(T x I / G) in all three (40, 640 and 41).
  The graph streams all T tiles, so only the fixup count differs.
- **Some skinny cells use a different reduction.** The skinny k-splits with f >= 8 on K19
  (126, 127) and f >= 4 on K11 (129, 130) are realized with a parallel (data-parallel)
  reduction, skSplit = f, instead of the tree fixup that the graph prices with c_fix. The
  f = 2 cells (124, 128) and K19 f = 4 (125) use the tree. [H] declared before timing: the S1
  price misses a per-split cost, the partial tiles written to and read back from the workspace
  plus their synchronization. On 16-row tiles this cost is not small relative to the mainloop,
  which would make the frozen S prices too optimistic.

**Frozen prices** (`graph/edits/graph-mag-sk-frozen.json`, sha256 in the freeze commit). The
structure arm is shown. The scored anchored arm is the closed form at the measured incumbent
time; at T_base = T_est + t_fixed it equals the structure arm under phase 1.

| cell | kernel | M x N x K | stratum | T | I | G | segs | ratio | T_est us | host reduction | structure arm, phase 1 | structure arm, priors |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 101 | K8 | 2560x4864x1088 | W n=1 S0c | 304 | 34 | 304 | 1 | 1.000 | 29.6 | tree | +0.11% | +0.00% |
| 102 | K8 | 5120x4864x544 | W n=2 S2w | 608 | 17 | 304 | 2 | 1.000 | 29.6 | tree | +1.23% | +0.00% |
| 103 | K8 | 5120x9728x256 | W n=4 S2w | 1216 | 8 | 304 | 4 | 1.000 | 28.9 | tree | +3.53% | +0.00% |
| 104 | K8 | 10240x9728x256 | W n=8 S2w | 2432 | 8 | 304 | 8 | 1.000 | 56.5 | tree | +4.64% | +0.00% |
| 105 | K8 | 12160x16384x256 | W n=16 S2w | 4864 | 8 | 304 | 16 | 1.000 | 111.5 | tree | +5.33% | +0.00% |
| 106 | K26 | 3648x6144x1216 | W n=1 S0c | 304 | 19 | 304 | 1 | 1.000 | 29.8 | tree | +0.11% | +0.00% |
| 107 | K26 | 6144x7296x640 | W n=2 S2w | 608 | 10 | 304 | 2 | 1.000 | 31.3 | tree | +1.18% | +0.00% |
| 108 | K26 | 7296x12288x512 | W n=4 S2w | 1216 | 8 | 304 | 4 | 1.000 | 50.2 | tree | +2.25% | +0.00% |
| 109 | K26 | 12288x14592x512 | W n=8 S2w | 2432 | 8 | 304 | 8 | 1.000 | 100.3 | tree | +2.77% | +0.00% |
| 110 | K26 | 14592x24576x512 | W n=16 S2w | 4864 | 8 | 304 | 16 | 1.000 | 200.6 | tree | +3.06% | +0.00% |
| 111 | K8 | 3840x3840x512 | P ratio>1 | 360 | 16 | 240 | 3 | 1.135 | 16.5 | tree | +12.60% | +13.46% |
| 112 | K8 | 5440x5376x512 | P ratio>1 | 714 | 16 | 286 | 4 | 1.090 | 32.7 | tree | +10.38% | +8.97% |
| 113 | K8 | 4160x4096x1536 | P ratio<1 | 416 | 48 | 277 | 3 | 0.889 | 57.2 | tree | -8.39% | -11.14% |
| 114 | K8 | 3840x3840x4096 | P ratio<1 | 360 | 128 | 240 | 3 | 0.798 | 132.0 | tree | -18.38% | -20.19% |
| 115 | K8 | 5120x5120x8192 | P ratio<1 | 640 | 256 | 256 | 4 | 0.849 | 469.3 | tree | -14.53% | -15.06% |
| 116 | K26 | 5376x5376x512 | P ratio>1 | 392 | 8 | 261 | 3 | 1.812 | 16.2 | tree | +57.62% | +81.25% |
| 117 | K26 | 4992x4992x768 | P ratio>1 | 338 | 12 | 225 | 3 | 1.458 | 20.9 | tree | +36.01% | +45.83% |
| 118 | K26 | 6912x6912x1024 | P ratio>1 | 648 | 16 | 259 | 4 | 1.188 | 53.5 | tree | +18.39% | +18.75% |
| 119 | K26 | 5760x5760x4096 | P ratio<1 | 450 | 64 | 300 | 3 | 0.875 | 148.5 | tree | -11.28% | -12.50% |
| 120 | K26 | 4992x4992x22528 | P ratio<1 | 338 | 352 | 225 | 3 | 0.774 | 613.4 | tree | -22.15% | -22.59% |
| 121 | K14 | 8x9472x1024 | C S0b | 296 | 8 | 296 | 1 | 1.000 | 10.5 | tree | +0.22% | +0.00% |
| 122 | K11 | 2x18944x1280 | C S0b | 296 | 5 | 296 | 1 | 1.000 | 6.5 | tree | +0.28% | +0.00% |
| 123 | K19 | 16x28416x768 | C S0b | 296 | 6 | 296 | 1 | 1.000 | 24.0 | tree | +0.13% | +0.00% |
| 124 | K19 | 16x14592x3840 | S f=2 | 152 | 30 | 304 | 1 | 0.507 | 60.7 | tree | -43.38% | -49.29% |
| 125 | K19 | 16x7296x7680 | S f=4 | 76 | 60 | 304 | 1 | 0.254 | 60.7 | tree | -65.72% | -74.64% |
| 126 | K19 | 16x3648x15232 | S f=8 | 38 | 119 | 304 | 2 | 0.128 | 60.2 | parallel(DP) | -65.03% | -74.62% |
| 127 | K19 | 16x1824x30208 | S f=16 | 19 | 236 | 304 | 2 | 0.064 | 60.0 | parallel(DP) | -65.07% | -74.71% |
| 128 | K11 | 2x9728x23040 | S f=2 | 152 | 90 | 304 | 1 | 0.504 | 60.4 | tree | -43.59% | -49.56% |
| 129 | K11 | 2x4864x45824 | S f=4 | 76 | 179 | 304 | 2 | 0.254 | 60.1 | parallel(DP) | -63.42% | -72.81% |
| 130 | K11 | 2x1216x131072 | S f=16 | 19 | 512 | 304 | 1 | 0.063 | 43.0 | parallel(DP) | -61.07% | -72.77% |

In the W and C cells the priors price 0% exactly: all three constants are 0 in the priors and
the path ratio is 1. Under phase 1, the W price at n = 1 is +0.11%, because sk_fixed + sk_tile
= 0.042 us; it then grows with segs through sk_tile = 0.42 us.

## 2. Results (after the freeze commit e62129940a2)

### 2.1 Measurement [M]

- **Run.** One timing run, `time1`, on one GPU of an MI300X node, 13:36-13:46 PST, after the
  freeze push. Its PROV line is identical to the probe's (same five digests).
- **Retention.** All 30 of 30 cells are retained:
  - 24 of 24 accepted calls each, every timing row bound to its log line;
  - UIDs and indices equal the probe's;
  - A/A null between 0.03% and 4.43% (cell 121; median about 1%).
- **Raw files.** `data/graph_mag_sk_raw_manifest.txt` gives the sha256 of all 67 raw files:
  the cells file, two console logs, and `probe1/` and `time1/` (meta, timing, 60 logs).
  Following the split experiment's convention, it was written **after** the reduction and the
  ID fit, and before any held-out freeze or score. `cells` now refuses raw files that differ
  from the manifest, and it reproduces `data/graph_mag_sk_cells_gfx942.csv` byte for byte
  (sha256 bd0719a2…).
- **Labels.** The anchored prices use the measured T_base. "phase 1" and "priors" are the
  frozen constant vectors; "ID fit" and "LOPO" are 2.2.

| cell | stratum | T_base us | meas | floor | phase 1 (frozen) | priors (frozen) | ID fit | LOPO |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 101 | W n=1 S0c | 59.89 | -0.46% | 1.00 | +0.07% | +0.00% | +0.87% | +0.92% |
| 102 | W n=2 S2w | 72.40 | -1.82% | 1.68 | +0.64% | +0.00% | -0.54% | -0.49% |
| 103 | W n=4 S2w | 97.53 | -2.58% | 2.83 | +1.34% | +0.00% | -2.26% | -2.24% |
| 104 | W n=8 S2w | 191.23 | -2.95% | 1.00 | +1.57% | +0.00% | -3.05% | -3.10% |
| 105 | W n=16 S2w | 363.80 | -3.64% | 1.00 | +1.75% | +0.00% | -3.60% | -3.56% |
| 106 | W n=1 S0c | 66.88 | +0.35% | 1.35 | +0.06% | +0.00% | +0.78% | +0.79% |
| 107 | W n=2 S2w | 84.64 | -0.73% | 1.02 | +0.55% | +0.00% | -0.46% | -0.44% |
| 108 | W n=4 S2w | 140.25 | -0.16% | 1.48 | +0.93% | +0.00% | -1.57% | -1.65% |
| 109 | W n=8 S2w | 284.95 | -0.73% | 1.70 | +1.05% | +0.00% | -2.04% | -2.13% |
| 110 | W n=16 S2w | 558.93 | -0.08% | 1.95 | +1.14% | +0.00% | -2.34% | -2.46% |
| 111 | P ratio>1 | 58.13 | +2.57% | 1.00 | +13.10% | +13.46% | +9.15% | +9.54% |
| 112 | P ratio>1 | 93.83 | +7.90% | 1.00 | +9.59% | +8.97% | +5.77% | +5.48% |
| 113 | P ratio<1 | 130.10 | +3.88% | 2.12 | -9.76% | -11.14% | -11.36% | -11.42% |
| 114 | P ratio<1 | 296.13 | -7.15% | 1.00 | -19.34% | -20.19% | -20.02% | -20.04% |
| 115 | P ratio<1 | 902.62 | -6.30% | 1.09 | -14.78% | -15.06% | -15.16% | -15.16% |
| 116 | P ratio>1 | 62.39 | +23.54% | 1.17 | +72.03% | +81.25% | +67.46% | +67.66% |
| 117 | P ratio>1 | 79.31 | +5.47% | 1.00 | +42.23% | +45.83% | +39.00% | +39.17% |
| 118 | P ratio>1 | 152.28 | +3.04% | 1.35 | +18.60% | +18.75% | +16.20% | +16.29% |
| 119 | P ratio<1 | 330.71 | -7.16% | 1.00 | -11.92% | -12.50% | -12.55% | -12.57% |
| 120 | P ratio<1 | 1551.03 | -15.08% | 1.69 | -22.41% | -22.59% | -22.54% | -22.54% |
| 121 | C S0b | 14.17 | +5.55% | 4.43 | +0.30% | +0.00% | +3.66% | +3.46% |
| 122 | C S0b | 15.07 | +4.22% | 1.01 | +0.28% | +0.00% | +3.44% | +1.68% |
| 123 | C S0b | 28.37 | +1.49% | 1.35 | +0.15% | +0.00% | +1.83% | +1.90% |

**What the cells show [M]:**

- **W, K8: whole-tile Stream-K is faster than data-parallel.** It beats the incumbent by 0.5% to
  3.6%, more as segs grows. delta x T_base runs from -0.28 us (n = 1) to -13.2 us (n = 16),
  about -0.8 us per extra tile per workgroup.
- **W, K26: flat.** delta runs from -0.73% to +0.35%, with no trend in segs. The per-segment
  term depends on the kernel, so one sk_tile_us cannot carry both kernels.
- **C: a positive inert-launch overhead.** delta is +1.5% to +5.5% at T_base of 14-28 us, which
  is delta x T_base of +0.42 to +0.79 us on the three 16-row kernels.
- **P: the structural ratio overstates both loss and gain.** Every P cell is shrunk toward 0
  relative to its frozen structural price, on both sides of ratio 1:
  - cell 117: +5.5% measured against +42.2% priced;
  - cell 116: +23.5% against +72.0%;
  - cell 114: -7.2% against -19.3%;
  - cell 113 has the wrong sign: +3.9% against -9.8%.

  This holds at every T_base from 58 to 1551 us, so a constant t_fixed cannot absorb it. The
  tail-fill plus c_fix path ratio is the term that is off.

### 2.2 Identification fit [M] (`graph/graph-mag-sk-constants.json`; folds in `graph/eval/graph-mag-sk-lopo-folds.json`)

**Primary fit** (W + P + C, 23 cells and 23 problems; phase 1's objective and bounds; every
other constant at phase 1's value):

| constant | value | nominal SE | max abs corr | moved by | phase 1 |
|---|---:|---:|---:|---|---:|
| t_fixed_us | **9.0, at its upper bound** | 1.765 us | 0.35 | 10 P cells | 8.17 |
| sk_fixed_us | **+1.425 us** (bounds -2..10; not bounded at 0) | 0.285 us | 0.79 (sk_tile) | 23 cells, 23 problems | -0.381 |
| sk_tile_us | **-0.907 us** (bounds -1..5; interior, near the lower bound) | 0.180 us | 0.79 (sk_fixed) | 23 cells, 23 problems | +0.423 |

- **Identification.**
  - corr(sk_fixed, sk_tile) is -0.79, against -0.918 on phase 1's gfx942 rows and -0.988
    over both archs.
  - The Jacobian has rank 3, singular values 10.8 / 3.2 / 0.57, condition number 363.
  - No floor is active at the measured anchors.
  - **What the SEs are (codex-review-3 R53).** They are the declared local Fisher diagnostic,
    from `tools/graph_mag_sk.py:jac,ident_report`. That code takes a forward difference
    (step 0.001) of the scaled, **unweighted** residual at the optimum, even at t_fixed's
    upper bound. So it is not the soft-L1 curvature of the robust fit, and not sampling error.
    The reviewer reproduces rank 3, condition 363.452 and SEs 1.765 / 0.285 / 0.180 us; only
    the ten P rows move t_fixed.
  - [R] As a sensitivity, R53 weights the analytic derivative by the soft-L1 Gauss-Newton
    factor (1 + r²)^(-3/4) at the same point (no new fit). That gives SEs of 30.576 / 0.332 /
    0.224 us. Neither calculation is sampling uncertainty. Neither identifies an optimum
    beyond t_fixed's 9 us bound.
- **Secondary (ii), W + C with t_fixed at phase 1:** sk_fixed = 1.374 (SE 0.30) and
  sk_tile = -0.822 (SE 0.21), corr -0.80. This agrees with the primary fit.
- **Secondary (i), all strata including S:** t_fixed = 9 (upper bound), sk_fixed = 5.27 and
  sk_tile = -1.0 (lower bound). Adding the skinny cells drives two of the three constants to
  their bounds.
- **Descriptive check, not the fit.** An OLS of delta x T_base on segs over W + C gives an
  intercept of 0.52 ± 1.12 us and a slope of -0.48 ± 0.15 us per segment.

**Scores** (median |log|, 23 cells; zero = 0.0299):

| prices | all | W (10) | P (10) | C (3) |
|---|---:|---:|---:|---:|
| ID fit, in sample | 0.0181 | 0.0086 | 0.1098 | 0.0075 |
| **ID fit, LOPO** | **0.0227** | 0.0089 | 0.1102 | 0.0200 |
| frozen phase 1 (anchored) | 0.0455 | 0.0153 | 0.1192 | 0.0385 |
| frozen priors (anchored) | 0.0371 | | | |
| zero | 0.0299 | 0.0073 | 0.0696 | 0.0413 |

**Criteria of 1.8 (ID part):**

1. **Triggered.** The frozen phase-1 Stream-K constants lose to zero on the disjoint set
   (0.0455 against 0.0299). They do not transfer.
2. **Not triggered on the pooled LOPO** (0.0227 against 0.0299), but read it by stratum:
   - The LOPO beats zero only on C (3 cells).
   - It loses to zero on W (0.0089 against 0.0073) and on P (0.110 against 0.070).
   - The pooled median wins because the W cells have small errors and P has large ones.

   The three constants fix the overhead level: they halve phase 1's error on W and C. They
   do not fix the P structure.
3. **Triggered for t_fixed_us,** which sits at its upper bound and so is not identified. Its
   value is reported, not claimed. sk_fixed_us and sk_tile_us are interior with max |corr|
   0.79 < 0.9, so they are identified in the declared sense. Their signs, +1.43 and -0.91 us,
   are opposite to phase 1's -0.38 and +0.42 us.

### 2.3 The skinny stratum [M]

| cell | f | T_base us | meas | floor | phase 1 (frozen) | priors (frozen) | ID fit | structure arm, phase 1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 124 | f=2 | 66.00 | +2.09% | 1.00 | -43.12% | -49.29% | -41.78% | -43.38% |
| 125 | f=4 | 77.19 | -11.08% | 1.00 | -66.69% | -74.64% | -65.27% | -65.72% |
| 126 | f=8 | 108.45 | -34.93% | 1.00 | -77.94% | -85.90% | -77.96% | -65.03% |
| 127 | f=16 | 208.31 | -65.75% | 1.00 | -88.58% | -92.72% | -88.59% | -65.07% |
| 128 | f=2 | 149.45 | -33.56% | 1.00 | -46.82% | -49.56% | -46.22% | -43.59% |
| 129 | f=4 | 192.00 | -45.09% | 1.00 | -71.22% | -74.64% | -71.34% | -63.42% |
| 130 | f=16 | 516.22 | -88.00% | 1.00 | -92.18% | -93.67% | -91.94% | -61.07% |

- **Criterion 5 (softened): not triggered as a sign failure.**
  - Six cells are resolved. Cell 124, at +2.1%, is inside its band of max(1, 3 x floor) =
    3 pp (criterion 5 of 1.8), not the 2.3 pp printed before (codex-review-3 R51).
  - The frozen phase-1 sign is right on all six.
- **The magnitude is wrong, always in the same direction.**
  - The frozen phase-1 anchored prices score 0.646 against zero's 0.430, and the primary fit's
    prices are no better (0.650).
  - The graph is over-optimistic at every f, most at small f on K19: cell 124 measured +2.1%
    against -43% priced, and cell 125 measured -11% against -67%.
  - The error hits both reductions: the tree cells (124, 125, 128) and the parallel(DP) cells
    (126, 127, 129, 130).
- **The three constants do not move it.** The S1 price is dominated by its structure, a ratio
  of about 1/f + c_fix/I, which the constants cannot shift. Secondary (i) can absorb the S
  cells only by driving two constants to their bounds.
- **[R] No constants inside the bounds reach these magnitudes (codex-review-3 R51).**
  - Method: `tools/codex_review_skbounds3.py ff05ee23631` evaluates R43's analytic envelope.
    Each row may have its own constants anywhere in `graph_core_eval.BOUNDS`, on its fixed
    frozen path and measured incumbent median.
  - Even the slowest price this allows misses every one of the seven measured values. The
    gaps run from 1.1 pp (cell 130) to 35.4 pp (cell 125), each larger than the declared
    1 pp floor.
  - Six of seven also miss beyond the larger of the two nulls. Cell 130 is inside its 5.9 pp.
  - This is a conditional magnitude failure for the declared stream box. It is not a sign test
    or a statistical test, and it says nothing about other constants or graph edits (R61).
- **On the eval-row blind spot.** The evaluation rows' slowdown of about +30% at f = 2 (cells
  14 and 19) is **not** reproduced at this set's f = 2 sizes: +2.1% on K19, and -33.6% on K11.
- **The 1.9 hypothesis.** [H] A per-split cost is missing. That is consistent with these
  results, but nothing here tests it.

### 2.4 Held out [M] (frozen in b0eff0eb0c6, then scored: `graph/eval/graph-mag-sk-scoreboard.json`)

All figures are median |log|. "ID" means the ID-fitted three constants with every other
constant at phase 1's value, anchored arm. "ws0" is the declared sensitivity with ws_probe_us
at its prior. "graph-mag frozen" means the `id_anchored_pct` prices frozen in
`graph/eval/graph-mag-predictions.csv`. Each comparison runs on identical rows.

| panel | rows / problems | ID: rows | ID ws0: rows | zero: rows | graph-mag frozen: rows | ID: problems | zero: problems | graph-mag frozen: problems |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **eval_gfx942 (primary)** | 36 / 24 | **0.0361** | 0.0397 | 0.0416 | 0.0491 | 0.0589 | **0.0480** | 0.1018 |
| ... pure Stream-K | 28 / 24 | 0.0589 | 0.0589 | **0.0480** | 0.0740 | 0.0589 | **0.0480** | 0.1018 |
| eval_gfx950 (transfer) | 25 / 10 | **0.0610** | 0.0610 | 0.0955 | 0.1031 | **0.0275** | 0.0770 | 0.0770 |
| pooled, the parent's 2.4 support | 61 / 34 | **0.0519** | 0.0463 | 0.0656 | 0.0774 | **0.0523** | 0.0583 | 0.0803 |
| p3 held-out only | 52 / 13 | 0.0282 | 0.0325 | **0.0261** | (phase-1 LOCO 0.0261) | 0.0588 | **0.0569** | (phase-1 LOCO 0.0609) |
| ... pure Stream-K | 26 / 13 | 0.0812 | 0.0812 | **0.0760** | (phase-1 LOCO 0.1057) | 0.0614 | **0.0569** | (phase-1 LOCO 0.0751) |

On these rows the phase-1 LOCO prices equal the graph-mag frozen prices: with the family left
out, phase 1 prices Stream-K at the priors. Two reference values are not held out, because
phase 1 trained on these rows: its in-sample anchored price scores 0.0285 on eval_gfx942 and
0.0469 on the pure rows.

- **Criterion 4 is triggered on the primary panel.** On eval_gfx942 the ID prices beat zero by
  rows (0.0361 against 0.0416) but lose by problems (0.0589 against 0.0480). The pure
  Stream-K rows, which carry no fitted ws_probe_us, lose by both counts (0.0589 against
  0.0480). The row win comes from the 8 stealing rows, and it survives the ws_probe_us prior
  sensitivity only narrowly (0.0397 against 0.0416). So re-anchoring the three constants does
  **not** rescue gfx942 Stream-K, by the declared test.
- **The ID constants are clearly better than what was frozen before.** Against the graph-mag
  frozen held-out prices (equivalently, phase 1's LOCO prices) they win on every gfx942 panel:
  rows 0.0361 against 0.0491, problems 0.0589 against 0.1018. On the p3 pure rows they also
  beat phase 1's LOCO (0.0812 against 0.1057, and 0.0614 against 0.0751 by problems).
- **The pooled win is carried by the transfer rows.** On the parent's pooled 61-row support,
  the ID prices turn the stream loss of 2.4 (0.0774 against zero's 0.0656) into a win (0.0519;
  0.0523 against 0.0583 by problems). The win comes from the gfx950 transfer rows: 0.0610
  against 0.0955, and 0.0275 against 0.0770 by problems.
  - Those rows are almost all segs = 1 (1.1), so they see only sk_fixed + sk_tile, which is
    0.52 us under the ID fit against 0.04 us under phase 1.
  - This is a declared transfer check only. It does not show that the per-constant values
    transfer.
- **On the p3 held-out-only rows the ID prices lose narrowly to zero** (rows 0.0282 against
  0.0261, problems 0.0588 against 0.0569).

### 2.5 Reading [H]

- **What the confounding was.** Phase 1 learned only the sum sk_fixed + sk_tile, and it
  learned it near 0 (0.04 us).
- **What the disjoint set shows.**
  - The inert launch overhead is positive: about 0.4-0.8 us on the 16-row kernels, and +0.52 us
    from the fit.
  - Whole tiles per workgroup are **cheaper** under Stream-K than under DP on K8 (sk_tile
    -0.9 us), but not on K26.
  - Both effects are identified (|corr| 0.79), but the per-tile term depends on the kernel.
  - t_fixed is not identified: it sits at its bound.
- **What the three constants cannot do.** The remaining gfx942 loss is beyond the three
  constants:
  - the partial-tile path ratio (P stratum: the measured effect is 20-80% of the priced one);
  - the S1 k-split price (over-optimistic at every f). On S this is shown for the whole
    declared box (R51, 2.3).

  Re-anchoring the constants fixes neither. [H] The next graph edit is a per-split cost on S
  and the path ratio on P.
- **[R] The exact fixup count is not the missing penalty (codex-review-3 R51, running R45's
  predeclared boundary diagnostic).**
  - At the default static first-extra mapping, the max-iteration path is unchanged on all 30
    cells.
  - The exact interior cuts or maximum touched tiles differ from the graph's on all ten P
    cells and three S cells. For example, 113 has 150 cuts, not 268.
  - At the measured anchors, correcting only those counts moves the frozen prior by at most
    0.022 pp and phase 1's price by at most 0.727 pp, inside every floor.
  - At the ID vector only cell 111 moves past its floor, by 1.56 pp.
  - So counting the cuts exactly does not supply the large penalty S is missing.

### 2.6 Evidence readers (codex-review-3 R52) [M]

`tools/graph_mag_sk.py` (633e770ca98) pins the following by SHA-256:
- the raw-archive manifest;
- the cells table;
- the frozen design;
- the phase-1 prediction;
- the held-out edit.

It reads the timing archive through strict CSV readers: exact columns, ABBA slot order, UIDs
and log echo. `load_cells` checks the ledger's schema, roster and rules, and `score` validates
every join.

Checks:
- `cells` (30 of 30 retained), `score` and `disjoint-recheck` regenerate byte for byte.
- `fit` and `lopo-folds` reproduce, except their commit fields.
- The reviewer's `codex_review_skfaults3.py --strict` admits 0 of 28 archive substitutions
  (with or without a refreshed manifest), 0 of 13 ledger faults and 0 of 11 score faults.
  Before the fix it admitted 19 of 28, 13 of 13 and 6 of 11. Its clean controls reproduce
  before and after.

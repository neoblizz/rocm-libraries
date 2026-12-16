# graph-mag-sk: re-anchoring the gfx942 Stream-K constants on a disjoint identification set

Session pt/graph-mag, 2026-12-16, deliverable 3 (and the "skinny Stream-K" blind spot of
deliverable 4). Parent notes: `notes/graph-mag.md`. Tool: `tools/graph_mag_sk.py`.

Labels: **[F]** fact (read from code or derived exactly), **[M]** measured, **[H]** hypothesis.
Paths are relative to `polymorphic-tensile/`.

## 1. Predeclared protocol (committed before any timing of the set)

Everything in this section is fixed by the commit that adds it. Before it, only
configuration-only probes ran (`--no-time`: identity, launch summary, validation; no time was
recorded). After it, nothing here changes. Any later analysis not described here is labelled
post hoc.

### 1.1 Why: the three constants are confounded on phase 1's rows

[F] The Stream-K price (`tools/graph_core.py:1902-1924`, `streamk_from_structure`), anchored on the
measured incumbent time T_base, when not floor-bound and not degraded, is

    delta * T_base = sk_fixed_us + segs * sk_tile_us + (T_base - t_fixed_us) * (ratio - 1)

Here ratio = (sk_path + fix) / dp_path, and for the same whole-tile decomposition ratio = 1 and
the last term is 0. So sk_fixed_us and sk_tile_us separate only when segs varies at comparable
T_base. t_fixed_us enters only through cells with ratio != 1.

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
  sk_fixed + n x sk_tile and t_fixed cancels. K is chosen with I >= 8 so that T_base(est) is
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
  validation of both arms when M x N x K <= 3e10. Larger cells (12 of 30) are recorded as
  skipped(size); each of them shares its kernel and stratum with a validated cell.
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
   sign is wrong on at least half of the resolved cells (|meas| > max(1, 3 x floor) pp). The
   S1 k-split structure is then wrong, and the three constants cannot fix it.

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

# graph-mag-2 M3: Stream-K per-split cost (S) and partial-tile path ratio (P) on MI300X

Session graph-mag-2, deliverable 2, mechanism (3). Owner: the M3 worker of the session. The
protocol of the session is `notes/graph-mag-2.md` section 1 (E, arms, gate, metrics); this note
is its section-5 evidence. Tool: `tools/graph_mag2_sk.py` (wraps `graph_core.streamk_structure`;
graph_core is not edited here). Labels: [F] fact measured or read from code, [D] design
analysis on data used to shape the model (phase-2 cells), [H] hypothesis.

**Status (reviewer R14, applied before E was scored).** The PRIMARY E freeze is
`graph/eval/graph-mag2-sk-e-predictions-passpass.csv` (sha256
157638f5ef3cca9dbad82fcff11484d6ac0910ce8e5e66f4b9c962df82f9544f, commit 048df86e664): the
constants refitted on the identification rows with validation PASS on both arms (section 2.2).
Reason: codex-review-4 R14 (with R2 and R10) found that the probe accepted skipped(size)
validation and that the fit had no pass/pass gate. The first E freeze (f2a9605eb73, sha256
44fe51c5...) is kept unchanged as the **protocol-replay diagnostic** (all retained rows, the
protocol as first run). Both freezes were committed before any E row was scored; this worker
has read no measured value of an E row.

## 1. Protocol

### 1.1 What is new and what is reused

- **Kernels.** The five phase-2 incumbents (`tools/graph_mag_sk.py` KERNELS: K8 bf16 NT
  MT160x256x32, K26 fp8 NT MT192x384x64, K19 f32 TN MT16x96x128, K11 fp8 NT MT16x64x256, K14
  f32 NN MT16x32x128), each with its sk3 Stream-K edit, from the same scoped feature-enable p3
  build. No retuning, no kernel search, no substitution. [F] `graph_mag2_split.e_kernel` is
  False for all five (fail-closed: a Refused would stop the tool), so E is unchanged; the
  selftest also checks the known E kernel K12 is reported.
- **Design data [D].** The 30 phase-2 cells (`data/graph_mag_sk_cells_gfx942.csv`, pinned;
  W 10, P 10, C 3, S 7). They shaped the edits and give the design constants of the freeze.
  Nine of them skipped validation on both arms (R2; see 1.6). The design constants are frozen
  predictions and are not refitted.
  graph_core.py has changed since phase 2's freeze (later nodes), so the phase-2 loader checks
  by content: every frozen structural field of every phase-2 cell (tiles, iters, grid, whole,
  segs, dp_path, sk_path, fix, fix bytes, interior cuts, traffic, tier bandwidth, degraded,
  stratum) is reproduced exactly by the current graph_core.
- **New identification cells.** Ten new problems, S (6) and P (4), section 1.3.

### 1.2 The two edits

Both act on graph_core's Stream-K price (`streamk_from_structure`): t_sk = max(work x ratio,
floor) + sk_tile_us x segs, delta = (t_sk - work + sk_fixed_us)/T_base, work = T_base -
t_fixed_us (anchored arm: T_base is the measured incumbent time).

- **(a) SPLIT_CHAIN (per-split cost on S).** A tile split f = grid/tiles ways along K (S1:
  tiles < CU, grid = f x tiles from the host rule `feature_enable.sk_grid`, exact for every
  cell) needs its f partial results combined before the tile is written, each partial a
  write, flag and read across XCDs. Price: `split_us` per unit of the **proxy depth
  ceil(log2 f)**, added to t_sk; 0 when grid <= tiles.
  - **Correction (reviewer R14) [F].** ceil(log2 f) is not the decoded dependency depth. The
    compiled kernels carry `_SKFTR0_` (StreamKFixupTreeReduction 0): the owner workgroup of a
    tile waits on and accumulates its f-1 peer partials one after another
    (`projects/hipblaslt/tensilelite/tensilelite/Components/StreamK.py:1475` is the tree
    branch; the linear branch is 1708-1806, one fixupStep per peer). The parallel(DP)
    reduction of 204 and 205 converts separately (`projects/hipblaslt/tensilelite/src/StreamK.cpp:27`
    computeParallelReductionSplit). The host's "tree" is the launch's reduction choice, not a
    tree in the kernel. An earlier version of this note called the chain "tree levels"; that
    was wrong.
  - [H] ceil(log2 f) stands for the part of the f-1 serial steps that is not hidden behind
    other workgroups' mainloops (the exposed cost). It is a hypothesis, labelled as a proxy
    in the tool (`NODES`, `PROXIES`) and in the edit record (`proxies`, `proxy_sources`).
  - **Variant B adds DRAM_FIRST_TOUCH** to the same arm: under a cold cache (the timing protocol
    rotates 512 MB of buffers, more than the 256 MB MALL), every compulsory byte (A + B) is
    first read from DRAM, whatever tier later re-reads hit; graph_core's floor reads the S
    cells' working set from the MALL tier (17.2 TB/s). Floor := max(tier floor, (A+B bytes) /
    (eta_dram x DRAM peak)).
- **(b) DEVICE_SATURATION (path ratio on P, and wherever the ratio is used).** A wave with n of
  the device's slots workgroups in flight runs each mainloop iteration at max(sat_rho, n/slots)
  of the full-device iteration time: below sat_rho x slots active workgroups each CU runs at its
  own speed; above, the shared path (memory or power) is saturated and per-CU throughput falls
  as 1/n. The ratio (sk_path + fix)/dp_path becomes
  (sk_path x u(grid) + fix_gamma x c_fix) / (ceil(I/g) x (full waves + u(tail wave)))
  with u(n) = max(sat_rho, min(n, slots)/slots). `fix_gamma` scales graph_core's c_fix (the
  partial tile priced at mainloop-byte equivalence).
- **Nested.** sat_rho = 1, fix_gamma = 1, split_us = 0, eta_dram off is graph_core's price
  exactly: `graph_mag2_sk.py selftest` checks it on the 30 phase-2 cells (both arms) and on all
  208 E evaluations (52 rows x stealing on/off x both arms).

### 1.2.1 Proxy geometry (reviewer R14)

- [F] `graph_core.streamk_structure` (unchanged here) places interior cuts at multiples of
  L = ceil(T x I / G). They give `n_inside`, `fix_bytes` = n_inside x 2 x MT0 x MT1 x ws_bpe
  (the partial traffic in the tier floor) and the proxy critical-path segment count `segs`
  (priced at sk_tile_us each). The launch maps iterations either by the global first-E rule
  (`shared/origami/include/origami/streamk.hpp` static_split: TI//G per workgroup, the first
  TI%G one longer) or per tile (`src/StreamK.cpp:443-468` usePerTileSplit: tree reduction,
  grid % tiles == 0, f <= I, I % f != 0, and the solution's perTileExtraIters capability).
  Which mapping these launches used was not captured.
- [F] Counts (reviewer R14; reproduced independently by `graph_mag2_sk.py` partition(), commit
  d6954fb6253):

| cell | proxy cuts | global cuts | per-tile cuts | transfers | proxy segs | peak segs |
|---|---|---|---|---|---|---|
| 201 | 35 | 37 | 20 | = cuts | 2 | 1 per tile, 2 global |
| 202 | 160 | 183 | 144 | = cuts | 2 | 1 per tile, 2 global |
| 206 | 213 | 235 | 200 | = cuts | 2 | 1 per tile, 2 global |
| 203 | 60 | 60 | (rule off: I % f = 0) | 60 | 1 | 1 |
| 204 (parallel) | 176 | | | 192 (incl. owners) | 1 | 1 |
| 205 (parallel) | 91 | | | 104 (incl. owners) | 1 | 1 |
| 207-210 | 105/105/104/104 | same | (rule off: G < T) | = cuts | 3 | 2 |

  Five of ten cells differ in transfers and seven in segments (per-tile mapping where it
  applies). These are proxies inside the prices; no frozen price was changed. Section 2.6 is
  the predeclared forecast-only check of what replacing them would do at frozen parameters.

### 1.3 Design analysis [D] (phase-2 cells)

- **S [D].** On K19 the Stream-K arm's time is almost flat across the four S cells (T_base x
  (1 + delta) = 67.4, 68.6, 70.6, 71.4 us for f = 2, 4, 8, 16) while the incumbent grows from 66
  to 208 us as fewer tiles (152 -> 19 CUs active) stream the same ~220 MB of B. The k-split arm
  runs all 304 CUs into a device ceiling (~3.5 TB/s of compulsory bytes); graph_core prices it as
  if per-CU speed were independent of the active CU count (ratio ~1/f), hence -43..-89% priced
  against +2..-66% measured. On K11 (64-byte B rows strided by N) the ceiling is lower and
  shape-dependent. The partial-tile traffic of S cells is negligible (c_fix 0.2-0.4 mainloop
  iterations), so a per-split cost alone cannot reach the S magnitudes (124 would need ~38 us per
  split level, 127 ~4 us).
- **P [D].** The measured P effect is 20-80% of the priced one and 113's sign is wrong. A fixup
  rescale alone does not fix it (111 measures +2.6% where the path ratio without any fixup is
  0.75): the incumbent's tail wave (56-146 of 304 tiles) runs faster per tile than a full wave,
  and the Stream-K grid (G = 225-300 < 304) likewise. Per-wave saturation (u(n) above) with a
  cheap fixup reproduces this.
- **Design fits [D]** (all 30 phase-2 cells; median |log| per stratum; LOPO refits without the
  left-out problem):

| | t_fixed | sk_fixed | sk_tile | sat_rho | fix_gamma | split_us | eta_dram |
|---|---|---|---|---|---|---|---|
| A | 9.0 (upper) | 0.980 | -0.446 | 0.383 | 0.230 | 7.19 | off |
| B | 0.0 (lower) | 0.772 | -0.265 | 0.459 | 0.280 | 0.0 (lower) | 0.610 |

| stratum | n | zero | phase-2 model | A in-sample | A LOPO | B in-sample | B LOPO |
|---|---|---|---|---|---|---|---|
| W | 10 | 0.0073 | 0.0086 | 0.0119 | 0.0130 | 0.0116 | 0.0124 |
| P | 10 | 0.0696 | 0.1098 | 0.0421 | 0.0544 | 0.0742 | 0.0807 |
| C | 3 | 0.0413 | 0.0075 | 0.0065 | 0.0188 | 0.0082 | 0.0211 |
| S | 7 | 0.4297 | 0.6502 | 0.1058 | 0.3325 | 0.0340 | 0.0543 |
| pooled | 30 | 0.0397 | | | 0.0306 | | 0.0393 |

- **Reading [D].** A puts 7.2 us on each split level: on the big S cells it stands in for the
  device ceiling that a single sat_rho cannot give both K19 and K11; B's DRAM first-touch floor
  takes that role (eta_dram 0.61, ~3.2 TB/s) and leaves split_us at 0. Neither value of
  split_us is identified by the phase-2 S cells (all 66-516 us, where a few us per level is
  inside the ceiling): hence the new S cells are small (10-40 us, near E's S rows) and span
  f = 2, 3, 4, 6, 8, 12 with both reductions. Both variants are frozen; the choice between them
  for E is the declared LOPO rule of 1.6. [H] sat_rho is kernel-dependent in reality (K19 ~0.2,
  K11 ~0.5-0.8 from per-cell inversion); one device constant is the declared simplification.

### 1.4 The new cells (predeclared, configuration only)

Chosen on the CPU before any timing by `graph_mag2_sk.py search` (configuration only): for each
declared target (kernel, stratum, split or ratio side) the first size in a fixed enumeration that
gives the declared host structure, a structural time estimate <= 400 us, and is disjoint by
problem and weight pair from every recorded problem (graph_mag_design's pinned base manifest at
d41ad64c59a, the gfx1201 ID set, every tracked csv of the tree including phase 2's Stream-K
set: 2028 problems, 635 weight pairs). `design` re-checks all of it and that no kernel is an E
kernel.

| cell | kernel | M x N x K | stratum | declared | tiles | iters | grid | segs (proxy) | path ratio |
|---|---|---|---|---|---|---|---|---|---|
| 201 | K19 | 16 x 1920 x 2176 | S | f=2 tree | 20 | 17 | 40 | 2 | 0.542 |
| 202 | K14 | 16 x 1536 x 4224 | S | f=4 tree | 48 | 33 | 192 | 2 | 0.278 |
| 203 | K11 | 2 x 1920 x 6144 | S | f=3 tree | 30 | 24 | 90 | 1 | 0.350 |
| 204 | K14 | 16 x 512 x 12288 | S | f=12 parallel | 16 | 96 | 192 | 1 | 0.085 |
| 205 | K11 | 2 x 832 x 16384 | S | f=8 parallel | 13 | 64 | 104 | 1 | 0.131 |
| 206 | K19 | 16 x 3840 x 6272 | S | f=6 tree | 40 | 49 | 240 | 2 | 0.188 |
| 207 | K8 | 3360 x 3680 x 384 | P | ratio>1 | 315 | 12 | 210 | 3 | 1.263 |
| 208 | K8 | 3360 x 3680 x 2048 | P | ratio<1 | 315 | 64 | 210 | 3 | 0.846 |
| 209 | K26 | 4608 x 4992 x 640 | P | ratio>1 | 312 | 10 | 208 | 3 | 1.550 |
| 210 | K26 | 4608 x 4992 x 2560 | P | ratio<1 | 312 | 40 | 208 | 3 | 0.950 |

- **Probe [F]** (`fe2_run.py --no-time --max-validate 3e10`, same build and runner digests as
  phase 2: bench f35e9102abdd5f4c, hipblaslt 2577e057961c6c44, tlhost f12b705082f2704a, devlib
  3115933601e95115, runner 5a504a459005a4d8): 10/10 probe-complete (exact identity, Stream-K ran
  with a static grid equal to the structural grid and tiles, not dpOnly), validation pass on
  9 cells, skipped(size) on 210. The host reduction is the declared one (tree; parallel with
  skSplit 12 and 8 on 204 and 205).
- **Admissibility (reviewer R14) [F].** `cmd_probe` accepted skipped(size) as complete. Under
  R14 a cell is admissible for identification, the A/B choice, the gate and any score only
  with validation PASS on both arms: 210 (skipped on both) stays in the protocol replay only,
  as do the nine phase-2 cells skipped on both arms (W 105, 108, 109, 110; P 114, 115, 118,
  119, 120). As in phase 2 (`notes/graph-mag-sk.md` 1.4 correction), the
  probe logs carry the bench's printed times of single cold calls; nothing read them.
- **Frozen before timing [F].** Commit 3ad736bf4c1: `graph/eval/graph-mag2-sk-id-predictions.csv`
  (sha256 6990d946b324be3b4486bbc9bcedd4b7fefa2b3a5d9a8edf36ba08c295ed8aa2, sidecar) and
  `graph/edits/graph-mag2-sk-frozen.json` (sha256
  54e8d0c82d3a422451dff3f01803c7e1400329c3d2ca4d52429868504209a640): both variants' design
  constants, the unchanged phase-2 model (graph_core with the phase-2 triple), every cell's
  structure, the structure-arm prices and the anchored closed form (at six multiples of the
  structural base; the scored value uses the measured incumbent time, phase 2's rule).

### 1.5 Measurement

- **Run [F].** One timing run, `time1`, on one GPU of an MI300X node (gfx942, 304 CUs; GPU idle
  checked three times before each launch, the node's per-GPU lock held), 16:37-16:40 PST, after
  commit 3ad736bf4c1 was pushed. `fe2_run.py --repeats 6 --max-validate 0`: six ABBA blocks
  (even inc sk3 sk3 inc, odd sk3 inc inc sk3), 24 calls per cell, each its own hipblaslt-bench
  process sized to ~60 ms, `--rotating 512 --workspace 134217728`. Same provenance digests as
  the probe and as phase 2.
- **Reduction [F]** (`graph_mag2_sk.py cells`, phase 2's contract slot by slot: probe and timing
  records equal except the timed fields, 24/24 log-bound slots with the probe's index and UID,
  A/A <= 5%): 10/10 retained. Raw files stay untracked; `data/graph_mag2_sk_raw_manifest.txt`
  (27 files, sha256 ff4e8f60...) and the table `data/graph_mag2_sk_cells_gfx942.csv` (sha256
  95bce63d...) are pinned in the tool. delta = mean(12 sk3)/mean(12 inc) - 1; T_base = median
  of the 12 incumbent calls; floor = max(1%, A/A) = 1% for every cell.

| cell | stratum | T_base (us) | measured | A/A |
|---|---|---|---|---|
| 201 | S f=2 | 18.89 | -21.39% | 0.24% |
| 202 | S f=4 | 20.44 | -30.88% | 0.22% |
| 203 | S f=3 | 28.68 | -43.93% | 0.04% |
| 204 | S f=12 par | 50.80 | -66.44% | 0.06% |
| 205 | S f=8 par | 68.39 | -77.23% | 0.04% |
| 206 | S f=6 | 47.20 | -25.06% | 0.36% |
| 207 | P ratio>1 | 49.84 | +2.68% | 0.58% |
| 208 | P ratio<1 | 164.64 | -11.56% | 0.45% |
| 209 | P ratio>1 | 69.78 | +0.38% | 0.25% |
| 210 | P ratio<1 | 203.44 | -12.84% | 0.63% |

### 1.6 Identification, selection and gate (declared before timing)

- Both variants are refitted on all Stream-K ID rows (phase-2 30 + new retained), anchored arm,
  soft-L1 on (pred_log - meas_log)/sqrt(floor^2 + 0.01^2), bounds t_fixed (0, 9), sk_fixed
  (-2, 10), sk_tile (-1, 5), sat_rho (0.05, 1), fix_gamma (0, 2), split_us (0, 20), eta_dram
  (0.2, 1), three declared starts. LOPO = refit without the left-out problem (each cell is its
  own problem).
- **Selection for E:** the variant with the lower pooled LOPO median |log| on all ID rows (tie:
  A). **Gate** (`notes/graph-mag-2.md` 1.4): a stratum W / P / C / S is priced iff the selected
  variant's LOPO median |log| on that stratum's ID rows is below zero's on the same rows. The
  GSU-incumbent strata S4/S4w (graph_core's own strata, "G" here) have no Stream-K ID data and
  abstain.
- ws_probe_us stays at its prior 0 (no ID data cover stealing; the p3 rule).
- **Admissible rows (reviewer R14, applied before E was scored).** The primary fit, LOPO, A/B
  choice and gate use only the rows with validation PASS on both arms: 30 of the 40 retained
  (W 6, P 8 of which 3 new, C 3, S 13 of which 6 new). The same estimator, bounds, starts,
  LOPO, gate and declared A/B rule as the first run; nothing else changed. The first run on
  all 40 retained rows is the **protocol replay** (`graph/graph-mag2-sk-constants.json`,
  f2a9605eb73 E freeze).
- **Two-arm floor sensitivity (reviewers R10, R14).** The fit's floor is the legacy max(1%,
  A/A null). The sensitivity drops admissible rows whose two-arm floor max(1%, A/A null, edit
  null) exceeds 5% (121: 6.69%, 130: 5.86%) and repeats fit, choice and gate on 28 rows. Its
  E prices are frozen in the primary file's `sens_*` columns.

## 2. Results

### 2.1 Frozen test on the new cells (scored against zero, no refit) [F]

Anchored arm at the measured T_base; the frozen record's constants (design, phase-2 data only).
Primary score: the nine admissible (pass/pass) new cells; the ten-cell score (with 210) is the
protocol replay.

| cell | measured | A (frozen) | B (frozen) | phase-2 model |
|---|---|---|---|---|
| 201 S | -21.39 | +14.29 | -45.01 | -26.03 |
| 202 S | -30.88 | +40.16 | -59.16 | -42.31 |
| 203 S | -43.93 | +6.94 | -63.88 | -42.79 |
| 204 S | -66.44 | -13.23 | -83.21 | -74.26 |
| 205 S | -77.23 | -43.34 | -86.38 | -74.68 |
| 206 S | -25.06 | -4.21 | -36.14 | -66.53 |
| 207 P | +2.68 | -7.31 | -9.34 | +18.94 |
| 208 P | -11.56 | -20.91 | -25.31 | -15.33 |
| 209 P | +0.38 | +0.16 | +1.02 | +46.05 |
| 210 P (replay only) | -12.84 | -18.48 | -21.99 | -5.42 |

| median abs(log) | n | zero | A anchored | B anchored | phase-2 anchored | A / B / phase-2 structure arm |
|---|---|---|---|---|---|---|
| **pass/pass all** | 9 | 0.2885 | 0.3743 (sign 4/8) | 0.3573 (7/8) | **0.1470** (8/8) | 0.5628 / 0.4309 / 0.2594 |
| pass/pass S | 6 | 0.4739 | 0.6763 | 0.4767 | **0.1435** | 1.0861 / 0.6885 / 0.4927 |
| pass/pass P | 3 | **0.0264** | 0.1024 | 0.1245 | 0.1470 | 0.0900 / 0.1265 / 0.0449 |
| replay all | 10 | 0.2646 | 0.3099 (5/9) | 0.2631 (8/9) | **0.1266** (9/9) | 0.4981 / 0.4233 / 0.1667 |
| replay P | 4 | 0.0746 | 0.0846 | 0.1177 | 0.1144 | 0.0712 / 0.1189 / **0.0595** |

**The frozen test fails for both edit variants** (pass/pass and replay alike). A (split_us 7.2
us per proxy level from the big phase-2 S cells) prices the small k-splits as slowdowns; they
are 21-77% faster. B (t_fixed 0 from the same data) calls all of T_base path-scaled work and
over-predicts the gains. The unchanged phase-2 model ranks first on S (sign 6/6) because, at
these sizes, both arms run fewer workgroups than the saturation point and the 1/f path ratio
is nearly realized. On the three admissible P cells no arm beats zero.

### 2.2 Identification on Stream-K ID data only [F]

**Primary: the 30 pass/pass rows** (`graph/graph-mag2-sk-constants-passpass.json`, sha256
b78811f52e94f396b5ffbd0e2f0ee842fc4e86c1f3e43aba5feeaa7d465070ae, commit 048df86e664).

| variant | t_fixed | sk_fixed | sk_tile | sat_rho | fix_gamma | split_us | eta_dram | pooled LOPO | in-sample |
|---|---|---|---|---|---|---|---|---|---|
| **A (selected)** | 7.499 | 0.114 | 0.410 | 0.291 | 0.145 | 0.285 | off | **0.0392** | 0.0180 |
| B | 2.718 | -0.350 | 1.025 | 0.595 | 0.343 | 1.514 | 0.684 | 0.0622 | 0.0268 |

Zero on the 30 rows: 0.0650; the unchanged phase-2 model: 0.1266. No full-data constant at a
bound. A's LOPO folds: t_fixed 4.09-8.26, sk_fixed -0.57-0.44, sk_tile 0.11-1.06, sat_rho
0.268-0.342, fix_gamma 0.118-0.175, split_us 0-1.31 (at its lower bound 0 when 204 is left
out). On the nine admissible new cells alone A's LOPO is 0.0619 (S 0.1096, P 0.0524) against
zero 0.2885 (S 0.4739, **P 0.0264**).

**Protocol replay: all 40 retained rows** (`graph/graph-mag2-sk-constants.json`, sha256
f8af43bf..., commit cadbe20211f).

| variant | t_fixed | sk_fixed | sk_tile | sat_rho | fix_gamma | split_us | eta_dram | pooled LOPO | in-sample |
|---|---|---|---|---|---|---|---|---|---|
| A (selected) | 8.133 | 0.511 | 0.047 | 0.291 | 0.158 | 0.135 | off | 0.0222 | 0.0158 |
| B | 4.349 | 0.622 | 0.029 | 0.472 | 0.295 | 1.166 | 0.684 | 0.0517 | 0.0261 |

Zero on the 40 rows 0.0595, the phase-2 model 0.0869. Excluding the ten non-pass/pass rows
moves sat_rho by less than 0.001, fix_gamma from 0.158 to 0.145, split_us from 0.135 to
0.285 us per proxy level, and sk_tile from 0.047 to 0.410 us; t_fixed is less well
determined (folds 4.1-8.3 against 7.2-8.9).

Provenance [F]: the pass/pass file's `inputs.this_tool` digest (efa79bd8...) is
`048df86e664:polymorphic-tensile/tools/graph_mag2_sk.py` with `CONST_PP_SHA` reset to None;
its `model_commit` (d49194d85d3) is the HEAD at fit time, before the fit code was committed.
A clean extract of 048df86e664 reproduces the file except those two fields, and both E freezes
byte for byte.

### 2.3 Gate (`notes/graph-mag-2.md` 1.4), selected variant A, LOPO by stratum [F]

Primary (pass/pass):

| stratum | ID rows (new) | zero | LOPO | in-sample | phase-2 model | decision |
|---|---|---|---|---|---|---|
| W (S0c, S2w) | 6 (0) | 0.0129 | 0.0256 | 0.0247 | 0.0038 | abstain |
| P (S2) | 8 (3) | 0.0457 | 0.0189 | 0.0138 | 0.1529 | **priced** |
| C (S0b, S0a) | 3 (0) | 0.0413 | 0.0196 | 0.0071 | 0.0075 | **priced** |
| S (S1) | 13 (6) | 0.4297 | 0.2003 | 0.1667 | 0.3979 | **priced** |
| G (S4, S4w) | 0 | | | | | abstain (no ID data) |

B for reference (not selected): W 0.0362, P 0.0999 (would abstain), C 0.0103, S 0.0819.

Protocol replay (all retained, f2a9605eb73's basis): W 10 (0) zero 0.0073 LOPO 0.0148
abstain; P 14 (4) 0.0696 / 0.0219 priced; C 3 (0) 0.0413 / 0.0163 priced; S 13 (6) 0.4297 /
0.1679 priced; G abstain. The gate decisions are the same under both.

### 2.4 E freezes [F]

| freeze | role | sha256 | commit | priced (gfx942 / gfx950) |
|---|---|---|---|---|
| `graph/eval/graph-mag2-sk-e-predictions-passpass.csv` | **primary** (R14) | 157638f5ef3cca9dbad82fcff11484d6ac0910ce8e5e66f4b9c962df82f9544f | 048df86e664 | C 2, P 3, S 3 / C 7, S 2 |
| `graph/eval/graph-mag2-sk-e-predictions.csv` | protocol replay | 44fe51c55cc166f97a994875bf83d0e5766c2d5669f8a8914ec0d92ce5035291 | f2a9605eb73 | C 2, P 3, S 3 / C 7, S 2 |

Both cover every streamk+ws row of E (52: gfx942 27, gfx950 25): anchored and structure
arms, ungated and gated, the unchanged phase-2 model's anchored price, and each row's solution
label, macro key, host and gate strata. Abstain: gfx942 W 9, G 10; gfx950 W 6, G 10. Refused: 0.
Inputs: the measurement rows' configuration and anchor (base_us; the A anchor for composed
stealing rows); meas_pct, meas_min_pct, noise_pct, noise_kind and note are blanked before
pricing. gfx950 rows use the gfx942-identified constants with gfx950's slots (256) and tier
table (transfer). The primary file adds the two-arm sensitivity's prices and gate (`sens_*`).

- **Primary against replay** (`graph_mag2_sk.py compare-replay`): no gate decision changes;
  the gated price changes on 14 rows, all 14 priced nonzero rows (largest change 1.28 pp
  anchored, 4.34 pp structure arm); the other 3 priced rows (two degraded C, one composed P
  stealing row with ws_probe_us 0) price 0 in both. The ungated prices change on 47 rows; the
  other 5 price 0 in both.
- The three codex-ws K12 rows (fp8 128x128x640, an explicit work-queue grid of 64 workers, four
  parts per tile) carry the label P by the predeclared rule for explicit queue arms ("W when
  whole, else P"); structurally they are k-splits. Under the primary fit P and S are both
  priced, so no gated price depends on that label (under the sensitivity P abstains, see 2.5).
- **Reproducibility [F].** Re-running `e-freeze` and `e-freeze-pp` on a clean extract of
  048df86e664 reproduces both E files byte for byte (the session's uncommitted graph_core
  edits of other mechanisms play no part).
- The edit record `graph/edits/graph-mag2-sk-split-chain-saturation.json` (schema 2) carries
  the ops, touched nodes and edges, the proxies and their sources, regime, graph path, the
  admissibility rule, the frozen predictions, both identifications (primary and replay), the
  sensitivity, both E files (digests, commits, counts, the primary-vs-replay comparison), the
  R14 forecast's digest and each new cell's validation, proxy geometry, frozen predictions and
  measured delta.

### 2.5 Two-arm floor sensitivity (reviewers R10, R14) [F]

Drop the admissible rows whose max(1%, A/A null, edit null) > 5%: 121 (C, 6.69%) and 130 (S,
5.86%); 28 rows remain (W 6, P 8, C 2, S 12). Same estimator, LOPO, rule and gate.

| variant | t_fixed | sk_fixed | sk_tile | sat_rho | fix_gamma | split_us | eta_dram | pooled LOPO |
|---|---|---|---|---|---|---|---|---|
| A | 7.559 | -0.158 | 0.576 | 0.275 | 0.128 | 0.169 | off | 0.0463 |
| **B (selected)** | 2.723 | -0.183 | 0.811 | 0.479 | 0.265 | 1.587 | 0.687 | **0.0397** |

Zero 0.0646. Gate with B: W 0.0332 vs 0.0129 abstain; **P 0.0464 vs 0.0457 abstain**; C (2
rows) 0.0054 vs 0.0280 priced; S 0.0761 vs 0.4193 priced. **The A/B choice is not robust to
the two-arm floor**: dropping two of 30 rows flips it, and P then abstains. In E (the `sens_*`
columns) the two nonzero gfx942 P rows go from -39.75% to 0, the gfx950 S rows from -8.37% to
-34.84%, the gfx942 S rows from -39.12 / -18.68 / +5.83% to -41.95 / -22.10 / +8.37%, and the C
rows rise by 0.8-1.9 pp. The primary freeze is the declared rule on the admissible rows; the
sensitivity is disclosed and frozen, not chosen.

### 2.6 R14 [D]: forecast-only geometry check (predeclared in d6954fb6253, then computed)

Declared before computing (`R14D_DECL`): at frozen parameters (no refit, no score), replace
`segs` by the peak tile segments of the launch partition and, independently, the traffic by
8 x MT0 x MT1 bytes per transfer discrepancy; report the change in pp of the anchored and
structure-arm prices of the ten new cells, per-tile mapping where its rule applies
('pertile') or never ('global'). Disclosure: reviewer R17 had published the design-A/B
numbers before the declaration; they are reproduced exactly (A +3.287573 pp, B +5.800502 pp,
both 201 structure arm, per tile). `graph/eval/graph-mag2-sk-r14-forecast.json` (sha256
1d21d9630955c5495dc9b00f42036f5f08445256ce4fd3834be0dedb1df48a2e).

Changes in pp, both corrections together, anchored / structure arm:

| cell | dsegs (per tile / global) | design A | design B | replay A | **primary A** | sensitivity B |
|---|---|---|---|---|---|---|
| 201 S | -1 / 0 | +2.36 / +3.29 | +1.41 / +5.80 | -0.25 / -0.37 | **-2.17 / -3.39** | -4.29 / -11.11 |
| 202 S | -1 / 0 | +2.18 / +2.77 | +1.30 / +3.74 | -0.23 / -0.31 | -2.01 / -2.81 | -3.97 / -8.26 |
| 206 S | -1 / 0 | +0.95 / +1.27 | +0.56 / +1.02 | -0.10 / -0.14 | -0.87 / -1.22 | -1.72 / -2.81 |
| 207 P | -1 / -1 | +0.90 / +2.30 | +0.53 / +2.56 | -0.09 / -0.25 | -0.82 / -2.29 | -1.63 / -6.19 |
| 208 P | -1 / -1 | +0.27 / +0.69 | +0.16 / +0.48 | -0.03 / -0.07 | -0.25 / -0.65 | -0.49 / -1.40 |
| 209 P | -1 / -1 | +0.64 / +1.78 | +0.38 / +1.65 | -0.07 / -0.19 | -0.59 / -1.74 | -1.16 / -4.31 |
| 210 P | -1 / -1 | +0.22 / +0.61 | +0.13 / +0.41 | -0.02 / -0.07 | -0.20 / -0.57 | -0.40 / -1.21 |
| 204 S | 0 | 0 / +0.024 | 0 | 0 / +0.025 | 0 / +0.026 | 0 |
| 205 S | 0 | 0 / +0.049 | 0 | 0 / +0.052 | 0 / +0.055 | 0 |
| 203 S | 0 | 0 | 0 | 0 | 0 | 0 |

(201, 202 and 206 per tile; under the global mapping they do not change, since their extra
bytes meet a nonbinding floor and their peak stays 2.) The transfer correction alone moves only
204 and 205, by at most 0.055 pp; everything else is the segment term, 100 x sk_tile_us x
(peak - proxy) / t_base, whose sign follows sk_tile_us (negative in the design fits, positive
in the identified ones). For the primary constants the largest change, -2.17 pp anchored on
201, is small beside the measured effects (-77% to +3%) and beside A's LOPO errors on 202 and
206 (15 pp each), but comparable to its LOPO error on 201 (1.7 pp). Forecast only: it changed
no price, gate, choice or score, and no launch mapping was measured.

## 3. Verdict

- **Pre-registered test: negative** (unchanged by R14). With constants identified on the
  phase-2 cells only, A is worse than zero on the nine admissible new cells (0.374 vs 0.289)
  and so is B (0.357); the unchanged phase-2 model is best (0.147). The big phase-2 S cells
  (66-516 us) could not separate a per-split chain cost (A) or the fixed latency (B) from the
  device ceiling, and the design constants they gave did not transfer to small k-splits
  (19-68 us).
- **Mechanism, after identification on the admissible ID data.** Per-wave device saturation is
  the dominant correction for both P and S: beyond ~29% of the device's workgroup slots (~88 of
  304) in flight, per-CU iteration time grows as 1/n (sat_rho 0.291; folds 0.27-0.34). The
  partial-tile fixup costs ~15% of its mainloop-byte equivalence (fix_gamma 0.145). **The
  per-split cost is small**: 0.28 us per unit of the proxy depth ceil(log2 f) (folds 0-1.3);
  phase 1-2's S over-prediction came from saturation of the shared path, not from the fixup
  chain. That statement is about the proxy (1.2, R14): the decoded chain of these `_SKFTR0_`
  kernels is f-1 serial steps, and which part is exposed is not measured.
- **Against zero on admissible ID data (LOPO):** P 0.019 vs 0.046, S 0.200 vs 0.430, C 0.020
  vs 0.041; W loses (0.026 vs 0.013). In-regime evidence only: a LOPO fold keeps the left-out
  cell's kernel and neighbours in training, and 2.1 shows a regime shift (big to small S cells)
  defeating a model that LOPO on the old regime favoured. On the three admissible new P cells
  A's LOPO (0.052) is worse than zero (0.026); P is priced on the pooled eight P rows.
- **Fragility (2.5).** Dropping the two rows with a two-arm floor above 5% selects B, whose
  DRAM first-touch floor (0.69 of DRAM peak) and larger split cost (1.6 us per proxy level)
  carry part of what A attributes to saturation, and P abstains. Over the six fits (A and B
  on the replay, primary and sensitivity rows) S is always priced and W always abstains; P is
  priced by every A fit and by no B fit, so P's pricing is the A/B choice; C is priced by every
  selected fit (it abstains only under the unselected sensitivity A, 2 rows). The E score is
  the parent's; the primary freeze is the declared rule on the admissible rows.
- **[H] Known misfit.** One device sat_rho cannot cover per-kernel bandwidth demand: K11's two
  large S cells (128, 129) stay off by 0.3-0.4 in log. A structural sat_rho from each kernel's
  bytes per iteration and the anchor's per-iteration time (1.3 [D]: K19 ~0.2, K11 ~0.6) is the
  next edit, to be frozen and tested on new cells first.

## 4. Open issues

- No Stream-K ID data for the GSU-incumbent strata S4/S4w: 20 of E's 52 Stream-K rows abstain.
  K8 and K26 (auto-GSU incumbents) at tiles < CU would give such cells.
- W abstains: the whole-tile effects (-3.6% to +0.4%) are below what the overhead terms
  resolve against zero; only 6 W rows pass validation on both arms.
- The proxy geometry (1.2.1) is in every price, E included; the launch mapping (per tile or
  global) was not captured, and the decoded fixup chain is linear. A captured launch packet per
  cell, or a decoded per-tile flag, would replace the proxies; until then 2.6 bounds the effect
  on the ID cells only.
- The validation of large cells: skipped(size) cells are geometry only. A pass/pass probe at a
  larger --max-validate (or a sampled check) would readmit them.
- gfx950 prices are a transfer of gfx942 constants (no gfx950 Stream-K ID data).
- graph_core.py changes during this session (other mechanisms): this tool records its hash at
  each freeze and checks by content (every frozen structural field reproduced), and
  `selftest` re-proves that the neutral edits are graph_core's price.

## 5. Commits

| commit | what |
|---|---|
| 3ad736bf4c1 | new ID set (10 cells, probe 10/10), tool, FROZEN predictions of edits A/B and of the phase-2 model (before timing) |
| cadbe20211f | timing reduced (10/10), raw manifest, identification, LOPO, gate (`graph/graph-mag2-sk-constants.json`; the replay) |
| f2a9605eb73 | E freeze, protocol replay: `graph/eval/graph-mag2-sk-e-predictions.csv` + sidecar (before any scoring) |
| bf363edd51e | notes and the graph edit record (schema 1) |
| 048df86e664 | reviewer R14: pass/pass refit (`graph/graph-mag2-sk-constants-passpass.json`) and the PRIMARY E freeze `graph/eval/graph-mag2-sk-e-predictions-passpass.csv` + sidecar (before any scoring) |
| d6954fb6253 | reviewer R14 [D]: the forecast-only check declared (not computed) |
| (this note) | the forecast's result, these notes and the edit record (schema 2) |

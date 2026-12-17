# graph-mag-2 M3: Stream-K per-split cost (S) and partial-tile path ratio (P) on MI300X

Session graph-mag-2, deliverable 2, mechanism (3). Owner: the M3 worker of the session. The
protocol of the session is `notes/graph-mag-2.md` section 1 (E, arms, gate, metrics); this note
is its section-5 evidence. Tool: `tools/graph_mag2_sk.py` (wraps `graph_core.streamk_structure`;
graph_core is not edited here). Labels: [F] fact measured or read from code, [D] design
analysis on data used to shape the model (phase-2 cells), [H] hypothesis.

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
  cell) is finished by a reduction chain of depth ceil(log2 f): the tile owner waits on its
  f-1 partials (tree levels, or the barrier of the parallel reduction), each level a partial
  write, flag and read across XCDs. Price: `split_us` per level, added to t_sk. Depth 0 when
  grid <= tiles.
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

| cell | kernel | M x N x K | stratum | declared | tiles | iters | grid | segs | path ratio |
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
  skSplit 12 and 8 on 204 and 205). As in phase 2 (`notes/graph-mag-sk.md` 1.4 correction), the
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

## 2. Results

### 2.1 Frozen test on the new cells (scored against zero, no refit) [F]

Anchored arm at the measured T_base; the frozen record's constants (design, phase-2 data only).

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
| 210 P | -12.84 | -18.48 | -21.99 | -5.42 |

| median abs(log) | n | zero | A anchored | B anchored | phase-2 anchored | A / B / phase-2 structure arm |
|---|---|---|---|---|---|---|
| all | 10 | 0.2646 | 0.3099 (sign 5/9) | 0.2631 (8/9) | **0.1266** (9/9) | 0.4981 / 0.4233 / 0.1667 |
| S | 6 | 0.4739 | 0.6763 | 0.4767 | **0.1435** | 1.0861 / 0.6885 / 0.4927 |
| P | 4 | 0.0746 | 0.0846 | 0.1177 | 0.1144 | 0.0712 / 0.1189 / **0.0595** |

**The frozen test fails for both edit variants.** A (split_us 7.2 us per level from the big
phase-2 S cells) prices the small k-splits as slowdowns; they are 21-77% faster. B (t_fixed 0
from the same data) calls all of T_base path-scaled work and over-predicts the gains. The
unchanged phase-2 model ranks first on S (sign 6/6) because, at these sizes, both arms run
fewer workgroups than the saturation point and the 1/f path ratio is nearly realized. On P no
anchored arm beats zero on four cells (the phase-2 structure arm does, 0.060 vs 0.075).

### 2.2 Identification on Stream-K ID data only (phase 2 30 + new 10 = 40 problems) [F]

| variant | t_fixed | sk_fixed | sk_tile | sat_rho | fix_gamma | split_us | eta_dram | pooled LOPO | in-sample |
|---|---|---|---|---|---|---|---|---|---|
| **A (selected)** | 8.133 | 0.511 | 0.047 | 0.291 | 0.158 | 0.135 | off | **0.0222** | 0.0158 |
| B | 4.349 | 0.622 | 0.029 | 0.472 | 0.295 | 1.166 | 0.684 | 0.0517 | 0.0261 |

Zero on the 40 rows: 0.0595; the unchanged phase-2 model: 0.0869. A's LOPO folds: sat_rho
0.281-0.299, fix_gamma 0.147-0.172, t_fixed 7.24-8.89, sk_fixed 0.23-0.92, sk_tile -0.38-0.34,
split_us 0-0.32 (at its lower bound 0 when 204, 205 or 206 is left out). No full-data constant
at a bound. On the new cells alone A's LOPO is 0.0572 (S 0.1139, P 0.0383) against zero 0.2646
and the phase-2 model 0.1266.

### 2.3 Gate (`notes/graph-mag-2.md` 1.4), selected variant A, LOPO by stratum [F]

| stratum | ID rows (new) | zero | LOPO | in-sample | phase-2 model | decision |
|---|---|---|---|---|---|---|
| W (S0c, S2w) | 10 (0) | 0.0073 | 0.0148 | 0.0142 | 0.0086 | abstain |
| P (S2) | 14 (4) | 0.0696 | 0.0219 | 0.0186 | 0.1098 | **priced** |
| C (S0b, S0a) | 3 (0) | 0.0413 | 0.0163 | 0.0049 | 0.0075 | **priced** |
| S (S1) | 13 (6) | 0.4297 | 0.1679 | 0.1537 | 0.3979 | **priced** |
| G (S4, S4w) | 0 | | | | | abstain (no ID data) |

Record: `graph/graph-mag2-sk-constants.json` (sha256
f8af43bf9200e4d3c5e9d2602d5985f4f549de59169893120590d70b7debf4a3, commit cadbe20211f): both
variants, every fold, every row's fit and LOPO price.

### 2.4 E freeze [F]

`graph/eval/graph-mag2-sk-e-predictions.csv` (+ `.sha256`), sha256
44fe51c55cc166f97a994875bf83d0e5766c2d5669f8a8914ec0d92ce5035291, commit f2a9605eb73, before
any scoring. Every streamk+ws row of E (52: gfx942 27, gfx950 25), anchored and structure arms,
ungated and gated, the unchanged phase-2 model's anchored price alongside, and each row's
solution label, macro key, host and gate strata. Inputs: the measurement rows' configuration
and anchor (base_us; the A anchor for composed stealing rows); meas_pct, meas_min_pct,
noise_pct, noise_kind and note are blanked before pricing, and no measured edit value of an E
row was read by this worker. gfx950 rows use the gfx942-identified constants with gfx950's
slots (256) and tier table (transfer).

| arch | priced | abstain | refused |
|---|---|---|---|
| gfx942 | 8 (C 2, P 3, S 3) | 19 (W 9, G 10) | 0 |
| gfx950 | 9 (C 7, S 2) | 16 (W 6, G 10) | 0 |

- The three codex-ws K12 rows (fp8 128x128x640, an explicit work-queue grid of 64 workers, four
  parts per tile) carry the label P by the predeclared rule for explicit queue arms ("W when
  whole, else P"); structurally they are k-splits. P and S are both priced, so no gated price
  depends on that label. The composed stealing row among them prices 0 (ws_probe_us at its
  prior 0).
- **Reproducibility [F].** Re-running `e-freeze` on a clean extract of the committed tree
  reproduces the E file byte for byte (the session's uncommitted graph_core edits of other
  mechanisms play no part), and the structure-arm prices recomputed at test time equal the
  frozen file's for all ten new cells (the anchored arm is the frozen rule at the measured
  T_base).
- The edit record `graph/edits/graph-mag2-sk-split-chain-saturation.json` carries the ops,
  touched nodes and edges, regime, graph path, both freezes (commits, digests), each new cell's
  frozen predictions and measured delta, the identification and gate, and the E file's digest
  and counts.

## 3. Verdict

- **Pre-registered test: negative.** With constants identified on the phase-2 cells only, edit
  variant A is worse than zero on the new cells (0.310 vs 0.265) and B ties it (0.263); the
  unchanged phase-2 model is best (0.127). The big phase-2 S cells (66-516 us) could not
  separate a per-split chain cost (A) or the fixed latency (B) from the device ceiling, and the
  design constants they gave did not transfer to small k-splits (19-68 us).
- **Mechanism, after identification on all ID data.** Per-wave device saturation is the
  dominant correction for both P and S: beyond ~29% of the device's workgroup slots (~88 of 304)
  in flight, per-CU iteration time grows as 1/n (sat_rho 0.291, stable to +-0.01 over 40 LOPO
  folds). The partial-tile fixup costs ~16% of its mainloop-byte equivalence (fix_gamma 0.158).
  **The per-split chain cost is small**: 0.13 us per reduction level (folds 0-0.32), so phase
  1-2's S over-prediction came from saturation of the shared path, not from the fixup chain.
  t_fixed is identified inside its bounds for the first time (8.1 us; phase 2 left it at the
  bound).
- **Against zero on ID data (LOPO):** P 0.022 vs 0.070, S 0.168 vs 0.430, C 0.016 vs 0.041;
  W loses (0.015 vs 0.007). This is in-regime evidence: a LOPO fold keeps the left-out cell's
  kernel and neighbours in training, and section 2.1 shows a regime shift (big to small S
  cells) defeating a model that LOPO on the old regime favoured (A's phase-2 LOPO on S was
  0.33 vs zero 0.43). E's priced S rows are small k-splits, the regime the new cells added; its
  W and GSU-incumbent rows abstain. The E score is the parent's.
- **[H] Known misfit.** One device sat_rho cannot cover per-kernel bandwidth demand: K11's two
  large S cells (128: model +0.6% vs -33.6%; 129: -9.4% vs -45.1%) stay off by 0.3-0.4 in log.
  A structural sat_rho from each kernel's bytes per iteration and the anchor's per-iteration time
  (1.3 [D]: K19 ~0.2, K11 ~0.6) is the next edit, to be frozen and tested on new cells first.

## 4. Open issues

- No Stream-K ID data for the GSU-incumbent strata S4/S4w: 20 of E's 52 Stream-K rows abstain.
  K8 and K26 (auto-GSU incumbents) at tiles < CU would give such cells.
- W abstains: the whole-tile effects (-3.6% to +0.4%) are below what the overhead terms
  resolve against zero.
- gfx950 prices are a transfer of gfx942 constants (no gfx950 Stream-K ID data).
- graph_core.py changes during this session (other mechanisms): this tool records its hash at
  each freeze and checks by content (every frozen structural field reproduced), and
  `selftest` re-proves that the neutral edits are graph_core's price.

## 5. Commits

| commit | what |
|---|---|
| 3ad736bf4c1 | new ID set (10 cells, probe 10/10), tool, FROZEN predictions of edits A/B and of the phase-2 model (before timing) |
| cadbe20211f | timing reduced (10/10), raw manifest, identification, LOPO, gate (`graph/graph-mag2-sk-constants.json`) |
| f2a9605eb73 | E freeze: `graph/eval/graph-mag2-sk-e-predictions.csv` + sidecar (before any scoring) |
| (this note) | notes and the graph edit record |

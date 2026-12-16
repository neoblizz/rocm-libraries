# graph-mag: graph-core phase 2, magnitude identification and held-out pricing

Session pt/graph-mag, 2026-12-16. Spec: `orchestration/specs/graph-mag.md` (deliverables 1-5).
Phase 1 is `notes/graph-core.md`; its section 11, step 5 is the experiment this session runs.

Labels follow the repo convention: **[F]** fact (read from code or derived exactly), **[M]**
measured (by this session unless another is cited), **[H]** hypothesis. Paths are relative to
`polymorphic-tensile/`.

## 1. Predeclared protocol (committed before any measurement of this session)

Everything in this section is fixed in the commit that adds it. The probe phase (1.3) reads
launch configuration only; the timing phase (1.4) starts only after the frozen predictions of
1.5 are committed. Nothing below is changed after the timing data exist; any later analysis is
labelled post hoc.

### 1.1 Why

[F] In phase 1 the su_removal LOCO fold priced channel camping with its priors, because purging
same-problem rows removed every non-Stream-K training row (`notes/graph-core.md` 7.6). Held out,
the graph lost to zero on magnitude (pooled median |log| 0.0312 structure / 0.0309 anchored
against 0.0257; su_removal 0.0295 against 0.0246), while in sample it won (su_removal 0.0217
against 0.0246). Whether camping magnitude transfers can only be decided with the camping
constants identified on problems disjoint from every evaluated one.

### 1.2 The identification set

- `data/graph_mag_idset_gfx1201.csv`, written by `tools/graph_mag_design.py` (`--check`
  re-derives it byte for byte). 108 cells on 76 problems (M, N, K), TN, batch 1, gfx1201.
- **Disjoint, fail-closed:** no ID problem (M, N, K) and no ID weight shape (M, K) occurs in any
  of the 61 csv files under `data/`, `bench/` and `graph/` that carry M/N/K-like columns
  (1029 problems, 398 weight shapes; `graph/measurements.csv`, i.e. every evaluation menu,
  included). An ID cell never shares its streamed weight panel with an evaluated cell.
- 16 public weight shapes not used elsewhere in the project (Qwen2.5 1.5B/14B/32B, Phi-2,
  Llama-3.2 3B, Gemma-2 9B, Llama-2 7B, Mistral-Nemo, StarCoder2 15B, Yi 34B, one synthetic
  square), K from 1536 to 27648, so K x bpe mod the 4096 B channel period takes 1, 2, 4 and 8
  row phases.
- Bands from `graph_core.regime` (public-peak roofline; nothing measured):

| rho band x token band | cells |
|---|---:|
| memory, t16 | 29 |
| memory, t64 | 4 |
| memory, t128 | 29 |
| transition, t128 (N 224) | 16 |
| transition, t512 (N 448) | 22 |
| compute, t2048 | 8 |

  K bands: K<2k 8, K2-4k 26, K4-8k 45, K>8k 29. Dtypes: f16 76, fp8 (f8/f8 -> f32) 18,
  bf16 8, bf8 (bf8/bf8 -> f32) 6.
- **Incumbent kernels only.** Each cell runs the heuristic top-1 under the OFF descriptor, i.e.
  the shipped gfx1201 library's pick on the baseline build (`~/pt-build/gfx1201/release`,
  `notes/baseline-gfx1201.md`), pinned for every arm. No other solution is ever launched.

### 1.3 Measurement

- Harness: `bench/gfx1201/uso_timing_harness.cpp` (session uso-fp8-r2), unchanged, compiled by
  `bench/gfx1201/build_uso_timing_harness.sh` into `~/pt-data/graph-mag/` (sha256 9c81300f3fbd...
  of the binary, e943c8b64402... of the source). Driver: `bench/gfx1201/graph_mag_id.sh`.
  Every process is one `orchestration/gpu-lock.sh` acquisition.
- The edit is USO = 1 on the matmul descriptor: the host clamp sets (StaggerU, stride shift,
  mapping) to 0 and nothing else (verified per cell from the probe, below). In graph terms it is
  `add_node(USO,mode=1)`, whose closure is SU 0, shift 0, mapping 0
  (`tools/graph_core.py` clamp:USO1->*), the su_removal family's edit.
- **Probe phase** (`--phase probe`, `TENSILE_DB=0x40`): one validated OFF and one ON launch per
  cell. Recorded: pinned index (must equal the OFF heuristic pick), kernel name, the resolved
  stagger triple OFF and ON, WGM, OCCUPANCY, GSU (low byte of internalArgs), grid. The full
  argument dump must differ only in the stagger (`args_only_stagger_differs`, the uso-fp8-r2
  check, including the GSU/flag bits). This is configuration, not performance.
- **Timing phase** (`--phase time`): two independent processes per cell (rep 0 walks the set in
  file order, rep 1 in reverse order, at a different time). Each: 15 rounds of
  OFF ON POL NUL NUL POL ON OFF, 10 ms blocks, 2 warm launches per block; `--mt-n-min 2^30`
  makes POL = OFF, so NUL and POL are both null arms.
- **Per-cell statistics.** Per round, an arm's time is the mean of its two blocks;
  on_r = ON/OFF - 1, nul_r = NUL/OFF - 1, pol_r = POL/OFF - 1. Per process, d_p = median_r on_r.
  The cell's delta is mean(d_0, d_1) in percent.
- **Noise floor, measured:** floor = max(median of |nul_r| over the 30 rounds of both
  processes, |d_0 - d_1| / sqrt(2)), in percent. It is a measured null/A-A floor in the sense of
  phase 1 (it enters within-one-floor counts).
- **Retention, fail-closed** (a dropped cell is listed with its reason and never fitted):
  both processes end in DONE with 15 rounds x 8 blocks; VALID pass for uso 0 and 1 in the probe
  and in both processes; SUPPORTED all 0; the pinned index equals the OFF heuristic pick and is
  the same in the probe and both processes, with the same kernel name; the probe has
  `args_only_stagger_differs` = 1 and the resolved OFF triple equals in both processes'
  validation dumps when present; per process |median nul_r| <= 1.0 % and |median pol_r| <= 1.0 %;
  the median block is not host-bound (host us per launch < 0.9 x GPU us per launch).

### 1.4 Graph inputs of an ID cell

- From the probe only: MT0, MT1, DepthU from the kernel name (`_MT<a>x<b>x<DU>_`), PGR from
  `_PGR<n>_`, SU / shift / mapping from the OFF triple; dtype, dtypeB and bpe_d from the stratum
  (fp8/bf8 output f32: bpe_d 4, as `graph_core_ingest.row_cell`).
- **Primary convention = the phase-1 ingest convention.** WGM, occupancy and GSU are NOT set,
  so the graph uses WGM 8, occupancy 1 and GSU 1, exactly as all 602 usable su_removal
  evaluation rows were priced (none of them carries occupancy or GSU; WGM is 8 or absent).
  Fitting and predicting with the same input convention is what makes the transfer test fair.
- **Secondary ("probe window") = deliverable 4, blind spot "window proxy vs real residency".**
  The same cells with WGM, occupancy (OCCUPANCY) and GSU set from the probe. Frozen and reported
  separately; it never replaces the primary.
- **GSU as launched, not as stored (added after the results; no price changes).** Every
  GSU this session uses is the launch word's (internalArgs & 0xFFFF), never the solution's
  stored GlobalSplitU:
  - [M] The launch word is G = 1 on all 108 ID cells (`data/graph_mag_probe_gfx1201.csv`:
    `gsu`, `iarg_low16_OFF`), so both conventions above price GSU 1.
  - [R] codex-review-3 R8 reads a stored GlobalSplitU of -1 (automatic) for 24 of the 108 ID
    incumbents. It resolves to 1 at launch.
  - [M] In the split set, pin 10514 (6144x64x10752) has a stored GSU of -1: its solution name
    carries `_GSUn1_`. Its base and uso1 launch words also carry G = 1 (internalArgs 2097153
    and 1, `data/graph_mag_split_probe_gfx1201.csv`); the split arms set G at run time.

  A graph input read from the solution name instead of the launch word would be wrong on these
  pins.

### 1.5 Frozen before timing: the phase-1 model on new problems

After the probe and BEFORE the timing phase, `tools/graph_mag_id.py freeze` writes
`graph/edits/graph-mag-id-frozen.json` (committed, sha256 recorded): the predicted delta of
`add_node(USO,mode=1)` on every probed cell under

- (a) the phase-1 calibration, `graph/constants-v2.json` (fitted on all 849 trainable rows),
- (b) the priors, `graph_core.PRIOR_CONSTANTS` (what the phase-1 su_removal fold used),

each with the primary and the probe-window inputs. For camping edits the anchored and
structure arms coincide (the camping term never reads a base time), so one price per cell.
Scored after timing against zero: median |log((100+p)/(100+m))|, Spearman, within one floor,
sign accuracy on resolved rows (|m| > max(1, 3 x floor)), per rho band and token band. This is
a blind test of the phase-1 model on problems it has never seen.

### 1.6 The identification fit

- `tools/graph_mag_id.py fit`: **only kappa_camp, rho0 and I0**, on the retained ID cells,
  primary convention. Every other constant stays at the phase-1 su_removal LOCO fold's value,
  which is its prior (kappa_reuse 0, kappa_local 0, pow2_alias 0, ...), so an ID price is the
  CHANNEL_CAMPING term alone and no constant fitted on an evaluated row enters it.
- Objective, bounds and starts are phase 1's (`tools/graph_core_eval.py`): soft-L1 (f_scale 1)
  on (pred - y) / sqrt(noise^2 + 0.01^2) with y = log(1 + delta/100) and noise = floor/100;
  kappa_camp in [0, 5], rho0 in [0.05, 50] and I0 in [1, 8192] (rho0 and I0 in log space);
  two starts (the priors, and ALT_START), the lower cost wins.
- Reported: the three values, at-bound flags, identification (rows and problems whose prediction
  moves under a 1e-3 step), and leave-one-problem-out (LOPO) predictions, holding out every
  dtype of one (M, N, K) at a time.
- A secondary fit with the probe-window inputs is reported as the blind-spot arm.

### 1.7 Held-out scoring on the existing evaluation (deliverable 2)

- Frame = phase 1's LOCO over case families on the 893 usable rows of `graph/measurements.csv`,
  with phase 1's purge (`graph_core_eval.prepare`, `purge`, `predict_row`, `metrics`).
- **Arm `id`** (anchored and structure, as phase 1): in every LOCO fold, kappa_camp, rho0 and
  I0 are PINNED to the ID fit and removed from the fitted list; every other constant is refit
  on the fold's purged training rows exactly as phase 1 does. For su_removal this is the camping
  term alone with the ID triple (its fold trains on Stream-K rows only, so kappa_reuse and
  pow2_alias stay at their priors 0).
- **Arm `id_gated`**: as `id`, but in a rho band that the ID set does not identify the
  CHANNEL_CAMPING term is cut (its dlog set to 0), and a row whose remaining price is 0
  (|dlog| <= 1e-6) is ABSTAINED: no price, scored as 0 in the pooled figures and excluded from
  the priced-subset figures. A rho band b is identified iff the ID set holds >= 6 problems in b
  AND the LOPO median |log error| of the graph on the ID rows of b is below the zero
  predictor's median |log| on the same rows. Decided from ID data only, before the evaluation is
  scored. Ranks are always reported from the ungated `id` prices.
- The evaluation predictions are written to `graph/eval/graph-mag-predictions.csv` with its
  sha256 and committed before they are scored (the `graph_core_freeze.py` pattern).
- Reported per family and pooled (rows, and problems weighted once): Spearman from `id`, median
  |log| of `id`, of `id_gated` (pooled, and on its priced subset against zero on the same rows),
  of zero, and phase 1's LOCO arms for reference; su_removal per rho band and token band.
- **Success criterion (spec):** pooled held-out median |log| below zero's, or honest per-band
  abstention that beats zero where it prices; pooled rho not below phase 1's (0.549 structure,
  0.552 anchored). Each arm is reported against it; none is selected after the fact.

### 1.8 What would count against the graph

- [H] If kappa_camp, rho0 and I0 identified on disjoint problems still lose to zero on
  su_removal, the camping magnitude is regime-local (or the form is wrong), and the graph
  reports rank only outside the identified bands. That is the honest outcome the spec allows.
- [H] If the ID fit lands near the phase-1 in-sample values (0.321, 1.414, 8192), the phase-1
  in-sample win (0.0217 against 0.0246 on su_removal) is close to what held-out identification
  can give; a much different triple means the in-sample fit absorbed problem-specific effects.

### 1.9 Amendments made during acquisition, before any timing file was parsed

Both follow codex-review-3 R4 (`origin/pt/codex-review-3:polymorphic-tensile/sessions/codex-review-3/STATUS.md`).
Neither depends on a timing result: the only timing numbers seen before them were the bring-up
smoke test of one cell (`id-f16-5120x16x5120`, rep 0), which is re-measured like every other cell.

**Timeline (corrected after codex-review-3 R12/R15; commit times and file headers) [F].** The ID
set was committed at 12:08:00 (`9cf188e1c55`) and the frozen phase-1 predictions at 12:13:04
(`d2d1e99a1d7`), both before any timing header. v1 timing headers span 12:13:14-12:18:17 (set
aside unparsed, A0). v2 timing headers span 12:21:32-12:42:07. So the amendments were made
**during acquisition**, not before it: driver v2 (A0) was in use from 12:21:32 and committed at
12:24:51 (`565becef833`); A1 was committed at 12:31:03 (`00eec6548bf`) and section 1.10 at
12:33:25 (`f827f3b0c6a`), both while v2 timing was running. The parsed outputs were committed at
12:43:00 (`1cd187f13c2`), after the last header. My record is that no timing file was parsed
before 12:43; git shows publication order only, not when a file was read.

- **A0, measurement driver v2** (`bench/gfx1201/graph_mag_id.sh`, tag `graph_mag_id.sh/2`). The v1
  driver resumed on any file whose last line began with DONE, waited once (20 s) on a busy GPU and
  ignored the harness exit status. v2: the busy check runs inside the gpu-lock hold and refuses
  the cell after `--busy-wait-s`; each process is bound by a `PROV` line (sha256 of the harness,
  libhipblaslt, libtensilelite-host and the device-library tree it resolves); a configuration
  probe (TENSILE_DB=0x40) runs in the same lock hold just before each timing process and must
  reproduce the frozen probe row on every priced field (pin index, kernel name, MT, DU, PGR,
  stagger triples OFF/ON, WGM, occupancy, GSU, internal-args low 16 bits, grid,
  args-only-stagger-differs); every harness exit status is recorded and must be 0; a cell is
  resumed only from a terminal file. `tools/graph_mag_id.py cells` parses the exact frame
  (header = predeclared cell and arguments; BUSY none; PROV; HEUR; POLICY; SUPPORTED all 0;
  PIN; VALID uso=0 then uso=1 pass; CAL; 15 x 8 BLK in ABBA order; DONE; EXIT 0; stderr only
  the HIP signal-pool leak warning) and requires one PROV across all cells; `graph_mag_id.py
  selftest` checks that 26 single corruptions are refused. The v1 timing files (83 cells of
  process 0) were set aside unparsed (`~/pt-data/graph-mag/raw-v1-timing-unparsed/`); all timing
  comes from v2 (`~/pt-data/graph-mag/raw2/`).
- **Claim scope.** The harness validation compares 64 sampled outputs per arm with a CPU
  reference (`bench/gfx1201/uso_timing_harness.cpp:553-596`); it is a correctness guard, not a
  bitwise check. Nothing in this session's ID data supports a determinism claim; it is timing
  only.
- **A1, pinned fail-closed disjointness** (`tools/graph_mag_design.py`). v1 read the working
  tree and silently skipped unreadable rows and unknown column conventions (rows/cols/depth).
  v2 reads every csv under `polymorphic-tensile/` at the session base commit with git (file list
  and blobs pinned by `MANIFEST_SHA`), classifies each file (TRIPLE, PROBLEM, DERIVED, SHAPE,
  NO-IDENTITY), refuses any row it cannot resolve except two listed aggregate-row forms
  (`graph_edit_uso` POPULATION rows, `su0_decisions` rule rows), and checks problems in both
  axis orders and weights against both the (M, K) and (N, K) of every recorded problem;
  `--selftest` checks the refusals. Result: 1029 recorded problems (913 as unordered axis
  pairs), 490 weight pairs, 241 shape names in 185 files (63 TRIPLE, 1 PROBLEM, 8 DERIVED,
  25 SHAPE, 88 NO-IDENTITY). Every ID problem stays disjoint, in both axis orders. One ID
  weight does not: (3072, 8192) is the (N, K) of the gfx950 feature-enable cell
  1024 x 3072 x 8192 (`data/feature_enable_*_gfx950.csv`; not an evaluation row). Its four f16
  cells (`id-f16-3072x{16,128,224,448}x8192`) are removed from every ID statistic
  (`data/graph_mag_idset_amendments.csv`); they are still timed, and their files are not parsed.
  The ID set used below is 104 cells on 72 problems.

### 1.10 Declared secondary analyses (added after 1.1-1.8 during acquisition, before any timing file was parsed)

- **Kernel overlap (codex-review-3 R2).** Problem-disjoint is not kernel-disjoint: an ID cell can
  run the same incumbent kernel as evaluated cells. Report, for the retained ID cells, which
  incumbents (solution index; macro key = dtype, MT0, MT1, DU) also serve gfx1201 evaluation
  rows, and score the held-out arms additionally on the evaluation rows whose macro key matches
  NO retained ID incumbent (kernel-disjoint subset), against zero on the same rows. The primary
  scores of 1.7 stay primary; this subset is a transfer check, not a selection.
- **Identical support (codex-review-3 R4, scoring).** Every comparison with zero uses the same
  rows (and, problem-weighted, the same problems) for both; the abstaining arm is reported on
  all rows (abstentions scored 0) and on its priced subset against zero on that subset.

## 2. Results (deliverables 1 and 2)

All timing on the local gfx1201 workstation (RX 9070 XT, ROCm 7.2.0, hipBLASLt build
`~/pt-build/gfx1201/release` at PROV hipblaslt=f6710f9044e502b8, device library
e7b7c0a19a3442b1, harness 9c81300f3fbdfb3e), under gpu-lock, 2026-12-16 12:21-12:44 PST.

### 2.1 The identification set as measured [M]

- 216 timing processes (2 per cell, 108 cells) are terminal with `EXIT 0` (driver check). The 8
  processes of the 4 A1 cells are terminal but were **excluded before parsing**. The other 208
  (104 eligible cells) were parsed, each with a complete frame and a same-hold probe that
  reproduced the frozen probe row (`data/graph_mag_id_cells_gfx1201.csv`; independently
  replayed by codex-review-3 R12: 208 processes, 832 packets, 24,960 slots).
- 92 of the 104 eligible cells retained (67 problems): 12 failed the predeclared null bound
  (|median NUL| or |median POL| > 1% in one process).
- Retained: memory 51 (t16 24, t64 3, t128 24), transition 33, compute 8; f16 66, fp8 17,
  bf16 5, bf8 4.

### 2.2 Blind test: the phase-1 model on new problems (frozen in d2d1e99a1d7) [M]

`graph/eval/graph-mag-id-blind.json`. Median |log((100+p)/(100+m))| on the 92 cells.

**Replay point (codex-review-3 R5) [F].** `graph/edits/graph-mag-id-frozen.json:model_commit`
names `9cf188e1c55`, the parent, because the freeze ran before its own commit. That parent's
`tools/graph_core.py` lacks the `resident_wg` input, and replaying with it changes 28 calibrated
and 2 prior probe-window prices. The code that produced the freeze is the one the record pins
in `inputs.graph_core.sha256` (2c6d02f0d8fd7664...), i.e. `tools/graph_core.py` at
`d2d1e99a1d7`; replay there and all 432 prices reproduce exactly. The freeze is not altered.

| arm (frozen before timing) | rho | median abs log | zero | sign (resolved) |
|---|---:|---:|---:|---:|
| phase-1 calibration, primary window | 0.433 | 0.0245 | 0.0195 | 0.95 |
| phase-1 calibration, probe window | 0.430 | 0.0245 | 0.0195 | 0.95 |
| priors, primary window | 0.415 | 0.0329 | 0.0195 | 0.91 |

- The phase-1 model loses to zero on new problems. By band: memory 0.0402 vs zero 0.0359;
  transition 0.0120 vs 0.0133 (win); compute tie. By tokens: t16 0.0354 vs 0.0498 (win);
  t128 0.0450 vs 0.0196 (signed +0.022: it over-prices the stagger at 128 tokens).
- **Blind spot "window proxy vs real residency on WGP RDNA" (deliverable 4):** the probe window
  gives the same score as the 64-CU proxy. Its inputs are 32 WGP x the OCCUPANCY the library
  prints, with the WGM it prints: occupancy metadata, not an observed concurrency (codex-review-3
  R20). Across the 92 cells, 25 prices change and none moves by more than its cell's floor;
  the score differs only in the fourth decimal, transition band only. [M] On these kernels the
  proxy is not what limits the price. The edit is recorded
  (`graph/edits/graph-mag-id-frozen.json`, `pred_pct.*/probe`) and changes nothing measurable.

### 2.3 The identification fit (only kappa_camp, rho0, I0) [M]

`graph/graph-mag-constants.json` (primary window; the probe window gives the same triple):

| | kappa_camp | rho0 | I0 |
|---|---:|---:|---:|
| ID fit | 0.169 | 2.316 | 8192 (upper bound) |
| phase-1 in-sample (all families) | 0.321 | 1.414 | 8192 (upper bound) |
| phase-1 su_removal LOCO fold (priors) | 1.0 | 2.0 | 64 |

- Identification: kappa_camp moves 77 rows / 58 problems, rho0 61 / 48, I0 38 / 31. I0 sits at its
  upper bound again: the data prefer no phase-lock decay (sigma(I) ~ 1); its bound, not the data,
  fixes it. [F]
- In sample 0.0175, LOPO 0.0193 vs zero 0.0195 (rho 0.436). LOPO by band: memory 0.0249 vs zero
  0.0359; transition 0.0154 vs 0.0133; compute 0.0036 vs 0.0035. By tokens: t16 0.0244 vs 0.0498;
  t128 0.0217 vs 0.0196.
- **The pooled LOPO result is a tie, not a win (codex-review-3 R14) [M].** Over rows, LOPO minus
  zero is -0.000264. Per problem (each problem's mean |log|, median over the 67 problems), the
  difference of medians is +0.001756 (0.019946 vs 0.018191): a loss. The median paired gap is
  -0.000213. Deleting one problem flips the sign (reviewer). Only the memory band's LOPO win
  (0.0249 vs 0.0359, 32 problems) is clear of that.
- **Unrounded supplement (R14).** `graph/eval/graph-mag-lopo-supplement.json`
  (`tools/graph_mag_lopo_supp.py`) publishes every LOPO fold's constants and every row's
  in-sample and LOPO prediction at full precision. It refuses to write unless the published
  constants, rounded percentages and summaries reproduce exactly. It is a supplement, not a
  replacement freeze. Across the 67 folds, kappa_camp spans 0.144-0.180 and rho0 2.18-2.42, and
  I0 sits at its upper bound (8192) in all 67. The compute-band LOPO rho of 0.214 comes from the
  unrounded predictions. Two of them differ by 2.4e-5 pp, so the 4-decimal values published in
  the constants file give 0.132 instead. Treat that rho as a near-tie, not evidence.
- **Standard errors are local and nominal, not inferential (R11).**
  `graph/eval/graph-mag-identification.json` reports Fisher-information SEs at one point of a
  bounded, soft-L1 fit. They describe local curvature, not sampling uncertainty. With each
  problem weighted once, the log-I0 SE goes from 0.484 to 1.904 (reviewer). I0 is at its bound,
  and the identification step moves past it. Moving I0 inward by 1% changes no ID price by more
  than 0.003751 of the cell's floor (reviewer), so the bound does not drive any price. It also
  means I0 is not identified by these data, whatever the row counts in the first bullet say.
- **Gate (1.7):** memory identified (32 problems, LOPO beats zero); transition and compute NOT
  identified. The `id_gated` arm therefore prices camping only in the memory band.
- [H] The hypothesis of 1.8 is half confirmed: the triple is far from the phase-1 su_removal
  fold's priors (the fold over-priced camping 2-6x), and not equal to the in-sample values either
  (smaller kappa_camp, later knee).

### 2.4 Held-out pricing of the existing evaluation (frozen in 5f3004ab67b, then scored) [M]

`graph/eval/graph-mag-scoreboard.json` (`tools/graph_mag_eval.py score`). Phase 1's LOCO over
families and purge; kappa_camp, rho0 and I0 pinned to the ID fit of section 2.3 in every fold.

| family (LOCO) | n | rho id | rho p1 | id anch | id struct | id_gated | gated priced n | p1 anch | zero |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| su_removal | 602 | 0.613 | 0.589 | **0.0224** | 0.0224 | 0.0224 | 277 | 0.0295 | 0.0246 |
| column_mode | 135 | 0.589 | 0.521 | 0.0269 | 0.0269 | 0.0261 | 98 | 0.0260 | 0.0269 |
| layout_remap | 26 | 0.189 | 0.678 | 0.0135 | 0.0135 | 0.0135 | 21 | 0.0135 | 0.0133 |
| col_stagger_cap | 16 | — | 0.887 | 0.0120 | 0.0120 | 0.0120 | 0 | 0.0110 | 0.0120 |
| option_b | 12 | 0.699 | 0.598 | 0.2418 | 0.2523 | 0.2418 | 12 | 0.2333 | 0.3571 |
| streamk+ws | 61 | 0.549 | 0.512 | 0.0774 | 0.1011 | 0.0774 | 61 | 0.0774 | 0.0656 |
| kernel_substitution | 18 | 0.608 | 0.615 | 0.2250 | 0.2250 | 0.2250 | 17 | 0.1932 | 0.1396 |
| codegen_kring | 20 | -0.318 | -0.318 | 0.0109 | 0.0109 | 0.0112 | 2 | 0.0081 | 0.0112 |
| stride_shift | 3 | -0.866 | -0.866 | 0.0556 | 0.0556 | 0.0556 | 0 | 0.0556 | 0.0556 |
| **pooled (rows)** | 893 | 0.543 | 0.549 | **0.0233** | 0.0235 | 0.0235 | 488 | 0.0309 | 0.0257 |
| **pooled (problems, 208)** | | | | 0.0228 | 0.0229 | 0.0227 | | 0.0304 | 0.0225 |

(The rho p1 column is phase 1's LOCO structure arm. Phase 1's anchored arm had pooled rho 0.552.
The pooled row's 0.543 vs 0.549 compares this session's anchored arm with phase 1's structure
arm. That pairing is not like-for-like; see the success criterion below.)

- su_removal: the identified triple beats zero held out (0.0224 vs 0.0246) where phase 1 lost
  (0.0295); memory band 0.0480 vs zero 0.0845 (phase-1 LOCO 0.0923; phase-1 in-sample 0.0447);
  t16 0.0414 vs 0.1027; t128 0.0826 vs 0.1392; t64 0.0300 vs 0.0246 (loss).
- id_gated: priced on 488 rows, median |log| 0.0504 against zero's 0.0740 on the same rows;
  abstained on 405 (their price is left unset, the rank is the id arm's). **What "priced" means
  (codex-review-3 R15, recomputed here) [F]:** the gate covers only the camping terms, which it
  restricts to the memory band. A row is priced whenever any term prices it, so the 488 rows
  include 63 outside the memory band (47 transition and 16 compute; 33 column_mode and 28
  streamk+ws among them), and 134 of the 488 have a price of exactly 0. **Per problem, on its
  priced subset, the gated arm ties zero exactly: 0.043586 vs 0.043586 on 127 problems.** Its
  row-level advantage is not a problem-level one.
- **Success criterion, stated plainly (corrected after R15).** Pooled over rows the graph is below
  zero (0.0233 vs 0.0257), but the problem-cluster bootstrap interval includes 0 (2.5). Pooled
  over problems it **loses narrowly** (0.022758 vs 0.022456), so it is not a tie. Rank, like for
  like: anchored 0.54318 vs phase 1's anchored 0.55163, and structure 0.54068 vs phase 1's
  structure 0.54931. **Both arms fail** "rho not worse than 0.549". The abstention clause holds
  at row level (0.0504 vs 0.0740 where it prices) and ties per problem. The criterion is met
  only on pooled rows, not decisively, and is missed on rank and on problems.
- **Kernel overlap (1.10, declared during acquisition, before parsing).** 484 of the 893 rows
  share a kernel key with a retained ID cell:
  - 286 match both the macro key (dtype, MT0, MT1, DU) and the solution index, i.e. the same
    incumbent;
  - 198 match the macro key only. These are the same macro tile, **not identical kernels**
    (codex-review-3 R15, R16);
  - none match the solution index only.

  On those 484 rows the graph scores 0.0213 vs zero 0.0269 (rho 0.659). On the 409 rows with
  neither match it scores 0.0258 vs zero 0.0254 (rho 0.400); for su_removal alone there, 0.0221
  vs 0.0214. [F] The held-out win is carried by rows that share a kernel key with the ID set.
  Transfer to other kernels is not shown.

### 2.5 Post-hoc diagnostics (labelled; none changes a reported score)

- **Uncertainty.** A problem-cluster bootstrap, now fully specified (codex-review-3 R19;
  `graph_mag_eval.py bootstrap`, `graph/eval/graph-mag-bootstrap.json`):
  - problems in first-seen order of the frozen predictions file;
  - 2000 resamples with numpy `default_rng(20261216).integers(0, P, P)`;
  - id and zero errors paired on each draw;
  - linear percentiles.

  Result: pooled rows, id minus zero = -0.002388, 95% interval [-0.009715, +0.001412];
  problem-weighted +0.000301, [-0.002674, +0.002913]. These are the reviewer's independent
  endpoints exactly. They replace the earlier, unspecified, rounded endpoints (-0.0095 /
  +0.0014 and -0.0027 / +0.0032). Both intervals include 0. The pooled improvement is not
  decisive, and this describes the frozen panel, not a refit.
- **Why rank fell.** With the triple pinned, the layout_remap and col_stagger_cap folds fit
  kappa_reuse = 0 (phase 1: 0.014 with the triple free). col_stagger_cap then prices every row
  at exactly 0 (rho undefined), and layout_remap's PanelPitch/Strip rows flip from -0.6% (phase 1)
  to +0.3% against a measured -1..-11%. [H] Camping magnitude identified on stagger removal is
  edit-local: it does not carry the layout and cap edits. A post-hoc arm that uses the ID triple
  only for su_removal and phase 1's LOCO prices elsewhere scores 0.0239 / rho 0.566 / problems
  0.0227; it is a hypothesis for the next frozen test, not a result.
- **Where the graph still loses to zero:** streamk+ws (0.0774 vs 0.0656), kernel_substitution
  (0.2250 vs 0.1396), t64 su_removal. These are not camping terms (section 3).

### 2.6 Comparison with pt/codex-graph-2 (read after 5f3004ab67b)

`graph/eval/graph-mag-vs-codex-graph-2.json` (`tools/graph_mag_compare.py --peer-rev
11e61e57534`): codex-graph-2's predeclared common roster (sha256 0fba287a..., 349 rows), every
model on the same rows against the same canonical observation, joins failing closed.

| panel | n | zero | id anch | id_gated | peer prior | peer identified | peer interval |
|---|---:|---:|---:|---:|---:|---:|---:|
| historical indexed | 330 | 0.0210 | 0.0192 | **0.0178** | 0.0203 | 0.0189 | 0.0202 |
| ... problem-weighted (84) | | 0.0365 | **0.0311** | 0.0316 | 0.0313 | 0.0357 | 0.0357 |
| ... removal | 232 | 0.0153 | 0.0146 | **0.0130** | 0.0146 | 0.0143 | 0.0146 |
| ... stream | 61 | 0.0656 | 0.0774 | 0.0774 | **0.0601** | 0.0849 | 0.0845 |
| option B (split + clamps) | 16 | 0.4079 | 0.2948 | 0.2948 | 0.0857 | **0.0579** | 0.2613 |

- Paired rows, id anchored vs peer identified (historical indexed): 149 wins, 46 ties, 135 losses.
- The two models fail differently.
  - This graph wins the problem vote. On the removal rows only its **gated** arm wins: 0.0130
    vs the peer's identified 0.0143. The ungated id arm scores 0.0146 and does not win
    (codex-review-3 R19).
  - The peer's identified model is far better on option B, because it identifies the split
    cost. Its prior is the only model that beats zero on the Stream-K rows.

## 3. Recovery-pattern catalogue re-priced (deliverable 5)

`tools/graph_mag_patterns.py` -> `graph/eval/graph-mag-patterns.json`, schema /2 (codex-review-3
R17-R18). For every graph-v2 pattern and every archived pair it carries, four things are
reported separately:

1. **Exact replay (the score).** The measured trigger row and the measured compensation row of
   `graph/measurements.csv`, each priced on its own edit (structure arm, no base-time anchor).
   The score is their latency ratio against the pair's measured recovery vs the trigger.
   - The 37 `sk_sk3` pairs have no trigger row: they are priced against the incumbent (level 0).
   - Two constant vectors: phase 1's calibration, and the same with the ID triple.
   - The ID price is *priced* where the triple does not move it (stream costs: it equals phase
     1's) or where the trigger row is in the identified memory band. Elsewhere it is rank only.
2. **Structural proposal.** `graph_core.pattern_lookup` on the trigger row's base cell, with the
   measured trigger edit, over copies of the patterns stripped of their outcomes. The question
   is whether its representative is the measured action. A proposal is a graph price, not a
   host match.
3. **Handoff guard.** Shape clauses only; host-identity clauses stay unverified.
4. **Evidence flags.** Per pair: the compensation row has no solution label; either row has a
   failed null; either row has partial strict coverage. "Qualified" pairs carry none of these.

[F] This is not a held-out test. Only the camping triple is held out; every other constant is
phase 1's full-data fit, which saw these rows. No row is a bitwise check, so the catalogue makes
no determinism or USO claim. A column-only rewire is not a both-axes USO proof.

[M] Median |log| below. Signs count only the pairs whose measured |change| exceeds the pair's
measured floor.

| pattern | pairs | zero | exact, phase 1 | exact, ID priced (n) | zero on those | ID sign: priced / rank only | qualified: zero / phase 1 (n) | representative = measured | proposable p1 / ID | handoff guard |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| uso1-col-rewire | 63 | 0.0871 | 0.0952 | 0.1676 (34) | 0.2595 | 31/33 / 12/23 | 0.0374 / 0.0952 (33) | 63/63 | 62 / 61 | none |
| uso1-panelpitch | 12 | 0.3274 | 0.0752 | 0.2853 (9) | 0.3836 | 9/9 / 3/3 | 0.2847 / 0.0378 (10) | 12/12 | 12 / 12 | none |
| uso1-strip | 4 | 0.3868 | 0.1346 | 0.2929 (3) | 0.3913 | 3/3 / 1/1 | 0.3824 / 0.1338 (3) | 4/4 | 4 / 4 | none |
| uso1-split | 12 | **0.3099** | 0.3407 | 0.3381 (12) | 0.3099 | 6/12 / - | none qualified | **0/12** | 0 / 0 | none |
| uso2-keep-start-count | 7 | 0.0111 | 0.0111 | 0.0101 (3, triple-free) | 0.0101 | - / 1/4 | 0.0111 / 0.0111 (7) | 7/7 | 0 / 0 | shape `unknown` on all 7 |
| streamk-enable (`sk_sk3` vs incumbent) | 37 | 0.0581 | 0.0532 | = phase 1 (37) | 0.0581 | 19/24 / - | 0.0581 / 0.0532 (37) | 37/37 | 10 / 10 | none |
| streamk-ws (S vs the measured queue Q) | 4 | 0.0087 | 0.0071 | = phase 1 (4) | 0.0087 | 1/1 / - | 0.0087 / 0.0071 (4) | 4/4 | 0 / 0 | none |
| kernel-substitution | 20 | 0.2370 | unpriced (inadmissible) | | | | | | | none |
| col-band-cap, uso-preference-reset | 0 pairs in the record | | | | | | | | | see below |

Evidence flags:

- uso1-col-rewire: 18 pairs whose compensation row has no solution label (unpinned) and 27 with
  partial strict coverage.
- uso1-panelpitch and uso1-strip: three pairs with a failed null (2 + 1).
- uso1-split: all 12 have partial strict coverage, so none is qualified.

That makes 18 unpinned, 3 null failures and 39 partial pairs in all.

**Corrections to schema /1 (4c85216db80), codex-review-3 R17-R18 [F]:**

- /1 scored `pattern_lookup`'s best representative on the trigger cell, not the measured
  compensation.
  - All 12 uso1-split representatives are g = 2, which was never measured on these problems.
    The measured actions are g = 4, 8 and 16, the runtime g = 8, and a GSUC = 1 variant.
    /1 priced that same g = 2 edit for all 12: +7.04% on the six 3584x128x18944 pairs and
    +8.36% on the six 4096x128x14336 pairs (`4c85216db80:graph/eval/graph-mag-patterns.json`,
    `mag_pred_vs_trigger_pct`; an earlier version of this note said +7.04% on all 12,
    corrected per codex-review-3 R57).
  - The exact replay **loses to zero**: 0.3407 (phase 1) and 0.3381 (ID) against 0.3099.
    /1's apparent 0.3045 does not hold.
  - For example m45cc72fc5c (g 8) is +40.68% under the ID triple, against +7.86% measured.
- streamk-ws: /1 used the pattern's own trigger (`add_node(StreamK)`, the default static
  assignment). The measured trigger is a queue with an explicit grid and parts.
  - mac7af7e2ed's S/Q price changes from 0 to +0.797%; +0.197% was measured.
  - Exact phase 1 scores 0.0071 (/1: 0.0063); zero scores 0.0087.
  - /1's memory-only ID price (0.0115 on 2 pairs) applied a catalogue-wide band filter. The
    triple does not enter stream costs, so the term-specific gate prices all 4 at phase 1's
    value.
- streamk-enable: /1 dropped all 37 `sk_sk3` pairs, because a null trigger is not a MID. They
  are back, against the incumbent: phase 1 scores 0.0532 vs zero's 0.0581. This is in-sample
  (phase 1 trained on these rows). No substitute solution is involved.
- Sign agreement:
  - /1's 46/57 for uso1-col-rewire pooled priced and rank-only rows and used |observed| > 1 pp.
  - With measured floors: 31/33 priced and 12/23 rank only (15/24 at 1 pp).
  - Rank-only agreement on column rewires is a coin flip.
- On the 33 qualified column pairs, phase 1 (0.0952) loses to zero (0.0374).
- Substitutions stay unpriced (20).
- The seven uso2-keep-start-count E1 checks are shape `unknown`, as are the three col-band-cap
  pins.

**col-band-cap guard pins.**

- The three qualified pins are M14336/K4096, M8192/K8192 and M28672/K8192, all at N512 with MT
  128x256, DU32, WGM8, SU32, shift 2 and mapping 1.
- On all three the guard's shape match is `unknown`: the cell cannot state dtypeB, grouped,
  fusedA2A or persistent.
- Phase 1 picks b = 16 (+0.11 to +0.14 pp) and the ID triple picks b = 8; both are proposable.
  The handoff word is b = 2.
- All three pins are in the transition band, so under the ID triple the cap is rank only.
- [F] The graph does not reproduce the handoff's b, and its price there (about 0.1 pp) is below
  any measured floor.
- Reviewer R27 replays the historical cap LOCO rows (the in-process parity pins' E1/COL
  contrasts, with the cap fold), priced with the ID triple. No common nonnegative reuse
  coefficient reaches the measured gate/q ratio there. That rules out a shared scalar repair on
  the fixed path. It does not test cap actions in this session's identification menu, which
  has none (R61). Section 8.1's cap/reuse blind spot stays open.

**Readings [M].**

- Re-pricing with the ID triple makes the layout patterns (panelpitch, strip) worse than phase
  1's in-sample price, though still better than zero. That matches section 2.5: camping
  magnitude identified on stagger removal does not carry the layout edits.
- uso1-split's recovery against the USO clamp is out of reach of the split penalties on these
  pins. Section 5.8 (post hoc) shows that no nonnegative split penalties, on the section-2
  background, reach the six g = 4 recoveries. That alone does not exclude a positive step at
  g = 2 or g = 8 (codex-review-3 R61). R66 (5.8) shows that the joint G-shape is outside E0
  with common nonnegative split costs.

**Readers (codex-review-3 R58) [M].** `tools/graph_mag_patterns.py` and
`graph_mag_split.py recovery-bound` now bind the roster, not only each row:
- each pair's rows must carry its block's trigger and compensation edits;
- each block's count must equal its pair count, and no pair may repeat;
- the stored problem, solution, recovery and floor must follow from the rows.

A published run also pins its inputs by SHA-256:
- the measurements and the phase-1 calibration;
- the ten graph-core patterns, as one manifest digest (76f2b8d2…);
- the ID vector (bc4df1a6…);
- for the bound, the split pattern (54d204d3…).

`graph_core.load_patterns` must load exactly those ten. A custom `--consts` or `--window` needs
`--exploratory`, is labelled so, and may not overwrite the published file. Both published
reports regenerate byte for byte. The reviewer's `codex_review_catfaults.py --strict` admits
0 of 13 catalogue and 0 of 10 bound substitutions (before: 8 of 13 and 5 of 10).

## 4. Stream-K re-anchoring (deliverable 3) and skinny Stream-K (deliverable 4) [M]

Protocol, tables and every number below: `notes/graph-mag-sk.md`. The history:

- e62129940a2: protocol and frozen prices, committed before any timing of the set;
- 9a3303156a0: timings, fit and LOPO folds;
- b0eff0eb0c6: held-out prices frozen;
- ff05ee23631: held-out score.

The set was timed on one GPU of an MI300X node with the shipped incumbents only (no
substitution). A forked agent of this session did the work.

**Identification check first.** Phase 1's identification table (`notes/graph-core.md:368-380`):

- `ws_probe_us`: 8 rows, 4 problems, 1 source, so weak. It is **not** re-anchored here: the set
  times only the StreamK=3 arm (`notes/graph-mag-sk.md:126`). The held-out prices keep phase 1's
  0.4507, with a declared sensitivity at its prior of 0.
- `launch_us` and `split_wg_cost`: 12 rows, 2 problems, 2 sources, so weak. Section 5 re-fits
  them on a disjoint gfx1201 split set:
  - `split_wg_cost` (with `reduce_eff`) is identified in the declared sense;
  - `launch_us` sits at its lower bound and is not.
- `t_fixed_us`, `sk_fixed_us`, `sk_tile_us`: 46 of phase 1's 61 Stream-K rows have one tile
  segment per workgroup. There only the sum sk_fixed + sk_tile enters, at corr -0.988 over both
  archs (`notes/graph-mag-sk.md` 1.1). `kappa_camp` is re-anchored in section 2 (the ID triple).

**Set.** 30 cells on five shipped gfx942 incumbents:

- 10 whole-tile cells (W);
- 10 partial-tile cells (P);
- 3 short-K controls (C);
- 7 skinny k-split cells (S).

No problem or weight pair is shared with the 1,936 recorded problems. The kernels are shared,
so the set is not kernel-disjoint. The probe passed 30/30, all 30 cells were retained, and the
A/A null was 0.03-4.43%.

**Fit** (W + P + C, 23 cells; phase 1's objective and bounds; median |log|):

| constant | ID fit | nominal SE | phase 1 |
|---|---:|---:|---:|
| t_fixed_us | 9.0, at its upper bound, not identified | 1.77 | 8.17 |
| sk_fixed_us | +1.425 | 0.285 | -0.381 |
| sk_tile_us | -0.907 | 0.181 | +0.423 |

- The max |corr| is 0.79.
- LOPO beats zero pooled, 0.0227 vs 0.0299, but only on C. It loses on W (0.0089 vs 0.0073)
  and on P (0.110 vs 0.070).
- Phase 1's frozen Stream-K prices score 0.0455 on the set: they do not transfer (criterion 1).

**Held out** (frozen, then scored):

| panel | rows / problems | ID: rows | zero: rows | section-2 frozen: rows | ID: problems | zero: problems |
|---|---:|---:|---:|---:|---:|---:|
| eval_gfx942 (primary) | 36 / 24 | **0.0361** | 0.0416 | 0.0491 | 0.0589 | **0.0480** |
| eval_gfx942, pure Stream-K | 28 / 24 | 0.0589 | **0.0480** | 0.0740 | 0.0589 | **0.0480** |
| eval_gfx950 (transfer) | 25 / 10 | **0.0610** | 0.0955 | 0.1031 | **0.0275** | 0.0770 |
| pooled, section 2.4's support | 61 / 34 | **0.0519** | 0.0656 | 0.0774 | **0.0523** | 0.0583 |

- **Criterion 4 is triggered on the primary panel.** The ID prices win by rows and lose by
  problems.
  - The row win comes from the 8 stealing rows.
  - With ws_probe_us at its prior it survives only narrowly: 0.0397 vs 0.0416.
- The ID constants beat the section-2 frozen Stream-K prices (= phase 1's LOCO prices) on every
  gfx942 panel.
- The pooled win is carried by the gfx950 transfer rows. They see only sk_fixed + sk_tile:
  0.52 us under the ID fit, 0.04 us under phase 1.

**Skinny Stream-K (deliverable 4).**

- The frozen sign is right on all 6 resolved cells.
- The magnitude is over-optimistic at every split factor and in both reduction modes: 0.646
  vs zero's 0.430. The fitted constants do not help (0.650).
- The evaluation rows' +30% at f = 2 did not reproduce: +2.1% (K19) and -33.6% (K11).

**Reading [M] -> [H].**

- The three constants fix the overhead level: they halve phase 1's W and C error, and they give
  sk_fixed and sk_tile the opposite signs to phase 1's.
- The rest of the gfx942 loss is beyond the three constants:
  - The partial-tile path ratio: the measured P effect is 20-80% of the priced one on both
    sides of ratio 1, with one wrong sign.
  - The skinny k-split price. [R] codex-review-3 R51 gives each skinny row its own constants
    anywhere inside `graph_core_eval.BOUNDS`. Even the slowest price allowed misses all seven
    magnitudes beyond the 1 pp floor (six of seven beyond the two-null floor). That covers the
    declared stream box, not every constant or graph edit (R61).
- [H] The next edit is a per-split cost on S and the path ratio on P, not constants. Exact
  fixup counts alone are not it. R51 finds that the exact interior cuts or maximum touched
  tiles differ from the graph's on all ten P cells and three S cells. At the measured anchors,
  correcting only those counts moves phase 1's price by at most 0.73 pp, inside every floor.
  At the ID vector only cell 111 moves past its floor, by 1.56 pp
  (`notes/graph-mag-sk.md` 2.5).
- t_fixed_us and ws_probe_us stay unidentified.

[M] Reproduced at 939aa02960f: `graph_mag_sk.py score` rewrites
`graph/eval/graph-mag-sk-scoreboard.json` byte for byte. `fit` reproduces
`graph/graph-mag-sk-constants.json` except `model_commit`. After the R52 reader fix
(633e770ca98, `notes/graph-mag-sk.md` 2.6), every Stream-K output still regenerates unchanged.

## 5. Option-B reduction tier (deliverable 4): protocol, fixed before the adaptive timing

### 5.1 Question

The 12 option_b rows (`notes/uso-column-mode.md` 5.4) step sharply between g=4 and g=8 (llama-down
+14.8% -> +111.7% vs stagger-on). The graph prices option B as smooth in g: SPLIT_OVERHEAD grows
with g-1 and REDUCTION_TRAFFIC with g, at DRAM bandwidth (`tools/graph_core.py:1786-1795`). Held
out it scores 0.2418 against zero's 0.3571 there. codex-graph-2's 0.0579 (section 2.6) is over 16
rows, clamp rows included; on the 12 split rows its split cost scores 0.044944 (codex-review-3
R33). `notes/graph-core.md` section 11 names "the option-B reduction tier" as a blind
spot. [H] The reduction is priced at DRAM bandwidth even when the split workspace (g x M x N x 4 B
fp32 partials, MultipleBuffer) fits in the 8 MiB L2. On llama-down the g=4 workspace is exactly
8 MiB and the g=8 workspace 16 MiB, so the step coincides with the L2 crossing.

### 5.2 The edit

- **E0**: graph-v2 unchanged.
- **E1** (`graph/edits/graph-mag-split-tier.json`): REDUCTION_TRAFFIC = 0 while
  g x M x N x 4 x batch <= L2 (8 MiB, graph-v2 arch table `l2_mb`), DRAM-priced as before
  otherwise.

Both are priced under phase 1's calibration and with the ID triple of 2.3. Structure prices
(roofline t_est) are frozen as numbers. Anchored prices are frozen as a rule: the measured
base-arm time, this code and these constants (`tools/graph_mag_split.py` `price`).

### 5.3 The set and the probe

`data/graph_mag_split_set_gfx1201.csv` (`tools/graph_mag_split.py design`): 7 problems, f16 TN on
gfx1201. They are disjoint from every recorded problem and weight pair in the pinned tree (both
axis orders), from the ID set, and from the two problems codex-graph-2 measured. They are chosen
so that the workspace first exceeds the L2 at a different G:

| problem (M x N x K) | workspace G=2/4/8 (MiB) | L2 onset G | incumbent (index, MT) |
|---|---|---:|---|
| 1792 x 128 x 12800 | 1.75 / 3.5 / 7 | none | 10435, 64x128x64 |
| 3072 x 128 x 15360 | 3 / 6 / 12 | 8 | 10472, 32x128x64 |
| 4608 x 128 x 9216 | 4.5 / 9 / 18 | 4 | 10434, 32x64x192 |
| 4608 x 128 x 18432 (K doubled) | 4.5 / 9 / 18 | 4 | 10434, 32x64x192 |
| 6144 x 128 x 10752 | 6 / 12 / 24 | 4 | 10434, 32x64x192 |
| 9216 x 128 x 12800 | 9 / 18 / 36 | 2 | 10434, 32x64x192 |
| 6144 x 64 x 10752 (N halved) | 3 / 6 / 12 | 8 | 10514, 16x32x256 |

Each problem's incumbent is its heuristic top-1 under USO=0, pinned by index in every arm. The
arms are:

- base: USO 0;
- uso1: USO 1;
- s2, s4, s8: USO 1 plus a runtime split-K of G (`GemmTuning` splitK; hipblaslt-bench `--splitk`
  with `--api_method cpp`). The runtime split launches and times like the regenerated GSU
  solution (`notes/uso-column-mode.md` 5.4(d)).

Probe (`bench/gfx1201/graph_mag_split.sh --phase probe`, parsed fail closed into
`data/graph_mag_split_probe_gfx1201.csv`). It reads configuration and CPU verification only. Its
calls run one or two timed iterations (`graph_mag_split.sh:94-111`), so their output carries a
`us` column; no tool reads it (`parse_probe`). The probe ran 13:10:32-13:12:21 and the freeze
was committed at 13:14:56, so this protocol was fixed before the adaptive timing, not before
every timed call (codex-review-3 R33, R34). The probe checks that:

- every arm launches the pinned GEMM with split word = G and its sizes and strides equal to the
  problem;
- USO 1 clears the stagger triple;
- G > 1 adds exactly one `PostGSU{G}_VW4` launch, whose gsu, sizes and workspace strides match;
- the split grid is G x the base grid;
- every arm passes `--verify_strict`, which compares the first D against a CPU reference. That
  is a correctness guard on one launch, not a check of the timed launches or a determinism
  claim (R36).

### 5.4 Timing and reduction (predeclared)

`graph_mag_split.sh --phase time --rep r`, r = 0..3. Each repeat takes one gpu-lock hold per
problem and makes 12 hipblaslt-bench calls (adaptive: 150 ms target, 800 ms cap) in the order
base uso1 s2 s4 s8 s8 s4 s2 uso1 base nA nB, where nA and nB are base.

Per repeat:

- an arm's time is the geometric mean of its two slots' `mean_us`;
- an arm's delta is T_arm / T_base - 1;
- the null is T_nB / T_nA - 1.

Per cell:

- the delta is the median over repeats;
- the floor is max(median |null|, MAD of the per-repeat deltas).

A problem is retained if:

- all 4 repeats are complete;
- every call exits 0 on the pinned index and kernel, with the split column = G and the problem
  row exact;
- its median |null| is <= 3%.

A slot with cv > 0.20 is reported, not dropped.

[F] What is timed (codex-review-3 R36):

- Every slot reports `use_gpu_timer=0`, i.e. synchronized wall time per iteration of a batch,
  not isolated GPU event time.
- The adaptive result row does not print USO. The USO state of a timed slot therefore rests on
  the driver's arguments and the slot marker. The probe decoded each arm's launch words, but in
  a separate process. The same holds for the null pair.

**Amendment S1 (during acquisition, after the rep-0 frames were checked by the parser and before
any delta was computed).** Some rep-0 slots report per-sample cv up to 1.7, i.e. outlier samples
that pull a slot's mean. Primary stays as declared, the slot `mean_us`. A declared sensitivity
repeats the whole reduction and the 5.5 scoring with each slot's median (`us` column). Where the
two disagree on a conclusion, the conclusion is reported as not robust.

**Amendment S2 (during acquisition, before any delta was computed).** It was committed at
13:22:41, during repeat 3. That was after the repeat-3 headers of the first three problems
(13:21:58-13:22:30) and before the 9216 header (13:23:19); the earlier wording "before repeat 3"
was wrong (codex-review-3 R37). [M] Repeat 2 of 9216x128x12800 stopped at slot 5 (s8): the bench process died
with SIGSEGV (rc 139) before it printed a line. The kernel log puts the fault at address 0 inside
the HSA runtime library (`libhsa-runtime64.so`), i.e. in runtime start-up, not in a timed GEMM.
The driver keeps the file as a failed repeat and never retries it. By the 5.4 rule (all 4
repeats complete, every call exits 0) the problem is **not retained** in the primary; 9216x128 is
the only problem whose L2 onset is G=2. A labelled sensitivity, `cells --s2`, also reports a
problem from its three complete repeats when exactly one repeat ended in a crashed call and the
other three pass every 5.4 check. Since R37 and R39, `crashed_call` accepts only the archived
file itself (sha256 pinned, as in the manifest) ending in slot 5's `RC 139` / `EXIT 139`. It is scored
like the primary. It never replaces the primary and cannot change a primary verdict; it is
reported next to it.

**Amendment S3 (after acquisition, before any delta was computed; codex-review-3 R33-R35).**
Nothing below was chosen from data: the four repeats were complete and no reduction had been
run. `tools/graph_mag_split.py` implements each point.

1. *The reader follows the 5.4 text.* The reader committed in 7d228fe86a7 took the median of
   ln(1 + d) and a MAD in log units, mixed with a percent null. Now the cell delta is the median
   of the per-repeat percent deltas (the mean of the middle two of four), and the MAD is the
   unscaled median |d_r - delta|, in percent. The floor is max(median |null|, MAD), in percent
   (`reduce_cell`). The 7d228fe86a7 reduction is a reported sensitivity, L
   (`cells --reduction log`).
2. *Anchor.* The anchored price uses T_base = the arithmetic mean over repeats of the
   per-repeat base time. The per-repeat base time is the geometric mean of slots 0 and 9; the
   null slots are not in it. The median over repeats is a reported sensitivity
   (`anchored_median_anchor`).
3. *Doubling gaps.* d_G = the median over repeats of the matched per-repeat
   ln(T_sG / T_sG/2), with s1 = uso1. The us increments of the K pair use arm times averaged
   arithmetically over repeats.
4. *Ties.* The largest d_G is resolved only if it beats the second by more than ln(1 + f/100),
   where f is the problem's median |null|. A tie counts as neither hit nor miss for the argmax
   rules of H-tier and H-g8 and is reported. The no-onset clause of H-tier (1792x128: no
   doubling above 10%) has no tie rule. Each hypothesis is reported as hits, misses and ties.
5. *Per-problem view (5.5).* For each priced arm: per problem, the median |log| over its cells;
   then the median over problems; zero the same way.
6. *cv.* cells reports each problem's largest base-slot and null-slot cv, as information only.
7. *Inputs.* A manifest of the 35 raw files is committed before any delta
   (`data/graph_mag_split_raw_manifest.txt`, `manifest`), and `cells` refuses any other
   bytes. `score` and `fit` regenerate the cells file from those raw files with its recorded
   options. They refuse unless the result is byte-identical, there is exactly one row per
   (problem, arm) of the 7 x 4 design, and every retained row is finite.
8. *Contrasts.* The N pair changes the pin: 10434 (MT32x64x192, DU 192) at N = 128, 10514
   (MT16x32x256, DU 256) at N = 64. It is therefore reported as descriptive, not as a test of
   N.
9. *5.6 fit.*
   - The two 6144 x 10752 problems share a weight, so LOPO leaves one weight (M, K) out.
   - The 12 held-out option_b rows are priced with the section-2 LOCO:option_b fold vector,
     per arm (`graph/eval/graph-mag-predictions.json`, sha256 pinned). That vector is the
     graph_core priors, the ID triple pinned, and the constants that fold refit with the triple
     pinned, on the other families with the option_b problems purged. Only split_wg_cost,
     launch_us and reduce_eff replace it.
   - The in-sample `graph/constants-v2.json` saw the 12 rows, so 5.6 never reads it.
   - The fit runs per arm: anchored on the measured T_base, structure on t_est.
   - Fit settings: soft-L1; residual scale sqrt(floor^2 + 0.01^2), as in phase 1; bounds
     split_wg_cost (0, 2) and launch_us (0, 200), as in phase 1, and reduce_eff (0, 20).
     Starts are the fold vector clipped into the bounds and (0.1, 5, 1); the lower cost wins.
   - Only the chosen model is fitted.
   - The record lists every constant that moves a held-out price, with where its value came
     from (`trace`).

### 5.5 Scoring (predeclared)

- **Primary.** For each frozen arm (E0 or E1, by constant set, structure or anchored): the
  median |log((100+p)/(100+m))| over the 28 cells (7 problems x uso1, s2, s4, s8) and over the
  21 split cells, each against zero on the same cells, plus Spearman and a per-problem view.
  E1 "fixes the tier blind spot" only if it beats E0 on the split cells, in the anchored arm,
  under both constant sets.
- **Cliff hypotheses.** For each problem, find the doubling with the largest
  d_G = ln T(sG) - ln T(sG/2), with s1 = uso1.
  - H-tier: that doubling is the L2 onset. On 1792x128 (no onset) no doubling adds more than
    10%.
  - H-g8: it is G=8 on every problem.
  - K pair (4608x128): the cliff increment in us is equal under H-tier and doubles under a
    main-loop cost.
  - N pair (6144): H-tier moves the onset from 4 to 8.
  - Each hypothesis is scored by the number of problems it gets right.

### 5.6 After scoring

This is the identification step that deliverable 3 asks for: launch_us and split_wg_cost are
WEAK on two problems.

1. Choose the model, E0 or E1, by the 5.5 result, not by the fit.
2. Fit split_wg_cost, launch_us and reduce_eff on these cells only, with LOPO over problems
   (amendment S3: over weights, and on the section-2 LOCO:option_b base vector).
3. Freeze held-out prices for the 12 option_b evaluation rows before scoring them against zero,
   phase 1's LOCO and the frozen section-2 prices.

### 5.7 What counts against the graph

- If E1 is not better than E0, this edit (no reduction cost while the workspace fits in the
  L2) does not fix the option-B error. Other tier- or g-dependent costs are not ruled out
  (codex-review-3 R33).
- If both cliff hypotheses fail, the step is neither at the L2 crossing nor at G = 8 on these
  problems. That alone does not rule out every tier or g dependence.
- If the fit's LOPO does not beat zero, the split constants stay unidentified and option-B
  prices stay rank only.

### 5.8 Results [M] (cells, scores, fit and held-out freeze in 07645f67d7e; held-out scored after)

**Acquisition.** All 28 repeat files exist, plus 7 probe files, pinned by
`data/graph_mag_split_raw_manifest.txt`. Two problems fail the predeclared 5.4 retention:

- 9216x128x12800: the repeat-2 crash of amendment S2.
- 6144x128x10752: median |null| 3.03% > 3%.

The primary keeps 5 problems: 20 cells, 15 of them split cells
(`data/graph_mag_split_cells_gfx1201.csv`).

Measured deltas (primary; % vs base = USO 0; floor in parentheses):

| problem | L2 onset | pin | uso1 | s2 | s4 | s8 |
|---|---:|---|---:|---:|---:|---:|
| 1792x128x12800 | none | 10435 | +6.8 (1.4) | -21.0 (3.7) | -27.1 (4.9) | -24.4 (5.4) |
| 3072x128x15360 | 8 | 10472 | +4.6 (1.5) | +5.6 (1.4) | +18.0 (1.4) | +95.7 (1.7) |
| 4608x128x9216 | 4 | 10434 | +4.6 (0.5) | +9.5 (1.2) | +11.8 (0.8) | +60.9 (0.4) |
| 4608x128x18432 | 4 | 10434 | +5.1 (1.9) | +9.3 (1.9) | +9.7 (2.0) | +53.3 (2.7) |
| 6144x64x10752 | 8 | 10514 | +4.8 (4.0) | +82.8 (3.2) | +84.1 (6.5) | +98.9 (9.0) |

**5.5 scores.** Median |log| over the 15 split cells; zero scores 0.2798 on the same cells.
`graph/eval/graph-mag-split-score.json`:

| arm | E0 | E1 | per problem E0 / E1 (zero 0.1657) |
|---|---:|---:|---:|
| anchored, ID triple | 0.1240 | 0.1240 | 0.0554 / 0.0668 |
| anchored, phase-1 calibration | 0.1646 | 0.1646 | 0.1293 / 0.0824 |
| structure, ID triple | 0.1127 | 0.1127 | 0.0641 / 0.0668 |

- **E1 does not beat E0.** On the split cells, anchored, E1 ties E0 under both constant sets.
  By the 5.5 rule, the reduction-tier edit does not fix the option-B error, and 5.6 uses
  E0.
  - The tie is in the median. E1 changes 9 of the 15 priced split cells, so the predictions
    are not unchanged (codex-review-3 R35).
  - On those 9 cells E1 beats E0, 0.2726 vs 0.3259 (ID triple), but both lose to zero, 0.2354
    (R40).
  - The choice does not depend on the in-sample background (R40, R41; `choice-check`,
    `graph/eval/graph-mag-split-choice-check.json`). On the purged LOCO:option_b anchored
    vector with the split constants at their priors, E0 and E1 tie again at 0.218425.
  - Per problem, E1 is worse under the ID triple and better under the phase-1 calibration.
- **Sensitivities.** None reverses the conclusion:
  - S1 (median us; 6 problems retained, 18 split cells): E1 is worse, 0.1454 vs 0.1105 (ID
    triple) and 0.1653 vs 0.1557 (phase-1).
  - L (log reduction): identical to the primary to 4 decimals.
  - S2 (9216 from 3 repeats; 18 split cells): E1 ties E0 again (0.1297 / 0.1555).
- **Against zero.** Every frozen arm beats zero on the split cells, 0.11-0.16 against 0.28.

**Cliff hypotheses (S3 rules; no ties occurred).**

- Primary: H-g8 scores 4 hits and 1 miss; H-tier scores 2 hits and 3 misses.
  - H-tier's hits are 1792x128 (the no-onset 10% clause) and 3072x128, whose onset is 8.
  - Both 4608 problems (onset 4) step at G = 8, not at 4.
  - The miss for both hypotheses is 6144x64 (pin 10514), whose largest step is at G = 2
    (d_2 = 0.595).
- S1 and S2 each add a problem that steps at G = 8: 6144x128 under S1, and 9216x128 (onset
  2) under S2. Both then score H-g8 5 / 1 and H-tier 2 / 4.
- K pair: the G = 8 increment is 86.8 us at K = 9216 and 160.3 us at K = 18432, a ratio of
  1.85 (S1: 1.81). That is close to the 2 a main-loop cost predicts, not the 1 a workspace cost
  predicts. The same pin and the same workspace sizes fall on both sides of the step.
- N pair: descriptive only (S3 point 8).

[H] So on pins 10434 and 10472 the option-B step is a property of G = 8 that scales with K, not
the L2 crossing; the phase-1 rows (pin 10613) step at 4 -> 8 too. This session did not test a
mechanism.

**Two further misses that the edits above do not address [M]:**

- *1792x128.* Its incumbent fills 28 workgroups on 64 CUs, and splitting K speeds it up by
  21-27%. Every frozen arm prices a slowdown of +4% to +49%: the graph prices only the costs of
  a split (REDUCTION_TRAFFIC, EXTRA_LAUNCH, SPLIT_OVERHEAD), never the fill a split adds to an
  under-filled grid. This is the gfx1201 split-K counterpart of the skinny Stream-K blind spot.
- *6144x64 (10514, MT16x32x256).* It steps by +83% already at G = 2; the graph prices +4%.

**5.6 fit (E0; `graph/graph-mag-split-constants.json`).** It fits 15 split cells on 5 weights,
leaving one weight out at a time, on the section-2 LOCO:option_b vector.

| arm | split_wg_cost | launch_us | reduce_eff | in-sample | LOWO | zero | LOWO per problem (zero) |
|---|---:|---:|---:|---:|---:|---:|---:|
| anchored | 0.0551 | 0 (lower bound) | 0.373 | 0.1355 | 0.1705 | 0.2798 | 0.0734 (0.1657) |
| structure | 0.0563 | 0 (lower bound) | 0.375 | 0.1367 | 0.1705 | 0.2798 | 0.0734 (0.1657) |

- Local/nominal: split_wg_cost and reduce_eff correlate at |0.90|. Below the 0.95 confounding
  line, but one source and five weights.
- launch_us sits at its lower bound and is not identified.
- The fold coefficients are published (`fit-folds`, `graph/eval/graph-mag-split-lowo-folds.json`;
  the published fit reproduces exactly first; R37). Across the five anchored folds,
  split_wg_cost runs 0.051-0.081 and reduce_eff 0-0.44. reduce_eff is 0 in both folds that hold
  out a 4608 weight, so it trades off against split_wg_cost and is not stable.
- LOWO beats zero, so by 5.7 split_wg_cost and reduce_eff count as identified in the declared
  sense. The LOWO Spearman is only 0.30, so they do not rank these cells well.
- The in-sample kappa_reuse that 5.6 avoids would have raised all 12 held-out prices by about
  1.45% relative (R38's analytic contrast).
- `trace` shows that the held-out prices depend only on:
  - the ID triple;
  - kappa_reuse (≈ 0 in the LOCO:option_b fold);
  - the three split constants.

**Readers since codex-review-3 R46 (the published numbers are unchanged).** A caller who
rewrites a local receipt along with the data could still pass the readers. Now:

- The code pins three files outside that receipt chain:
  - the raw manifest (`5293b8ec...`, 6a80d3a64f0);
  - the primary score (`2978e9ee...`, 07645f67d7e);
  - the held-out edit record (`7b57c5a3...`, 07645f67d7e).
- `load_cells` checks the sidecar's full manifest and cells bindings and the option types
  (`s2` must be a boolean).
- `fit`, `fit-folds` and `choice-check` refuse any cells file but the primary options. The E0/E1
  choice reads only the pinned score, and that score must bind the cells being fitted.
- `heldout-score` and `composite` check the raw prediction file before building a dict: the
  schema, 12 rows, unique mids that are the usable option_b rows, and each row's exact problem.

[M] After the change, every cells panel, score, fit, fold file, choice check and the composite
regenerates byte for byte (fit and folds except `code_commit`). The reviewer's
`codex_review_tierfaults.py --pipeline --strict` admits 0 of 22 faults (was 10 of 22) and 0 of
the 39 probe, 31 time and 5 S2 faults.

**Held-out: the 12 option_b rows** (`graph/eval/graph-mag-split-heldout-score.json`; prices
frozen in 07645f67d7e before scoring):

| predictor | median abs log | Spearman | per problem (2) |
|---|---:|---:|---:|
| 5.6 split fit, anchored | **0.1611** | **0.861** | 0.1364 |
| 5.6 split fit, structure | 0.1620 | 0.853 | 0.1353 |
| section 2 (ID triple, LOCO fold, split constants at priors), anchored | 0.2418 | 0.699 | 0.2206 |
| phase-1 LOCO, anchored | 0.2333 | 0.721 | 0.2182 |
| zero | 0.3571 | - | 0.3968 |

- The split constants identified on disjoint problems improve both the held-out magnitude and
  the rank of the option-B rows. The smooth E0 still misses the step:
  - g = 4 is over-priced: +33.9% vs +14.8% (llama-down) and +22.6% vs +11.0% (qwen-down);
  - g = 8 is under-priced: +65.4% vs +111.7% and +50.3% vs +78.1%;
  - g = 16 is about right: +134.4% vs +134.3% and +110.1% vs +106.3%.
- codex-graph-2's split cost scores 0.044944 on these 12 rows (codex-review-3 R33), far better
  than either.
- [F] Correction (codex-review-3 R47). Two optb_b4 problems each appear in two experiments with
  different anchors (242.80 vs 244.21 us and 267.17 vs 268.88 us). The `by_row` table published
  in e9a9944fe9b took the first price matching (problem, edit_id), so it printed the other
  experiment's price for three anchored columns of m2fd9e8d811 and m8ad848399a (six fields):
  - split anchored: 33.878433 -> 33.848604 and 22.606035 -> 22.581771;
  - section 2: 24.876649 -> 24.792210 and 12.768723 -> 12.698726;
  - phase-1 LOCO: 40.939386 -> 40.844086 and 13.357545 -> 13.287182.

  The aggregates were computed by mid and were correct; the ranks recomputed from the corrected
  table match them (0.861172, 0.699482, 0.720572). The report now joins by mid and refuses
  unless its summaries follow from `by_row`. Only the report was regenerated, not the freeze.

**Post hoc composite (labelled; `graph_mag_split.py composite`).** This replaces only the 12
option_b rows of the section-2 scoreboard with the frozen 5.6 prices. Both parts were frozen
before their own scoring, but the assembly was not predeclared.

- Pooled rows, anchored: 0.023411 vs 0.023268 before; zero scores 0.025656.
- Spearman: 0.54320 vs 0.54318; phase 1 scores 0.55163.
- The option-B gain is local to its family and does not change the section-2 verdict.

**Recovery against the USO clamp (post hoc, labelled; `graph_mag_split.py recovery-bound` ->
`graph/eval/graph-mag-split-recovery-bound.json`; codex-review-3 R41/R42).** The 12 rows above
are scored against the base, the incumbent with stagger. The catalogue's uso1-split pairs score
the same 12 split rows against their USO-clamp rows (`optb_run_uso1`) on the same base cell.
This was not predeclared, and the clamp rows were in the catalogue.

All prices use the purged section-2 LOCO:option_b background (median |log|; zero scores
0.3099):

| split constants | anchored | structure | anchored, per problem (zero 0.3072) | signs (beyond floor) |
|---|---:|---:|---:|---:|
| 5.6's frozen fit | 0.3455 | 0.3448 | 0.4088 | 6/12 |
| section 2's (split constants at their priors) | 0.2453 | 0.2501 | 0.2705 | 6/12 |
| all three split penalties at 0 (the lower bound) | 0.3052 | 0.3052 | 0.3048 | 7/12 |

- [F] REDUCTION_TRAFFIC, EXTRA_LAUNCH and SPLIT_OVERHEAD are log1p of nonnegative multiples of
  reduce_eff, launch_us and max(0, split_wg_cost), and they vanish at g = 1
  (`tools/graph_core.py:1787-1795`). So on this background, no nonnegative split constants
  price a split below the penalty-free row. The tool also checks this per pair against both
  priced vectors.
- [M] The bound prices the six g = 4 pairs (four b4, two b4c) at -1.2% to +0.2% against the
  clamp. They measured -13.9% to -33.6%, beyond the floor. Those six recoveries are
  **unreachable** by any nonnegative split constants: they are a structure gap, not a constant.
- [M] The clamp itself is badly under-priced on this background. The 3584x128x18944 clamp rows
  are priced at +1.9% where +65.1% and +69.3% were measured; the 4096x128x14336 rows at +10.2%
  where +30.1% and +37.0% were measured (phase 1: `notes/graph-core.md:1008-1009`).
- [H] So the gap is upstream of the split. A split that undoes part of the clamp's real cost
  cannot be priced while the clamp's cost is missing.
- [M] 5.6's fit moves split-vs-base toward the measurements (0.1611 against 0.2418 held out),
  but split-vs-clamp gets worse (0.3455 against 0.2453). The fitted split costs absorb part of
  the clamp cost the graph misses, which is consistent with the [H] above.
- [M] The same bound on this session's split set (primary cells; the split arm against the
  same pin's uso1 arm, at the least gain over complete repeats widened by the cell's floor):
  - 3 of 15 splits are unreachable, all on 1792x128x12800: s2, s4 and s8.
  - Their bounds are +0.02%, -1.32% and -1.32%. Their least gains are -13.8%, -9.5% and
    -9.4%, with floors of 3.7-5.4%.
  - This is the "missing fill gain" blind spot below, now shown to be out of reach of
    nonnegative split penalties on this background.
  - codex-review-3 R48 finds the same three with its own null allowance.
- [F] Like R48 says, this is retrospective, not a new LOCO fit. A gain against the clamp is
  not parity with USO on.
- R48 alone does not exclude a positive step at g = 2 or g = 8 (R61). **[R] codex-review-3
  R66** (`tools/codex_review_tiershape.py b9fe90a6698`, predeclared in R61; no optimizer) tests
  the shape instead.
  - Method: it divides each split/clamp ratio of the five primary problems by the graph's
    penalty-free factor. Under E0 (`tools/graph_core.py:1787-1795`) the remainder is
    P_g = (1 + launch_us/T)(1 + a(g - 1))(1 + bg), with a = split_wg_cost and b proportional
    to reduce_eff. With all three costs nonnegative, sqrt(P_g) is concave in g.
  - All five central medians violate 2 sqrt(P2) + sqrt(P8) <= 3 sqrt(P4).
  - Two survive even when every split may pick any repeat, widened by both arms' floors:
    3072x128x15360 (by 0.057) and 4608x128x9216 (by 0.082). These two G = 8 jumps are too
    sharp for E0's split factor, even with pin-specific nonnegative terms.
  - Pin 10514's G = 2 step is attainable on its own (P2 = 1.81). At G = 2, however, the
    common (1 + a) cancels between problems, so against 3072x128x15360 (the same MN) the
    model's ratio is at most 1. The most favourable widened ratio is at least 1.472.
  - So no common nonnegative split vector on either background fits both. The exclusion also
    holds against 1792x128 and 4608x128x9216; against 4608x128x18432 it holds only on the
    structure arm.
  - This is a failure to express the joint pattern, not an inability to express each gain or
    cost, and no unique physical cause follows. It is not a confidence interval. It does not
    cover a new discontinuous mechanism or the E1 gate.

**Against 5.7:**

1. E1 is not better than E0, so this tier edit does not fix the option-B error.
2. H-g8 holds on 4 of 5 problems (5 of 6 under S1 and S2), and the K pair points to a
   main-loop cost at G = 8. The step is a property of G on these pins, not of the L2 tier;
   pin 10514 steps at G = 2.
3. The fit's LOWO beats zero: split_wg_cost and reduce_eff are identified on this one source,
   and launch_us is not.

The open option-B blind spots are now:

- the G = 8 step;
- the 10514 G = 2 step;
- the missing fill gain of a split on an under-filled grid.

## 6. Verdict (deliverables 1-5 and the success criterion)

**Frozen before measurement.** Each forecast was committed before its labels were timed or
scored:

| record | committed | before |
|---|---|---|
| `graph/edits/graph-mag-id-frozen.json` | d2d1e99a1d7 | ID timing |
| `graph/edits/graph-mag-heldout-frozen.json` | 5f3004ab67b | held-out score |
| `graph/edits/graph-mag-split-frozen.json` | 960f6e755f4 | adaptive timing |
| `graph/edits/graph-mag-split-heldout-frozen.json` | 07645f67d7e | its score |
| `graph/edits/graph-mag-sk-frozen.json` | e62129940a2 | Stream-K timing |
| `graph/edits/graph-mag-sk-heldout-frozen.json` | b0eff0eb0c6 | its score |

[F] Git verifies the publication order. It cannot verify private reads or launch times
(codex-review-3).

**Success criterion: NOT met.**

- Magnitude: below zero only on pooled rows, and not decisively.
  - Pooled rows: 0.0233 vs zero's 0.0257; the bootstrap interval of the difference includes 0.
  - Per problem it loses narrowly: 0.022758 vs 0.022456.
  - The abstaining arm beats zero where it prices by rows (0.0504 vs 0.0740 on 488 rows), but
    ties zero per problem.
  - The held-out win is carried by rows that share a kernel key with the ID set. Rows with
    neither key lose (0.0258 vs 0.0254).
- Rank: 0.54318 anchored and 0.54068 structure, both below 0.549 like for like. **This fails.**

**Deliverables.**

1. **Disjoint identification set: done.**
   - 108 cells on 76 problems, disjoint by problem and weight shape from every recorded problem;
     92 retained.
   - It is not kernel-disjoint.
   - The frozen phase-1 model loses to zero on it: 0.0245 vs 0.0195.
2. **su_removal held out, with per-band abstention: done.**
   - The ID triple (kappa_camp 0.169, rho0 2.316, I0 at its 8192 bound) beats zero held out on
     su_removal: 0.0224 vs 0.0246, where phase 1's LOCO lost (0.0295).
   - Only the memory band is identified; it is priced, and the other bands abstain.
3. **Re-anchoring: done, with these identification limits.**
   - kappa_camp, with rho0 and I0: section 2.
   - split_wg_cost and reduce_eff are identified on the split set; launch_us is at its bound
     (section 5).
   - sk_fixed_us and sk_tile_us are identified on the MI300X set; t_fixed_us is at its bound
     (section 4).
   - ws_probe_us is weak and was not re-anchored. Its prior is reported as a sensitivity.
   - The re-anchored Stream-K constants beat the section-2 frozen prices on every gfx942 panel,
     but still lose to zero by problems (criterion 4).
4. **Blind spots: one edit has no effect, one fails, and three gaps are beyond the constants
   tested.**
   - **Cap/reuse (graph-core 8.1): not fixed, no edit.**
     - None of this session's sets exercises a cap.
     - codex-review-3 R27 shows that, on the historical cap LOCO rows priced with the ID
       triple, no common nonnegative reuse coefficient fixes the fixed path. It does not test
       cap actions in this session's ID menu (R61).
     - [H] It needs a structural edit and measurements on the cap pins.
   - **Window proxy vs residency on WGP RDNA: no effect.** The proxy and probe windows score the
     same (2.2).
   - **Option-B reduction tier: E1 fails.**
     - E1 ties E0, and is worse under S1.
     - The step sits at G = 8 and scales with K (the us ratio is 1.85).
     - The split constants improve split-vs-base held out: 0.1611 vs 0.2418 (rho 0.861).
     - Post hoc, split-vs-clamp is out of reach of any nonnegative split penalties, on the
       section-2 background, on all six g = 4 pairs and on 1792x128 (5.8; R48, R60). That
       alone would not exclude a positive step at g = 2 or g = 8 (R61). But R66 finds two
       G = 8 jumps too sharp for E0's split factor, and pin 10514's G = 2 step not jointly
       fittable with 3072x128x15360's by any common nonnegative split costs (5.8).
     - [H] The gap is upstream: the graph prices the USO clamp itself at +2-10% where +30-69%
       was measured.
   - **Skinny Stream-K: signs right, magnitudes out of reach of the stream constants.**
     - The frozen sign is right on 6 of 6 resolved cells.
     - The graph is over-optimistic at every split factor (0.646 vs zero's 0.430).
     - R51: even with its own constants for each row inside `graph_core_eval.BOUNDS`, no price
       reaches any of the seven measured magnitudes after the 1 pp floor (six of seven after
       the two-null floor). That is the declared stream box, not every constant or graph edit.
5. **Catalogue and guards: done, with the corrections.**
   - The graph JSON schema is unchanged.
   - The catalogue is re-priced by exact replay of the measured actions (section 3).
   - Guards are evaluated per pattern. They are shape `unknown` for uso2-keep-start-count and
     for the col-band-cap pins.
   - uso1-split's exact replay loses to zero.

**Reading [M] -> [H].**

- The camping triple identified on stagger removal transfers to su_removal held out, and to
  rows that share kernels with the ID set. It does not transfer to:
  - rank;
  - problem-weighted magnitude;
  - layout edits;
  - kernels outside the ID set.
- [H] Each remaining large error looks like a missing mechanism rather than a mis-set constant:
  - the USO-clamp cost on skinny-N pins;
  - the split fill gain;
  - the G = 8 step and pin 10514's G = 2 step;
  - the Stream-K partial-tile path ratio and the k-split price.

  The certificates behind this are narrower than "no constant fixes these" (codex-review-3
  R61, R66):
  - R48 (5.8) excludes nonnegative split penalties on one background, not, by itself, a
    positive step at g = 2 or g = 8.
  - R66 (5.8) excludes the **joint** G-shape under E0 with common nonnegative split costs:
    two G = 8 jumps, and 10514's G = 2 step together with 3072x128x15360's. Each gain or cost
    on its own may still be expressible. No unique physical cause follows.
  - R51 excludes the declared stream box, not every constant or graph edit.
  - R27 excludes a shared reuse coefficient on the historical cap rows' fixed path.
  - The re-anchoring shows that the fitted constants do not close these gaps.
- Use the graph to propose same-incumbent checks (codex-review-3's verdict). Do not use it to
  guarantee magnitude, parity or USO.

**Next session (not started here):**

1. A structural USO-clamp cost on skinny-N pins, frozen and checked on the option_b pins first.
2. A fill/occupancy gain for splits on under-filled grids (1792x128).
3. Stream-K: a per-split cost on S and the partial-tile path ratio on P, on the MI300X ID set
   (exact fixup counts alone move no phase-1 price past its floor, R51).
4. Measurements on the cap pins, so the cap/reuse edit has data.

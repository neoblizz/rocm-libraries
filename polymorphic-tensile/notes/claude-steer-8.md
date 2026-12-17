# Claude steering, phase 8 (d): the determinism edge gets a regime condition (session claude-steer-8)

Paths are relative to `polymorphic-tensile/` unless they start with `projects/`. Tags: **[V]** read from source or
data; **[S]** computed from structure only; **[M]** committed measurement; **[R]** reported by another session;
**[H]** hypothesis; **[D]** steering decision.

Role (`orchestration/specs/claude-steer-8.md`): steer pt-codex-split8, pt-codex-poolbatch, pt-codex-gfx1201-axis and
pt-codex-review-9; core task: derive a regime condition for the determinism edge from wave 1 (exposed), freeze it
before wave 2, and test it on a kernel-disjoint wave 2 on the MI300X pool, including bf16 TN.

## 2026-12-17 10:20 PST - S0/S1: wave-1 audit and the structural regime

### S0.1 Five wave-1 defects [V]

Inputs: `orchestration/ledger/libsample_mi300x_wave1.jsonl` (1,568 rows), `orchestration/libsample/{sample_logic.py,
libsample_worker2.py,freeze.json}`, the untracked sample files, and the wave-1 device libraries. The local copy
`~/pt-data/codex-detaxis/device/{Equality,GridBased}/Tensile/library/gfx942` is byte-identical (30/30 sha256) to the
pool copy the worker used (`INP = ~/pt-data/codex-detaxis/work/axis/inputs/`).

1. **bf16 rows never ran a bf16 incumbent.** `libsample_worker2.py` sets `libname = 'GridBased' if dtype == 'f16'
   else 'Equality'`, but `sample_logic.py` samples only `GridBased` logic. The detaxis Equality library holds
   `*_{HHS,BBS}_BH_UserArgs.yaml` Equality logic (`tools/detaxis/build.sh devices`). Result: the 538 ok bf16 rows
   used 6 distinct solutions (index 78 x218, 157 x213, 0 x72, 81 x20, 11 x13, 86 x2), and the kernel macro tile
   matched the Logic entry in 5/538. f16 rows used GridBased HHS: 797 distinct solutions, macro tile match 917/920.
2. **HSS/BSS rows ran as HHS/BBS.** `DT = {'HSS': ('f16_r', ...), 'BSS': ('bf16_r', ...)}` feeds `--precision`, which
   sets a, b, c and d to one type. Kernel type token vs file: HSS -> HHS 454 ok, BSS -> BBS 247 ok. Every wave-1
   check therefore had a 16-bit output.
3. **The bf16 TN gap is a parser bug.** `sample_logic.py` matches `^- SolutionIndex: (\d+)`. The GridBased
   `aquavanjaram_Cijk_Alik_Bljk_{BBS,BSS}_BH_Bias_HAS_SAV_UserArgs.yaml` files list each solution's keys
   alphabetically, so `SolutionIndex` is an indented key in mid-item (e.g. line 312 of the BBS file); no row is parsed.
4. **The 52 "skipped" rows are vacuous axes, not failures.** All 52 have M == 1 or N == 1; the single-line axis
   returns `skip` (`projects/hipblaslt/clients/tests/src/matmul_gtest.cpp:730-779` documents this), the other axis is a
   valid check. Example: s01447 (f16 NT, M=1, N=512, K=32768) FAILs columns, which the rule marks at risk.
5. **The 58 no-incumbent rows are an artifact of 1**: all bf16 (TT 52, NT 6) on the Equality library.

Review-9 (ORCHESTRATOR 10:12, [R]) independently found 842 exposed UIDs (803 valid + 39 skipped-only), 13 SUM=4 rows
outside the written rule, 536 source/runtime macro-tile mismatches (= defect 1 plus 3 f16), and 67 rows whose
recorded start precedes `frozen_at`. [D] Wave 1 is exposed data only.

### S0.2 The structural regime rule [V, S]

Code: `tools/steer8/regime.py:structural`. Sources:
* A tile's K-loop start is `StaggerUIter = ((SU_eff - 1) & driver) << shift`, driver = remapped WorkGroup0 (mapping
  0), WorkGroup1 (1), WorkGroup2 (2), wgSerial (3) or all-ones (4):
  `projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:8487-8562` (`declareStaggerParms`). The WG remap
  runs first (`KernelWriter.py:3192` graWorkGroup, before `:3564` declareStaggerParms), so the driver is the tile's own
  coordinate.
* `SU_eff` is the device clamp of the packed StaggerU against the per-split loop count, with PGR>=3 zeroing
  (`KernelWriterAssembly.py:8499-8521`). Non-persistent kernels take StaggerU, mapping and shift from the solution
  (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1685-1689`). GSU -1 is resolved with
  `calculateAutoGSU` (`ContractionSolution.cpp:1815-1890`, 304 CUs); a K%GSU remainder gives splits of q and q+1 loops.
* `starts` = distinct start values along the driver axis = min(SU_eff, tiles along that axis), since SU_eff is a
  power of two and tile indices are consecutive.

Rule: starts == 1 -> rows and columns preserved; starts >= 2 -> the non-driver axis preserved, the driver axis at
risk (mapping 0: rows, 1: columns). Mapping 4 and mapping 2 at batch 1 always give one start.

Wave-1 replay (`tools/steer8/wave1.py`; every row's solution joined by library and index, UID and name prefix
1458/1458) [M, exposed]:

| class | rows | preserved axes held | exact set |
|---|---:|---:|---:|
| one effective start | 712 | 712 | 712 |
| two or more starts | 746 | 746 | 382 |
| total | 1,458 | 1,458 | 1,094 |

The frozen wave-1 rule (name tokens only) scored 824 exact. The 270-row gain comes from the clamp and the tile count
(including the 13 SUM=4 rows). The 364 remaining misses are all "driver axis at risk but held".

### S0.3 The visibility layer: why an at-risk axis often holds at 16-bit output [V, M exposed, H]

* **Mechanism [V, H].** Two start groups sum the same K terms in rotated order. Their fp32 accumulators differ by a
  few fp32 ulps; a difference survives the conversion to f16/bf16 only if a rounding boundary of the output lies
  between them, probability about |delta| / ulp_out. The uniform check fills every row of op(A) (row check) or every
  column of op(B) (column check) with line 0 (`projects/hipblaslt/clients/common/include/testing_matmul.hpp:4549-4600`),
  so a row check compares (starts - 1) x N independent elements and a column check (starts - 1) x M.
* **Model (`tools/steer8/regime.py:visibility`).** p_vis = c_vis x 2^(p_out - 24) x sqrt(T / 12), T = K / k_inst
  accumulator updates (k_inst = MFMA K), p_out = 10 (f16), 7 (bf16); E = (starts - 1) x L_other x p_vis;
  P(break) = 1 - exp(-E). For an f32 output p_vis >= 0.5 per element (any accumulator difference is visible).
* **Fit on wave 1 (746 multi-start rows, exposed).** Exponent of T by maximum likelihood: 0 -> NLL 321.6, 0.5 ->
  307.6, 1.0 -> 498.9; the random-walk exponent 0.5 wins. Per output type: c_vis = 1.41 (f16), 3.98 (bf16); the
  theory's 8x f16/bf16 ratio is not met (fitted ratio 2.8x), so both constants are kept. The bf16 constant rests on
  only 3 distinct (Equality) kernels: a stated weakness that wave 2 tests.
* **Out of fold by UID (5 folds):** log loss 0.385 (per type), 0.419 (one joint constant), 0.692 (base rate).
* **Classes** (frozen thresholds): both (starts == 1); break (P >= 0.95); hold (P <= 0.05, both pass predicted);
  indeterminate (otherwise, scored by log loss and Brier). Wave 1 in sample: both 712/712, break 182/186, hold
  123/127, indeterminate 433 rows (Brier 0.20).
* **Post hoc replay check [M, not pre-registered].** pt-codex-poolbatch replayed 256 wave-1 rows three times with
  fresh norm_dist seeds and saw 23, 25 and 23 rows change, only on unprotected checks (ledger records
  `codex-poolbatch-baseline` and `codex-poolbatch-batch`). The model, which never saw those replays, predicts
  sum 2P(1-P) = 22.0 flipped rows between two runs on the 243 valid rows of that panel. The flips are the
  rounding-absorption randomness, not a defect.

### S1 Wave-2 freeze (before any wave-2 decode) [D]

* Libraries. HHS: the wave-1 GridBased build (incumbents, macro tile match 917/920). BBS, HSS, BSS (all four layouts,
  12 Logic files): `tools/steer8/build_libs.sh` with the phase-6 gfx942 generator, 6,162 kernels in 506 s on CPU,
  manifest sha256 `1f438168...` (28 files), byte-identical on the pool. The GridBased matching table is the Logic
  ExactLogic table, so each key's solution is its incumbent; the worker checks the discovered top-1 index and UID.
* Sample (`tools/steer8/wave2_sample.py`, seed 1218): universe 4,944,312 exact keys; one row per kernel (UID);
  excluded every wave-1 UID (842, valid or skipped) and every detaxis D3/D5 UID (920 total) and the 76 Stream-K
  tile-strategy kernels the rule does not model; 15,268 kernels remain. Cells dtype x output (16-bit or f32) x layout;
  quotas per frozen class, round-robin over size classes. 1,445 rows: both 600, break 483, hold 128, indeterminate
  234. bf16 TN is present (66 rows at 16-bit output, 45 at f32). HHS NN/TN and every NN/TN family are almost all
  SU = 0, so their multi-start cells are tiny or empty (counts in `freeze.json:sample.per_cell`).
* Worker `tools/steer8/wave2_worker.py` (batched datafile path from pt/codex-poolbatch `libsample_batch.py`), per-row
  a/b/c/d types, full kernel name, skip only on a single-line axis. Smoke tests touched only wave-1 rows and four
  unsampled kernels (identity 8/8).
* Endpoints and criteria (`freeze.json:endpoints`): E1 preserved axes 100% per stratum; E2 structural exact set 100%
  on starts == 1; E3 determinate classes >= 95% per output type and indeterminate log loss < 0.693; E4 USO1 100%;
  f32 output: starts >= 2 rows break the driver axis in >= 95%.
* Cross-arch prediction, frozen before reading any gfx1201 outcome: in pt-codex-gfx1201-axis's 6c9f4bd0b13 frame,
  the 392 f32-destination rows with starts >= 2 break the driver axis in >= 95% of gated rows.

### S1.1 Amendment A1, before any wave-2 decode: 25 rows overlap the split8 frame [D]

* pt-codex-split8 committed its 177-kernel frame at `78df517cb6a` (10:17:48 PST) and published the exclusion path
  to steering at 10:19. Steering's S1 message had promised to keep wave 2 disjoint from a committed frame, but the
  10:28:36 freeze did not exclude it: 25 wave-2 rows share a UID with that frame
  (`orchestration/libsample/wave2/amendment-A1-split8-overlap.json`). This is steering's process miss.
* Scientific effect: none expected in either direction. Wave 2 measures untimed bitwise axis outcomes; split8 measures
  GSU timing. Neither outcome informs the other's frozen prediction.
* Decision, made before looking at any wave-2 record: primary scoring stays on all 1,445 rows; a sensitivity table
  without the 25 rows is reported beside it. split8 is told which 25 kernels received untimed bitwise gates.

## 2026-12-17 10:45 PST - S2: wave-2 result (decoded only after the raw publish)

### S2.1 Run and validation [M]

* Pool: 8x MI300X, SKU M3000100, 750 W cap on all eight GPUs before and after the run
  (`orchestration/libsample/wave2/meta_{before,after}.json`). ROCm 7.2.0, the same host build as wave 1 (digests in
  `freeze.json:host`). Launch 18:28:40Z on the pool clock. The pool clock runs about 52 s behind the workstation, so
  launch was about 10:29:32 PST, after the freeze commit at 10:29:02 PST. All eight workers exited 0.
* Throughput, from the records' own chunk timestamps: 1,445 rows in 113.9 s on 8 GPUs, which is 45,657 rows/hour.
  Wave 1 took about 4,956 rows/hour on the per-row worker. pt-codex-poolbatch measured 32,294 rows/hour on the same
  batched path, with two repeats per row, so the two rates are of the same order. GPU idle fraction was not sampled.
* The raw records were committed at `7f5a3304f92` (sha256 `6bdeed3a...`) before any decode.
* Validation: `tools/steer8/wave2_validate.py`. Review-9 asked for it, so I added it after the raw publish. It changes
  no frozen arithmetic.
  * Result IDs map one-to-one onto the frozen sample: 1,445/1,445 (no duplicate, missing or extra IDs).
  * Zero drift in any frozen field (UID, index, M, N, K, library, layout, types, prediction).
  * `identity_ok` was re-derived from the discovered index and UID and agrees in 1,445/1,445 rows: 1,442 ok and 3
    incumbent mismatches.
  * Zero skips on an axis longer than one line. There are 112 vacuous skips on 56 unit-dimension rows, and every one
    is on a predicted-preserved axis, so no at-risk outcome rests on a vacuous skip.
* Review-9 independently replayed the same records, with and without the A1 rows (ORCHESTRATOR 10:33, [R]), and
  matched every number below.
* The 3 incumbent mismatches are not scored. They are w2-01080 (frozen index 1995, discovered 1974), w2-00747
  (10202 vs 10174) and w2-00730 (9288 vs 9299). All three are class `both` with NN layout, and all four checks pass on
  the discovered kernel.

### S2.2 Frozen endpoints (`freeze.json:endpoints`) [M]

| endpoint | criterion | all 1,442 rows | without the 25 A1 rows (1,417) | verdict |
|---|---|---|---|---|
| E1 predicted preserved axes pass (USO off) | 100% per stratum | 1442/1442 rows; 1,983/1,983 empirical axis checks + 56 vacuous | 1417/1417 | pass |
| E2 structural exact set, one start | 100% | 597/597 | 592/592 | pass |
| E2 structural exact set, two or more starts | reported | 605/845 | 597/825 | - |
| E3 determinate classes exact, f16 output | >= 95% | 262/272 (96.3%) | 256/266 (96.2%) | pass |
| E3 determinate classes exact, bf16 output | >= 95% | 273/285 (95.8%) | 267/279 (95.7%) | pass |
| E3 determinate classes exact, f32 output | >= 95% | 650/651 (99.8%) | 650/651 | pass |
| E3 indeterminate, log loss | < 0.693 | 0.604 (n 234, Brier 0.204) | 0.614 (n 221, Brier 0.207) | pass |
| E4 USO1 both axes | 100% | 1442/1442 | 1417/1417 | pass |
| f32 output, two or more starts: driver axis breaks | >= 95% | 310/313 (99.0%) | 310/313 | pass |

By class: both 597/597, break 469/483 (97.1%), hold 119/128 (93.0%). Indeterminate log loss by output type: f16
0.630, bf16 0.611, f32 0.443.

Per cell (all rows; `orchestration/libsample/wave2/score.json` holds every stratum, the reliability bins and the A1
set). The last column scores the exact-set accuracy of three point rules (see S2.3).

| cell (input/output/layout) | rows | one start exact | multi-start: driver broke | determinate exact | indeterminate n, log loss | wave-1 rule / structural / argmax |
|---|---:|---:|---:|---:|---:|---|
| bf16/f32/NN | 45 | 45/45 | 0/0 | 45/45 | 0 | 45 / 45 / 45 |
| bf16/f32/NT | 125 | 45/45 | 77/80 | 114/115 | 10, 0.568 | 77 / 122 / 120 |
| bf16/f32/TN | 45 | 45/45 | 0/0 | 45/45 | 0 | 45 / 45 / 45 |
| bf16/f32/TT | 115 | 45/45 | 70/70 | 115/115 | 0 | 70 / 115 / 115 |
| bf16/half/NN | 34 | 30/30 | 1/4 | 32/32 | 2, 0.218 | 30 / 31 / 34 |
| bf16/half/NT | 150 | 30/30 | 56/120 | 101/105 | 45, 0.677 | 56 / 86 / 132 |
| bf16/half/TN | 65 | 30/30 | 14/35 | 43/43 | 22, 0.732 | 43 / 44 / 56 |
| bf16/half/TT | 150 | 30/30 | 55/120 | 97/105 | 45, 0.502 | 55 / 85 / 129 |
| f16/f32/NN | 56 | 43/43 | 13/13 | 56/56 | 0 | 56 / 56 / 56 |
| f16/f32/NT | 125 | 45/45 | 80/80 | 115/115 | 10, 0.318 | 80 / 125 / 124 |
| f16/f32/TN | 45 | 45/45 | 0/0 | 45/45 | 0 | 45 / 45 / 45 |
| f16/f32/TT | 115 | 45/45 | 70/70 | 115/115 | 0 | 70 / 115 / 115 |
| f16/half/NN | 42 | 29/29 | 8/13 | 32/32 | 10, 0.348 | 37 / 37 / 40 |
| f16/half/NT | 150 | 30/30 | 79/120 | 100/105 | 45, 0.600 | 79 / 109 / 132 |
| f16/half/TN | 30 | 30/30 | 0/0 | 30/30 | 0 | 30 / 30 / 30 |
| f16/half/TT | 150 | 30/30 | 82/120 | 100/105 | 45, 0.722 | 82 / 112 / 128 |

bf16 TN is covered: 65 rows at 16-bit output and 45 at f32 output, with 35 multi-start rows. Two cells have an
indeterminate log loss above 0.693: bf16/half/TN (22 rows) and f16/half/TT (45 rows). The criterion was pooled, not per
cell.

### S2.3 Exact set under three point rules (secondary; not a frozen endpoint) [M]

`tools/steer8/wave2_report.py:point_rules`, on the same 1,442 rows:

* **Wave-1 rule** (solution StaggerU 0 means both axes; otherwise the mapping's non-driver axis only): 900 (62.4%).
* **Structural** (the E2 rule): 1,202 (83.4%).
* **Argmax**: the structural rule plus the frozen probability used as a point rule (p_break < 0.5 means both axes):
  1,346 (93.3%). The 0.5 threshold was not written in `freeze.json`, so this number is secondary.

On f32 output the structural rule alone is 668/671. At 16-bit output it is 534/771 (69.3%), and argmax raises that to
681/771 (88.3%).

### S2.4 Calibration at the tails, and the frozen constants [M; refits are exposed, H]

The determinate classes passed their per-output-type criteria, but both tails are miscalibrated, in opposite
directions for the two 16-bit types. Poisson-binomial tails use the frozen per-row p:

| class | rows | observed | expected | P(at least as extreme) | by output |
|---|---:|---:|---:|---:|---|
| hold (p <= 0.05) | 128 | 9 broke | 3.0 | 0.003 | f16 7 vs 1.7; bf16 2 vs 1.3 |
| break (p >= 0.95) | 483 | 14 held | 2.7 | 5e-7 | bf16 10 held of 99 (exp 1.5); f16 3 of 91; f32 1 of 293 |
| indeterminate | 234 | 127 broke | 121.7 | 0.22 | f16 74 vs 60.0; bf16 35 vs 46.6; f32 18 vs 15.1 |

* **f16 is more visible than frozen, and bf16 less.** I refit on wave 2 by maximum likelihood, at-risk rows only.
  These refits are exposed and post hoc, not a test:
  * f16: c_vis = 1.75, 95% profile interval [1.39, 2.19]; frozen value 1.41.
  * bf16: c_vis = 2.09 [1.67, 2.60]; frozen value 3.98. The bf16 NLL falls from 119.8 to 102.0.
* The two intervals overlap. One constant near 1.9, with the 2^(p_out - 24) factor (an 8x f16/bf16 visibility
  ratio), therefore fits wave 2. The theory's single constant survives. The outlier was the wave-1 bf16 constant,
  which was fit on 3 Equality kernels (S0.1 defect 1), as S0.3 warned.
* [H] for any next wave: freeze one c_vis on wave 1 + wave 2 and test it on fresh kernels. This is not run here.
* The 14 break-class rows that held (S2 decode, `score.json`) have E between 3.0 and 6.5, with P from 0.951 to 0.998.
  Ten are bf16 at 16-bit output. One is f32: w2-00165, bf16 to f32 NT, M=2, N=48, K=4096, 3 starts, GSU 10. It
  compares only 4 elements. The f32 rule treats each of them as visible (p_vis capped at 1), but two rotated fp32
  sums of about 410 bf16 products per split can round identically. One held row in 313 cannot identify a better
  f32 constant.
* The 9 hold-class rows that broke all have E between 0.017 and 0.048, and all are TT or NT with columns at risk.

### S2.5 What this says about the graph [V, M]

* **The structural layer is the graph's existing predicate.** It is `graph/graph-v2.json` edges `breaks:row` and
  `breaks:col` (`SU_eff>=2 and mapping in {0,3} and tiles>=2`) and the node `K_START_SPREAD = min(SU_eff,
  tiles_along(mapping))`. It works only if GSU -1 is first resolved with `calculateAutoGSU`
  (`ContractionSolution.cpp:1815-1890`, 304 CUs, MultipleBufferSingleKernel limit 409600*16). Two places in the code
  pass GSU -1 straight through as 1:
  * `tools/graph_core.py:effective_su` takes `gsu` as given.
  * `tools/graph_core.py:regime` turns GSU -1 into 1, because `max(1, -1)` is 1.
* **Effect of that input on wave 1.** 412 wave-1 rows resolve to more than one split. The wave-1 freeze rule used name
  tokens instead of the graph predicate, and scored 824/1458 exact against 1,094/1458 with the graph predicate (S0.2).
* **The wave-2 test of the predicate with the resolved GSU:**
  * no protected axis broke on a kernel-disjoint sample of 1,442 incumbents;
  * one-start rows were exact 597/597;
  * USO1 held both axes 1442/1442, which is the `clamp:USO1->StaggerU` edge.
* **The `breaks:*` edges mean "at risk", not "will break".** Whether a break shows depends on the output rounding. The
  graph edit is `graph/edits/claude-steer-8-determinism-regime.json`:
  * add a VISIBLE_DIFFERENCE mechanism node;
  * make the GSU input to `der:GlobalSplitU->SU_eff` the resolved auto GSU;
  * record the measured counts.
* **Verdict.** The regime condition held prospectively on every frozen criterion. Its weak part is the visibility
  constant: both tails are miscalibrated, by output type, in the direction shown in S2.4.

## 2026-12-17 10:52 PST - S3: wave-3 freeze, a GSU-corrected visibility layer (before any wave-3 launch) [D]

### S3.1 Why a third wave [M exposed, S]

S2.4 found the frozen visibility constants miscalibrated at both tails, and in opposite directions for f16 and bf16. I
refit on waves 1 + 2 together: 1,278 at-risk 16-bit rows, all exposed. Before running the fit I fixed the selection
rule: choose alpha by 5-fold out-of-fold (OOF) log loss by UID over {0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5}, then fit c
by maximum likelihood.

* **Structural correction [S].** StaggerU rotates the K loop inside each GSU split, and the split partials are reduced
  in a fixed order. The rounding difference should therefore scale with the per-split step count,
  T_split = K / (k_inst x GSU), not with K / k_inst. 334 of the 1,278 rows have a resolved GSU above 1.
* **Fit results** (OOF log loss; "w1 to w2" means fit on wave 1 only, then scored on wave 2):

  | form | constants | OOF | w1 to w2 |
  |---|---|---:|---:|
  | wave-2 frozen form: per type, T^0.5, no GSU | 1.58 / 2.84 refit | 0.398 | 0.408 |
  | GSU-corrected, alpha 0.5 (theory exponent) | one c = 2.90 | 0.371 | 0.352 |
  | GSU-corrected, alpha 0.5, per type | f16 2.68, bf16 3.15 | 0.375 | 0.363 |
  | GSU-corrected, alpha 0.3 (OOF minimum) | one c = 4.96 | 0.360 | 0.322 |

* **Reading.** Once GSU is counted, the f16/bf16 difference disappears: per-type constants add nothing, and the
  2^(p_out - 24) scaling holds. The wave-1 and wave-2 constants agree within about 10% at every alpha. The fitted
  exponent 0.3 sits below the random-walk 0.5. I have no mechanism for that [H], so the theory exponent goes in as a
  frozen comparator. The comparison-count exponent stays at 1 (fitted 0.8 gives NLL 474.6, 1.0 gives 467.0).

### S3.2 Freeze (`orchestration/libsample/wave3/freeze.json`)

* **Primary model:** `tools/steer8/regime3.py`, c = 4.963, alpha = 0.3, one constant for f16 and bf16. The structural
  layer is unchanged from wave 2.
* **Comparators, frozen per row:** the theory exponent (c = 2.904, alpha = 0.5) and the wave-2 model.
* **Sample:** `tools/steer8/wave3_sample.py`, seed 1219, 560 rows (sha256 `a8a91790...`).
  * 16-bit output only. 40 kernels per (output type x bin of primary P(break)), 7 bins.
  * One row per UID. Layouts NT and TT; no NN or TN at-risk kernel remains after the exclusions.
  * Excluded: every wave-1, detaxis and wave-2 UID, the 177 pt-codex-split8 candidates (sha256 `56a96f8a...`, the
    same file as A1), and Stream-K kernels. 6,338 16-bit kernels remain.
* **Predicted driver-axis breaks:**

  | output | primary | 95% interval | theory | wave-2 model |
  |---|---:|---|---:|---:|
  | f16 | 144.3 / 280 | [132, 156] | 134.9 | 116.9 |
  | bf16 | 141.0 / 280 | [129, 153] | 139.4 | 166.6 |

  The wave-2 model's expectation lies outside the primary interval for both types, so the test separates them.
* **Endpoints:**
  * G1: preserved axes 100%.
  * G2: USO1 100%.
  * P1: breaks per output type fall inside the 95% interval.
  * P2: tail counts are within their 97.5% bounds, per type and pooled.
  * P3: the primary log loss is below the wave-2 model's, with a paired bootstrap 95% interval below 0.
  * S1 (secondary): primary vs theory exponent.
  * Stated size: even if the model is exactly right, P1 can fail by chance up to about 10% of the time, and P2 up to
    about 15%.
  * Consequence: only if everything passes does the corrected layer replace the wave-2 constants in the graph edit.
* **Run:** same worker (`wave2_worker.py`, sha `ea37eeff`), host build and libraries as wave 2. The run is untimed.
  The pool was idle; pt-codex-split8 finished its ABBA at 10:41 and plans no more GPU work. split8 is told before
  launch.

## 2026-12-17 10:58 PST - S4: wave-3 result (decoded after the raw publish) [M]

* **Run:** launched 18:51:27Z on the pool clock (about 10:52:19 PST), after the freeze commit `15531118e81` (10:51:45
  PST). All 8 workers exited 0 by 18:52:10Z. 750 W cap and SKU are recorded in `orchestration/libsample/wave3/meta_*`.
  Raw records were committed at `cac1e071fd5` (sha256 `467920d7...`) before decoding. Scored with the frozen
  `tools/steer8/wave3_score.py`; output in `orchestration/libsample/wave3/score.json`.
* **Status:** 560/560 ok. The result IDs map one-to-one onto the sample, with zero drift in any frozen field and zero
  incumbent mismatches.

| endpoint | criterion | result | verdict |
|---|---|---|---|
| G1 preserved axis | 100% | 560/560 | pass |
| G2 USO1 both axes | 100% | 560/560 | pass |
| P1 f16 breaks | in [132, 156] | 138 (expected 144.3) | pass |
| P1 bf16 breaks | in [129, 153] | 146 (expected 141.0) | pass |
| P2 hold tail, f16 / bf16 / pooled | <= 3 / 3 / 5 | 3 / 3 / **6** (expected 0.99 / 0.97 / 1.95) | **fail** (pooled) |
| P2 break tail, f16 / bf16 / pooled | <= 1 / 3 / 3 | 0 / 1 / 1 | pass |
| P3 log loss, primary minus wave-2 model | 95% interval below 0 | -0.025 [-0.067, +0.016] | **fail** |
| S1 log loss, primary minus theory exponent (secondary) | none | -0.030 [-0.045, -0.014] | primary better |

* **Verdict, by the frozen consequence rule.** P2 and P3 fail, so the GSU-corrected constant does not replace the
  wave-2 constants in the graph edit.
* **What did improve.** Calibration in the large per output type passes for the new layer.
  * The frozen wave-2 model's own predictions miss on wave 3, in opposite directions: f16 expected 116.9 (95% [105,
    129]) against 138 observed; bf16 expected 166.6 ([155, 178]) against 146 observed. This is a secondary reading
    of a frozen prediction, not a pre-registered endpoint.
  * Counting the rotation per GSU split removes the f16/bf16 split that motivated the per-type constants.
* **What did not improve.**
  * The low tail still under-predicts. Bin 0: 6/80 broke against 1.95 expected. Bin 1: 18/80 against 10.9.
  * For f16 the curve is too steep at both ends. Bin 1: 12/40 against 5.9. Bin 5: 24/40 against 35.5.
  * Three of the six hold-class breaks have large GSU (50, 101, 15 at K = 65,536 or 32,768). Their wave-2-model
    probabilities were 0.24, 0.14 and 0.11, so the per-split correction may over-correct at large GSU.
* **Exploratory [H; wave 3 now exposed, not a test].** Two refinements give only small gains on wave 3: adding GSU
  reduction steps to T (T = K/(k_inst x GSU) + GSU), and an overdispersed link P = 1 - (1 + E/3)^-3. Fit on waves
  1 + 2, both together take the wave-3 log loss from 0.491 to 0.483. Too small to adopt.
* **Bottom line for the visibility layer.** It is informative: on wave 3 the log loss is about 0.49, against 0.693 for
  the observed base rate (284/560 broke). But its tails are not reliable.
  * "Hold" (p <= 0.05) broke 9/128 (7.0%) on wave 2 and 6/80 (7.5%) on wave 3, under two different constant sets.
  * "Break" (p >= 0.95) held 14/483 on wave 2 and 1/80 on wave 3.
  * Treat any exact-set claim at 16-bit output as a probability with roughly an 8% floor in the hold class.

## 2026-12-17 10:58 PST - S5: cross-architecture claim on gfx1201 [M, R]

* **Frozen claim** (`orchestration/libsample/wave2/freeze.json:cross_arch`, 10:28:36 PST): in pt-codex-gfx1201-axis's
  `6c9f4bd0b13` frame, the 392 f32-destination rows with starts >= 2 break the driver axis in at least 95% of gated
  rows. Predictions sha256 `485e1783...`.
* **Data:** `orchestration/ledger/libsample_gfx1201.jsonl` at pt/codex-gfx1201-axis `18cf37fd0d3`, sha256
  `9d9f8536...`. The session is DONE: 1,300/1,300 attempted, 1,297 valid.
* **Result: pass.**
  * 391 of the 392 rows were gated ok. The other one, g0001, is invalid (diagnostic on stderr).
  * The driver axis broke 391/391, and no protected axis failed in this scope.
  * Exposure: 9 of the 392 rows (g0001, g0003, g0004, g0008, g0014, g0015, g0018, g0019, g0026) were published at
    `0233d078959` (10:24:26 PST) before my freeze. Without them the result is 383/383.
  * gfx1201-axis's own S1 scope (391 rows, g0001 excluded) gives the same 391/391.
* **gfx1201-axis whole-frame results** [R, their STATUS]:
  * protected axes 1,833/1,833; exact sets 1,134/1,297; USO1 1,297/1,297;
  * active driver breaks: f32 391/391, f16 140/184, bf16 67/186;
  * all 163 exact misses were extra matches, meaning at-risk axes that held. That is the visibility outcome, not a
    rule failure.
* **Reading.** The structural layer (graph `breaks:row/col` with the resolved GSU) holds on an RDNA4 part with no
  protected-axis exception. With an f32 output every at-risk axis breaks, as on MI300X (310/313).

## 2026-12-17 10:58 PST - Verdict (phase 8 (d), claude-steer-8)

* **Structural layer: yes, on tested inputs.** This is the regime condition for the determinism edge: starts =
  min(SU_eff, tiles along the StaggerUMapping driver). SU_eff is the device clamp of StaggerU against the per-split
  loop count, with GSU -1 resolved by calculateAutoGSU.
  * Protected-axis breaks: none. MI300X waves 2 and 3: 1,442 + 560 kernel-disjoint incumbents, 0 breaks. gfx1201:
    1,833 protected axes, 0 breaks.
  * One-start rows are exact: 597/597.
  * USO1 protects both axes: 1442/1442, 560/560 and 1,297/1,297.
* **f32 output: the at-risk axis breaks**, with probability at least 0.95 as frozen. Observed 310/313 on MI300X and
  391/391 on gfx1201.
* **16-bit output: a visibility layer is required, and it is only approximately calibrated.**
  * It passed every frozen wave-2 criterion: determinate classes at least 95% per output type, indeterminate log loss
    0.604.
  * Its tails are off: about 7% of hold-class rows break.
  * The GSU-corrected single constant fixed calibration in the large (wave-3 P1). It failed the pooled tail (P2) and
    did not significantly beat the wave-2 constants on log loss (P3), so the graph edit keeps the wave-2 constants
    and records the failure.
* **Process defects, all disclosed before decode:**
  * A1: 25 rows overlap the split8 frame. Every endpoint changes by at most one percentage point without them.
  * Clock offset: the pool clock is about 52 s behind the workstation. Both launches were after their freeze
    commits.
  * Timestamps: two steering headings were dated 4 to 6 minutes ahead of the true time. Both are corrected in the
    targets' files from the file mtimes.

## 2026-12-17 10:59 PST - S6: steering close-out [R, M]

* **pt-codex-poolbatch: DONE** (finalize clean, its STATUS). Wave 2 reused its batched path at about 45,700
  rows/hour.
* **pt-codex-review-9: DONE.** It independently replayed wave 1 and wave 2, identical on every number with and
  without A1. Its pre-score requests are implemented in `tools/steer8/wave2_validate.py`. It finished before wave 3
  and before split8's scoring, so neither has an independent review-9 replay.
* **pt-codex-gfx1201-axis: DONE.**
  * 1,297 valid; protected axes 1,833/1,833; USO1 1,297/1,297.
  * All 163 exact misses are at-risk axes that held.
  * My frozen f32 claim passes (S5).
* **pt-codex-split8: DONE.**
  * Locked ABBA ran after its freeze `a281a3b5082`, on an idle pool, not overlapping waves 2 or 3: 43/57 bodies
    timed, 14 not launched, zero replacements.
  * I recomputed its primary independently on CPU from `graph/split8/scores.json` at `27c09f1fbe6`, with my own code,
    and it matches:
    * median absolute log error: ext 0.33955 vs zero 0.61701, gap -0.27746;
    * 10,000-draw body bootstrap, seed 81057: [-0.40435, -0.15811];
    * signs 43/43; all 43 ext prices below the measured change by more than one floor;
    * on the 22 natural splits ext is worse than zero (0.37805 vs 0.35385).
  * This is the first held-out magnitude win over zero on record. It comes from forcing splits on kernels the
    library does not split; it is not a gain over automatic GSU, and the prices are biased (one-sided error).

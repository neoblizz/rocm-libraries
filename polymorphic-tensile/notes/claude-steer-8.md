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

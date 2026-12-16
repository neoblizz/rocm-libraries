# Does a shorter B reuse distance close the column-only transpose gap?

## Forecast freeze, before implementation or any new device observation

One test on the **same** 10132 kernel: replace the 8×8 workgroup exchange by
`WorkGroupMapping=1` and halve `strideShift` from 2 to 1. The aim is to match
the **issued bytes** over which a panel must survive, not to restore 32
rotations with eight row tiles. No packing, search, replacement, or split.
The competing address-class model predicts a loss, not parity.

**[V] Correct baseline.** The +3.453% is **T/A**, not the cost of merged
E1g. A = shipped stagger-on (`uso=0`, not two-sided USO); N = another A.
E = merged `uso=2` (E1g). T = the earlier private band cap **and** tile
exchange, not a shipped path. P = this proposal on E; outside the treatment
P is E. `notes/codex-col-parity.md:417–441` uses physical C=F (band cap)
and R=T on square; kv8192 F/A +6.592%, T/F −2.895%, T/A +3.453%
[3.100,3.975]. The four other T/A repairs failed a 1 pp null-SD ceiling.
`data/uso_col_parity_inproc_summary_gfx1201.csv` (key `h10132-kv8192`)
reports E1/A +5.619%, different protocol. E1g keeps those single-problem
words (`notes/uso-col-parity.md:§8.4`). No historical intervals are pooled.

At `0b9ed7ad655`, TL = `projects/hipblaslt/tensilelite`, G = `TL/tensilelite`.
The two handoffs are **alternatives** in `TL/src/ContractionSolution.cpp:
calculateAutoStaggerU`, not stackable gains (review `86dcf7db27b:polymorphic-tensile/
notes/codex-review-2.md`, rounds 69, 91, 93). The narrow guard on
`6a55be3ebd7` (`:useTwoTileColumnBand`) admits only one other UID, not these
five calls. E1g (`423a131c1c6`, merged `3cf4e8a8820`) on the three FP8
16×8 grids emits SU8; on the 8×16 and 8×64 FP16 grids it leaves SU32.
The experimental F packs SU8 everywhere here. On FP16, `x < 8` makes
SU8 and SU32 different packets but identical K walks at the same shift.
E1g and F both force mapping zero. None of this establishes equality of D.

### Graph trace [V, D]

`python3 -B polymorphic-tensile/tools/col_transpose/forecast.py` uses `git show`
of the two frozen model revisions, not a mutable rollout or measured clock.
`graph/edits/codex-col-transpose-issue-lag.json` holds full pins, edits, state,
prices, graph paths and commit IDs. Predictions are device time deltas in %,
positive = slower. These hypotheses use the prior observations in designing
the mechanism; they are not a blind test on new geometries.

* `G/KernelWriterAssembly.py:graWorkGroup,declareStaggerParms,calculateStagger`
  and `G/Components/WorkGroupMappingAlgos.py:DefaultWGM`: with one split,
  the K start is `(driver & (SU_eff−1)) << shift` **steps**, driver y for A,
  destination x for E/T/P. `SU_eff` halves to fit `K/DU`. With 8 M tiles,
  8-wide full N bands and serial `64q+8i+j`, WGM8 issues `(i,8q+j)`.
  T swaps the low three bits to `(j,8q+i)` (`tools/col_ring/square.py:check_map`).
  **That is exactly the WGM1 bypass**, not just the same histogram. No extra
  instructions required. Not true on the FP8 16×8 grid. For the hot problem,
  A has 32 global starts vs 8 under E/T/P. WGM cannot increase that bound.
* Graph-core `0f454eb8040:polymorphic-tensile/graph/graph-v2.json` and
  `tools/graph_core.py:predict,_mechanism_state,log_cost`: rewire driver →
  `K_START_SPREAD`; WGM → `CONCURRENCY_WINDOW` → `SHARED_OPERAND_REUSE`.
  In the first 64 issued groups A and E have 8 starts, 8/8 nominal A/B
  classes and reuse excess 3.5. Core prices E/A at zero. This loses the
  **order** of the starts and which side loses simultaneous reuse. P has
  just 4/4 classes under the 256 B assumption; core prior P/A +0.009%.
* `5184050d3c3:polymorphic-tensile/tools/codex_graph_external.py:issue,cohort,
  rdna_prices` and `codex_graph_model.py:coincidence`: the 8×8 cohort
  loses 28 K steps of simultaneous panel reuse **on A** originally and
  **on B** after the rewire. Same lag bytes there. Global same-bin pair
  density goes from .0607 to .1233 at kv8192. With the peer's unfitted
  half exposure this gives E/A +3.181%, T/A +3.210%; it misses T/E.
  Applying that same lag and 256 B alias formula to the shorter step
  (without T's setup) predicts **P/A +4.982%**. A real falsifier.
  No assertion about physical channels, hashing or observed residency.

### Added mechanism [H, P]

`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/
gfx1201/GridBased/gfx1201_Cijk_Alik_Bljk_HHS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml`
(`SolutionIndex: 248`, line 72458): MT128², DU32, 128 threads, GRVW8,
MIWaveGroup 2×2, 4 A and 8 B vector loads, LDS A vs direct-to-VGPR B,
prefetch 2. Issued elements / unique panel step = `loads × threads × GRVW /
(MT × DU)` = **1 vs 2**. These are requests, not misses or DRAM bytes.
The older linked loop counts agree (`notes/codex-col-parity.md:180–199`).

`tools/col_transpose/forecast.py:compensation,load_pressure,price` adds an
issue-weighted lag downstream of shared reuse. Model a streaming right
operand when its size reaches the graph's 64 MiB last-cache parameter.
Count a 64-workgroup cohort (proxy, not measured). Let `volume` be full
unique panels per cohort weighted by load fanout, plus D. `lag` is the
sum over those panels of the minimum cyclic phase span times issued bytes
per step. At kv8192, volume = 8 + 16 + 2 = **26 MiB**; lag A = 8×28×8 KiB
= 1.75 MiB, E/T = 8×28×16 KiB = 3.5 MiB. To restore the first lag, the
new B interval must be `4 × 1/2 = 2` steps, exactly PGR, or **128 B**.
Hence shift 1; still eight starts, span 14, each start independent of y.
Do not shrink it further. This deliberately tests whether shorter reuse
wins over losing nominal address diversity.

Price log time by `(.5 + .5 × r) × log((volume+lag)/(volume+lag_A))`,
where `r` is the fraction of adjacent equal K starts within windows:
56/63 on E and zero on T/P. This interpolates half exposure for interleaving
to full for serialization; neither the exposure nor the cache threshold
is a hardware fact. Below the capacity gate predict no exposed lag cost.
Add the peer's `4/(loop_instructions_per_step × steps)` time fraction for T
only. No credit for skipping WGM divisions. This model cannot price true
cache-hit rates, scheduling, saturation or dispatch overhead.

|cell (M=1024, K=4096 TN)|full → scoped|E/A|T/A|P/A|P/T|P/E|
|---|---:|---:|---:|---:|---:|---:|
|bb512|1514 → 13|0|+0.102|0|−0.102|0|
|fb512|7886 → 52|0|+0.102|0|−0.102|0|
|ff512|9468 → 91|0|+0.102|0|−0.102|0|
|kv2048|10132 → 365|0|+0.028|0|−0.028|0|
|kv8192|10132 → 365|+5.946|+3.134|0|−3.039|−5.612|

### Frozen targeted protocol [P]

1. Only candidate: gfx1201 UID 366143595750346751 on **one** dense,
   static-grid, single FP16 TN 1024×8192×4096, beta-zero, no epilogue,
   GSU1, no mapping or stagger overrides. E `02200001/08010008` →
   P `01200001/08010001` hex (stagger word/WGM word; `TL/src/ContractionSolution.cpp:
   calculateInternalArgs`). A `22200001`, T `02080001`, both WGM8.
   No device code change for P. Rebuild baseline, repeat, compare assembly
   with the historical T intervention before any device test. Pattern check
   skipped: harness database unset.
2. Verify library calls (UID, index, actual kernel, object, grid, full packet),
   then replay at common addresses. Three repeats of an exact full reference,
   repeated-column wide and general fills. All finite and repeatable. Require
   zero elementwise bit differences across columns for every column arm;
   A/N must demonstrate sensitivity. Require E=T in all D bytes. Check P on
   kv8192 against a validation-only same-order reference (shift 1, WGM8),
   not against the former order. Require P=E elsewhere. No across-M claim.
3. Use 32 short locks per cell, interleaved, each under `gpu-lock.sh` after
   idle check inside the lock. Time A,E,N,T and also P on kv8192. Every
   cyclic rotation of the arm list and its reverse, each appended with
   its mirror, once per lock (8 or 10 ordered blocks). Warm each slot;
   seven HIP event batches per slot, 64/12/4 launches per batch for FP8/
   kv2048/kv8192. Idle between acquisitions, not inside ABBA. No slot
   rejection or adaptive stopping. Recheck general outputs before timing.
4. Use the median of the seven events, mean of an arm's two mirrored slots,
   then the geometric mean of the paired ratios across a **complete lock**.
   Primary = median % over locks and two-sided ≥95% sign interval (assumes
   independent acquisitions). Fresh floor = sample SD of N/A lock deltas
   in pp. Tie only if the entire interval lies within ±floor, the null is
   centered within that band and the floor ≤1 pp. Report resolved signs
   separately; noisy is not equivalent. Check alternate N denominator,
   event means and order. No new knob trial or substitution on failure.
   No product enable on a loss or an unresolved test.

## CPU preflight, December 16 [V, M]

* Patch branch `pt/handoff-col-transpose` over `5c170e12a33`: code
  `243b930cca9`, `TL/src/ContractionSolution.cpp:useShortColumnStagger,generateSingleCall`.
  This is the generated, single, universal-args path used by `:solve`, not
  a ranking rule or a change to shared stagger caches. Resolve first, check
  the UID, problem, architecture, modes and overrides, then change two local
  fields before logging and packing. Both debug instantiations use the same
  check. Exclude grouped, custom, persistent, cluster, split and overridden
  launches. No library reindexing, new arguments, extra LDS, device code,
  workspace or packing. This is a candidate, not authorization to ship it.
* On the local workstation, `tools/col_transpose/build.sh native`, `client`,
  `baseline`, `square` (Release, ROCm 7.2.26015; four filtered TN logic
  files). `tools/col_transpose/images.py:assembly,baseline,square` compared
  820/820 normalized `.s` files, four byte-identical A/A image pairs and the
  pinned full/scoped metadata. The five-symbol T build reproduced the **old**
  baseline and square manifest, including linked loops and resources
  (`tools/col_ring/square.py:check`, `tools/col_ring/report.py:PUBLISHED`).
  The four panel UIDs each issued 8 A and 16 B `buffer_load_b128` in two
  steps. For 10132: 256 VGPR, 82 SGPR, 25,600 B fixed LDS by assembler
  declarations. P uses A's image, not T's. The initial native wrapper
  reported a shell error after both build targets completed; the binaries
  are bound in `data/codex_col_transpose_build.json:2–9`.
* On the patch branch `tools/col_transpose/build.sh handoff` then `coverage`;
  `build/handoff/coverage` passed **31/31** CPU tests. New test `d02580920be`,
  `TL/tests/ContractionSolutionCoverage_test.cpp:ShortColumnStaggerIsLocalToOneLaunch`,
  failed as intended against the release host (both words on both target
  calls, only); verified dynamic libraries with `ldd` and `LD_LIBRARY_PATH`.
  `size -A` on `libtensilelite-host.so.1`: `.text` 4,747,032 → 4,748,584 B
  (+1,552), `.rodata` 207,144 B unchanged; `stat -Lc %s` 8,771,480 →
  8,773,280 B (+1,800). Build-specific, not a host latency measurement.
* `tools/col_transpose/run.py:main,fingerprint` via `run.py bind --candidate
  243b930cca9` froze the two hosts, common front end, client,
  sources and device artifacts before gates. Review round 152 at
  `a8023b7860e:polymorphic-tensile/notes/codex-review-2.md:5566` found
  that a coordinated exact-as-columns substitution passed the first reader.
  `tools/col_transpose/checks.py:replay` now rejects cross-fill digest
  reuse, even replacing both hashes on every trial in an entire equality
  group. Exact and general `0 -1` fields never count as column evidence.

## Launch and bitwise gates, December 16 [M]

On the local gfx1201 workstation (RX 9070 XT), `python3 -B
tools/col_transpose/run.py verify` passed all five cells **before**
`run.py bench`. Both use one `tools/codex_remap/locked.sh` →
`orchestration/gpu-lock.sh` per acquisition. `rocm-smi --showuse` was
unavailable under WSL; the wrapper also required no known GPU workload
and no open device via `fuser`. No live clock or thermal trace. HIP reported
32 multiprocessors, 2,520,000 kHz nominal, runtime/driver 70226015.
The last two numbers are version codes, not clocks.

`data/codex_col_transpose_gates.csv` rows **2–6, 7–11, 12–16, 17–21,
22–27**, respectively. `tools/col_ring/client.cpp:probe,Image` checks
the supported public algorithm, actual index/UID, name and zero workspace,
and the module function name. `tools/col_ring/evidence.py:Trace.probe` and
`tools/col_transpose/checks.py:check_probes,replay` match the loaded bundle,
actual launch log, 208 packet bytes (normalizing only four checked pointers),
replay image, symbol and packet hashes, grid, and output against those
probes. `tools/col_transpose/score.py:gate_table` commits to all original
gate records. The separately probed patched `uso=0` call matched A. N
reuses A's packet. T alone used the square image with fixed SU8. V used
the original host with a stride-shift override; P used the patched host
**without** overrides. These are explicitly pinned calls, not selection
evidence.

For kv8192, actual index **365**, UID **366143595750346751**, 512 groups
of 128 threads in every arm. Rows 22–27 show A `22200001/08010008`, E
`02200001/08010008`, T `02080001/08010008`, P `01200001/08010001`, V
`01200001/08010008`. E=T and P=V bit for bit on all three fills; P **differs**
from E on general and replicated inputs. Thus P preserves the column contract,
not the old matrix. Off target, P=E in packet and output, not just timing.

`tools/col_ring/client.cpp:fill,Inputs::validate` and
`tools/col_transpose/client.cpp:replay` check an exact integer product,
finite full outputs after poisoning, repeatability and byte equality within
each order group. On the wide fill with B column 0 copied to every column,
**zero** elements differed from column 0 in each column arm on all three
trials. A and N had 427,840 / 431,104 / 436,160 / 30,720 / 137,472 such
elements (first mismatch at column 64 for FP8 and 128 for FP16). All were
repeatable, even A. This is evidence of column differences, not run-to-run
randomness. Four real-gate mutation suites passed before timing, including
both coordinated hash substitutions (`tools/col_transpose/test_checks.py:
test_exact_cannot_be_replicated_columns`).

## Reusable graph rule [D, H]

`graph/patterns/col-transpose-issue-lag.json` is a `recovery-pattern/1`
catalogue entry, **not** a new canonical price or a policy change. Graph-core
reserves priced entries for its own schema (`ba543d92523:polymorphic-tensile/
tools/graph_core.py:load_patterns,pattern_lookup`). Remove the y-dependent
start to require column uniformity. Where the eight x tiles cannot replace
the original starts, first recognize that the private permutation already
exists as WGM1; then compensate the doubled B request count with a half
interval. This substitutes **time separation**, not the number of starts.

`python3 -B tools/col_transpose/pattern.py [CELL.json]` takes the pattern's
`regime.equals` fields plus integer M, N, K. It derives the fanout from
actual load counts, checks full tiles, the **halving** clamp, the window
and the capacity gate, calls the frozen `forecast.py:compensation`, and
prices A, E, P for that geometry without reading measured deltas. The
catalogue deliberately narrows the general forecast to a 128² profile.
One extra eligibility check matters outside the panel: `K/DU=40` gives
`floor(40/4)=10` but SU_eff=8, so the lost-start premise fails. The
standalone check rejects that case and the kv2048 geometry, reproduces
the kv8192 prices, and recognizes a synthetic N=16384 shape. The latter
is a CPU structural test only. Neither it nor a shape match asserts host
eligibility or device performance. `enable` is always false. Reviewer
round 154a (`88727d31db6:polymorphic-tensile/notes/codex-review-2.md:5660`)
also reproduced the host guard and 0/43 admitted synthetic corruptions.

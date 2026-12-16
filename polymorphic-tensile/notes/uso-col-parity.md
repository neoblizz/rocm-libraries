# uso-col-parity: column-only USO at parity with StaggerU-on (gfx1201)

Session `uso-col-parity`, branch `pt/uso-col-parity`, base `b8d9dffca67` (polymorphic-tensile after
the uso-column-mode and codex-ws merges). Local gfx1201 workstation (RX 9070 XT, 64 CUs, ROCm 7.2,
WSL). Labels: [V] verified in code or data, [M] measured, [H] hypothesis, [P] prediction committed
before the measurement it predicts.

Sections 1-5 were written and pushed **before any timing of the edit**. Section 6 holds the results.

## 1. The parameter graph of a column-mode launch

The node that column mode changes is `K_START_SPREAD` (notes/graph-delta.md section 1): `S`, the
number of distinct per-workgroup K-start offsets. Its inputs, in code:

| node / edge | meaning | code |
|---|---|---|
| `SU`, `shift`, `mapping` | packed into internalArg0 bits [7:0], [12:8], [15:13] | host `tensilelite/src/ContractionSolution.cpp:2130-2144`; device decode `tensilelite/tensilelite/KernelWriterAssembly.py:8499-8503` [V] |
| `loops` | `OrigLoopCounter` = floor(K / DepthU) (then split by GSU) | `KernelWriterAssembly.py:10097-10115` (`_calculateOrdinaryLoopNumIter`, then the GSU component, then the copy) [V] |
| `SU_eff` | device clamp: SU halves while `loops < SU << shift` | `KernelWriterAssembly.py:8508-8517` [V] |
| driver edge | mapping 0 -> `WorkGroup0` (M tile), 1 -> `WorkGroup1` (N tile), 2 -> `WorkGroup2` only with >2 batch indices (else the constant -1), 3 -> serial WG id, 4 -> -1 | `KernelWriterAssembly.py:8523-8555` [V] |
| offset | `((SU_eff - 1) & driver) << shift` iterations | `KernelWriterAssembly.py:8518-8521`, `:8557-8561` [V] |
| `S` | distinct offsets = `min(SU_eff, R)` for a power-of-two `SU_eff` and a driver that takes `R` consecutive values (`R` = tiles0 for mapping 0, tiles1 for mapping 1) | `tools/uso_col_parity.py` `spread()`, arithmetic checked by `selfcheck` [V] |

Merged uso=2 (`ContractionSolution.cpp:1712-1758` before this session: only `mapping := 0`) is a
**rewire of the driver edge** from the N tile to the M tile that leaves `SU` and `shift` alone. That
rewire also moves the node value: `S_ship = min(SU_eff, tiles1)` becomes `S_col = min(SU_eff,
tiles0)`. Column safety only needs the driver edge (the K order then depends on the M tile alone);
the change of `S` is a side effect, and it is where the residual cost sits (section 2).

Classes of a shipped entry under uso=2 (`tools/uso_col_parity.py`, every gfx1201 logic file,
250,104 size entries, 0 origami-dynamic, 353 skipped for missing parameters) [V]:

| class | rule | entries | share |
|---|---|---:|---:|
| inert | `SU_eff <= 1` | 65,506 | 26.19% |
| null | shipped mapping 0 (uso=2 launches the shipped word) | 156,280 | 62.49% |
| inert-flip | mapping 1, `S_ship = 1` (shipped stagger spread nothing) | 1,993 | 0.80% |
| over | `S_ship >= 2`, `S_col > S_ship` | 4,637 | 1.85% |
| equal | `S_col = S_ship >= 2` | 16,465 | 6.58% |
| under | `S_col < S_ship` | 5,223 | 2.09% |

Only mappings 0 and 1 occur in the gfx1201 logic (201,085 and 49,019 entries) [V].
Per-file breakdown: `data/uso_col_parity_population_gfx1201.md`.

## 2. Attribution of the residual column cost (the five active repairs)

The +3.76% figure from notes/uso-column-mode.md and notes/uso-fp8-r2.md section 6 is the paired GM of
COL/OFF over the five cells where uso=2 actually moves a K offset ("active repair", S >= 2;
`data/uso_r2_colmode_summary_gfx1201.txt`). Each cell, through the graph:

| cell (TN, tokens) | pin | MT x DU | SU/shift/map | tiles0 x tiles1 | SU_eff | S_ship -> S_col | class | COL/OFF [M] | ON/OFF [M] |
|---|---|---|---|---|---:|---|---|---:|---:|
| f8/f8->f32 llama3-8b-kv 512 | 9468 | 64x64x128 | 32/1/1 | 16 x 8 | 16 | 8 -> 16 | over | +1.69% | -0.67% |
| bf8/bf8->f32 llama3-8b-kv 512 | 1514 | 64x64x128 | 32/1/1 | 16 x 8 | 16 | 8 -> 16 | over | +1.13% | -0.95% |
| f8/bf8->f32 llama3-8b-kv 512 | 7886 | 64x64x128 | 32/1/1 | 16 x 8 | 16 | 8 -> 16 | over | +1.09% | -0.92% |
| f16 llama3-8b-kv 2048 | 10132 | 128x128x32 | 32/2/1 | 8 x 16 | 32 | 16 -> 8 | under | +8.27% | +12.39% |
| f16 llama3-8b-kv 8192 | 10132 | 128x128x32 | 32/2/1 | 8 x 64 | 32 | 32 -> 8 | under | +6.85% | +6.32% |

M = 1024, K = 4096 for all five; `SU_eff` from 32 loops (DU 128) and 128 loops (DU 32) [V,
`tools/uso_col_parity.py selfcheck`].

**Over cells (fp8 kv-512) [M, H].** The measured cost is monotone in `S` on this kernel: S = 1 (ON)
-0.67..-0.95%, S = 8 (OFF) 0, S = 16 (COL) +1.09..+1.69%. So the shipped stagger already costs
about 0.8% here and column mode doubles the count. Attribution: the node value `S` (8 -> 16), not
the driver edge [H-S]. The alternative is that the edge itself costs something: which operand is
read in lockstep by the workgroups that share an offset (B under mapping 1, A under mapping 0;
these kernels load B direct-to-VGPR, `DTVB1`) [H-R]. The two hypotheses make different predictions
for edit E1 below.

**Under cells (10132) [V, M].** `S_col = min(32, tiles0 = 8) = 8`. A column-safe K order is a
function of the M tile alone, so no assignment of K-start rotations can give more than tiles0 = 8
distinct orders. That holds for any SU, shift or WGM (WGM only permutes which tile a workgroup
id gets; under mapping 0 the driver is the post-remap M tile, `KernelWriter.py:3192` remap before
`:3564` stagger). **This is a structural wall: parity on 10132 is out of reach for every column-safe
K-start stagger of this kernel** [V by construction]. What the extra cost is made of (too few
concurrent K phases vs the swapped lockstep side) is not settled. At kv8192, COL (S = 8) is no better
than ON (S = 1), which a pure start-count account does not explain [M, H].

## 3. Edit E1: keep the shipped start count on the M axis

E1 is a node-value edit on top of the merged driver rewire. Under uso=2, with shipped mapping 1:

```
loops   = K / DepthU                    (only when exact: GSU 1, not persistent, 1 sum index,
                                         K % DepthU == 0, no fused A2A; else E1 is off)
SU_eff  = device clamp of SU            (KernelWriterAssembly.py:8508-8517, mirrored)
S_ship  = min(SU_eff, tiles1)   S_col = min(SU_eff, tiles0)   (calculateGrid tiles)
P       = ceil_pow2(S_ship)
if S_ship >= 2 and P < S_col:  SU := P  (the clamp leaves P unchanged: P <= SU_eff)
mapping := 0                            (the merged rewire, unchanged)
```

Code: `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1712-1758` (in
`calculateAutoStaggerU`, so selection, the launch obstacle check `:7396-7409` and the grouped path
all see the same triple). Test: `clients/tests/src/row_uniformity_gtest.cpp`
`UsoColumnOnlyKeepsTheShippedStartCount` (passes on the E1 library and fails on the merged one) [V].

Properties [V by `tools/uso_col_parity.py selfcheck`, exhaustive over a grid of shapes and tiles]:
- Column-safe by construction: the driver stays `WorkGroup0`, and only the mask width changes.
- `S_ship <= S_E1 < 2 * S_ship`. When `S_ship` is a power of two, `S_E1 = S_ship` and the offsets
  are exactly the shipped set {0..S_ship-1} << shift, with the driver moved to the M axis. So E1
  never creates an under-spread entry.
  *Correction (codex-review-2 via ORCHESTRATOR 06:42, applied before scoring):* the same set
  does **not** mean the same number of workgroups per offset. Those counts are equal only when
  tiles0 and tiles1 are multiples of S. Of the 1,245 power-of-two restorations, 632 have unequal
  per-offset counts and 613 equal ones [V, `tools/uso_col_parity.py` population CSV]. Example:
  Equality `gfx1201_Cijk_Ailk_Bljk_HHS_BH_HAS_UserArgs.yaml` pos 23, M16384 N512 K4608
  MT96x128x32, tiles 171 x 4: shipped 171/171/171/171, E1 172/172/172/168. Every measured over
  cell is divisible (fp8 kv-512 16 x 8 with S 8; pins 32/64/224 x 2 with S 2; 10614 16 x 2 with
  S 2). This has no bearing on the column clause.
- It fires only inside class over: **2,723 of 250,104 entries (1.09%)**. This is a *static
  estimate* from the logic files: GSU <= 0 (auto) is scored as 1 offline, while the C++ rule
  resolves GSU at launch and skips E1 when it is > 1. All 2,723 have K % DepthU == 0. That is 1,245 exact
  restorations (power-of-two `S_ship`) and 1,478 round-ups (for example 5 -> 8, 3 -> 4). The other
  1,914 over entries are left alone, because there `P >= S_col` and the merged uso=2 word already
  has the fewest starts a power-of-two mask allows (for example 15 -> 16). For the other 247,381
  entries the launch word is the merged uso=2 word, byte for byte.
- Round up, not down. The measured cost of too few starts (10132: 16 -> 8, +8.27%) is larger than
  the cost of too many (fp8 kv-512: 8 -> 16, +1.1..+1.7%), and ON-vs-OFF on the 11 inert-flip cells
  shows that adding starts where the shipped launch had none is worth -22% (summary file above).
  E1 never touches inert-flip entries (S_ship = 1).

E1 is the minimal edit. It is one node value of the incumbent's own parameters, no kernel
substitution, no new code path in the kernel, and no search over values.

## 4. Predictions [P] (committed before timing)

Arms: **OFF** = uso 0 (StaggerU on, shipped); **COL** = uso 2 with the merged library (host
libraries copied before the E1 rebuild, same device code objects); **E1** = uso 2 with this
branch's library; **OFFc** = uso 0 with the merged library (cross-library A/A partner of OFF; uso 0
is untouched by E1). The A/A floor of a cell is the median |OFFc/OFF - 1| of its kept reps.

Launch words (internalArg0; low bits = GSU 1):

| cell | OFF | COL | E1 [P] |
|---|---|---|---|
| fp8 kv-512 (9468, 1514, 7886) | 0x21200001 | 0x01200001 | **0x01080001** (SU 8) |
| 10132 kv2048, kv8192 | 0x22200001 | 0x02200001 | 0x02200001 (= COL) |
| gate128 (llama3-8b-gateup 14336x128x4096, heuristic 10475) | 0x01200001 | 0x01200001 | 0x01200001 |
| pin 10555 at 512 tokens (70b-gateup, 70b-q, 8b-q) | 0x22200001 | 0x02200001 | **0x02020001** (SU 2) |
| pin 10614 llama3-8b-kv 512 | 0x22200001 | 0x02200001 | **0x02020001** (SU 2) |

Timing, per cell (Δ = paired ratio - 1, ABBA-symmetric means per rep, median over reps):

| cell | E1 vs OFF [P] | E1 vs COL [P] | falsifier |
|---|---|---|---|
| fp8 kv-512 x3 (over 8 -> 16) | within the A/A floor (|Δ| <= max(floor, 0.3%)) | -1.1..-1.7% (= -(COL/OFF)) | E1 vs OFF above +max(floor, 0.3%) on 2 or 3 of the 3 cells rejects H-S: the rewired edge (H-R) carries the cost |
| 10555 @ 512: 70b-gateup, 70b-q, 8b-q (pins, over 2 -> 32) | within the floor | about -(COL/OFF): -11.8%, -6.5%, -3.2% (uso-column-mode pin means) | E1 close to COL instead of OFF supports H-R |
| 10614 kv 512 (pin, over 2 -> 16) | within the floor (noisy cell) | **positive**: E1 gives back COL's gain (COL/OFF was -28.9% mean, -15.1% on minima) | E1 keeping COL's gain means the gain is not carried by `S` |
| 10132 kv2048, kv8192 (under) | = COL/OFF (about +8.3%, +6.9%): the wall | within the floor (identical word) | any word difference, or E1 vs COL outside the floor |
| gate128 (null) | within the floor | within the floor | any internalArg0 difference, any D digest difference between OFF, COL and E1, or Δ outside the floor |

Correctness [P]: the column clause holds (one distinct column hash of N) for every timed solution
under E1. For gate128 and 10132, the E1 D digest equals the COL digest, and for gate128 also the
OFF digest. For the over cells, the E1 D differs from COL (a different K order) but is column-uniform.

*Annotation (codex-review-2 via ORCHESTRATOR 06:42, written before any scoring; the forecast
above is kept as committed):* the "E1 vs COL" column above is the wrong arithmetic. If E1/OFF = 0,
then E1/COL = 100 * (1 / (1 + COL/OFF / 100) - 1), not -(COL/OFF). From the prior COL/OFF figures,
the exact values are fp8 kv-512 -1.66 / -1.12 / -1.08%, and pins 70b-gateup -10.55%, 70b-q -6.15%,
8b-q -3.12%. The scorer (`tools/uso_col_parity.py report`) uses the exact form with this run's own
COL/OFF: the E1-vs-COL prediction holds when |E1/COL - 100 * (1 / (1 + COL/OFF / 100) - 1)| <= tol,
where tol = max(A/A floor, 0.3%).

Aggregate [P]: across the five active repairs, the E1 GM of E1/OFF ≈ (1.0827 * 1.0685)^(1/5) - 1 ≈
**+2.96%**, down from +3.76%. All of that remainder is the 10132 wall. **Parity is predicted on the
over class and predicted unreachable on the under class.**

Optional diagnostic D1 (run only if time remains; it does not change any deliverable). Arm COLs0 is
COL with `TENSILE_FIXED_STAGGERU_STRIDE_SHIFT=0` on the two 10132 cells. That moves the 8 column
starts from 4-iteration spacing (256 B) to 1-iteration spacing (64 B). If the 10132 cost is too few
concurrent K phases (channel spread), COLs0 is slower than COL. If it is the B-side reuse span of
the rewired edge (28 -> 7 iterations), COLs0 is faster than COL. Either outcome points the add-node
below in a different direction.

## 5. What would close the under class (not implemented) [H]

Any order that depends only on the M tile has at most tiles0 rotations. An in-kernel **two-phase K
walk** keeps the order a function of the M tile alone and doubles the K phases in flight. Each
workgroup consumes slab `o(m) + i` and slab `o(m) + i + L/2` alternately (fixed, M-only order;
every slab is still read once). That puts 2 * tiles0 = 16 distinct K phases in flight on 10132.
It is a global-read-increment codegen change (non-uniform SRD increments, like WrapU), not a
parameter, so it is outside "minimal". Predicted effect if H-S holds for 10132: kv2048 back to its
shipped 16 phases (parity), kv8192 halfway (16 of 32). It does nothing under H-R. D1 tells which.

## 6. Results

Local gfx1201 workstation (RX 9070 XT, 64 CUs, ROCm 7.2, WSL), 2026-12-16, every GPU call under
`orchestration/gpu-lock.sh`. Libraries: **e1** = this branch at `d8dfa72072e` (OFF, E1),
**col** = the merged uso=2 host libraries copied before the E1 rebuild (COL); same device code
objects. Ten cells (`bench/gfx1201/results/uso_col_parity_cells_gfx1201.csv`), same incumbent
kernel in every arm.

### 6.1 Identity and correctness [V]

- Launch words: every arm of every cell equals the committed prediction (§4), twice and
  independently. Once through hipblaslt-bench under `TENSILE_DB=0x8040`
  (`uso_col_parity_ab.sh args`, 40/40). Once through the timing harness's own probe
  (`uso_col_parity_inproc.sh --phase probe`, 20 of 20 library logs; the uso-1 arm launches
  `0x00000001` in both). In the harness, gate128 resolves the heuristic to 10475, the kernel §4 names.
- Bitwise column gates (wide fill, alpha 2^-10, 3 repeats, `gate/gate_col_<cell>_{OFF,COL,E1}`):
  - COL and E1 are column-uniform on all ten timed solutions.
  - No non-finite outputs.
  - The D digests behave as predicted. gate128 OFF = COL = E1 (`598866ec03c43c83`). The 10132
    cells have COL = E1. The seven over cells have E1 ≠ COL (a different K order, also uniform).
  - Both reducers bind each gate to the timed solution index and kernel name. They reject any
    other gate (§6.6).

### 6.2 Method 1: process-per-slot ABBA (hipblaslt-bench), as committed [M]

`uso_col_parity_ab.sh ab`: one process per slot, OFF COL E1 E1 COL OFF nA nB, 4 reps.
`tools/uso_col_parity.py report` gives `data/uso_col_parity_ab_summary_gfx1201.csv` rows 2-11.
Verdicts by the committed rule:

| cell | n | floor | COL/OFF | E1/OFF | E1/COL | E1/OFF | E1/COL |
|---|---:|---:|---:|---:|---:|---|---|
| fp8 f8f8 | 3 | 0.23% | +1.40% | +4.59% | +3.14% | FALSIFIED | FALSIFIED |
| fp8 bf8bf8 | 3 | 2.60% | -2.61% | -1.34% | +0.03% | HELD | FALSIFIED |
| fp8 f8bf8 | 4 | 2.47% | +0.61% | +3.00% | +1.66% | FALSIFIED | HELD |
| 70b-gateup@512 | 4 | 0.46% | +10.26% | -0.00% | -9.28% | HELD | HELD |
| 70b-q@512 | 4 | 1.81% | +5.35% | -1.86% | -7.43% | FALSIFIED | FALSIFIED |
| 8b-q@512 | 3 | 2.82% | -2.03% | -4.51% | -4.66% | FALSIFIED | FALSIFIED |
| 10614 kv512 | 4 | 3.04% | -11.88% | -0.83% | +11.67% | HELD | HELD |
| 10132 kv2048 | 3 | 0.54% | -2.49% | -0.03% | +2.52% | FALSIFIED | FALSIFIED |
| 10132 kv8192 | 4 | 1.42% | +6.54% | +6.34% | -0.02% | HELD | HELD |
| gate128 | 4 | 0.49% | -0.67% | -2.01% | -1.20% | FALSIFIED | FALSIFIED |

- **The predeclared fp8 falsifier fires** on this method. E1/OFF is above +tol on 2 of the 3 cells
  (+4.59% and +3.00%, against tol 0.30% and 2.47%). By the §4 rule that "rejects H-S". It stays
  recorded (reviewer round 63 reproduced it).
- **The method fails its own controls.** Identical launches differ by more than the floor:
  - gate128 E1/OFF is -2.01% against 0.49%, with all three words and digests identical.
  - 10132 kv2048 E1/COL is +2.52% against 0.54%, with identical words.
  - The nA/nB floor is two adjacent slots at the end of a block, so it misses the slot-position
    and process-start variance. This run therefore cannot resolve 1-2% effects in either
    direction, including the fp8 falsifier. The large effects agree with method 2:
    - 70b-gateup: COL +10.3%, recovered to 0.0%.
    - 10614: E1 gives back the COL gain.
    - 10132 kv8192: E1 = COL, the wall.
- The E1/COL column is **not an independent test**. Within a block, (E1/COL) = (E1/OFF)/(COL/OFF),
  so the reciprocal check restates the E1/OFF verdict (reviewer round 63). The 06:42 annotation
  corrected the arithmetic of the forecast; it is not a new pre-measurement freeze.

### 6.3 Method 2: in-process palindromes (the uso-fp8-r2 method) [M]

Why a second method: the uso-fp8-r2 harness was built because separate-process timing was too noisy
(`bench/gfx1201/uso_timing_harness.cpp` header). Method 1 reproduced that. Here each process
interleaves OFF ON X NUL NUL X ON OFF for 15 rounds (10 ms blocks). X is the uso-2 arm of that
process's library, and NUL is a second uso-0 descriptor.

The runner (`bench/gfx1201/uso_col_parity_inproc.sh`) and the fail-closed reducer with its scoring
rule (`tools/uso_col_parity.py inproc`) were committed at `16ae5b23a78`. That was after the first
(3-rep) acquisition had finished but before any of its timings was read; the order is stated so
it can be weighed. The harness prints no solution UID, so binding is by the exact solution index
and kernel symbol only. A/A floor = the largest of three estimates, and tol = max(floor, 0.3%):
- in-process NUL vs OFF;
- same-library process-to-process spread;
- cross-library spread of ON/OFF (uso 1 is untouched by E1).

**Chronology (decided after the first scoring, stated so it can be discounted):**
1. The committed plan ran 3 processes per (cell, library). That scoring
   (`data/uso_col_parity_inproc_n3_summary_gfx1201.csv`) failed the identical-word control on
   10132 kv2048 (E1/COL -1.41%, tol 0.74%). There, the 3 runs per library separated perfectly.
2. Diagnostic, same cell, an independent 9+9 runs (`data/uso_col_parity_diag_kv2048_*`): no library
   effect was detected. X/OFF medians were +0.38% (e1) and +0.41% (col); Mann-Whitney U = 35 of 81,
   z = -0.49. That is a failure to detect, not evidence that no effect exists (codex-review-2 07:18). The
   first two runs of that batch started in a slow clock state (OFF 212 µs instead of 174 µs).
3. So 3 processes understate the process-to-process spread, and every cell was extended to
   9 processes per library with the same reducer. The 9-rep table below is the primary result.
   The 3-rep table is kept. Its E1/OFF has the same sign on every over and null cell except
   70b-gateup (+0.99% at 3 reps, -0.23% at 9; both inside the floor). Its verdicts differ on 70b-q
   (-0.87%, inside the 1.53% floor at 3 reps) and on the E1/COL of 10614 and 10132 kv2048.

`data/uso_col_parity_inproc_summary_gfx1201.csv` rows 2-11 (per-run rows:
`data/uso_col_parity_inproc_runs_gfx1201.csv`, 180 runs of 15 rounds. Per block, host enqueue time /
GPU time has median 0.018 and p99 0.148. The maximum is 0.724, in one fp8 f8bf8 block, from an isolated
slow-host stretch on the smallest kernels. No block reaches the 0.8 host-bound rejection, and the
per-round median absorbs single blocks):

| cell | class | tol | COL/OFF | E1/OFF [P: within tol] | E1/COL | ON/OFF | E1/OFF | E1/COL |
|---|---|---:|---:|---:|---:|---:|---|---|
| fp8 f8f8 (9468) | over 8->16 | 0.71% | +1.43% | **+0.28%** | -1.00% | -0.18% | HELD | HELD |
| fp8 bf8bf8 (1514) | over 8->16 | 0.67% | +1.47% | **+0.37%** | -1.10% | -0.05% | HELD | HELD |
| fp8 f8bf8 (7886) | over 8->16 | 0.59% | +1.37% | **+0.47%** | -0.90% | -0.06% | HELD | HELD |
| 70b-gateup@512 (10555) | over 2->32 | 1.44% | +11.54% | **-0.23%** | -9.92% | +0.45% | HELD | HELD |
| 70b-q@512 (10555) | over 2->32 | 1.24% | +4.38% | **-1.37%** | -5.49% | +3.05% | FALSIFIED (faster) | FALSIFIED |
| 8b-q@512 (10555) | over 2->32 | 0.45% | +2.25% | **-1.29%** | -3.44% | +1.51% | FALSIFIED (faster) | FALSIFIED |
| 10614 kv512 | over 2->16 | 0.74% | -2.85% | **-1.85%** | +1.03% | +0.07% | FALSIFIED (faster) | HELD by the rule; unresolved (order-dependent, §6.4) |
| 10132 kv2048 | under 16->8 | 0.66% | +0.90% | +0.09% | -0.45% | +11.81% | FALSIFIED (A/A, identical word) | HELD |
| 10132 kv8192 | under 32->8 | 0.62% | +6.16% | +5.62% | -0.13% | +6.38% | HELD (wall) | HELD |
| gate128 (10475) | null | 0.40% | +0.02% | +0.05% | +0.05% | +45.63% | HELD | HELD |

Geometric means:

| group | COL/OFF | E1/OFF |
|---|---:|---:|
| over class (7 cells) | +2.72% | **-0.52%** |
| fp8 (3) | +1.42% | +0.37% |
| 10555 pins (3) | +5.98% | -0.96% |
| five active repairs (§2) | +2.25% | +1.34% (predicted +2.96%) |

The aggregate prediction used the prior 10132 magnitudes; this session's 10132 kv2048 cost is
+0.9%, against +8.27% in uso-fp8-r2.

### 6.4 What the graph learned [M, H]

1. **Over class: parity within the declared tolerance, not equivalence.** No over cell has a point
   estimate slower than StaggerU-on beyond its tolerance. Per-process rank intervals
   (`data/uso_col_parity_inproc_intervals_gfx1201.csv` rows 2-11: ranks 2..8 of 9 processes,
   nominal 96.09% for iid processes, not corrected for the post-hoc extension) bound each claim:

   | cell | E1/OFF interval | tol | reading |
   |---|---|---:|---|
   | fp8 f8f8 | [+0.11, +0.70] | 0.71% | small residual cost: excludes 0, inside tol |
   | fp8 bf8bf8 | [-0.05, +0.67] | 0.67% | includes 0 |
   | fp8 f8bf8 | [+0.38, +0.74] | 0.60% | residual cost: excludes 0, upper end above tol |
   | 70b-gateup | [-0.47, +0.99] | 1.44% | includes 0 (COL [+9.0, +12.9]) |
   | 70b-q | [-2.41, -0.87] | 1.24% | faster than StaggerU-on |
   | 8b-q | [-1.39, -0.85] | 0.45% | faster than StaggerU-on |
   | 10614 | [-2.33, -1.19] | 0.74% | faster than StaggerU-on |

   The "within the floor" forecast fails in the favourable direction on 70b-q, 8b-q and 10614; the
   verdicts above record it so. Same kernels, the same internal-arg byte apart, and the column
   clause bitwise on every timed solution.
2. **H-S holds where the kernel is K-start-limited.** On fp8 (MT64x64x128, DTVB1) E1 recovers 66-80%
   of the COL cost (COL intervals [+0.77, +1.66], [+1.29, +1.85], [+1.30, +1.70]). The node value S
   carries most of it. A residual of about +0.3..+0.5% likely remains on two of the three cells,
   which suggests a small edge (H-R) share here [H].
3. **H-R (the rewired edge) carries a gain on three of the four MT x 256 cells, not all.**
   - 10555 (128x256x32) at 512 tokens has tiles1 = 2, the same 2 starts in both launches. Moving
     the driver from the N tile to the M tile is 1.3-1.4% faster on 70b-q and 8b-q (point
     estimates). On 70b-gateup, the same kernel, it is a tie (-0.23% inside 1.44%).
   - 10614 (64x256x32): E1 keeps most of COL's gain vs StaggerU-on (E1/OFF interval
     [-2.33, -1.19]). How much it gives back is unresolved. E1/COL has a matched median of +1.13%,
     an interval of [-0.29, +6.55], and it depends on run order: +0.35% when e1 ran first, +4.22%
     when col ran first. The committed falsifier said "E1 keeping COL's gain means the gain is not
     carried by S", so the gain sits mostly on the edge.
   - Mechanism [H]: under mapping 0 the two N tiles of an M tile share a start, so they read their
     shared A panel in lockstep.
4. **The under class is a wall** (E1 = COL by construction: identical words and digests).
   - At kv8192 it costs +5.6% (+6.2% COL, the same launch).
   - At kv2048 it is +0.1..+0.9% this session (both frames). The prior session measured +8.27%, so
     this cell's column cost depends on the operating point. In the slow-clock runs of the
     diagnostic, X/OFF was higher (+1.1..+2.4%).
   - Only an add-node (§5) can move it.
5. **gate128 (mapping-0 shipped): identical launch.** The words and the digest are identical. The
   point estimates are COL/OFF +0.02%, E1/OFF +0.05% and E1/COL +0.05% (+0.053%; +0.099% at 3 reps),
   all inside the 0.40% tolerance.

Scope: these are point estimates with per-process intervals, on this workstation's observed clock
state (warm cache, WSL; the first processes of a batch can start slow) and with the listed controls.
They are host-timed results of the patched host library on these ten cells. They are not a
generalization to other shapes, clocks or architectures.

**Cross-study** (codex-review-2 via ORCHESTRATOR 07:18; the independent codex-col-parity study, not read
here). That study launches the same symbols and UIDs, with identical masked launch bytes, on six E1
pins. On 10132 the two studies differ only in the SU byte (32 vs 8), but tiles0 = 8 gives identical
starts, so the edits are not additive. The independent timing corroborates three results: the kv8192
loss, the 70b-q gain and the 70b-gateup tie. It is noisy for the three fp8 cells, kv2048 and 8b-q, so
the 8b-q gain above is not independently corroborated.

Not run: diagnostic D1 (COL with `TENSILE_FIXED_STAGGERU_STRIDE_SHIFT=0`). The override is
process-wide, so it would also move the in-process OFF reference, and method 1 cannot resolve its
expected effect. It changes no deliverable (§4).

### 6.5 Graph records

- `graph/edits/uso-col-parity-e1-keep-start-count.json` `measured`: per-cell deltas, floors,
  verdicts and file:rows for both methods.
- `graph/patterns/uso2-keep-start-count.json` `measured_recovery`: the pattern "rewire
  StaggerUMapping to the M tile => set StaggerU := ceil_pow2(S_ship)".
- Handoff: `pt/handoff-uso2-start-count`, documented in `handoff/uso2-start-count.md`.

### 6.6 Reader hardening after codex-review-2 round 63 [V] (CPU)

At `46c50f5723a`, `report` accepted 24/30 damaged copies of the E1 archive. Since `c74c061e9c1`,
both `report` and `inproc` bind their inputs to the committed plan:
- the frame: planned reps, canonical labels, no extra blocks;
- each row's problem and solution;
- the sidecar slot positions, index, UID and kernel;
- the probe fields, decoded from the word;
- the slot status, which must be in {converged, stable, noisy};
- every gate, through one strict reader (header, exactly 3 NONFINITE/ALGO pairs, the timed solution
  and kernel, the planned dims and mode, width = N, first_diff consistent with the distinct count,
  a stable 16-hex digest, and SUMMARY consistent with the repeats).

The reviewer's own `codex_review_e1reader.py c74c061e9c1 ~/pt-data/uso-col-parity` reports
"positive passed; 0 / 30 damaged reports accepted".

Second round (codex-review-2 via ORCHESTRATOR 07:12). At `09ef837d136`, `inproc` still accepted 25 of
37 adverse copies. Examples: a missing CAL line, `maxerr_rel=nan pass=1`, reordered BLK lines, one
process logged twice, a stderr failure, wrong workspace, grid, K or alpha, wrong word bytes, and ON
words wrong but equal. Since `baa3bb8e873` the reader binds:
- **time logs:** the exact line sequence, a CAL record and a VALID maxerr that the harness pass rule
  allows;
- **.err files:** only the runtime's signal-pool warning;
- **processes:** the selection and validation records are identical across the processes of a
  (cell, library), and no two processes share a timing record;
- **probes:** each of the six launches has exactly one packet, with the pinned kernel, grid =
  tiles, numWorkGroups, sizes (M, N, 1, K), alpha 2^-10, argument bytes equal to their printed
  values, and printed stagger fields that decode from the word. The words must be OFF, ON =
  `0x00000001`, then X, twice.

Results:
- the reviewer's `codex_review_inreader.py baa3bb8e873` reports "positive passed; 0 / 37 adverse
  reports accepted", and `codex_review_e1reader.py baa3bb8e873` reports 0 / 30;
- `tools/uso_col_parity_inproc_test.py`: 87 cases, 0 failed (each mutation must change the files);
- the real 3-rep, 9-rep and diagnostic outputs are byte-identical before and after.

## 7. Evidence tooling: reviewer rounds 15 and 17 closed (task 4) [V] (CPU)

Commit `989bc3fea55`. Every check below fails closed: a damaged input gives exit 1 or 2 and no
summary file. It never produces a clean-looking result.

- `bench/gfx1201/uso_col_report.py gate`, per launched record:
  - `of` must equal the clause's extent (row = `N_out`, col = `tokens`); it holds on all 960
    archived records;
  - `1 <= distinct <= of`, with `first_diff == -1` exactly when `distinct == 1`, otherwise
    `1 <= first_diff < of` and `distinct <= 1 + of - first_diff`;
  - digests are 16 lowercase hex digits (`hash`, and `col0` where present), and the kernel name
    carries `_MT<m>x<n>x<k>_`;
  - a `NO_RUN` record next to launches, or a second `NO_RUN`, is a contradiction;
  - N_out/K are fixed per cell; algo and kernel are fixed per (cell, arm) across clauses and
    repeats, and so is `uso` for arms with no expected mode.

  A damaged triple scores 0/0/0, prints `INVALID: reason` and the run exits 1.
- `bench/gfx1201/uso_col_report.py ab`: each (cell, rep) block must be exactly
  `base a1..ak ak..a1 base nA nB`, with one arm list per file. Labels must match the slots, and
  K, N_out and dtype must be constant within the block and across a cell's reps. Every timed
  slot needs a finite `mean_us > 0`, `0 < min_us <= mean_us`, `cv >= 0` and a status. Malformed
  blocks are left out of STRICT and SLOT and listed with a reason; exit 1, `--out` not written.
  With no timed null pair anywhere there is no A/A floor: `NO_FLOOR`, exit 1, nothing written.
  Before, this raised a traceback after writing `--out`.
- `tools/uso_predictor.py score` rejects:
  - `distinct > 1 + N - first_diff`;
  - an `ALGO_REFUSED` with status 0 (success);
  - a solution refused twice;
  - a refused solution that also has ALGO lines.

  1,563 real logs (275,346 refusal lines, all status 3) contain none of these.
- Tests:
  - `tools/uso_col_tools_mutation_test.py`: 86 cases, 0 failed. 59 of its first 84 fail against
    the tools at `b8d9dffca67`, 9 of them with a traceback.
  - `tools/uso_predictor_check.py`: 35/35, was 28.
  - `bench/gfx1201/uso_col_gate_mutation_check.sh`: 20/20, was 13.
  - All nine published `uso_col_*_summary_gfx1201.csv` reductions are byte-identical before and
    after.
- Reviewer tools from `origin/pt/codex-review-2`, run against `989bc3fea55`:
  - `codex_review_repeats.py --repeat-flag=--reps --gate ~/pt-data/uso-column-mode/uso_col_optb_gate.csv --boundaries`:
    **0 failed checks** (10 at `b8d9dffca67`);
  - the same without `--boundaries`: 0;
  - `codex_review_slots.py`: **0 malformed or ineligible blocks classified strict** (8 at
    `b8d9dffca67`).
- This session's own measurement reducer (`tools/uso_col_parity.py report`) is fail-closed in
  the same way. It checks the exact ordered slot tuple `OFF COL E1 E1 COL OFF nA nB`, one
  launched kernel across all eight slots and equal to the probed kernel, launch words equal to
  the committed predictions, a passing column gate for COL and E1 on every timed solution, and a
  single D digest per gate log. It needs at least 3 kept reps per cell.

## 8. Grouped launches: E1 becomes single-problem only (E1g)

Sources: codex-review-2 07:41 (grouped start-count counterexample) and ORCHESTRATOR 07:58 (phase
reopened). Line numbers are at `fb8abae1b65`, whose `projects/` tree equals
`pt/handoff-uso2-start-count` `4280dfdf3f8`.

### 8.1 The defect [V]

- A grouped launch packs one stagger triple for every member. The grouped path calls
  `calculateGroupedAutoStaggerU` once (`ContractionSolution.cpp:3964`), and `calculateInternalArgs`
  writes that one triple into internalArg0 (`:1994-1996`). The per-member `DeviceUserArguments`
  (`ContractionSolution.hpp:126-161`) carry no stagger field.
- `calculateGroupedAutoStaggerU` (`:1776-1793`) returns `calculateAutoStaggerU` of the first
  column-only member. E1 (`:1712-1758`) lowers StaggerU from that member's own K, tiles0, tiles1
  and GSU, so every other member inherits a value computed for a different problem.
- The device clamp runs per workgroup from its own member's `OrigLoopCounter`
  (`KernelWriterAssembly.py:8503-8517`), so member j launches S_j = min(SU_eff_j(SU), tiles0_j)
  starts from the single shared SU.
- Reviewer case (`codex_review_grouped.sh 4280dfdf3f8 --caps`): M1024 K4096, MT64x64x128, SU32,
  shift 1, mapping 1, GSU 1, members N128 and N512. Their single-problem E1 values are 2 and 8.
  The group packs 2 when N128 comes first and 8 when it is reversed. In the first order, the N512
  member launches 2 starts where its shipped launch has 8.
- Second instance, by the same mechanism (found here, not in the review): an off (uso 0) member
  in a column group is re-aimed to mapping 0 by the merged rule, and it also takes the first
  column member's lowered value. With {N128 uso 2, N512 uso 0}, in either order (the column
  member is the pick), the off member gets 2 starts; its shipped launch has 8.
- Host sizes are not reliable in grouped launches. The shipped fixed-MK grouped workflow
  (`clients/bench/src/client_groupedgemm_fixed_mk.cpp:720-746`) sets the host problems to
  placeholders {sum of N, 1, 1, ...}. `kernelUpdateN` (`:664-673`) then writes each member's real
  N on the device. So the host does not know each member's tiles1 or K exactly, and those are
  exactly E1's inputs.

### 8.2 Edit E1g [P]

- **Graph reading.** E1 added a derivation edge K_START_SPREAD(shipped) -> StaggerU. Its inputs
  are one problem's (K, tiles0, tiles1, GSU), and E1's own precondition is that the host knows
  them exactly. In a grouped launch, StaggerU is a group-level node that feeds every member's
  K_START_SPREAD. The edge would have one source per member feeding one node, and its inputs can
  change on the device after the word is packed.
- **Edit: remove that edge in the grouped regime** (regime condition `single problem`).
  `calculateAutoStaggerU` gains a `singleProblem` argument (default true; every existing caller
  keeps it). `calculateGroupedAutoStaggerU` passes false, so a column group packs the merged
  re-aim: mapping 0, with the shipped StaggerU and shift. Nothing else changes: a two-sided
  member still makes the group pack (0, 0, 0), and an all-off group still packs the shipped
  triple.
- **Why not take the largest member value?** A max over the members' E1 values would not depend
  on order. It would also never fall below any member's host-side value, because S_j is
  non-decreasing in SU. But it still trusts host sizes. With the fixed-MK placeholders, a host N
  of 128 and a device N of 512 give SU 2 against a shipped count of 8. The unlowered StaggerU
  needs no sizes.
- **Derivation.** S_j(SU) = min(SU, P_j, tiles0_j), where P_j is the largest power of two with
  P_j << shift <= the member's loop count; the PGR-1 zeroing gives 1 start for every SU alike. That
  is non-decreasing in SU, and the unlowered SU_ship is at least any E1 value. So in a column group
  every member launches S_j = S_col_j, the merged uso=2 count, computed from its own runtime sizes:
  - it is the same in any member order;
  - it is at least what the member launches alone with E1;
  - wherever E1 would fire alone (class over), it is S_col_j > ceil_pow2(S_ship_j) >= S_ship_j,
    so the member never gets fewer starts than shipped.

  Class-under members keep S_col_j < S_ship_j. That is the same structural wall as for single
  problems (section 5), and no StaggerU value removes it.

### 8.3 Predictions [P] (committed before the change)

| id | case | prediction |
|---|---|---|
| P-g1 | every single-problem launch | launch word byte-identical: only the grouped helper passes `singleProblem = false`, so Δ = 0 on all ten timed cells and no re-timing is needed. The ten cells' words, re-probed with the rebuilt library, must equal section 4's E1 words. |
| P-g2 | reviewer case, uso {2, 2}, both orders | group triple (0, 32, 1) in both orders; device count 16 per member (shipped 2 and 8; E1 alone 2 and 8; at `4280dfdf3f8`, 2/2 or 8/8 depending on order) |
| P-g3 | uso {2, 1}, both orders | (0, 0, 0), unchanged (mixed strict controls) |
| P-g4 | {N128 uso 2, N512 uso 0}, both orders | (0, 32, 1); at `4280dfdf3f8` both orders packed (0, 2, 1) |
| P-g5 | `UsoGroupedMixedModesTwoSidedDominates`, `UsoColumnOnlyKeepsTheShippedStartCount` | unchanged expectations pass |
| P-g6 | performance of grouped column launches [H, not timed] | class-over members pay the merged uso=2 over-spread instead of E1's recovery. The single-problem measurements bound the per-member effect (fp8 kv-512: COL +1.37..+1.47% vs E1 +0.28..+0.47% against StaggerU-on; 10555 70b gate/up +11.54% vs -0.23%). No member is under-spread by the choice of StaggerU. No grouped timing is planned, and the reviewer found no evidence that shipped grouped launches hit this case. |

Host cost: none added. The grouped helper makes the same single `calculateAutoStaggerU` call and
skips E1's `calculateGrid` and clamp loop.

Checks (CPU unless noted):
- a new host-only gtest with the reviewer geometry in both orders, plus the mixed strict and
  mixed off controls;
- each E1 guard toggled on its own (codex-review-2 07:40);
- the reviewer's `codex_review_grouped.sh <commit> --caps` (exit 0 expected) and its 3x3 mode
  grid;
- all RowUniformity tests;
- under gpu-lock, a launch-word re-probe of the ten timed cells for P-g1.

### 8.4 Results: measured vs predicted [V] (host-only; launch words under gpu-lock)

The change is `3cf4e8a8820`, committed after the predictions (`0742984cbb6`). Line numbers at that
commit:
- `ContractionSolution.cpp:1734`: the E1 condition now starts with `singleProblem`;
- `:1786-1813`: `calculateGroupedAutoStaggerU`, which passes `/*singleProblem=*/false` at `:1812`;
- `ContractionSolution.hpp:1216-1232`: the declarations;
- `row_uniformity_gtest.cpp:3942` and `:4051`: the tests.

| id | predicted | measured | source |
|---|---|---|---|
| P-g1 | single-problem words byte-identical | 40/40 words (10 cells x OFF/COL/E1/OFFc) byte-identical to the committed E1 probe; both CSVs sha256 `bef9537d...` | `~/pt-data/uso-col-parity/e1g/uso_col_parity_args.csv` vs `../uso_col_parity_args.csv` |
| P-g2 | (0, 32, 1) in both orders | reviewer `codex_review_grouped.sh 3cf4e8a8820 --caps`: rows `128,512,...,0,32,1` and `512,128,...,0,32,1`, exit 0; at `4280dfdf3f8` the same tool prints SU 2 and 8, exit 1 | `~/pt-data/uso-col-parity/e1g/codex_review_grouped.txt` |
| P-g3 | (0, 0, 0) in both orders | reviewer rows 3-4 `...,0,0,0`; gtest | same |
| P-g4 | (0, 32, 1) in both orders | gtest `UsoGroupedColumnStaggerIgnoresMemberOrder` | `e1g/gtest_rowuniformity.txt` |
| P-g5 | existing tests unchanged | `RowUniformityStreamKRejection_pre_checkin` 26/26 pass; `RowUniformity*` 112 passed, 45 skipped (MX FP6 selection, not on gfx1201), 0 failed; reviewer 3x3 mode grid all safe and identical before and after | same |
| P-g6 | grouped column launches lose E1's recovery [H] | not measured. On this library, `hipblaslt-bench --grouped_gemm` finds no solution for f8 or f16 at M1024 K4096 N128/N512, even at uso 0, so no grouped launch could be probed or timed on the GPU | `e1g/g_f16_uso{0,2}_new_128_512.txt`, `e1g/grouped_try_new_128_512.txt` |

Every host-checkable prediction matched exactly. The E1 host libraries were copied to
`~/pt-data/uso-col-parity/e1snap/library` (with `SHA256SUMS`) before the rebuild, so the E1 timing
evidence can still be replayed against the exact binaries that produced it. `libhipblaslt.so.1.5`
is byte-identical to the merged snapshot; only `libtensilelite-host` differs.

Per-guard coverage (codex-review-2 07:40). `UsoColumnOnlyKeepsTheShippedStartCount` now starts
from the firing case. It changes one input at a time, checks that the plain re-aim comes back,
and re-asserts the firing value before the next change. The inputs are:
- shipped mapping 0;
- persistent (DataParallel);
- fused A2A;
- automatic GSU resolving to 2 (explicit GSU 1 still exact);
- two summation indices (`Contraction_lm_Ailmk_Bljmk_Cijk_Dijk`, l = 4096, m = 2);
- `singleProblem = false`.

The earlier cases (modes 0 and 1, rounding, under, inert, clamp, explicit GSU 2, K % DepthU)
are kept.

Scope after E1g:
- The host rule lives in the shared host path, so it applies on every architecture. All
  evidence is gfx1201.
- The no-under-spread claim holds per single problem.
- For grouped launches it holds per member, against the count that member gets alone.
- No parity claim is made for grouped launches.
- The graph pattern: a per-problem derivation edge must not set a node that a grouped launch
  shares across members (`graph/patterns/uso2-keep-start-count.json` `shared_node_rule`).

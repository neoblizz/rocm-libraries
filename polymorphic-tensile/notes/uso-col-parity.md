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

(Filled in after the measurement; see `bench/gfx1201/uso_col_parity_ab.sh` and
`data/uso_col_parity_*`.)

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


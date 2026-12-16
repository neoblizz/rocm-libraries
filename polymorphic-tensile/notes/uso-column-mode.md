# uso-column-mode: a column-only USO mode on the same incumbent kernel (gfx1201)

Session `uso-column-mode`, branch `pt/uso-column-mode`. Builds on `notes/graph-delta.md`.
Labels: `[V]` verified from source, `[M]` measured, `[H]` hypothesis, `[P]` prediction written
before the measurement it is tested by (the commit that adds a `[P]` precedes the data).

## 0. Reviewer corrections (pt/codex-review), applied first

1. **18/23, not 22/23.** In `bench/gfx1201/results/graph_delta_pin_summary_gfx1201.csv` the
   `map0_mean_pct` column exceeds the published +2.04% noise floor in five retained repeats
   (llama3-70b-gateup 512 +17.34; llama3-70b-q 512 rep 2 +5.31; llama3-8b-down 512 rep 1 +3.21
   and rep 4 +4.63; llama3-8b-gateup 512 rep 2 +4.16). So 18 of 23 retained repeats are at or
   below the floor, not 22 of 23. The "22 of 23" in `notes/graph-delta.md` counted *cells with a
   material loss*, i.e. it used the +17.3% outlier only, and conflated "free or better" with
   "within the floor". Corrected in `notes/graph-delta.md` §6.3 and §10. `[M]` (re-reduced from
   the committed CSV).
2. **The pinned timing solutions were never correctness-gated.** The four solution indices the
   graph-delta pin timing used (10660, 10555, 9950, 10614) are not in the 20-index `--all`
   sample of `graph_delta_axis.sh`. This session gates exactly the timed solutions (§3).
3. **Predeclared checks** (reviewer, M/N/K = free0/tokens/K): 14336/128/4096 idx 10660 (more
   distinct K starts, expect a gain); 28672/512/8192 idx 10555 (flagged reuse risk, retest the
   reported loss); 4096/512/4096 idx 10555 (near-neutral). Reported against in §4.
4. **Further graph-delta corrections** (pt/codex-review second pass, 2026-12-16T01:06-08:00; recorded here, the
   graph-delta conclusions that depend on them are narrowed accordingly, not re-derived):
   - Only **135 of 175** ordinary mapping flips preserve the global start count `S`
     (28 grow, 12 shrink); graph-delta's "flip keeps S" statement holds for 135/175, not all.
   - `tools/graph_delta.py:462` defaults a missing `su_stride` to 0; that gives a wrong stride
     shift on **483 rows** of the 550-row table. Click sizes in that table are unreliable where
     `su_stride` was absent; the mapping/driver columns are unaffected.
   - **4096/512/4096 idx 10555 is not evidence of parity**: its null spread SD is 23.22%, so a
     near-zero mean there is uninformative. It is reported in §4 with its null, not counted.
   - Codex's independent replay of `map0` (the configuration `col` reproduces on pins):
     -34.28/-29.99% (14336/128/4096 idx 10660), +12.64/+13.02% (28672/512/8192 idx 10555),
     +7.70/+7.63% (4096/512/4096 idx 10555), mean/min vs base.

## 1. The edit, as a graph rewire

`K_START_SPREAD` (graph-delta §1) has one free-index driver: `StaggerUMapping` selects which
workgroup index feeds `StaggerUIter = ((SU_eff-1) & driver(w)) << strideShift`
(`tensilelite/tensilelite/KernelWriterAssembly.py` `calculateStagger`). The shipped two-sided
mode cuts three edges at once by zeroing StaggerU, mapping and stride shift
(`tensilelite/src/ContractionSolution.cpp`, the clamp at the end of `calculateAutoStaggerU`).

The column-only mode is the **rewire** of that driver edge:

```
before (uso=0)   : driver(w) = wg[m_shipped]     -> breaks the axis wg[m_shipped] indexes
two-sided (uso=1): StaggerU := 0                  -> cuts K_START_SPREAD entirely
column (uso=2)   : driver(w) = wg0 (M tile index) -> keeps K_START_SPREAD; breaks rows only
```

Nothing else in the graph moves: same solution, same code object (`StaggerU`,
`StaggerUMapping`, `StaggerUStride` are internal args, `SolutionStructs/Naming.py`
`_INTERNAL_ARGS`), same stride shift, same `SU_eff`. Only bits 29-31 of `internalArg0` change
(`ContractionSolution.hpp` packing; mapping is the top field).

### 1.1 The host change (library code, this branch)

| file | change |
|---|---|
| `tensilelite/include/Tensile/ContractionProblem.hpp` | accept value 2; `uniformSummationOrderColumnsOnly()` |
| `tensilelite/src/ContractionSolution.cpp` `calculateAutoStaggerU` | mode 2: `mapping := 0`, keep StaggerU and stride shift; still below the `TENSILE_FIXED_STAGGERU*` overrides |
| `tensilelite/src/ContractionSolution.cpp` `uniformSummationOrderLaunchObstacle` | `ResolvedStaggerU` admits a live stagger iff mode 2 and resolved mapping 0; `CompiledInStaggerU` unchanged |
| `library/src/amd_detail/rocblaslt/src/tensile_host.cpp` | pass the int value (was `!= 0`, which collapsed 2 to 1); the six `== 1` "mode active" tests become `!= 0` |
| `library/src/amd_detail/rocblaslt/src/rocblaslt_auxiliary.cpp`, `hipblaslt-ext.cpp` | accept 2 at desc, handle and GemmPreference level; ext no longer collapses the handle value to a bool |
| `library/include/hipblaslt/hipblaslt.h` | document value 2 |
| `clients/bench/src/client.cpp` | `--uniform_summation_order col|2` |
| `rocblaslt_grouped_matmul.cpp` (`251ea463083`) | cached grouped launch keyed on the effective mode; average-problem heuristic gets the int mode |
| `hipblaslt-ext.cpp`, `rocblaslt_auxiliary.cpp` (`3a99fa088af`) | a default (-1) GemmPreference keeps the descriptor-resolved mode instead of overwriting it with the handle's (§5.8) |
| `clients/tests/...` | aux tests accept 2 (3 is the new out-of-range probe); `UsoColumnOnlyKeepsStaggerOnMappingZero` |

Design choice: **mode 2 keeps every other restriction of the two-sided mode** (GlobalAccumulation
atomics, Stream-K splits, grouped GEMM, the softwarePredicate selection filter). Those clauses
guard summation order along both axes for reasons unrelated to the stagger, so relaxing them is
not needed for the column clause and would widen the change. Consequence: the heuristic under
mode 2 filters exactly as under mode 1 except that stagger solutions keep their stagger.
Follow-ups after review (second commit): the tuning-cache key (`TuningCacheStore`) now stores the
int mode (was a bool, so modes 1 and 2 shared entries; a legacy `true` loads as 1); the grouped
path packs one stagger triple per group, so `calculateGroupedAutoStaggerU` now resolves the
group from its most restrictive member (any mode other than 0/2 wins, then 2, then the first
problem) — before, `[2,1]` resolved from member 0 and launched a mode-2 stagger on a mode-1
member (`UsoGroupedMixedModesTwoSidedDominates`); `testing_matmul` counts a strict USO failure
only on the axes the mode promises (rows and columns for 1, columns for 2).

## 2. Predictions, written before measuring `[P]`

Notation: `S(m) = min(SU_eff, tilesAlong(m))`, `tilesAlong(0)=ceil(M/MT0)`,
`tilesAlong(1)=ceil(N/MT1)` (graph-delta §4.3). `col` = mode 2, `base` = shipped (uso 0, stagger
on), `uso1` = two-sided mode, `map0` = `TENSILE_FIXED_STAGGERU_MAPPING=0` with uso 0.

**P1 (null rewire, heuristic cells).** Where the shipped launch already resolves mapping 0 (all
8 cells probed in graph-delta §6.1), mode 2 changes no field of the launch: same solution,
identical `internalArg0`. Predicted delta vs `base` = **0 exactly**, and the output D is
**bitwise identical** to `base`. Two ways this can fail, both detectable: (a) the mode-2
selection filter picks a different solution (then the cell is a selection effect, not the
edit, and is reported as such); (b) a probed cell resolves mapping != 0 (then it falls under P2).

**P2 (real rewire, pinned shipped-mapping-1 solutions).** `col` launches exactly the `map0`
configuration of graph-delta §6.3, so: `internalArg0(col) == internalArg0(map0)`, D(col) ==
D(map0) bitwise, and delta(col vs base) = delta(map0 vs base) = the spread gain
`S(0)/S(1)` >= 1, predicted **<= 0** (no loss) wherever the flip keeps or adds spread, with the
graph-delta `MEASURE FIRST` flag on the one cell where the inflated shared footprint passes the
MALL (llama3-70b-gateup 512 tok, idx 10555). The magnitude is not predicted from the graph (the
channel geometry is unknown, graph-delta §1.4); the sign is.

**P3 (cost of the incumbent edit).** `uso1` vs `base`: +16% geomean overall, worst at 128
tokens, on heuristic cells (graph-delta P3); on pinned mapping-1 cells ~0 (inert class).

**P4 (numerics).** For every timed solution: column clause uniform under `col` (all token
counts), row clause non-uniform under `col` wherever `ceil(M/MT0) >= 2` and `SU_eff >= 2`,
and bitwise-identical D across 3 repeats in every arm (run-to-run; StaggerU is not a run-to-run
effect, `notes/su0-retune.md` Task 0(b)).

**Predeclared checks** (reviewer): 14336/128/4096 idx 10660 -> `col` gain (S rises from 1 to
min(SU_eff, 14336/MT0)); 28672/512/8192 idx 10555 -> flagged, a loss is possible and the earlier
+17.3% is to be retested; 4096/512/4096 idx 10555 -> near-neutral.

**P5 (option B, §5).** Written in §5 before its build.

### 2.1 Reviewer corrections to the wording of §2 (2026-12-16T01:06-08:00; P1-P4 text above kept as written)

- **P2, the ratio is not a time delta.** "delta(col vs base) = the spread gain `S(0)/S(1)`" mixes
  a dimensionless count of distinct K starts with a time ratio. The graph predicts only the
  **sign** (no loss where the flip keeps or adds K starts); `S(0)/S(1)` is a structural count and
  is reported beside the measured delta, never converted into one.
- **P2 scope.** The sign prediction is limited to the cells actually timed here. It is not a
  general law: `pt/uso-fp8-r2` has an FP8 counterexample. Also, under `WorkGroupMapping` 8 the
  global count `S` is not the spread among co-resident workgroups (the local spread inside a WGM
  group can be smaller), so `S` can rise while local spread does not.
- **P4, row break.** "row clause non-uniform wherever `ceil(M/MT0) >= 2` and `SU_eff >= 2`" is
  a **possible, not guaranteed** break: whether different K-start rotations produce different
  fp32 sums depends on the data (an order-insensitive input gives equal D; see §3.2,
  `llama3-8b-kv128`/10614 and `qwen2.5-7b-gateup128`). The measurable claim is the column clause.
- **The footprint flag (2026-12-16T01:44-08:00).** P2 named one `MEASURE FIRST` cell (70b-gateup 512). The
  actual predicate, `tools/graph_delta.py:517-518` with footprint `2*K*N*S0`, flags **6 of the 12
  pins**: 8b-down 128 (112 MiB), 8b-q/gateup/down 512 (128/128/448 MiB), 70b-q/gateup 512 (256
  each). The originally named risk and the predicate are therefore different things. Measured
  (§4.2), the flagged set contains both a -41% winner (8b-down 128) and all three losers, so the
  flag does not separate them. On `base`, all six 128-token pins were already column-uniform;
  the six 512-token ones needed the repair (§3.2: `base` column-uniform 12/24 runs).

## 5. Option B (two-sided-safe): GSU with GlobalSplitUCoalesced=0 — predictions `[P]`

### 5.1 A structural correction first: GSU 1 -> g is NOT a codegen step on this build `[V]`

graph-delta §3 classified `GlobalSplitU` as "codegen for the 1->>1 step". On the shipped build
path that is wrong:

- `create_library/run.py` hard-codes `splitGSU = False` (the three entry points at
  `run.py:1176,1457,2001`), and `SolutionStructs/Naming.py` (the internal-arg masking block,
  `elif gsu_backup != 0: s["GlobalSplitU"] = "M"`) then masks **every** non-zero GSU, including
  1, to `"M"` in the kernel key. The shipped YAMLs agree: `KernelNameMin` carries `GSUAMB` and
  no GSU value, while `SolutionNameMin` carries `GSU1`
  (`.../asm_full/gfx1201/GridBased/gfx1201_Cijk_Alik_Bljk_HHS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml`).
- `Components/GSU.py` `GSUOn.matches` is `GlobalSplitU > 0 or == -1`, i.e. the GSU code path is
  emitted for GSU=1 kernels too, reading the runtime GSU SGPR.
- `KernelHelperNaming.py` `initConversionKernelObjects` emits the MultipleBuffer post-GSU
  reduction kernels regardless of the solution's GSU value.
- All 778 solutions of that logic file carry `SupportUserGSU: true`, which becomes
  `internalArgsSupport.gsu` (`src/msgpack/SolutionState.cpp:1767`) and admits a caller GSU
  (`ContractionSolution.cpp` `checkInternalArgumentsSupport`).

So `GlobalSplitU` 1 -> g on a shipped MultipleBuffer incumbent is a **runtime** edit on the
same code object: `hipblaslt-bench --splitk g`. The "regenerate one solution at GSU>1" build the
spec asks for is still done (§5.3) as the controlled test of this claim: it should produce a
byte-identical code object, and timing and bits identical to the runtime override.

### 5.2 The edit and its predicted delta

Edit: `StaggerU := 0` (uso 1, the shipped two-sided mode) and `GlobalSplitU := g`,
`GlobalSplitUCoalesced = 0`, resolved `GlobalAccumulation = MultipleBuffer (2)`. Graph: re-route
`K_START_SPREAD`'s in-edge from the free driver to the summation driver `GSUSumIdx`.

Structure, per term:

1. **Spread supplied.** Under GSUC=0 split group s starts at K-iteration s (`Components/GSU.py`
   `GSUC == 0` branch, `gsuOffset = DepthU*GSUSumIdx`), so the g groups of one tile start
   `DepthU*bpe` bytes apart. With `GlobalSplitUWorkGroupMappingRoundRobin=0` the groups of a
   tile are adjacent in `wg1` (`GSUSumIdx = wg1 % GSU`), i.e. co-resident. The span of start
   addresses is `g*DepthU*bpe`. The shipped stagger's span is `SU_eff * click`,
   `click = 2^d*DepthU*bpe` floored at `StaggerUStride` (graph-delta §1.2). **The GSUC=0 click is
   the bare `DepthU*bpe`, below the shipped click whenever d>0**, so for equal g and SU the split
   covers 2^-d of the stagger's span. (graph-delta §1.3 called the two "the same object with
   different drivers"; that holds for the driver, not for the click.)
2. **Cost the stagger does not have: the reduction.** MultipleBuffer writes g fp32 partial tiles
   and a post-GSU kernel reads them back and writes D: extra bytes `8*g*M*N` (write + read)
   against a base traffic of `2*(M*K + K*N + M*N)`. For M >> N the ratio is `r(g) ~= 4*g*N/K`.
   Plus one extra kernel launch.
3. **Per-workgroup K loop shortens** to `K/(g*DepthU)` iterations; the PGR prologue/epilogue
   (2 stages here) is amortised over fewer iterations. Second order for g <= 8 at K >= 4096.
4. **Occupancy rises** from `tiles` to `g*tiles` workgroups. On a memory-bound launch this only
   matters when `tiles` is below the resident capacity; sign + or 0.

Cell chosen for the controlled test, before any timing: **llama3-8b-down at 128 tokens**
(M=4096, N=128, K=14336), incumbent index 10613 (`MT64x64x64`, DepthU 64, SU32 mapping 0, shift 1,
PGR2, GSU 1, WGM 8 — the incumbent identity is from `pt/codex-remap`'s fingerprinted table and is
re-checked by this session's args probe). Reason: it maximises `K/N`, the quantity `r(g)` is
inversely proportional to, i.e. it is the most favourable shipped LLM cell for option B; if B
cannot reach parity here it cannot reach it on the other strata. Its stagger is worth +35.4%
(graph-delta §6.2, su0 at 128 tokens).

Per-g prediction on that cell (base traffic 122.2 MB; `r(g)` exact from the shape; the residual
camping uses the [H] model "penalty proportional to (classes_full/classes(g) - 1)" with 256-byte
classes over a 4096-byte period, i.e. 16 classes for the shipped stagger and `min(16, g/2)` for
GSUC=0 with a 128-byte click):

| g | `r(g)` reduction traffic | 256-B classes covered | residual camping (x 35.4%) | predicted vs `base` | predicted vs `uso1` |
|---|---|---|---|---|---|
| 1 (= `uso1`) | 0 | 1 | +35.4% | +35.4% | 0 |
| 4 | +6.9% | 2 | +16.5% | **+24.5%** | -8% |
| 8 | +13.7% | 4 | +7.1% | **+21.8%** | -10% |
| 16 | +27.5% | 8 | +2.4% | **+30.5%** | -4% |

**P5.** Option B on this cell (a) is bitwise **row- and column-uniform** and bitwise
run-to-run stable at every g (MultipleBuffer sums the g parts in part order); (b) **does not
reach parity with StaggerU-on at any g**: the best predicted point is g=8 at about +20% vs
`base`, because the reduction-traffic term grows linearly in g while the spread term saturates;
(c) is **better than the shipped two-sided mode (`uso1`) by single-digit to ~10%** at g=4..8;
(d) the regenerated GSU=g solution and the runtime `--splitk g` override on the GSU=1 incumbent
give identical code objects, identical bits and timing within noise. The test runs g = 8 (the
regenerated solution) and g = 4, 16 (runtime override only) — three predeclared points, not a
sweep. Falsifiers: (b) fails if any g is within the noise floor of `base`; (c) fails if every g
is slower than `uso1`.

**P5 addendum (written before the option B timing; after the CPU build of §5.3).** The same
incumbent (10613) is also the heuristic pick for **qwen2.5-7b-down at 128 tokens**
(M=3584, N=128, K=18944; `bench/gfx1201/results/uso_col_gate_heur_summary_gfx1201.csv`), so it is
timed as a second cell of the same controlled test at no extra build. Its stagger is worth +63.4%
(graph-delta §6.2). Base traffic 141.5 MB, `r(g) = 2.6% * g`. Same model:

| g | `r(g)` | residual camping (x 63.4%) | predicted vs `base` | predicted vs `uso1` |
|---|---|---|---|---|
| 4 | +10.4% | +29.6% | +43% | -12% |
| 8 | +20.7% | +12.7% | +36% | -17% |
| 16 | +41.5% | +4.2% | +47% | -10% |

Arms: `base`, `uso1`, `b4`/`b8`/`b16` (the regenerated GSU=g solution under uso 1) and `b8rt`
(`--splitk 8` on the unmodified GSU-1 solution under uso 1; predicted equal to `b8` within noise).

**Correction to §5.2 (2026-12-16T01:02-08:00, written before any option B timing was read; reviewer: pt/codex-review
via ORCHESTRATOR.md).** The original P5 text and the llama3-8b-down table above are kept as
written. The llama3-8b-down `r(g)` column is **low by a factor of two**: with M=4096, N=128,
K=14336 the extra bytes are `8*g*M*N` = 4.19 MB per unit of g against 122.2 MB, i.e.
`r(g) = 3.43% * g` (= `4gN/K`, the formula stated in point 2 — the arithmetic, not the model,
was wrong). The qwen2.5-7b-down table was computed correctly. Corrected llama3-8b-down row,
same camping model, composed multiplicatively `(1+r)(1+camping)-1` as in the qwen table:

| g | `r(g)` (corrected) | residual camping | predicted vs `base` | predicted vs `uso1` |
|---|---|---|---|---|
| 4 | +13.7% | +16.5% | **+32.5%** | **-2.1%** |
| 8 | +27.5% | +7.1% | **+36.5%** | **+0.8%** |
| 16 | +54.9% | +2.4% | **+58.6%** | **+17.1%** |

Consequences for P5, superseding the original wording where they differ:
- (b) unchanged in direction (no g reaches parity), but on llama3-8b-down the **best predicted g
  is 4, not 8**, at about +32% vs `base`.
- (c) on llama3-8b-down option B is predicted to be **at best level with `uso1`** (-2% at g=4,
  inside any plausible noise floor; worse at g=16). The "better than `uso1` by single digit to
  ~10%" claim now holds only for qwen2.5-7b-down (-10% to -17%). Falsifier for (c) restated per
  cell: on qwen, (c) fails if every g is within the floor of or slower than `uso1`; on llama the
  prediction is "no g is better than `uso1` beyond the floor at g=8,16".
- The sentence "it maximises `K/N` … the most favourable shipped LLM cell for option B; if B
  cannot reach parity here it cannot reach it on the other strata" is **withdrawn**: qwen2.5-7b-down
  has K/N = 148 > 112, and favourability also depends on the stagger's worth, which differs per
  cell. The conclusion of §5 is limited to the two cells actually timed.

## 3. Launch arguments and bitwise gates (measured) `[M]`

Build: own directory `~/pt-build/uso-column-mode/release` (recipe of `notes/baseline-gfx1201.md`
plus the BLIS paths of `notes/su0-retune.md`), host change only. **All 309 files of the built
`Tensile/library/gfx1201` are byte-identical to the shared baseline build**, so every solution
index and code object is the shipped one. Unit tests: `hipblaslt-test` filters
`RowUniformityStreamKRejection_pre_checkin.*` (23, including the new
`UsoColumnOnlyKeepsStaggerOnMappingZero`), `aux_handle_test.*` (13) and
`*aux_matmul_uniform_summation_order*`: all pass.

### 3.1 What each arm launches (`uso_col_bench.sh args`, TENSILE_DB=0x8040)

`bench/gfx1201/results/uso_col_args_{heur,pin}_gfx1201.csv`.

| set | cells | `col` picks the same kernel as `base` | `col` differs from `base` only in the mapping bits | resolved mapping under `col` |
|---|---|---|---|---|
| heuristic strata (8 shapes x 128/512) | 16 | 16/16 | 16/16 (identical word: shipped mapping is already 0 everywhere) | 0 |
| pinned shipped-mapping-1 (graph-delta pins) | 12 | 12/12 | 12/12 (`0x22200001` -> `0x02200001`; StaggerU 32, shift 2 kept) | 0 |

`uso1` launches `0x00000001` everywhere (the incumbent clamp), `map0` launches the same word as
`col` on all 12 pins. So the heuristic strata are a **null rewire** for `col` (P1) and the pins are
the **real rewire** (P2), exactly as predicted; graph-delta §6.1's "mapping 0 on all eight cells"
extends to all sixteen.

### 3.2 Bitwise gates on exactly the timed solutions

`bench/gfx1201/uso_col_gate.sh` with the shared `rowcol_equivalence_harness` (rebuilt against
this build; it now also prints a column-0 hash), f16 TN, `--repeat 3` in one process, narrow
fill. Pins are run at both 128 and 512 tokens with `--solution IDX` (24 runs: the reviewer's
point 2 is closed — the four timing indices 10660, 10555, 9950, 10614 are now gated); the heuristic
set runs the heuristic pick, which is the same kernel hipblaslt-bench timed on 16/16 cells.
Summaries: `bench/gfx1201/results/uso_col_gate_{pin,heur}_summary_gfx1201.csv`.

| set | arm | column clause uniform | row clause uniform | run-to-run identical (3 reps) |
|---|---|---|---|---|
| pins (24) | `base` | 12/24 | 24/24 | 24/24 |
| | **`col`** | **24/24** | 1/24 | 24/24 |
| | `map0` | 24/24 | 1/24 | 24/24 |
| | `uso1` | 24/24 | 24/24 | 24/24 |
| heuristic (16) | `base` | 16/16 | 1/16 | 16/16 |
| | **`col`** | **16/16** | 1/16 | 16/16 |
| | `uso1` | 16/16 | 16/16 | 16/16 |

Cross-arm identities of the full output D: **D(col) == D(map0) on 24/24 pinned runs** and
**D(col) == D(base) on 16/16 heuristic cells** — the two halves of P1/P2, bit for bit.

**The gate passes: column (token) equivalence holds on every timed solution, at both token
counts, with StaggerU on.** Details worth keeping:

- *The control is order-sensitive where it must be.* `base` on the pins breaks the column clause
  on exactly the 12 runs where `ceil(N/MT1) >= 2` (all the 512-token runs: MT1 = 128 or 256), with
  `N/MT1` distinct column groups and the first difference at column `MT1` — the graph-delta
  predictor, 24/24. So the narrow fill does expose a mapping-1 stagger, and `col`'s pass is not an
  artifact of an order-insensitive input.
- *The two row-uniform `col` cells are order-insensitive inputs, not exceptions.*
  llama3-8b-kv 128 tok / 10614 (pin) and qwen2.5-7b-gateup 128 tok (heuristic) are row-uniform
  under `col`, but there **every arm, including `base` and `uso1`, produces the same D** in row
  mode: the stagger's order change does not change any bit for that fill. Row non-uniformity
  under `col` is the expected price (axis theorem), seen on 23/24 and 15/16.
- *The shipped heuristic launch is already column-uniform on all 16 strata cells* (it resolves
  mapping 0). Without the mode that is an accident of selection, not a guarantee: the same
  library ships mapping-1 solutions at these shapes (the pins), and `base` breaks columns on them.
  Mode 2 turns the accident into a contract and repairs the mapping-1 launches without dropping the
  stagger.
- *Column 0 across token counts* (reported, outside the gate and outside scope): for each pinned
  solution, column 0 of D is bitwise identical at 128 and 512 tokens in **every** arm (12/12),
  including `base`. Expected: column 0 lives in N-tile 0, where a mapping-1 stagger is 0, and a
  mapping-0 stagger does not depend on N. This is not a batch-invariance claim (only one fixed
  solution was compared, and the heuristic picks different solutions at 128 and 512).
  Heuristic cells, for the record (reviewer replay): at fixed M/K the heuristic changes solution
  between 128 and 512 tokens in 8/8 shapes and column 0 differs in 7/8. That is a selection effect
  and is kept separate from the per-launch axis contract, which this mode makes and §3.2 gates.

## 4. ABBA parity of `col` against StaggerU-on (measured) `[M]`

Driver `uso_col_bench.sh ab`, gfx1201, f16 TN, adaptive timing (150 ms target, 800 ms cap), 4 reps
per cell. Slots are mirrored (`base col uso1 [map0 map0] uso1 col base`) plus a null pair
(`nA`/`nB` = `base`). Timing ran under `gpu-lock` in batches of 12 rep-cells. Reduced by
`uso_col_report.py ab`; summaries are in `bench/gfx1201/results/uso_col_ab_{heur,pin}_summary_gfx1201.csv`.
Two retention rules are reported: STRICT (graph-delta's: a rep-cell is kept only if every slot
converged with cv <= 0.20) and SLOT (drop only slots with cv > 0.20 or no value; corrected from "0.05" after review). Per-cell numbers are aggregated within
the cell first (geomean over reps). "in-noise" means |mean| <= max(null median, 2SE). It is a
noise diagnostic, **not proof of parity**.

### 4.1 Heuristic cells (16 = 8 shapes x 128/512 tokens)

All vs kept: STRICT keeps 39 of 64 rep-cells (14 of 16 cells; excluded: llama3-8b-gateup/128 and
llama3-8b-kv/512); SLOT keeps 64 of 64.
Null: STRICT median |.| 0.97%, SD 4.60%; SLOT 1.11%, SD 7.75%.

| rule | `col` vs `base` geomean, 128 / 512 / all | `uso1` vs `base`, 128 / 512 / all |
|---|---|---|
| STRICT | +1.34% / +0.13% / **+0.75%** | +27.8% / +4.0% / +15.6% |
| SLOT | +2.90% / +0.39% / **+1.64%** | +36.5% / +11.7% / +23.5% |

Per cell (SLOT), `col` is in-noise on 15 of 16. `uso1` is slower beyond noise on 11 of 16, with
qwen2.5-7b-down/128 at +62.8% and llama3-8b-gateup/128 at +48.6%.

The exception is **llama3-8b-kv/128** (+22.4% ±20.0, min +6.8%). `col` and `base` are the same
launch there (§3.1: identical solution and `internalArg0`), so the gap cannot come from the edit.
It was re-tested with 8 more reps (`uso_col_ab_heur_kv.csv`). This run uses the fixed driver, which
records the launched UID per slot: `base`, `col` and `uso1` each launched one UID in all 16 of
their slots. Result, SLOT (8 reps): `col` **+1.94% ±11.2 (min -0.39%), in-noise**; STRICT
(5 of 8 reps): `col` **+9.73% (min +2.13%)**, so the signs are mixed. The null I first quoted
(median |.| 6.74%, SD 14.2%) pooled both kv cells. Per cell (SLOT): kv/128 null median |.| 15.08%,
SD 19.77% (n=6); kv/512 1.31% / 1.96% (n=5); STRICT kv/128 local null 20.16% / 21.87%. kv/512
gives -1.08% ±2.2. kv/128 is a ~25 us kernel whose null is wider than any effect the edit could
have; the cell is **unresolved by timing**, and the identity of the launches (same UID, same
`internalArg0`, bitwise D) is the evidence that `col` changes nothing there.
`bench/gfx1201/results/uso_col_ab_heur_kv_retest_summary_gfx1201.csv`.

**P1 holds:** on every heuristic cell mode 2 is a null rewire (§3), bitwise D(col) == D(base)
16/16. Timing is in noise on 15 of 16 cells, and the 16th (kv/128) is unresolved, not a
measured cost. The no-cost claim rests on the launch identity, not on the timing.
`uso1` costs +16% to +24% on the same cells.

### 4.2 Pinned shipped-mapping-1 solutions (12 cells)

All vs kept: STRICT keeps 18 of 48 rep-cells (10 of 12 cells; excluded: llama3-8b-kv/128/9950 and
llama3-8b-kv/512/10614); SLOT keeps 45 of 48 (12 of 12).
Null: STRICT median |.| 2.33%, SD 3.27%; SLOT 1.78%, SD 3.63%.

| cell (N_out/tokens/K) | idx, MT | `col` vs `base` mean (min) | `map0` | `uso1` | verdict for `col` |
|---|---|---|---|---|---|
| llama3-8b-q 4096/128/4096 | 10660, 128x128x32 | -17.67% (-14.71%) | -17.00% | +1.09% | faster |
| llama3-8b-gateup 14336/128/4096 | 10660 | -35.33% (-29.81%) | -35.87% | +0.92% | faster |
| llama3-8b-down 4096/128/14336 | 10660 | -40.85% (-34.23%) | -40.61% | -2.13% | faster |
| llama3-70b-q 8192/128/8192 | 10660 | -37.13% (-34.86%) | -36.19% | +1.46% | faster |
| llama3-70b-gateup 28672/128/8192 | 10660 | -33.10% (-31.88%) | -33.78% | -1.85% | faster |
| llama3-8b-kv 1024/128/4096 | 9950, 16x128x32 | -16.25% ±32.8 (-14.64%) | -19.11% | +40.58% ±43.8 | in-noise (noisy) |
| llama3-8b-kv 1024/512/4096 | 10614, 64x256x32 | -28.88% (-15.12%) | -27.71% | -1.28% | faster |
| llama3-8b-q 4096/512/4096 | 10555, 128x256x32 | **+3.22% (+6.35%)** | +3.89% | +3.15% | **slower** |
| llama3-8b-gateup 14336/512/4096 | 10555 | -1.57% (-3.65%) | -2.33% | +0.43% | in-noise |
| llama3-8b-down 4096/512/14336 | 10555 | +0.01% (+1.10%) | -0.38% | +1.18% | in-noise |
| llama3-70b-q 8192/512/8192 | 10555 | **+6.55% (+7.58%)** | +7.48% | +5.56% | **slower** |
| llama3-70b-gateup 28672/512/8192 | 10555 | **+11.81% (+11.33%)** | +12.45% | +1.50% | **slower** |

(SLOT rule, geomean over 4 reps; kv/512 has 2 reps.) `col` vs `map0` is a direct null, because
the two are the same launch (identical `internalArg0`, bitwise D 24/24). Their difference stays
within 1 pp on every cell except two: the noisy kv/128, and kv/512 (idx 10614, `S` 2 -> 16),
where `col` vs `map0` is -1.61% (-1.17 points vs `base`). Neither is outside the band of its own
null, so the timing harness does not create a systematic `col`/`map0` difference. Geomean of `col` vs `base`: -31.3% at 128 tokens, +0.4% at 512.

**Weighting and missing mirrors (reviewer).** The token-band geomeans above pool rep-cells, so a
cell with more retained reps weighs more. With one vote per cell (median over its reps, then
geomean over the 6 cells of the band), `col` vs `base` is -28.6% at 128 and **-2.4%** at 512, not
+0.4%. The sign at 512 flips because the one-vote mean is dominated by kv/512 (-28.9%, 2 reps).
Neither aggregate is a parity statement; the per-cell table is the result. SLOT also keeps
rep-cells in which an arm retained only one of its two mirrored slots, so those cells are not
full ABBA blocks. Only 32 of the 45 SLOT pin rep-cells (57 of 64 heuristic) have a complete null
pair. Counted per arm: in those 45 blocks there are **26 singleton arm-pairs**, where an arm kept
only one of its two mirrored slots (`base` 7, `uso1` 9, `map0` 6, `col` 4). Heuristic band geomeans barely move under one-vote weighting (`col` +2.5% / -0.2%; `uso1`
+36.8% / +11.7%).

**Predeclared checks** (reviewer; per rep, mean/min with that rep's null):

| check | prediction (§2) | `col` per rep (mean/min) | sign (mean, min) | Codex replay of `map0` | result |
|---|---|---|---|---|---|
| 14336/128/4096 idx 10660 | gain | -35.10/-31.07, -34.42/-29.11, -36.63/-31.19, -35.17/-27.80 | -, - | -34.28/-29.99 | **confirmed** |
| 28672/512/8192 idx 10555 | flagged, loss possible; retest +17.3% | +13.30/+12.30, +12.46/+11.29, +8.70/+11.23, +12.83/+10.50 | +, + | +12.64/+13.02 | **loss confirmed, about +12%** (the earlier +17.3% was the high tail) |
| 4096/512/4096 idx 10555 | near-neutral | +2.10/+7.42, +4.48/+3.50, +3.65/+5.97, +2.67/+8.56 | +, + | +7.70/+7.63 | **not neutral: small consistent loss** (+3.2% mean, +6.4% min). Per-rep nulls -3.6 to +1.5%, so the sign holds in every rep. |

**Against P2 (sign: no loss where the flip keeps or adds K starts).** It holds on the five
128-token idx-10660 cells and on kv/512. There `S` goes from 1 (one N tile, so a mapping-1 driver
is constant) to `min(32, M/128)`, and the gains are large. It **fails on 3 of the 5 512-token
idx-10555 cells**, where `S` also rises (2 -> 32). P2 is therefore false as a general statement
even inside this panel, consistent with the reviewer's FP8 counterexample (§2.1).

### 4.3 The missed cells, from the graph `[H]`, and the next minimal edit `[P]`

On the three slower cells (idx 10555, MT128x256x32, 512 tokens = 2 N tiles, SU 32, shift 2),
the shipped launch already has `S(1) = 2` distinct K starts. Its driver is the N tile, so all
`M/128` workgroups of one N column read the shared activation panel B (K x 256) in lockstep, and
the two N columns are offset by one click. `col` swaps that for 32 starts driven by the M tile. The
B panel of each N column is then read at up to 32 K offsets at once, while the two workgroups
sharing an A panel now start together. This is the K_START_SPREAD vs SHARED_OPERAND_REUSE trade
of graph-delta §4: more spread, less temporal reuse of the panel shared along the driven axis. At
128 tokens there was no spread to lose against (`S(1) = 1`), and the trade is all gain. At 512 it is
a trade, and the graph does not tell its sign. B is 4 to 14 MiB here, well inside the 64 MiB MALL,
so the footprint flag does not separate the losers (8b-q, 70b-q, 70b-gateup) from the neutral
cells (8b-gateup, 8b-down). This is a hypothesis, not a derived magnitude.

Next minimal edit (proposed, **not run**; host-only, column-safe, no search). Under mode 2, when
the shipped launch already had `S_shipped >= 2` on its own driver, cap the column-safe stagger at
that count: `SU := min(SU_eff, S_shipped)` with mapping 0. When `S_shipped == 1`, leave SU alone.
(Reviewer caveat: this is valid as written only where `S_shipped` is a power of two, which is 2
on the target pins. The host requires SU to be a power of two, and the mask `SU-1` gives `SU`
offsets only then: 3 shipped N tiles would need SU 3, which is illegal, and a mask of 2 gives 2
offsets, not 3. A general rule must round `S_shipped` down to a power of two.)
The driver stays a function of the M tile only, so the column contract is unchanged; the edit only
stops `col` from adding spread the shipped launch did not have. `[P]` if run: the 128-token
cells are untouched (rule inactive, same launch as now); on the 512-token idx-10555 cells the `col`
loss shrinks toward the `base`/null band. The falsifier is any of the three cells staying outside
the floor. Telling it apart from the reuse hypothesis needs the `S_shipped`-capped launch measured
against `col` on those three cells only.

### 5.3 The scoped device-library build (measured) `[M]`

`bench/gfx1201/uso_col_optb_build.sh -g G`: two single-logic-file TensileLite libraries from this
session's generator — `control` (the shipped GridBased `Alik_Bljk HHS ..._SHB_HA_S_SAB_SCD_SAV` file)
and `gsuG` (the same file with **one** solution, file index 729 = full-library index 10613, changed
`GlobalSplitU: 1 -> G`; `GlobalSplitUCoalesced` stays false, `MultipleBuffer`, everything else
held). Built for G = 4, 8, 16 (about 47 s each, CPU).

| check | result |
|---|---|
| `.co` code object | **byte-identical** between `control` and every `gsuG` |
| assembly (`--keep-build-tmp`, 718 `.s` files) | identical, compared one level below `build_tmp/{CONTROL,GSU4,GSU8,GSU16}` (correction: the script's first `diff -rq` of the parents stopped at the unlike directory names; fixed in `uso_col_optb_build.sh`, re-run 0 differing files at every G) |
| master/lazy/mapping `.dat` | identical |
| per-type solution `.dat` | differs **only in solution 729**: `sizeMapping.globalSplitU` 1 -> G, its name (`_GSU1_` -> `_GSUG_`), and two problem predicates that depend on G, `WorkgroupNumberCheck` `[64,64,1]` -> `[64,64,G]` and `GlobalSplitUCheckMinK` `[32,1]` -> `[32,G]` (correction after review: the first version said "only globalSplitU"). GA 2 in both; stored `solutionUid` unchanged, so arms are matched by effective G and library variant, not by UID |

So the §5.1 claim holds as a measurement: **regenerating the incumbent at GSU>1 produces the same
kernel**; the only thing a rebuild changes is the default GSU in the solution metadata. Launch
arguments (`uso_col_optb_ab.sh -A`): `b4/b8/b16` launch the same GEMM kernel with
`internalArg0 = 0x04/0x08/0x10` (GSU in the low byte, stagger fields 0) plus the
`..._PostGSU{G}_VW4` reduction kernel; `b8rt` (`--splitk 8` on the unmodified GSU-1 solution)
launches exactly the same pair with the same arguments as `b8`. The scoped `uso1` launch is
bitwise identical to the full-library `uso1` launch of 10613 on both cells (row-mode hashes
`66b4cb29...` and `8f4eb3de...` in both gate sets), so scoped index 729 is the incumbent.

**Both-axis bitwise gate** (`bench/gfx1201/uso_col_optb_gate.sh`, harness `--solution 729`,
3 repeats; `bench/gfx1201/results/uso_col_optb_gate_summary_gfx1201.csv`): on llama3-8b-down and
qwen2.5-7b-down at 128 tokens, `b4`, `b8`, `b16` are **column-uniform 2/2, row-uniform 2/2 and
run-to-run identical 2/2 at every G**, and every `bG` output differs from `uso1`'s (the split really
reorders the sum; the pass is not a no-op). `base` breaks rows (16 and 29 distinct row groups),
as the shipped mapping-0 stagger must. P5(a) holds.

### 5.4 Option B timing (measured) `[M]`

Run: `uso_col_optb_ab.sh -r 4` under `gpu-lock`, gfx1201, mirrored slots
`base uso1 b4 b8 b16 b8rt b8rt b16 b8 b4 uso1 base` plus a null pair (`nA`/`nB`, both `base`), adaptive
timing (150 ms target, 800 ms cap), 128 tokens. Raw CSV in `~/pt-data/uso-column-mode/`
(`uso_col_optb_ab.csv`), reduced by `uso_col_report.py ab --arms uso1,b4,b8,b16,b8rt`.
Read only after the §5.2 correction was committed (`c1574705419`).

**Frame correction (2026-12-16T01:32-08:00, reviewer).** The first version of this section said slots are
dropped at cv > 0.05. `uso_col_report.py` uses **cv <= 0.20** (graph-delta's rule) for every
column of the delta table below. The vs-`uso1` and `b8rt`/`b8` figures were computed separately at
cv <= 0.05, i.e. on a different population. They are replaced below by one frame: the report's
`--ref` option, cv <= 0.20, the same rep-cells for every column. The median-us table is
descriptive only (cv <= 0.05 slots).

Retention (cv <= 0.20): SLOT rule 7 of 8 rep-cells, STRICT rule 4 of 8 (2 per cell).
Null (`nB` vs `nA`): median |.| 2.25%, SD 3.41% (SLOT); 2.42% / 3.44% (STRICT).
Per-cell median of slot means (us, cv <= 0.05):

| cell | base | uso1 | b4 | b8 | b16 | b8rt |
|---|---|---|---|---|---|---|
| llama3-8b-down 128 | 241.0 | 335.3 | 276.6 | 514.0 | 565.3 | 516.3 |
| qwen2.5-7b-down 128 | 265.1 | 439.2 | 297.7 | 476.7 | 549.4 | 477.7 |

Deltas, one frame (cv <= 0.20; geomean over reps within the cell; STRICT = 2 reps per cell is the
primary column, SLOT in parentheses where it differs; vs `uso1` is the report's `--ref uso1`):

| cell | arm | vs `base` STRICT (SLOT) | vs `uso1` STRICT (SLOT) |
|---|---|---|---|
| llama3-8b-down | b4 | +14.81% (+22.02% ±15.25: one SLOT rep keeps a single b4 slot with cv 0.099 at +45.5%) | -16.18% (-11.83% ±11.23) |
| llama3-8b-down | b8 | +111.65% | +54.54% (+52.30%) |
| llama3-8b-down | b16 | +134.26% | +71.04% (+68.76%) |
| qwen2.5-7b-down | b4 | +10.97% (+11.49%) | -32.79% (-32.60%) |
| qwen2.5-7b-down | b8 | +78.07% | +7.86% (+8.07%) |
| qwen2.5-7b-down | b16 | +106.23% | +24.92% (+24.96%) |

`b8rt` vs `b8` (`--ref b8`): STRICT -0.269% (llama) / -0.085% (qwen); SLOT +0.366% / +0.199%.
All in-noise (corrected: the first version mixed rules).

**Sensitivity frame cv <= 0.05** (`USO_COL_CV_MAX=0.05 uso_col_report.py ab ...`, recomputed here
and agreeing with the reviewer). SLOT keeps 6 of 8 rep-cells (not 7), and the null median |.| is
2.42% (SD 3.73%). `b4` vs `base` is **+15.05%** on llama (3 reps, min +15.11%) instead of
+22.02%, and +11.49% on qwen. The +22.02% SLOT figure at cv <= 0.20 is pulled up by one rep
(rep 4) whose only surviving `b4` slot has cv 0.099 and reads +45.5%. The published frame stays
cv <= 0.20. At either cutoff, STRICT (+14.81% llama, +10.97% qwen) is the better b4 estimate.

Superseded first-version table (kept for the record; its vs-`uso1` column is the cv <= 0.05 population):

| cell | arm | vs `base` mean (min) | predicted vs `base` (corrected §5.2) | vs `uso1` measured | predicted vs `uso1` |
|---|---|---|---|---|---|
| llama3-8b-down | uso1 | +38.4% (+34.7%) | +35.4% | 0 | 0 |
| llama3-8b-down | b4 | +22.0% ±15.3 (+18.5%); STRICT +14.8% | +32.5% | **-16.9%** | -2.1% |
| llama3-8b-down | b8 | +110.8% (+109.5%) | +36.5% | +52.4% | +0.8% |
| llama3-8b-down | b16 | +133.6% (+136.1%) | +58.6% | +68.5% | +17.1% |
| qwen2.5-7b-down | uso1 | +65.4% (+66.7%) | +63.4% | 0 | 0 |
| qwen2.5-7b-down | b4 | +11.5% (+10.6%) | +43.0% | **-32.6%** | -12.5% |
| qwen2.5-7b-down | b8 | +78.8% (+80.1%) | +36.1% | +8.5% | -16.7% |
| qwen2.5-7b-down | b16 | +106.7% (+105.6%) | +47.5% | +25.3% | -9.8% |


Against P5 (as corrected):
- (a) both-axis and run-to-run bitwise: **holds** (§5.3).
- (b) no g reaches parity with stagger-on: **holds** on both cells. The best point, g=4, stays
  +11.5% (qwen) and +15 to +22% (llama) above `base`, well outside the 2.25% floor.
- (c) better than `uso1`: **holds at g=4 only**, and by much more than predicted (-16%, -33%).
  At g=8 and g=16 it is slower than `uso1` on both cells. For llama, the corrected (c) already
  predicted g=8/16 to be no better than `uso1` (+0.8%/+17%), so only the size is wrong there (+55%
  and +71%). For qwen the sign is wrong as well: -17%/-10% predicted, +8%/+25% measured.
- (d) regenerated GSU=8 equals runtime `--splitk 8`: **holds for launch and timing** (the probes
  show the same kernel pair with the same arguments in all six launches per cell, and timing is
  within +0.4%). The bitwise half of (d) needed a separate replay: the harness gate cannot
  launch the runtime override, so in the timing run `b8rt` had only the per-axis
  `--uniform_check` gate (`uso_col_optb_rtgate.sh`, §5.5). **Independently closed by `pt/codex-review` round 20**
  (`tools/codex_review_b8.py`, predeclared in `7708724e884`). Through the C++ API
  (`GemmTuning::setSplitK(8)` on the control build vs the regenerated g=8 solution; USO 1, f16 TN,
  N=128, both down shapes), all 24 calls give D bytes identical within axes, across repeats and
  between b8 and b8rt, and the four D hashes match this session's b8 gate. That holds for g=8 on
  these builds only.
  **Prediction for g=4 and g=16 `[P]` (2026-12-16T02:04-08:00, commit `191ba2c6617`, before the run).**
  `bench/gfx1201/uso_col_optb_bytes.py` repeats that comparison for g = 4 and 16 (and g = 8 as a
  cross-check of round 20): regenerated `gsuG` default vs `control` + `GemmTuning::setSplitK(G)`,
  same pinned index 729, USO 1, narrow seed 1, both down shapes, both axes, 3 prefills. Predicted
  from §5.3 (same code object; the rebuild changes only the default GSU and two G-dependent
  predicates): the same kernel pair and `internalArg0` words in both arms, the same workspace,
  and **equal D bytes** in every (G, shape, axis), axis-uniform, finite and nonzero. Falsifier: any
  byte difference between the two arms.
  **Result `[M]` (2026-12-16T02:05-08:00, under gpu-lock, 24 processes x 3 launches): holds at
  g = 4, 8 and 16.** In all 12 (G, shape, axis) cases the regenerated default and the runtime
  split give **equal D bytes**, the same kernel sequence (GEMM + `PostGSU{G}_VW4`) and the same
  `internalArg0` words, and the same workspace (8/16/32 MiB llama, 7/14/28 MiB qwen). Every
  launch is axis-uniform with first_diff -1, prefill-independent (saved D = first launch x 3),
  finite and nonzero, and all 12 harness hashes equal the `b4`/`b8`/`b16` hashes of the earlier
  gate (`uso_col_optb_gate_summary_gfx1201.csv`). The g=8 half reproduces round 20. Caveat: on
  llama row mode, g=8 and g=16 give the same D (hash `5ba4a11f...`), so on that one axis and fill
  the input does not tell those two G apart. The other 10 (G, shape, axis) hashes are distinct
  across G. `bench/gfx1201/results/uso_col_optb_bytes_gfx1201.csv`. No timing.
  **Correction (round 2):** each process makes **6** launches (3 GEMM + 3 `PostGSU{G}`), not 9.
  The CSV's `kernel_launches` column said 9 in all 24 rows: the parser counted each GEMM launch
  twice, once from its `Running kernel` line and once from its frame header. The column now
  says 6. Each arm is now also checked against its expected values: GEMM split word = G,
  `PostGSU` gsu = G, config split 0 (regen) or G (runtime), workspace 4·M·128·G bytes (§5.10).
- **The model has the wrong shape.** It predicts a shallow optimum across g=4..8, from a linear
  reduction term against a saturating spread term. The measurement shows g=4 much better than
  predicted and a cliff between g=4 and g=8. Both errors are much larger than the null.

Where the cliff sits, inferred `[D]` (not measured; **no per-kernel split is possible on this host**:
`rocprofv3` segfaults under WSL, and `bench/gfx1201/uso_col_optb_trace.sh` is kept for a host with
`/dev/kfd`). If the PostGSU reduction runs at the effective bandwidth the `base` launch reaches
(122.2 MB / 241 us ~ 0.5 TB/s), it costs about 34/68/137 us at g=4/8/16 on llama. Subtracting that
leaves a GEMM kernel of about **243 us at g=4, the same as stagger-on (241)**, but about
**446 us at g=8, slower than the unsplit `uso1` kernel (335)**. Qwen gives the same picture
(about 268 vs 265 at g=4; about 417 vs 439 at g=8). Unless the reduction kernel is several times
slower than bandwidth-bound, the cliff is in the main kernel. So at g=4 the split's start spread
recovers essentially all of the stagger's benefit, and something that switches on between g=4
and g=8 costs more than the spread gains. `[H]` candidates, not tested:
(i) GSUC=0 interleaves K, so each workgroup's K stride is `g*DepthU*bpe` = 512 B at g=4,
1024 B at g=8 and 2048 B at g=16, and the per-workgroup DRAM page locality degrades;
(ii) the grid grows from 512 to 1024 workgroups at g=8, past the resident capacity, and with
`WorkGroupMapping` 8 the second wave re-reads A panels. (Correction, reviewer: §5.2 point 1 called
the g splits of a tile "co-resident" because they are adjacent in `wg1`. That is unproven: `wg1`
increments only after 64 or 56 flat workgroup IDs, not with every ID.)
Telling (i) from (ii) needs counters, so the cause is left open here.

**Next minimal edit (first version, superseded by §5.6):** keep g=4 and flip one field,
`GlobalSplitUCoalesced 0 -> 1`. Each split then reads a contiguous `K/g` range, which removes the
interleaved stride of (i) and gives `g` split starts `K/g*bpe` bytes apart. For llama-down that
is 7168 B (mod 4096 = 3072, so distinct 256-B classes), not 128 B apart. (Wrong, corrected in §5.6:
the first version said GSUC is a compile-time parameter.) `[P]` for that edit, if run:
both-axis bitwise uniform as at GSUC=0; vs `base` at most the measured g=4 point (spread no
smaller, stride no worse). It is not run in this session.

**Comparison with `pt/codex-remap` (panel remap, `PanelPitchA`), design only, not duplicated.**
Both restore K-start spread without breaking either axis. Remap moves the spread into the **data
layout**: weights are packed with 256-byte gaps between panels, the same three kernels run, and
the order is fixed (two-sided, needs pre-packed weights; packing excluded from its timing). It
reports 3.3 to 37.4% below dense USO, and on gate128 it is +1.14% vs stagger-on, so not at parity.
Option B moves the spread into the **schedule**: no layout change and the same code object
(§5.3), at the cost of a reduction pass and `g`x workgroups. It is -17 / -33% vs dense USO at g=4
here, and no closer to stagger-on parity than remap (+11.5% to +22%). Neither design reaches
parity on these cells. Remap is the better choice where weights can be packed offline; option B
needs no layout contract, but its g must be held at 4 until the g>=8 cliff is explained.

### 5.5 Runtime-override arm, per-axis gate `[M]`

`uso_col_optb_rtgate.sh` (hipblaslt-bench `--uniform_check row|column`, 3 repeats, uso 1;
`bench/gfx1201/results/uso_col_optb_rtgate_gfx1201.csv`): `b8` and `b8rt` **pass both axes in 3/3
repeats on both cells** (24/24 checks). Negative control: the same check on `base` (uso 0, shipped
stagger) reports `row_uniform FAIL` (5 bad columns on llama3-8b-down), so the check is sensitive.
This gate checks axes only. The bitwise runtime-vs-regenerated comparison is in §5.4 (d): g=8 in
`pt/codex-review` round 20, and g=4, 8 and 16 in `uso_col_optb_bytes.py`, all equal.

### 5.6 Next edit: GSUC 0 -> 1 at g=4 — correction and prediction `[P]` (2026-12-16T01:32-08:00, before building)

**Correction `[V]` (reviewer).** GSUC is **not** compile-time on this kernel. From internal-args
version 2 on, `ContractionSolution.cpp:2056-2060` packs
`gsuc = param.gsuc() > 0 ? param.gsuc() : sizeMapping.globalSplitUCoalesced` into `internalArg0`
(bit 15), and the scoped control assembly already contains both the offset path and the stride
path (`Components/GSU.py` `GSUC` branches). So GSUC=1 at g=4 is the same code object with a
different packed word, **predicted `internalArg0 = 0x8004`**, like §5.1's GSU 1 -> g. The public
`--splitk` does not set GSUC. Build: `uso_col_optb_build.sh -g 4 -c` edits solution 729's
`GlobalSplitU 1 -> 4` and `GlobalSplitUCoalesced false -> true`. Variant `gsu4c`, arm `b4c`, uso 1.

**P6, before any GPU launch:**
- (a) CPU: `.co`/`.s` byte-identical to `control`; only solution 729 changes in the per-type `.dat`
  (`globalSplitUCoalesced` true, plus the GSU=4 fields of §5.3).
- (b) launch: the same GEMM + `PostGSU4_VW4` kernels as `b4`; `internalArg0` = 0x8004.
- (c) both-axis bitwise uniform and run-to-run identical (MultipleBuffer, fixed split order).
  D differs from `b4`, because each split now sums a contiguous K range.
- (d) timing. With GSUC=1, split s starts at `s*K/4`: 7168 B apart on llama (start offsets mod
  4096 = 0, 3072, 2048, 1024) and 9472 B apart on qwen (0, 1280, 2560, 3840). That gives **4
  distinct 256-B classes, against 2** for GSUC=0 g=4, and removes the interleaved K stride of
  hypothesis (i). (Address scope, reviewer: these residues are for one tile's split starts.
  Aggregated over all 64 row/column origins, qwen gives 4/8/16 classes for
  `uso1`/`b4`/`b4c`, not 1/2/4. Correction (01:53 review): qwen's row pitch is 18944 x 2 = 37,888 B,
  which is **not** a multiple of 2 KiB (37,888 mod 2048 = 1024). The model's numbers below use the per-tile scope.) Under the same
  camping model as §5.2, the residual camping falls from
  +16.5% to +7.1% (llama) and from +29.6% to +12.7% (qwen). Predicted `b4c` vs `b4`: about
  **-8% (llama) and -13% (qwen)**. That model already got the shape across g wrong (§5.4), so the
  firm prediction is only the sign. Falsifier: `b4c` not faster than `b4` beyond the null floor
  on either cell.

### 5.7 P6 measured: GSUC 0 -> 1 at g=4 `[M]`

- (a) **holds.** `.co` and 718 `.s` byte-identical to `control`; in the per-type `.dat`, solution
  729 differs from `gsu4` only in `globalSplitUCoalesced` (true) and its name.
- (b) **holds.** `b4c` launches the same GEMM + PostGSU pair as `b4` (identical kernel-name set)
  with `internalArg0 = 0x00008004`.
- (c) **holds.** Column- and row-uniform and run-to-run identical 2/2 on both cells (3 repeats,
  exact IDs, pinned algo). D differs from both `b4` and `uso1`.
  `bench/gfx1201/results/uso_col_optb4c_gate_summary_gfx1201.csv`.
- (d) **falsified.** `uso_col_optb_ab.sh -a "uso1 b4 b4c" -r 4`, cv <= 0.20, one common frame
  in which every arm (`base`, `uso1`, `b4`, `b4c`, null pair) must be retained. Corrected after
  review (01:53): the first version used a frame that did not require the `uso1` slots, which
  kept 3 llama reps instead of 2. `b4c` vs `b4`, mean/min: STRICT (**2 of 4 reps per cell**) llama
  -0.42/-0.57%, qwen +0.89/+0.62%. SLOT (4 reps) llama -0.88/-0.48%, qwen -1.38/-1.41%. Null
  median |.| is 2.04% (STRICT) and 1.54% (SLOT). All are in-noise; predicted were -8% and -13%.
  Going from 2 to 4 distinct 256-B start classes (a **doubling**, not a quadrupling as first
  written) and removing the interleaved K stride changes nothing measurable at g=4.

Re-measured in the same run: `b4` vs `base` +12.03% (llama), +12.40% (qwen) STRICT; +13.62% /
+12.41% SLOT. `b4` vs `uso1`: STRICT -13.86% (llama) / -33.58% (qwen); SLOT -16.24% / -32.82%.
This replicates §5.4.
`bench/gfx1201/results/uso_col_optb4c_ab_summary_gfx1201.csv`.

**What this says, from the graph `[H]`.** At g=4 the remaining gap to stagger-on is about the
size of the modelled reduction traffic `r(4)` of §5.2 (13.7% llama, 10.4% qwen, against measured
+12 to +14% and +11 to +12%). Correction (01:53 review): the first version said the gap
**equals** the reduction and that the split "recovers all of the camping". That is not
supported. `r` is modelled *traffic*, not time. GSUC 0 -> 1 changes the start addresses and the
K stride together and leaves the reduction alone, so a null result there fits more than one
mechanism. The reading "what is left at g=4 is mostly the MultipleBuffer reduction pass" is a
hypothesis consistent with the numbers, not a decomposition. It would need the per-kernel split
(GEMM vs PostGSU time) that this host cannot profile (§5.4). Within that caveat, (i) is not
supported as a cost at g=4, and is untested at g=8 (GSUC=1 was built only for g=4).
A candidate next edit on the reduction edge is g=2, which halves `r` (6.9% / 5.2%). Note against
it: under GSUC=0 the two split starts are {0, 128} B, which falls in **one** 256-B class by the
original proxy, the same as `uso1`. So the class model predicts g=2 loses the spread, and
P6 just showed that this model has no predictive power. No sign or magnitude is predicted, and
g=2 is not run. Picking g by trying values would be the unfrozen sweep the standing directive
rules out.

### 5.8 Scope notes for the library change (review items, recorded)

- Grouped C API: the cached `GroupedLaunch` now keys on the effective mode, and the
  average-problem heuristic receives the int mode (commit `251ea463083`). `[V]` CPU:
  `tools/uso_col_cache_probe.sh` compiles the real reuse predicate, the effective-mode line and
  the store line from the source at a given commit. It drives all nine (first, second) mode
  pairs, including 2 -> 1 and 0 -> 2, through the descriptor and through the handle, with the
  same algo, workspace and stream and no new heuristic. At `4ab8978b482` it reuses the stale
  launch on 6/6 mode changes on each route and exits 1, reproducing `pt/codex-review` round 18.
  From `251ea463083` on it reuses 0/6, still reuses 3/3 same-mode launches, refuses 0/9 changed
  indices, and exits 0. `[M]` GPU: `GroupedMatmul.smoke_UsoModeChangeRebuildsCachedLaunch`
  checks 2->1, 0->2, 1->2 and 1->0 on both routes, comparing the bytes after the change with a
  fresh launch. It **skips on gfx1201**, because this library ships no grouped solutions (0
  grouped logic files; every `GroupedMatmul` launch test skips here). So on this GPU the evidence
  is the CPU probe, and the stale reuse was never a reachable GPU failure here.
- API precedence (pref other than -1, then descriptor, then handle; `handle.h`
  `effective_uniform_summation_order`). **Correction: the first version of this bullet said the ext
  path's behaviour was intended. It was a bug, now fixed (`3a99fa088af`).** With a default
  GemmPreference (-1), `GemmInstance::algoGetHeuristic` passed the *handle's* mode, and
  `rocblaslt_algo_get_heuristic_cpp` wrote it onto every problem. That overwrote the mode
  `setProblem` had resolved from the matmul descriptor. `[M]` on gfx1201, before the fix:
  descriptor 1 with handle 0, and descriptor 1 with handle 2, both launched with **rows not
  uniform** (`GroupedMatmul.smoke_UsoExtDescriptorModeOutranksHandle` failed 2/2; 512x512x4096 f16
  TN, inputs with one +H/-H pair so the result depends on summation order). Now -1 keeps each
  problem's own mode, as `isAlgoSupported` already did, and an explicit preference or the grouped
  C path's effective mode still overrides. After the fix the test passes and both cases
  discriminate (the handle's mode launches different bytes from mode 1). Regression run:
  153 passed / 0 failed in the USO, aux, tuning and grouped suites, and 66 / 0 in the ext-adjacent
  suites (the rest skip). Logs are in `~/pt-data/uso-column-mode/fix/`. Consequence: mixed
  per-descriptor modes in an ext `GroupedGemm` now reach `calculateGroupedAutoStaggerU` per
  problem, where the strictest mode wins (`UsoGroupedMixedModesTwoSidedDominates`).
- Gate integrity: `bench/gfx1201/uso_col_gate_mutation_check.sh` makes the reviewer's four edits to
  the raw option B gate CSV: drop the last qwen b16 row repeat, set rep 3 to 2, set rep 3 to 4, and
  set algo 729 to 730. Each now scores that (cell, arm, clause) incomplete (0/0/0), and the
  original scores 1/1/1 (exit 0). *Superseded by §5.10: a whole lost cell was still accepted.*
- Harness/scorer: `tools/uso_predictor.py` accepts ALGO lines with and without `col0` and scores
  every repeat's ALGO line. It now also exits if any file has an ALGO line it cannot parse, so
  the 782 -> 0 drift fails loudly. The harness `SUMMARY` counts solutions on their first repeat
  only (now commented in the source). No gate uses it; the gates read every repeat's ALGO line.
  *Superseded by §5.10: parsing every line did not make the evidence complete.*


### 5.9 Correction round 2: a default preference after an override on one C++ `Gemm` (2026-12-16T04:05-08:00, prediction before the fix) `[P]`

**Defect** (reviewer `pt/codex-review` round 28, measured by the reviewer at `b12a66e7470` on this
GPU, `tools/codex_review_preference.py`, exit 1). One `hipblaslt_ext::Gemm`, handle 1 and
descriptor 1, pin 10613 (q128 f16 TN 4096x128x4096). The preference sequence is [-1, X, -1, 1]
with X = 0 or 2. The second -1 still launches the override's packed word `0x01200001` and its D:
384 unequal FP16 elements per row-fill launch. A fresh -1 and the final explicit 1 are uniform.

**Cause** `[V]` (code at `b12a66e7470`):
- An explicit preference overwrites the problem's mode and the regular tuning key:
  `tensile_host.cpp` `applyUniformSummationOrder`, called from `rocblaslt_auxiliary.cpp`
  `rocblaslt_algo_get_heuristic_cpp` and from both `hipblaslt-ext.cpp`
  `GemmInstance::isAlgoSupported` overloads.
- A later -1 skips the call. Nothing kept the value `setProblem` had resolved, so skipping it
  kept the last override.

**Fix** (design, before building):
- `gemmCreate`, `groupedGemmCreate` and `initTensileGemmData` record two things: the mode
  `setProblem` resolved for each problem (its descriptor's value, else the handle's; one per grouped
  member), and the tuning key's mode as `setProblem` left it.
- `applyUniformSummationOrder(-1)` puts both back.
- The three callers now call it for every preference value. The handle is never read at restore.

**Predictions** `[P]`:
- **P7a (unfixed library, with only the read-only test hook added).** The new same-instance gtest
  fails at each reset stage:
  - The problem's mode stays at X instead of 1.
  - The packed word and D differ from the fresh stage wherever the override changed them.
  - Grouped members set up as descriptors [1, 2] stay at [X, X] instead of [1, 2]. This is a
    state check, so it runs on gfx1201 even with no grouped solutions.
- **P7b (fixed library).** The same test passes:
  - Each reset stage has mode 1, a tuning key equal to the fresh one, the same packed word, and
    D bitwise equal to the fresh D. This holds for descriptor 1 with handle 1, descriptor 1 with
    handle 0 (not restored from the handle), and descriptor -1 with handle 1.
  - Grouped members return to [1, 2].
- **P7c (reviewer tool on the fixed library).** Exit 0, with words [1, `0x01200001`, 1, 1]. The
  reset D equals the fresh D (row-fill hash `1fa8b23e042da383`). The override D is unchanged
  (`16248c5df5b1cf83`), because the explicit path is not touched.
- **P7d (no other launch changes).** Nothing changes without an earlier explicit C++ preference
  on the same instance. That covers the C API, the grouped C path (it always passes an explicit
  effective mode) and fresh C++ instances. The suites from round 1 keep their pass counts, plus
  the new tests.

**Results `[M]`** (gfx1201 RX 9070 XT, ROCm 7.2.0, WSL; everything under `orchestration/gpu-lock.sh`;
correctness only, no timing; logs in `~/pt-data/uso-column-mode/fix2/`).
- **P7a holds** (04:11 PST). Library with only the hook added (sha256 prefix `f0d3afa35845a9b6`):
  - `smoke_UsoExtDefaultPreferenceRestoresSetProblemMode` fails with 50 failures. All 12 cases
    discriminate. At the reset stage:
    - the mode stays 0 or 2 (12 failures);
    - D differs from the fresh D (12);
    - rows are not uniform, with 196,608 elements unequal to row 0 of their column (12);
    - the tuning key keeps the override (9).
  - The other 3 tuning-key checks pass only by accident: with no tuning file and an override of
    0, the default key value is already 0.
  - `smoke_UsoExtGroupedDefaultPreferenceRestoresEachMember` fails: the members stay at [X, X].
- **P7b holds** (04:15 PST). Fixed library (sha256 prefix `6c8c27f4daf964f2`): both tests pass.
  12/12 single-GEMM cases discriminate, covering three (handle, descriptor) pairs, two
  overrides, and with and without a tuning file. At the reset stage:
  - the mode is 1 and the tuning key equals the fresh key;
  - D is bitwise equal to the fresh D, rows and columns uniform;
  - the override still differs.
  The grouped members return to [1, 2] after every override (0, 2, 1).
- **P7c holds** (04:17 PST). The reviewer's `tools/codex_review_preference.py` (from
  `pt/codex-review`, run unmodified on the fixed library) exits 0:
  - All four runs (override 0 and 2, row and column fill) give words [`0x1`, `0x1200001`, `0x1`, `0x1`].
  - Only the override stage has unequal row elements: 384 on the row fill, 0 on the column fill.
  - `restored True` in all four runs.
  - The harness D hash for the row fill is `1fa8b23e042da383` on 9/12 launches (fresh, reset
    and explicit 1) and `16248c5df5b1cf83` on the 3 override launches (first row difference 1344).
    That matches the reviewer's table. The tool's `reset D` value is a sha256 of the same bytes.
- **P7d holds** (04:15–04:16 PST). Round-1 suites: 155 passed / 0 failed (153 plus the two new
  tests) and 66 / 0. The rest skip on this GPU.
- Committed source (`6cc68261afc`). clang-format was applied to the changed lines only
  (whitespace), and the library rebuilt to the same sha256 `6c8c27f4daf964f2`. The four USO
  gtests rerun on the rebuilt test binary: 3 pass, 1 skips (no grouped kernels on gfx1201).

### 5.10 Correction round 2: evidence tooling `[V]` (CPU)

- **Byte replay launch counts** (`bench/gfx1201/uso_col_optb_bytes.py`). The parser now reads
  complete `TENSILE_DB` frames: a `Kernel` header, the grid line and the argument lines. It
  requires one `Running kernel` line per GEMM frame. Per (G, shape, axis, arm) it checks:
  - the sequence [GEMM, `PostGSU{G}_VW4`] x 3 and the grids;
  - the GEMM `internalArgs` = G, `internalArgs1` `0x08010008`, sizes and alpha/beta;
  - the `PostGSU` gsu = G and its workspace pointer;
  - config split 0 (regen) or G (runtime), and workspace 4·M·128·G.
  The pointer-free frames must match between the two arms. `--check` on the saved data:
  12/12 equal bytes, 6 launches each.
- **Gate reducer frames** (`bench/gfx1201/uso_col_report.py gate`):
  - `--expect-cells` (a count or the exact `shape:tokens:index` list) and `--expect-arms` are
    now required.
  - A CSV whose cells, arms or clauses differ from the declaration exits 2 and writes nothing.
    This covers a whole lost cell, an extra or moved cell, and an undeclared arm.
  - An incomplete declared triple now exits 1. Before this change the reducer always returned 0.
  - `bench/gfx1201/uso_col_gate_mutation_check.sh` exits 0 on 13 cases (20 since the
    uso-col-parity hardening, notes/uso-col-parity.md section 7):
    - the original: exit 0, 1/1/1, and the same summary under the named declaration;
    - six triple mutations: exit 1, 0/0/0;
    - six frame mutations: exit 2, nothing written. These are all Qwen records lost (count and
      named), Qwen moved to 256 tokens (named; a count cannot see this), an undeclared arm, and
      no declaration.
  - The four published gate summaries come out byte-identical, each with exit 0, under their
    declared frames:
    - heur: 16 cells × base, col, uso1
    - pin: 24 cells × base, col, map0, uso1
    - optb: 2 cells × base, uso1, b4, b8, b16
    - optb4c: 2 cells × uso1, b4, b4c
- **Scorer completeness** (`tools/uso_predictor.py score`, the uso-fp8-r2 coordination item).
  Parsing the `col0` format was already fixed at `b12a66e7470`. Counting parsed lines still
  accepted incomplete logs (`pt/codex-review-2` round 3). Now every log is validated before
  anything is printed, and a failing log means exit 1 and no table. The checks:
  - strict ALGO / ALGO_REFUSED / SUMMARY syntax with 16-digit hashes;
  - exactly one SUMMARY at the end, matching the file name's dtype, fill, layout, uso, M, K and
    N, with mode col;
  - extent = N, and first_diff consistent with distinct;
  - one contiguous block per solution, with exactly `--reps` repeats (the declared harness
    `--repeat`; default 1, the harness default) and one kernel name;
  - SUMMARY ran/uniform/nonuniform equal to the first repeat of each solution, and refused equal
    to the ALGO_REFUSED lines.
  Every repeat is scored, so a late-only break counts as a miss. The table and the numbers are
  unchanged on all eight legacy uso0 logs. The N=32 f16 log still gives 782 records, MTn_min 16,
  168 predicted, 127 actual, 0 misses, 41 false positives.
  - `tools/uso_predictor_check.py` passes 28/28 on real logs (35/35 since notes/uso-col-parity.md
    section 7): the legacy log with `col0` added
    to every record and to every other record, and real 3-repeat gate logs with `col0` removed
    (same rows); --reps 3 accepted and default 1 rejected; 17 corruptions rejected; late-only
    breaks counted both as a lost false positive and as a miss.
  - The reviewer's `tools/codex_review_repeats.py` (from `pt/codex-review-2`, run on the working
    tree with `--repeat-flag=--reps --gate ~/pt-data/uso-column-mode/uso_col_optb_gate.csv`)
    reports 0 failed checks. Without `--repeat-flag` it reports 3: the 3-repeat positive
    controls are rejected because the scorer requires a declared count, as the reviewer asked.
    At `e11426ea53a` it still reports 13.
- The harness `SUMMARY` is unchanged (it still counts first repeats). Every consumer that gates
  on repeats reads each repeat's ALGO line.

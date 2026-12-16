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
| `clients/tests/...` | aux tests accept 2 (3 is the new out-of-range probe); `UsoColumnOnlyKeepsStaggerOnMappingZero` |

Design choice: **mode 2 keeps every other restriction of the two-sided mode** (GlobalAccumulation
atomics, Stream-K splits, grouped GEMM, the softwarePredicate selection filter). Those clauses
guard summation order along both axes for reasons unrelated to the stagger, so relaxing them is
not needed for the column clause and would widen the change. Consequence: the heuristic under
mode 2 filters exactly as under mode 1 except that stagger solutions keep their stagger.
Known gap: the tuning-cache key (`TuningCacheStore.cpp`) stores USO as a bool, so modes 1 and 2
share entries; this is safe because the launch clamp runs per launch either way.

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

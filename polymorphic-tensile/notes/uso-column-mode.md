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

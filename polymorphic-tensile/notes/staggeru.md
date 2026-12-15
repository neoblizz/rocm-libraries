# StaggerU deep dive (TensileLite / hipBLASLt), with a plan for removing it from the RDNA libraries

Session: `staggeru` (research, CPU-only, no benchmarking).
Base: fork branch `pt/staggeru`, on top of `develop` @ `9adc6cf750`.
All line numbers are from that tree. Every claim is tagged:

- **[V]** verified by reading the source or the shipped data in this tree,
- **[M]** a measurement (mine, or quoted from a cited record),
- **[H]** hypothesis / reasoning not yet confirmed by measurement.

Companion artifacts:
- `polymorphic-tensile/tools/staggeru_stats.py` — corpus survey (outputs to `~/pt-data/staggeru/`).
- `polymorphic-tensile/tools/staggeru_kernel_identity.py` — the "same kernel, different StaggerU"
  check described in §3.1.
- `polymorphic-tensile/tools/staggeru_effective.py` — the effective-stagger-after-clamp survey of
  §4.5, which is what makes the Class-0 set in §6.2 a measured number rather than an estimate.
- `polymorphic-tensile/tools/staggeru_classify.py` — an offline port of `origami::select_staggerU`
  that populates Classes 1–3 (§4.6) and emits the stratified benchmark set of §6.4.
- `polymorphic-tensile/tools/staggeru_selfcheck.py` — reconciles the three tools' outputs against
  each other. Every bug found while building them was partial data that still printed a plausible
  number, and every one was caught by a count reconciliation rather than by reading code, so those
  reconciliations are now executable (Appendix B).

---

## 0. The headline, before the detail

**StaggerU is a runtime dispatch argument, not a code-generation parameter.** TensileLite
classifies `StaggerU`, `StaggerUStride` and `StaggerUMapping` as *internal args*: two solutions
that differ only in those three fields compile to the **same code object**
(`SolutionStructs/Naming.py:78-91`). The generated kernel reads its stagger out of a packed
runtime argument every launch; the value in the logic YAML is only what the host packs. **[V]**

Five consequences that change the shape of the whole case study:

1. Converting the RDNA libraries to `StaggerU: 0` is a **pure logic-data edit**. No kernel
   regeneration, no new code objects, no change in VGPR/SGPR counts, code size, or scheduling.
2. The CPU assembly A/B that `projects/hipblaslt/harness/ab.md` and
   `shared/stinkytofu/harness/compare.md` put first in the verification order is **empty by
   construction** for this change — measured in Appendix A: byte-identical asm, same md5 — so it cannot be the filter that decides which kernels go to GPU
   A/B. Section 6 proposes what replaces it.
3. **Nearly half the work needs no measurement.** 26.2% of gfx1201 (25.4% of gfx1200) shipped size
   entries run with the stagger clamped to nothing, so `StaggerU: 0` is a provable no-op for them
   (§4.5); and of the rest, origami — the analytical model already in this repo — says no stagger is
   wanted for another 30.6% (25.7%) (§4.6). Combined: **48.8% of gfx1201 and 44.6% of gfx1200**
   entries are excluded analytically, and **no RDNA arch falls below 30%** (§4.6.2). The 550-shape
   gfx1201 benchmark set is generated from what is left (§6.4). **[M]**
4. **The shipped RDNA stagger looks mistuned rather than load-bearing.** Where origami does want a
   stagger, it agrees with the shipped (StaggerU, mapping, shift) triple on 1.2% of gfx1201 and 0.5%
   of gfx1200 entries. The systematic part is one constant: the shipped `StaggerUStride: 256` is an
   HBM channel width where origami uses a 128 B L2 line, which makes the stride shift differ by
   exactly one on 91–98% of entries (§4.6 Finding 6). **[M]**
5. The expensive part is not "regenerate kernels", it is "decide which *solution* each shipped
   size entry should select once stagger is off". That is a **selection** problem, which is
   exactly what `shared/origami` already models analytically — including, already today, a
   `select_staggerU` predictor (§5.2).

And a correction to the premise in the session spec: **StaggerU is run-to-run deterministic.**
What it breaks is *row/column uniformity within a single run*, and the dependence of a result on
problem shape and on which solution the heuristic picked. The run-to-run non-determinism in this
stack comes from atomic accumulation (GSU / `GlobalAccumulation` 0 and 1 with GSU > 1) and from
the Stream-K dynamic queue, not from StaggerU. See §2. **[V]**

---

## 1. Semantics: what StaggerU actually does

### 1.1 The idea

From the parameter documentation in `Common/ValidParameters.py:743-782`: **[V]**

> Stagger the start summation position of the tiles. Elements from the summation dimension are
> loaded at offsets rather than all starting at 0. StaggerU is the max 'clicks' of StaggerUStride
> bytes where each wg starts [...] The tile assignment C are same as with StaggerOffset=0; the
> difference is the **order** that the summation elements are added. GRO will wrap back to the row
> start when the edge is reached.
>
> This can be effective for TLU=0 style matrices where the K dimension is a large power-of-2. In
> this case the start of each row of the tile is separated by an exact power-of-2 which causes
> poor dram, cache, and tlb behavior. [...] Higher values will spread traffic to more channels but
> provide less L2 re-use. StaggerU and WorkGroupMapping interact and should be tuned together.
> StaggerU requires `BufferLoad==1` and is silently ignored if `BufferLoad==0`.

So: every workgroup still accumulates the **whole** K range, but it starts at a rotated offset and
wraps once around. The output tile assignment is unchanged; only the traversal order of K changes.

### 1.2 The three parameters

| Parameter | Valid values | Meaning | Where |
|---|---|---|---|
| `StaggerU` | `[0, 2, 4, 8, 16, 32, 64]` | number of distinct K start positions (clicks) | `Common/ValidParameters.py:763` |
| `StaggerUStride` | `[-1, 0, 16, 32, 64, 128, 256, 512, 1024, 2048]` bytes | byte distance of one click; raised internally to a multiple of `DepthU*BpeAB` | `Common/ValidParameters.py:774` |
| `StaggerUMapping` | `[0, 1, 2, 3, 4]` | which workgroup id drives the offset: `0`=wg0, `1`=wg1, `2`=wg2, `3`=wgSerial, `4`=debug (all tiles get max stagger) | `Common/ValidParameters.py:775-782` |

Derived at solution-assignment time (`SolutionStructs/Solution.py:5531-5548`): **[V]**

```python
if state["StaggerU"] == 0:
    state["StaggerUMapping"] = 0
    state["StaggerUStride"]  = 0
if state["StaggerUStride"] == -1 or state["StaggerUStride"] < state["DepthU"] * bpeAB:
    state["StaggerUStride"]     = DepthU * bpeAB
    state["_staggerStrideShift"] = 0
else:
    state["_staggerStrideShift"] = ceil(log2(StaggerUStride / (DepthU * bpeAB)))
```

`_staggerStrideShift` is the quantity the kernel actually consumes: the click expressed in **K-loop
iterations**, as a power-of-two shift. `StaggerUStride` itself never reaches the device.

Default fork values used by the tuning configs: `StaggerU: [32]`, `StaggerUStride: [256]`,
`StaggerUMapping: [0]` (`Common/GlobalParameters.py:644-646`, with the comment "recommend [0,32]"
for StaggerU and "256 for V10,V20" for the stride). **[V]**

### 1.3 Host side: the packed internal argument

The host resolves the triple per launch in
`ContractionSolution::calculateAutoStaggerU()` (`src/ContractionSolution.cpp:1610-1720`): **[V]**

1. Stream-K spatial-cluster launches get `{0,0,0}` outright (`:1613`).
2. If the solution is persistent with `skgrid != 0`, `workGroupMapping == 0` and
   `workGroupMappingXCC == -1`, the value is **predicted at runtime** by
   `origami::select_staggerU()` and memoised in `staggerUParamsCache` (`:1625-1679`).
3. Otherwise it comes straight from the solution record: `sizeMapping.staggerU`,
   `staggerUMapping`, `staggerStrideShift` (`:1681-1686`) — i.e. the value in the logic YAML.
   **This is the path essentially every shipped RDNA solution takes** (they have `WorkGroupMapping`
   8 or similar, not 0). **[V]**
4. Env overrides `TENSILE_FIXED_STAGGERU`, `TENSILE_FIXED_STAGGERU_MAPPING`,
   `TENSILE_FIXED_STAGGERU_STRIDE_SHIFT` (`include/Tensile/AMDGPU.hpp:425-444`) are applied.
5. Finally, if the problem requested **uniform summation order**, all three are clamped to 0
   (`:1705-1710`). The comment at `:1700-1704` notes the placement is load-bearing: after the env
   overrides so they cannot reintroduce a stagger, and below the cache write so the cache keeps the
   real prediction for concurrent callers that did not request the mode.

The triple is then packed into `internalArg0` by `calculateInternalArgs()`
(`src/ContractionSolution.cpp:2066-2083`), layout documented at
`include/Tensile/ContractionSolution.hpp:900-905`: **[V]**

```
stagger group:  StaggerU [7:0] | strideShift [12:8] | mapping [15:13]
internalArg0:   stagger group << 16     ->  StaggerU occupies internalArg0 bits [23:16]
```

`Debug::disableStaggerU()` (set by `TENSILE_DISABLE_STAGGERU`, `src/Debug.cpp:297-299`) zeroes the
field right there (`ContractionSolution.cpp:2076-2079`). For grouped GEMM,
`calculateGroupedAutoStaggerU()` (`:1722-1729`) picks the stagger from the first problem in the
group that requested uniform summation order, so a single uniform-order problem turns stagger off
for the whole group. **[V]**

### 1.4 Device side: SGPRs and the K-loop wrap

Kernel argument load: the packed word is read at kernarg offset 4 —
`commonArgs.addComment1("Load packed kernel args (StaggerU/GSU)")`,
`KernelWriterAssembly.py:4112` — and the top 16 bits are shifted back down into `sgpr("StaggerU")`
at `KernelWriterAssembly.py:4241-4242`. The SGPR itself is declared unconditionally at
`KernelWriter.py:11065`. **[V]**

`declareStaggerParms()` (`KernelWriterAssembly.py:8487-8567`) unpacks and resolves: **[V]**

- `staggerUStrideShift = (StaggerU & 0x1F00) >> 8`, `staggerUMapping = StaggerU & 0xE000`,
  `currentStaggerU = StaggerU & 0xFF` (`:8499-8503`).
- With `PrefetchGlobalRead >= 3`, stagger is forced to 0 when `OrigLoopCounter <= PGR-1` (`:8504-8507`).
- A loop (`:8508-8517`) halves `currentStaggerU` until `currentStaggerU << strideShift` fits inside
  `OrigLoopCounter` — **the effective stagger is clamped by the number of K iterations the problem
  actually has**, so it is problem-shape dependent.
- `StaggerUIter = (currentStaggerU - 1)` if `currentStaggerU >= 1` else 0 — a mask (`:8518-8521`).
- The mapping switch (`:8525-8555`) selects `staggerInput` = `WorkGroup0` / `WorkGroup1` /
  `WorkGroup2` / `wgSerial = wg0 + wg1*nwg0 + wg2*nwg0*nwg1` / `-1`.
- `StaggerUIter = (mask & staggerInput) << strideShift` (`:8557-8561`). So the per-workgroup start
  is `(wgid mod StaggerU) * 2^strideShift` unroll iterations.

`calculateStagger()` (`KernelWriterAssembly.py:8583-8711`) then: **[V]**

- asserts `BufferLoad` on the non-TDM path (`:8589`),
- adds `StaggerUIter * GlobalReadIncs<tc>` to the A/B SRD (`:8606-8640`), and for TDM to the
  descriptor (`_applyStaggerTDM`, `:8718+`), and to the sparse-metadata SRD (`:8642-8687`),
- computes `WrapU<tc> = GlobalReadIncs - loopCounter * GlobalReadIncs`, the amount to add back on
  the wrap iteration (`:8618-8636`),
- converts `StaggerUIter` to the loop-iteration index at which the wrap fires, offset by PGR
  (`:8689-8710`).

The wrap itself is a compare against `StaggerUIter` at each global-read-increment site
(`KernelWriterAssembly.py:15333-15390`, `28681-29110`): on the matching iteration the SRD gets
`WrapU` instead of `GlobalReadIncs`, which rolls the pointer back to the start of the row.
`removeStaggerAB()` (`:8840-8863`, with the arithmetic derivation in the comment block at
`:8814-8839`) undoes the offset before the tail loop.

Stream-K zeroes the stagger for partial tiles (`Components/StreamK.py:1348-1356`): a workgroup that
does not start or does not finish a tile gets `StaggerUIter = 0`, because a stagger larger than the
workgroup's own K slice would be meaningless. **[V]**

### 1.5 Where codegen refuses to emit stagger at all

`self.states.staggerUCode` is the single gate (`KernelWriter.py:8548-8569`). It is **False** for:
`tailloopInNll`; `BufferLoad == 0`; persistent + MX on gfx950; MX + PAP without TDM/DTL;
`UseSubtileImpl`; workgroup cluster (`ClusterDim != [1,1]`); PAP with `TDMInst == 3`;
`ReuseAcrossPersistent`; `PrefetchGL2 > 0`; `FusedA2A == "A2AGemm"`. **[V]**

Note what is *not* in that list: **the value of `kernel["StaggerU"]`**. The SGPR-pool sizing at
`KernelWriterAssembly.py:1625` reads `kernel["StaggerU"] > 0 or InternalSupportParams["SupportCustomStaggerU"]`,
and `SupportCustomStaggerU` is true for every shipped RDNA solution (§4), so the pool decision does
not change either. This is the mechanical reason §0's claim holds. **[V]**

The mirror-image list on the solution side is `_disableRuntimeStaggerU()` /
`_disableUnsupportedRuntimeStaggerU()` (`SolutionStructs/Solution.py:568-592`), which sets all
three parameters to 0 **and** `SupportCustomStaggerU: False` — that is the only thing that stops the
host from writing the field. Additional forced-off cases: more than one summation index
(`:4295-4297`), `KernelLanguage != Assembly` / no BufferLoad (`:3869-3872`), `FusedA2A == A2AGemm`
(`:3212`), `TailloopInNll` or persistent MX (`:4795-4800`), and a hard reject for
`TDMInst == 3 && StaggerU != 0` (`:4482-4483`). **[V]**

---

## 2. Numerics: what StaggerU does and does not change

### 2.1 It does change the floating-point summation order — per workgroup

Each workgroup accumulates the full K range, but starting at iteration
`s(wg) = (wgid mod StaggerU) * 2^strideShift` and wrapping once. In exact arithmetic the sum is
identical; in floating point, `((a_s + a_{s+1} + ...) + ... + a_{s-1})` is a different rounding
sequence from `a_0 + a_1 + ...`. So the computed value of an output element depends on `s(wg)`. **[V,
by construction from §1.4]**

`s(wg)` depends on:

- the workgroup id, via `StaggerUMapping` — so **two output tiles in the same launch can accumulate
  in different orders**;
- `OrigLoopCounter`, i.e. `ceil(K / DepthU)` after the clamp loop at `KernelWriterAssembly.py:8508-8517`
  — so **the same solution at a different K gives a different stagger**;
- which solution the heuristic picked, since StaggerU is a per-solution tuning value — so **the same
  GEMM can round differently after a library retune**.

### 2.2 It does **not** introduce run-to-run non-determinism

Everything feeding `s(wg)` is fixed once the kernel, the problem size and the launch geometry are
fixed. There is no atomic, no race, and no scheduling-order dependence in the stagger path. Repeat
the identical call and every workgroup takes the identical offset. **[V]**

The hipBLASLt API documentation says the same thing from the other side: the uniform-summation-order
attribute "guarantees that if every row of op(A) is the identical vector, every row of the output
matrix D is bitwise identical [...] **This is uniformity within a single run; it is not run-to-run
determinism**" (`library/include/hipblaslt/hipblaslt.h:442`). **[V]**

So the correct statement of the problem StaggerU causes is:

> StaggerU makes the result depend on *which workgroup* computed an element, and on the problem
> shape and the selected solution — it breaks **row/column uniformity** and **shape stability**,
> not run-to-run reproducibility.

For the stated motivation ("deterministic RL: zero logP difference") that distinction matters,
because it changes which failure you are chasing. If the observed logP drift is between two runs of
the *same* shapes on the *same* library, StaggerU is not the cause and removing it will not fix it.
If the drift is across batch shapes, sequence lengths, or a library version bump, StaggerU is a
plausible cause. **This should be settled by measurement before the removal work is justified on
numerics grounds** — see experiment E1 in §8. **[H]**

### 2.3 Contrast: the real run-to-run non-determinism sources

| Mechanism | Deterministic run-to-run? | Why |
|---|---|---|
| **StaggerU** | yes | offset is a pure function of wgid, K, and the solution **[V]** |
| **GSU with `GlobalAccumulation` 0 or 1 and GSU > 1** | **no** | partial sums are combined with atomics, so the combination order follows scheduling. `ContractionSolution.cpp:7321-7324` classifies exactly these as not row-uniform |
| GSU with `GlobalAccumulation` 2/3/4 (MultipleBuffer, MultipleBufferSingleKernel, PartialsBuffer) | yes | partials go to a workspace and a fixed-order reduction kernel combines them (`ContractionSolution.cpp:7321-7324`) **[V]** |
| **Stream-K, dynamic queue** | **no** in general | work stealing assigns K slices by run-time arrival; `isRowUniform()` is checked and the launch is refused under uniform order when it is not (`ContractionSolution.cpp:7297-7306`) **[V]** |
| Stream-K, fixed grid, tree/parallel reduction | yes, but not row-uniform unless every tile splits alike (`:7295-7296`) **[V]** |

This is why the uniform-summation-order mode has to refuse launches rather than just zero the
stagger (`ContractionSolution.cpp:7325-7342`): StaggerU is the *easy* part of the guarantee.

### 2.4 The existing test that already measures this

`projects/hipblaslt/clients/tests/src/row_uniformity_gtest.cpp` (5478 lines) is a numeric test for
the uniform-summation-order mode. It builds inputs whose rows (or columns) are identical, runs with
the mode off and on, and asserts bitwise row uniformity in the second case. It explicitly reasons
about the StaggerU clamp: `out.clampCanReach = solution->internalArgsSupport.staggerU`,
`out.staggerU = solution->sizeMapping.staggerU` (`:398-399`), and the comment at `:1345-1352` makes
the same point as §0 — "`SupportCustomStaggerU: False` does not mean the kernel found [...] a
generated kernel reads StaggerU from that field and nowhere [else]". **[V]** Any experiment we
design should reuse this harness rather than invent one.

---

## 3. How to disable StaggerU

Five levers exist, at different scopes:

| # | Lever | Scope | Rebuild needed | Where |
|---|---|---|---|---|
| 1 | `StaggerU: 0` in the shipped logic YAML | per solution, permanent | **none** (logic data only) | `Logic/asm_full/<arch>/**` |
| 2 | `hipblasLtSetUniformSummationOrder()` / `HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT` | per handle / per matmul, runtime | none | `hipblaslt.h:442, 846, 866` |
| 3 | `TENSILE_DISABLE_STAGGERU=1` | process-wide, runtime | none | `src/Debug.cpp:297-299` |
| 4 | `TENSILE_FIXED_STAGGERU=0` (+ `_MAPPING`, `_STRIDE_SHIFT`) | process-wide, runtime | none | `include/Tensile/AMDGPU.hpp:425-444` |
| 5 | `StaggerU: [0]` in the tuning fork parameters | future tuning runs | kernels are regenerated anyway | `Common/GlobalParameters.py:644` |

Levers 3 and 4 differ in one way that matters for experiments: `TENSILE_FIXED_STAGGERU` is applied
**before** the uniform-summation-order clamp and can be overridden by it, while
`TENSILE_DISABLE_STAGGERU` is applied at pack time in `calculateInternalArgs` and also prints
"solution doesn't support configurable staggerU" when `internalArgsSupport.staggerU` is false
(`ContractionSolution.cpp:2076-2083`) — which makes it the better probe for *finding* solutions the
clamp cannot reach. **[V]**

### 3.1 What happens to the kernels: nothing

`SolutionStructs/Naming.py:78-91`: **[V]**

```python
# Parameters that are "internal args" — runtime dispatch parameters that don't
# affect the generated kernel assembly. Two kernels differing only in these
# fields compile to identical code objects.
_INTERNAL_ARGS = (
    "WorkGroupMapping",
    # "WorkGroupMappingXCC", # WGMXCC affects asm code gen
    "WorkGroupMappingXCCGroup",
    "StaggerU",
    "StaggerUStride",
    "StaggerUMapping",
    ...
)
```

and the independent statement in the host, `ContractionSolution.cpp:7344-7352`:

> A generated kernel takes StaggerU exclusively from the packed internal argument: the solution's
> StaggerU survives code generation only as an SGPR-pool sizing input, so two solutions differing
> only in StaggerU — or only in SupportCustomStaggerU — emit byte-identical assembly, and every
> generated wrap site unpacks the runtime value.

**Empirical confirmation on the shipped corpus** (`tools/staggeru_kernel_identity.py`): the logic
YAMLs carry both a `KernelNameMin` (code-object identity, no stagger token) and a `SolutionNameMin`
(tuning identity, carries `_SU32_SUM1_SUS256`). Grouping shipped solutions by `KernelNameMin`: **[M]**

| arch | distinct kernels | kernels shipped with >1 distinct (SU, SUS, SUM) |
|---|---|---|
| gfx1200 | 80 404 | 68 — all `(32,256,0)` vs `(32,256,1)` |
| gfx1201 | 13 427 | 23 — including `(0,32,0)` vs `(32,256,0)` and `(0,64,0)` vs `(32,256,0)` |

i.e. hipBLASLt already ships, on gfx1201, the *same compiled kernel* registered once with
`StaggerU: 32` and once with `StaggerU: 0`. That is a direct counterexample to "StaggerU changes
the assembly", on shipped data, with no build required.

**Direct confirmation by generation** (Appendix A, run in this session): the same gfx1201 solution
generated with `StaggerU: 32` and with `StaggerU: 0` produced **byte-identical** assembly — same
12 980 lines, same md5, same generated kernel-name hash, zero `diff` output, with the
baseline-against-itself check passing. The `StaggerU: 0` kernel still contains all 53 stagger sites.
**[M]**

Therefore: **code size, VGPR/SGPR usage and instruction scheduling are unchanged by a logic-side
`StaggerU: 0` conversion, and nothing needs regenerating.** The only cost is that solutions whose
`SolutionNameMin` changes get a new tuning identity, which is why PR #17802's diff is large even
though no kernel changed (§7). **[V]**

The one exception: a **handwritten custom kernel** (`customKernel.name` non-empty and
`customKernel.generated == false`) is frozen assembly and can bake a literal stagger in that no
host clamp can undo; `ContractionSolution.cpp:7362-7366` refuses those under uniform order. **[V]**

**Checked, and the exception is empty on RDNA.** Of 181 811 shipped RDNA solutions, 663 carry a
non-empty `CustomKernelName` — all of them on gfx1150 and gfx1151, all named `RuntimeGroup_*`, and
**every one already has `StaggerU: 0`**. gfx1200 and gfx1201 ship none at all. So no RDNA solution
has a stagger the host cannot clamp, and the conversion has full coverage on every RDNA arch. **[M]**
(From `solutions.csv`; reproduce by grouping that file on `arch`, `CustomKernelName`, `StaggerU`.)

### 3.2 What a kernel that never staggers would look like

Separately from the logic-only path, upstream PR #16958 ("emit no stagger code when stagger is
always 0") would make the *codegen* drop the wrap compares when stagger cannot occur. That is a
different change with a real asm diff — fewer SGPRs (`StaggerUIter`, `WrapUA`, `WrapUB`,
`StaggerU`; `KernelWriter.py:3775-3778`, `11065`) and fewer compares per global-read increment, and
`Components/SIA.py:324` would drop `numGRIncInst` from 18 to 12, which changes the scheduler's
instruction budget. **[H]** Worth tracking, but it is *not* required for case study 1 and should
not be entangled with it.

---

## 4. Statistics over the shipped logic corpus

Produced by `polymorphic-tensile/tools/staggeru_stats.py` (full output in `~/pt-data/staggeru/`:
`per_arch.json`, `summary.md`, `solutions.csv`). The script streams the logic YAMLs rather than
parsing them (the corpus is several GB) and handles the three layouts that are in the tree: the
8-element sequence, the top-level-mapping variant, and the logic-corpus format with a shared
`DefaultSolution:` block that per-solution entries inherit from. Counts were cross-checked against
`grep` on gfx1201 and match exactly. **[M]**

### 4.1 Per architecture

"Size entries" is the number of rows in the shipped problem-size → solution tables (`ExactLogic`
and the GridBased/Origami equivalents), i.e. the shapes somebody tuned for. The same quantity is
computed independently by `staggeru_effective.py` (§4.5) from a separately written parser, and the
two reconcile exactly on every arch — a useful cross-check, since a mis-parse here would silently
distort the blast radius (two such mis-parses were in fact caught this way; see Appendix B).
"Reconcile" rather than "are equal" for one definitional reason: this column needs only a
solution's StaggerU, while §4.5 also needs its DepthU and stride shift, so a few entries are
countable here and not there — 4 on gfx1150, 0 on every other arch.
`polymorphic-tensile/tools/staggeru_selfcheck.py` asserts the relation
(`entries → SU!=0 == inert + active + unknown-on-a-staggered-solution`) along with the rest of the
cross-tool invariants. "entries → SU!=0" is how many rows land on a solution with a nonzero StaggerU: the **blast radius of the
conversion**, weighted by what the library is actually asked to do. "SCSU false" counts solutions
with `SupportCustomStaggerU: false` — the ones the host-side clamp and the env overrides cannot
reach (§3).

| arch | files | solutions | SU!=0 | SU!=0 % | size entries | entries→SU!=0 | entries % | SCSU false |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| gfx1103 | 46 | 1 223 | 1 223 | 100.0% | 35 104 | 35 104 | 100.0% | 0 |
| gfx1150 | 60 | 1 615 | 1 268 | 78.5% | 97 180 | 90 692 | 93.3% | 324 |
| gfx1151 | 71 | 3 460 | 2 828 | 81.7% | 98 265 | 88 068 | 89.6% | 339 |
| gfx1152 | 46 | 1 223 | 1 223 | 100.0% | 35 104 | 35 104 | 100.0% | 0 |
| gfx1153 | 47 | 1 271 | 1 271 | 100.0% | 35 164 | 35 164 | 100.0% | 0 |
| gfx1170 | 154 | 30 122 | 29 928 | 99.4% | 440 910 | 440 904 | 100.0% | 0 |
| gfx1171 | 154 | 38 153 | 38 147 | 100.0% | 552 170 | 552 164 | 100.0% | 0 |
| **gfx1200** | 165 | 85 950 | 85 866 | **99.9%** | 879 871 | 879 504 | **100.0%** | 0 |
| **gfx1201** | 162 | 13 928 | 13 486 | **96.8%** | 250 457 | 250 071 | **99.8%** | 0 |
| gfx1250 | 360 | 46 596 | 132 | 0.3% | 13 336 | 237 | 1.8% | 36 706 |
| gfx1250-strict | 283 | 2 931 | 2 602 | 88.8% | 1 546 | 140 | 9.1% | 17 |
| navi31 (gfx1100) | 46 | 2 077 | 2 057 | 99.0% | 70 472 | 70 472 | 100.0% | 0 |
| navi32 | 60 | 1 566 | 1 489 | 95.1% | 33 892 | 33 676 | 99.4% | 0 |
| navi33 | 46 | 1 223 | 1 223 | 100.0% | 35 104 | 35 104 | 100.0% | 0 |
| *gfx950* | 763 | 85 489 | 9 770 | 11.4% | 22 945 | 7 606 | 33.1% | 14 486 |
| *aquavanjaram (gfx942)* | 859 | 378 676 | 190 477 | 50.3% | 38 544 371 | 31 339 194 | 81.3% | 39 314 |
| *aldebaran (gfx90a)* | 108 | 24 625 | 18 557 | 75.4% | 2 903 625 | 2 301 194 | 79.3% | 4 |
| *arcturus (gfx908)* | 55 | 58 | 37 | 63.8% | 59 | 38 | 64.4% | 0 |

Three things to take from this: **[M]**

1. **The RDNA libraries are essentially fully staggered.** gfx1200 is 99.9% of solutions and
   100.0% of size entries; gfx1201 is 96.8% / 99.8%; gfx1170 and gfx1171 are both 100.0% of
   entries. This is a much deeper conversion than #17802's (gfx950 was already only 11.4%
   staggered before it started) — there is no "small staggered subset" to carve out. Any claim that "most of the library is unaffected" is false for
   RDNA at the solution level; the only way to shrink the work is the *effective*-stagger argument
   in §6.2 Class 0, which is K-dependent and not visible in this table.
2. **gfx1250 is the target state**: 0.3% of solutions and 1.8% of size entries staggered, and
   36 706 solutions carry `SupportCustomStaggerU: false`, i.e. the runtime does not even write the
   field. Origami also returns `{0,0,0}` for gfx1250 unconditionally (`origami.cpp:657-658`). Whatever was done for
   gfx1250 is the closest existing precedent to the end state we want for gfx1200/gfx1201, and is
   worth a separate read.
3. **Every shipped gfx1200/gfx1201 solution has `SupportCustomStaggerU: true`** (0 false). So on
   those two archs the host clamp, `TENSILE_DISABLE_STAGGERU` and the uniform-order mode reach
   *every* solution — which is what makes experiment E2 in §8 a complete, free preview.

### 4.2 Value distributions

gfx1200 and gfx1201 are nearly monolithic; gfx950 is the contrast case.

| | gfx1200 | gfx1201 | gfx950 |
|---|---|---|---|
| `StaggerU` | 32: 85 855; 0: 84; 4: 11 | 32: 13 475; 0: 442 (350 by key absence); 4: 11 | 0: 75 719; 8: 5 111; 16: 3 360; 32: 1 287; 4: 12 |
| `StaggerUStride` | 256: 85 496; 512: 440; others ≤5 | 256: 13 394; 512: 164; 384: 18; others ≤7 | 128: 30 927; 0: 20 751; 256: 15 341; 64: 11 112; 512: 5 510; 1024: 1 612; 2048: 177 |
| `StaggerUMapping` | 0: 74 986; 1: 10 964 | 0: 8 304; 1: 5 378 | 1: 60 057; 0: 25 390 |
| `_staggerStrideShift` | 2: 38 934; 3: 30 424; 4: 7 370; 1: 6 628; 0: 2 524 | 2: 6 950; 3: 2 898; 1: 2 087; 0: 1 065; 4: 858 | 0: 81 304; 1: 2 464; 2: 1 267; 3: 301 |

**The RDNA libraries were never really tuned on StaggerU.** gfx1200 ships *one* value, `StaggerU: 32`
with `StaggerUStride: 256`, for 99.9% of solutions — which is exactly the TensileLite fork default
(`Common/GlobalParameters.py:644-645`). gfx950, by contrast, shows a real distribution across
4/8/16/32 and seven distinct strides: somebody searched that space. **[M]**

This is a materially different situation from #17802, and it cuts both ways:

- **Optimistic reading [H]:** the incumbent is a default, not a tuned optimum, so there is no reason
  to expect removing it to cost much. The RDNA3 measurements in §5.4 point the same way.
- **Pessimistic reading [H]:** nobody has ever measured the alternative on these parts either, so
  there is no prior evidence that 32/256 is *not* load-bearing on some shape class.

Only measurement settles it — experiment E3 in §8 is the cheapest version of that question.

Note also the stride: gfx1200/gfx1201 ship 256 B (the HBM channel-width constant, per
`ValidParameters.py:765-766`), while gfx950 — which actually has HBM — mostly ships 128 B and 64 B.
The RDNA parts are using an inherited HBM constant on a GDDR6 memory system, and the gfx1151
campaign measured 64 B as better there (§5.4). **[M]**

### 4.3 Correlation with other tuning parameters (gfx1200 / gfx1201)

Because gfx1200/gfx1201 are ~100% staggered, the cross-tabs are near-degenerate: StaggerU does not
correlate with anything, because it is constant. Reported for completeness, as `SU!=0 / total`: **[M]**

| bucket | gfx1200 | gfx1201 |
|---|---|---|
| transpose TN | 32 889 / 32 961 (100%) | 3 443 / 3 868 (89%) |
| transpose NT | 25 410 / 25 415 (100%) | 1 738 / 1 741 (100%) |
| transpose NN | 18 326 / 18 328 (100%) | 1 877 / 1 885 (100%) |
| transpose TT | 9 241 / 9 246 (100%) | 6 428 / 6 434 (100%) |
| `WorkGroupMapping` 8 | 85 568 / 85 643 (100%) | 13 070 / 13 146 (99%) |
| `WorkGroupMapping` 1 | 298 / 307 (97%) | 416 / 512 (81%) |
| `DepthU` 8 | 105 / 146 (72%) | 112 / 154 (73%) |
| `DepthU` 32 / 64 | 40 625 / 40 635; 28 287 / 28 287 | 6 590 / 6 621; 3 090 / 3 316 |
| `GlobalSplitU` 1 | 58 316 / 58 400 (100%) | 6 361 / 6 450 (99%) |
| `PrefetchGlobalRead` 0 | 111 / 114 (97%) | 1 / 5 (20%) |
| `DirectToVgpr` A0B0 | 43 939 / 44 023 (100%) | 5 755 / 5 867 (98%) |

The only visible signals are the mechanical ones already explained by §1.5 and §3: small `DepthU`
(8) and `PrefetchGlobalRead` 0 have a lower staggered fraction, which is the `BufferLoad`/PGR gating,
not a tuning decision. The useful stratification for §6 therefore comes from the **mapping split**
(gfx1200: 87% mapping-0 / 13% mapping-1; gfx1201: 61% / 39%) and from the **stride-shift
distribution**, not from tile shape or data type.

### 4.4 By logic sub-library

| arch | Equality | GridBased | Origami | Range |
|---|---|---|---|---|
| gfx1200 | 138 SU32 / 9 SU0 | 85 717 SU32, 11 SU4 / 5 SU0 | — | 0 / 70 SU0 |
| gfx1201 | 175 SU32 / 16 SU0 | 11 620 SU32, 11 SU4 / 6 SU0 | 1 680 SU32 / 350 (key absent) | 0 / 70 SU0 |
| gfx950 | 11 178 SU0, 4 148 SU8, 2 791 SU16, 40 SU32 | 427 SU0, 149 SU32 | 21 324 SU0, 366 SU32, 320 SU8, 189 SU16 (×3 nta/ntb variants) | 96 SU0 |

#17802 scoped itself to `Equality`. On RDNA that would touch ~150 solutions out of ~14 000 — the mass
is in `GridBased` (and, on gfx1201, `Origami`). Staging the RDNA work the same way is still useful as
a low-risk first slice, but it will not be representative of the whole conversion. **[M]**

### 4.5 Effective StaggerU after the device-side clamp (the Class-0 question)

The value in the logic YAML is not the stagger the kernel applies. `declareStaggerParms`
(`KernelWriterAssembly.py:8504-8521`) halves it until it fits the problem's K:

```
currentStaggerU = StaggerU
while OrigLoopCounter < (currentStaggerU << _staggerStrideShift):
    currentStaggerU >>= 1
StaggerUIter = (currentStaggerU - 1) if currentStaggerU >= 1 else 0
```

`StaggerUIter` is the mask AND-ed with the workgroup id, so when `currentStaggerU` lands on 0 or 1
**every workgroup starts at offset 0 and the stagger does nothing at all**. With
`OrigLoopCounter = floor(floor(K / DepthU) / GSU)` (`_calculateOrdinaryLoopNumIter:9852-9861`,
`calculateLoopNumIterGsu:9799-9817`), the condition reduces to a one-liner:

> a shipped size entry is **stagger-inert** iff `floor(floor(K/DepthU)/GSU) < 2 << _staggerStrideShift`

`polymorphic-tensile/tools/staggeru_effective.py` evaluates this for every size entry in the shipped
tables. Its approximations are all chosen so the inert count is a **lower bound** (auto/unknown GSU
is scored as GSU=1, the least-inert case; the `+1` the first `K%GSU` workgroups get is ignored;
entries whose solution lacks DepthU or the stride shift are counted "unknown", never inert). The
clamp arithmetic was hand-checked against a worked example (K=4096, DepthU=64, shift=2, GSU=1 →
loop counter 64 → 32 clamps to 16) and the inert boundary sits exactly at
`loopCounter = 2 << shift`. **[M]**

**What the percentage is, and what it is not.** The inert test is exact for a given *(K, solution)*
pair — that pair either staggers or it does not, decidable with no measurement. The percentages
below are over the **rows of the shipped size tables**, so they say "this fraction of the shapes the
library was tuned for is unaffected". They are *not* a claim about an arbitrary user workload: the
`Equality` tables are exact matches, but `GridBased` rows are grid points that a runtime problem is
mapped onto, so a user's K need not be one of the tabulated values. For a specific workload, run the
same one-liner on that workload's shapes rather than quoting this table. **[V]**

| arch | size entries on a SU!=0 solution | **inert (Class 0)** | inert % | active | unknown |
|---|--:|--:|--:|--:|--:|
| gfx1103 | 35 104 | 9 894 | 28.2% | 25 210 | 0 |
| gfx1150 | 90 688 | 34 901 | 38.5% | 55 787 | 4 |
| gfx1151 | 88 068 | 32 314 | 36.7% | 55 754 | 0 |
| gfx1152 | 35 104 | 9 894 | 28.2% | 25 210 | 0 |
| gfx1153 | 35 164 | 9 894 | 28.1% | 25 270 | 0 |
| gfx1170 | 440 904 | 101 586 | 23.0% | 339 318 | 0 |
| gfx1171 | 552 164 | 131 298 | 23.8% | 420 866 | 0 |
| **gfx1200** | 879 504 | **223 663** | **25.4%** | 655 841 | 0 |
| **gfx1201** | 250 071 | **65 473** | **26.2%** | 184 598 | 0 |
| navi31 | 70 472 | 27 722 | 39.3% | 42 750 | 0 |
| navi32 | 33 676 | 9 578 | 28.4% | 24 098 | 0 |
| navi33 | 35 104 | 9 894 | 28.2% | 25 210 | 0 |
| *gfx950* | 7 606 | 310 | **4.1%** | 7 296 | 0 |

**Finding 1 — about a quarter of the RDNA library is provably unaffected.** 26.2% of gfx1201 and
25.4% of gfx1200 shipped size entries already run with no stagger. For those, setting `StaggerU: 0`
cannot change a single bit of the result or a single memory access: it is a proven no-op, not a
prediction. They need no benchmark and no retune. **[M]**

**Finding 2 — even where it is active, `StaggerU: 32` is mostly fiction.** Of the gfx1201 entries on
a staggered solution, the effective value is:

| effective StaggerU | 32 | 16 | 8 | 4 | 2 | 1 | 0 |
|---|--:|--:|--:|--:|--:|--:|--:|
| gfx1201 entries | 49 232 | 34 586 | 34 436 | 33 160 | 33 184 | 20 500 | 44 973 |
| gfx1200 entries | 134 143 | 96 043 | 113 006 | 150 435 | 162 214 | 102 080 | 121 583 |

So the library declares one value, 32, and the hardware actually applies 32 to only **19.7%** of
gfx1201 staggered entries (49 232 / 250 071) and **15.3%** of gfx1200's. The declared parameter is
near-uniform (§4.2) but the *realised* parameter is spread across the whole range — which makes the
effective value, not the declared one, the right variable to stratify a benchmark set on (§6.4). **[M]**

**Finding 3 — the inert fraction is a direct consequence of the inherited 256 B stride.** The
inert threshold is `2 << _staggerStrideShift` unroll iterations, so the stride shift alone decides
how short a K can still be staggered. Comparing the shift *on the entries that actually stagger*
(the solution-level distribution in §4.2 is not the right evidence here, because on gfx950 it is
dominated by the 75 677 solutions that already have StaggerU=0 and therefore a trivial shift of 0):

| active size entries by `_staggerStrideShift` | 0 | 1 | 2 | 3 | 4 |
|---|--:|--:|--:|--:|--:|
| gfx1201 | 12 732 | 31 426 | 70 143 | 69 021 | 1 276 |
| gfx950 | 4 762 | 1 478 | 998 | 58 | — |

gfx950, which was actually tuned, concentrates on shift 0–1 (6 240 of 7 296 active entries, 86%) —
near the finest granularity, so its threshold is 2–4 iterations and it is inert for only 4.1% of
entries. gfx1200/gfx1201 inherited `StaggerUStride: 256`, which on their tile shapes lands on shift
2–3 for 75% of active entries; shift 3 means the stagger switches off entirely below `2<<3 = 16`
unroll iterations. **A quarter of the RDNA shapes cannot use the stagger because the stride is too
coarse for them.** This is independent corroboration, from the shipped data rather than from
measurement, of the RDNA3 campaign's "StaggerUStride=64 slightly better than 256 on GDDR6" (§5.4) —
and it suggests the cheaper experiment is to *fix the stride* before concluding anything about
removing the stagger. **[M]**

The K histograms show where the line falls: gfx1201's inert entries are concentrated at K ≤ 256
(30 673 entries with K in [64,128), 20 128 with K in [256,512)), while active entries start at
K ≈ 512. Small-K and skinny shapes get no stagger today. **[M]**
### 4.6 What origami says about the shipped StaggerU (Classes 1–3)

§4.5 removed the entries where the stagger is already inert. For the rest, the question is whether
the stagger the library ships is the one the project's own analytical model would have chosen.
`polymorphic-tensile/tools/staggeru_classify.py` ports `origami::select_staggerU`
(`shared/origami/src/origami/origami.cpp:618-830`) and runs it offline over every **active** entry.

**Read this as the model's opinion, not as runtime behaviour.** At run time origami is consulted
only for persistent solutions with `skgrid != 0`, `WGM == 0` and `WGMXCC == -1`
(`ContractionSolution.cpp:1625-1626`); essentially no shipped RDNA solution qualifies, so today they
all take StaggerU straight from the YAML. A "Class 1" verdict therefore means *the analytical model
in this repo would not have asked for a stagger here*, which is evidence about the removal — not a
claim about what the kernel does now. **[V]**

Hardware inputs for the run below: **64 CU, 1 XCD, 8 MiB L2** — the local gfx1201 workstation's
part, read from `rocminfo` (`Compute Unit: 64`, `L2: 8192 KB`), with `NUM_XCD = 1` from
`origami hardware.cpp:236`. §4.6.1 sweeps both of the hand-supplied ones and shows the headline
does not depend on them. The port was hand-checked against a worked example (M=N=K=4096,
MT128x128x64, 1-byte types, WGM 8 → `(mapping 1, StaggerU 32, shift 1)`, matching a manual trace of
the C++ line by line). **[M]**

| | gfx1201 | gfx1200 |
|---|--:|--:|
| active entries evaluated | 184 598 | 655 841 |
| **Class 1 — origami would *not* stagger** | **56 548 (30.6%)** | **168 806 (25.7%)** |
| **Class 2 — origami *would* stagger** | **128 050 (69.4%)** | **487 035 (74.3%)** |
| Class 3 — of Class 2, mapping disagrees with shipped | 88 664 (69.2%) | 400 556 (82.2%) |

**Finding 4 — the "L2 capacity" class is empty, and that refutes a hypothesis from §5.3.** I
predicted there that, with `NUM_XCD = 1` collapsing origami's XCD geometry, "the prediction for
RDNA4 is dominated by step 4 — the L2/MALL capacity check". It is not. Across all 184 598 gfx1201 and
655 841 gfx1200 entries the capacity check **never once** fired. The Class 1 verdicts break down as: **[M]**

| origami's reason for returning no stagger | gfx1201 | gfx1200 |
|---|--:|--:|
| `numMT_K > 64` (K too long: more than 64 unroll iterations) | 56 224 | 168 803 |
| final recommendation ≤ 2 | 324 | 3 |
| L2 working set > 0.95 × capacity | **0** | **0** |
| batch ≠ 1, split-K, few K-slices | 0 | 0 |

So on RDNA4 the model's whole decision rests on **how long K is**, not on cache capacity: 8 MiB of
L2 is simply never the binding constraint at these tile sizes. §5.3's reasoning was wrong and is
corrected here. Note the direction this cuts: origami declines to stagger precisely the *long-K*
shapes, which are the ones §5.1's channel-camping story says should benefit most. Either the model
is conservative about long K or the camping story is overstated on RDNA — E3 is what distinguishes
them. **[H]**

**Finding 5 — where origami does want a stagger, it almost never wants the shipped one.** Of the
128 050 gfx1201 Class 2 entries: **[M]**

| agreement between shipped (SU, mapping, shift) and origami's | entries | share |
|---|--:|--:|
| all three agree | **1 566** | **1.2%** |
| StaggerU and mapping agree, stride shift differs | 6 408 | 5.0% |
| differs in StaggerU and/or mapping | 120 076 | 93.8% |

gfx1200 is the same picture, harder: all three agree on **2 608 of 487 035 entries (0.5%)**, and
origami wants a *smaller* StaggerU than the shipped 32 on 89.0% of them.

and the recommended StaggerU itself: `32→8` 47 130, `32→4` 34 124, `32→16` 26 265, `32→32` 19 305,
`32→2` 1 223. The shipped value is the fork default; the model wants something smaller on 85% of
the entries where it wants a stagger at all.

**Finding 6 — the stride disagreement is an arithmetic identity, not a measurement.** origami's
recommended stride shift is **exactly one less than the shipped one on 91.2% of gfx1201 Class 2 entries**
(`shipped 2→origami 1`: 49 633; `3→2`: 37 678; `1→0`: 29 417; `4→3`: 110) and equal on the other
8.8%; on gfx1200 it is one less on 98.2%. It is never larger on either part. That is not a coincidence — it falls out of two constants: **[V]**

- shipped: `_staggerStrideShift = ceil(log2(256 / (DepthU·bpe)))` (`Solution.py:5538-5548`), with
  `StaggerUStride: 256`, the HBM channel-width constant;
- origami: the smallest shift with `(DepthU·min_bpe) << shift ≥ 128`, where `128` is
  `L2_CACHE_LINE_BYTES` (`origami.cpp:695`).

256 versus 128 is one power of two, so the shift differs by exactly 1 whenever `DepthU·bpe ≤ 128`
and by 0 once `DepthU·bpe ≥ 256` — which reproduces the 91.2% / 8.8% split exactly. **The entire
systematic disagreement between the shipped RDNA stagger and the analytical model is one constant:
an HBM channel width used where an L2 line width belongs.** Together with §4.5 Finding 3 (the same
coarse stride is what makes a quarter of RDNA shapes stagger-inert) and the RDNA3 campaign's
measured preference for 64 B (§5.4), that is three independent routes to the same conclusion. **[M]**

#### 4.6.1 How much do the two hand-supplied hardware inputs matter?

§4.6 needs a CU count and an L2 capacity that the repo does not contain — I read them from
`rocminfo` on the local part (64 CU, 8 MiB). Since the headline exclusion rests on them, here is the
same run swept over a 3×3 grid of plausible values. **[M]**

| CU | L2 4 MiB | L2 8 MiB | L2 16 MiB |
|---|---|---|---|
| 32 | Class 1 = 56 564 (30.64%) | **identical** | **identical** |
| 64 | Class 1 = 56 548 (30.63%) | **identical** | **identical** |
| 96 | Class 1 = 56 548 (30.63%) | **identical** | **identical** |

- **L2 capacity has literally no effect** — all three columns are byte-identical at every CU count,
  on every metric. That is Finding 4 from the other direction: the capacity check never binds, so
  the one input I was least able to justify turns out not to be an input at all.
- **CU count barely matters for the exclusion**: Class 1 moves by 16 entries (0.03%) across a 3×
  range of CU counts, and the Class 0 + Class 1 total stays at **48.80% / 48.79% / 48.79%** of
  shipped gfx1201 entries. The headline is robust.
- **The one sensitive quantity is Class 3**, the mapping disagreement: 71.8% / 69.2% / 69.0% of
  Class 2 across the three CU counts. That is expected — CU count feeds `numWGsPerL2Tile`, which
  shapes the L2 tile, which is what the mapping contention model compares. It moves the benchmark
  set from 548 to 550 shapes, i.e. it changes how the set is *sliced*, not its size and not the
  exclusion claim.

**Other model inputs, and why they are not guesses.** `skGrid = 0` (the non-Stream-K path) is not an
assumption but a property of this corpus: every shipped gfx1200/gfx1201 solution carries
`StreamK: 0` or omits the key (§4.3), so the split-K and Stream-K branches of the model are
unreachable here. `NUM_XCD = 1` is read from `origami hardware.cpp:236`. Tile shape, DepthU, WGM,
cache hints and data types all come from the solution record itself. **[V]**

#### 4.6.2 All RDNA architectures

The spec asks for the statistics on gfx1200/gfx1201 at minimum, "ideally all RDNA archs". §4.1–4.5
covered all of them; this is §4.6 extended the same way. §4.6.1 is what makes it defensible: the L2
input does not matter at all and the CU count moves Class 1 by 0.03%, so running every part at a
single nominal **64 CU / 8 MiB / 1 XCD** is sound even though those are the local part's numbers
rather than each part's own. Only the Class 3 column would shift materially with a different CU
count. **[M]**

| arch | entries on SU≠0 soln | Class 0 inert | | Class 1 no-stagger | | Class 2 | Class 3 share of C2 | **excluded (C0+C1)** | not evaluable |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| gfx1103 | 35 104 | 9 894 | 28.2% | 653 | 2.6% | 24 557 | 5% | 30.0% | 0 |
| gfx1150 | 90 688 | 34 901 | 38.5% | 5 584 | 10.0% | 50 203 | 31% | 44.6% | 0 |
| gfx1151 | 88 068 | 32 314 | 36.7% | 2 504 | 5.2% | 45 424 | 15% | 39.5% | 7 826 |
| gfx1152 | 35 104 | 9 894 | 28.2% | 653 | 2.6% | 24 557 | 5% | 30.0% | 0 |
| gfx1153 | 35 164 | 9 894 | 28.1% | 708 | 2.8% | 24 562 | 5% | 30.2% | 0 |
| gfx1170 | 440 904 | 101 586 | 23.0% | 81 213 | 23.9% | 258 105 | 18% | 41.5% | 0 |
| gfx1171 | 552 164 | 131 298 | 23.8% | 97 550 | 23.2% | 323 316 | 18% | 41.4% | 0 |
| **gfx1200** | 879 504 | 223 663 | 25.4% | 168 806 | 25.7% | 487 035 | 82% | **44.6%** | 0 |
| **gfx1201** | 250 071 | 65 473 | 26.2% | 56 548 | 30.6% | 128 050 | 69% | **48.8%** | 0 |
| navi31 (gfx1100) | 70 472 | 27 722 | 39.3% | 2 103 | 4.9% | 40 647 | 11% | 42.3% | 0 |
| navi32 | 33 676 | 9 578 | 28.4% | 658 | 2.7% | 23 440 | 5% | 30.4% | 0 |
| navi33 | 35 104 | 9 894 | 28.2% | 653 | 2.6% | 24 557 | 5% | 30.0% | 0 |

**Finding 7 — the analytical exclusion holds on every RDNA part, between 30% and 49%.** No arch
falls below 30%, so "a large minority of the library needs no measurement" is a property of the
RDNA corpus, not an artifact of the two parts I happened to start with. **[M]**

**Finding 8 — Class 1 splits the generations sharply, and Class 0 does not.** Class 0 (the hardware
clamp) is 23–39% everywhere, flat across generations. Class 1 (the model declining to stagger) is
**23–31% on gfx1170/1171/1200/1201** but only **2.6–5.2% on gfx1103/1152/1153/navi31/navi32/navi33**
(gfx1150 at 10.0% in between). Since Class 1 is driven almost entirely by `numMT_K > 64` on every
arch (verified in each arch's `refusal_reason`), the split says the newer parts' tuned size tables
reach much further into long-K territory than the older ones' do. The practical consequence is that
the analytical saving is largest exactly where the libraries are largest. **[M]**

**Caveat on gfx1151.** 7 826 of its 55 754 active entries (14.0%) carry `WorkGroupMapping: 0`, which
origami rejects as unsupported input (`origami.cpp:746-748`) — it prints an error rather than
returning a verdict. Counting those as "no stagger wanted" would inflate Class 1 on a technicality,
so they are reported separately as *not evaluable* and the gfx1151 percentages are over the
evaluated subset. Every other RDNA arch evaluates completely. The tool now prints a warning
whenever this bucket exceeds 0.5% of the entries, so a percentage over a subset cannot be quoted as
if it covered the arch. **[V]**

#### What this means for the plan

The Class 1 + Class 0 entries — **48.8% of gfx1201 and 44.6% of gfx1200 shipped entries on a
staggered solution** (gfx1201: 26.2% inert, plus 30.6% of the remainder) — are ones where either the hardware already applies no
stagger or the analytical model says none is wanted. That is nearly half the library, and it is
reached without a single measurement. The benchmark budget should go almost entirely to Class 2,
and within Class 2 to the entries where origami and the shipped library disagree most.

It also reframes the case study. "Remove StaggerU from RDNA" and "the RDNA stagger is mistuned" are
different propositions, and the analytical evidence supports the second much more strongly than it
bears on the first. §9 item 3 carries that to the stakeholder.
---

## 5. Why StaggerU helps, and what matters on RDNA4

### 5.1 The mechanism as the code states it

`Common/ValidParameters.py:752-758`: for `TLU=0` style matrices with a large power-of-two K, "the
start of each row of the tile is separated by an exact power-of-2 which causes poor dram, cache, and
tlb behavior. V20 has 16 channels each 256 bytes wide." Staggering the K start spreads concurrent
reads across channels. The stride recommendation of 256 B is literally "the width of a memory
channel" on gfx803/gfx900/gfx906. The trade-off is stated in the same block: "Higher values will
spread traffic to more channels but provide less L2 re-use." **[V]**

So there are two competing effects, and which dominates is the whole question:

- **win**: fewer simultaneous requests landing in the same channel / bank / MALL partition, when
  many workgroups read the same K offset at the same time;
- **loss**: workgroups that would have shared a cache line (the ones reading the same A row or the
  same B column) no longer do, so the L2/MALL working set grows by up to a factor
  `min(StaggerU, tile extent)`.

### 5.2 Origami already models exactly this trade-off

`shared/origami/src/origami/origami.cpp:618-830`, `origami::select_staggerU()`. Its own summary
(`:623-639`): **[V]**

1. max stagger from the K dimension (must fit in `numMT_K` iterations);
2. estimate the **L2 tile** — the set of output tiles a cache domain works on in one time step —
   from WGM and the XCD count;
3. choose the mapping direction with a **contention model**: with row-major WGM consecutive
   workgroups share A, so their temporal overlap squares the A term
   (`A_contention = L2Tile_N^2 * MT_M * bpe_a` vs `B_contention = L2Tile_M * MT_N * bpe_b`,
   `:755-764`); pick `StaggerUMapping` 0 or 1 accordingly;
4. **validate the L2 working set**: stagger expands only the shared matrix; if the result exceeds
   `0.95 * l2_domain_capacity()` the answer is `{0,0,0}` (`:767-783`);
5. optionally flip direction for MALL benefit when the L2 tile is asymmetric (`:788-816`).

Hard cut-offs it applies, which are directly the "when is stagger pointless" predicate we want
(`:654-712`): `batch != 1` → off; `numMT_K > 64` → off; Stream-K `split_factor > 1` → off;
`gfx1250` → off unconditionally (`:657-658`); `max_staggerU == 1` → off; final `out_staggerU <= 2`
→ off (`:826`). Stride shift is chosen so one click crosses a 128 B L2 line:
`while ((MT_K * min_bpe) << shift < 128 && shift < 5) shift++` (`:695-702`). **[V]**

### 5.3 RDNA4 / gfx1201 memory-system facts that the model uses

From `shared/origami/src/origami/hardware.cpp` and `include/origami/hardware.hpp`: **[V]**

- `NUM_XCD = 1` for gfx1200/gfx1201 (and every RDNA part) — `hardware.cpp:236`. So the "spread
  across XCDs" half of the model is inert; everything reduces to one L2 domain.
- `has_MALL() == true` for gfx1200/gfx1201 — `hardware.cpp:321-331`. RDNA4 has Infinity Cache, so
  the MALL-partition story is live even though the XCD story is not.
- The gfx1201 arch constants (`hardware.hpp:359-361`) give it a **real** MALL term:
  `mem2_perf_ratio = 1.21875... * 2.41` (gfx1200: `* 1.45`). The `NO_MALL_AVAILABLE` sentinel
  (`hardware.hpp:159`, a ratio of `* 1000`, i.e. a MALL so slow it is not there) is used for
  gfx1170, gfx1171, gfx1150, gfx1152 and gfx1153 — exactly the parts for which `has_MALL()` returns
  false. The table and the predicate agree. **[V]**
- `simds_per_cu = 2` and `l1_capacity = 64 KiB` per CU for gfx1200/gfx1201 (`hardware.hpp:128-153`
  for the field order, `:358-361` for the values); the RDNA3 parts get 32 KiB.
- `L2_capacity` is **not** a constant in the tree: it is taken from the HIP device properties
  (`hardware.cpp:35-58`, `:92-93`), so the capacity check in §5.2 step 4 uses whatever the driver
  reports for the part in hand. Any offline reimplementation of that check has to supply it.

With `NUM_XCD = 1`, `numWGsPerL2Tile = min(ceil(numMTs/1), numCUsPerXCD)` (`origami.cpp:722-725`)
is just "all CUs", so the L2 tile is the whole first launch wave. **[V]**

~~The prediction for RDNA4 is therefore dominated by step 4 — the L2/MALL capacity check — rather
than by step 2/3's XCD geometry.~~ **Refuted.** §4.6 runs the model over all 840 439 active
gfx1200+gfx1201 entries (and §4.6.2 over every other RDNA arch) and the capacity check fires
**zero** times: 8 MiB of L2 is never the
binding constraint at these tile sizes. What actually decides the model's answer on RDNA4 is the
`numMT_K > 64` cut — i.e. **how long K is**, not cache capacity. **[M]**

### 5.4 Measured RDNA evidence already in the tree

From upstream branch `vmijovic/streamk-rdna-findings`, `docs/campaign-archive/` (gfx1100 / gfx1151,
FP32 non-MI and fp16 campaigns). Quoted as measurements made by others, on RDNA3, not RDNA4: **[M]**

- `vopd-fp32/fp32_tuning/deep4096/research_diary.md`, iter 2: a `WGM {1,2,4,8} x StaggerU {0,16,32,64}`
  sweep at MT128x128x16 on 4096³ TN fp32 — "**WGM=1 dominates** [...] StaggerU: SU0 slightly best,
  SU16/32/64 all close — **StaggerU barely matters here**". The conclusion recorded: "WGM=1 is the
  lever [...] StaggerU near-neutral (square shape, DRAM banks already well-spread)".
- `vopd-fp32/fp32_tuning/deep4096/FINDINGS.md` lists "StaggerU>0" under **what did not help** for
  TN 4096³, and the shipped-optimal config there is `StaggerU0`.
- `vopd-fp32/fp32_tuning/VOPD_CAMPAIGN_PLAYBOOK.md`: "**StaggerUStride=64 slightly better than 256
  on GDDR6**" — the 256 B default is tuned for HBM channel width, not for GDDR6/RDNA.
- `origami-catalog/CATALOG_V2.md`: "**Origami is blind to StaggerU/WGM/PGR/PLR**, so a retuned
  variant ties *exactly* with its parent and `rank_configs` breaks the tie by enumeration order."
  That is about the *ranking* model, not `select_staggerU`, and it is the main reason an
  origami-only plan cannot be the whole answer (§6).

Taken together these say: **on RDNA, for large square shapes, StaggerU is close to neutral and WGM
is the dominant locality lever; and the shipped stride of 256 B is probably the wrong constant for
GDDR6.** **[M, RDNA3 only]** That is an encouraging prior for the removal, but it is RDNA3 FP32
non-MI data and does not cover the skinny / large-K / TLU=0 shapes where the mechanism in §5.1 is
supposed to bite. Those are precisely the shapes the benchmark set must cover (§8).

---

## 6. Analytical re-tuning plan for the RDNA libraries

### 6.1 Reframing

Because of §0/§3.1, the change is:

```
for every shipped RDNA solution record:  StaggerU: X -> 0   (and SUS, SUM -> 0)
```

with **no** kernel rebuild and **no** asm diff. The only thing that can regress is **which solution
a given problem size selects, and how fast that solution now runs**. The selection table itself
(`ExactLogic` / the size→solution map) is unchanged by the edit, so for every shipped size entry we
know exactly which solution it hits. That makes the affected set enumerable, exactly, on CPU.

### 6.2 (a) Classify solutions by predicted sensitivity

For each (arch, logic file, solution) with `StaggerU != 0`, compute a **predicted stagger benefit**
and sort. The classifier is cheap and purely analytical:

**Class 0 — "stagger is already inert" (expected: no measurable change).** Any of:
- the effective stagger after the device-side clamp is 0 or 1, i.e.
  `floor(floor(K / DepthU) / GSU) < 2 << _staggerStrideShift`
  (`KernelWriterAssembly.py:8508-8521`; derivation and exact loop-counter definition in §4.5) —
  a *per shipped size entry* test, since it depends on K;
- `staggerUCode == False` for that kernel (§1.5) — stagger is not even emitted;
- Stream-K partial tiles (`Components/StreamK.py:1348-1356`);
- origami's own cut-offs would return `{0,0,0}` anyway (`batch != 1`, `numMT_K > 64`, `split_factor > 1`).

These require **zero** benchmarking. The first condition is now **measured, not assumed**: §4.5
evaluates it over every shipped size entry and finds **26.2% of gfx1201 and 25.4% of gfx1200
entries are already stagger-inert**. For those, `StaggerU: 0` is a proven no-op. **[M]** The
remaining three conditions are decidable from the logic YAML the same way and would only add to
the count. **[H]**

**Class 1 — "the analytical model would not stagger this shape" (expected: removal neutral or
positive).** Measured in §4.6 by running `origami::select_staggerU` offline: **30.6% of gfx1201 and
25.7% of gfx1200 active entries**. The class was originally defined as "L2-capacity bound"; that
turned out to be **empty** — the capacity check never fires on RDNA4 — and the class is in practice
"K is longer than 64 unroll iterations" (`numMT_K > 64`, `origami.cpp:681`). **[M]**

**Class 2 — "the model wants a stagger here" (the risk set).** 69.4% of gfx1201 and 74.3% of
gfx1200 active entries (§4.6). This class gets the benchmarks. Within it, the useful ordering is by
*how much* the model disagrees with what ships: origami fully agrees with the shipped
(StaggerU, mapping, shift) triple on 1.2% of gfx1201 and 0.5% of gfx1200 entries, so almost the
whole class is a disagreement of some kind. **[M]**

The sharper "channel-camping" predicate I originally proposed here — flag a pair when
`ldA`/`ldB * bpe` is a multiple of the channel interleave — is *not* what §4.6 computes, and is
still unvalidated. It would need RDNA4 channel geometry that is not in this tree. Treat origami's
verdict as the usable proxy until E3 says whether the camping mechanism exists at all. **[H]**

**Class 3 — "mapping-sensitive".** `StaggerUMapping == 1` (wg1) vs `0` (wg0) materially changes
which matrix gets spread (§5.2 step 3). gfx1201 ships a 61/39 split of mapping 0 vs 1 (§4.2), and
§4.6 shows origami's recommended mapping disagrees with the shipped one on **69.2% of gfx1201 and
82.2% of gfx1200** Class 2 entries, so this is the live variable, not a minor one. Mapping
agreement is a stratifying dimension of the benchmark set in §6.4. **[M]**

### 6.3 (b) Compensating parameters, via the parameter graph

The parameter graph edges that matter here are stated in the source, not invented:

- `StaggerU ↔ WorkGroupMapping`: "StaggerU and WorkGroupMapping interact and should be tuned
  together — The WGM controls how tiles are assigned in C, while StaggerU controls where those tiles
  start reading their summation dim" (`Common/ValidParameters.py:759-761`). **[V]** And the measured
  RDNA3 evidence in §5.4 says WGM is the stronger lever. **WGM is the first compensating knob.**
- `StaggerU ↔ StaggerUStride ↔ DepthU ↔ bpe`: the click is `max(StaggerUStride, DepthU*bpeAB)`
  (`Solution.py:5538-5548`), so DepthU changes the achievable granularity. **[V]**
- `StaggerU ↔ GSU`: GSU already splits K across workgroups, which spreads K offsets by a different
  mechanism; origami refuses stagger when `split_factor > 1` (`origami.cpp:683-685`). **[V]**
- `StaggerU ↔ PrefetchGlobalRead`: PGR ≥ 3 forces stagger off for short loops
  (`KernelWriterAssembly.py:8504-8507`) and shifts the wrap iteration (`:8698-8710`). **[V]**
- `StaggerU ↔ NonTemporal (cache hints)`: origami short-circuits the direction choice on
  `nta > 3` / `ntb > 3` (`origami.cpp:714-716`) — a non-temporal matrix does not need L2 protection,
  so stagger is free there. **[V]**

So, per class, in order of preference (cheapest first):

1. **Pick a sibling solution already in the same logic file with `StaggerU == 0`.** Free: no new
   kernel, no new tuning record, and §3.1 shows gfx1201 already ships such pairs. Enumerate these
   first — a size entry whose current solution has a `StaggerU: 0` sibling with the same
   `KernelNameMin` can be re-pointed with zero risk of a codegen difference.
2. **Re-point to a different existing solution** in the same file (different tile / DepthU / WGM)
   that origami ranks at or above the incumbent. No regeneration; only the selection table changes.
3. **Retune WGM only** for Class 2/3 solutions. WGM is also an internal arg
   (`Naming.py:82`) — *so a WGM retune is also free of kernel regeneration.* This is the key
   asymmetry to exploit: the two strongest levers for this change are both runtime-packed.
4. Only if 1–3 fail: a real GEKO/TensileLite retune with `StaggerU: [0]` pinned, which does
   regenerate kernels.

### 6.4 (c) Minimal benchmark set

Shapes are drawn from the shipped size tables — they are already the shapes somebody cared about.

Classes 0 and 1 contribute **zero** benchmarks: Class 0 because the hardware applies no stagger
there at all (§4.5), Class 1 because the analytical model says none is wanted (§4.6). Together that
is **48.8% of gfx1201 and 44.6% of gfx1200** shipped entries on a staggered solution, excluded
before anything is measured. **[M]** The Class 2/3 remainder — 128 050 on gfx1201, 487 035 on
gfx1200 — is still far too many to bench, which is what the stratification is for.

**The set is now generated, not estimated.** `staggeru_classify.py` strata are
(data-type code × transpose layout × effective StaggerU × origami's recommended mapping × whether
that mapping agrees with the shipped one), drawn only from Class 2/3 entries. Both stratifying
variables earn their place: §4.5 shows the *effective* stagger is genuinely spread (gfx1201 active
entries: 32 → 49 232, 16 → 34 586, 8 → 34 436, 4 → 33 160, 2 → 33 184) unlike the near-constant
declared value, and §4.6 shows mapping agreement splits roughly 31/69. **[M]**

| | populated strata | shapes at 1 per stratum | shapes at 5 per stratum |
|---|--:|--:|--:|
| gfx1201 | 550 | **550** | 2 534 |
| gfx1200 | 1 311 | **1 311** | — |

Output: `~/pt-data/staggeru/benchset_<arch>.csv`, one row per shape with its stratum, M/N/batch/K,
macro tile, shipped vs effective vs origami StaggerU, both mappings, WGM and the solution name.
**The gfx1201 set is committed** at `polymorphic-tensile/data/benchset_gfx1201.csv` (144 KB, 550
rows) so the bench session has the exact set rather than a regenerated approximation of it.

For the single shared gfx1201 workstation, **use the 1-per-stratum set: 550 GEMMs**, two arms
(SU-as-shipped vs SU0), ABBA ordered. That lands inside the ~600–750 figure I estimated before
generating it, though by a different route than I guessed — there are far more populated strata
(550, not the ~100–150 I expected) and correspondingly fewer shapes drawn from each. Against brute
force — PR #17802 rebenched ~3 000 GEMMs on gfx950 *and* ran 184 GEKO retune campaigns — that is
roughly a 5× reduction in measurement and a far larger reduction in tuning. **[M for the strata and
shape counts; H for the claim that 1 shape per stratum is enough resolution]**

### 6.5 (d) Acceptance test

Follow `projects/hipblaslt/harness/PROFILING.md` for every number. Gates:

1. **Noise floor measured, not assumed.** Run each arm twice and derive the deadband from the
   same-arm p95, as `docs/campaign-archive/ab1100-gfx1100-v6/REPORT.md` §2 does (it derived
   ±5.72% that way, and noted an interleaved protocol on the same machine reached ~0.5%). Use an
   interleaved/paired protocol to keep the deadband tight.
2. **Report both geomean and throughput-weighted speedup, always.** The same report showed the two
   disagreeing (96.98% vs 106.51%) on the same data; quoting either alone is a misreport.
3. **Per-shape gate:** no shape regresses by more than the measured deadband, and no shape regresses
   by more than 5% regardless of deadband.
4. **Aggregate gate:** geomean ≥ 100% − deadband and throughput-weighted ≥ 100% − deadband.
5. **Determinism / uniformity gate:** `row_uniformity_gtest` passes with the mode *off* on the
   converted library for the Class 2 shapes — i.e. with StaggerU removed, rows are uniform without
   needing the uniform-order mode. This is the actual deliverable of the case study and is a CPU-ish
   (single short GPU run) check, not a perf measurement.
6. **Logic validation:** `TensileLogic --check-all` on the edited YAMLs (build-time validation
   described in `projects/hipblaslt/TESTING.md`) — cheap, catches malformed records.

### 6.6 Estimated cost vs brute force

| | brute force (the #17802 shape) | this plan |
|---|---|---|
| kernel regeneration | full create-library per arch | **none** for steps 1–3 |
| tuning campaigns | 184 GEKO campaigns (gfx950) | 0 for Class 0/1; WGM-only sweeps for Class 2/3 |
| A/B GEMMs | ~3 000 per arch | **550** (gfx1201), 1 311 (gfx1200) — generated, §6.4 |
| what decides the affected set | rebench everything | analytic classifier, exact on the shipped size table |
| entries needing no measurement | — | **48.8% of gfx1201 / 44.6% of gfx1200** (Class 0 + Class 1, §4.5–4.6) **[M]** |

The last two rows and the GEMM count are results; the cost claims in the first two rows remain a
plan. **[H]**

---

## 7. PR ROCm/rocm-libraries#17802, and what carries over to RDNA

`hipblaslt: gfx950 Equality StaggerU=0 conversion + SU0 retune merge`, open against `develop`,
JIRA AIHPBLAS-5749, opened 2026-12-14, read 2026-12-15.
Fetch with `gh pr view 17802 -R ROCm/rocm-libraries --json ...` / `gh pr diff 17802`. **[V, from the
PR itself]**

**Shape of the change.** 31 files, **+101 002 / −77 039**, every one of them a logic YAML under
`.../Logic/asm_full/gfx950/gfx950/Equality/`. **No source files.** That is §3.1 in practice: a
StaggerU conversion is logic data only. The size of the diff comes from rewritten
`SolutionNameMin`/`SolutionUID` fields and re-pointed selection tables, not from new kernels.

**Method, as the PR body states it.**

| step | what they did |
|---|---|
| convert | forced `StaggerU=0` across gfx950 Equality — **3 109** solutions converted SUx → SU0, **0** nonzero StaggerU remaining |
| measure the blast radius | **2 720 of ~2 901** "fairpair" sizes moved SUx → SU0 |
| retune the regressors | **184** sizes retuned with GEKO (`projects/hipblaslt/utilities/geko/`) across several campaigns |
| merge selectively | **104** retuned winners merged, on an explicit **"uplift-or-tie vs BEFORE"** rule |
| validate | full create-library for gfx950, then a "fair pair" rebench BEFORE (pre-SU0) vs CURRENT (post-merge) with `hipblaslt-bench` on devices 3/4/5, workload `su_gt0_bench_nohang.yaml`, ~3 000 GEMMs |
| result | of the SU-switched fairpair sizes, **1 986** any-faster and **143** ≥3% faster |

**What carries over to gfx1200/gfx1201.**

- The *mechanism* carries over exactly: logic-only edit, no regeneration, selection table unchanged.
- The **uplift-or-tie merge rule** is the right acceptance primitive and should be kept.
- The **fairpair** framing — compare the same size entry before and after, so you measure the
  selection change rather than the library as a whole — is the right unit of analysis.
- GEKO is available for RDNA retunes if step 4 of §6.3 is reached.

**What differs.**

- **Scale and starting point.** gfx950 Equality was ~10% staggered before the PR; the RDNA libraries
  are essentially **100%** staggered (§4). The RDNA conversion touches far more of the library, so
  "retune the regressors" is a much bigger bill unless the classifier in §6.2 shrinks it first.
- **No XCDs.** gfx950 has 8 XCDs; gfx1200/gfx1201 have 1 (`origami hardware.cpp:236`). The
  cross-XCD contention that motivates stagger on MI parts does not exist on RDNA4. The remaining
  mechanism is channel/MALL camping within one L2 domain.
- **Different memory system.** The 256 B stride constant is HBM channel width; RDNA4 is GDDR6 and an
  RDNA3 campaign measured 64 B as the better stride (§5.4). So the gfx950 assumption "SU32/SUS256
  was a reasonable incumbent" is weaker on RDNA — the incumbent may be *mis*tuned rather than tuned.
- **Measurement capacity.** #17802 had 3 MI nodes. Case study 1 has one gfx1201 workstation (shared).
  The benchmark budget has to come down by an order of magnitude, which is what §6 is for.
- **#17802 scoped itself to `Equality`.** The RDNA libraries' staggered solutions are overwhelmingly
  in `GridBased` and `Origami` sub-libraries (§4), which have far more size entries per file. Scoping
  by sub-library is a useful way to stage the RDNA work (`Equality` first, then `GridBased`).

**Caveats to record.** The PR is open and failing the bot's JIRA-reference check at the time of
reading; its "no regression" claim rests on a rebench whose noise floor is not stated in the body.
Before adopting its numbers as a precedent, ask for the deadband derivation. **[V]**

---

## 8. Experiment requests for the baseline / bench session

All of these are small. None needs a library rebuild except E4.

### E1 — Is the premise true? (highest priority, numerics, ~15 min GPU)

**Question:** does StaggerU actually cause run-to-run differences, or only
row/column/shape differences?

Single gfx1201 box, one process at a time, via `orchestration/gpu-lock.sh`.

1. Pick one shape that selects a `StaggerU: 32` solution with a large K, e.g. `M=N=4096, K=8192`,
   fp16 HHS, TN (`Cijk_Alik_Bljk_HHS_*`), batch 1.
2. Run the same `hipblaslt-bench` / sample call **20 times in one process** and **20 times in
   separate processes**, hashing D each time (bitwise).
   - Prediction **[H]**: all 40 hashes identical. If so, StaggerU is *not* a run-to-run determinism
     problem and §2.2 is confirmed on hardware.
3. Repeat with `TENSILE_DISABLE_STAGGERU=1`. Prediction: hashes identical to each other, and
   **different from step 2** (stagger changes the value, deterministically).
4. Row-uniformity probe: build A with every row identical; compare rows of D bitwise, with and
   without `TENSILE_DISABLE_STAGGERU=1`. Prediction: non-uniform with stagger, uniform without.
   `clients/tests/src/row_uniformity_gtest.cpp` already does this — prefer running it to writing new
   code.
5. Shape sensitivity: K ∈ {4096, 6144, 8192, 8193} with stagger on, hashing D. Prediction: the value
   changes with K beyond what the extra K terms explain, because the clamp at
   `KernelWriterAssembly.py:8508-8517` changes the effective stagger.

**Deliverable:** a table of hash-equality results. This decides whether the removal is justified on
numerics grounds, which nothing in the repo currently establishes.

### E2 — Zero-cost A/B of the whole library (perf, ~1–2 h GPU)

`TENSILE_DISABLE_STAGGERU=1` turns stagger off **for the entire shipped library with no rebuild**
(`src/Debug.cpp:297`, `ContractionSolution.cpp:2076`). That is a complete, free preview of the
converted library's performance.

- Arms: baseline (unset) vs `TENSILE_DISABLE_STAGGERU=1`, same binary, same clocks, ABBA interleaved,
  each arm twice for the noise floor (per §6.5 and `PROFILING.md`).
- Set: start with the gfx1201 shapes used in the harness perf YAMLs if a gfx1201 variant exists; if
  not, take the top-N size entries straight out of the shipped `ExactLogic` tables for the
  highest-traffic logic files (I can generate that list on request from `solutions.csv`).
- **The set is already generated and committed: `polymorphic-tensile/data/benchset_gfx1201.csv`,
  550 shapes**, one per populated stratum, drawn only from Class 2/3 (§6.4). Each row carries M/N/batch/K, macro tile,
  shipped vs effective vs origami StaggerU, both mappings and the solution name, so the report can
  be broken down by stratum without re-deriving anything. Do not sample uniformly from the shipped
  tables instead: ~26% of those are Class 0 entries guaranteed to show zero delta, which wastes GPU
  time and pulls the geomean toward 100% for a reason that has nothing to do with performance. Keep
  a *small* number of Class-0 entries in deliberately, as the null control described in E3.
- **Caveat to respect:** this measures "the incumbent solution, run without stagger". It does **not**
  measure "the best solution once stagger is off", which is what the final library would do. It is
  an upper bound on the regression, not an estimate of the final result. Say so in the report.

### E3 — Does the channel-camping mechanism exist on gfx1201 at all? (~30 min GPU)

Targeted at §5.1/§5.3. Pick the shapes most likely to camp: TN fp16, `K` a large power of two
(8192, 16384), `M`,`N` large enough to fill the GPU, with a solution whose `StaggerU=32`,
`StaggerUStride=256`. Sweep `TENSILE_FIXED_STAGGERU ∈ {0, 4, 8, 16, 32}` and
`TENSILE_FIXED_STAGGERU_STRIDE_SHIFT` across its range (one click = `DepthU*bpe << shift`).

- **Also settle §9 item 2 here**, which is the one thing §4.6 could not: origami refuses to stagger
  every shape with `numMT_K > 64` (more than 64 unroll iterations), and that single rule produces
  100% of the Class 1 verdicts on both parts. Pick two shapes either side of that boundary with the
  same solution — K = 64·DepthU and K = 66·DepthU — and sweep `TENSILE_FIXED_STAGGERU` on both. If
  the long-K side shows no benefit, origami is right and Class 1 is safely excluded. If it shows
  the *largest* benefit, the model is wrong exactly where it matters and ~26% of the library moves
  from "no measurement needed" back into the risk set.
- If the curve is flat, the mechanism is absent on RDNA4 and the whole conversion is low risk.
- If there is a peak away from 0, record where — and in particular compare the shipped stride shift
  against **one less** (a 128 B click instead of 256 B), which is what origami recommends on 91–98%
  of entries as a pure consequence of its `L2_CACHE_LINE_BYTES = 128` constant (§4.6 Finding 6), and
  against two less (64 B), which is what the RDNA3 campaign measured as better on GDDR6 (§5.4).
  `TENSILE_FIXED_STAGGERU_STRIDE_SHIFT` makes this a free env-var sweep with no rebuild.
- Add `K = 8192 ± 64` as a control: the camping explanation predicts the effect largely disappears
  when K is not a clean power of two.
- **Free extra control, from §4.5:** include two shapes whose entries are *stagger-inert*
  (gfx1201 inert entries cluster at K in [64,128) and [256,512) — pick one of each). Those must be
  bit-identical and time-identical with and without the stagger env vars, because the kernel
  already applies no stagger to them. If they are not, the clamp model in §4.5 is wrong and the
  Class-0 exclusion in §6.2 cannot be trusted. This is the cheapest possible validation of the
  single analytical claim the plan leans on hardest. **[H]**

### E4 — Fairpair A/B on a converted gfx1201 logic file (after E1–E3)

Convert **one** high-traffic gfx1201 logic file to `StaggerU: 0` (plus SUS/SUM 0), rebuild with
`invoke build -ca gfx1201 -f 'gfx1201/<sub>/<file-stem>*'`, and fairpair-A/B its shipped size
entries. This is the first step that produces a real candidate library. Expect the diff to contain
no new code objects — confirm that by comparing the built device-library kernel list before and
after; if a kernel appears or disappears, §3.1 is wrong for that file and it needs investigating
before anything else.

### E0 — CPU-only confirmation available right now

Not a GPU request, listed for completeness: `tools/staggeru_kernel_identity.py` already shows
gfx1201 shipping the same `KernelNameMin` with `StaggerU` 0 and 32 (§3.1). If a belt-and-braces asm
diff is wanted, it has already been run — see **Appendix A**: the two kernels are byte-identical
(same md5, same generated kernel-name hash), and the `StaggerU: 0` kernel still contains all 53
stagger sites.

The other CPU-only result the bench session can lean on without spending GPU time is §4.5: every
shipped size entry is already labelled with the stagger the kernel really applies, so the benchmark
set can be drawn by effective stagger (E2) and the Class-0 entries used as null controls (E3).

---

## 9. Status, gaps and open questions

Open, in rough priority order:

1. **The premise (§2.2).** Nothing in the repo establishes that StaggerU causes the logP drift the
   project is chasing. E1 settles it. If the drift is run-to-run on fixed shapes, the cause is
   elsewhere (atomic GSU, Stream-K dynamic queue) and the RDNA StaggerU removal needs a different
   justification — it would still be worth doing for *shape stability*, but that is a weaker claim.
2. **Is origami right about long K?** The one thing §4.6 leaves hanging. origami declines to
   stagger exactly the shapes with `numMT_K > 64`, which is 100% of the Class 1 verdicts on both
   parts — and those long-K shapes are the ones §5.1's channel-camping story says should benefit
   *most*. Either the model is being conservative about long K or the camping story is overstated on
   RDNA. E3 distinguishes them with about 30 minutes of GPU time, and the answer decides whether
   Class 1 can really be excluded from measurement. Until then, treat the Class 1 exclusion as
   model-backed but unvalidated. **[H]**
3. **`StaggerUStride` on GDDR6 — now the strongest result in this note, and not on the project's
   path.** The shipped 256 B is an HBM
   channel-width constant (`ValidParameters.py:765-766`); RDNA3 measurement says 64 B (§5.4); and
   §4.5 Finding 3 shows the consequence in the shipped data — the resulting shift of 2–3 makes the
   stagger inert for a quarter of RDNA shapes, where tuned gfx950 sits at shift 0–1 and is inert for
   4.1%; and §4.6 Finding 6 shows the disagreement with origami is *exactly* this constant, as an
   arithmetic identity, on 91–98% of the entries where origami wants a stagger. Four independent
   lines pointing the same way, one of them a proof rather than a correlation. Since the stride is also a free internal arg
   (§3.1), "retune the stride" is a cheaper and more reversible change than "remove the stagger",
   and it is not currently on the project's path. Worth putting to the stakeholder: if the goal is
   performance, the stride is the lever; if the goal is deterministic numerics, removal is still
   required and the stride question is moot.

**Not open any more** (recorded so the next session does not redo them): the handwritten-custom-kernel
exception is empty on RDNA (§3.1); the Class-0 fraction is measured (§4.5); Classes 1–3 are
populated and the benchmark set is generated (§4.6, §6.4); origami's gfx1201 MALL constants are
consistent, contrary to an earlier draft of this note (Appendix C); and the "Class 1 is
L2-capacity-bound" hypothesis from §5.3 is refuted — the capacity check never fires on RDNA4
(§4.6 Finding 4).

---

## Appendix A — CPU assembly A/B, run in this session

Per the addendum: a CPU-only generation of the same solution with `StaggerU: 32` and `StaggerU: 0`,
on gfx1201, following `shared/stinkytofu/harness/compare.md`. **[M]**

**Setup.** `rocisa` and `tensilelite` built and installed editable into an isolated venv at
`~/pt-data/staggeru/venv` (nothing installed into the system Python). Two configs differing in
exactly one line, `StaggerU: [32]` vs `StaggerU: [0]`, both with `StaggerUStride: [256]`,
`StaggerUMapping: [1]`:

```
ProblemType: GEMM, h/h/s, HPA, TransposeA=true TransposeB=false (TN), batched
MatrixInstruction [16,16,16,1, 1,4,4,2,2]  -> MT128x128, DepthU 32, WGM 8, GSU 1, PGR 2, PLR 1
ProblemSizes: Exact [4096, 4096, 1, 4096]
```

```bash
Tensile --cpu-only --gpu-targets gfx1201 su<N>.yaml out<N> --global-parameters CpuThreads=8
```

(Working directories `out0` and `out32` are distinct and were printed and checked, per compare.md.)

**Result.**

| | `StaggerU: 0` | `StaggerU: 32` |
|---|---|---|
| `.s` files generated | 1 | 1 |
| kernel file name | `Cijk_Alik_Bljk_HHS_BH_UserArgs_MT128x128x32_MI16jiWP8srXzpuerUwKlcD0fOWoAo6aRGWOgDdzUOmKVgo=.s` | **identical** |
| lines | 12 980 | 12 980 |
| md5 | `033ccdaebb6dc0a5eab15c803036af4d` | `033ccdaebb6dc0a5eab15c803036af4d` |
| `diff` output | **0 lines** | |

**Byte-identical** — label normalization was not even needed, and the generated kernel *name hash*
is the same on both sides, which is the code-object identity.

**Baseline-against-itself check** (required by compare.md): a second independent run of the
`StaggerU: 32` config into a third working directory produced the same md5. The comparison is
therefore trustworthy and not degenerate.

**The stagger code is present in both.** The `StaggerU: 0` kernel still contains 53 stagger-related
sites, including `.set sgprStaggerU, 10`, `/* Load packed kernel args (StaggerU/GSU) */`,
`s_and_b32 s[sgprStaggerU], s22, 0xffff0000`, `.set sgprStaggerUIter, 47` and the unpack sequence
`s_and_b32 s18, s[sgprStaggerU], 0x1f00` / `0xe000` / `0xff // init staggerU`. This is the direct
confirmation of §1.5: codegen emits the stagger path unconditionally (gated only by
`staggerUCode`, never by the StaggerU value), and the kernel reads its stagger from the packed
runtime argument.

**Consequences for the measurement plan.** The tier-1 CPU asm A/B that `harness/ab.md` puts first is
*vacuous* for a StaggerU logic conversion: it will report "identical" for every kernel, which is
correct but tells you nothing about the risk. The filter that decides which kernels reach GPU A/B
has to be the §6.2 classifier, not the asm diff. This should be stated explicitly in any PR that
proposes the conversion, so a reviewer does not read "asm identical" as "no performance risk".

Artifacts (not committed, >5 MB rule): `~/pt-data/staggeru/asmab/` (configs, logs, generated asm),
`~/pt-data/staggeru/{solutions.csv,per_arch.json,summary.md,kernel_identity.md}`.

## Appendix B — reproducing the survey

```bash
# full corpus survey (all 18 arch dirs; aquavanjaram is ~3.4 GB and dominates the runtime)
python3 polymorphic-tensile/tools/staggeru_stats.py --all --out ~/pt-data/staggeru
# just the RDNA parts
python3 polymorphic-tensile/tools/staggeru_stats.py --out ~/pt-data/staggeru
# the "same kernel, different StaggerU" check
python3 polymorphic-tensile/tools/staggeru_kernel_identity.py --arch gfx1201
# effective stagger after the device clamp, per shipped size entry (section 4.5 / Class 0)
python3 polymorphic-tensile/tools/staggeru_effective.py --out ~/pt-data/staggeru
# reconcile all three tools against each other (run after the three above)
python3 polymorphic-tensile/tools/staggeru_selfcheck.py
# origami's verdict + the stratified benchmark set (section 4.6 / Classes 1-3, section 6.4)
# hardware inputs for this workstation's part, from rocminfo: 64 CU, 8 MiB L2, 1 XCD
python3 polymorphic-tensile/tools/staggeru_classify.py --arch gfx1201 \
    --num-cu 64 --l2-mib 8 --bench-per-stratum 1 --out ~/pt-data/staggeru
```

To reproduce §4.6.2, run the same command for each RDNA arch at the nominal hardware values:

```bash
for a in gfx1103 gfx1150 gfx1151 gfx1152 gfx1153 gfx1170 gfx1171 \
         gfx1200 gfx1201 navi31 navi32 navi33; do
  python3 polymorphic-tensile/tools/staggeru_classify.py --arch $a \
      --num-cu 64 --l2-mib 8 --bench-per-stratum 1 --out ~/pt-data/staggeru | head -1
done
```

To reproduce the §4.6.1 sensitivity sweep, run the same command over a grid:

```bash
for cu in 32 64 96; do for l2 in 4 8 16; do
  python3 polymorphic-tensile/tools/staggeru_classify.py --arch gfx1201 \
      --num-cu $cu --l2-mib $l2 --bench-per-stratum 1 --out ~/pt-data/staggeru/sweep | head -1
done; done
```

`staggeru_classify.py` takes the hardware facts on the command line rather than from HIP, so it
runs on a machine without the part attached and so the inputs to any quoted number are visible.
For a different part, supply its CU count and one L2's capacity (`rocminfo` reports both:
`Compute Unit:` and `Cache Info: L2:`), and `--num-xcd` if it is not an RDNA part.

Three parser details these tools get right, and that any reimplementation has to get right,
because each one silently distorts the result rather than failing:

1. **The size tables index solutions by position, not by `SolutionIndex`.** In the older layouts the
   two coincide, but the logic-corpus files (gfx1170, gfx1171) carry sparse global ids — 176
   solutions with `SolutionIndex` running 0..516 — while their `ExactLogic` indices stay inside
   `[0, len(Solutions)-1]`. Keying on the field drops ~15% of those archs' entries.
2. **A solution mapping contains two-element lists that look like size-table rows.** `SFCWGM:` is
   followed by `  - [1, 1]` lines, which match the `- [solutionIndex, efficiency]` pattern exactly.
   Counting those adds two phantom size entries per solution, all attributed to solution 1.
3. **Older logic files carry only a unified `DataType:`**, with no `DataTypeA`/`DataTypeB` split.
   Reading only the split keys silently drops those files — on gfx1103 that was six files out of 46
   but **76% of the arch's entries**, and the tool still printed a confident Class 1 percentage over
   the biased remainder.

The first two were present in the first version of `staggeru_stats.py` and were caught by making
the two independently written parsers agree on the entry count; they now match exactly on every
arch. The third was caught by reconciling `evaluated` against `active` per arch.

All three share a shape: **partial data that still produces a plausible-looking number.** Nothing
errors, nothing is empty, the percentage just quietly describes a subset. The defences that worked
were cross-checking two independent implementations and reconciling counts at every stage;
`staggeru_classify.py` now also warns on stderr whenever more than 0.5% of an arch's entries fall
outside the model's domain, so the subset cannot be mistaken for the whole.

Those reconciliations are now a script, `staggeru_selfcheck.py`, which asserts per arch that the
two parsers agree on the entry counts, that the classifier saw the whole active set, and that
`Class 1 + Class 2 + not-evaluable == active`. It earned its keep on first run by flagging a 4-entry
mismatch on gfx1150 that no one had noticed — benign (see §4.1) but exactly the signature the three
real bugs had.

## Appendix C — a correction to an earlier draft of this note

An earlier revision claimed, in §5.3, that origami's gfx1201 arch constants set
`mem2_perf_ratio = NO_MALL_AVAILABLE` while `has_MALL()` returns true, and listed that
"inconsistency" as an open question telling the reader to distrust origami's capacity check on
RDNA4. **That was a misreading** of a grep context window: the `NO_MALL_AVAILABLE` line belongs to
the gfx1170 entry, not gfx1201. gfx1201 has a real MALL term (`1.21875... * 2.41`), and the
sentinel is used for exactly the parts whose `has_MALL()` is false. The table and the predicate
agree; §5.3 now states this correctly and the open question is withdrawn.

Recorded here rather than silently edited because the wrong version would have steered the next
session away from the model that §6 depends on.

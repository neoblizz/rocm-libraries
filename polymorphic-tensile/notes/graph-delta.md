# graph-delta: recovering StaggerU's performance inside the SAME kernel, from graph structure

Session `graph-delta`, branch `pt/graph-delta`, round 2 (spec revised 2026-12-15 22:16).
Labels: `[V]` verified from source, `[M]` measured here or in a cited note, `[H]` hypothesis.

> **Later corrections (session uso-column-mode, `notes/uso-column-mode.md` §0 and §4).** 18/23, not
> 22/23, within the floor. Only 135 of 175 ordinary flips keep the global start count (28 grow,
> 12 shrink). `tools/graph_delta.py:462` defaults a missing `su_stride` to 0, so 483 of the 550
> rows have unreliable stride shifts. 4096/512/4096 idx 10555 is not parity evidence: re-measured,
> it is a consistent +3.2% loss under mapping 0. The mapping-0 flip is not loss-free at 512 tokens:
> it is +3% to +12% on 3 of 5 idx-10555 pins.

## The one-paragraph answer

The parameter that recovers StaggerU's performance inside the same kernel is **`StaggerUMapping`**,
and the reason is structural rather than empirical. StaggerU's benefit is a per-workgroup
K-start offset that spreads concurrent global reads across memory channels; its cost to
determinism is that the offset is *indexed by a free (output) index*, so the output axis that
index addresses loses bitwise uniformity. `StaggerUMapping` chooses **which** free index drives
it. Those two facts are carried by different edges of the graph, so they can be cut separately:
aiming the driver at the free axis the caller does not need bitwise-uniform keeps the entire
channel spread while delivering the uniformity guarantee that is actually wanted. The spread is
unchanged whenever the new driving axis spans at least as many macro-tiles as the old one, which
is the common case for LLM projections (the output-feature axis is large, the token axis is
small), so the predicted delta against the StaggerU-on baseline is **exactly zero** — parity by
construction, not by retuning. `StaggerUMapping` is an *internal argument*: no rebuild, no new
code object, no change of solution index.

Measured on gfx1201, over 8 LLM projection shapes at 128 and 512 tokens (36 usable cells, ABBA,
4 repeats, noise floor 1.23%): turning the stagger off — what `uso:mandatory` does today — costs
**+16.1%** geomean and **+27.4%** at 128 tokens, worst cell +63.9%. Aiming the stagger at the
token axis instead (`map1`) costs **+17.5%**, i.e. *just as much as removing it*, which is the
falsifiable half of the model: a stagger that cannot spread is worth nothing (§6.2). And the
numerics gate holds across four strata: with the driver on free0 and the stagger **still on**,
**80 of 80** enumerated solutions are column (token) uniform, against 76 of 80 column-NON-uniform
for the shipped launch (§6.4). Row uniformity is what is given up, and §2.1 argues that is the
half the RL goal does not need.

On *pinned* shipped-mapping-1 solutions — where the flip is a real rewire rather than a null
control — it is at or below the +2.04% noise floor on 18 of 23 retained repeats (corrected from "22 of 23" per pt/codex-review; see `notes/uso-column-mode.md` §0) and worth **−23.7%** in the 128-token band,
while `StaggerU=0` on those same solutions costs **+0.18%**, i.e. nothing, because a mapping-1
stagger on a token-skinny shape spreads nothing (§6.3). Same parameter value, same kernel,
opposite verdict, and the graph says which it will be before the measurement. The one cell that
went the other way (+17.3%) is the reuse counter-effect of §3.1, and it is now a flag in the
model rather than a surprise.

If a caller genuinely needs *both* axes uniform, `StaggerUMapping` cannot help and the graph
names exactly one remaining source of spread: `GlobalSplitU` with `GlobalSplitUCoalesced=0`,
whose offset is driven by a *summation* index and therefore breaks no output axis at all.

**What this result is not.** It does **not** satisfy `uso:mandatory` as hipBLASLt ships it. The
published mode is two-sided (`hipblaslt.h:442`) and its launch clamp zeroes `StaggerU`,
`StaggerUMapping` and `StaggerUStrideShift` together
(`ContractionSolution.cpp:1705-1710`); any configuration that keeps a non-zero stagger field is
outside it by construction, and upstream tightened the mode specifically to exclude
`StaggerUMapping=1` (`:1696-1698`). What §4.2 option A describes is a **different, one-sided
mode** that hipBLASLt does not currently have and would have to gain as a new flag value (§7).
The project's scope decision admits a one-axis target — "row-wise **or** column-wise equivalence"
(`notes/decisions.md`, 18:05) — and the orchestrator steering of ~22:45 confirms the one-axis
variant is in scope; neither makes it the shipped contract. Every arm's exact resolved runtime
arguments, including what the shipped mode actually launches with, are in §6.1.


---

## 1. The mechanism node

### 1.1 What StaggerU physically does

`Common/ValidParameters.py:743-782` states the mechanism: for a `TLU=0` operand (K contiguous)
with a large power-of-two K, "the start of each row of the tile is separated by an exact power-of-2
which causes poor dram, cache, and tlb behavior [...] Higher values will spread traffic to more
channels but provide less L2 re-use." `[V]`

Write that as a node.

> **`K_START_SPREAD`** — `S = |{ channel(base_X + off(w)) : w concurrently resident }|`, where
> `off(w)` is the byte offset the kernel adds to workgroup `w`'s global-read stream before the
> K loop. `S = 1` is *camping*: every resident workgroup issues to one channel at a time.

The node is live only when three preconditions hold:

| precondition | where |
|---|---|
| the operand is `TLU=0`, so tile bases are exact multiples of `ld*bpe` | `Common/ValidParameters.py:752-758` `[V]` |
| `ld*bpe` is a multiple of the channel-interleave period | see §1.4 |
| `BufferLoad == 1` — without it the stagger is silently ignored | `KernelWriterAssembly.py:8589` `[V]` |

On the LLM projection shapes all three hold: the TN layout puts K contiguous for both operands,
`ld = K` and `K*bpe` is a power of two at least 8192 B.

### 1.2 The offset, exactly

`declareStaggerParms()` / `calculateStagger()`, `KernelWriterAssembly.py:8487-8711`: `[V]`

```
click        = max(StaggerUStride, DepthU*bpeAB)             Solution.py:5531-5548
SU_eff       = StaggerU, halved while OrigLoopCounter < (SU_eff << strideShift)
                                                             KernelWriterAssembly.py:8508-8517
driver(w)    = wg0 | wg1 | wg2 | wgSerial                    :8525-8555, by StaggerUMapping
StaggerUIter = ((SU_eff - 1) & driver(w)) << strideShift     :8557-8561
off(w)       = StaggerUIter * DepthU * bpe                   added to the A/B SRD at :8606-8640
```

`StaggerUStride` itself never reaches the device; `_staggerStrideShift` does. The whole triple is
packed into `internalArg0` (`ContractionSolution.hpp:900-905`) and read back out of a kernel
argument every launch, which is why none of it is codegen. `[V]`

### 1.3 The complete set of per-workgroup K-start offset sources

Enumerated by reading every site that accumulates a workgroup-dependent term into `tileStart`
(the A/B SRD base) before the K loop. There are exactly two.

| source | offset | driver | driver kind | breaks |
|---|---|---|---|---|
| **StaggerU** | `click * ((SU_eff-1) & driver(w))` | `wg0`/`wg1`/`wg2`/`wgSerial` | **free** | the output axis its driver indexes |
| **GlobalSplitU, `GlobalSplitUCoalesced=0`** | `DepthU * GSUSumIdx` | `GSUSumIdx` | **summation** | nothing |

- StaggerU: `KernelWriterAssembly.py:8525-8561` (driver and offset), `:8606-8640` (applied to the
  SRD), `Solution.py:5531-5548` (click). `[V]`
- GSU: `Components/GSU.py:434-465` — the `GSUC == 1` branch uses
  `DepthU*accumulatedNumOfLoopCounterL` (contiguous blocks of ~`K/GSU`), the `GSUC == 0` branch
  uses `gsuOffset = DepthU*GSUSumIdx` and accumulates it into `tileStart`. The semantics are
  stated at `Components/GL2Prefetch.py:18-25`: "GSUC == 0: the groups interleave every DepthU, so
  group g starts at iteration g and then steps GSU iterations at a time." The same branch exists
  for the sparse-metadata SRD at `KernelWriterAssembly.py:6198-6214` and for the non-`groOffsetIn
  MacroTile` path at `KernelWriterAssembly.py:5189-5207`. `[V]`

Note the shape of the GSUC=0 offset: **one `DepthU*bpe` click per split index**. That is
structurally the same object as a StaggerU click with `strideShift = 0`, driven by a different
index. The two mechanisms are the same mechanism with different drivers.

### 1.4 The one hardware number that is not in the tree

The model needs the DRAM channel-interleave period. `Common/ValidParameters.py:752-758` states
the principle and gives gfx900/gfx906 numbers ("V20 has 16 channels each 256 bytes wide"); no
RDNA4 channel geometry is published anywhere in this repository, and the counters that would
measure it are unavailable on this WSL box (no `/dev/kfd`, no `rocm-smi`, so no `rocprof`
counters — `notes/baseline-gfx1201.md`).

It is therefore treated as an **interval, not a value**: 256 B .. 4096 B. Every prediction below
depends on the period only through the predicate `ld*bpe ≡ 0 (mod period)`, and on these shapes
`ld*bpe` is a power of two at least 8192 B, so the predicate holds for every candidate in the
interval. **No sign in this note depends on which value is right.** The magnitude would, which is
why no magnitude here is derived from it: the magnitudes come from measurement. `[V]` on the
dependence structure, `[H]` on the geometry itself.

Hardware facts that *are* in the tree and that the model uses: `NUM_XCD = 1` for every RDNA part
(`shared/origami/src/origami/hardware.cpp:236`), so no XCD remap exists; `has_MALL() == true` for
gfx1200/gfx1201 (`hardware.cpp:321-331`); the L2 line is taken as 128 B
(`origami.cpp:695-702`); 64 CUs on this part (rocminfo on the local gfx1201 workstation). `[V]`

---

## 2. The axis theorem

This is the structural result the rest of the note rests on.

> **Theorem.** A per-workgroup K-start offset makes the summation order non-uniform along
> whichever index drives it.
> - If the driver is a **free (output) index**, the output axis that index addresses loses
>   bitwise uniformity; the other output axis keeps it.
> - If the driver is a **summation index**, no output axis is indexed, so **both** output axes
>   keep bitwise uniformity.

*Proof sketch.* Output element `D[i,j]` is computed by the single workgroup owning tile
`(i/MT_M, j/MT_N)` (modulo split-K, handled below). Its K traversal order is a function of
`off(w)`. If `off` depends only on `wg0`, then for fixed `i` the order is the same for every `j`,
so every column of `D` is computed with one order and the column clause holds; for fixed `j` the
order varies with `i`, so the row clause fails as soon as the free0 axis spans two macro-tiles.
Mapping 1 is the mirror image. If `off` depends only on the split index, every `(i,j)` is split
identically and summed in a fixed part order, so both clauses hold. ∎

Every clause of this is already measured, in this repository, before this session:

- **Mapping selects the axis.** `notes/uniform-summation-order.md` Q3(b), "StaggerUMapping selects
  the axis — direct causal test": one solution (10555, `MT128x256x32`), one shape, everything else
  pinned. Mapping 0 broke rows only (16 groups, first difference at index 128 = `MT_M`); mapping 1
  broke columns only (16 groups, first difference at 256 = `MT_N`); `StaggerU=0` broke neither
  under either mapping. 6/6 cells, perfectly complementary. `[M]`
- **The threshold is the macro-tile count.** Same note: the predictor "the column clause breaks
  ⟺ a stagger is issued ∧ mapping is 1 ∧ `ceil(N/MT_N) ≥ 2`" is **180/180 correct** across the
  64/128/256-token sweep. `[M]`
- **StaggerU is the whole defect.** `TENSILE_FIXED_STAGGERU=0` with the mode off reproduces
  `uso=1` exactly (0/60 non-uniform on both clauses, against 60/60 column breakage for the
  shipped launch). `[M]`
- **Split-K breaks neither axis** when the resolved `GlobalAccumulation` is 2, 3 or 4. The USO
  gate says so itself and admits such launches at any GSU:
  `tensilelite/src/ContractionSolution.cpp:7316-7327` — "2 (MultipleBuffer), 3
  (MultipleBufferSingleKernel) and 4 (PartialsBuffer) are always row-uniform" — and refuses
  `GlobalAccumulation` 0/1 with GSU > 1 because those accumulate atomically, i.e. in arrival
  order. `[V]`

**Corollaries.** The unique two-sided-safe spread source is GSU with `GlobalSplitUCoalesced=0`.
The unique one-sided-safe spread source is StaggerU aimed at the other free axis.

### 2.1 Which axis does the RL goal actually need?

The USO contract (`library/include/hipblaslt/hipblaslt.h:442`) is **two separate guarantees**:

> if every row of op(A) is the identical vector, every row of the output matrix D is bitwise
> identical, **and** if every column of op(B) is the identical vector, every column of D is
> bitwise identical

For a PyTorch `nn.Linear` the mapping into hipBLASLt is `-m N_out -n tokens -k K_in --transA T
--transB N` (`bench/gfx1201/uso_perf_ab.sh` header, and the shapes every measurement in this
project uses). So **free0 = the output-feature axis** and **free1 = the token axis**; `op(B)` is
the activation matrix and its columns are tokens. The "zero logP difference" requirement — two
identical token vectors must produce bitwise identical logits — is therefore the **column**
half of the contract, and only that half.

`uso:mandatory` enforces both halves. That is strictly more than the RL goal needs, and §6 shows
the surplus costs 8-38% in the decode band. The project's own scope decision already allows the
weaker target: "the determinism target [...] is row-wise **or** column-wise equivalence via USO"
(`notes/decisions.md`, 2026-12-15 18:05).

This note does **not** assert that one axis is universally sufficient. It asserts that the
requirement is per-call, that the graph can satisfy a one-axis requirement at zero cost, and that
the two-axis requirement needs the separate option in §4.2. Which one a caller needs is a policy
input, and §5 reports the population under all three settings.

---

## 3. Performance edges into the mechanism

Thirteen edges, from every same-kernel parameter that touches memory access timing or placement.
Full text with provenance: `tools/graph_delta.py mechanism` and `graph/graph-delta.json`.
"supply" means *can this parameter by itself create distinct concurrent K-start offsets* — i.e.
can it carry the duty, as opposed to merely modulating it.

| parameter | supply | sign | arg kind |
|---|---|---|---|
| `StaggerU` | **yes** | + | internal arg |
| `GlobalSplitU` | **yes** | + | codegen for the 1→>1 step (runtime among >1, and runtime outright at `GlobalSplitU=-1`) |
| `StaggerUMapping` | no | re-aims | internal arg |
| `StaggerUStride` | no | ± | internal arg |
| `GlobalSplitUCoalesced` | no | gates which GSU offset form | internal arg |
| `WorkGroupMapping` | no | 0 on spread, ± on reuse | internal arg |
| `GlobalSplitUWorkGroupMappingRoundRobin` | no | 0 on spread | internal arg |
| `DepthU` | no | 0 on spread | codegen |
| `PrefetchGlobalRead` | no | 0 on spread | codegen |
| `GlobalReadVectorWidth` | no | 0 on spread | codegen |
| `NonTemporal*` / cache hints | no | 0 on spread, + on the reuse cost | codegen |
| LDS / occupancy parameters | no | 0 on spread | codegen |
| `WorkGroupMappingXCC` | no | 0 (inert on RDNA) | codegen |

The internal-arg classification is `SolutionStructs/Naming.py:81-91` (`_INTERNAL_ARGS`):
`WorkGroupMapping`, `WorkGroupMappingXCCGroup`, `StaggerU`, `StaggerUStride`, `StaggerUMapping`,
`GlobalSplitUCoalesced`, `GlobalSplitUWorkGroupMappingRoundRobin`, `SFCWGM`. Two solutions
differing only in those fields compile to identical code objects. `GlobalSplitU` is handled
separately (`Naming.py:115-118`): it is masked to `"M"` when > 1, so all GSU > 1 values share one
code object but GSU = 1 is a different one. `[V]`

**Why the non-suppliers cannot supply.** Each is a separate structural statement, not an
empirical one:

- `WorkGroupMapping` reorders *which tile* a workgroup owns. It adds no term to `tileStart` before
  the K loop, so every workgroup still begins at K-offset 0 and `S` is unchanged. It does change
  which operand is shared across the driving axis, hence the *reuse cost* of a given spread —
  which is why the documentation says the two "should be tuned together"
  (`ValidParameters.py:759-761`) — but it cannot create the spread. `[V]`
- `DepthU` sets the click *floor* and the K-loop granularity. Every workgroup advances through K
  in the same `DepthU` steps at the same time, so it scales a spread's stride, never its
  existence. `[V]`
- `PrefetchGlobalRead` deepens the in-flight window *within* a workgroup (offsets `i .. i+PGR-1`).
  Every workgroup does this identically and in phase, so the concurrent set of channel residues is
  translated, not enlarged. `PGR ≥ 3` additionally forces the stagger off on short loops
  (`KernelWriterAssembly.py:8504-8507`). `[V]`
- `GlobalReadVectorWidth` sets transaction size, not which channel a request lands on. `[V]`
- LDS and occupancy parameters set workgroups-per-CU, hence how many waves a launch takes. They
  reach the mechanism only through natural phase drift (§3.1), never through an address. `[V]`
- `WorkGroupMappingXCC` is inert: `NUM_XCD = 1` on every RDNA part. `[V]`

### 3.1 The counter-effect, and why the net sign flips with regime

The documentation states both halves (`ValidParameters.py:756-758`): spread *gains* channel
parallelism and *loses* L2/MALL re-use, because workgroups that would have hit the same line
together now hit it at different times, inflating the shared operand's residency window by up to
`min(SU_eff, sharers)`.

That is enough to explain the two measured regimes without a new experiment:

| regime | shared-operand footprint across the driving axis | measured effect of the stagger |
|---|---|---|
| M=N=4096 square, K=8192, saturated (`su0-retune.md` E3a) | B is 32 MiB; `×32` is far past the 64 MiB MALL | stagger **costs 12.8%** `[M]` |
| LLM decode, free0 = N_out large, free1 = tokens small (`su0-retune.md` Task 4(b)) | the token matrix is ~1 MiB; `×32` still fits | stagger **worth 7-50%** `[M]` |

So the net sign is set by whether the inflated working set of the operand shared across the
driving axis still fits in the MALL. This note does not turn that into a calibrated magnitude —
doing so needs the channel geometry of §1.4 and counters this box cannot read. What it does do is
make the *sign* structural, and it is the sign that the guard in §5 needs.

**Correction to an earlier framing.** `su0-retune.md` Task 4(b) attributes the divide to
"occupancy", hypothesising that low batch starves the machine of distinct workgroups. That cannot
be the whole story: `llama3-8b-gateup` at 128 tokens launches `ceil(28672/128) = 224` workgroups
on 64 CUs, which is 3.5 waves and not starved. The footprint account above fits both regimes with
one quantity, and it also predicts the measured result that the penalty concentrates at clean
power-of-two K (E3a finding 4) — that is where the alignment predicate of §1.1 is exact. `[H]`,
consistent with but not proven by `[M]`.

---

## 4. The edit

### 4.1 What `uso:mandatory` does today, as a graph edit

`clamp(StaggerU, 0)`, `clamp(StaggerUMapping, 0)`, `clamp(strideShift, 0)` at launch —
`tensilelite/src/ContractionSolution.cpp:1705-1710`. In graph terms it cuts **three** edges at
once:

```
StaggerU --> K_START_SPREAD            (the performance edge)
StaggerU --> row-uniformity            (the correctness edge for free0)
StaggerU --> column-uniformity         (the correctness edge for free1)
```

Only one of the last two is ever wanted. The cost of cutting the first is the measured
+6.8%/+7.9% geomean, +14.8%/+14.2%/+8.5% at 16/128/512 tokens, worst shape +50.5%
(`su0-retune.md` Task 4(b)). `[M]`

### 4.2 The options

| id | what | graph edit | arg kind | needs |
|---|---|---|---|---|
| **A** `rewire-mapping` | leave `StaggerU` and the stride shift alone; constrain `StaggerUMapping` to the free axis orthogonal to the one the caller needs uniform | **rewire**: cut `StaggerU → <critical axis>`, keep `StaggerU → K_START_SPREAD` | internal arg — no rebuild, same code object, same solution index | a one-axis requirement |
| **B** `gsu-coalesced0` | `StaggerU := 0`; `GlobalSplitU := g > 1` with `GlobalSplitUCoalesced := 0` and resolved `GlobalAccumulation ∈ {2,3,4}` | **rewire**: re-route `K_START_SPREAD`'s in-edge from a free driver to a summation driver | `GSUC` is an internal arg; `GSU` is codegen for the 1→>1 step (same tile, same algorithm) unless the solution was generated with `GlobalSplitU=-1` | the two-axis requirement |
| **C** `stride-shift` | `strideShift := 0` (click = `DepthU*bpe` = the L2 line) | retune an existing edge weight | internal arg | nothing — but it does not change which axis breaks, so it is a partial perf fix only |

Option C is listed for completeness: `su0-retune.md` E3b measured it recovering 5.4% of a 10.3%
cost at K=8192, with no shift beating `StaggerU=0` there. `[M]`

### 4.3 Option A's predicted delta, from structure

The spread is `S = min(SU_eff, tilesAlong(driver))`, with
`tilesAlong(0) = ceil(M/MT_M)`, `tilesAlong(1) = ceil(N/MT_N)`, `tilesAlong(2) = batch`,
`tilesAlong(3)` their product (`KernelWriterAssembly.py:8525-8555`). Flipping the driver from the
shipped mapping `m` to the safe mapping `m'`:

- `S(m') ≥ S(m)` → **predicted delta ≤ 0**, quoted as 0. When the two spreads are equal the
  physical configuration is unchanged in every respect the mechanism sees: same `SU_eff`, same
  click, same number of distinct residues, so the delta is 0 exactly. When `S(m') > S(m)` the
  flip *adds* spread and the prediction is a gain of unknown size; the model quotes 0 because it
  is an upper bound on the loss, not a point estimate. §6.3 measures whether the gain appears.
- `S(m') < S(m)` → the spread is partially lost; the loss is bounded above by the full measured
  value of the spread for that token band, scaled by the fraction of residues lost. The guard
  refuses the option when that bound exceeds the noise floor.
- `S(m) = 1` → the stagger was already delivering nothing (the driving axis has one macro-tile),
  so removal is free. This is a **second inert class**, additional to the device-clamp class of
  `staggeru.md` §4.5, and decidable from the same `(mapping, MT, M, N)` data.

For the LLM decode band this resolves to the zero case by inspection: free0 = N_out spans
hundreds of macro-tiles, free1 = tokens spans one to four, so aiming the driver at free0 can only
raise `S`.

### 4.4 Option B's predicted delta, and its honest risk

The smallest GSU that reproduces the shipped spread is `g = S(m)`, since GSUC=0 gives one
`DepthU*bpe` click per split index. It is feasible when `K/DepthU ≥ 3g`, which is
`calculateAutoGSU`'s own `GSULimit2` (`ContractionSolution.cpp:1732+`, transcribed in
`bench/gfx1201/h3_autogsu_probe.sh`).

**The risk, stated plainly: option B is not measured in this session.** It also carries a cost
StaggerU does not. Under GSUC=0 each group's own K traversal is strided by `GSU*DepthU`
(`Components/GSU.py` `graIncrements`), so it buys channel diversity at the price of stream
contiguity — whereas a staggered workgroup still reads a contiguous run, merely rotated. And it
adds a reduction pass over D. Whether the net is positive in the decode band is an open question,
not a result. See §7.

---

## 5. Applying the edit to the shipped gfx1201 library

`tools/graph_delta.py options --entries data/benchset_gfx1201.csv --critical-axis <axis>`, over
the 550-entry stratified Class 2/3 benchset (the risk set; Classes 0 and 1 are excluded upstream
by `staggeru.md` §4.5/§4.6). Deliverable CSV: `data/graph_delta_samekernel_gfx1201.csv`.

| chosen option | critical axis = **col** (tokens) | critical axis = row | critical axis = both |
|---|---|---|---|
| A — no change at all (shipped mapping already safe) | **60.7%** | 33.1% | — |
| A — flip the mapping (runtime internal arg), predicted delta 0 | **32.2%** | 32.5% | — |
| already inert (`S = 1`) | 6.2% | 6.2% | 6.2% |
| B — GSU with GSUC=0 | 0.9% | 9.5% | 66.9% |
| fall back to `StaggerU=0` and accept the loss | 0% | 18.7% | 26.9% |

**With the token axis critical, 99.1% of the risk set reaches the target at a predicted delta of
zero, and nothing falls back.** `[predicted]`

The asymmetry between the two single-axis columns is itself a structural finding: shipped size
entries usually have more free0 macro-tiles than free1, so a *row*-uniformity requirement is the
harder one — 18.7% of entries have no zero-cost option for it. The RL use case needs the easy
direction.

Offline validation of the per-entry machinery, against data recorded before this session
(`tools/graph_delta.py check`, **16/16 pass**): the axis predictor replayed against the six
`uso_mapping.csv` cells; the 128-token column crossover; the device clamp against the E3c null
control at K = 64/256/8192; and option A's no-op verdict on three LLM decode shapes. `[M]`

---

## 6. Hardware validation

Everything below runs **one binary, one library, one solution per cell**; the arms differ only in
packed runtime arguments. `bench/gfx1201/graph_delta_ab.sh`, reduced by
`bench/gfx1201/graph_delta_report.py`. ABBA within each cell, plus a same-arm pair that measures
the noise floor through the same interleaving; cells are dropped when any arm fails to converge
or shows `cv > 20%`; both `mean_us` and `min_us` are reduced and a delta is only called when the
two agree in sign.

Arms: `base` (shipped stagger) · `su0` = `TENSILE_FIXED_STAGGERU=0`, numerically identical to
`uso:mandatory` · `map0` = `TENSILE_FIXED_STAGGERU_MAPPING=0` (option A) · `map1` =
`TENSILE_FIXED_STAGGERU_MAPPING=1`.

### 6.1 What each arm actually launches with

Required by the orchestrator steering of ~22:45, and not inferable from the env vars that were
set. `bench/gfx1201/graph_delta_args_probe.sh` runs each arm under `TENSILE_DB=0x8040`
(`Debug.cpp:72-75,102-105`) and `bench/gfx1201/graph_delta_args_parse.py` decodes
`internalArgs` — the packed word of `ContractionSolution.hpp:899-906` — offline. Eight
(shape, token) cells x five arms; the full table is `~/pt-data/graph-delta/graph_delta_args.csv`.
`[M]`

| arm | USO attribute | internalArg0 | StaggerU | strideShift | StaggerUMapping |
|---|---|---|---|---|---|
| `base` | off | `0x01200001` * | 32 | 1 * | **0** |
| `map0` | off | `0x01200001` * | 32 | 1 * | **0** |
| `map1` | off | `0x21200001` * | 32 | 1 * | **1** |
| `su0` | off | `0x01000001` * | **0** | 1 (inert without a stagger) | 0 |
| `uso1` | **on** | `0x00000001` | **0** | **0** | **0** |

\* the shipped stride shift varies by shape (0, 1 or 2 across the eight cells); the StaggerU and
mapping columns do not.

Two things fall out, and the second changes how the rest of §6 must be read.

1. **The `uso1` row is the incumbent clamp, observed.** With the mode on, all three fields come
   back 0 on every cell regardless of what the solution shipped — exactly
   `ContractionSolution.cpp:1705-1710`. So no setting of the existing attribute can produce
   option A's configuration: it needs the new mode value of §7. `[M]` confirming `[V]`
2. **`base` resolves to `StaggerUMapping=0` in all eight cells.** The heuristic picks a
   mapping-0 solution for every one of these LLM projection shapes. Therefore in §6.2 the `map0`
   arm is **a null-change control, not a rewire** — it forces the value the launch already had.
   That makes §6.2 strong evidence for the *mechanism* (map1 vs base vs su0) and **no evidence at
   all** for "the flip is free". The flip is tested separately in §6.3 on a pinned
   shipped-mapping-1 solution.

### 6.2 The mechanism, on heuristic-selected solutions

`bench/gfx1201/graph_delta_ab.sh`: 8 LLM projection shapes x {128, 512} tokens x 4 repeats = 64
cells, f16 TN, gfx1201. **36 of 64 cells are usable**; the other 28 were dropped because at least
one arm's adaptive timer did not report `converged` within the 400 ms cap (all on the larger
shapes). No cell was dropped for `cv > 20%`. Geometric means of per-cell ratios against `base`;
positive = slower than the shipped stagger. `[M]`

| tokens | cells | `su0` mean / min | `map0` mean / min | `map1` mean / min |
|---|---|---|---|---|
| 128 | 21 | **+27.35% / +26.77%** | −0.18% / +0.08% | **+29.98% / +29.62%** |
| 512 | 15 | +2.00% / +3.77% | −1.23% / −0.21% | +2.00% / +3.31% |
| **all** | 36 | **+16.10% / +16.63%** | **−0.62% / −0.04%** | **+17.49% / +17.92%** |

Noise floor through the same interleaving: median **1.23%**, p90 4.46%.

Per-cell dispersion, because parity is a claim about a distribution and not about a geomean:

| arm | min | p10 | median | p90 | max | within the floor |
|---|---|---|---|---|---|---|
| `su0` | −16.38% | −1.60% | +5.99% | +62.67% | +63.94% | 1/36 |
| `map0` | −12.55% | −3.10% | **+0.06%** | +3.47% | +5.14% | **20/36** |
| `map1` | −15.15% | −3.45% | +8.78% | +63.50% | +70.78% | 1/36 |

Worst individual shapes at 128 tokens (geomean over reps): `qwen2.5-7b-down` `su0` **+63.4%**,
`llama3-8b-gateup` **+48.5%**, `llama3-8b-kv` **+38.3%**, `llama3-8b-down` **+35.4%** — with
`map0` at +0.14%, +1.80%, −1.20% and +0.68% on the same cells.

**What this establishes.**

- **P3 — the cost of the incumbent edit.** `StaggerU=0` costs +27.4% geomean at 128 tokens and
  +16.1% overall on this band, with a worst cell at +63.9%. That replicates `su0-retune.md`
  Task 4(b) on an independent run and is larger here because this band is only 128/512 tokens,
  where the stagger is worth most. `[M]`
- **P2 — the spread, not the stagger argument, is what pays.** `map1` tracks `su0` almost
  exactly (+17.49% vs +16.10% overall; +29.98% vs +27.35% at 128 tokens) even though `map1`
  launches with `StaggerU=32`, the shipped stride shift, and the stagger fully on. Under mapping
  1 the driver is the token axis, which spans one to four macro-tiles on these shapes, so
  `S = min(SU_eff, tiles_free1)` collapses and the stagger stops spreading. **A stagger that
  cannot spread is worth exactly as little as no stagger.** This is the falsifiable half of the
  model and it holds: if the mechanism were anything other than per-macro-tile K-start
  diversity, `map1` would not behave like `su0`. `[M]`
- **P1 is NOT established by this table** — see §6.1 point 2. All it shows is that forcing
  mapping 0 where mapping 0 was already resolved changes nothing, which is a sanity check on the
  env lever rather than a result.

### 6.3 The rewire itself, on a pinned shipped-mapping-1 solution

§6.2 cannot test the flip, because the heuristic already picks mapping 0 (§6.1). This run removes
that confound by **pinning** a solution whose shipped `StaggerUMapping` is 1
(`--algo_method index`), so `base` *is* a mapping-1 launch and `map0` is a real rewire of the
driver from free1 to free0.

`bench/gfx1201/graph_delta_pick_pins.py` enumerates the admissible solutions per shape and picks,
among those with `SUM=1` and a live stagger after the device clamp, the one with the largest
predicted spread gain `S(map0)/S(map1) = min(SU_eff, tiles_free0) / min(SU_eff, tiles_free1)`.
All twelve picks are `SU32 SUM1 SUS256` solutions with a predicted gain of **x8 to x32**
(`bench/gfx1201/results/graph_delta_pins_gfx1201.csv`). `bench/gfx1201/graph_delta_pin_ab.sh`
then runs the same four arms, ABBA, 4 repeats, same cv/convergence rules.

The predictions here are **different from §6.2's**, and the report prints them as such
(`graph_delta_report.py --pin`):

- **Q1 `map0` ≤ `base`** — the flip raises the spread from `min(SU_eff, tiles_free1)` (1 or 2 on
  these shapes) to `min(SU_eff, tiles_free0)` (16 to 224), so it should never cost and may gain.
- **Q2 `base` ≈ `su0`** — a mapping-1 stagger on a token-skinny shape has `S = 1` or `2`, i.e. it
  spreads essentially nothing, so keeping it should be worth no more than removing it. This is
  the §4.3 "second inert class" tested directly.
- **Q3 `map1` ≈ `base`** — forcing the value the launch already had.

12 pinned cells x 4 repeats; **23 of 48 usable** (same convergence rule as §6.2). Noise floor
median **2.04%** — higher than §6.2's, because a pinned solution is not the one the heuristic
would have chosen and several of these kernels are short and jittery. `[M]`

| tokens | cells | `su0` | `map0` | `map1` |
|---|---|---|---|---|
| **128** | 10 | −0.82% | **−23.74%** | −0.21% |
| 512 | 13 | +0.96% | −0.82% | −0.78% |
| all | 23 | +0.18% | **−11.53%** | −0.53% |

Per shape (geomean over reps), `map0`: `llama3-8b-gateup` 128 tok **−32.3%**, `llama3-70b-q` 128
tok **−30.1%**, `llama3-8b-down` 128 tok **−20.0%**, `llama3-8b-kv` 512 tok **−12.9%**,
`llama3-8b-q` 128 tok −7.5%; and on the other side `llama3-70b-gateup` 512 tok **+17.3%** (n=1).

**Q2 confirmed, and it is the cleanest result here.** `su0` = **+0.18%** overall: switching the
stagger off costs *nothing* on these pinned solutions, even though they carry `StaggerU=32`.
`map1` agrees at −0.53%. That is the §4.3 "second inert class" measured directly — a mapping-1
stagger on a token-skinny shape has `S = 1` or `2`, so it spreads nothing and is worth nothing.
Contrast §6.2, where the same `su0` arm on mapping-0 solutions cost +16.1%. **Same parameter
value, same kernel, opposite verdict, and the graph says why before the measurement: the driver
axis.** `[M]`

**Q1 — the flip is a large gain where it adds spread, with one informative exception.** At 128
tokens, where `tiles_free1 = 1` and `tiles_free0` is 32-224, the flip takes `S` from 1 to 32 and
buys **−23.7%** geomean across all four shapes measured there. That is the rewire doing exactly
what the structure predicts. But the strict "never costs" form of Q1 **fails on one cell**:
`llama3-70b-gateup` at 512 tokens came back **+17.3%** (n=1, so a single cell).

That cell is worth more than its weight, because it is the counter-effect of §3.1 showing up
where §3.1 says it should. There the operand shared across the new driving axis is the token
matrix at `8192 x 512 x 2 B = 8 MiB`; inflating its residency window by `S = 32` gives ~256 MiB
against a 64 MiB Infinity Cache, so the reuse the spread destroys costs more than the spread
buys. The three next-largest shared footprints (`llama3-8b-down` 512 tok, `llama3-70b-q` 512 tok,
`llama3-8b-gateup` 512 tok) are the other mildly-positive or flat cells, in footprint order. But
the rule is **not clean**: `llama3-8b-down` at 128 tokens has an inflated footprint of ~112 MiB,
also past the MALL, and still gains 20.0%. So the footprint term explains the direction of the
exception without predicting it reliably.

**What this changed in the model.** The guard in `tools/graph_delta.py` protected only against
*losing* spread. The outlier shows added spread is not free either, so `options` now raises a
`MEASURE FIRST` flag (and a separate `A.rewire-mapping (measure first)` verdict) when the flip
increases `S` **and** the shared operand's inflated footprint passes the MALL — explicitly as a
flag, not a refusal, because the threshold is uncalibrated. On the 550-entry risk set it fires on
2 entries (0.4%); the other 175 flips are spread-*equal*, where the physical configuration is
unchanged and the reuse term cannot move.

**Net.** *(Corrected per pt/codex-review, `notes/uso-column-mode.md` §0: five retained repeats exceed the +2.04% floor — llama3-70b-gateup 512 +17.34, llama3-70b-q 512 +5.31, llama3-8b-down 512 +3.21/+4.63, llama3-8b-gateup 512 +4.16 — so 18 of 23, not 22 of 23, are at or below the floor; all five are 512-token repeats.)* The rewire is at or below the floor on 18 of 23 pinned repeats and worth −23.7% in the 128-token
band. The parity claim of §4.3 holds; the stronger claim "the flip never costs" does not, and
the model now says where to check.

### 6.4 Numerics: does the rewire deliver the uniformity it claims?

This is the gate the orchestrator steering of ~22:45 set: bitwise **column** equivalence on the
exact launch configuration, across strata, with row equivalence reported for the record.

`bench/gfx1201/graph_delta_axis.sh`, using the shared `rowcol_equivalence_harness` (the same
binary the `uso` session used, so the `base` rows are a replication of
`bench/gfx1201/results/uso_control.csv` rather than a fresh baseline). Four strata cells, f16 TN,
the first 20 admissible solutions enumerated per cell with `--all`. Entries are
**non-uniform / ran**; 0 is the pass. `[M]`

| cell (free0 x K x free1) | clause | `base` | `map0` | `map1` | `su0` | `uso1` |
|---|---|---|---|---|---|---|
| llama3-8b-q, 128 tok (4096x4096x128) | **column** | **16/20** | **0/20** | 16/20 | 0/20 | 0/20 |
| | row | 0/20 | 20/20 | 0/20 | 0/20 | 0/20 |
| llama3-8b-q, 512 tok (4096x4096x512) | **column** | **20/20** | **0/20** | 20/20 | 0/20 | 0/20 |
| | row | 0/20 | 20/20 | 0/20 | 0/20 | 0/20 |
| llama3-8b-q, 2048 tok (4096x4096x2048) | **column** | **20/20** | **0/20** | 20/20 | 0/20 | 0/20 |
| | row | 0/20 | 20/20 | 0/20 | 0/20 | 0/20 |
| llama3-8b-gateup, 512 tok (14336x4096x512) | **column** | **20/20** | **0/20** | 20/20 | 0/20 | 0/20 |
| | row | 0/20 | 20/20 | 0/20 | 0/20 | 0/20 |

**The gate passes.** Across all four strata, **80 of 80** enumerated solutions are column-uniform
under `map0` while the stagger is still on (`StaggerU=32` and the shipped stride shift, §6.1),
against **76 of 80 column-NON-uniform** for the shipped launch. For the record, as asked: row
equivalence does break under `map0` — 80/80 — which is the axis theorem's prediction and the
price of the trade. `map1` reproduces `base` exactly, which independently says the enumerated
solutions ship mapping 1 at these shapes even though the *heuristic's own pick* is a mapping-0
solution (§6.1 point 2).

Two details worth keeping:

- **At 128 tokens exactly 4 of 20 solutions are already column-uniform under `base`.** That is
  the §2 predictor firing: the column clause breaks only when `ceil(N/MT_N) >= 2`, and at 128
  tokens the `MT_N = 128` solutions span one macro-tile. The same 4/20 split was predicted from
  the parameter graph with no measurement (`tools/graph_delta.py check`, check 2).
- **`uso1` is column- AND row-uniform, everywhere** — the two-sided contract, delivered, at the
  cost measured in §6.2. The proposal in §7 does not change that; it adds a cheaper option beside
  it.

---

## 7. The proposed change, and what it would take

**No library code is changed in this session** (the session rules confine commits to
`polymorphic-tensile/` unless the spec says otherwise). This is the proposal the result implies,
stated precisely enough to be costed.

The edit is on the host, in one function. `calculateAutoStaggerU()` currently ends with an
unconditional three-way clamp when the mode is on (`ContractionSolution.cpp:1705-1710`). An
**axis-aware** mode would instead:

1. Extend `HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT` (`hipblaslt.h:442`, currently
   `-1/0/1`) with two values meaning *rows only* and *columns only*. The existing `1` keeps its
   present two-sided meaning, so nothing already written changes behaviour.
2. For *columns only*, set `staggerUMapping := 0` and leave `StaggerU` and the stride shift
   alone; for *rows only*, set `staggerUMapping := 1`. Never leave the mapping at 2, 3 or 4:
   `wgSerial` (3) varies along both free axes and so breaks both, and 4 is the debug mode. This
   must stay below the `TENSILE_FIXED_STAGGERU*` overrides for the same reason the existing clamp
   does (`:1700-1704`).
3. Make the gate's `ResolvedStaggerU` clause (`ContractionSolution.cpp:7334-7342`) axis-aware:
   under a one-axis mode it should refuse a resolved mapping that indexes the requested axis
   rather than any non-zero stagger. The `CompiledInStaggerU` clause for handwritten kernels
   (`:7360-7366`) must stay unconditional, since a baked-in stagger's mapping is not knowable.
4. Extend `clients/tests/src/row_uniformity_gtest.cpp` with the one-axis cases. The suite already
   asserts the mapping/axis correspondence at `:3835`, so the cases are an extension of an
   existing fixture rather than new machinery.

A fifth point is a **guard, not a correctness requirement**: when the safe mapping's axis spans
fewer macro-tiles than the shipped driver's, the spread falls (§4.3) and the mode should fall back
to the full clamp rather than pay for a stagger that no longer spreads. On the benchset that is
0.9% of entries with the token axis critical (§5).

Nothing in the above regenerates a kernel, changes a solution record, or alters a logic YAML.

**Upstream has been here before.** The comment immediately above the clamp reads: "Uniform
summation order runs only with StaggerU off: mapping, stagger and stride shift are all forced to
0 (**this includes StaggerUMapping=1, which previously was allowed**)"
(`ContractionSolution.cpp:1696-1698`). So a one-axis launch was once admitted under the mode and
was tightened out of it — correctly, because the published contract is two-sided and a mode that
silently delivered only one half would be unsound. The proposal above is therefore not a request
to re-loosen the default; it is a request to make the stricter default *opt-out* through an
explicit, named one-axis value, so a caller that genuinely needs one axis can say so and keep the
performance. `[V]`

The axis correspondence is also already stated in upstream's own test comment: "Mapping 1
staggers by the N tile index, which keeps rows uniform but not columns"
(`clients/tests/src/row_uniformity_gtest.cpp:3833-3835`). `[V]`

### What this does not settle

- **Option B is still unmeasured, and the attempt to measure it failed.**
  `bench/gfx1201/graph_delta_optionb.py` was written to pair, within one shape's admissible set,
  a `GSU=1` incumbent with a same-macro-tile `GSU != 1, GSUC=0` candidate and A/B them with the
  stagger off. It ran (`bench/gfx1201/results/graph_delta_optionb_gfx1201.csv`, 3 shapes x 4
  repeats) and returned `gsuB` at −7.9% / +92.4% / +3.5% on gateup / kv / q at 128 tokens.
  **Those numbers do not measure option B** and should not be quoted as if they did, for two
  reasons found on inspection of the picked pairs:
  1. **The pairing was too loose.** "Same macro-tile, different GSU" does not mean "same kernel
     with GSU changed". The picked candidates also differ in `MIWT`, `StoreVectorWidth`, `CLR`,
     `EPS` and `PGR` — e.g. for `llama3-8b-kv` the incumbent is `MIWT2_2 SVW1 CLR0 PGR2` and the
     candidate `MIWT1_4 SVW8 CLR1 PGR1`. That is a different kernel, i.e. the substitution this
     project rejects, not a same-kernel GSU edit. The +92% is almost certainly that difference.
  2. **The candidates carry `GlobalSplitU=-1` (auto).** Their GSU resolves at runtime through
     `calculateAutoGSU` (`ContractionSolution.cpp:1732+`), whose `GSULimit1 = numCUs / numWGs`
     is 1 whenever the shape already fills the machine — which these do. Probed afterwards with
     `TENSILE_AUTO_GSU_ALGO=1`, which makes the library print the resolved value (`:1805-1807`):
     solution 10414 at 128 and 512 tokens and solution 10521 at 128 tokens all resolve to
     **`autoGSU is calculated: 1`**. So **no split-K occurred in the `gsuB` arm at all**, on any
     cell. The run measured a kernel swap at GSU 1, and nothing else. `[M]`

  **Doing it properly needs a build.** The clean experiment is one device library with a single
  solution regenerated at `GlobalSplitU = g > 1`, `GlobalSplitUCoalesced = 0`,
  `GlobalSplitUAlgorithm = MultipleBuffer`, everything else held — then `base` / `su0` / `gsuB`
  on the same binary, with `TENSILE_AUTO_GSU_ALGO=1` recording the resolved GSU per arm so the
  "did a split happen" question is never again left open. Note the probe above also says
  something useful about the shapes: on the LLM projections the machine is already full, so
  auto-GSU will never introduce a split on its own — option B has to be a deliberate
  solution-level choice, it is not something the existing heuristic can be nudged into.
  Until that build is done, §5's "both axes" column is a **structural claim with no performance
  evidence**, and the derivation that GSU/GSUC=0 is the only two-sided-safe spread source stands
  on the source reading alone.
- **The channel geometry is unknown** (§1.4). Every sign here is independent of it; no magnitude
  here is derived from it. A calibrated magnitude model would need RDNA4 channel geometry plus
  performance counters, and this WSL box can read neither.
- **The reuse term is a trend, not a calibration.** `check 5` finds 2 of 3 click doublings raise
  the cost in the reuse-dominated regime; `shift 3` does not follow. The term explains why the
  stagger's net sign flips between regimes; it does not predict by how much. §6.3's +17.3%
  outlier is the same gap seen from the other side: the term says which cells to suspect and the
  model now flags them (`MEASURE FIRST`), but a footprint threshold alone misclassifies at least
  one cell (`llama3-8b-down` at 128 tokens, ~112 MiB inflated, still a 20% gain). **Anyone
  applying option A where it ADDS spread should measure that cell rather than trust the
  prediction.** Where it leaves the spread unchanged — 175 of 177 flips on the risk set — there
  is nothing for the reuse term to move.
- **Breadth.** The hardware validation is f16 TN LLM projections at 128 and 512 tokens on one
  part. The axis theorem is layout- and dtype-independent by construction (it is about which
  index drives an offset), but the *performance* parity claim is measured only in the band where
  the stagger is worth something. Outside that band — large square shapes, long K — the stagger
  is a cost and the honest answer there remains `StaggerU=0`, which is free on both axes.
- **Batched GEMMs** are untouched: origami refuses to stagger when `batch != 1`
  (`origami.cpp:678`), and `StaggerUMapping=2` would break a batch axis the contract does not
  speak about. Out of scope here.
- **The 13,406 "risky" entries** named in the spec's starting point are low-occupancy/transition
  entries. The model in §4.3 reclassifies that risk: what matters is whether the *driving axis*
  spans macro-tiles, not occupancy. That reclassification is applied in §5 but has not been
  cross-tabulated against the earlier 13,406 set entry by entry.

---

## 8. The substitution baseline, for comparison only

Phase 3 (`notes/graph-edit-procedure.md` §6.4 V2) answered the same loss by choosing *different*
solutions: a diversified shortlist plus an incumbent guard reached **+5.35% against shipped** on
the worst small-batch set. That is a different deliverable and, per `notes/decisions.md`
(2026-12-15 22:16), a rejected one — it changes which kernel runs. It is reported here only as the
number the same-kernel result should be compared against: option A's target is parity with the
StaggerU-on baseline, which is a stronger claim than +5.35% against shipped. `[M]`

---

## 10. Scorecard

What was predicted from the graph before measuring, and what the hardware said.

| # | Prediction, from structure | Verdict |
|---|---|---|
| 1 | The kernel has exactly two per-workgroup K-start offset sources, and only StaggerU's driver is a free index | **confirmed by source** (§1.3), nothing else writes a workgroup-dependent term into `tileStart` |
| 2 | `StaggerU=0` costs most in the token-skinny band | **confirmed**, +27.4% at 128 tokens, +16.1% overall, worst cell +63.9% (§6.2) |
| 3 | A stagger aimed at an axis spanning few macro-tiles is worth nothing — `map1 ≈ su0` | **confirmed**, +17.5% vs +16.1% (§6.2); and on pinned mapping-1 solutions `su0` = +0.18%, i.e. exactly nothing (§6.3) |
| 4 | Aiming the driver at the other free axis keeps column (token) uniformity with the stagger on | **confirmed**, 80/80 solutions across 4 strata, against 76/80 non-uniform shipped (§6.4) |
| 5 | The one-axis configuration is unreachable through the shipped USO attribute | **confirmed**, the `uso1` arm launches all three stagger fields at 0 (§6.1) |
| 6 | The column clause breaks iff mapping 1 and `ceil(N/MT_N) ≥ 2` | **confirmed again**, the 4-of-20 split at 128 tokens predicted with no measurement (§6.4) |
| 7 | Flipping the driver never costs where it keeps or adds spread | **partly falsified**: at or below the +2.04% floor on 18 of 23 pinned repeats (corrected from 22/23, `notes/uso-column-mode.md` §0) and −23.7% at 128 tokens, but +17.3% on one cell where added spread passed the MALL. The model now flags that case instead of claiming it (§6.3) |
| 8 | GSU with `GlobalSplitUCoalesced=0` is the only two-sided-safe spread source | **derived, not measured.** The attempt failed as a controlled test and the probe shows no split-K ever occurred (§7) |

Six of eight hold, one is partly falsified in a way that improved the model, and one is unmeasured
and labelled as such.

---

## 9. Reproducing

```bash
# the model: mechanism node, offset sources, edges, constants (free)
polymorphic-tensile/tools/graph_delta.py mechanism
polymorphic-tensile/tools/graph_delta.py emit-graph

# offline checks against data recorded before this session (free)
polymorphic-tensile/tools/graph_delta.py check

# the population and the deliverable CSV (free)
polymorphic-tensile/tools/graph_delta.py options \
    --entries polymorphic-tensile/data/benchset_gfx1201.csv \
    --critical-axis col \
    --out polymorphic-tensile/data/graph_delta_samekernel_gfx1201.csv

# hardware: perf A/B, resumable, short lock holds (-b caps cells per invocation)
polymorphic-tensile/orchestration/gpu-lock.sh \
    polymorphic-tensile/bench/gfx1201/graph_delta_ab.sh -b 8
polymorphic-tensile/bench/gfx1201/graph_delta_report.py \
    ~/pt-data/graph-delta/graph_delta_ab.csv --out <summary.csv>

# hardware: the numerics gate -- does map0 restore column uniformity with the stagger still on,
# across strata, with a uso1 arm for the record
polymorphic-tensile/orchestration/gpu-lock.sh \
    polymorphic-tensile/bench/gfx1201/graph_delta_axis.sh

# hardware: the exact runtime args every arm launches with (then decode offline)
polymorphic-tensile/orchestration/gpu-lock.sh \
    polymorphic-tensile/bench/gfx1201/graph_delta_args_probe.sh
polymorphic-tensile/bench/gfx1201/graph_delta_args_parse.py \
    ~/pt-data/graph-delta/graph_delta_args.raw.log --out <args.csv>

# hardware: the rewire itself, on pinned shipped-StaggerUMapping=1 solutions
polymorphic-tensile/orchestration/gpu-lock.sh \
    polymorphic-tensile/bench/gfx1201/graph_delta_pick_pins.py --out <pins.csv>
polymorphic-tensile/orchestration/gpu-lock.sh \
    polymorphic-tensile/bench/gfx1201/graph_delta_pin_ab.sh -j <pins.csv> -r 4
polymorphic-tensile/bench/gfx1201/graph_delta_report.py <pin_ab.csv> --pin

# hardware: option B, split-K with GlobalSplitUCoalesced=0 as the two-sided-safe spread source
polymorphic-tensile/orchestration/gpu-lock.sh \
    polymorphic-tensile/bench/gfx1201/graph_delta_optionb.py --out <optionb.csv> --tokens 128
```

Committed result tables live in `bench/gfx1201/results/graph_delta_*.csv`; the raw per-launch
logs are kept out of git under `~/pt-data/graph-delta/`.

# Fixed-order workgroup-to-weight-tile remap on gfx1201

**Hypothesis, before validation.** Give successive weight tiles different *physical* start
addresses instead of giving their dot products different *logical* starts. For the four
launches below this reproduces every staggered A read modulo 4096 bytes without changing
the order of a single multiply. It does not reproduce the B phases. It requires a packed
weight buffer; it is **not** a transparent change for an ordinary dense pointer.

Scope: FP16 inputs and output, FP32 accumulation, TN, one batch, no bias or other epilogue,
alpha 1, beta 0. `M` counts weight rows, `N` tokens and `K` products per dot. Evidence:
`[V]` source or artifact, `[D]` deduction, `[H]` model assumption, `[M]` measurement.
Paths `TL/` and `LT/` below mean `projects/hipblaslt/tensilelite/` and `projects/hipblaslt/`
at `5219c8286c3`; `gen/` is `TL/tensilelite/`. Script paths are relative to
`polymorphic-tensile/tools/codex_remap/`.

## Why a launch permutation alone cannot do it

* [V] The host divides the free dimensions by macro-tile sizes, rounding up. It scales the
  grid by the split count and can flatten it for the internal argument format
  (`TL/src/ContractionSolution.cpp:2201-2245,2332-2384`). For this unsplit, unclustered
  grid let `X=ceil(M/Tm)`, `Y=ceil(N/Tn)`, and number tiles first along M: `s=u+X*v`.
  The generator handles split assignment before choosing a space-filling curve or the
  ordinary workgroup permutation (`gen/KernelWriterAssembly.py:5055-5071`). For positive
  `WorkGroupMapping=w>1`, set `b=floor(v/w)*w`, `h=min(w,Y-b)`, `r=u+(v-b)*X`.
  The mapped tile is `(x,y)=(floor(r/h), b+r%h)`; this is a bijection even on a short
  last band. Negative WGM exchanges the axes and 0/1 bypass this device permutation
  (`gen/Components/WorkGroupMappingAlgos.py:345-445`); the host may first replace 0
  or apply an override (`TL/src/ContractionSolution.cpp:1550-1583`). Here `w=8`, `Y=1` or 2.
* [V] For contiguous K, the A buffer descriptor starts from the mapped M tile times
  its height and row stride. B uses the N tile. The code computes the remaining extent
  before adding the byte offset (`gen/KernelWriterAssembly.py:6324-6362,6422-6449,6494-6505,6579-6603,6657-6672`).
  The stagger then rotates **both** streams (`gen/KernelWriter.py:3192,3564-3575`). With
  `GSU=1`, step `D=DepthU`, shift `d`, halving `U` until `U*2^d <= floor(K/D)` gives the
  effective click count. Mapping 0 starts at `(x & (U-1))*2^d` steps when active. Mapping 1
  uses `y`, 2 uses the batch coordinate and 3 combines the coordinates into a serial index
  (`gen/KernelWriterAssembly.py:8487-8562,8589-8640,15340-15391`). The shift is derived,
  not a byte stride passed verbatim (`gen/SolutionStructs/Solution.py:5531-5548`).
* [V] Uniform summation order (USO) promises both row and column equivalence
  (`LT/library/include/hipblaslt/hipblaslt.h:442`). It zeros the three stagger fields
  **after** overrides, and separately excludes order-dependent split accumulation
  (`TL/src/ContractionSolution.cpp:1683-1710,7315-7335`; packing:
  `TL/include/Tensile/ContractionSolution.hpp:900-905`). A fixed nonzero rotation can be
  repeatable on relaunch while still violating an axis. Comparing different token counts
  for numerical identity is not the test.

[D] If a placement function uses only address modulo `P`, and `P | 2K`, every dense
FP16 row starts at the same residue relative to its operand base. At the same K phase,
permuting whole tiles, changing the swizzle or shifting every workgroup by one common
offset cannot increase the number of residues. This holds for **any** resident subset.
Timing, overlap and cache reuse can still change. Neither a channel count nor absence of
high-bit hashing follows from this proof. The 256-byte channel example in
`gen/Common/ValidParameters.py:743-782` names older GPUs, not gfx1201.

## Add node: `PanelPitchA`

```
USO -> (SU, mapping, shift) = (0,0,0)  -cuts-> logical K rotation
WGM -> mapped x ----------------------+
Tm, K, bytes, panel gap -> PanelPitchA -> A descriptor base -> physical read phases -> contention
                                  +----> packed weight layout -> storage / conversion cost
N, prefetch, occupancy, K depth -------------------------------> exposed service time
```

[D] Add `G=256` **bytes per M tile**, not per row. This is the incumbent click
`2*D*2^d`, not a tuned value. Workgroup `(x,y)` owns the same output tile as before, but
maps to physical weight panel `x*(2*K*Tm+G)`. The packer stores logical `A[i,k]` at byte
`2*(i*K+k)+G*floor(i/Tm)`. This preserves contiguous, aligned rows *within* a tile. No
padding is needed after the last tile. At fixed `x`, all rows in the tile gain exactly
the same displacement. Thus one shift and a carry-propagating add to the strided A
descriptor suffice, using the existing `stmp` temporary (`panels.py:stage`;
`gen/KernelWriterAssembly.py:6314-6322,6657-6664`). The logical extent and K increments
stay unchanged. For these full tiles, no valid read crosses a gap. The largest shifted
term is `223*256` bytes, and the adjusted address is added in 64 bits.

[D] For every output `(i,j)` and every K step the addressed A element is the original
`A[i,k]`, paired with the original `B[k,j]`. Neither the workgroup's arithmetic nor the
assignment of products to accumulators changes from USO. Identical rows therefore see
identical ordered products, as do identical columns, subject to the same USO premises.
This proves more than single-axis preservation: **for arbitrary finite inputs the target
is bitwise equality to that same dense USO kernel**, not to its staggered run.

[D] At logical byte position `z` within a row the staggered A phase is
`(z+(x%32)*G) % (2*K)`. The new A phase is `z+x*G`. These are congruent for every
`P` dividing both `32*G` and `2*K`. The identity survives wrap, vector offsets and any
co-resident subset. It applies to the address stream, not necessarily the issue times.
The activation B is shared across x; preserving a different B phase per x would require
replication, a different schedule or an additional mechanism. No such cost is hidden here.

[V] `pt/graph-delta` at `7eda4f8f55a`, `polymorphic-tensile/notes/graph-delta.md` §§2,4,6,7
and `data/graph_delta_samekernel_gfx1201.csv`, considers a mapping rewire (A) that protects
only one axis, and interleaved split-K (B, `GlobalSplitUCoalesced=0`) with an ordered
reduction. Its B probe did not actually split. This experiment changes **neither** driver
nor reduction; the new edge ends at physical placement, not logical `K_START_SPREAD`.
Changing the dense leading dimension is another layout change, but a per-row pitch need
not reproduce the per-tile residues and costs padding in every row. No alternative kernel,
Origami score or tuning search enters this design.

## Pre-measurement predictions

[V] `panels.py:CASES,solutions` checks symbol fingerprints and launch fields against
the filtered library. Full-library indices come from `bench/gfx1201/solution_summary_gfx1201.csv`;
the symbol references for query and gate come from `pt/graph-delta`'s
`bench/gfx1201/results/graph_delta_args_gfx1201.csv` (base rows); down shares query's
index. Indices change with filtering. These are **four problems on three incumbents**,
not multiple proposed solutions per problem. All have `U=32`, mapping 0, two prefetch
stages, `GSU=1`, WGM 8. `panels.py:model` verifies the congruence at every step.

[H] Use a deliberately falsifiable *startup-service* model. `4096` is the greatest
common divisor of `32*G`, `2*4096` and `2*14336`, not a measured hardware period. Count
`4096/256=16` independent address classes as a scenario. For a contiguous launch cohort of
64 workgroups (one per compute unit, CU; also show two per CU), count unique A tiles `R`,
unique B tiles `S`, and `L` workgroups. The 64-CU input is from `pt/graph-delta` §1.4.
These are residency scenarios, not a claim of synchronous scheduling. Count each panel
once within a cohort. Define `A=R*Tm*K`, `B=S*Tn*K`, `Dout=L*Tm*Tn` in FP16 elements.
If the busiest A class has `h` panels with stagger, it has `R` without. Charge the ratio
`R/h` on just the initial two prefetch steps of `I=K/DepthU`; assume later steps dephase
and the small shared B is served without another bottleneck. The fractional time penalty is
`e = sum(A * (2/I) * (R/h-1)) / sum(A+B+Dout)`. Predict `off/on=1+e`,
`panel/on=1` and `panel/off=1/(1+e)`. The equality neglects three prologue instructions,
packing, changes in cache locality and timing. This is a point model, not a bound.

|case M×N×K|full → scoped index|tile Tm×Tn×DepthU|tiles/CU; steps|off/on % (1; 2 WG/CU)|panel/off % (1 WG/CU)|
|---|---|---|---|---|---|
|q128 4096×128×4096|10613 → 739|64×64×64|2; 64|+42.86; +44.12|−30.00|
|down128 4096×128×14336|10613 → 739|64×64×64|2; 224|+12.50; +12.88|−11.11|
|gate128 14336×128×4096|10475 → 601|64×128×64|3.5; 64|+43.93; +44.68|−30.52|
|gate512 14336×512×4096|10658 → 784|256×256×32|1.75; 128|+17.35; +17.50|−14.79|

[H] In all four cases A covers 16 classes per modeled cohort on and remapped versus
one off. If the working set is already cache-resident or compute hides all the excess,
the model instead has zero exposed penalty. If only one distinct A panel is resident,
`R=h=1`. More depth dilutes the two-step term, more concurrent distinct panels can
increase `R/h` up to the class count, and a short final cohort must be counted separately.
For loops too short to sustain 32 clicks, nonaligned K, split or partial tiles the
prototype makes no prediction. No result below is to be generalized to those regimes.

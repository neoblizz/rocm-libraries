# Fixed-order workgroup-to-weight-tile remap on gfx1201

**Result.** The same three incumbents passed both axes and matched dense USO bit for
bit. Skewing the physical weight panels cut median time by **3.31–37.39% versus dense
USO** in four targeted cases. **Parity with stagger-on did not hold everywhere.** A
longer paired check resolved a 1.14% loss on gate128; q128 remained noisy. This is
a scratch prototype for prepacked weights, not a change to the shipped kernels.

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
  The XCC remap is inactive at XCC 1 (`gen/Components/WorkGroupMappingAlgos.py:289-295`).
  The generator unpacks `u=s%X`, `v=floor(s/X)` for one batch, then handles split assignment
  before choosing a space-filling curve or the ordinary workgroup permutation
  (`gen/KernelWriterAssembly.py:3823-3858,4533-4553,4842,5055-5071`). For positive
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
  uses `y`; 3 combines the coordinates into a serial index. Mapping 2 selects `WorkGroup2`
  only when `len(IndicesBatch)>2`; here it falls through to the constant `-1` like mapping 4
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
Consecutive A panels visit `P/gcd(P,G)` classes before repeating, versus one for dense USO.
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
WGM affects the counts through cohort membership. At fixed logical byte, vector width,
prefetch distance, LDS use and occupancy alone add **zero** distinct dense start residues.
They can affect co-issue and latency hiding. In this model, with counts held fixed,
the exposed fraction scales as `prefetch * DepthU / K`; no independent time coefficient
for vector width or LDS is identified. A genuine split changes the reduction graph.
For loops too short to sustain 32 clicks, nonaligned K, split or partial tiles the
prototype makes no prediction. No result below is to be generalized to those regimes.

## CPU gate and test protocol

[V] Targeted phase 1 only. `build.sh:1-43` follows [baseline-gfx1201.md](baseline-gfx1201.md) with
the five `gfx1201/*/*Alik_Bljk_HHS*` logic files, keeping assembly comments and temporaries.
BLIS was unavailable, so this used system BLAS/LAPACK and `HIPBLASLT_ENABLE_BLIS=OFF`.
The configure log recorded revision `0bb50977779.dirty`; that commit, `5219c8286c3`
and the generator checkpoint `b020c86a9d0` all have hipBLASLt tree `f4e5aaf1224`.
The unmodified CMake wheel and its private copy use the same locally rebuilt native
rocisa binding (StinkyTofu linked in); no change to a native pass. `panels.py:stage`
injects the three instructions **only for the three full symbols** in a scratch copy
of the generator. No change to the product tree or solution tuning. The two controls
share the dense code object: USO changes launch bits, not generated assembly. Loading
the private library with a dense buffer would be unsafe. It has no public layout tag;
use only the matching packer and the four whitelisted problems.

[M] `panels.py:check` compared 732 `.s` files in each of `release/Tensile`, `control`,
`panel` under `~/pt-build/codex-remap`. Normalization: only `label_[A-Za-z0-9_]+` by
first appearance. Zero differences on regeneration, including a byte comparison of the
unbundled target library. Exactly **3** files changed with the edit, only by insertion
after `SRD base = Address+ tileStart1` for A. The emitted diff in each is:

```diff
+s_lshl_b32 s16, s[sgprWorkGroup0], 8
+s_wait_alu depctr_sa_sdst(0) // SGPR read hazard
+s_delay_alu instid0(SALU_CYCLE_1)
+s_add_u32 s[sgprSrdA+0], s[sgprSrdA+0], s16
+s_addc_u32 s[sgprSrdA+1], s[sgprSrdA+1], 0
```

The generator also emitted two dependency instructions; the prologue cost omitted in
the model is five instructions per wave, not three issued back-to-back. No change
to the K loop, register counts, shared-memory size or stores. Linked candidate payload
differs. Pattern check skipped (`HARNESS_DB` unset).

[V] `client.cpp:run` follows the two independent input constructions in
`bench/gfx1201/rowcol_equivalence_harness.cpp:205-239`, compares FP16 representations
directly (including signed zeros), and refuses an unexpected winner, symbol or workspace.
It uses the real USO descriptor, not a stagger override. All arms allocate the same
sizes and align A, B and D to 8192 bytes; panel gaps and initial output are poisoned.
`experiment.py:verify` saves output for direct byte comparison of **all** elements to
the unstaggered dense launch, including non-replicated random matrices. A separate
integer test uses ±1 weights and activation columns with nine repeating signs. The CPU
groups each row by `k % 9` and forms all reference dot products exactly: all partials
are integers of magnitude ≤14336, so FP32 can represent them exactly. This dedicated
client validates the private layout, which the stock dense client cannot supply.

[V] `run.sh:1-28` takes the shared lock per case, checks `rocm-smi`, the project busy check
and open device handles. `experiment.py:bench,report` uses all six orders of the same
three arms, each immediately reversed: every pair occurs in ABBA or BAAB order.
Three waiting clients take turns; only one submits work at a time. Each slot has a
50 ms gap, 24 warmups and 96 launches timed as one HIP event interval, without copies,
validation or argument logging. One arm's repeat time is the average of its two slots.
Report the arithmetic mean of the six paired percentage changes and their sample
standard deviation (SD), **not** the standard error. Duplicate noise is the sample SD
of `100*log(first/second)/sqrt(2)` per arm; retain all observations. Treat a contrast
smaller than one paired SD as unresolved, not proof of parity. For deployment, every
case must pass both axes **and** show no material loss versus on. No packing time is
included: this is a test of repeated use of already laid-out weights.

## Exact-launch validation [M]

Local RX 9070 XT, gfx1201, WSL, Ubuntu **24.04.2** (`/etc/os-release`, not the
22.04 in the session brief), ROCm 7.2.0. `hipRuntimeGetVersion` and
`hipDriverGetVersion` both returned 70226015. Reported maximum core clock 2520 MHz;
clocks not pinned, no driver telemetry via `rocm-smi` here. `rocminfo` reports 64 CUs
and wave size 32. Both HIP multiprocessor queries report **32**, including the physical
attribute used by `TL/src/hip/HipHardware.cpp:119-130`. I corrected the client guard,
not the precommitted model. The 64-wide cohort is a hypothesis, not an observed dispatch.

`run.sh verify` on December 16, 2026: four inputs per arm per shape. `TENSILE_DB=0x8040`
logged the packed words (`TL/src/ContractionSolution.cpp:2002-2028,2061-2080,2142-2153`).
All 48 launches had the expected tile count, A and B strides of K, `internalArgs1=0x08010008`
(group field 32, XCC 1, WGM 8), and no workspace. `internalArgs` was `0x01200001` on
except `0x02200001` for gate512; off and panel used `0x00000001` (USO on, GSU 1, all
stagger fields zero). `client.cpp:run` checked that the heuristic returned the expected
index and full kernel name in **each** arm; no forced substitute. `llvm-objdump` on the
unbundled code confirmed one `s_lshl_b32 s16, s2, 8` at each target's modified prologue,
none in those dense prologues. The private root must point directly at `library/gfx1201`
(`LT/library/src/amd_detail/rocblaslt/src/tensile_host.cpp:3444-3505`).

Counts are **elements** unequal to the first row or column in the respective replicated
test, not counts of distinct vectors. The last column compares every output bit in all
four fills, not just the replicated inputs (`experiment.py:verify`).

|case|grid workgroups|on row / col|off row / col|panel row / col|unequal panel vs off / compared|
|---|---:|---:|---:|---:|---:|
|q128|128|3840 / 0|0 / 0|0 / 0|0 / 2,097,152|
|down128|128|14208 / 0|0 / 0|0 / 0|0 / 2,097,152|
|gate128|224|13440 / 0|0 / 0|0 / 0|0 / 7,340,032|
|gate512|112|60160 / 0|0 / 0|0 / 0|0 / 29,360,128|

Every integer test passed the full CPU reference. The panel arm matched dense USO on
40,894,464 FP16 outputs. The row failure with stagger on is a positive control for
order sensitivity. It is **not** evidence of run-to-run randomness.

## Timing [M]

Targeted phase 1, `run.sh bench`, December 16, 2026, 00:01–00:02 PST. Product source
`5219c8286c3`, scratch generator `b020c86a9d0`, validation and timing client
`b6b06ab0da2`; same device, runtime, clocks and pattern check as above. Times in µs
(mean ± run-to-run SD). Percentages are **latency changes**, negative is faster, SD
in percentage points. `on` = incumbent; `off` = USO; `panel` = USO plus placement edit.

|case|on µs|off µs|panel µs|off/on %|panel/on %|panel/off %|
|---|---:|---:|---:|---:|---:|---:|
|q128|45.38 ± 3.15|70.15 ± 3.10|45.08 ± 1.86|+55.43 ± 15.60|−0.35 ± 6.31|−35.53 ± 5.75|
|down128|248.59 ± 1.23|384.08 ± 143.13|247.27 ± 3.22|+54.43 ± 57.21|−0.53 ± 1.40|−30.57 ± 16.29|
|gate128|220.04 ± 10.51|319.25 ± 1.59|217.00 ± 0.69|+45.35 ± 6.61|−1.20 ± 4.68|−32.03 ± 0.36|
|gate512|507.13 ± 10.85|518.89 ± 2.89|501.02 ± 1.37|+2.36 ± 2.33|−1.17 ± 2.01|−3.44 ± 0.53|

|case|duplicate noise % on / off / panel|median off/on %|median panel/on %|median panel/off %|
|---|---:|---:|---:|---:|
|q128|8.12 / 1.10 / 3.07|+54.40|+1.61|−37.39|
|down128|0.93 / 33.15 / 1.97|+31.50|−1.04|−24.64|
|gate128|6.66 / 0.68 / 0.22|+48.21|+0.99|−31.94|
|gate512|2.51 / 0.45 / 0.31|+3.20|−0.30|−3.31|

Every panel/off pair of block means favored the edit (24/24). An off slot at 1026.62 µs
in down128 block 4 inflated its mean; the other eleven were 320–330 µs. The panel/on
mean changes were smaller than one paired SD for every problem, but means and medians
disagree in sign on q128 and gate128. In particular, one 267.99 µs on slot in gate128
influences the result. Do **not** infer a win over the incumbent from the negative means.

**Precision check specified before a second measurement.** Repeat only the two ambiguous
panel/on comparisons (paired SD >4 points and opposite signs of mean and median):
q128 and gate128, **no** parameter, binary, alignment or data changes. Use six alternating
ABBA/BAAB blocks, 384 instead of 96 launches per slot. Keep all original blocks and report
this check separately. The prediction remains 0% for both.

`run.sh confirm` [M], same binaries and environment, protocol `69031f0c1c4`, December
16 at 00:05 PST. Six blocks per problem, 24 warmups per slot, validation disabled;
all 192 primary and confirmation slot means are in `../data/codex_remap_gfx1201.csv`.

|case|on µs ± SD|panel µs ± SD|duplicate SD % on / panel|panel/on % ± SD|median %|
|---|---:|---:|---:|---:|---:|
|q128|46.11 ± 7.44|45.37 ± 2.37|14.19 / 1.54|−0.43 ± 8.69|+3.29|
|gate128|214.24 ± 0.05|216.67 ± 1.05|0.04 / 0.92|+1.14 ± 0.48|+0.95|

**Verdict on the placement edit.** Gate128 was slower in all six longer pairs; the
mean loss exceeds one paired SD. Q128 was slower in five of six, and the last on pair
contains a 75.881 µs slot. More iterations did not cure the noise there. Gate512 and
down128 were within noise in the original comparison. The placement edit alone fails
the no-regression goal. The table reports a comparison, not a claim of equivalence.

**Where the model failed.** Predicting a material loss without placement and most of
it recovered at 128 tokens worked directionally. The startup-only cost model undercalled
down128 (+12.50% predicted vs +31.50% median for off/on), and overcalled gate512
(+17.35 vs +3.20%). A long K stream need not lose coherence after two steps, and larger
tiles can hide traffic with arithmetic [H]. The 0% prediction for panel/on misses at
least gate128. Matching A residues does not match B phases, the cache working set,
issue timing, or necessarily actual DRAM channels. No performance counters measured them.
These are reasons to reject a universal time prediction, not to fit a new channel count.

## What remains open

**Do not deploy this as a dense replacement.** [D] The extra storage is `(X-1)*256`
bytes, 0.012–0.049% of dense A here (`client.cpp:run`, `panels.py:CASES`). This excludes
any retained dense copy. Even the same gate weights need incompatible layouts: `Tm=64`
for gate128 versus 256 for gate512. A single copy with gaps every 64 rows would require
intra-tile address adjustments in the 256-row kernel, not just the descriptor edit.
A real implementation needs an explicit layout tag, matching packer, dispatch guards
and a lifetime/invalidation policy. Against dense USO, reuse pays for a separate pack
only if `uses > pack_time / (time_off - time_panel)` with positive savings. Packing was
not timed. Against stagger-on, gate128 already loses **before** packing.

**Would specializing away the wrap recover the remaining loss?** [V] USO clamps runtime
bits, not `staggerUCode` in the generator (`gen/KernelWriter.py:8547-8569`). With these
zeroed arguments the wrap targets are 2, or 1 for the direct-to-register operand; the
steady loop runs only while its counter exceeds 2. It still emits a comparison and two
selects per operand per step (`gen/KernelWriterAssembly.py:8690-8710,15333-15354,15394-15406`).
`panels.py:loop_counts` counts from `label_LoopBeginL` through the back edge in the
generated `panel/build_tmp/PANEL/assembly/` files. Scalar counts include waits and delays.

|assembly file and lines|steps per body|scalar / all instructions|wrap compares + selects per body|
|---|---:|---:|---:|
|`*O1nEbg*.s:2110-2476` (q128, down128)|2|112 / 196|12|
|`*w0K2Jw*.s:2178-2666` (gate128)|2|128 / 260|12|
|`*HyA0Bd*.s:2195-2403` (gate512)|1|46 / 102|6|

[D] This is `6*(I-2)` redundant steady-loop instructions per wave, not a latency estimate
or a license to delete the drain or tail correction. [H] If a fraction `f` of gate128's
time scaled with steady-loop instruction count, deleting just those instructions would
save `f*12/260` of panel time. Closing +1.14% requires `f >= (1-1/1.0114)*260/12 ≈ 24%`.
The scalar work is interleaved with matrix and memory operations; neither the assembly
nor these timings identify `f`. No further GPU trial or gain is claimed for this separate
remove-node edit.

## Reproduce

From the repo root with Python 3 and `msgpack`, replay the derivation and all recorded
block statistics without a build or GPU (`panels.py:predict`, `experiment.py:blocks,report`):

```bash
tools=polymorphic-tensile/tools/codex_remap
python3 -B "$tools/panels.py" predict
python3 -B "$tools/experiment.py" report --recorded
```

For a new run use the local build prerequisites in [baseline-gfx1201.md](baseline-gfx1201.md)
and fresh `~/pt-build/codex-remap` and `~/pt-data/codex-remap` directories. Keep existing
runs separate: `experiment.py:bench` refuses to replace timing files and requires a
verification stamp for the current binaries. Never export the private library path to
other clients. `run.sh:1-28` acquires `orchestration/gpu-lock.sh` internally per case.

```bash
tools=polymorphic-tensile/tools/codex_remap
"$tools/build.sh"
"$tools/client.sh"
python3 -B "$tools/panels.py" check
"$tools/run.sh" verify
"$tools/run.sh" bench
"$tools/run.sh" confirm
python3 -B "$tools/experiment.py" report
```

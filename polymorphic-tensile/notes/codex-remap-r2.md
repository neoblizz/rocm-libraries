# Two-axis USO on gfx1201: the last percent and the cost of packing

**Result [M].** Keep activations dense. Padding their pitch made gate128 slower.
Instead, transposing the logical K-step and row **in storage only**, inside each
already skewed weight panel, gave **+0.303%** latency versus stagger-on on gate128
and **−0.223%** versus panel in the same device experiment. This meets the frozen
±1% margin, **not** zero loss: the residual is measurable. Panel itself was already
inside that margin in this experiment. Do not attribute the change from the prior
+1.14% to the strip edit. The physical cause of the full difference is unresolved.

All four shapes matched dense USO bitwise on both axes and on nonreplicated inputs.
The strongest incremental result was **down128: −8.93% vs panel, −10.67% vs on**.
Q128's repeated-launch median favored either packed layout over on, but depended
on time within the slot and failed the null criterion. No blanket parity claim.
These are private, prepacked versions of **the same three** kernels. Packing every
call loses on every shape. No shipped library, tuning choice or public ABI changed.

* [Decision table](#same-address-results-m) · [conversion costs](#strip-conversion-costs-m)
  · [layout and integration](#integration-contract-what-the-caller-must-supply)
  · [comparison](#independent-alternatives-m-prior-evidence) · [reproduction](#reproduce).
* Labels: [V] code or artifact checked, [D] deduction, [H] hypothesis, [M] measurement.
  All percentages are latency differences, positive = slower.

## Prediction frozen before the experiment

**Question.** [M, prior study] [PanelPitchA](codex-remap.md#timing-m) recovered most of
the time lost to uniform summation order (USO) without changing the incumbent kernel's
logical work. Its longer gate128 test lost **1.14%** to stagger-on (paired SD 0.48
percentage points). For q128 the mean was −0.43%, the median +3.29% and SD 8.69 points.
These numbers do not identify a unique cause. I will test one candidate edge, not
search for a pitch. All deltas are **latency**, positive is slower.

[V] Paths `LT/` = `projects/hipblaslt/` (tree `f4e5aaf1224`), `TL/` = `LT/tensilelite/`,
`gen/` = `TL/tensilelite/`, and bare script names refer to `../tools/codex_remap/`.
The four full-tile FP16 TN problems and symbol fingerprints are `panels.py:CASES,solutions`.
M is the number of weight rows, N the number of tokens, K the dot length. FP32
accumulation, FP16 D, one batch, alpha 1, beta 0, no epilogue. All use mapping 0,
32 clicks of 256 bytes, split 1, workgroup mapping 8 and two global prefetch stages.
The **same three** symbols are tested, not replacements from a different library.

### Hypothesis: the remaining concentrated stream is B

```
stagger-on: mapped M tile x -> K rotation -> A and B read phases AND summation order
USO:        clamp all stagger fields -> fixed order for both axes
panel:      x -> panel gap -> A phase; B phase still constant at a given step
pitch:      token j -> physical leading dimension of B -> B phase -> peak request load
                                                    -> producer stride or conversion cost
```

[V] The stagger modifies **both** descriptors (`gen/KernelWriter.py:3563-3575`;
`gen/KernelWriterAssembly.py:8583-8640`). USO zeros all three fields after overrides
(`TL/src/ContractionSolution.cpp:1683-1710`). The panel edit only adjusts A's base
(`panels.py:stage`); B already uses its leading dimension for the free-index offset
(`gen/KernelWriterAssembly.py:6325-6362,6433-6434`, `graFinalOffsets`;
`LT/library/include/hipblaslt/hipblaslt.h:925`, `hipblasLtMatrixLayoutCreate`).
Removing runtime wrap tests might save instructions, but both the incumbent and panel
issue them. That count alone does not explain a *difference* ([prior count](codex-remap.md#what-remains-open)).

[D] Use byte offsets from equally aligned bases. At step `t`, ignoring an identical
within-step offset, K advances by `2*DepthU*t` bytes. Modulo the previous study's
4096-byte period, dense row strides vanish. Stagger-on adds `256*(x%32)` to both
operands, and wrapping subtracts a multiple of 4096. The panel adds `256*x` to A
only. Thus it duplicates the A residues but **all B columns still hit one phase**.
Reordering whole tiles cannot change that. Rewire the B row-stride edge once:
`ldb = K + 256/2` FP16 elements. This is the incumbent click, not a tuned gap.
Each B tile has a multiple of 16 columns. At a common step each now contributes
exactly `Tn/16` columns to each of 16 phases. No x-dependent B replica, no new
instructions, no change of K traversal, split, tile, prefetch or vector width. This
is not a claim that the GPU has 16 channels or that the streams issue synchronously.

**[H] Time model.** Extend the prior two-prefetch-step model to charge the shared
operand. In a contiguous 64-workgroup cohort in mapped launch order, count each A
tile once (`Tm` rows); count each shared B tile once (`Tn` columns), spreading its
charge equally over the workgroups using it. Bin the charge by the starting byte
modulo 4096 at fixed step. Let `h` be the busiest bin and `h0` its stagger-on value.
For `R` distinct A tiles, `S` B tiles and `L` groups, read volume in elements is
`V=K*(R*Tm+S*Tn)`; write volume `W=L*Tm*Tn`. Model the fractional change vs on as
`sum[V*(2*DepthU/K)*(h/h0-1)] / sum[V+W]`, including the short final cohort.
This assumes sharing over the loop, bandwidth service proportional to the peak for
two steps, and hiding thereafter. Different dephasing, caching or residency can
falsify it. There is no fitted coefficient, channel map, counter observation or
Origami term. Zero exposed overhead is the complete-hiding limit.

[D/H] `python3 -B polymorphic-tensile/tools/codex_remap/pitch.py` (`peak,predict`):

|case M×N×K|full → scoped|ldb|first cohort charged peak on/panel/pitch|panel/on|pitch/on|pitch/panel|
|---|---|---:|---:|---:|---:|---:|
|q128 4096×128×4096|10613 → 739|4224|136/256/136|+2.679%|0.000%|−2.609%|
|down128 4096×128×14336|10613 → 739|14464|136/256/136|+0.781%|0.000%|−0.775%|
|gate128 14336×128×4096|10475 → 601|4224|264/384/264|+1.569%|0.000%|−1.545%|
|gate512 14336×512×4096|10658 → 784|4224|544/1024/544|+1.213%|−0.012%|−1.210%|

Gate128: `64*64/16=256` A rows per phase. B adds 8 uniformly or 128 in one bin.
At 32 groups instead, predicted panel/on costs are 5.068, 1.476, 2.679, 2.289% in
table order. This is sensitivity, not a choice made after measurement. The prior
down128 and gate512 signs already warn against treating the model as calibrated.
If pitch/panel does not fall, the B hypothesis has not explained that case. Even
an improvement cannot identify hardware channel bits. The pitch/on predictions
exclude **both** layout conversions; an ordinary dense activation is not free.

**Pre-measurement sensitivity (02:02 review).** [D] The charged peak assumes perfect
cross-time B sharing. It is not an instantaneous address count. At step zero count
each distinct `(y, x%32)` once on, not just `y`. `pitch.py:distinct_start` finds
64/64/32/64 B slices and peaks **384/384/512/1536** for the first 64 workgroups in
table order. Panel and pitch still have one B slice per y. Thus parity is a
prediction under one reuse assumption, **not** a consequence of residue equality.
Leave that model frozen. The direct pitch/panel contrast does not change assumptions
about how many distinct B starts are shared between the two arms.

### Frozen test and decision rule

1. Targeted phase 1 only. Rebuild the five-file filtered library from this checkout;
   compare a second dense generation and the packed generator by content, only
   normalizing labels. Expect three A prologue changes and zero further assembly
   differences for the stride edit: the panel and pitch trials share the same object.
   Compare actual arguments as well. Validate pin, UID, complete symbol, support,
   workspace and grid. Include runtime metadata, not just code, in the verification key.
2. Test `on` (stagger), `null` (separate on client), `off` (dense USO), `panel` (A only)
   and `pitch` (A + B). All on the same pin. Check input packing, finite D, independent
   replicated rows and columns, a general fill and an exact integer CPU reference.
   Two launches per fill with different D prefills. Require repeat identity and compare
   **all** output bytes to off for panel and pitch; expect on and null to agree but
   violate row uniformity. No timing before the gate.
3. Fixed budget: 80 mirrored blocks on q128, 30 on each other problem, under a new
   lock per ten. No interim stopping or outlier removal. For arms numbered in the
   order above use `(0,1,4,2,3)+r mod 5`, `r=0..4`, each forward then reversed as the
   first half; append the mirror in every block. Thus each pair sees both orders and
   each arm sees each position. Short idle gap and warmup per slot. Seven consecutive
   HIP-event submeans, each over 64 launches for q128, 12 for down128 and gate128,
   6 for gate512. Keep all submeans. No validation, pack or debug tracing in timing.
4. Primary: median over blocks of `100*(test/ref-1)`, using the average of each arm's
   two slot medians in the block. Report a conservative two-sided 95% order-statistic
   interval from the binomial sign test (independent blocks assumed, not launches).
   Also report block mean and sample SD, signs, position split, all-event mean and
   paired minimum of the two raw slot means. Measure null/on fresh for each case.
   **Parity** requires both pitch/on and null/on median intervals wholly within
   **[−1.00%, +1.00%]**. A resolved win outside the band is not a regression. Report
   results exceeding one paired SD for review, not as automatic acceptance. Wide
   intervals are inconclusive, not ties. Contrast pitch/panel directly, not by
   subtracting measurements from different sessions. Report sensitivity by ten-block
   lock acquisition as well: 8 or 3 clusters need not be 80 or 30 independent blocks.
5. Separately time one-time weight packing, activation packing, and the complete
   per-call paths. Charge both payload reads and writes. A native pitched producer
   can avoid the B copy; a dense producer cannot. Compare to option B and column
   mode using their own matched controls, not as additional search candidates.

## Implementation and CPU gate

[V] `client.cpp:run` changes one descriptor field for pitch vs panel. `Packing::host`
copies contiguous panels; `copyPanels` and `Packing::device` perform the identical
out-of-place scatter in 4096-byte chunks. All panel payloads, including one B column,
are multiples of 4096 here. `paired.py:expected,audit,validate_gate` check both actual
argument words and each full launched symbol from the debug dump. `experiment.py:fingerprint`
covers both library trees including `.dat` files, the client and both host libraries.
The fixed UID identifies the **incumbent metadata**, not the private pack ABI; the
objects must be distinguished independently. `paired.py:schedule` specifies the
slot order. Each event slot warms two sub-batches; the inter-slot gap is 15 ms.
Separately, ten mirrored cost blocks time on, off, pitch, A and B device packs, B
pack + pitch, and A + B packs + pitch. Time a preallocated CPU A pack once per block.

[M] `build.sh --r2` on the local workstation, starting revision `736720fa6e1`, same
hipBLASLt tree as the previous study. Private CMake native bindings, `ROCISA_BACKEND=rocisa`.
`panels.py:check` compared **732** assembly files per side: zero control differences,
including byte-identical unbundled target code, and just the three expected five-instruction
insertions already [shown in round one](codex-remap.md#cpu-gate-and-test-protocol).
No extra assembly variant for B. Pattern check skipped: no harness database.

## Exact-launch gate [M]

December 16, 2026, 02:03–02:04 PST, `paired.sh verify`, revision `e0a97e4c81c`.
Local RX 9070 XT (gfx1201), WSL Ubuntu 24.04.2, ROCm 7.2.0, HIP runtime/driver
70226015/70226015, reported maximum 2520 MHz, clocks not controllable or observed.
`locked.sh` acquired `orchestration/gpu-lock.sh` per case. `rocm-smi --showuse`
unavailable on WSL; checked workload processes and open GPU device handles before
launch. No claim of visibility into other activity outside WSL.

All 160 validation launches used the expected supported pin, zero workspace and
the same heuristic index even with a pitched B. `internalArgs1=0x08010008`,
`internalArgs=0x01200001` on/null (`0x02200001` for gate512), `0x00000001` for
off/panel/pitch. The debug dumps confirm `strideA1=K` throughout; `strideB1=K`
except pitch, where it is the predicted `ldb`. Counts below are unequal FP16
elements **per launch** relative to the first row/column. Two different NaN
prefills gave identical bytes on repeat. The integer CPU oracle and independent
host/device pack comparison (including poisoned holes) passed.

|case|incumbent UID|on and null row/col|off, panel and pitch row/col|FP16 compared per layout to off|
|---|---:|---:|---:|---:|
|q128|366143595342083825|3840/0|0/0|4,194,304|
|down128|366143595342083825|14208/0|0/0|4,194,304|
|gate128|366143595458132998|13440/0|0/0|14,680,064|
|gate512|366143595311864168|60160/0|0/0|58,720,256|

`paired.py:verify` directly compared each packed arm to dense USO on **81,788,928**
finite outputs, including the nonreplicated general fill: zero byte differences.
On and null were also identical, but both fail the row test. That is a violation
within a launch, not run-to-run randomness. No inference about other pins or strides.

## Integration contract: what the caller must supply

**[V/D] Layout tested.** `client.cpp:run,Packing` and `panels.py:stage`. With zero-based
indices, FP16 storage, and byte offsets:

* `op(A)[i,k]` is at `2*(i*K+k) + 256*floor(i/Tm)`. Each panel holds exactly `Tm`
  complete contiguous rows followed by a hole, except the last. The descriptor still
  says column-major K×M, transposed, `lda=K`. The private A prologue is mandatory:
  **no ordinary constant `lda` describes the discontinuities**.
* `op(B)[k,j]` is at `2*k + j*(2*K+256)` for pitch. This is an ordinary K×N
  column-major matrix with `ldb=K+128`, not another custom kernel. Panel alone uses
  `ldb=K`. C and D are ordinary M×N column-major, `ldc=ldd=M`. Test buffers were
  8192-byte aligned. Neither layout changes which products a given output consumes.

|case|Tm|dense A bytes|extra A bytes|dense B bytes|extra B bytes, pitch|
|---|---:|---:|---:|---:|---:|
|q128|64|33,554,432|16,128|1,048,576|32,512|
|down128|64|117,440,512|16,128|3,670,016|32,512|
|gate128|64|117,440,512|57,088|1,048,576|32,512|
|gate512|256|117,440,512|14,080|4,194,304|130,816|

[D] No final hole. Minimum storage is `2*M*K+256*(M/Tm-1)` and
`2*K*N+256*(N-1)`, excluding alignment slack. For the same gate weights, the two
incompatible A layouts need **234,952,192 bytes** together, not one 112 MiB copy.
Retaining a dense fallback costs another 117,440,512 bytes. Each standalone conversion
reads and writes the payload once; it does not copy the holes. The one-time poison
initialization in the gate is not part of the pack operation.

**[Proposal, not shipped]** Resolve the ordinary incumbent first. Prepack immutable
weights **once**, at export or model load, not inside each `hipblasLtMatmul`. Expose
an explicit A pack/query entry point beside `LT/library/src/amd_detail/hipblaslt.cpp:1848`
(`hipblasLtMatrixTransform`); the backend could share the transform dispatch at
`LT/library/src/amd_detail/rocblaslt/src/rocblaslt_transform.cpp:774-808`. This is
not a claim that today's transform implements this format. Give it a versioned
layout tag (`LT/library/include/hipblaslt/hipblaslt.h:226-239`), payload size,
device, format, Tm, gap, M/K, source generation and consumer identity. Validate the
tag on both heuristic and explicit-algorithm paths (`hipblaslt.cpp:1507,1620`;
`hipblaslt-ext.cpp:1689`; `rocblaslt/src/tensile_host.cpp:getBestSolutions,runContractionProblem`
under `LT/library/src/amd_detail/`). Match a distinct packed **variant** of the same
solution. Never route a dense pointer to it, or pass a packed A to an ordinary kernel.
Keep the exact shape/type, full tiles, strides, zero split workspace, USO and other
launch guards above. Include the layout in cache keys and reject unsupported uses.
Only with an available dense copy may a caller retry dense USO. Preserve stream
ordering and buffer lifetime; invalidate on weight update, device move, layout or
consumer change. The private library reuses the same symbol and UID for a controlled
experiment, **not** as a safe production dispatch mechanism.

For B, the preceding operator can write directly into the pitched destination if
it supports that stride (`LT/library/include/hipblaslt/hipblaslt.h:914-926` for
the consumer). The upstream operator's cost is unmeasured. With dense changing
activations, pack on the same stream **every call**, unless the same B is explicitly
shared across projections. Do not amortize B across unrelated calls or silently
exclude it when evaluating deployment. The prototype packs in the client, not the
installed library.

## Independent alternatives [M, prior evidence]

Read-only comparison with `pt/uso-column-mode` at `d9770164619`,
`polymorphic-tensile/notes/uso-column-mode.md` §§3, 4.1, 5.3–5.4. Different
experiments: each ratio below uses **its own** stagger-on control. `STRICT` here
means complete accepted mirrored arms in that study (CV ≤0.20), not our interval
test. Geometric means recomputed from that revision's `bench/gfx1201/results/`
under `polymorphic-tensile/`: `uso_col_{args_heur,gate_heur_summary,ab_heur_summary,optb_ab_summary}_gfx1201.csv`.

|edit|bitwise evidence|latency vs own stagger-on|price|
|---|---|---|---|
|Mode 2, column only|Same four heuristic picks and argument words; 4/4 column passes, 4/4 row failures|q128 −0.83% (3 strict), down128 −0.22% (3), gate128 no strict repeats, gate512 −0.01% (2)|No packing. Same launch on these mapping-0 pins; timing scatter, not a speedup.|
|Option B: GSU 4, `GlobalSplitUCoalesced=0`|Both axes, different sums from unsplit USO|down128 **+14.81%**, second down shape **+10.97%** (2 strict each)|Dense inputs; split workspace and reduction. No matching q or gate result.|
|This study: A strips, dense B|Both axes, exact dense USO bytes|down128 **−10.67%**; gate128 **+0.30%**; gate512 **−0.78%**; q128 **−9.75%**, failed null|Offline weight layout, no split. Device replay; not a paired comparison to the other rows.|

The second down shape is not part of this experiment. The column mode's mapping-1
rewires on other pins do not estimate performance on these three incumbents.
Rechecked the four source CSVs at `b12a66e7470`; no changes. The option B study's
stricter CV ≤0.05 sensitivity is +15.05% on down128 (its §5.4). These are individual
pinned cases, not approval of the experimental mode's API or caching behavior. In
particular the same-instance C++ preference reset has a separate counterexample at
that revision (`pt/codex-review:polymorphic-tensile/notes/codex-review.md`, round 28).

## B pitch: prediction falsified [M]

**Do not add the B padding.** On gate128 the panel-only mean loss reproduced
(+0.90% this time; +1.17% using raw slot means). Adding the predicted B spread
made it **worse in 30/30 blocks**. It also hurt q128 relative to panel in every
lock's median. B's charged phase peak is not a sufficient explanation of the
residual, and the proposed edit does not close it. It changes the B footprint
as well as the phase. These measurements do not identify cache or memory channels.

Targeted phase 1, December 16, 2026, 02:05–02:09 PST. Same hardware, build, clocks,
pattern check and validation as above. Prediction `db699cee3b0`, client `e0a97e4c81c`,
analysis protocol `f46bb341ee3`. `cmp` also found byte-identical unbundled dense and
panel objects and selected `.dat.zlib` vs the prior run, respectively. No dropped
blocks: 170 × 10 slots × 7 submeans. `paired_stats.py:interval,contrast` use ranks
31–50 of 80 or 10–21 of 30. Tables follow the frozen rule, not a selected best run.

|case|n|on µs|off µs|panel µs|pitch µs|panel/on % [95%]|pitch/on % [95%]|pitch/panel % [95%]|
|---|---:|---:|---:|---:|---:|---|---|---|
|q128|80|47.62|66.65|42.51|45.86|−7.44 [−10.25,−6.28]|−4.24 [−6.69,−1.26]|+7.56 [+6.39,+8.26]|
|down128|30|248.15|325.93|245.37|246.50|−0.90 [−2.78,−0.60]|−1.09 [−1.37,−0.44]|+0.49 [+0.18,+1.52]|
|gate128|30|215.80|314.67|217.84|220.18|+0.81 [+0.75,+1.03]|+2.07 [+1.82,+2.12]|+1.06 [+0.89,+1.23]|
|gate512|30|525.77|543.56|522.16|521.63|−0.68 [−0.78,−0.58]|−0.78 [−1.03,−0.69]|−0.14 [−0.30,+0.09]|

Times are marginal block medians. Ratios are **paired**, not ratios of those
medians. Below, paired means ± sample SD in points; slower counts for panel/on,
pitch/on and pitch/panel respectively. The pitch/off median changes were
−31.57%, −24.19%, −30.03%, −4.12%.

|case|null/on median % [95%]|null/on mean ± SD|panel/on|pitch/on|pitch/panel|slower|
|---|---|---:|---:|---:|---:|---|
|q128|−0.37 [−1.37,+0.49]|+0.14 ±5.17|−7.65 ±5.74|−2.88 ±5.94|+5.34 ±5.71|6/28/62|
|down128|+0.42 [−0.37,+0.94]|+0.39 ±1.20|−1.54 ±1.39|−0.92 ±0.67|+0.64 ±1.28|2/1/21|
|gate128|+0.34 [+0.22,+0.51]|+0.36 ±0.26|+0.90 ±0.25|+1.92 ±0.39|+1.01 ±0.30|30/30/30|
|gate512|−0.17 [−0.31,+0.04]|+0.18 ±2.08|−0.55 ±1.60|−0.67 ±2.30|−0.11 ±2.08|4/2/12|

No pitch case satisfies the strict symmetric parity rule. Down128 and gate512
miss on the **faster** side, not a material loss. Gate128 is slower by more than
one paired SD even allowing for the signed null bias, itself more than one null SD.
Q128's panel/on is faster in 74/80 blocks and every lock median in this test, a
different outcome from the six prior pairs. **Pitch/on on q128 is not resolved
across acquisitions:** the first three lock medians are positive and the last five
negative. The null interval exceeds the frozen band; do not promote the pooled win.

### Sensitivities, without changing the decision rule

Columns: mean of raw within-block ratios (all events), ratio of pooled raw means,
mean ratio using each arm's lower of the two raw slot means, primary median split
by first appearance of test vs reference, and primary median per lock. Percent.

|case and contrast|raw paired|pooled|min paired|test first / last|lock medians in time order|
|---|---:|---:|---:|---|---|
|q128 panel/on|−5.63|−5.69|−6.40|−8.93/−6.85|−3.62, −3.70, −5.82, −13.53, −6.90, −10.04, −11.04, −8.06|
|q128 pitch/on|+0.84|+0.81|−0.08|−4.48/−3.93|+3.33, +4.93, +3.35, −6.76, −4.70, −7.32, −8.37, −4.62|
|q128 pitch/panel|+7.78|+6.90|+6.88|+7.14/+7.82|+8.63, +9.54, +8.77, +7.86, +7.33, +6.34, +2.39, +5.51|
|down128 pitch/on|−3.11|−6.11|−0.87|−1.11/−1.07|−0.23, −1.41, −1.17|
|gate128 panel/on|+1.17|+1.16|+0.95|+0.78/+1.01|+1.10, +0.76, +0.76|
|gate128 pitch/on|+2.22|+2.22|+1.98|+2.04/+2.09|+2.16, +1.37, +2.07|
|gate128 pitch/panel|+1.06|+1.04|+1.03|+1.06/+1.07|+1.07, +0.61, +1.30|
|gate512 pitch/on|−0.67|−0.70|−0.56|−0.74/−0.80|−0.74, −0.72, −0.86|

Raw submeans reached 968 µs on q128 pitch, 5,704/5,752 µs on down128 on/null,
and 5,472 µs on gate512 panel. All remain in the archive. In q128 the on median
itself went from 43.48–44.99 µs in the first three locks to 48.01–49.27 in the last
five. A short event window, shared workstation, driver stalls, address placement or
clock changes could contribute [H]. No telemetry separates them. Eight or three
lock acquisitions provide fewer independent conditions than the nominal block count.
At eight independent locks the conservative 95% interval for q128 pitch/on is
**[−8.37,+4.93]%** (extreme lock medians). Gate512 pitch/panel's mean of paired
minimum-slot ratios is +0.055% despite its −0.144% primary median. Neither contrast
establishes a reliable win. Gate128's positive null was slower in 28/30 blocks.

### Measured conversion cost [M]

`paired.sh cost`, 02:09 PST, same binaries. Separate ten-block experiment, medians ±
sample SD in µs, using preallocated buffers. Host = CPU copy to packed A (wall clock,
no file I/O or host/device transfer). GPU = HIP events, device-resident, same inputs
reused, no allocation, initialization, synchronization with another producer or I/O
in the interval. `+B` and `+AB` include the indicated conversion(s) **and** GEMM
in one stream, not a sum of microbenchmarks. Five of seven rotations and no separate
A/A here; the primary parity intervals do not apply to this table.

|case|host A|GPU A|GPU B|pitch|+B|+AB|+B / +AB vs on, paired median %|
|---|---:|---:|---:|---:|---:|---:|---|
|q128|3079 ±424|41.78 ±0.85|4.38 ±0.52|44.72 ±0.88|48.28 ±0.97|131.72 ±0.73|+0.84 / +171.55|
|down128|9024 ±512|388.20 ±0.12|5.51 ±0.17|245.54 ±0.55|253.86 ±0.55|659.66 ±0.24|+1.24 / +163.11|
|gate128|9158 ±800|388.00 ±0.29|4.37 ±0.78|218.62 ±0.22|229.42 ±0.56|628.97 ±0.24|+6.04 / +190.73|
|gate512|8689 ±572|388.34 ±0.33|5.64 ±0.07|530.89 ±4.26|540.22 ±4.42|870.97 ±9.83|+1.54 / +68.22|

[D] With `U` weight uses, charge `median(packA)/U` plus the correct same-window path.
Using `floor(median(packA)/median(off−path))+1` for positive savings, one-time
device A packs have estimated thresholds of **2/5/4/19** uses vs dense USO with a native B producer, or
**3/6/5/37** with dense B. For CPU A packing alone, excluding transfer, the corresponding
counts are **144/112/92/424** and **173/125/103/813**. These are estimates, not
guarantees. Gate512's ten paired break-even thresholds range from 17–35 native,
27–90 with B copy; the above estimates beat off in only 5/10 blocks either way.
Warm standalone pack rates
can be optimistic: q128 GPU A reads and writes a 32 MiB payload in 41.78 µs, yet
adding it to the B+GEMM path costs much more. Do not extrapolate a cold bandwidth.
Packing both every call loses even to dense USO by 57–102%. No amount of A reuse
repairs a steady-state loss to stagger-on.

**Audit.** Review rounds 25–26: the initial log reader compared displayed values.
`paired.py:audit,audit_launch` now also checks the loaded code-object paths, every
physical grid, the little-endian argument bytes through `strideC2`, and pointer
alignment. Replayed the original 160 logged launches. All passed. `paired_check.py`
rejects four corrupted real logs (stride, alpha, grid and object tree) plus 16 bad
archived gate/slot frames. No measurements were replaced.

## Follow-up prediction: rewire A inside each panel

**Before generating or timing this edit.** The B intervention hurt, so restore dense
B. Do not try another pitch. The first graph counts which partitions **different
groups** reach. It misses a second bottleneck: the number of disparate addresses
**one wave** must request. Keep the inter-group A skew, but cut the `K → local
row pitch` edge inside each workgroup. Transpose the *storage* of its row and
K-step indices, not the contraction. This is one layout, completely determined by
the incumbent. It requires no run-time activation conversion.

[V] In `panel/build_tmp/PANEL/assembly/*{O1nEbg,w0K2Jw}*.s:577-583,1621-1629`
and `*HyA0Bd*.s:595-601,1651-1655` (scratch build under `~/pt-build/codex-remap-r2`),
a wave has 32 lanes. A lane reads eight FP16s (16 bytes) on A. Serial ID modulo
`DepthU/8` selects the vector in the row, integer division selects the row. Subsequent
loads add 16-row or 128-row multiples of the same leading dimension. Confirmed by the
`buffer_load_b128` instructions, `gen/KernelWriterAssembly.py:graFinalOffsets,graIncrements`.

[D] Let `D=DepthU`, `x=i//Tm`, `r=i%Tm`, `t=k//D`, `v=k%D`. The new A byte offset is

```
x*(2*Tm*K+256) + 2*((t*Tm+r)*D+v)
```

This permutes contiguous D-element strips bijectively within `[0,Tm*K)`. The
descriptor still uses `lda=K` to compute its base and extent. **After** that,
use D for the local row stride and `2*Tm*D` for A's global-read increment. These
are two scalar assignments before the loop. Neither the lane receiving each
product nor the logical K order changes. Predict bitwise equality to dense USO
on all four fills, with both axis checks passing.

**[H] Compensating mechanism, not a claim of unique causality.** A residual
placement difference from on: a tile aligned on a 4096-byte boundary touches
`2*Tm*K/4096` such regions, but a gap-shifted panel touches one more unless
`x%16=0`. Charge that last region once per distinct shifted A tile in each prior
64-group cohort. This models lost locality at tile boundaries, **not** 4096 extra
payload bytes or a measured page size. It predicts a +0.686% gate128 penalty, of
the observed order, but misses the negative q128 panel/on result. Both the old
and new panels retain this boundary term. It is not independently identified.

[D/H] A wave fetches 512 bytes: four 128-byte or eight 64-byte separated rows in
the old layout, all in one 256-byte residue class for a common step. In the new
layout they form a 256-byte-aligned 512-byte interval across **two** classes
(odd panels start at 256 modulo 512). Hence a
single request's peak class load drops 512→256 bytes. Keep the earlier two-step
exposure assumption, charging just A this time. With the same cohorts, counts and
`V,W` as before, `p = 2048*sum(shifted A tiles)/sum(V+W)` and
`s = (256/512−1)*(2D/K)*sum(R*Tm*K)/sum(V+W)`. Predict panel/on `1+p`, strip/panel
`1+s`, strip/on `(1+p)*(1+s)`. Perfect hiding gives zero; persistent per-wave
serialization would make `s` more negative. Not a fit to the measured times.

|case|boundary proxy p|strip/panel|strip/on|
|---|---:|---:|---:|
|q128|+0.670%|−1.429%|−0.768%|
|down128|+0.195%|−0.417%|−0.222%|
|gate128|+0.686%|−1.464%|−0.788%|
|gate512|+0.152%|−0.653%|−0.502%|

**Frozen isolation test.** The on-client drift and signed null motivate a
single-process, same-allocation test. Gate the actual hipBLASLt strip launch first.
Then use the exact unbundled modules, symbols and verified argument bytes (relocating
data pointers) for a device-only replay. Compare to the validated hipBLASLt bytes
before timing. On and null use the same function and pointers. Restore the relevant
weights to **one common A address** before warmup, outside the event interval for
prepacked timing. Keep B/D addresses fixed. This distinguishes a kernel result from
an end-to-end hipBLASLt result. No pooling with the five-client experiment.

Use the same mirrored design with strip instead of pitch, same event sections, exact
intervals and ±1% parity criterion. Eight ten-block locks each for q128 and gate128,
three each for down128 and gate512, all retained. Report the one-sided no-loss test
separately: both null bounds within ±1% and the candidate upper bound ≤+1%. Report
cluster sensitivity even for a nominal pass. Twelve separate mirrored cost blocks per
case over on/null/off/strip/device-pack/pack+strip, all six rotations both ways,
plus one CPU pack per block. No further knob trials or alternative kernels.

### CPU check and pre-measurement sensitivity

[D] `strips.py:predict` also implements the 02:16 review's alternative accounting.
Charging per shifted tile counts 60/60/210/52 additional 4 KiB regions. Allow adjacent
tiles to share disjoint parts of a region within the same cohort: the union now adds
only 4/4/14/4 regions, or **+0.0446/+0.0130/+0.0458/+0.0117%**. The gate128 proxy
falls by a factor of 15 with this one change of assumption. Keep the original
prediction but do **not** infer that boundaries caused the observed loss. Both
assumptions yield the same direct strip/panel prediction.

[V] `build.sh --r2 --strip` after the panel build; `strips.py:stage,check`.
Compared **732** normalized assembly files against panel. Only the same three
symbols changed. Each adds exactly `s_mov_b32` to `sgprStrideA0I` (64/64/32 for
indices 739/601/784) and to `sgprGlobalReadIncsA+0` (8192/8192/16384). The selected
solution records match and the linked payloads differ. This is a private format,
not an available hipBLASLt leading dimension. For the device replay, verify all live
argument bytes including inactive fields. To check for a transient after restoring
A, report first versus later event sections after the two warmups; this is not
a cold-cache test.

### Strip implementation and exact device replay [V]

* `client.cpp:copyStrips,Packing::host` implements the new storage map by copying
  16-byte vectors on the device and D-element strips on the host. The poison and
  full-buffer comparison in `Packing::upload` include the gaps. The ordinary
  activation layout returns to `ldb=K`. Register a **different** private version
  tag from panel, include D as well as Tm in the contract above, and retain the
  same A extents. Neither version works with the other's data. No B copy or
  special B producer is needed. `client.sh --strip` builds a separate client.
* `paired.py:audit_launch` verifies live field names, offsets, displays and bytes;
  `strip_replay.py:read_evidence,expected_packet` also compare the whole packet with
  an independent construction after zeroing just A, B, D, C at 32, 40, 72, 80.
  `TL/src/ContractionSolution.cpp:1242-1257` conditionally adds an ESM word. The
  logs have 208 live bytes on 739 and 601 (ESM at 104); **204** on 784 (scaleA
  at 104, batchOffsetB at 196). All three assemblies declare a 208-byte segment
  (`strip/build_tmp/STRIP/assembly/*HyA0Bd*.s:249-256`, `*O1nEbg*.s:254-261`,
  `*w0K2Jw*.s:254-261`). `replay.hpp:Arguments` zero-initializes the full array,
  relocates the four pointers, and supplies the live length. The four padding
  bytes on 784 are **not observed** in the debug log. This addresses the 02:20
  review and was checked on all 160 prior launches before strip verification.
* `panels.py:unbundle`, `strip_replay.py:artifacts,confirm`, `replay.hpp:Module,Arguments`:
  unbundle the exact gfx1201 payloads from the audited bundles. Check SHA-256 of
  the bytes supplied to `hipModuleLoadData`, full symbol, grid, block and argument
  buffers before permitting replay. Use `hipExtModuleLaunchKernel` with the packed
  argument buffer as in `TL/src/hip/HipSolutionAdapter.cpp:1398-1410,1452-1463`.
  On and null share a function and argument array, off uses the same dense function
  with the USO packet, panel and strip use that packet with their own functions.
  This is a device comparison, **not** timing the API or a production dispatcher.
* `replay.hpp:replay`, `client.cpp:timeSlot`, `paired.py:schedule`: within a lock
  hold one working A, one B and one D. Before **every** GPU slot, even between
  identical arms, copy the same byte count (whole packed extent including dense
  tail slack) device-to-device from the appropriate prepared buffer to working A.
  On the same stream run two warmup batches, then seven event sections. The
  restore is outside the events; the measured per-call variant additionally
  repacks A from dense into working A each iteration. The standalone and combined
  copy tasks use 16 iterations/section on q128, 6 on the others. Each worker
  must match the general-fill API outputs again before it can time anything.

**[D/H] Granularity sensitivity before timing (review round 30).** Counting distinct
aligned chunks covering the 32 vectors, not the number of class hits, `strips.py:predict`
gives 8→8 at 64 bytes everywhere, 4→4 at 128 bytes except gate512 (8→4), and
4→2 at 256 bytes except gate512 (8→2). Thus even though the new addresses are
contiguous, fewer physical requests do **not** follow. At a 128-byte granularity
the simple chunk-count hypothesis forecasts no savings for gate128. The frozen
class-service model above is a separate hypothesis; no counter evidence selects it.

**[M] Correctness, 02:22 PST, December 16, 2026.** Same local environment and lock
checks as above. `strip.sh verify` at `0a95f345909` ran 32 new hipBLASLt calls with
the three strip objects. Same UID, zero workspace and actual off packet on each
shape. All row and column mismatch counts **0** on both prefills. Integer oracle,
finite outputs, and independent CPU/GPU packs (including poison gaps) passed.
`strip_replay.py:read_evidence` compared all **81,788,928 FP16 words** against the
original dense USO buffers, including the nonreplicated fill, without a difference.
Then the **160** module replay launches (five arms × four fills × two prefills ×
four problems) matched their respective hipBLASLt buffers byte for byte. This
includes reproducing the stagger-on **row failures**; uniformity is not being
inferred from hashes. Device timing was still disabled for these checks.

## Same-address results [M]

Targeted phase 1, December 16, 2026, 02:23–02:28 PST, `strip.sh bench` and
`strip.sh cost`. Same local RX 9070 XT, ROCm 7.2, HIP runtime/driver 70226015,
WSL and unavailable clock control as above. No performance database for a pattern
check. Dense baseline rebuilt at `736720fa6e1`, product tree `f4e5aaf1224`,
prediction `b74969f889f`, strip generator `792f1c6dac8`, client `0a95f345909`,
gates `47132aae31f`, reducer `6c0d064932f`. Two busy checks stopped **before**
starting a chunk; resumed the missing chunks after idle checks. All 22 primary
and four cost locks completed. No dropped blocks, early stopping or reranking.
Each lock's five general-fill prechecks also matched, 130 more direct comparisons.

`paired_stats.py:decode,interval,contrast,report` on
[`codex_remap_strip_gfx1201.csv`](../data/codex_remap_strip_gfx1201.csv) and
[gates](../data/codex_remap_strip_gfx1201_gates.json). Times are medians in µs;
deltas are medians of **paired** ratios in %, not ratios of table medians.
Intervals are the frozen 95% sign intervals on blocks; cluster sensitivity below.

|case|blocks|on|off|panel|strip|panel/on %|strip/on % [95%]|strip/panel % [95%]|strip/off %|decision vs on|
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
|q128|80|48.53|65.47|42.93|43.05|−10.53|−9.753 [−11.170,−7.906]|+0.387 [−0.162,+0.638]|−34.91|fails null|
|down128|30|249.21|323.99|245.02|222.95|−1.55|−10.671 [−11.007,−9.961]|−8.925 [−9.197,−8.745]|−31.19|win outside band|
|gate128|80|215.99|320.51|217.17|216.64|+0.58|+0.303 [+0.265,+0.384]|−0.223 [−0.279,−0.190]|−32.32|inside band, residual loss|
|gate512|30|523.82|554.19|523.03|519.99|−0.26|−0.784 [−0.890,−0.600]|−0.463 [−0.670,−0.309]|−6.36|inside band|

**Noise and signs.** Mean ± paired sample SD (percentage points); count is the
number of blocks slower than the denominator. A/A = identical function and packet,
same process, stream and addresses. Median and nearest-rank p95 of absolute A/A
give two descriptive noise measures, **not** the acceptance limits.

|case|null/on median % [95%]|null mean ± SD; slower|absolute null median / p95|strip/on mean ± SD; slower|strip/panel mean ± SD; slower|
|---|---|---|---|---|---|
|q128|+0.170 [−0.376,+1.024]|+0.466 ±3.625; 44/80|1.830 / 7.327|−9.249 ±5.085; 6/80|+0.366 ±4.995; 46/80|
|down128|−0.018 [−0.164,+0.173]|+0.046 ±0.693; 14/30|0.290 / 1.510|−10.484 ±0.925; 0/30|−8.874 ±0.480; 0/30|
|gate128|+0.000 [−0.053,+0.033]|+0.013 ±0.178; 40/80|0.076 / 0.417|+0.327 ±0.180; 77/80|−0.250 ±0.182; 4/80|
|gate512|+0.016 [−0.122,+0.234]|+0.353 ±1.577; 15/30|0.218 / 5.313|−0.525 ±1.502; 3/30|−0.564 ±0.552; 3/30|

The **symmetric** ±1% test passes 2/4; the **no-loss** upper-bound test passes
3/4 including down128. Both apply the null guard, which q128 misses by 0.024 pp;
do not round that away. Strip/on on the first three shapes exceeds one paired SD
in magnitude and merits human review (`LT/harness/PROFILING.md:30-36`). In
particular gate128 is **not indistinguishable from noise**. Even its positive
lock medians and its separate conversion experiment agree on the sign. Gate512's
gain is smaller than one SD. Treat that as parity, not a deployment win.

**What the experiment isolates.** The earlier gate128 +1.14% is a different
comparison. In the new process panel/on is +0.583% [+0.509,+0.637] (80/80
slower). Changing the layout **and its two scalar assignments** saves 0.223%
relative to panel, 76/80 blocks faster. That is the evidence for an A placement
edge, not proof of a particular channel mapping and not a 0.84-point recovery.
Keeping the same physical pitches but different time windows, clients, addresses
or warmup can change the apparent baseline. The earlier B intervention worsened
the result. Neither hypothesis explains the full loss.

[D/H] The predeclared strip/panel −1.429/−0.417/−1.464/−0.653% **point forecasts** are outside the
corresponding observed intervals except gate512. Even down128 and q128, the
**same** symbol and tile, contradict the predicted ordering. For that pair,
increasing K from 4096 to 14336 multiplies the row pitch by 3.5, while a strip
still advances by 8192 bytes per step. Dependence on locality over the full
loop rather than just the first two prefetches is plausible. It is not identified
by these four cases. A physical address class or transaction count is not a
calibrated latency model. Do not enable strips automatically from this model.

### Sensitivity to order, time and aggregation [M]

`paired_stats.py:contrast,sensitivity` reports all contrasts. **Raw** averages
within-block ratios using arithmetic means of events; **pooled** divides two means
over all event sections; **min** averages the ratios of the faster raw slot means
per arm in each block. **Order** splits the primary median by which arm appeared
first (test first / reference first). Lock entries are medians over each consecutive
ten-block acquisition, in order. All entries in %.

|contrast|raw|pooled|min|order|lock medians|
|---|---:|---:|---:|---|---|
|q128 strip/on|−6.01|−6.93|−8.23|−10.79/−9.40|−10.76, −13.92, −6.79, −10.26, −13.30, −7.35, −8.64, −11.48|
|q128 strip/panel|+2.60|+2.82|+0.30|+0.44/+0.12|+0.81, −0.49, −0.25, +0.17, +0.49, −3.42, +0.82, +0.13|
|down128 strip/on|−12.37|−15.03|−10.46|−10.82/−10.65|−9.61, −11.24, −10.71|
|down128 strip/panel|−9.03|−9.03|−8.89|−8.94/−8.91|−8.95, −8.26, −9.25|
|gate128 strip/on|−0.01|−1.82|+0.32|+0.29/+0.36|+0.41, +0.38, +0.14, +0.07, +0.37, +0.29, +0.27, +0.47|
|gate128 strip/panel|+0.81|+0.81|−0.25|−0.24/−0.21|−0.08, −0.22, −0.48, −0.51, −0.23, −0.09, −0.15, −0.29|
|gate512 strip/on|−2.50|−5.04|−0.25|−0.85/−0.52|−0.81, −0.76, −0.77|
|gate512 strip/panel|−1.99|−2.85|−0.43|−0.49/−0.44|−0.66, −0.31, −0.59|

Gate128 raw means reverse signs. The largest individual submeans on q128,
down128, gate128 and gate512 reached **1,053 / 5,712 / 5,669 / 10,592 µs**,
including gate128 on at 5,600 µs and null at 5,669 µs. None removed. The primary
result concerns typical paired latency, not throughput including such stalls.
There are 15,400 primary event means and 4,032 cost event means plus 48 CPU times.
With eight independent locks in place of 80 independent blocks, conservative 95%
intervals span the extremes: gate128 strip/on [+0.072,+0.469], null [−0.068,+0.065];
q128 strip/on [−13.917,−6.790], null [−0.823,+2.326]. The first still meets the
margin; the second still fails the null. Three locks on down128 and gate512
cannot give a finite distribution-free two-sided 95% median interval.

**Q128 depends on time within a slot.** Keep the same blocks and reduce either the
first timed section after the two full warmup batches, or the median of the later
six. The strip/on result changes from **−0.794% [−3.057,+0.901]** to
**−11.398% [−12.430,−9.306]**. On's median first-versus-later change is −7.94%,
null −6.84%, panel +0.95%, strip +1.30%. Panel/on shows almost the same divergence
(−1.05% vs −11.42%). This resolves a repeated-launch advantage in the primary
sample, **not** an incremental advantage from strips or a single-call guarantee.
It would be wrong to retain just the last six events to make the null pass.
Other strip/on first/later pairs: down128 −11.06/−10.56%, gate128 +0.33/+0.33%,
gate512 −0.68/−0.75%. Common working addresses hold **within a worker**, not across
locks. Different restore sources, cache state, clock drift and driver scheduling
are not controlled separately. These diagnostics cannot assign the drift to one.

### Strip conversion costs [M]

`replay.hpp:replay`, `paired_stats.py:pack_costs`, separate 12-block cost windows,
all six rotations in each direction. Median ± sample SD in µs. CPU is a single
wall-clock host pack into allocated memory; GPU is resident data, HIP events,
same stream, no allocation or transfer. `+A` measures pack **and** strip GEMM per
iteration, not the sum of the two columns. The restore before warmup is not timed.

|case|CPU A|GPU A|prepacked strip|+A|+A/on % [95%]|+A/off %|
|---|---:|---:|---:|---:|---|---:|
|q128|3911 ±107|41.03 ±0.89|43.28 ±2.40|123.14 ±1.06|+150.33 [+145.24,+155.86]|+86.67|
|down128|13679 ±282|397.84 ±0.34|223.04 ±0.78|613.86 ±1.00|+147.04 [+146.24,+148.20]|+90.02|
|gate128|13454 ±267|390.67 ±0.57|216.66 ±0.37|615.51 ±0.68|+185.30 [+185.08,+185.88]|+91.34|
|gate512|17557 ±415|394.06 ±0.41|528.01 ±4.56|853.55 ±9.73|+60.59 [+58.60,+65.06]|+51.21|

The corresponding prepacked strip/on medians are −10.229/−10.236/+0.415/−0.610%.
Cost-window null intervals in the same order are [−2.727,+3.670], [−0.187,+0.429],
[−0.120,+0.034], [−0.288,+1.088]%. The cost run does not add parity blocks. The
per-call conversion lost to **both** controls in all 48 blocks. There is no B pack.
The fast q128 standalone pack is a repeated-buffer result; even adding it to the
standalone GEMM would badly underprice the actual combined operation.

[D] With `U` calls per immutable packed copy, compare `Tstrip + Tpack/U` to `L`.
Estimate the smallest U to beat the limit using `floor(median(Tpack) /
median(L−Tstrip)) + 1` if the paired margin is positive, otherwise no finite U.
This uses the cost run **only**. It prices one device prepack at load or a CPU
prepack at export; it excludes disk I/O, transfers, allocation, any cost of keeping
a dense fallback, and subsequent weight changes. Do not add the CPU and GPU pack
prices: they are alternatives. A prepacked checkpoint need not pay either at inference.

|case|GPU uses vs off (range; wins at estimate)|CPU uses vs off|GPU / CPU uses vs on|GPU / CPU uses vs 1.01 × on|
|---|---|---:|---|---|
|q128|2 (2–4; 8/12)|179|9 / 787|8 / 717|
|down128|4 (4–5; 8/12)|137|16 / 539|15 / 491|
|gate128|4 (4–4; 12/12)|128|never / never|309 / 10,641|
|gate512|11 (11–12; 7/12)|475|123 / 5,463|47 / 2,071|

Against on, the GPU estimates win in 7/12, 11/12, 0/12 and 6/12 blocks. Some q128
and gate512 blocks have **no** finite threshold. On gate128, no reuse count repays
the steady-state loss vs on. Allowing the 1% upper margin leaves only 1.264 µs per
call to amortize the device conversion. The 309-use estimate clears it in 6/12
blocks; per-block thresholds are 255–473. These are workload planning estimates,
**not** deployment gates or confidence bounds. Count reuse separately for the two
incompatible gate formats. Repacking dense weights on every matmul is rejected.

**Audit (review round 32).** `paired.py:validate_gate` now checks matching device,
runtime and driver fields, matching counts for arms with identical D, and a different
row digest on vs off. `paired_check.py:cross_arm_checks` rejects nine synthetic
contradictions per archive **before** looking at the gate key in the CSV. No real
gate or timing changed. The stored module `MATCH` entries attest to direct comparisons
at execution; they are not a second saved copy of module D.

## Reproduce

From the repository root. Offline, with Python 3.10+ and `msgpack`, no GPU:

```bash
tools=polymorphic-tensile/tools/codex_remap
data=polymorphic-tensile/data
python3 -B "$tools/pitch.py"
python3 -B "$tools/strips.py" predict
python3 -B "$tools/paired_stats.py" replay "$data"
python3 -B "$tools/paired_stats.py" --strip replay "$data"
python3 -B "$tools/paired_check.py" --strip
```

`paired_stats.py:records,decode` reads `codex_remap_r2_gfx1201{.csv,_gates.json}`
(API clients, B pitch) and `codex_remap_strip_gfx1201{.csv,_gates.json}` (module
replay, A strips) separately. A CSV row is one slot. `us1`–`us7` are µs per
iteration in consecutive equal-length batches. The host slot has only `us1`.
The gates store hashes, not the hundreds of MiB of output buffers. The offline
command tests the archived evidence and procedure, not equality of unsaved bytes.

Fresh local run, **not** in a directory containing previous results: use the
[round-one prerequisites](codex-remap.md#reproduce), ROCm 7.2, OpenSSL development
headers/library for the direct client and an idle matching gfx1201. Keep the
original build and client intact between `paired.sh verify` and the strip runs.
The first two lines after `tools=` build CPU-side; the two experiment wrappers
acquire `orchestration/gpu-lock.sh` per batch through `locked.sh`. If a busy
check refuses a batch, wait for idle and reissue the same command. Completed
timing chunks are not overwritten. Never place the private library on a shared
search path.

```bash
tools=polymorphic-tensile/tools/codex_remap
"$tools/build.sh" --r2
"$tools/client.sh" --r2
"$tools/paired.sh" verify
"$tools/paired.sh" bench
"$tools/paired.sh" cost
"$tools/build.sh" --r2 --strip
"$tools/client.sh" --strip
"$tools/strip.sh" verify
"$tools/strip.sh" bench
"$tools/strip.sh" cost
python3 -B "$tools/paired_stats.py" report
python3 -B "$tools/paired_stats.py" --strip report
```

`report` reads local `~/pt-data/codex-remap-r2/` including the `strip/` subdirectory.
Builds are isolated under `~/pt-build/codex-remap-r2/`. Use `archive NEW_DIR`
instead of `report` to export a fresh run. The recorded client's original source
revision matters for binary fingerprints: the strip change factors out shared
fill and event code. On the original scratch tree, use
`REMAP_SESSION=codex-remap-r2 python3 -B "$tools/paired_check.py" --strip --local`
to check the underlying logs, binaries and raw data against this archive.

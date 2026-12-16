# Can a second pitch recover the last percent on gfx1201?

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

The second down shape is not part of this experiment. The column mode's mapping-1
rewires on other pins do not estimate performance on these three incumbents.

# Column-only USO on gfx1201: turn the K address update into a ring

## Independent prediction freeze (no new GPU observations)

**Claim to test.** Keep the column-safe K order, but take scalar address work
off its critical path. Use the same dense operands, incumbent symbol and tile;
no preprocessing, alternate solution, extra split, reduction or dispatch search.
This is a private codegen experiment, **not** a general change to the library.
Paths below: `TL` = `projects/hipblaslt/tensilelite`, `G` = `TL/tensilelite`,
`KWA` = `G/KernelWriterAssembly.py`, measured baseline tree `b8d9dffca67`.
Positive time deltas mean slower. [V] source/artifact, [D] deduction, [M] measurement,
[H] mechanism hypothesis, [P] prediction. Peer design intentionally unread.

### What actually changed in column mode

[V] Single, dense TN GEMM. `TL/src/ContractionSolution.cpp:1683–1730,2087–2100,7352–7366`
resolves the stagger after overrides, admits a nonzero column-safe stagger only
on mapping 0, and packs the fields. Mapping is not a new kernel
(`G/SolutionStructs/Naming.py:85–87`). `G/Components/WorkGroupMappingAlgos.py:359–443`
maps serial groups into bands, here WGM 8. `KWA:declareStaggerParms` halves the
effective mask size to fit K, then selects the tile coordinate. `G/KernelWriter.py:3563–3575`
and `KWA:calculateStagger` apply the resulting offset to **both** operands.
For X by Y output tiles, U effective clicks and shift s, the step start is
`((driver & (U−1)) << s)`. `A` (stagger-on / uso=0) uses y on all repairs;
`C` (current uso=2) uses x. Thus C is independent of output column within each
row; it does not promise row equivalence. `A` does **not** mean two-sided USO.

```
mapping + WGM + X,Y + U,s -> issue cohort -> distribution of K starts
                                       -> temporal sharing of A and B panels
tile + vector widths + DTVB + PGR -> bytes in flight, operand-specific lead
dense TN + DU + split + K -> descriptor increments and wrap/limit work
all three paths -> exposed stalls / instruction issue -> latency
```

[D] A B tile is shared along x. Its number of simultaneous step addresses
in a lockstep full grid changes from **one** to `min(X,U)`; an A tile goes
from `min(Y,U)` to one. Positive WGM 8 means consecutive groups initially
vary y, so the two *local* start sequences differ even at equal global
coverage. The B loads are direct to VGPR, A is staged in LDS (verified symbol
fields `DTVA0_DTVB1` and `sizeMapping` on the six pins below). [H] In a B-heavy
regime, losing simultaneous B reuse can hurt even when global starts increase.
These are address counts, not a channel map, cache miss count or stall trace.

|panel (M×N×K)|pin(s), MT / DU|X×Y, U, s|global starts A→C|B phase multiplicity A→C|
|---|---|---|---|---|
|kv FP8 1024×512×4096|1514/7886/9468, 64² / 128|16×8,16,1|8→16|1→16|
|kv half 1024×2048,8192×4096|10132, 128² / 32|8×16,64,32,2|16,32→8|1→8|
|half 512-token stress pins|10555, 128×256 / 32|32,112,64,224×2,32,2|2→32|1→32|
|gate128 half 14336×128×4096|10475, 64×128 / 64|224×1,32,1|32→32|32→32|

[M, prior] `../data/uso_r2_predictions_gfx1201.csv` and
`../data/uso_r2_colmode_cells_gfx1201.csv` (key: dtype, shape, tokens, pin),
[the five actual repairs](uso-fp8-r2.md#6-task-4--the-column-only-mode-ptuso-column-mode-uso--2-on-the-fp8-strata-m),
and `uso-column-mode.md:383–448` (additional stress pins). The +3.761% is for
five real repairs; −1.54% over the much larger panel was a projection. Historical
stress-pin SLOT results include incomplete mirrors, not precision estimates.
I take all four power-of-two K cells on that 10555 panel including one neutral
control, not the non-power-of-two down projection. These are stress pins, **not**
claims about the heuristic. Gate128 is different: it already has identical A,C
launch words (`../bench/gfx1201/results/uso_col_args_heur_gfx1201.csv`, 8b gateup).
Its +0.303% in `codex-remap-r2.md:537–578` belonged to **two-axis packed**
storage, not a column-mode loss. For this contract there is no reason to pay it.

### One edit: remove the moving bound and wrap branch dataflow

[V] `KWA:15334–15354,15201–15240` selects signed low/high increments, adds
to a 64-bit SRD base, subtracts from a shadow limit and rematerializes the
32-bit limit. Two operands × (compare + two selects + two adds + two subtracts
+ compare + select) = **18 scalar instructions/step**, not counting delays.
The wrap *selection* is not a divergent branch. This work is shared by A and C:
**it cannot explain the A/C difference**. The edit pays for the phase/reuse
penalty on a separate edge, while preserving C's sequence **exactly**.

[D] Guard: batch one, alpha nonzero, beta zero, no epilogue, packed dense TN
(unmodified row-major K blocks in both inputs), full tiles, one split, no
tail, power-of-two row bytes `P = K * sizeof(input)`, both bases aligned to
`2P`, even tile widths. Remove the generator's equal and opposite pointer
prepad (`G/KernelWriter.py:9090–9091`, `KWA:3022–3026,4901–4915`). Tile base
`b` is then divisible by `2P`. Retain `WrapU = steps * inc = P` instead of
`inc−P` (`KWA:8618–8636`). For each A/B increment, independently at its
original prefetch distance, replace the nine operations by:

```
lo := lo + DU * sizeof(input)
lo := lo & ~P
```

For `0 ≤ r ≤ P−inc` in multiples of inc, `(b+r+inc) & ~P = b + ((r+inc) mod P)`.
No high-half carry, even in the last `2P` interval below 4 GiB. Each requested
offset from the rotating origin is bounded by `(tile−1)P + inc` exclusive,
which fits even the **smallest** remaining limit over a full tile. Leave the
initial in-range limit fixed. With no tail no subsequent tail fixup is needed.
Do not export such a specialized object as a generic solution. Reject a bad
guard before loading it. No cross-element comparisons to decide the path.

### Quantitative falsifiers [P]

Count instructions between `label_LoopBeginL` and its restart in the shipped
unbundled gfx1201 objects (`llvm-objdump -d`, `kernelName` pinned by the
`TensileLibrary_*_Alik_Bljk_*` msgpack records; gate128 also in
`tools/codex_remap/panels.py:loop_counts`). Two steps per body. `I` = 122, 110,
94, 130 per step in panel order above. [H] First-order issue model: each step
saves 14 instruction slots; charge the fraction `(steps−PGR)/steps` to the main
loop. One of the two resident groups (`sizeMapping.CUOccupancy=2`) exposes those
slots, the other hides them. `R/C − 1 = −14/I * (1−PGR/steps)/2`. This is a
**proxy**, not a law of occupancy: complete hiding predicts zero, fully serial
equal-cost issue twice the magnitude. No timing fit. WMMA, scalar and memory
operations need not cost the same. `R` is the ring at uso=2. Predict R/A by
multiplying this structural factor by the independently measured C/A prior,
not by assuming that the measured cost of the rewire was zero.

|cell|M,N,K|pin|prior C/A %|pred R/C %|pred R/A %|
|---|---|---:|---:|---:|---:|
|bb512 (bf8/bf8)|1024,512,4096|1514|+1.134|−5.379|−4.306|
|fb512 (f8/bf8)|1024,512,4096|7886|+1.089|−5.379|−4.349|
|ff512 (f8/f8)|1024,512,4096|9468|+1.692|−5.379|−3.778|
|kv2048|1024,2048,4096|10132|+8.272 (unstable)|−6.264|+1.490|
|kv8192|1024,8192,4096|10132|+6.847|−6.264|+0.154|
|q512|4096,512,4096|10555|+3.220|−7.389|−4.407|
|gate512|14336,512,4096|10555|−1.570|−7.389|−8.843|
|bigq512|8192,512,8192|10555|+6.550|−7.418|−1.354|
|biggate512|28672,512,8192|10555|+11.810|−7.418|+3.516|
|gate128|14336,128,4096|10475|0 (identity)|−5.216|−5.216|

Gate128 is an important falsifier: C/A must be a packet and output identity.
**Test R there too**, even though not needed. A measured zero gain on the
112 MiB weight stream would contradict the issue prediction, not the identity.
The graph does not forecast universal parity. [P] C and R must have bitwise
uniform columns and identical full D to each other on every problem. Expect A
to violate columns on the repairs with a sufficiently sensitive fill; never
require an unsafe control to pass in order to keep its timing.

### Frozen targeted protocol

1. CPU first: rebuild baseline and repeat, compare per-symbol assembly, confirm
   the edit in the linked loop, check resources and flag any rescheduling. Pattern
   check skipped (no harness database). Same solution UID, index, symbol, shape,
   grid and launch words, with distinct object digests to disambiguate R. Validate
   the normal library path and replay its packets in-process at the same addresses.
2. Before timing: exact arithmetic sanity fill, nonreplicated and repeated-column
   adversarial fills, finite outputs, three repeats, bitwise full-D comparison
   to current C, plus actual order/identity checks. Treat refusal, truncated or
   contradictory records and wrong actual paths as errors; mutation-test them.
3. GPU lock and idle check per eight-block batch. 24 blocks per cell (40 gate128).
   A, C, R, N (= another A), cyclic shifts of A C N R and their reversals,
   append mirror. Every comparison is ABBA or BAAB; exact sequence or **no**
   result. Warm each slot, use seven equal-size HIP-event sub-batches, short
   inter-slot gap. No slow-slot rejection, post hoc stopping or singleton slots.
4. Per block take the mean of each arm's two slot medians. Primary delta =
   median paired latency ratio minus one, exact two-sided ≥95% sign interval
   (blocks assumed independent). Report block sample SD, A/A signed and absolute
   median, sensitivity to event means, positions and locks. Require the whole
   interval within ±one fresh A/A block SD and A/A centered within that band
   for a noise-band tie; distinguish resolved signs even inside the band. If
   A/A SD exceeds 1 pp, do not widen the acceptance band: unresolved. A resolved
   gain is not a tie; a resolved positive shift is not zero. No pooled enable.
   This is a device experiment, not an end-to-end dispatch cost or regression suite.

## CPU evidence before launching

[V] `../tools/col_ring/` is the experiment directory. From this worktree run
`build.sh native`, `build.sh baseline`, `build.sh ring`, `build.sh client`.
Native, client and overlay based on `6a62488a359`; no edits to installed or tracked
library files. `build.sh:generate` uses the private packaged Python generator,
native rocisa with `ROCISA_BACKEND=rocisa`, and four selected unmodified logic
files (names in `build.sh:baseline`). `generate.py:stage` patches only a copy,
guards on six full symbols and emits native instructions **before** scheduling.
The Python guard selects symbols, not shapes: the shape and alignment guards
are the responsibility of this private caller (`client.cpp:Problem::guard,Buffer`;
`panel.py:CELLS`). Not a production dispatcher. The same library code on an
unguarded caller could give wrong answers. No new global option or API.

[V] `generate.py:check_math,compare,linked,check` checked 7,104 transitions;
820 files each in `base`, `repeat` and `ring` (separate `build_tmp` directories).
No baseline differences (only `label_…` tokens normalized by first occurrence);
**six** changed assembly files vs ring, full changes in local `asm.diff`.
Rebuilt baseline metadata matches the corresponding full-library records except
the new local index. Four pairs of unbundled control images are byte-identical.
The address of the unique dynamic export can disassemble under its co-located
`label_ASM_Start` label. Resolve by name **and** address. Pattern check skipped:
no harness database.

|full → scoped|source index|UID|linked loop instructions (scalar), before → after|VGPR/SGPR/LDS bytes both|
|---|---:|---:|---|---|
|1514 → 13|13|497460179227107863|244 (128) → 214 (98)|254/82/25600|
|7886 → 52|13|497459763579087223|244 (128) → 214 (98)|254/82/25600|
|9468 → 91|13|497459868911618024|244 (128) → 214 (98)|254/82/25600|
|10132 → 365|248|366143595750346751|220 (104) → 190 (74)|256/82/25600|
|10475 → 708|591|366143595458132998|260 (128) → 230 (98)|256/90/26624|
|10555 → 788|671|366143595390346780|188 (72) → 158 (42)|256/80/26624|

[V] In each two-step loop: 12 fewer selects, eight fewer compares, four fewer
each of add-with-carry, subtract and subtract-with-borrow; four new `s_andn2_b32`.
In addition, four fewer `s_delay_alu` and two **more** `s_wait_alu`. Net −30
instructions, not just the −28 address operations. All six retain 64 WMMA and
24 buffer loads (40 for 10475). The interleaving of memory/LDS and WMMA changes
in five loops (`asm.diff`, compare the `buffer_`, `ds_`, `v_wmma` subsequence
between `label_LoopBeginL` and restart). Do not attribute time to SALU alone.
Keep the frozen forecasts unchanged.

## Runtime gate [M]

December 16, 2026, 06:13–06:14 PST, local RX 9070 XT gfx1201, WSL, ROCm 7.2,
runtime/driver both 70226015. HIP reports 32 multiprocessors, nominal 2520000
kHz; no clock control or live telemetry. `python3 -B run.py verify` (gate128
first), client built at `6a62488a359`, runner `846b2af35db` plus the strict
MatchingTag and teardown adaptations at this checkpoint. `run.py:main` invokes
`../codex_remap/locked.sh` for each batch, which calls `gpu-lock.sh`, tries
`rocm-smi --showuse` (unavailable with this driver) and checks for workload and
open `/dev/dxg` processes before work. The first gate128 probe was quarantined:
exit 0, but stderr reported two signals leaked by SharedSignalPool. The evaluator
now allows **only** that exact warning or empty stderr plus zero exit and a
complete successful trace. It retains any such warning locally. Reacquired the
whole gate. No timing had run.

[V/M] `client.cpp:probe`, `evidence.py:Trace.probe`: 30/30 pinned library
probes (A, C, R) with support and workspace zero, resolved UID/index, actual
`Kernel` and `Running kernel` symbols, loaded bundle, physical grid and all
204/208 argument bytes checked. Suffix `MatchingTag::Others` is part of the
expected trace, not part of the symbol (`TL/src/ContractionSolution.cpp:5245`).
Each uses the same single GEMM, no split or fixup. With shift 1, A→C/R is
`21200001→01200001` hex; with shift 2 `22200001→02200001`; gate128 retains
`01200001`. WGM word `08010008`. `N` is a second A in module replay, not a
fourth independent library probe.

`client.cpp:Image,Dispatch,replay,Inputs::validate` then loads the two
unbundled images, checks the runtime function name, replays the observed packets
(only four pointers rebound to the common aligned buffers), and compares the
actual full outputs, not just column hashes. All 10 × 3 fills × 4 arms × 3
repeats finite and repeatable, all exact integer-reference checks pass; R and
C byte-identical including general and replicated-column wide fills. Replay
general D hashes match the corresponding library calls. Inputs are dense with
alpha 2⁻¹⁰; no conversion in timing. A fails column equality on all nine
mapping-1 cells, succeeds on gate128. **C and R pass on all ten**. No row,
cross-shape or general finite-input guarantee inferred from these samples.

## Measured versus frozen [M]

**The ring is not a general parity solution.** It preserves the column contract
and removes scalar work, but the exposed-issue model overprices that work on
every cell. The smallest measured R/C is −1.701%, never close to the predicted
−5.2 to −7.4%. The gate128 **baseline column path already ties**, as expected.
R is slightly faster there, not evidence that it pays for the real repairs.

Targeted device experiment, 06:14:54–06:17:10 PST on the same local system,
baseline source `b8d9dffca67`, generator and client `6a62488a359`, runner
`f9bd6d5c2b6`, prediction `7bbfe913e27`. `python3 -B run.py bench` interleaved
the panel in 32 short lock acquisitions, 256/256 complete blocks, 2,048 slots,
14,336 sub-batches, no drops. Per lock an additional general-fill check of all
four arms passed before timing. Each slot warmed two sub-batches after 12 ms
idle. Launches per event in `panel.py:CELLS`. Device-only replay, not time
inside the public API. No counter, occupancy-in-flight or clock observation.

`python3 -B report.py --detail` revalidates [repairs](../data/codex_col_ring_gfx1201.json)
and [stress + identity controls](../data/codex_col_ring_gfx1201_controls.json).
`--archive` additionally needs `~/pt-data/codex-col-parity/raw/` and the private
build. A µs = median A slot median. All contrasts in %, including paired N/A
(same-function null); SD in percentage points. 24 blocks per row, 40 on gate128.
These are paired medians, so contrasts do not necessarily compose.

|cell|A µs|N/A signed; median abs; SD|C/A|pred R/C → observed|pred R/A → observed [95%]|R/A SD|verdict|
|---|---:|---|---:|---|---|---:|---|
|bb512|34.04|+0.000; 0.686; 1.184|+2.727|−5.379 → −1.059|−4.306 → +1.785 [1.345,2.153]|0.939|noisy|
|fb512|34.24|+0.064; 0.819; 0.964|+2.169|−5.379 → −0.283|−4.349 → +1.770 [1.224,2.225]|0.942|loss|
|ff512|34.17|+0.161; 0.717; 0.831|+2.088|−5.379 → −0.262|−3.778 → +1.822 [1.552,2.145]|0.689|loss|
|kv2048|172.33|+0.180; 0.842; 1.306|+0.325|−6.264 → −1.701|+1.490 → −1.418 [−2.035,−0.552]|1.224|noisy|
|kv8192|611.43|+0.093; 1.161; 1.600|+6.312|−6.264 → −0.390|+0.154 → +5.397 [4.644,7.051]|2.061|noisy|
|q512|168.72|+0.240; 0.739; 0.915|+4.374|−7.389 → −0.155|−4.407 → +4.017 [3.556,4.964]|1.292|loss|
|gate512|521.94|−0.086; 0.854; 1.037|−1.079|−7.389 → −0.247|−8.843 → −1.173 [−1.981,−0.593]|1.058|noisy|
|bigq512|827.17|−0.167; 1.146; 1.643|+4.872|−7.418 → −0.466|−1.354 → +4.286 [2.763,6.201]|2.667|noisy|
|biggate512|2448.31|+0.942; 1.531; 2.698|+10.454|−7.418 → +0.547|+3.516 → +10.880 [9.721,12.493]|2.297|noisy|
|gate128|216.17|+0.015; 0.079; 0.152|+0.037|−5.216 → −0.170|−5.216 → −0.137 [−0.164,−0.080]|0.160|small gain|

`report.py:interval,contrast,verdict` uses ranks 7/18 or 14/27. Noisy means
the A/A SD exceeds 1 pp: **not a tie**, even for a one-sign interval. Human
review: every R/A point except gate128 exceeds one paired SD in magnitude.
R/A on gate128 is below one SD in magnitude but its interval excludes zero and
extends just outside the symmetric noise band. C/A there is **+0.037%
[−0.044,+0.104]**, within ±0.152%, and the launch and outputs are identical.
For the five true repairs, A differs from column zero in 427840, 431104,
436160, 30720 and 137472 elements respectively (first failing columns
64/64/64/128/128); four stress pins first fail at 256. These are positive
controls for the column test, not kernel validation failures.

|cell|R/A mean ± SD|slower blocks|event-mean sensitivity|matched slot positions|R first / A first|lock-median range|
|---|---|---:|---:|---:|---|---|
|bb512|+1.766 ±0.939|24|+2.147|+1.994|+1.660 / +1.928|+1.346…+1.961|
|fb512|+1.837 ±0.942|23|+1.949|+1.817|+1.515 / +2.067|+1.487…+2.205|
|ff512|+1.794 ±0.689|24|+1.893|+2.098|+1.691 / +1.875|+1.508…+1.982|
|kv2048|−1.316 ±1.224|2|−1.288|−1.632|−1.258 / −1.418|−1.647…−0.723|
|kv8192|+5.721 ±2.061|24|+5.010|+5.336|+5.909 / +5.397|+5.041…+5.945|
|q512|+4.245 ±1.292|24|+3.979|+4.173|+3.853 / +4.485|+2.964…+5.145|
|gate512|−1.196 ±1.058|3|−1.297|−1.341|−1.352 / −0.778|−1.894…−0.710|
|bigq512|+4.020 ±2.667|21|+3.645|+4.198|+4.778 / +3.695|+3.453…+5.556|
|biggate512|+10.839 ±2.297|24|+10.979|+10.493|+10.932 / +10.880|+10.517…+11.314|
|gate128|−0.128 ±0.160|9|−0.099|−0.136|−0.156 / −0.103|−0.201…−0.058|

[D/H] All ten R/A signs survive these checks. Only three or five lock clusters
exist; the block intervals need not have nominal coverage with correlated drift.
In particular kv2048 C/A has changed from the historical +8.272% to +0.325%
[−1.189,+0.974]. Its absolute R/A improvement cannot be attributed to scalar
folding relative to a historical run. On kv8192 and biggate512 the ring does
little despite reducing the inner loop; concentration and cross-tile reuse
remain candidate mechanisms. No evidence here distinguishes cache from GDDR.

[V] `python3 -B test_evidence.py --local` replays every raw probe and slot
against the portable result, exercises a position-only drift null and rejects
bad identities, validation/extent contradictions, impossible first differences,
wrong paths or grids, truncated or reordered slots, and malformed timings. Without
`--local` it uses only the published panel. Reader: `evidence.py:Trace` before
`report.py:validate,contrast`; no partial-block sensitivity path.

## Independent follow-up: preserve the *sequence* of starts [P]

Frozen after `86d25580d3a`, before coding or running the placement edit. Peer
still at the shared base when deriving this. The first edit removed address work
but almost none of the penalty. Hold the **original** inner loop fixed now. Test
the `WGM → issue cohort` edge, not another instruction variant or search.

[D] WGM 8 generates a run of `b = min(Y,8)` consecutive groups at fixed x,
varying y. Here b is 2 or 8 and divides both X and Y (`KWA:graWorkGroup`,
`G/Components/WorkGroupMappingAlgos.py:DefaultWGM`). For a complete b×b square
write `(x,y)=(bx₀+i, by₀+j)` with j varying first. Ordinary A's click is
`(by₀+j) mod U`; the current column mode C has `(bx₀+i) mod U`. The same phase
now repeats b times in a row. The cap idea in `uso-column-mode.md:449–462`
alone leaves that run intact. The following cap instead follows the **local**
WGM band; it is deliberately smaller than global Y for 10132.

* **F**, matched-order reference: set U to b on mapping 0. This yields click i.
  Use the fixed-argument hook only to supply this host word in the experiment
  (`TL/include/Tensile/AMDGPU.hpp:434`, `TL/src/ContractionSolution.cpp:1689–1715`).
* **T**, graph edit: exchange the low `log₂ b` bits of the two workgroup
  coordinates just after `DefaultWGM`, using `delta=(x xor y)&(b−1)` and XORing
  it into both, leaving the same b-click word as F. This is an involution:
  same output tiles, no aliases or holes, no input transpose. Click j is now a
  function of **destination x only**. Therefore T and F must agree in every D
  byte. T restores A's exact ordered click stream when Y=b and a common
  translation modulo U per square otherwise. Neither preserves which operand
  gets temporal reuse. No address-ring edit, packing or solution substitution.
  The y=1 gate128 **bypasses** the edit; it is already safe. Predict A=C=T
  exactly there and do not retime an unchanged launch.

[H] Model the local loss as equal log-time cost per displaced phase bit.
`D=min(X,U)` distinct M phases span `log₂ D` bits: `log₂(D/b)` excess high bits
and `log₂ b` displaced lane bits. F removes the former; T also restores the
latter. For measured primary C/A ratio `r`, **F/A = r^(log b / log D)** and
**T/A = 1**, T/F the reciprocal of F/A. This is a structural partition of
the previous measured penalty, not a fit or a new observation. T/A is a pure
prediction that matching local issue sequences is sufficient. No price for
four setup instructions, changed simultaneous B reuse, or variation of absolute
phase across different squares. A persistent loss refutes sufficiency.

|cell|prior C/A %|b / D|pred F/A %|pred T/F %|pred T/A %|
|---|---:|---|---:|---:|---:|
|bb512|+2.727|8/16|+2.038|−1.998|0|
|fb512|+2.169|8/16|+1.623|−1.597|0|
|ff512|+2.088|8/16|+1.562|−1.538|0|
|kv2048|+0.325|8/8|+0.325|−0.324|0|
|kv8192|+6.312|8/8|+6.312|−5.937|0|
|q512|+4.374|2/32|+0.860|−0.853|0|
|gate512|−1.079|2/32|−0.217|+0.217|0|
|bigq512|+4.872|2/32|+0.956|−0.947|0|
|biggate512|+10.454|2/32|+2.009|−1.969|0|

Protocol: fresh A, F, null A, T (same four physical slot labels `A,C,N,R`
in the reused client; in this panel only, **C means F, R means T**). Exact
assembly scope of five pins, no hot-loop change. Same per-cell gates, three
eight-block locks each and frozen analysis as above. Double the number of
launches per sub-batch uniformly to reduce short-event noise. F is the same
summation-order control required for direct byte verification of T, not a
winner selected from tested settings. Only T vs F and A are contemporary;
comparison to uncapped C outside 10132 must remain historical. No further
knob trials contingent on the outcome.

## Follow-up evidence: separating the cap from the transpose

**Result [M].** No universal parity. The useful observation is the **cap alone**
on a two-column-tile stress regime. On 10555, gate512 and bigq512 gain and
biggate512 ties under F. The q512 null fails the predeclared 1 pp ceiling.
These are fixed stress pins, not dispatch recommendations. None of the five
original repairs earns a tie: four noisy and one clear residual loss. Gate128
remains an identity, not a beneficiary of this new edit.

### Verification [V/M]

Forecast `69643e459ce`, code `bbcaa6b1502`, same source and local device as
above. From `tools/col_ring`, `./build.sh square` then with `COL_PANEL=square`:
`python3 -B run.py verify`, `python3 -B run.py bench`, `python3 -B report.py
--archive --detail`, `python3 -B test_evidence.py --local`. CPU reproduction
from git: omit `--archive` and `--local`. No new sweep, clocks or counters.

* `square.py:check_map,stage,compare,check` enumerated the 1,888 issued groups,
  including bands beyond the first eight y tiles. No hole, duplicate or relative
  phase error. Five of 820 regenerated assembly files changed vs the repeated
  baseline. Each had one insertion of four data operations (scratch s16, tiles
  s2/s3 in the linked instructions), three `s_wait_alu` and one `s_delay_alu`.
  Unchanged loop bodies, resource declarations and solution records. No setup
  ISA change for F. Guarded by the exact experimental panel, **not** safe on an
  arbitrary shape dispatched to the specialized T image.
* `run.py:invoke`, `layout.py:SquareCell`, `evidence.py:Trace.probe,replay`:
  06:26–06:27 PST, December 16, 2026. 27/27 library probes. Actual F/T words
  `01080001` (FP8), `02080001` (10132), `02020001` (10555), with the same
  index, UID, symbol, grid and WGM as A; T has a different object digest.
  A and N fail the replicated-column clause on the same numbers of elements
  as before. Every F/T column passes. All 324 replay validations pass, including
  F vs T full-byte identity on every fill and exact reference on all arms.
  The fixed argument is a way to exercise the predicted **word**, not an
  implementation recommendation or a new environment flag.
* 06:28:01–06:32:01 PST. The locked idle check declined before q512 chunk 0
  and kv8192 chunk 2. Resumed with the same command after yielding, retaining
  the first 5 and then 22 complete batches. 27/27 completed, 216 blocks,
  1,728 ordered slots, 12,096 sub-batches and 108 general-fill prechecks.
  Zero dropped blocks. Raw and portable reducers agree. The warning policy,
  position balancing, block estimator and sign intervals are unchanged.

### Predicted → observed [M]

[Repairs](../data/codex_col_square_gfx1201.json) and
[stress pins](../data/codex_col_square_gfx1201_controls.json). Same units as
the ring table. A=SU-on, F=band cap, T=cap and transpose, N=another A. **In
these two files only**, physical C is F and R is T. All T/A predictions were
0%. The verdict column refers to T/A, not F/A. Each CI is over 24 blocks.

|cell|A µs|N/A signed; median abs; SD|pred F/A → observed [95%]|pred T/F → observed [95%]|T/A [95%]|verdict|
|---|---:|---|---|---|---|---|
|bb512|32.98|+0.054; 0.565; 1.892|+2.038 → +1.471 [0.598,2.310]|−1.998 → +0.096 [−0.415,0.740]|+1.284 [0.660,2.077]|noisy|
|fb512|33.10|+0.467; 1.554; 2.121|+1.623 → +0.682 [−0.559,1.860]|−1.597 → +0.221 [−0.499,0.650]|+1.023 [−1.128,1.916]|noisy|
|ff512|33.21|−0.118; 1.001; 1.699|+1.562 → +0.564 [−0.299,1.403]|−1.538 → −0.028 [−0.427,0.605]|+0.709 [−0.442,1.588]|noisy|
|kv2048|172.54|−0.041; 1.378; 3.657|+0.325 → +1.851 [1.008,2.608]|−0.324 → −1.162 [−2.001,−0.514]|+0.473 [−0.870,1.920]|noisy|
|kv8192|623.41|−0.036; 0.472; 0.774|+6.312 → +6.592 [5.968,7.050]|−5.937 → −2.895 [−3.083,−2.414]|+3.453 [3.100,3.975]|loss|
|q512|168.96|+0.082; 0.383; 1.058|+0.860 → −1.092 [−1.478,−0.553]|−0.853 → +0.013 [−0.445,0.556]|−1.119 [−1.574,−0.294]|noisy|
|gate512|525.10|+0.243; 0.450; 0.956|−0.217 → −1.480 [−2.045,−1.062]|+0.217 → +0.006 [−0.220,0.316]|−1.449 [−2.253,−1.176]|gain|
|bigq512|833.93|+0.143; 0.479; 0.703|+0.956 → −1.297 [−1.676,−1.123]|−0.947 → −0.318 [−0.645,0.020]|−1.471 [−1.742,−1.305]|gain|
|biggate512|2503.89|+0.081; 0.535; 0.862|+2.009 → +0.034 [−0.695,0.435]|−1.969 → +0.484 [0.008,1.168]|+0.549 [0.180,1.065]|loss|

|cell|T/A mean ± SD|slower blocks|event-mean sensitivity|matched slot positions|T first / A first|lock-median range|
|---|---|---:|---:|---:|---|---|
|bb512|+1.404 ±2.015|20|+1.031|+1.414|+1.367 / +1.195|−0.290…+1.690|
|fb512|+0.647 ±1.964|17|+0.790|+1.205|+0.796 / +1.111|−1.185…+1.507|
|ff512|+0.559 ±1.767|16|+0.808|+0.508|+1.025 / +0.482|−1.634…+1.379|
|kv2048|+0.510 ±2.602|16|+0.122|+0.622|+0.107 / +1.108|−0.285…+0.865|
|kv8192|+3.462 ±0.742|24|+3.616|+3.474|+3.720 / +3.208|+3.208…+3.796|
|q512|−0.970 ±0.956|5|−0.773|−0.975|−1.119 / −1.253|−1.332…−0.930|
|gate512|−1.534 ±0.854|1|−1.570|−1.783|−1.369 / −1.566|−1.529…−1.334|
|bigq512|−1.589 ±0.827|1|−1.738|−1.410|−1.668 / −1.432|−1.776…−1.404|
|biggate512|+0.442 ±1.061|19|+0.375|+0.526|+0.494 / +0.640|+0.211…+0.990|

[D/M] On 10132, X=8 so F and uncapped C access the same K steps: the
truncated bits of x were already zero. This is an order identity, **not** a
packet identity. On kv8192 the transpose wins against F in 24/24 blocks and
loses to A in 24/24. Matching the start sequence up to translation is not
sufficient. On 10555, Y=b=2 gives an even stronger counterexample. The exact
sequence is restored, yet the **incremental** T/F intervals at gate512 and
bigq512 are inside the fresh null band and include zero, and T/F is a small
loss at biggate512. For that last cell even T/A's positive interval protrudes
past the null band, whereas F/A's entire interval is inside it. These are
within-panel contrasts; no parameter search or post-hoc winner policy.

|10555 cell|F/A mean ± SD|slower blocks|event-mean|matched positions|F first / A first|lock medians min…max|
|---|---|---:|---:|---:|---|---|
|q512|−0.983 ±0.895|4|−0.840|−1.273|−1.317 / −0.928|−1.443…−0.708|
|gate512|−1.531 ±0.858|1|−1.687|−1.614|−1.419 / −1.602|−1.732…−1.222|
|bigq512|−1.287 ±0.532|1|−1.487|−1.238|−1.567 / −1.169|−1.603…−1.202|
|biggate512|−0.140 ±0.848|13|−0.142|+0.107|−0.027 / +0.451|−1.042…+0.236|

[H] The cap cuts B's lockstep multiplicity from 32 to 2 on 10555 without
changing the b-long local phase run. This is consistent with improved B reuse,
**not proof** of a cache or channel mechanism. The equal-log-bit model is wrong
even in sign at bigq512. Biggate512 C/A +10.454% in the first panel versus F/A
+0.034% in the second is a **historical** difference of 10.420 pp, not a paired
measurement of F/C. One of the three F/A lock medians is outside ±0.862%; the
block-level tie should not be read as a cross-session guarantee. There is no
basis for a general change on FP8, a different K, or gfx1260.

### Graph artifacts [V]

`tools/col_ring/edits.py:check_freeze,measurement,location,record` recomputes
the forecasts at the original precision, checks the note tables, validates
each full log and round-trips its exact 1-based JSON line span. Run `python3
-B edits.py` then `COL_PANEL=square python3 -B edits.py` from that directory
(`--write` regenerates). [Ring](../graph/edits/codex-col-parity-ring.json)
reports R/C and R/A plus the contemporary C/A control, [band](../graph/edits/codex-col-parity-band.json)
reports F/A, and [square](../graph/edits/codex-col-parity-square.json) reports
T/F and T/A. The cap is an intervention with its own frozen forecast, not a
third acquisition. Never count common slots twice or train against the same
cell's future outcomes. `CUOccupancy` is metadata printed at
`TL/src/ContractionSolution.cpp:2437`, not measured simultaneous residency.

## Comparison with the independent design [V/D]

First read after both local forecasts and both measurements were committed.
Peer `pt/uso-col-parity` forecast `908e3dc289a:polymorphic-tensile/notes/uso-col-parity.md:77–149`,
code `d8dfa72072e:TL/src/ContractionSolution.cpp:calculateAutoStaggerU`. Its E1
caps the **global** start count at the next power of two covering the old N-axis
count, and only when this reduces the new M-axis count. F caps to the **local**
WGM band, T also changes issue order; R changes neither count nor order. E1
and F independently reach the same words on the three FP8 pins and 10555. E1
predicts parity there, F predicts a residual. The joint test at biggate512
favors E1's prediction (F/A tie); neither predicts the gain on bigq512. My FP8
null is too wide to adjudicate parity. No inference about peer measurements.

On 10132 E1 retains 32 and F packs 8; both address the same eight x phases.
The structural bound on the number of distinct orders is real. It is **not**
a proof that a latency target is impossible: changing only their placement
already moves kv8192 by −2.895% at fixed order count. Both tracks agree that
gate128 needs no intervention. The peer's cross-library median absolute null
and this study's same-function block SD are different tests; don't pool them.

## Product transfer boundary [P]

Transfer only F's already-measured SU=2 **word** to a fork-only, narrowly
guarded host patch for the three qualified 10555 cells. This is an alternative
to E1 on the same cells, **not** a second speedup to stack. Exclude q512
(failed noise threshold), the FP8 and 10132 cells and all other incumbents.
No production enable for the ring or transpose. No change to the estimated
kernel delta or new timing. With default overrides the patched host must
emit the archived F packet on those three exact calls, and the archived C
packet on q512, kv8192 and gate128. Require A unchanged everywhere. Validate
the actual library dispatch with no fixed stagger and compare its output to
the recorded bytes by digest. A host-only change need not be free at the API;
this project measures no dispatch overhead.

## Reader audit and alternate null [V/M]

`pt/codex-review-2` revision `07dc320e96c`, `polymorphic-tensile/notes/codex-review-2.md`
rounds 52/57 and `tools/codex_review_colreader.py`. Replayed its portable and
raw negative tests against `dd2e39bda05` and the corrected working tree:
**6/32 accepted → 0/32** on **each** panel, positives intact. Both local and
published checks passed without replacing a measurement. Reproduce with
`COL_PANEL=ring python3 -B <review-tools>/codex_review_colreader.py
<tools/col_ring> ~/pt-data/codex-col-parity/raw` or `square` and `square/raw`.

* `evidence.py:exact_hashes,Trace.validation` reconstructs the complete integer
  D and column zero independently (periods 7 and 10 from `client.cpp:leftValue,
  rightValue,Inputs::validate`). A single matrix digest cannot describe two
  column hashes or mismatch summaries within a trace. `Trace.probe` checks
  disjoint extents, not just distinct bases. `event_time` round-trips the
  printed times through the **float** milliseconds in `client.cpp:replay`.
* `report.py:PUBLISHED,validate` pins the build, device and separate canonical
  manifest digest to the two captured experiments. Changing the archived build
  requires explicit review and new commitments. This is not a signature of
  arbitrary new runs; `run.py:fingerprint,read_gate` and `report.py:collect`
  check the underlying objects and local commitments. `test_evidence.py` covers
  all six mutations independently.
* Sensitivity only (`report.py:contrast`, same blocks, replace A with N). On
  biggate512, **T/N +0.713% [−0.052,+0.904] is unresolved**, unlike the primary
  T/A interval. Do not generalize that loss. F/N −0.176% [−0.419,+0.358]
  remains inside ±0.862%; F/N gains on gate512 and bigq512 are −1.803% and
  −1.426%. T/N on kv8192 remains +3.566% [2.944,4.242].

The [recovery pattern](../graph/patterns/col-band-cap.json) reports the original
prediction, **historical** change in relative cost, fresh F/A comparisons,
and both noise floors. Its eligible cells are a review boundary, not a fitted
rule; keep the two panels together for held-out testing.

## Guarded host transfer [V/M]

`pt/handoff-col-band-cap` fork-only series, base `565a7044fb6`, implementation
`c2208e89851` (`TL/src/ContractionSolution.cpp:useTwoTileColumnBand,calculateAutoStaggerU`),
test `63e38335903` (`TL/tests/ContractionSolutionCoverage_test.cpp:ColumnBandUsesTwoStartsOnlyOnQualifiedLaunches`),
[handoff](../handoff/col-band-cap.md) `6a55be3ebd7`. The implementation and
unit test live only on that branch. Only the research note, handoff and
reproduction artifacts are on this branch. A review candidate, not an
upstream PR. The eligibility list follows the predeclared noise test, not a
new fit. It does not test other shapes, other solutions, or a heuristic.

`tools/col_ring/build.sh handoff` made a second Release tree; rebuilt the host
after the edit. `build.sh coverage` followed by the standalone `coverage`
binary ran all 31 host tests in that translation unit, 8 suites, 0 failures.
The new test loaded against the original host fails on three expected
triples and packed words. Local `.text` +672 bytes and ELF file +688 bytes;
GPU images untouched. No additional performance measurement.

December 16, 2026, 06:44:04–06:46:22 PST, same local GPU and ROCm. With
`COL_PANEL=square` then `ring`, `python3 -B hostcheck.py --acquire` under
one lock per cell. `hostcheck.py:invoke,check,verify` uses the measured
frontend and original unmodified control library, links the alternate
TensileLite host, and sets **no fixed stagger**. For each cell two general
library probes (A, uso=2) and one uso=2 replicated-column probe. The latter
client differs only in the two fill selectors (`build_column_probe`).
All 18 actual launches matched the forecast index/UID, kernel, grid, argument
bytes after pointer normalization and full/column-zero digests. All six
replicated-column scans found zero differing elements. This tests the host
transfer; repeats and paired device timings remain those above.

* [Eligible](../data/codex_col_band_host_cap.json), lines 2–25: gate512,
  bigq512, biggate512 → `02020001` (F). A remains `22200001`.
* [Excluded](../data/codex_col_band_host_unchanged.json), lines 2–25: q512 and
  kv8192 → `02200001` (C), gate128 → `01200001` (A=C).

Run `hostcheck.py` without `--acquire` to replay the archived probes on CPU
in each panel. The scoped build path is replaced by `$BUILD` in the transcripts.
The archived host digest is pinned separately in the reader; any different
build needs a new provenance review. Both original build fingerprints still
agree. Reader regressions and external binding tests pass. The independent
review marked the 06:39 findings closed (`pt/codex-review-2`, `e390151a453`,
`polymorphic-tensile/sessions/codex-review-2/STATUS.md`, rounds 59–60).

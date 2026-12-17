# Does concurrent demand change the price of losing K-start spread?

**A1 withdrawn before acquisition.** The 22:06 targeting directive in
`orchestration/specs/graph-predict-5.md` assigns item A to **MI300X**.
No gfx1201 timing or carry-over of constants. T0 and review-6 R1–2:
register the gfx942 image, physical reference, reducer and three-constant
law together and wait for explicit steering. The new panel will be gfx942
only. Coordinate with item B by macro key, UID and symbol. Proposed partition:
A uses FP16 TN from shipped M/N/K entries, with GSU1, no Stream-K;
B gets priority on any reserved keys. Not a panel registration or price.

## A1. Registration for steering, before acquisition (December 16, 2026)

**Question [hypothesis].** When the same reader issues more independent
loads before using them, does concentrating their row starts cost more?
How much of that *absolute time gap* survives independent arithmetic?
This is a performance edge, not an instruction to enable or select a kernel.
Paths are relative to `polymorphic-tensile/` except `O/` = `shared/origami/`.
See `graph/edits/codex-demand-probe.json` for the graph cut and predictions.

**Prior exposure [reported].** `notes/graph-origami.md` §§9–13 and
`notes/claude-steer.md` S7: on F, two moves were attenuated to prologue
effects. On M4 the fully exposed prediction had the wrong sign.
`14ccb8ecc1a:notes/codex-origami-ext.md` S4 and S6.3: the first reader had
no resolved baseline effect, the second did, but changed geometry as well
as issue pattern. Sometimes a no-load loop took longer than the loop with
loads. None of these timings sets the new coefficients. E, F, STRUCT, M4,
both previous readers and their controls are exposed. The new experiment
is a private vector reader, not a GEMM. No panel timing or prediction is an
input to it. No automatic search, substitution or counter-based cache claim.

### Geometry and independent variables [registered]

* One gfx1201 image, 32 workgroups of 128 lanes. Each has disjoint panels
  of 64 rows. Each K step reads 128 B per row, i.e. four 16 B vectors per
  lane. Burst **1 or 4**: consume each vector separately or issue four
  before consumption. Same lane addresses, byte count and FLOPs; inspect
  actual issue/wait order on CPU before running. Not an observed queue
  depth. Scheduling and register use may also change with burst.
* Cross burst with **4, 8, 16 KiB** logical row pitches, **4, 32, 160 MiB**
  of distinct useful reads, and **0, 32, 384** extra FP32 FLOP/B, four
  independent FMA chains, two rounds per FLOP/B per vector. Loop whole
  panels at 32 and 160 MiB. For the 4 MiB L2 diagnostic visit only the
  first 16 steps (2 KiB) of every row in one panel; no L2 coefficient.
  Capacity classes are hypotheses for warmed buffers, not counters.
* Five actual-load arms: spread S (rotate step by workgroup mod 32, mod 16
  at 4 MiB), aligned A, the same two with +128 B physical row padding
  (PS, PA), and a hot arithmetic reference H. H executes the same burst,
  loads, addressing and FMAs, but masks vector addresses into a repeated
  4 KiB page; no branch to a no-load loop. Its time is **not** a lower
  bound. On the unpadded cells the extension's normalized row-head
  concentration is 1 aligned, 0 spread (1/31 for 4 MiB). With padding
  each 64-row panel covers all 32 bins in both orders. This is a proxy,
  not an assumption about physical address decoding. See
  `O/src/origami/gemm_extensions.cpp:phase_histogram_t` on the extension branch.
* Independent physical check: the advertised FP32 peak is 48.7 TFLOP/s
  (AMD Radeon RX 9070 XT specifications, **Peak Single Precision Compute
  Performance**). At 384 FLOP/B, even 50 TFLOP/s (rounded up) needs
  `useful_bytes * 384 / 50e6` microseconds. This conservative reference
  assumes no overclock and counts the forced vector FMAs only. Also require
  the **measured** incremental hot time `H(I) − H(0)` to dominate the
  unloaded-math reader times, not just the theoretical work count. Never
  silently clamp H to S, or take a slower reference as proof of hiding.

### Acquisition, noise and stopping [registered]

One acquisition in nine short lock windows, one per (size, pitch). Check
SMI and idle processes before and after each window, retain nominal clocks
and UTC bounds. Require CPU comparison of every output of every arm before
timing that window. Per window: nine blocks, cyclically rotate the six
(burst, intensity) pairs and the five arms; each five-arm order followed by
its reverse. Two warm and four event-timed identical launches per slot.
For each arm average its mirror pair within block. Reject missing, reordered,
extra or failed slots, negative/zero/nonfinite times, wrong image, path,
platform or verification. Record any interruption; resume only a not-yet-
started window. No optional repeats after inspecting outcomes. No changing
thresholds, adding pitches or shopping for another reference on a null.

For each size, pitch, burst, intensity, use nine paired block values:

* `pad = PA−PS`, `g = A−S−pad`, `r = g/S`. Absolute floor (µs) is the
  maximum of `sd(g)` (sample), `abs(median(pad))`, `0.01 median(S)` and
  the median over blocks of the largest absolute mirror difference / 2
  across S,A,PS,PA. A positive signal requires median `g` above this floor
  and at least 8/9 strictly positive blocks. Negative analogously. Report
  signs, floors, SD and the full cross, including failures. These are
  engineering gates, not family-wise hypothesis tests.
* At zero math test higher demand by the block difference `r4−r1`. Use
  the same sign rule and a floor of max(sample SD of differences, root
  sum of squared relative floors `floor / median(S)` of the two bursts).
  A size admits a demand slope only with positive differences on ≥2/3
  pitches and no resolved opposite, and a positive high-burst baseline
  on ≥2/3 with no opposite. The same ≥2/3 baseline gate applies to the
  low endpoint; otherwise its contribution is zero **by exclusion**.
  Per admitted endpoint use `median_pitch(median_block(r))` across **all**
  three, not just the successes. Require `high > low >= 0`; otherwise
  reject the size. Rejected sizes do not identify a new price. Notify
  steering separately for 4 MiB if either baseline gate passes.
* For a priced endpoint, ask about exposure only at **384**. 32 is a
  fixed intermediate diagnostic, not another chance to pass. At all three
  pitches the 50 TFLOP/s time must exceed both median zero-math times;
  in ≥8/9 blocks require `max(A0,S0) < H384−H0 <= min(A384,S384)`.
  Require resolved positive gaps at both 0 and 384 on all three and each
  `median(g384)/median(g0)` in (0,1]. Use their median. Otherwise exposure
  is **unidentified**, not measured zero; retain strict maximum. Ratios
  above one are a model failure, not a reason to clip or drop a pitch.

### Graph weight [hypothesis fixed before the probe]

The `ext+demand` switch replaces, not compounds, the two earlier excess
rates. No new amount for a rejected size (zero by exclusion, keep the
unaltered `ext` comparator). Use 32 MiB for MALL and 160 MiB for DRAM.
Linearly interpolate service excess and **exposed excess** (service ×
exposure) separately through the origin and through 64 and 256 KiB of
issued bytes, saturating above the last probe. These knots are
`32 × 128 × 16 × burst`. The GEMM proxy is L2 miss bytes per lockstep
cohort step, `miss_bytes / (rounds × ceil(K/DU))` for static GSU1.
Whole-step demand is an upper proxy: no claim all those loads overlap.

For unscaled per-iteration memory times `L, M, D` and concentration `C`,
use `raw = max(L,M,D)`, `scaled = max(L,M(1+C*xM),D(1+C*xD))` and
`leak = C max(M*yM,D*yD)` for service excesses x and exposed excesses y.
Use scaled in place of the old memory maximum. In the overlapping main
loop replace `max(scaled, compute)` by
`max(scaled, max(raw,compute)+leak)` before the usual efficiency factor.
For additive PGR≤1 leave composition alone. No duplicate charge or L2
penalty. Compute all four arms on the same graph-closed endpoints; no
selector. Unknown coefficients stay null in evidence. Even a completely
unidentified probe will get a prospective **ablation**, not a claim for
the hypothesized mechanism. Only a new panel can test transfer.

**Coordination.** Request steering approval here before probe timing.
Item B has first claim on its registered split UIDs. Item A will exclude
them and the historical union by compiled UID and symbol, not just shape;
no need to reserve the same panel. Exact panel, inference rules, image
pins and four-arm freeze will follow, before validation or timing on it.

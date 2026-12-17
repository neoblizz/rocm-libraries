# Does concurrent demand change the price of losing K-start spread?

**Verdict (MI300X, A9–A10).** The registered probe identified no usable
demand or exposure coefficient. All 109 priced predictions were exactly
zero. The measured USO1 effect crossed one noise floor on 10 of 89 active
UIDs, but none of 20 inactive controls. Two slowdowns exceeded 11%. The
registered absolute-change contrast is positive; it does not isolate a
mechanism across these different workloads. Bitwise row and column equality
passed on all 111 tested USO1 kernels. No validated performance recovery.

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

## A2. MI300X registration — supersedes A1, before any probe dispatch

**T0–T2 and review-6 R1–3.** Request `APPROVED probe` against this commit.
No timeout. A1 had no acquisition. All new coefficients must come from
this one device class and this new synthetic reader. **No transfer from
RDNA**. The phase-four gfx942 `ext` has no camping price: use its `all`
options including reuse, fixup and queue, with zero concentration excess
(`tools/graph_origami/extensions.py:resolved_launch`). The alternative is
the same model with the following opt-in term; a null leaves it off. No
panel prices until the switch-off replay passes. No GEMM prices in this
probe. Locations below: `T/` = `tools/demand/`, `G/` = `graph/origami/demand/`.

### Test and physical reference [predictions and design]

1. One binary and one **reader kernel** with a runtime burst switch.
   `T/reader.cpp:reader,consume,window` and `G/probe-plan.json:excerpt`:
   304 groups × 256 lanes, 128 rows per private panel, 128 B per row per
   K step. One or four 16 B loads per lane **before the first wait**.
   CPU disassembly: 0x2058 returns through 0x200c (`vmcnt(0)`);
   0x2364, 236c, 2394, 239c before the branch to 0x22d8 (`vmcnt(3)`
   followed by 2,1,0). Three 64-FMAC loops including the calibration
   kernel, 192 static FMACs total. Same addresses and work; burst changes
   issue pressure, consumption order and loop control. Does not measure
   outstanding transactions. The `Trace` records `HW_REG_XCC_ID[3:0]`
   for every group in **every measured launch**, not an assumed permutation.
   Per-XCD demand is `count(XCD) × 256 × 16 × burst`, i.e. 152 or 608 KiB
   at 38 groups; retain the range, not just the chip average. L2 budget
   per XCD 4 MiB, MALL 256 MiB (`graph/origami/constants-ext.json:devices`).
2. Cross logical pitch 4096, 8192, 16384 B with 19, 152, 1216 MiB
   distinct reads and 0, 32, 384 extra FP32 FLOP/B at both bursts.
   These are 4, 32 or 256 steps total. Use complete panels of up to
   pitch/128 steps or just the active prefix. At 19 MiB, 64 KiB per
   group must fit its actual XCD (fewer than 64 groups). At 152 MiB,
   512 KiB per group fits the chip's last level but not all L2s. The last
   frame exceeds 1 GiB. These are capacity proxies, not hit counts.
   Five arms, exactly A1's S, A, PS, PA, H, with the same addresses for
   single/quad issue. For the 4-step diagnostic spread starts mod 4,
   elsewhere mod 32. Across 304 groups, 16 bins have 10 starts and
   16 have 9, so spread C is `1/(31×361)` for the two non-L2 sizes
   (`O/src/origami/gemm_extensions.cpp:phase_histogram_t`). Aligned C=1,
   padded C=0. This row-head proxy may fail under physical address hashing.
3. `Trace::sample` brackets work with `s_memtime` and `s_memrealtime`.
   Use summed cycle/tick ratios × HIP wall-clock MHz, not cross-XCD
   timestamp differences. One wave64 per SIMD on average
   (`304×4 waves / (304×4 SIMDs)`). `O/include/origami/hardware.hpp:get_valu_cycles_per_instruction`
   gives four issue clocks. At I FLOP/B, per wave `n = useful_bytes × I /
   (2 × 304 × 256)` `v_fmac_f32` instructions. Physical time `4 n /
   MHz_H` µs with the measured H clock. Independent validation: each block
   has a mirrored calibration at 16,384 and 262,144 FMACs using the same
   chains (`T/reader.cpp:Math::issue,calibrate`); compare 4 Δn/Δt to
   MHz_H. Require both this ratio and `(H_I−H_0)/physical_time` within
   25% of one. Require **both** incremental hot and physical time above
   both zero-math readers, and incremental hot not above either loaded
   reader, in ≥8/9 blocks for dominance. No no-load 'floor'. Report
   ineligibility; no clipping or changing intensity.

### Admission and closure [registered before timing]

* `T/identify.py:observations,contrast,compare` implements A1's nine-block
  mirror, pad-adjusted `g`, `r`, SD, 1% and mirror floors, 8/9 sign and
  higher-demand `r4−r1` tests. Extra veto: PA−PS must not itself resolve
  at max(SD, 1% median PS, median half-mirror range of the pad arms).
  Demand separation requires smallest high-burst bytes ≥ twice largest
  low-burst on any XCD within each zero-math contrast. Use separate
  pitch gates at each size. The L2 candidate for steering is burst 4 at
  zero FLOPs: at least two positive, no significant opposite, all padded
  null, all below the per-XCD capacity. **No L2 price here.**
* **Two demand slopes**, one each at 152 and 1216 MiB. `admission` requires
  ≥2/3 positive high-burst and ≥2/3 positive paired pressure signals, no
  resolved opposite, separation and no resolved pad at either burst for
  any pitch. Use the median of all three median paired differences divided
  by `1−1/(31×361)`. These are incremental high-minus-low prices, not a fit
  to GEMM timings. Null means that switch contributes nothing. At most
  **one exposure fraction**: for both admitted levels and *all six*
  pitches at burst 4, require 384 dominance, resolved positive gaps at
  both 0 and 384, and ratios `median(g384)/median(g0)` in (0,1]. Use
  their median (`exposure`); else strict maximum. 32 FLOP/B is diagnostic.
  No greater-than-one ratios hidden by clamping. One permits no hiding.
* New transfer rule: `D = max(1,PGR) × L2_miss_bytes /
  (8 × ceil(grid/resident_workers) × ceil(K/DU))` per XCD, averaged across
  the actual model trace on a fixed GSU1 GEMM. PGR scales potentially live
  panels; this is not a claim of synchronous issue. Multiply each admitted
  slope by `clamp((D/KiB−152)/456,0,1)`. The two knots come from the
  probe's 38-group mean. The exposed excess is that product × exposure.
  Use the raw, scaled, leak and PGR composition from A1 unchanged. No
  adjustment for a counter or panel discrepancy. No slope means ext and
  ext+demand should tie, not a successful test of a nonzero mechanism.

### Single acquisition and counter check [registered]

`T/probe.py:WINDOWS,run,verified` and `T/guard.py:run,accepted`. Nine time
windows in size-major, pitch-minor order, then nine separate profiling
windows, on one MI300X. Each invokes `gpu-lock.sh`, the shared MI300X
lock, SMI + KFD-idle checks and one-second gaps. UTC start/end, image,
source, registration and plan digest per call. Only resume an unstarted
window on a pre-run busy refusal, preserving receipts. Any launched invalid
frame remains refused, never trim repeats. No retry for a weak result.
Validate every lane against CPU sums before any slot in each window. Two
warm + four event launches per slot; rotate all six burst/intensity pairs
and the five mirrored arms within nine blocks. Profile after two warms
per arm; never substitute its durations. Raw private traces reduce to
losslessly compressed transcripts and counter rows with digests. Before
scoring, publish the acquisition separately. `T/test_probe.py:Reader`
checks frame and gate failures. Build on CPU with `python3 -B T/probe.py
build` using the original private `inventory.txt`. Stage `INPUTS`, binary,
plan and lock script together. `python3 -B probe.py run SHA INDEX` (0–17);
back locally `probe.py capture SHA DIR` then `probe.py reduce SHA DATA_SHA`.

**Inventory [observed before probe, no reader dispatch].** Remote
`rocprofv3 --list-avail` under both locks, `G/counters.txt` (exact unique
`Counter_Name` lines, eight repetitions each), `G/probe-plan.json` full
inventory digest. 479 names, no MALL, INFINITY, LLC, HBM, UMC or L3_
name match. `SQ_WAVES_sum` reduces `SQ_WAVES`. Expect 1216 waves per
reader, warm hit fraction 1 at 19 MiB and H, 0 otherwise. Compare to
`TCC_HIT_sum / (TCC_HIT_sum + TCC_MISS_sum)` within 10 pp. Read-request
proxy `64 TCC_EA0_RDREQ_sum − 32 TCC_EA0_RDREQ_32B_sum` (inventory
describes 32/64 B) vs 0 or the useful bytes, ±20% of useful bytes;
does not separately account for 128 B requests or establish HBM bytes.
All 270 cells reported, not an admission gate. Item C belongs to steering.

**Panel coordination, not registration.** Reserve only bias-capable
FP16 TN Equality/GridBased for A; yield plain families to splitx. Check
T2's independent ledger, R3's extra historical keys, including plans,
compiled symbols and all counter aliases. Identity (serialized mapping,
actual packet and bitwise checks) must precede prices, never timing.

### A2a. Receipt hardening before any launch

Review-6 R5 items 9–11. `T/guard.py:pmc_file,run,capture` now hashes
the single regular counter collection **inside the lock**. It rejects
links, substitutions and extra collections. `T/probe.py:profile,reduce`
requires the two exact mangled symbols from the CPU image, all positive
consecutive dispatch IDs (including enumerated runtime helpers), a
single reader agent/queue, exact roles and grids, acquisition end no later
than publication and registration ancestry. Only `prelaunch_busy` can
resume. New plan digest `d3fda225a3423cda0698483ec80faafc7bb1a30c7171c56f519c48d4dcc37540`.
Same reader digest, same grid, same predictions and gates. Four CPU
tests pass (`T/test_probe.py:Reader`). Request approval at **this** pin.

### A2b. Two-point law and service observables — replaces A2's incremental law before timing

**T4 O1–O3.** A nonzero low-pressure penalty would be lost if we priced
only the increment. Retain A2's high, pressure, separation and pad gates.
At each eligible size set `b4=median_pitch(median_block(r4))/dC`, and
`b1=median_pitch(median_block(r1))/dC` only if at least two low pitches
resolve positive with none opposite; otherwise set b1=0 **by exclusion**.
Use `dC=1−1/(31×361)` and reject unless `b4>=b1>=0`. For each level use
piecewise linear excess through `(0,0),(152 KiB,b1),(608 KiB,b4)`, constant
above. Unidentified levels contribute zero; keep A2's one shared exposure
gate. Thus T4 replaces the three-coefficient limit with up to four measured
endpoints plus one exposure. The paired pressure test remains mandatory;
there is no alternative conditional on the result. `T/identify.py:admission,excess`
and `T/test_probe.py:Reader.test_knots` implement and replay this rule.

**O2 diagnostics, not admission conditions.** Append a separate service
pass per size/pitch (`T/probe.py:SERVICE,run`): windows 0–8 timed, 9–17
work counters, 18–26 service counters. Same frame checks. `G/probe-plan.json`
pins both inventories; `rocprofv3 -E service.yaml --list-avail` recognizes
`DEMAND_MAX_RDREQ`, max of `TCC_EA0_RDREQ` over 16 instances × 8 XCCs.
At 152 and 1216 MiB, zero math, predict (1) higher mean outstanding reads
(`TCC_EA0_RDREQ_LEVEL_sum/TCC_CYCLE_sum`) for burst 4 vs 1 in both S and A,
(2) at burst 4 higher DRAM credit stall fraction (stall cycles / cycles) and
(3) higher max/mean requests (`128 × max/sum`) for A vs S; expect no order
effect for the padded controls. If total reads are zero, ratio undefined.
The stall counter includes cycles without a read; whole-dispatch counts may
miss transient concentration. No identification of physical channel bits.
One profile sample per cell, no uncertainty claim (`T/identify.py:service`).

Five CPU tests pass. New plan `9ca1f0c6bf0e71e293a4b3405f5084aa391c50b13e8669ea65bedc9c5851b572`.
No reader dispatch yet. O4: report both structural and traced demand
coverage before pricing; do not equate traced L2 misses with measured bytes.

### A2c. Counter quarantine — reducer-only correction before dispatch

Review-6 R7 item 14. `T/identify.py:service` quarantines the entire cell's
diagnostics (raw counts and reasons only) unless both wave counts are 1216,
the stall fraction is defined and in [0,1], sum and peak are consistent
across 128 TCCs and the work totals are possible. `T/test_probe.py:Reader.test_quarantine`
exercises both wave passes and each veto. Six tests pass. This changes no
timing, admission or price and does not authorize a retry. Approval requested
on this pin, plan `e46c1f7c6017140ddfee1576ff8c50279758de03ba87e5b8d0a85b1e3c1bc050`.

**T5 final acquisition pin.** Design approved at `461c2e21081`.
`T/identify.py:service` also quarantines a negative read level directly
(`T/test_probe.py:Reader.test_quarantine`), in addition to rejection of
negative input in `T/probe.py:profile`. No quarantined value can support
a claim. Six tests pass. Plan `1d09c78785678bbf3cac7bf6cedbb56755a693980862e66c66ce3703ce72ecd5`.
Every registered window 00–26 and any interrupted attempt has environment
class **MI300X bare node** (`T/guard.py:locked,idle`); publish this label
per window with the receipts. Use T6's expanded ledger for the panel.

### A2d. Failed executable load, before any GPU dispatch

T7 approved `59a2510d330`. Window 00 **failed**, not busy; do not admit
it. Nothing ran in the reader. `G/refused.json` contains UTC, original
receipt, environment, empty output hash and full path-redacted diagnostic.
The loader could not resolve `__isoc23_strtoul@GLIBC_2.38` on glibc 2.35.
This is a dependency check before `main`, not a validation failure or a
timed result. No other attempt or later window under that pin.

**Replacement proposal to steering.** Same digest of the source, built
on the target with `hipcc --offload-arch=gfx942 -O3 -std=c++17 reader.cpp
-o reader`. CPU `ldd -r` reports no missing symbol. `T/compat.py:inspect,evidence`
checks both actual builds: entire device ISA disassembly, `.text`, `.rodata`
and `.note` are byte identical. The container hashes differ. The plan
change is strictly two digests (host executable and embedded device ELF).
No change to reader, data, treatment, guards, reducer, tests or prices.
Request explicit new acquisition approval for all 27 windows in a separate
directory. Preserve this failure alongside any accepted receipts.

### A3. Sealed acquisition [measured]

T8 approved `a493078a3d0`. `G/windows.json:toolchain,windows` binds all
27 successful new windows, environment, UTC, source/plan/receipt hashes,
the prior failed loader attempt (`G/refused.json`) and target-side toolchain
HIP 7.2.26015-fc0010cf6a, AMD clang 22.0.0git. No busy or interrupted
windows under A2d. `G/reader.json[0..8]` contains lossless timing stdout;
`[9..17]` work and `[18..26]` service counter stdout and original csv. The
rejected A2c executable was not reused. No additional launches.

**Parser correction after acquisition, before reduction.** The original
`T/probe.py:profile` rejected the exact mangled names with `.kd` suffix.
`llvm-readelf --dyn-syms` on the A2d gfx942 image lists the FUNCs at
0x1c00 and 0x1f00, their 64-byte `.kd` objects at 0xac0 and 0xb00.
`T/descriptors.py:descriptor_profile` accepts *only* those descriptors
plus the two enumerated runtime descriptors, all 186 dispatch IDs in the
exact role sequence with helper grids, distinct kernel IDs and fixed
identity per dispatch. It translates only the name field in memory into
the original parser. The sha256 is checked on the unmodified CSV before
parsing. All other checks, pressure and exposure rules are unchanged.
Replay with `python3 -B T/descriptors.py check`, then `reduce DATA_SHA`.
`T/test_windows.py:Attempts.test_descriptor_identity` exercises both passes
and refuses unsigned aliases, changed helper geometry and partial groups.

### A4. No transferable coefficients identified [measured]

`T/descriptors.py reduce 2030b852aea2bab60dd0e09eff6248a2b718f4d9` →
`G/constants.json`, SHA `0ffc8e2c33f8bf4d7d59daa6e4abfa1d9b192625bd4b295b609ec29315557afa`.
Replay identical. `cells[MiB:pitch][burst:FLOP/B]` stores medians and floors;
`pressure` stores the paired test. Entries here in pitch order 4/8/16 KiB.

| Distinct MiB | Burst 4 zero-math gap µs | Floor µs | Paired pressure pp | Pad directions at burst 4 |
|---|---|---|---|---|
| 19 | +0.085, −0.125, −0.200 | 0.168, 0.554, 0.272 | +0.07, −1.53, −3.41 | 0, 0, + |
| 152 | +0.972, −1.032, −14.769 | 1.108, 1.123, 14.739 | +2.64, −2.87, −7.67 | −, +, + |
| 1216 | +66.512, +76.605, −22.236 | 3.076, 1357.362, 37.666 | +10.16, +12.44, +4.52 | 0, −, + |

**Decision.** All 54 cells have 38 groups per XCD. Separation holds, but
only `1216:4096` has a resolved pressure increase (10.16 pp vs 1.41 pp
floor), with both zero-math gaps positive and padded order null. At 8 KiB
the very large floor remains in the result. No tier meets the pressure,
baseline and padding conditions. Keep **both b1/b4 pairs null**; one clean
pitch is not a calibration. `l2_candidate=false` (19 MiB: zero accepted
positive gaps, one pad veto) for steering's item C decision. No new L2 term.

**Exposure.** `4:384` has zero eligible blocks at all nine sites. For
example `1216:4096` hot increment 8045.78 µs vs physical 6105.84 µs,
ratio 1.318, outside the 25% band; H counter-derived clock 2060.8 MHz
vs issue-equivalent 1560.7 MHz. This rejects that reference as a way to
identify exposure; a small loaded gap is not proof of complete hiding.
`admitted.exposure=null`. Strict maximum retained, not measured zero.

**Counter diagnostics.** `G/constants.json:service_diagnostics`, arm order
S,A,PS,PA,H=0..4. Quarantine `1216:8192` and `1216:16384` at `1:384:4`
for wave-count failure. Do not use either for a numerical claim. Of 268
remaining cells, 144 hit fractions and 52 fabric proxies pass the registered
tolerances. In the predeclared zero-math non-L2 contrast, mean outstanding
read levels rose in all 12 burst comparisons (S,A × three pitches × two
sizes), by 48.04–137.31. But the burst-4 A and S stall fractions are all
zero. Max/mean A−S ranges from −0.000013 to +0.000102. These one-sample
counters support a change in pressure, not the proposed cause of the cost.
Capacity labels are not validated residency. No counter-derived price.

`graph/edits/codex-demand-identification.json` records the negative result.
The guard forces zero **incremental** price relative to the prior gfx942
extension. A prospective equality of predictions is a control, not evidence
that adding demand improves prediction. No retiming or pitch selection.

### A5. Optional native graph weight [implementation]

`O/include/origami/gemm_extensions.hpp:demand_curve_t,mechanisms_t`
accept an optional two-knot curve. Unset by default, no numeric rates
embedded. `O/src/origami/gemm_extensions.cpp:validate_demand,interpolate,trace_panels`
restrict it to 304-CU, eight-XCD gfx942 static GSU1 with reuse and camping,
derive D from actual trace counts and replace the fixed concentration price.
`trace_demand_bytes` exposes only structural traffic before pricing. No
candidate ranking. `O/src/origami/gemm.cpp:memory_latency_impl,tile_latency_impl`
carry unscaled service and exposed excess separately into the main loop,
leaving the additive path alone. `graph/edits/codex-demand-term.json`
binds the null incremental prediction to the probe commit. No compiled
hipBLASLt kernel changes. Rebuild consumers of the extended C++ structs;
the additional fields change their layout.

CPU checks: `O/tests/test_gemm_extensions.cpp` `[mechanisms]` 95 assertions
in 11 tests and `bindings/python/rocm-origami/tests/test_gemm_extensions.py`
2 tests pass. Synthetic nonzero curves exercise interpolation, saturation,
exposure, additive loops and invalid inputs. Synthetic rates are not used
in prospective estimates. Historical replay is mandatory before the panel.

**Replay [verified].** Rebuilt `1563f188173db94dabbe7dbd5f89c1744100b216`
with `tools/graph_origami/build.sh`. `T/replay.py:replay` compares the
complete encoded outputs, including refusal paths, endpoint costs and
inputs, with `009712c7438` and their primary deltas with `b002ffea126`.
`G/replay.json:support` matches 305 E, 22 STRUCT, three M4 and nine F,
339/339 with demand unset. The first replay script incorrectly required
a sliding key even on CDNA. Now require exactly the published applicability
(287 gfx1201 present, 52 CDNA absent) as well as exact values. The pinned
Python binding passes both tests. T9 approved null constants `15ac5d5179f`
and closed item C. R13 agrees on the negative; no demand win is testable.

**R13 chronology and metadata audit.** I checked the untracked approval
for `a493078a3d0` before invoking the remote command. Exact issuance time
was not recorded, so that ordering is **not independently verifiable**
from Git timestamps. First remote start `G/windows.json:windows[0]` at
06:41:53 UTC on Dec 17 predates steering publication `e3a45f13c43` at
06:42:44 UTC. A later UTC `date -Ins` bracket on Dec 17 was 06:51:33.169630
to 06:51:33.440614 locally, 06:50:41.026932 remotely (remote clock behind
by about 52 s). This is consistent with the sequence but not a correction
to the recorded times. Do not retry; require an explicit UTC approval
record and a later start even on the remote clock for each GEMM stage.
`T/metadata.py:verify,check_metadata` now requires numeric metadata, positive
IDs and ordered dispatch intervals for all 18,414 sealed rows. Ten CPU tests,
including `T/test_windows.py:Attempts.test_invalid_metadata`, pass. No
change to the original acquisition, reduction or constants.

T10–11 and review-6 R14: steering withdrew the apparent early-start
finding after the offset check. The ordering is consistent with compliance,
not independently verifiable. `aca60f12180:T/descriptors.py:descriptor_profile`
now invokes the strict metadata check directly; `check` and `reduce
2030b852aea2bab60dd0e09eff6248a2b718f4d9` still give the exact A4 hash.

### A6. Prospective gfx942 panel [registered before any GEMM dispatch or price]

**Scope.** One graph edit, USO 0→1, fixed incumbent. Zero FP16 row bias,
TN, alpha 2⁻¹⁰, beta zero, one batch, no workspace beyond 128 MiB. This
is the shipped bias-capable Equality family in a **scoped** build, not
the complete installed library or a selector test. `G/panel.json:device`
pins the exact path and digests for the unmodified YAML, host, release
tables, code objects, compiled probe and environment. `T/build.sh` uses
the existing gfx942 generator with the single original YAML; `T/compile.sh`
applies `T/frame.patch` to the pinned phase-four `tools/graph_origami/fresh_probe.cpp`
without editing that source. No alternate kernels, tuning, or profiler.

**Eligibility and screen.** `T/release.py:release,abi,gate` joins every
ExactLogic M,N,batch,K → source index and base62 UID to the generated
matcher, UID table, serialized mapping, ELF symbols, packet offsets and
text. Defaults where omitted: `projects/hipblaslt/tensilelite/tensilelite/Common/GlobalParameters.py:644,656`.
411 problems, 338 records, 251 symbols, 242 distinct text hashes. Keep
fixed GSU1 with supported 128/256-thread universal ABI, positive explicit
WGM/XCC and divisible resolved group, mapping 0/1, exact all-ones control,
≤128 MiB output and ≤512 MiB dense inputs. Resolve group −1 to 304.
`T/panel.py:screen,collision,select` excludes both hard and soft UID,
symbol, macro and problem keys from steering ledger 4 at `197e589ca2c`,
including same-text aliases. Independently require all gfx942 reviewer
keys at `117843d9ae9` covered. Exclude all 25 gfx942 B1 UID, symbol, text,
macro and problem keys at `5ecb01fd1f7`. Never match indices across
different releases. `G/candidates.json` passes steering `admit` (exit 0);
`G/panel.json:exposure` records hashes and exclusion counts. The screen
alone is not launch authentication.

**Frozen sample.** Sort eligible rows active-first, then by 16-hex prefix
of SHA256(`uid:problem`); take one per compiled body, all active and first
20 inactive, then order by ID. Active requires >1 actual K starts possible
after the loop clamp and driver extent (`T/release.py:candidate`,
`tools/graph_core.py:effective_su,tiles_along`). No replacements. **111
problems on 111 UIDs, symbols and text bodies**. 91 active; inactive is
a specificity test. L2 label: dense inputs ≤32 MiB over eight XCDs, not a
claim of per-XCD hits. No pricing: `T/panel.py:trace` uses only the native
`trace_demand_bytes` on the two closed endpoints, zero rates, no selector.

| OFF demand per XCD | Active | Inactive | Of these, L2-size |
|---|---:|---:|---:|
| below 152 KiB | 0 | 7 | 7 |
| 152 to <608 KiB | 53 | 6 | 53 |
| ≥608 KiB | 38 | 7 | 31 |

Active strata low/high split at the **upper** knot. ON active counts are
56 between, 35 saturated, none below. Most active rows are in range but
there is no active below-knot test. D uses *modelled* miss bytes; prior
CDNA agreement with fabric proxy was 0/11 within 20% (`notes/codex-origami-ext.md`,
CDNA counters). The new probe identified no price even inside the range.
Planning MDE in log units `0.005 sqrt(75/n)` from `notes/claude-steer.md`
S3.3: .00411 pooled, .00454 active, .00595 low, .00702 high, .00968
inactive. One case per UID, so problem and UID MDE coincide. These are
planning approximations, not guarantees of support or independence.

**Execution rules.** T10–11: `T/acquire.py:run,request,checked`,
`T/protocol.py:permit,check_receipt` require the exact full SHA approval
and following `issued` UTC at acquisition, recorded separately with both
line hashes and a pair hash over LF-terminated lines. For each case record
the workstation check UTC, workstation/remote/workstation `date --utc -Ins`
brackets before and after, and labelled source clocks. Require the remote
clock also past approval issuance. `T/collect.py:runtime,collect` checks
host linkage, object and source digests and locks per case. Only a fully
authenticated prelaunch busy refusal may resume. Preserve failures in the
registered denominator. A setup error stops the sequence for review;
never retime a launched case or change prices to follow a new packet.

1. `APPROVED panel FULL_SHA` authorizes **untimed** OFF heuristic pick,
   index, UID, actual symbol, grid, threads, all normalized argument bytes
   and exact/row/column/general output gates for both modes. Verify all
   elements, repeat by packet replay, require bitwise equal repeated rows
   **and** columns for USO1; do not require equality between modes. No
   invariance claim for other shapes. Record OFF differences too. Validate
   K start, RR, GSUC, WGM, XCC and group from the actual packed words,
   not kernel naming (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateInternalArgs,calculateAutoStaggerU`).
2. Freeze all four forecasts after identity, never use measured time.
   Delta = after−before native cycles, normalized to % of before. Publish
   every ext−stock delta difference, which mechanism changed it, and a
   distinct stratum for all nonzero differences. If none, test stock vs
   zero only. Demand is a required exact **identity check**, not a scored
   arm (T9). Any missing price or failed identity remains explicit.
3. Only `APPROVED freeze FULL_SHA` permits clocks around packets. Recheck
   every permitted gate and pin in the exact frame before timing. Ten
   alternating ABBA/BAAB blocks, four warm, then 4–128 calls per slot,
   `ceil(2^36/(2MNK))` clipped to those bounds. Hot identical addresses;
   phase-four CDNA ext remains cold. This mismatch limits interpretation.
   Event µs/call is primary; enqueue ratio diagnostic, no outlier trimming.
4. `tools/graph_origami/extended_score.py:floor_and_delta`: median of
   within-block ON/OFF mean ratios, floor=max over arms of median absolute
   mirror difference divided by arm mean, both in %. Resolve sign above
   one floor, magnitude above two; require sign match and, separately,
   prediction within one floor. Report support relative to the planned
   and complete sets. Median absolute log ratio error (predicted minus
   observed log ratios), Spearman with midranks (undefined if constant),
   pooled, active, high/low, inactive, L2 labels and ext-specific rows.
   Primary per UID: median within UID then across UIDs, also per problem.
   Paired percentile bootstrap 95% CIs for differences of median errors,
   same units drawn together, 20,000 draws, seed 94205, ext−zero,
   stock−zero and ext−stock (negative favors first). No pooling prior
   sets or post-hoc noise-based primary exclusions.

CPU: 14 tests pass, including malformed receipts, approvals, packets and
partial repeats. Two builds of the panel manifest from identical release
bytes agree; target `collect.py verify` (no launch) confirms the links.

### A6b. T12 decision rule [registered before prices or GEMM timing]

T12 authorized the untimed gate only, panel `666e90adc6eb3c51b1d9f2e98402123479daa4bd`
issued 2026-12-17 07:07:26 UTC. No timing until a separate full freeze
approval. `T/bitwise.py:table` reports each UID separately; rejected gates
are unverified, not passes. Timing and accuracy are separate questions.

* One primary test: **ext versus zero** on the pooled paired UIDs. If the
  frozen ext and stock deltas are identical everywhere, call this **stock
  versus zero** only. Win requires the upper end of the A6 paired 95%
  interval for median absolute log error difference to be **strictly
  negative**. Positive lower end = loss; otherwise inconclusive (not proof
  of equivalence). Stock versus zero, if distinct, is secondary. Compare
  ext against stock **only** where their frozen deltas differ exactly,
  regardless of size. These and all breakdowns are descriptive, not
  additional chances at the primary. Always report coverage and failures.
* One UID, one body, one problem. Resample complete UIDs jointly across
  methods; also resample problems. Same percentile rule and seed for
  median errors. Sign hits require predicted × observed > 0; zero is a
  miss on resolved rows. Give rates with 95% Wilson intervals for signs
  and within-floor hits at their respective resolution thresholds. Empty
  denominator or constant rank input gives null, not a zero score.
* **Inactive specificity** passes at ≥15 of 20 planned controls with
  |observed delta| ≤ one mirror floor (75% operational tolerance, not a
  statistical confidence level; a refusal does not count as a pass).
  Failure flags possible unmodelled USO1 work even without K-start spread,
  or variability beyond the floor. It neither licenses refitting nor by
  itself establishes a causal cost. The L2 size label is descriptive only:
  no measurement of residency, no exclusion for the hot/cold mismatch.

**T13 / review-6 R16 item 20 [verified].** The dispatch signature covers
packets and digests, **not** device fields or counts (`T/frame.patch`,
`T/protocol.py:parse_frame`). `T/validate.py:pairs,validate_pair` therefore
requires the full parsed frame, excluding just the new timing slots, to
equal the published gate per timed row. A raw `acquire.py check` alone is
insufficient. `T/test_panel.py:Panel.test_timed_summary_must_match` rejects
all three same-signature witnesses (version tuple, OFF row difference count,
ON column nonzero count), packet changes, refusals and missing timing. No
change to the panel, acquisition hashes or retry policy.

**Implementation fixed before pricing.** `T/forecast.py:capture_launch,endpoint`
must join both packet control words to the serialized solution and graph
closure. `T/attribution.py:decompose,projection` decomposes differences
of **percentage deltas**, not differences of endpoint costs. The order is
stock → reuse → reuse with concentration → all phase-four mechanisms → all
with demand. On gfx942 the concentration price is disabled, static GSU1
has no fixup or queue price, and no demand coefficients were admitted.
Thus only the change from stock to ordered reuse is expected to contribute
(`tools/graph_origami/extensions.py:SWITCHES,resolved_launch`,
`O/src/origami/gemm_extensions.cpp:trace_panels,estimate_with_mechanisms`).
The table's SHA256 of the entire forecast binds both absolute endpoint
costs as well as all delta and mechanism fields before the freeze.

`T/evaluate.py:summarize,panels` uses the registered panel order, 20,000
paired resamples per breakdown and reports the same estimand by problem
and by UID. Each key must be unique, so both outputs must be identical.
The Spearman interval is descriptive, conditional on nonconstant bootstrap
draws; the number of usable draws is reported. `T/test_evaluate.py:Score`
checks tie ranks, floor boundaries, no partial pairs, switch accounting,
and a fixture where a median of differences would give a different answer.

### A7. Untimed gates [measured, before pricing]

`T/acquire.py gate 666e90adc6eb3c51b1d9f2e98402123479daa4bd run HOST BUILD`
(first one, then only missing ordinals), `capture`, and `T/bitwise.py`:
111 attempts and 111 complete, no retries or refusals on the bare MI300X.
`G/gate.json:attempts[0..110]` SHA256 `21c5aaa7a68d471c48697152c10350cd37982f43258ffcb25da5ada1cf08519d`.
All DEVICE records gfx942, 304 CUs, HIP runtime and driver 70226015,
all 222 normalized packets 172 bytes. No SLOT records. First workstation
bracket starts 07:09:37 UTC on December 17; first remote sample 07:08:45,
also after T12 issuance at 07:07:26. Final workstation bracket ends
07:19:54. Individual approval, source and clock receipts are in each attempt.

**Within the tested shape and patterns only:** USO1 has zero unequal output
elements on **both** axes for all 111 UIDs. OFF differs in 84 of 91 active
cases, never on both axes; both modes pass the identical-packet replay.
This shows an axis-equivalence failure, **not** run-to-run randomness.
`G/bitwise.json:rows` is the per-UID determinism table. Join `uid` to
`G/panel.json:kernels[uid].recipe.size.staggerUMapping`:

| OFF regime | Cases | Unequal rows | Unequal columns | USO1 failed either |
|---|---:|---:|---:|---:|
| active, mapping 0 (M) | 25 | 25 | 0 | 0 |
| active, mapping 1 (N) | 66 | 0 | 59 | 0 |
| inactive, serialized SU=shift=mapping=0 | 20 | 0 | 0 | 0 |

This is consistent with the K-start driver (`tools/graph_core.py:stagger_j`);
more than one possible start does not guarantee distinguishable rounded
outputs. Minimum M and N are 10 and 16 (`G/panel.json:rows[].cell`), so
neither test is vacuous. See `tools/graph_origami/fresh_probe.cpp:fill,main`
plus `T/frame.patch` for the separate patterns, finite/exact controls and
packet replay. `graph/edits/codex-demand-gate.json` links the graph fact.

### A8. The price has no contrast [predicted before timing]

After gate publication `0d1662e244a33389404d518216569feb521d7947`,
`T/forecast.py:forecast` reconstructed the full panel and applied the
native backend to the two closed, packet-checked endpoints. **All 109
priced UIDs have stock = ext = ext+demand = zero = 0% delta exactly.**
`G/attribution.json:rows` reports every UID, mechanism and sequential
contrast (SHA256 `78018412ac4738b252809aac4522a44bccc3bd1f3bf4b7503e2b11a4f60ea604`).
No ext-specific stratum. T9/T12/A6b therefore make this **stock versus
zero only**; demand is an identity check. Even before measurement, for
any complete outcome the paired gap and CI must equal 0 and [0,0],
neither a win nor a loss. Spearman is undefined. Timing can measure how
much variation a zero forecast misses, resolution and control specificity,
not discriminate the models or rescue the demand term.

**Refusals.** 53/53 low, 36/38 high and 20/20 inactive priced. For high
UIDs `0uR2vpka0mDN` and `0uR2vpkbX4pN` both endpoints return maximum
double under `O/src/origami/gemm.cpp:compute_total_latency`. Not physical
failures: both passed A7. `T/forecast.py:endpoint` records `stock_rejected`;
`O/src/origami/gemm_extensions.cpp:estimate_with_mechanisms` likewise
short-circuits this value. No fallback, replacement, or timing of those
two. They stay in the planned denominator of 111.

**Interpretation of the frozen endpoint records.** `G/forecast.json:rows`
contains every decoded launch, native cycle price and observable. In the
109 pairs, concentration changes on 67, modelled L2 misses on 30 and
modelled DRAM bytes on zero. Eight pairs have different absolute stock
and ext prices, but neither endpoint difference changes the USO delta.
No inferred physical cache result: `O/src/origami/gemm_extensions.cpp:trace_panels`
uses an ordered reuse proxy; its gfx942 excess is zero. The general stock
context predicts its own mapping (`O/src/origami/gemm.cpp:context_t`,
`tools/graph_origami/backend.py:launch`), not an exact serialized replay.
Every valid stock context has at least one mapping flag, identical in
both arms (94 WGM+XCC, 11 XCC only, 2 WGM+group, 2 all three); no grid
mismatch. The extended launch, in contrast, is the checked packet
projection including actual XCC group and ordinal grid (`T/forecast.py:capture_launch`).
No dispatch change follows from any model context.

**Freeze.** Attribution published first (`f7c416488e3`). Native model
`1563f188173db94dabbe7dbd5f89c1744100b216`, mapping and panel
`666e90adc6eb3c51b1d9f2e98402123479daa4bd`. A full repeat of the CPU
forecast reproduces `G/forecast.json` SHA256
`b140239b3226f2aa6fd9dfa53bedea2e41b3bc108837e08696966bc661bf7373`
and the published table byte for byte. `graph/edits/codex-demand-freeze.json`
pins the model, mapping, table, graph path and all per-row predictions.
The A6b primary cannot win even if all GEMMs have exact parity. The
proposed timing is only for testing the shared zero prediction against
actual deltas and assessing inactive specificity; no extra contrast.

### A8b. T14–15 amended freeze [before any GEMM timing]

This **adds a descriptive contrast of measured deltas** to A8, not a
model contrast or a second primary. No prices, endpoints, selection or
acquisition sources change from `0c1bce8daa95ed6c7b1dc104a16479699c6951c6`.
`graph/edits/codex-demand-zero.json` binds this plan to that forecast.
`graph/edits/codex-demand-gate.json:active_by_mapping_axis` now also
links A7's OFF non-equivalence to the mapping driver and its removal to USO1.

**Support decision.** Time 109, not 111. The registered driver
`T/protocol.py:scheduled` used by **both** `T/acquire.py:setup` and
`T/collect.py:collect` excludes each non-null forecast refusal. Including
the two stock DBL_MAX records would require a new acquisition path or
misrepresenting their refused status. Keep the T13 source hashes, forecast
bytes and one registered path intact. No attempted timing of those two.
Both are N-driven, high, L2-size. Report 89/91 active (25/25 M, 64/66 N;
73/75 L2-size, 16/16 larger), 20/20 inactive and both model failures, not
an all-library estimate. Missingness need not be random.

**Locked outputs** (`T/evaluate.py:distribution,missed_signal,panels`):

1. `G/scores.json:rows[].log_ratio` = natural log of the A6 median block
   ratio, one per timed UID; positive means USO1 slower. For active and
   inactive separately, `descriptive.strata` reports Q25, median, Q75,
   IQR width (linear quantiles), median absolute log ratio and its 95%
   percentile CI. No filtering on noise, sign or bitwise outcome.
2. `descriptive.strata.active.resolution`: Wilson 95% intervals on counts
   faster, slower and either at |delta %| strictly above one and two A6
   floors. Denominator all complete UIDs in the stratum, **not** just
   resolved; also fractions over planned for coverage. Unobserved ≠ null.
3. `descriptive.missed_signal`: difference of median **absolute** log
   ratios, active minus inactive. Draw full-sized UID samples independently
   with replacement within strata, in panel order. Seed NumPy default RNG
   94205, draw the full 20,000 × 89 active index array, then 20,000 × 20
   inactive with that RNG. Subtract corresponding replicate medians;
   use linear 2.5th/97.5th percentiles. Lower bound >0 flags K-start-related
   variation missed by zero, motivating a CDNA K-start edge. Otherwise no
   resolved **additional aggregate** time cost at these shapes. Different
   kernels in the two strata preclude a causal isolation claim; this test
   of absolute change does not by itself establish a net slowdown.
4. `decision.specificity`: at least 15/20 inactive within or exactly on
   one floor, as in A6b. Primary 109-pair stock−zero loss gap is an exact
   **tie by construction**, not a win, loss, or evidence of adequacy.
5. Repeat 1–2 descriptively for active M and N (`staggerUMapping` 0/1),
   and separately for L2-size and larger within each activity class.
   Reset the seed per supplemental subset. Labels do not imply residency.

CPU: 22 tests, including T13 full-frame matching and a stratified contrast
fixture with both signs, threshold ties and one explicit refusal. A single
full-SHA approval for the amended freeze, with `issued` UTC, is required.

**Before timing, R19 item 22 / T16.** `G/panel.json:rows[].launch[0:3]`
gives median 2MNK of 12,884,901,888 active vs 329,252,864 inactive
(39.13×, with or without the two model refusals). The registered contrast
is between unlike workloads. Show the A6 floor distributions (median and
linear quartiles of the per-row floors) and resolved fractions in both
groups. No change to the A8b estimator, decision rule or membership. The
general-pattern digests differ across modes on 91/91 active vs 0/20
inactive (`G/gate.json:attempts[].stdout`, `GATE general` lines). This
extra check is **not** a requirement for acceptance. T16 approved exactly
109 paired timings at `9ceb4d149623dfa6dbadf05515bdb44d078d9269`, issued
2026-12-17 07:26:57 UTC, retaining both N-driven model refusals.

### A8c. Why the model predicted zero [CPU audit, not a new forecast]

An attribution **of the frozen prices only**, during the approved collection.
No timing input, new coefficient or change to the evaluation. `T/roofs.py:explain`
reconstructs the sealed extension calls and verifies stock, ext, input hashes
and observables. `T/roofs.cpp:terms` passes their native hit rates through
`O/src/origami/gemm.cpp:detail::price_tile`, checks that this recovers each
ext price exactly and returns the native memory terms. No separate model.
Replay with the isolated Python 3.12 static build from A5, nanobind and
`PYTHONPATH=polymorphic-tensile/tools:$BUILD/py python3 -B polymorphic-tensile/tools/demand/roofs.py`.

`G/roofs.json:rows` joined on `id` to `G/forecast.json:rows` shows why
price never moves. `O/src/origami/gemm.cpp:memory_latency_impl` takes
the maximum of L2, MALL and DRAM times. L2 wins on **101/109 pairs**,
MALL on two, DRAM on six, with the same winner in both arms. On exactly
the 30 pairs where L2 misses change, MALL cycles per K iteration change
(29 lower and one higher with USO1, range −346.75 to +89.40). **All 30
are L2-limited under the model in both arms**; MALL reaches at most
85.051% of the L2 time. L2 time is unchanged, and the largest absolute
DRAM time change is below 2×10⁻¹³ cycles. The actual maximum is identical
in every pair. A nonzero reuse change therefore gives no price here, even
before compute overlap. This is not a measured L2 bottleneck. See
`graph/edits/codex-demand-roofs.json` for the conditional zero-weight edge.

### A9. Single approved acquisition and score [measured]

**Provenance.** MI300X, same bare node class, gfx942, 304 CUs, HIP
70226015, A7 host, objects and dispatch. T16 approved A8b at `9ceb4d14962`.
`T/acquire.py measure FREEZE run HOST BUILD` (first one, then missing
ordinals) under `T/guard.py:locked,run` used both locks per case. First
workstation bracket starts at 07:29:53 UTC on December 17, 2026; first
remote bracket at 07:29:01, remote start 07:29:02, both after the recorded
07:26:57 approval. The last workstation bracket ends at 07:41:39.
`G/measure.json:attempts[0..108]` records all attempts, both clocks,
permission, digests, packet and slot evidence (published `3e821ca664a`,
SHA256 `70d63671967a5818f33ccf8b8d8e4a63247fd9aac66e8944c0162c9140b9cffd`).
**109/109 complete** on first launch; no dropped slot, retry or retiming.
`T/validate.py:pairs` matches every timed device tuple, normalized packet,
digest, count and identity to A7. Host enqueue ≥ event time on 9/4,360
slots across five cases (`G/scores.json:rows[].host_at_least_event`);
no trimming. These are hot GPU event times per replayed packet, not
end-to-end API latency. The price is cold. L2 labels are size labels only.

**Model score.** `22434c1bc11:G/scores.json:1165,1997` (SHA256
`581762a2c5626aacb6baa4cf4cfd2524573e62b0881e0c9bfdbb71c65ac224f5`)
and `graph/edits/codex-demand-measured.json`. Same numbers per problem
and per UID (one each), 109/111 paired. `0uR2vpka0mDN` and `0uR2vpkbX4pN`
are model failures in the denominator, not paired or imputed. All four
predictions were 0% on every priced pair. **Stock−zero is a tie by
construction**, median absolute log error gap 0 [0,0]. Spearman is
undefined for constant predictions. No distinct ext stratum; no demand
skill test. Stock and zero both have 0/10 resolved signs correct (Wilson
95% 0–27.75%) and 0/3 within one floor on the >2-floor subset (0–56.15%).
An identically zero forecast cannot hit either registered criterion there.

| Breakdown | Paired/planned | Median absolute log error [95% CI] | Median floor % | >1 / >2 floors (counts) |
|---|---:|---:|---:|---:|
| Pooled | 109/111 | .003937 [.002863,.005458] | 1.908 | 10 / 3 |
| Active | 89/91 | .005192 [.003150,.006115] | 1.981 | 10 / 3 |
| Active low D | 53/53 | .005294 [.003045,.007658] | 1.892 | 6 / 2 |
| Active high D | 36/38 | .004809 [.002863,.006754] | 2.018 | 4 / 1 |
| Inactive | 20/20 | .001986 [.000768,.002972] | 1.399 | 0 / 0 |
| L2-size | 89/91 | .003269 [.002655,.005666] | 1.841 | 9 / 3 |
| Larger | 20/20 | .005133 [.002957,.006794] | 2.253 | 1 / 0 |

**Measured change, not another model comparison.** A8b items 1–5,
`G/scores.json:22` (`descriptive.strata`, `missed_signal`) and `:2829`
(`rows`, unrounded per UID). Natural log USO1/OFF; positive is slower.
Signed quartiles and IQR are in log units, not percentages.

| Stratum | UIDs | Q25 / median / Q75 | IQR | Median absolute change [95% CI] | >1 floor faster / slower |
|---|---:|---|---:|---|---:|
| Active | 89 | −.005666 / −.000632 / .004372 | .010038 | .005192 [.003150,.006115] | 6 / 4 |
| Inactive | 20 | −.002586 / −.000078 / .001216 | .003803 | .001986 [.000768,.002972] | 0 / 0 |
| Active M | 25 | −.003329 / −.000712 / .005843 | .009172 | .005666 [.002355,.009755] | 3 / 1 |
| Active N | 64 | −.006100 / −.000457 / .003411 | .009511 | .005133 [.003150,.006332] | 3 / 3 |
| Active L2-size | 73 | −.005294 / −.000282 / .004372 | .009666 | .004742 [.003090,.006283] | 5 / 4 |
| Active larger | 16 | −.006445 / −.002544 / .003416 | .009860 | .005325 [.002863,.008396] | 1 / 0 |
| Inactive L2-size | 16 | −.001870 / −.000088 / .001216 | .003086 | .001434 [.000586,.002755] | 0 / 0 |
| Inactive larger | 4 | −.003751 / −.001417 / .001283 | .005033 | .003766 [.000217,.005849] | 0 / 0 |

**Resolution.** Percentages and Wilson 95% intervals over all timed
UIDs of each activity class (`G/scores.json:32,727`, `resolution`).
Planned fractions are also recorded; e.g. 10/91 and 3/91 active, not
10/109 and 3/109 when normalizing by *planned active*.

| Threshold | Faster | Slower | Either |
|---|---:|---:|---:|
| Active >1 floor | 6/89 = 6.74% [3.13,13.94] | 4/89 = 4.49% [1.76,10.99] | 10/89 = 11.24% [6.22,19.46] |
| Active >2 floors | 1/89 = 1.12% [0.20,6.09] | 2/89 = 2.25% [0.62,7.83] | 3/89 = 3.37% [1.15,9.45] |
| Inactive, either threshold | 0/20 [0,16.11] | 0/20 [0,16.11] | 0/20 [0,16.11] |

**Missed signal.** Active minus inactive median absolute log change =
**+.003207**, independent stratified UID bootstrap 95% CI
**[+.000966,+.004897]**. Positive lower bound: the zero price misses
K-start-related variation across these different kernels and sizes.
This is **not** a causal isolation of StaggerU, channel camping, or any
other mechanism. The median 2MNK differs by **39.13×** (A8b); floor Q25 /
median / Q75 = 1.362 / 1.981 / 2.448% active versus .748 / 1.399 / 2.225%
inactive (`G/scores.json:rows[].floor`). Different noise alone could
contribute to this contrast. Inactive specificity passes: **20/20** within
one floor [83.89%,100%], above the registered 15/20 (`G/scores.json:2`).

The median active delta is −.0632%, **not** proof of parity. Three UIDs
clear two floors. All three are N-driven and L2-size, descriptive only:

| UID | M × N × K | USO1 delta | Floor | `G/scores.json` UID line |
|---|---|---:|---:|---:|
| `0uR2vpkcvALo` | 64 × 2048 × 1536 | −0.922% | .440% | 5049 |
| `0uR2vpkkPu6W` | 2048 × 2048 × 2048 | +14.297% | .993% | 6626 |
| `0uR2vpkb3wuN` | 1536 × 2048 × 2048 | +11.406% | 3.249% | 7868 |

**Replay, no GPU or model rebuild needed for scoring.** Run from the
repository root with this branch fetched. `T/evaluate.py:evaluate` checks
the pinned source, identities, frozen price/table and receipt order first.
Independent CPU replay via `fd1365e76e0:polymorphic-tensile/tools/codex_review_demand6.py:measure,summarize`
agrees on 20/20 specificity, the contrast and CI (absolute difference <10⁻¹²).

```bash
P=polymorphic-tensile
T=$P/tools/demand
freeze=9ceb4d149623dfa6dbadf05515bdb44d078d9269
raw=3e821ca664ae835ee48baa3cc5e19ee1a37bcf07
python3 -B "$T/bitwise.py" 666e90adc6eb3c51b1d9f2e98402123479daa4bd
python3 -B "$T/validate.py" "$freeze" "$raw"
PYTHONPATH="$P/tools" python3 -B "$T/evaluate.py" "$freeze" "$raw"
```

### A10. Graph decision [interpretation, not a fitted weight]

Keep the **directional determinism** edge in A7. Do not convert it into a
performance rule: cutting the K-start spread edge gave both gains and
losses on these same-kernel pairs. The demand intervention changed queue
depth without identifying a transferable time cost (A4). Even real changes
in *modelled* reuse were hidden by the memory maximum (A8c). This rules
out claiming that the registered demand extension fixed prediction here;
it does not rule out a physical role for spread. No measured compensator,
no substitution, no retuning, no recovery pattern or product handoff.
The optional code remains an experiment, disabled by default. Item C stays
closed. `graph/edits/codex-demand-verdict.json` links the evidence.

**Next hypothesis only.** Is there a CDNA K-start cost upstream of the
current MALL/DRAM price, or a distribution of timing noise sufficient to
explain the apparent variation? A future disjoint probe would need to
hold work, request count and cache regime fixed and vary only K-start
alignment against a matched null. The two large misses are now exposed
diagnostics, not calibration data or future hold-outs. No magnitude is
transferred to any new shape or architecture.

# Does an independent clock measurement fix split-K optimism?

**Verdict: C failed. A separate test D confirms only GA2 magnitude.**
Adding reduction service and mixed-power clocks to the simple rate
estimate helped separate-helper kernels but hurt inline reduction. The
512-body C primary interval includes zero. On 186 fresh GA2 kernels,
the unchanged model cuts median absolute log error .29953 → .18011.
That is not a speedup or a safe enable rule. The simpler rate term alone
passed narrowly on B (.19452 → .18372), but only **5/193** B prices
land within a mirror floor. Fill explains only part of the exposed
split optimism (−23.93 → −21.44 pp). No substitution or retuning.
GA3's handoff grows with split count in a synthetic probe, but its
absolute cost cannot be transplanted. See R2, R6–7, R18–21, R23–25
and R26–30.

## R0. Prediction contract, December 17, 2026, before new measurements

**Prior evidence.** On 43 already exposed MI300X kernels, splitting the K
loop looked too good in every case (`notes/codex-split8.md:S6`). A
different panel showed fewer busy cycles per ns as more compute units
(CUs) worked. That quotient was **not** a clock measurement: the counter
and event windows even covered separate runs
(`notes/claude-steer-7.md:T20`, `notes/codex-underfill.md:F7`).

**Hypothesis.** Filling more CUs reduces the effective compute clock.
Splitting multiplies the grid and can thus make *each unit of computation*
more expensive. Removing stagger alone does not change the grid. This is
a negative control for the new mechanism, not an assertion that memory
order costs nothing. Keep every structural edge, launch and incumbent.
No retuning or kernel selection. Paths here are relative to
`polymorphic-tensile/` except `shared/`, `projects/` and `bindings/`.

**Test the instrument first.** Use the primary 750 W MI300X pool only.
In a fixed matrix-instruction loop compare a simultaneous profiler reading
to independent on-device timestamps (`tools/demand/reader.cpp:Trace::sample`)
at 76, 152, 228 and 304 workgroups and four durations. Reserve enough
shared memory for one workgroup per CU. At fixed loop count the constant
clock null predicts no latency change; nominal CU duty is groups/304.
Check the exact products and dispatched waves. A smoke capture verifies
the instrument and does not set constants. No host telemetry as a price.

* Per dispatch, read tie-high clocks G (`GRBM_COUNT`), GUI-active clocks B
  (`GRBM_GUI_ACTIVE`), busy CU quad-cycles Q (`SQ_BUSY_CU_CYCLES`) and
  waves from the same profiler callback, on all eight compute dies. Use
  profiler duration C and HIP launch-event duration E on that **same**
  dispatch. Test B/E = (B/G)(G/C)(C/E) with per-die means. Report B/G
  separately from CU duty 4 sum(Q)/(38 sum(G)). Source: installed
  ROCprofiler SDK `counter_defs.yaml` entries with those names, ROCm 7.2.0,
  SHA-256 `a4f129653c1f1ea35458a09c81eb8f6e2be3be62661ec5bbd4b5aadceb11a2e5`.
* Check C/E, count dimensions and domain coverage, B ≤ G and the known
  duration and duty ladder. Only call G/C an effective clock where it
  agrees with the independent rate. Publish unsupported short helpers
  rather than pretending to separate their clocks. No arm-level attribution
  by dropping a missing helper. Counter acquisitions are not A/B labels.

**One price, no response fit.** Interpolate the *clock in GHz* linearly
between the four equally spaced fills, clamping beyond both endpoints.
Use medians from the longest matrix microbenchmark only, not times,
residuals or coefficients from GEMM panels. The input is
`min(1, resolved grid / physical CUs)`. Multiply Origami's tile compute
cost by reference clock / predicted clock **before** its existing overlap
with memory. Do not multiply memory, helper, or whole-solution time by a
fitted factor. Leave unsupported architectures and stock untouched. Test
the effect independently of the previous native extension, not just
against stock's unmodelled GSU tie. The historical split8 outcomes are for
calibration diagnostics only. For stagger and split, check actual clocks
and duty separately with the same serialized launches and bitwise gates.

**Held-out decision.** Register projected stock, existing mechanisms,
mechanisms + rate, and zero before timing. One observation per main body
per edit. Primary: on split, does adding rate lower the median absolute
log-ratio error versus the existing mechanisms? Require the upper end of
a paired 95% percentile bootstrap for the *difference of medians* below
zero (10,000 body draws, NumPy default generator seed 9304). Report the
same gap to stock and zero. Keep every valid timed pair regardless of
noise. Report direction including abstentions, tied-rank Spearman
(undefined for constants), and fractions clearing one mirror floor for
direction and two for size. Check the larger of mirror floor and block
SD as a sensitivity. Other edits and strata are descriptive. No benefit
on a different problem or architecture follows from this test.

## R1. Instrument smoke and pre-calibration amendment

**Measured**, not a price. `d17956319a0:graph/busyrate9/smoke.json`,
`orchestration/ledger/busyrate9-smoke.jsonl:2` (metadata) and `:3`
(eight captures). GPU 0, 750 W, 304 CUs, idle before and after. The
instrument passes the checksum and wave gates, but **the naive clock and
duty formulas fail**. In the 16-iteration, 76-group case mean G / C is
7.84 cycles/ns, versus 2.08 from the chip. G and B are identical on every
die. With 304 groups, 1,024 iterations, multiplying Q by four gives an
impossible duty of 362%. The sum of Q divided by the sum of the measured
per-group cycle stamps is 1.002 at this duration. The SDK's description
says quad-cycles but its derived `SIMD_UTILIZATION` expression uses Q
directly (`counter_defs.yaml:3315,10448`). Use **one** on this instrument.

**Frozen before full ladder.** On each GPU and die estimate the counting
window surplus H as median(G − C × f) over the 16- and 64-iteration
controls only. Here f is sum(device cycle differences) × wall rate /
sum(device wall-tick differences) on that die. Check the prediction
`f_hat = mean(G − H) / C` against the independent pooled device stamps
at **256 and 1,024 iterations**. Duty is sum(Q) / (304 × mean(G − H)).
For transfer require positive corrected counts, expected waves, B ≤ G,
and on each GPU at each longer duration and fill a median absolute relative
clock error ≤5% and median absolute duty error ≤.05. Use only supported
duration classes (longest passing suffix); no GEMM-specific correction.
For GEMM, require at least as many corrected cycles as the smallest
validated duration's nominal matrix work (256 cycles per iteration;
`tools/busyrate9/clock.cpp:matrix`, 4 waves × 16 instructions × 4 issue
cycles). Refuse a rate outside 0.5–1.1× reference or duty outside [0,1.05].
Record C/E: the HIP launch event encloses profiler work too. Treat a
departure over 10% as an event-scope failure. Even where C/E agrees, no
claim that instrumented time is unprofiled performance. This distinguishes
the clock *within C* from allocating the A/B residual to clocks.

The only four price inputs are medians of the independent 1,024-iteration
clock stamps by fill, pooled over all complete GPUs and repeats. No
counter-window adjustment enters them. If the clock validation fails, mark
GEMM attribution unsupported; still test the independent microbenchmark
prediction as such. No frequency selection by SKU, GPU or GEMM outcome.
Use natural → prescribed parts for the perfwave9 panel, USO1 at each end
for the primary, and report shipped stagger separately. Plan
`4626e62d637:graph/perfwave9/plan.json` (778 registrations, no labels).

## R2. Clock ladder and exposed CPU replay

**Measurement.** There is a clock effect, but it is much smaller than the
split prediction error. The device-stamped rate falls by 10.9% between
one quarter and full occupancy of the array in this probe. Rates in GHz,
1,024 iterations; SD across 56 dispatches per row, range across eight
GPU medians. The last three columns are diagnostics, **not** inputs.

| Groups | Device median | SD | GPU range | Corrected median | CU duty | C/E |
|---:|---:|---:|:---|---:|---:|---:|
| 76 | 2.08490 | .00148 | 2.08302–2.08589 | 2.0812 | .2464 | .8174 |
| 152 | 2.06378 | .00253 | 2.05960–2.06568 | 2.0605 | .4912 | .8199 |
| 228 | 2.03228 | .01873 | 2.00081–2.03836 | 2.0280 | .7359 | .8183 |
| 304 | 1.85713 | .04272 | 1.82583–1.88119 | 1.8474 | .9832 | .8287 |

Source: `graph/busyrate9/clocks.json:ladder,validation,instrument` and
`graph/edits/codex-busyrate9-calibration.json:device_medians_ghz`.
896/896 captures pass product, wave and ordering checks. At 256 loops,
25/32 GPU × fill cells pass both thresholds (worst median clock error
1.27%, duty error .06435); at 1,024 loops, 32/32 (0.64%, .02105).
Transfer floor: **262,144 corrected cycles**. Even long probes fail
event scope at the median. Do not infer unprofiled latency from them.
The correction is specific to this instrument, driver and pool. Transfer
from matrix microprobe to other instruction mixes is a hypothesis.

**Process.** `fb40be9df71:graph/busyrate9/clock.json`; pool ledger
`orchestration/ledger/busyrate9-clock.jsonl` (start, per-GPU metadata,
captures and end). SKU M3000100, 750 W, unpinned clocks, ROCm 7.2.0,
runtime and driver 70226015. GPU 0 smoke 20:13:17–24 UTC; ladder GPUs 0–7
20:16:46–53 UTC on December 17, before steering S1. All idle before and
after; ladder wall 7.197 s, 58/72 idle device samples, not time weighted.

**Graph edit, not a new kernel.** `596d61bbfae`,
`shared/origami/src/origami/gemm_extensions.cpp:compute_clock,estimate_with_mechanisms`
and `shared/origami/src/origami/gemm.cpp:tile_latency_impl`: reweight
`SummationSplit → GRID_FILL → TIME` only. The four optional device rates
set R0's scale against 2.1 GHz for a resolved static MI300X grid. This
does not measure simultaneous residency of arbitrary GEMMs. The CPU
replay verifies the stock input and stock cycles in a separate build,
and both historical costs per endpoint (`tools/busyrate9/predict.py:price,document`).
Native tests at `2a9c4edafdb`: 252/252 CTest, including 115 assertions in
13 mechanism cases; 2/2 Python mechanism tests. The estimator build has
NN and OLC disabled; CTest uses OLC enabled, NN disabled.

**Calibration only.** `graph/busyrate9/calibration.json:rows`,
`graph/edits/codex-busyrate9-calibration.json:metrics,rows` and
`graph/split8/scores.json:rows`: 43 historical split8 pairs, USO1 at
both ends, GSU 1 → 2 or 4. All clear one mirror floor, 40 clear twice
the larger of floor and SD. Zero and stock abstain on all 43 (undefined
rank correlation); median absolute log error .61701. Existing mechanisms
→ plus rate: .33955 → .30529, Spearman .96206 → .96674, 43/43 direction
hits for both. Median signed error −23.93 → −21.44 percentage points
(pp). **Both are still too optimistic by over one floor on 43/43.**
This is not a sufficient explanation or an enablement rule. No panel
outcomes determine a price. S1 narrows the prospective test to perfwave9
tranche B only; no tranche A outcome is an input.

## R3. Pre-dispatch GEMM counter contract

`graph/busyrate9/gemm.json:design.prediction` freezes both latency deltas
and the main-only clock and nominal fill (a duty proxy) **before** new
GEMM counter acquisition. These 16 split8 bodies were already exposed,
selected across 65–850 tiles with stagger varying along N. No new
unprofiled timing. The split contrast is USO1, 1 → 2 or 4; the stagger
contrast is USO off → USO1 with one part. Expect no clock change with
stagger alone; expect a drop on fills rising toward 100%. PostGSU is
observed separately; no rate price assigned. The 64 normalized CPU
packets, including helpers, must match the independently reconstructed
words (`tools/busyrate9/calibration.py:registration,launches`; manifest
and release hashes in `graph/busyrate9/gemm.json:files`). No assembly edit.

`tools/busyrate9/dispatch.patch:capture`, `tools/busyrate9/counters.hpp:capture`
and `tools/busyrate9/acquire.py:run,locked`: six balanced permutations,
32 warm calls then one profiled call per arm. Bind top-1 and compare the
actual arguments, check exact products and duplicated rows/columns twice
with different poison values. Columns at risk with stagger on are an
observation, not a required pass. Reject partial traces, apply R1 gates
per dispatch, and require all six for an arm-level comparison. Shard by
round robin on pool GPUs 4–7 per S1. S1.1 pins prospective B separately
to `ca39d019f5b:graph/perfwave9/tranches.json:B` and that freeze's native
comparator and graph edits, including WGM recoveries.

## R4. Tranche B preregistration (no labels)

S1 through S1.2. **Only** IDs in `ca39d019f5b:graph/perfwave9/tranches.json:B`:
193 kernels selected by UID hash before this price calculation. Replayed
the peer's historical-body closure across five releases (hard **and**
soft phase-7 exposure ledger, other phase-8 panels including all split8
registrations, waves 1–3 and smoke rows). 0 overlapping UIDs, symbols,
instruction-body hashes or shapes against that history or A; 68 unseen
typed macros, not 193. `graph/busyrate9/disjoint.json:history,unique`,
`tools/busyrate9/peer.py:roster,audit`, peer `tools/perfwave9/panel.py:history`
and `tools/split8/screen.py:exclusions`. No prior outcomes are used to
select clock constants. Blindness is by kernel, not by layout family.

**Freeze.** `graph/busyrate9/held.json`, SHA-256
`e65a8f1db9f254681e654c6b2395a00db9c7aa8539fc9acfdc9e7ff1c60206f7`.
`tools/busyrate9/peer.py:bind` validates the 1,580 B packets (1,405 main
and 175 helper) from the peer's complete CPU transcript against *both*
the ABI and their exact frozen worker commands. `tools/busyrate9/held.py:reference,price`
recomputes stock and the exact pre-rate native comparator
`371a329f7b60774e6f71a7dd1459b8ef8b9a6f05` in separate builds. All
1,681 logical endpoints match the peer's diagnostics, cycles and input
identities; then add **only** the four device clocks. Constants SHA-256
`fd5bfd167305669f0c3f404bd9940c5eff940b73de0d2d0a56d30e18bda904c8`.
The same warm-cache assumption and inline GA3 reduction proxy apply to
both. Source and launch hashes, exact graph operations and 2,011 logical
contrasts are preserved. Contrast count is *not* sample size.

**Direction, aliases and decision.** Primary ST = USO1, natural split →
forced split: 108 go 1 → 2 and 85 go 2–8 → 1. 87 ST pairs use the AG
observations because the packed launches coincide. Other edits:
AG (USO off), AS (USO1), AC (USO2), AX (direct stagger removal, same
packets as AS); WGM endpoints U, H, R, D, Y respectively. Compare each
repair to both original and edited endpoints. Count each logical
comparison separately; don't pool aliases, identical endpoints with no
timing or repaired and unrepaired pairs. Mirror and SD definitions:
`tools/splitx/score.py:paired`, `tools/split8/score.py:resolution`.
Use R0 exactly (`graph/busyrate9/held.json:primary`). Stock abstains;
rate predicts 190 slower and 3 faster for each split edit, 5 slower and
188 ties for each stagger edit. ST predicted median +103.41% existing,
+104.12% with rate. These are forecasts, **not** measured deltas.

## R5. Pool guard failures and pre-replay protocol

Tranche B release `c50bc78913cd1950269287c6f5404bfd8077642f` is on the
session branch. The following concerns **only the exposed GEMMs**.
`d5ea93582f0:graph/busyrate9/gemm.json` had two incomplete pool receipts,
both rejected wholesale. GPU 4 failed admission in the first (nonzero
use); the end ownership check failed on GPU 6 in the first and GPU 5 in
the second. Retain all 12 and 16 captures, respectively; do not splice
them, select by labels or use them for prices. Windows GPUs 4–7, pool
UTC December 17: 20:27:09–33 and 20:27:58–20:28:43. Evidence:
`orchestration/ledger/busyrate9-first.jsonl` and `busyrate9-retry.jsonl`,
pool envelopes and timed exits. The inaccessible transient process list
does not establish who or what caused it.

**New envelope, identical experiment.** `tools/busyrate9/acquire.py:freeze,admission,confirm_idle`
requires the prior design, binaries, predictions, assignments and full
argument lists unchanged. Retry a transient ownership read or busy sample
up to 20 times and fail closed unless all admission, ownership and idle
checks succeed, including post-checks. No change to gate or measurement
code, analysis or previously registered acceptance criteria.

## R6. Same-dispatch GEMM evidence

**Measurement.** `692dff0bcbb:graph/busyrate9/replicate.json`, raw
`orchestration/ledger/busyrate9-replicate.jsonl` (start, four timed
workers' metadata, 16 per-body transcripts, four clean exits, end),
decoded `graph/busyrate9/dispatches.json:instrument,rows[].series`,
`graph/edits/codex-busyrate9-dispatch.json:arms,contrasts,rows`.
Same SKU, cap, stack and device domains as R2. GPUs 4–7, pool UTC
20:31:51–20:32:30 on December 17, released. Wall 38.68 s, 155/224 idle
device samples, all idle before and after. Three availability checks;
GPU 5 required two locked admission checks. S1.3 acknowledged; tranche
B is separate, released, and will use the raw peer ledger without repricing.

**Bitwise.** The exact product and repeated poison trials passed in all
48 arm/body combinations. Duplicate rows passed throughout. Duplicate
columns differed on 11/16 bodies with stagger active but none at USO1
with one or multiple parts. This shows an axis hazard, not random replay
variation. `tools/busyrate9/gemm.py:gates`, `tools/split8/trace.py:product`.

**Instrument coverage.** Each row has 16 × 6 dispatches. C/E pass is
counted *in addition* to the duration, wave, range and duty checks.
Stats pool qualifying dispatches, **not** necessarily paired bodies.

| Dispatch | Rate and duty valid | Also C/E valid | GHz median ± sample SD | Duty median ± SD |
|---|---:|---:|---:|---:|
| stagger on, g=1 | 53 | 34 | 1.770 ± .294 | .449 ± .221 |
| USO1, g=1 | 54 | 33 | 1.863 ± .292 | .448 ± .219 |
| USO1, split main | 39 | 21 | 1.213 ± .131 | .897 ± .072 |
| PostGSU | 0 | 0 | unsupported | unsupported |

All 96 helpers are short (largest corrected count 114,466). One OFF
dispatch, `s8-3930aa83d5c9c235` block 4, counted **1,216** waves instead
of 608: rejected before deriving any clock or duty. Its contrast is
incomplete; no replacement. B/G is 1 on all qualifying mains, so GUI
busy fraction cannot capture CU duty. No body has six qualifying paired
blocks **and** acceptable event scope throughout. Do not read any of
this as the decomposition of the unprofiled elapsed-time difference.

**Within-body contrasts.** Median of six paired changes per complete
body, then median across bodies; no cherry-picking individual blocks.
Stagger OFF-mode → USO1, n=8/16: −0.09% clock, −0.01 pp duty, both
predicted 0. Split, n=4/16: **−25.73% clock vs −7.90% predicted**, duty
+45.49 vs +46.71 pp. These are changes in the **main**, not full-arm
changes; no helper price or attribution. Detail, with SD over six changes:

| Incumbent index | Tiles → grid | Pred. clock Δ | Obs. clock Δ ± SD (%) | Obs. duty Δ ± SD (pp) |
|---:|---:|---:|---:|---:|
| 268 | 140 → 280 | −7.48% | −24.63 ± 4.31 | +44.92 ± .29 |
| 249 | 144 → 288 | −8.33% | −32.52 ± 5.28 | +46.05 ± .26 |
| 2447 | 150 → 300 | −9.59% | −26.83 ± 4.96 | +47.98 ± .60 |
| 411 | 304 → 608 | 0 | +5.37 ± 4.18 | −3.61 ± .31 |

**Interpretation.** The three rising-fill cases move in the expected
direction, much further than the independent clock table predicts.
Nominal fill tracks the duty *change* better than it tracks the clock
change. A short uniform probe may miss sustained power or instruction-mix
effects, or the counter window correction may not transfer. The small,
duration-selected subset cannot separate those hypotheses. Do not use
the GEMM rates to adjust the frozen knots.

## R7. Held-out test, December 17, 2026

**Provenance.** `c50bc78913c:graph/busyrate9/held.json` committed at
12:30:47 PST; peer observed on origin at 12:31:52
(`40f857223da:graph/perfwave9/release-b.json`). Peer release 12:32:10,
B dispatch 12:33:28.615 ± .099 s (workstation time; bracket, not a
drift bound). `00776d4e9d5:graph/perfwave9/dp-B.json:start,windows,ledger,end`
records GPUs 0–6, M3000100, 750 W, unpinned clocks, driver/runtime
70226015; all locks, 0% use before/after, 34.98 s release to end, 14.08%
idle samples. Only this MI300X machine, no cross-pool timing comparison.

**Scheduling exception.** The peer started timing A early, before the
approximately 13:00 estimate in S1. I learned this from the retrospective
receipts. I used GPUs 4–7 for the accepted R6 replay **between** A and B,
not just GPU 7 as requested once timing began. No concurrency on those
GPUs: last A batch ended 20:31:49.595, calibration envelope ran
20:31:51.624–20:32:30.307, first B batch began 20:32:35.540, all pool UTC
(`00776d4e9d5:graph/perfwave9/dp-{A,B}.json:batches`, R6 receipt). All
were locked. No further pool use. Potential thermal carryover is not
ruled out by the idle checks.

**Independent replay, no repricing.** `tools/busyrate9/evaluate.py:audit,check_batches,observations,measure`
checked 21 raw batch manifests and stdout hashes, re-decoded the actual
packets, top-1 bindings, calls, bitwise gates and slots using the peer's
`tools/perfwave9/trace.py:validate`, then reconstructed all 1,269 physical
pairs from raw events. 1,405 B arm gates passed. No missing or refused
bodies. Measurements match the peer's `dp-B-pairs.jsonl` exactly. 1,750
logical observations because edits share packets, not independent extra
samples. `graph/busyrate9/pairs.jsonl:labels,observed,prices,floor,sd_pp`
gives the complete join. Use the label, **not** just the pair letters.
The denominator for each edit is the count of changed pairs only.

**Primary ST.** Error = median |ln(predicted latency ratio) − ln(observed
ratio)|; positive signed error means too pessimistic. A mirror floor is
the larger of the two median within-arm discrepancies; SD is across eight
paired block ratios, both in pp. Medians: floor 1.84, SD 3.62. Actual
latency Δ median +89.23%. 192/193 resolve direction and 192/193 resolve
size under the frozen rule. At max(SD, floor), both counts are 187.

| Price | All signs | Resolved signs | Spearman | Median absolute log error | Within 1 floor |
|---|---:|---:|---:|---:|---:|
| zero | 0/193 | 0/192 | undefined | .63778 | 1/193 |
| stock | 0/193 | 0/192 | undefined | .63778 | 1/193 |
| existing mechanisms | 192/193 | 191/192 | .7973 | .19452 | 6/193 |
| mechanisms + rate | 192/193 | 191/192 | .8145 | .18372 | 5/193 |

Source: `graph/edits/codex-busyrate9-measured.json:metrics[gsu_strict.edit]`.
Stock and zero tie throughout. Rate minus existing: **−.01080**, paired
95% bootstrap interval **[−.03262, −.00108]**. R0 passes, narrowly. Rate
minus stock and zero: −.45406 [−.50360, −.39139]. 152 improve, 41 worsen.
A constant vote that the forced change is slower already gets 190/192
resolved signs; the rate term adds no sign hits. Rate clears only 5/192
resolved sizes within one floor, 13/187 under max(SD, floor). 50 too
optimistic and 138 too pessimistic by over one floor. Median signed
error +21.63 pp. There is no general recovery guarantee.

**Where the bias lives.** Descriptive strict split strata, same file
`:primary_strata`. GA2 has a separate helper, GA3 uses the inline tree
proxy (`tools/graph_origami/extensions.py:resolved_launch`, peer
`tools/perfwave9/protocol.py:validate`). Directions are natural → forced.

| Group | n | Existing error | Rate error | Rate signed log error | Improved |
|---|---:|---:|---:|---:|---:|
| GA2, 1 → 2 | 22 | .28325 | .27281 | −.2728 | 12 |
| GA2, 2–8 → 1 | 21 | .42653 | .40910 | +.4091 | 21 |
| GA3, 1 → 2 | 86 | .17439 | .16405 | +.1413 | 66 |
| GA3, 2–8 → 1 | 64 | .15878 | .14793 | +.1287 | 53 |
| Unseen typed macro, both directions | 68 | .21599 | .18571 | +.1791 | 57 |

All 22 GA2 additions and all 21 GA2 removals miss by over a floor on
opposite sides: **when expressed as the cost of splitting, every GA2
case is still optimistic**. This agrees with split8. GA3 additions lean
the other way. A universal clock multiplier cannot explain those signs.
Next hypothesis, not priced here: distinguish actual extra dispatch and
partial-buffer service from inline reduction before assigning a missing
cost to a clock. Do not infer a coefficient from B.

**Controls.** Same file `:metrics[gsu.edit,uso1.edit,uso2.edit,gsu_strict.incremental]`.
Shipped-mode GSU: 191/192 resolved, rate rho .8095, error .19743 vs
existing .21188 and zero .63816. For SU0/USO1, 87 identical launches
untimed, 106 changed, 34 direction/21 size resolved. Rate gets 1/34
resolved signs (1/3 calls), rho −.0417, error .00832 vs zero .00769.
USO2: 29/106 direction, 15/106 size; 1/29 signs (1/4 calls), rho −.1155,
error .00588 vs zero .00588. A fixed grid does not change the predicted
clock; it can still slightly change the relative cost through overlap.
All 137 strict WGM incremental prices tie although 73 direction changes
resolve. Of the peer's 134 strict proposals, 133 are realized losses,
**0 rescued**. No incremental rate-based recovery recommendation.

**Post-hoc sensitivity, not the decision rule.** Grouping the bootstrap
by 161 typed macros rather than bodies gives [−.03262, −.00112]. Four
strict pairs had at least one host submission ≥ event time, kept in the
primary; on the other 189, error .21188 → .18723. Max reported workspace
130,023,424 bytes belongs to the split launch, **not** this host-only
term. `graph/busyrate9/sensitivity.json:cluster,recovery,host_below_event,workspace_max`
and `tools/busyrate9/sensitivity.py:evaluate,cluster`.

## R8. Handoff and steering D4

Local-only product tip `8ab4e9170f8`; portable three-part series, tests,
ABI costs and evidence: `handoff/origami-mechanisms.md:Static MI300X compute rate`.
S2 accepts R0 narrowly and requests **new, separate** attribution of GA2
main vs helper plus partial bandwidth and a mixed-power compute probe.
The 778 A/B entries are now exposed. Neither old price inputs nor B scores
change. No new test on C until a new independent profile and comparator
are frozen. Use GPU 7 only unless the peer explicitly vacates other slots.

## R9. S2/S2.1 power and partial-service probes (before timing)

**Graph edit to test.** Replace only the input profile on the R2
`GRID_FILL → TIME` edge; keep every structural edge, R0–R7 result and
all old price files fixed. Independently probe `GlobalAccumulation=2 →
partial traffic → TIME`. Source: `tools/busyrate9/traffic.py:registration`,
`graph/busyrate9/traffic.json:design`. No exposed A/B rate or helper
measurement becomes a constant. The review-10 B replication agrees with R7.

- **Mixed.** Predicted rate at 76/152/228/304 groups is R2's MFMA-only
  profile; predicted fixed-work change is `100*(rate76/rate−1)`, **not**
  a prediction of total dispatch time as traffic increases. Hypothesis:
  the drop is larger with concurrent memory demand. One full-width stream
  (1,275,068,416 bytes at full fill), one wrapping stream (9,961,472 bytes),
  eight independent FP32 accumulators and a one-step prefetch. At 256
  threads, 48 KiB dynamic LDS, require one WG/CU. Seven rotated blocks of
  32 warm + one hot per fill. Output must repeat including an exact first
  wave. Extract median across blocks of `0.1*Σcycles/Σticks` from stamps,
  not event time, at each fill. Source: `tools/busyrate9/traffic.cpp:mixed,ladder`,
  `tools/busyrate9/build.sh:traffic`. This tests the power hypothesis;
  cache residency and HBM transactions are not measured by these stamps.
- **Partial service.** Nine rotations at 64 KiB–256 MiB FP32 payload,
  8 warm + 48 hot HIP calls. Control launch, coalesced write, four-plane
  read/reduce plus write of payload/4, then both consecutively; check each
  reduction element. `tools/busyrate9/traffic.cpp:bandwidth,fill,reduce`.
  Null predicts 3520/2100 µs per launch plus logical bytes at the
  analytical 7.3125 TB/s MALL rate (no occupancy correction), from
  `shared/origami/include/origami/heuristics.hpp:POSTGSU_KERNEL_LAUNCH_OVERHEAD`,
  `shared/origami/include/origami/hardware.hpp:get_arch_constants` and
  `shared/origami/src/origami/hardware.cpp:get_hardware_for_arch`.
  Interpolate median elapsed time linearly in byte count, no extrapolation.
  A streaming control is not a PostGSU kernel. The GA2 attribution must
  debit what Origami **already** charges to stores and the helper.
- **Decision boundary.** S2.1 requests 5 µs resolution per arm of new
  exposed GA2 attribution. A/B expose where to look, not magnitude inputs.
  No timing C before separate registration. Record disagreements, not
  just improvements. All these probes are calibration, never held out.

## R10. Streaming while computing changes the power curve [measurement]

`8460a4856fc:graph/busyrate9/traffic.json` froze the null and extractor;
`orchestration/ledger/busyrate9-traffic.jsonl:1-6` is the complete GPU 7
receipt (20:53:25–33 UTC pool clock, 8/10 zero-use polls including guards,
before and after idle, M3000100, 750 W, ROCm 7.2.0). Reproduce with
`PYTHONPATH=tools python3 -B -m busyrate9.traffic 8460a4856fcdc33de9a00902552bd0481385e39b`.
Source: `graph/busyrate9/stream.json:mixed,stream_us,receipt`.

| Groups | R2 GHz | Mixed GHz ± block SD | Cycles/group | Fixed-work change |
|---:|---:|---:|---:|---:|
| 76 | 2.08490 | 2.06558 ± .00243 | 1,176,505 | reference |
| 152 | 2.06378 | 1.71431 ± .00656 | 1,176,560 | +20.49% |
| 228 | 2.03228 | 1.43370 ± .01808 | 1,176,600 | +44.07% |
| 304 | 1.85713 | 1.22307 ± .00722 | 1,176,562 | +68.88% |

The **40.79% drop** at nearly constant stamped cycles rejects transferring
the MFMA-only profile to this mix. Full-fill rate is near R6's 1.21 GHz
split median. This is not proof all GEMMs operate there: no HBM transaction
count, one card, one instruction mix and a longer kernel. The only new
clock inputs are the four raw medians (profile SHA-256 `8a96059568b2…`).

| FP32 MiB | Write µs | Reduce µs | Both µs | Median paired excess µs |
|---:|---:|---:|---:|---:|
| 4 | 2.50 | 2.72 | 7.12 | 1.84 |
| 16 | 5.98 | 2.93 | 21.50 | 12.54 |
| 64 | 15.78 | 27.67 | 56.77 | 13.37 |
| 128 | 28.34 | 51.77 | 94.00 | 14.14 |
| 256 | 52.78 | 97.49 | 165.15 | 14.75 |

Paired excess is median(`both − write − reduce`), not a subtraction
of medians. At 128 MiB, logical service rates including launch are
4.74, 3.24 and 3.21 TB/s. Warm reduction can be **much** cheaper than
consuming freshly written partials. Cache state, pipeline turnaround
and cross-die traffic are hypotheses, not separate costs to sum.
Check `both − write` as an incremental proxy, alongside a true main/helper
event split. This profile's four-plane reduction and FP32 output are
byte-matched controls, not all real helper variants.

## R11. S3: charge the right component [before attribution]

**Population.** All 151 exposed GA2 bodies in the A/B registration,
83 forced splits and 68 natural splits removed, no outcomes used for
sampling. Measure shipped-mode AG (primary) and strict ST (control),
not 302 independent bodies. S3 lends GPUs 0–7 until C. Registration:
`graph/busyrate9/service.json:design.rows,shards`. Per-arm costs reproduce
the peer's native `371a329f7b6` total cycles and split them into post and
remainder (`tools/busyrate9/service.py:panel,price,registration`,
`tools/splitcost/service.hpp:native_post_cycles`,
`shared/origami/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`).
Original `ca39d019f5b:tools/perfwave9/protocol.py:bind,validate` checks
packed parts, launch dimensions and pointers. Require 256-thread VW4
geometry on the serialized helper; don't derive parts from a symbol.

**Measurement.** `tools/busyrate9/service.sh:prepare` applies `service.patch`
to the pinned worker. Preserve `Arm::gate` and `timed` (8 mirrored ABBA/BAAB
blocks, 4 warm + 48 hot per slot). After this uninstrumented pass, run 16
mirrored blocks, 4+48 per slot, with per-launch HIP start/end events on
the main and optional helper. Also replay each original function, packed
arguments and grid in isolation for a cache-hot check. No new search or
selection. Compare the event sum with normal whole-call time; report gaps,
not hidden host or cache time charged to the helper. For each component take
the median of the per-block two-slot means. Check both sides of the central
distribution-free median interval (order statistics 4 and 13 for 16 blocks,
1 and 8 for 8) against 5 µs. This precision screen assumes independent
blocks; systematic event perturbation is a **separate** limit.

**Accounting.** Normalize to the measured no-split anchor using
`factor = full_unsplit / ext_cycles_unsplit`. Then the missing split
time equals `(event_main − factor*main_cycles) + (event_post −
factor*post_cycles) + (full_split − event_main − event_post)` per body.
Contrast observed post and the R10 consecutive-minus-write proxy at
`(partial_bytes+D_bytes)/1.25` with the existing post price, not zero.
Screen the main residual against the **entire** stand-alone partial
write net of control. It is not a rigorous upper bound on a different
access pattern and must **not** be added to an already priced store.
No price is learned from these outcomes. C remains embargoed.

## R12. S3.1: stream intensity and neighbors [before simultaneous run]

**Receipt, not interpretation.** R11 `ecb7af962e1` returned 55/55
batches and 19,328 component slots, all eight GPUs before/after idle,
20:57:55–20:58:54 UTC pool clock (113/616 idle samples including guards),
`orchestration/ledger/busyrate9-service.jsonl:1-81`. No new profile from
these GEMM labels.

**Prediction.** `graph/busyrate9/array.json:design` freezes a zero
neighbor effect and the R2→R10 linear interpolation, clamped above R10,
as nulls. `tools/busyrate9/traffic.cpp:mixed,ladder,barrier` rotates
the same four fills, first on card 7 alone (all locks held), then at
equal fill on all eight with a rendezvous per slot. The middle launch
of 65 is measured; the last 32 use independent output and stamp storage.
Require all eight projected hot intervals inside the common loaded
window using monotonic host bounds and HIP warm/hot/tail durations.
At any fill call >1% change on card 7 with nonoverlapping seven-block
ranges resolved; always use the median of per-card medians at full
neighbor load for the simultaneous panel, never pick by GEMM score.

**CPU input for F2.** Use wide-stream bytes per matrix FLOP relative
to 1/512. For each group of four steps the probe streams 4×8 bytes
per lane and issues `steps*8` MFMAs of `2*16³` FLOPs per 64 lanes;
pressure is `16/steps`. New probes at 32 and 4 bracket the old 16.
Knots 0 (R2), .5, 1, 4; interpolate GHz, clamp outside. Use Origami's
warm `l2_miss_bytes` as a proxy for traffic beyond L2, **not** a
claim about measured HBM bytes. See `tools/busyrate9/neighbors.py:rates`,
`shared/origami/src/origami/gemm_extensions.cpp:trace_panels`.
This ignores sparse loads, load-only caches, duration transients and
power from non-matrix ops. F0 keeps R2 exactly. F1 and F2 are nested
prospective comparisons, not a rewrite of B.

## R13. A helper is missing time, not the whole gap [exposed]

Source: `graph/edits/codex-busyrate9-service.json:results`, per-body
`graph/busyrate9/attribution.jsonl:times,budget_us,precise`. Replay
`PYTHONPATH=PEER_TOOLS:tools python3 -B -m busyrate9.attribution` with
`00776d4e9d5:tools/perfwave9`. `tools/busyrate9/attribution.py:analyze`
also replays the unmodified peer checks on picked and bound UID, packed
launch, workspace, gates, and slot counts, then every instrumented launch
count. All 151 × 2 pairs returned. Medians in µs are taken separately;
they need not sum. Per-body budgets close algebraically.

| Pair / exposed group | n | Missing | Main excess | Post excess | Unassigned | Both-arm joint precision |
|---|---:|---:|---:|---:|---:|---:|
| AG | 151 | 19.15 | 9.31 | 10.69 | −1.54 | 70 |
| AG forced split | 83 | 17.40 | 6.64 | 12.66 | −.29 | 42 |
| AG natural split | 68 | 24.91 | 18.73 | 8.66 | −2.42 | 28 |
| AG joint precision subset | 70 | 14.08 | 7.00 | 9.32 | −2.42 | 70 |
| ST | 151 | 18.93 | 8.95 | 10.98 | −1.51 | 79 |
| ST joint precision subset | 79 | 14.36 | 7.52 | 9.34 | −2.29 | 79 |

**Precision is component-specific.** At R11's 5 µs screen AG passes
74/151 full, 137/151 main, 151/151 helper; ST 83, 134, 150. This agrees
with review-10 R12. Joint includes both arms of all three, not closure.
AG 128/151 and ST 126/151 have both event sums within 5 µs of plain
whole-call timing. Outer instrumented AG wall time itself is +11.61 µs
on the split arm: **do not** assign timestamp overhead to PostGSU.
Main isolation difference +.91 µs, helper medians 21.49 in situ, 18.41
isolated. `tools/busyrate9/attribution.py:interval,blocks,decompose`.

**Hypothesis check.** Post costs more than the scaled native allowance
in 148/151 AG cases, main in 147. Pricing a real helper is justified;
equating its entire price to the missing amount is not. After accounting
for post **excess**, even the entire R10 write screen leaves >5 µs
unexplained in 42/68 natural splits but only 8/83 forced splits. The
four-plane incremental probe overshoots real post in 136/151 (median
+7.87 µs). Replacing the helper with that proxy is a strong extrapolation.
These errors are not rate inputs. A post change alone cannot repair both
directions; the natural-split main remains an open mechanism.

## R14. Array instrument refusal and prospective repeat

Reject `4868d8d6942` in full. All 8 jobs exited successfully but six
aggregate samples exceed the 2.2 GHz sanity limit, some sums near 2⁶⁴,
and one synchronized slot fails conservative time containment by 1.112 ms.
Cause of the counter discontinuity is unknown; not a price or a physical
frequency. `orchestration/ledger/busyrate9-array.jsonl`, 21:01:52–21:02:06
UTC pool clock, 83/160 zero polls, all eight idle at boundaries.
`tools/busyrate9/neighbors.py:rejected_run` retains the rejection audit.

**Before repeat.** Keep R12's nulls and graph path. Add a per-group
physical-rate check **before** aggregating unsigned counts and increase
7 to 15 rotated blocks. Exclude the *whole* matched slot (all cards,
including solo wherever paired) for any group outside (0,2.2) GHz or
nonpositive shared-window margin. Require at least seven complete slots
per fill. Use all complete slots, report refusals, never borrow old ones.
`graph/busyrate9/cohort.json:design`, `tools/busyrate9/traffic.cpp:ladder`,
`tools/busyrate9/neighbors.py:registration,replay`.

## R15. Power mix resolves, neighbor effect does not [measurement]

`b565d05f840:graph/busyrate9/cohort.json` → `orchestration/ledger/busyrate9-cohort.jsonl:1-34`
→ `graph/busyrate9/array-rates.json:profiles,neighbors,invalid_groups,margin_us,rejected`.
21:05:28–50 UTC pool clock, 90/240 zero readings including setup and
solo, all idle before/after, all 750 W M3000100. All eight synchronous.
At each intensity 58/60 synchronized slots valid, minimum 14 per fill.
Two slots each at 0.5 and 1 failed group stamps (170 and 127 groups),
two at 4 failed time containment. Smallest **accepted** margin 4.994 ms.

| Relative beyond-L2 pressure | 76 GHz | 152 GHz | 228 GHz | 304 GHz |
|---:|---:|---:|---:|---:|
| 0 (R2) | 2.08490 | 2.06378 | 2.03228 | 1.85713 |
| 0.5 | 2.06434 | 1.74394 | 1.49292 | 1.28900 |
| 1 | 2.06439 | 1.68413 | 1.43219 | 1.20197 |
| 4 | 2.08076 | 1.65945 | 1.29794 | 1.08334 |

Same-card change solo → all-eight at pressure 1: −.050%, −.344%,
+.034%, −.762%. **None** passes the registered resolution threshold.
This does not establish independence. Do not force monotonicity at low
fill; keep this profile, SHA-256 `12d9a6d43bbb…`, for the F2 input.

**Precision follow-up, before timing.** Only the 110 cases missing at least
one joint AG/ST screen get two further identical passes on the same card.
No price, program, launch or gate changes. R13 stays primary. Show ranges
of run medians separately from the pooled descriptive 24/48-block screen;
the latter is not a new confidence claim after selection by precision.
Source `tools/busyrate9/precision.py:registration,replay`.

## R16. Precision follow-up and PostGSU transfer contract

**Measured.** `c7f2eebceed:graph/busyrate9/precision.json`,
`orchestration/ledger/busyrate9-precision.jsonl:1-120`, all eight
21:08:23–21:09:55 UTC pool clock, 126/920 zero polls including setup,
all idle at boundaries. `graph/busyrate9/precision-result.json:results`:
after the two extra passes the descriptive AG counts are 142 full,
150 main, 151 post, **142/151 joint**; ST 144, 151, 151, **144/151
joint**. Among 110 repeated cases the run-median range of split main
and post is ≤5 µs for all, for AG medians .91 and .83 µs respectively.
The inferred gap has range >5 µs for 11 AG and 10 ST. Neither extra
passes nor component precision resolve every full-call discrepancy.

**New probe, before timing.** Directly measure just the required GA2
helper after synthetic coalesced writes, no GEMM. From the exposed
packet inventory bind the unique function per release, output type and
serialized part-count bucket. Confirm actual g (2–8), 256-thread VW4
geometry and normalized packet digest, not a parsed function name.
Use six payload scales (1, 4, 16, 32, 64, 128 MiB rounded down to a
whole group), 1024 rows, independent integer data and exact checks of
every output before and after. Rotate seven blocks; 8 warm + 32 hot
per scale, per-launch events on the helper alone. The null predicts
incremental R10 consecutive-minus-write µs matched by total bytes.
Median across card medians, interpolate linearly in output elements
within each (g,D) class, no extrapolation. This **replaces**, not
supplements, parallel post. Never change the incumbent. Source:
`graph/busyrate9/post.json:design`, `tools/busyrate9/post.cpp:packed,main`,
`tools/busyrate9/post.py:registration,knot,estimate`.

## R17. Helper estimates and C holdout audit

**Measured.** `2f85540ebba` → `orchestration/ledger/busyrate9-post.jsonl:1-50`.
All eight cards, 21:11:29–45 UTC pool clock, 88/160 zero polls including
setup, idle before and after. For 126 synthetic knots the R10 incremental
stream proxy is +6.72 µs high (median signed, median absolute 6.72).
Examples in `graph/busyrate9/post-rates.json:slots`: FP32 D, g=2 at
1/16/64/128 MiB partials takes 5.12/9.39/28.10/50.65 µs. Replay with
`tools/busyrate9/post.py:replay`. This is an event, not a host launch
overhead or end-to-end kernel time.

**Transfer, not validation.** On 151 exposed AG arms, the scheduled
helper lookup has −3.42 µs signed, 3.42 µs absolute median error versus
the in-situ post event (105/151 within 5 µs). ST −3.32/3.32, also 105.
`graph/busyrate9/transfer.json:metrics`, `tools/busyrate9/attribution.py:transfer`.
The prior dispatch, store distribution and aspect ratio differ. Do not
fit out the deficit or append another launch charge.

**Verified C provenance; not a release.** `tools/busyrate9/cohort.py:roster,bind,audit,verify_logic`
uses `50ee0fae9f2:tools/perfwave9` and the committed registration, not
outcomes. `graph/busyrate9/c-proof.json:identity,history,mbsk`,
`graph/busyrate9/c-packets.tsv`: 512 distinct IDs/UIDs/symbols/texts/problems,
no overlaps after closure including A/B and queue (10,585 excluded UID,
6,684 symbols, 5,902 bodies, 5,830 problems). 128 bodies in each GA ×
split-direction cell; 96 previously unseen typed macros. All 256 GA3
entries have `MultipleBufferSingleKernel` and `MbskPrefetchMethod=0`
in the source logic referenced by the UID/index crosswalk over 20 files.
All GA2 entries have `MultipleBuffer`. Method is read from codegen state,
not a name or a new default. Runtime split is still verified from packets.

## R18. C contract [prospective, before release]

**Decision.** One primary: **F2 minus F0** on strict ST as in B, all
valid C bodies in plan order, first pass only. Pass if the upper end
of the paired 95% bootstrap interval for the difference of medians of
absolute log-ratio error is strictly negative (10,000 body draws,
NumPy default generator seed 9315). No filtering on direction, SD,
noise or repeats. Report all 512 submissions; separate refusal count.
F1−F0, F2−F1, comparisons vs native, stock and zero, four GA/direction
cells, novel macros, shipped AG, USO/WGM and repeat diagnostics are
secondary. No promotion by picking the best realized ablation.
`tools/busyrate9/forecast_c.py:PRIMARY,independent,predict_c`.

**Counterfactuals.** Same tile, problem and UID at both endpoints. Use
`100*(after/before−1)` on each model's total reference cycles. No
calibration intercept; unsplit measurements used for R13 attribution
are never forecast inputs. `tools/busyrate9/reduction.cpp:service` is
a research-only native analytical adapter built against pinned Origami.
It checks reconstruction of the original bill to 1e−7 cycles and
refuses inconsistent split, class or residency assumptions. No change
to the three-patch product series. Profiles and build hashes in the
forecast; per-arm term audit in `graph/busyrate9/c-components.jsonl`.

- **F0:** the same `371a329f7b6` mechanisms plus R2 rate from B
  (`596d61bbfae`), not an updated choice of clocks. Require independent
  stock/native cycles, flags and launch diagnostic hashes, and check
  aliases have identical costs. `tools/busyrate9/held.py:reference`.
- **F1, GA2:** replace `compute_parallel_reduction_latency` with R17
  direct post µs × 2100. Raise the **entire already paid** main epilogue
  to at least R10 stand-alone write minus control at `4*g*M*N` bytes,
  not another write on top. `shared/origami/src/origami/gemm.cpp:compute_epilogue_latency`
  already charges split FP32 stores. This floor is a conservative
  accounting convention, not proof of non-overlap.
- **F1, GA3:** the existing `gemm.cpp:compute_epilogue_latency` charges
  one sync per peer plus read, accumulate and D, then
  `shared/origami/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`
  multiplies the tile total by grid rounds. Instead, subtract exactly the
  difference between that bill and the **same** `detail::price_tile`
  with inline reduction suppressed. This is a cost component, **not** a
  parallel launch. Assert prologue, main loop, LSU and weight unchanged.
  In `projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:344-346,1191-1199,1213-1218,1767-1785,1813-1820`,
  method 0 with g=2 keeps one partial local and the designated final WG
  polls; g>2 uses a decrement to elect one WG which reads **g**, not
  g−1, workspace partials (`GSUSynccodegenOpt`). Charge one critical
  handoff per **output** round, not one serial poll per peer in every
  split round. Use native SALU + 2 barriers + one SMEM as the latency
  proxy for either handoff, not a claim of identical instructions.
  Add max(read time, VALU add time) over finalists, plus D time for
  g>2. At g=2 the base's second FP32 store stands in for the D writer.
  Use native MALL bandwidth limited by active output tiles, 64 lanes,
  actual packed threads, tile area and g−1 adds per output. Constants:
  `shared/origami/include/origami/heuristics.hpp:EPILOGUE_SALU_OVERHEAD,L_BARRIER,EPILOGUE_L_SMEM`,
  `shared/origami/src/origami/gemm.cpp:compute_mem_bw_from_occupancy`.
  Does not price multiple polling iterations, cross-die contention,
  partial overlap across tiles, or atomic latency separately.
- **F2:** add R15's pressure-dependent rate to F1. For the measured
  16×16×16 f16/bf16 instruction class use `512*l2_miss_bytes / (2 *
  tiles * MT0 * MT1 * DU * ceil(K/DU))`, 0–4 clamped, then interpolate
  by fill. DepthU tail waste and full edge tiles are explicit proxies.
  The 56 unmatched f32 bodies **retain F1**, counted in the primary.
  Inputs in `tools/busyrate9/reduction.py:pressure,profiles,inputs,price`.
  Validated only as prediction, never as an enable rule.

## R19. Release and paired scoring audit

**Verified, no timing read for these checks.** Held C `1d39f7aea2a`,
`graph/busyrate9/held-c.json` SHA-256
`6e16c1e39bfeb8742451adec3931af03690110fee1d0e28a0f96ee97d254e88a`,
committed 13:22:03 PST → observed 13:22:29 → verified 13:23:11
(`8f992552be3:graph/perfwave9/release-c.json`). The original controller
shadowed its registration with a staged file hash before checking the
replica list. The peer separated those variables in
`58f70794b42:tools/perfwave9/worker.py:admission` and registered
`graph/perfwave9/c-launch.json` (SHA-256 `f031cc212122` prefix).
`tools/busyrate9/score_c.py:audit` permits **only** a worker digest change
from `50ee0fae9f2:graph/perfwave9/c-freeze.json`, not a different plan,
gate, price, admission or replication sample.

**Denominators from the packets**, not kernel names: 3,474 physical
endpoints; 4,766 logical contrasts including 456 identical-packet no-ops;
4,310 non-identity labels mapped to 3,230 physical pairs. In particular
strict ST is the physical ST pair 360 times and **exactly** the AG pair
152 times. Recheck both complete serialized launch sequences on the
latter, not just the main. The strict estimate uses all 512 once each.
`graph/busyrate9/c-packets.tsv`, `50ee0fae9f2:tools/perfwave9/schedule.py:comparisons`,
`tools/busyrate9/score_c.py:observations`. Do not treat ST and AG as
independent panels. For WGM, only score proposals frozen by the peer's
`schedule.py:repair`; report actual losses rescued, not just cases that
were already good. The 52 same-device repeats are an uncertainty audit,
per `7280c1d7e95:graph/perfwave9/c-commitment.json:sensitivity`, never
included in a primary timing, price or fit.

## R20. C held-out result, December 17, 2026

**Failed primary, not a near-pass.** F2 minus F0 on all 512 strict
incumbent edits: **−.02665 [−.07078, +.00617]** (R18 difference of
medians). The upper bound is positive. The result improves 324 prices
and worsens 188; the count of improvements is not the test. Do not
replace it with a GA2-only test or pick the best model per kernel.

**Verification.** `747badb1544:graph/perfwave9/c-C.json:start,end,ledger,windows,batches`
and `c-C-pairs.jsonl:1-3230`, worker commit `58f70794b42` at 13:25:08
PST, after R19's publication and release. The measured workstation
minus pool offset was +51.257 ± .096 s; corrected release to workers
13:25:33.018 PST (bracket uncertainty, not a drift guarantee). Primary
8× MI300X pool, SKU M3000100, 750 W each, sampled clocks not locked,
gfx942 304 CUs, HIP driver/runtime 70226015. 0% use before and after,
eight clean timed exits, 255.87 s from release, 21.31% zero-use polls
(22.15% with locks). All 49 batch manifest and output hashes, the
packet and bitwise gates, and every slot independently replayed against
the raw transcripts. All 512 accepted; no replacements. First pass and
same-card repeats did not overlap. No timing was acquired by this
scorer, no alteration of prices or selection by observed cost.

**Measured latency ratios.** For each physical pair use 8 alternating
ABBA/BAAB blocks, 4 warm and 48 hot calls per slot; take the median
of ratios of arm means. One mirror floor is the larger arm's median
absolute mirror gap relative to pair mean (`tools/splitx/score.py:paired`).
Signs score only measured changes above that floor, ties miss. Rho and
median absolute log error include every strict row. “Within” counts
signed errors within the row's floor over **all** observations. Source:
`graph/edits/codex-busyrate9-c-measured.json:metrics[gsu_strict.edit]`,
`graph/busyrate9/c-pairs.jsonl:1-3230`, `tools/busyrate9/score_c.py:metrics`.

| Price | Sign hits / 512 resolved | Spearman | Median absolute ln error | Within / 512 |
|---|---:|---:|---:|---:|
| Stock Origami | 0 | undefined | .59917 | 0 |
| Zero | 0 | undefined | .59917 | 0 |
| Existing native mechanisms | 503 | .80009 | .23573 | 10 |
| F0: B rate | 503 | .80975 | .21988 | 9 |
| F1: F0 + reduction | 502 | .80312 | .28303 | 19 |
| F2: F1 + power mix | 500 | .82037 | .19322 | 30 |

Mirror: 512/512 directions and 509/512 sizes resolve. Replacing the
floor by max(floor, SD) gives 506 and 494; F2 hits 496/506 directions
and 51/512 within that larger floor. One pair contains a host submission
at least as long as the event; retained. Median observed change +82.06%,
median F2 +85.19%, median mirror floor 1.425 pp. A blind “forced costs
more” vote scores 509/512. Sign accuracy is not evidence of a useful
optimizer here. In **both** GSU modes all nine F2-predicted wins were
resolved losses and all three observed wins were missed (filter
`graph/busyrate9/c-pairs.jsonl:1-3230` on `labels` containing `gsu.edit`
or `gsu_strict.edit`, `prices.F2 < 0` versus `observed < -floor`).
Stock and zero are identical ties, not competing kernels.

**Secondary differences**, same paired draws, not adjusted for multiple
contrasts. F1−F0 **+.06315** [.01785, .09363] even though 305 individual
losses decrease. F2−F1 **−.08980** [−.11283, −.06230] (253 improve,
87 worsen, 172 unchanged). F2−native −.04251 [−.08834, +.00373];
F2−stock and F2−zero −.40595 [−.47082, −.36870]. As an extra diagnostic,
repeating B's F0−native contrast on C gives −.01585 [−.02701, +.00251];
the B result does **not** independently clear the same bound here.

**Where the model breaks.** Descriptive strata from the same graph
record `:primary_strata`. “Add” goes from one part to a forced split;
“remove” reverses a natural split. Error columns are median absolute
log errors. Last column aligns the signed log error as split relative
to unsplit in *both* directions, so negative means optimistic.

| Regime | n | Native | F0 | F1 | F2 | F2 signed, split-oriented |
|---|---:|---:|---:|---:|---:|---:|
| GA2 add | 128 | .18518 | .15973 | .08677 | .07664 | −.01316 |
| GA2 remove | 128 | .51687 | .48266 | .37989 | .15613 | −.15613 |
| GA3 add | 128 | .17424 | .17000 | .23955 | .23779 | −.23779 |
| GA3 remove | 128 | .18561 | .18614 | .40423 | .36260 | −.36260 |
| 96 novel typed macros | 96 | .25390 | .23322 | .23640 | .22961 | −.18093 |

The GA2 improvement is real on these observations but **173/256** F2
splits still cost more than predicted by over a floor after alignment.
For GA3 that count is **235/256**. The tree replacement cuts too much
from the split bill even before pressure is introduced. This is a
failure of the proxy as a whole, not proof of a particular missing
instruction, sync delay, hardware effect, or transferable price.

## R21. What the nested comparison does and does not identify

**Frozen inputs, not measured stage times.** `tools/busyrate9/score_c.py:support`
replays `graph/busyrate9/c-components.jsonl:1-512` without labels.
`graph/edits/codex-busyrate9-c-measured.json:frozen_support`:

* GA2 median old post 11.93 µs → 22.35 µs synthetic helper. The write
  floor adds a median 5.41 µs and binds in 251/256 cases. GA3 median
  tree 14.46 µs → 2.11 µs. These are medians of *components*, not a
  decomposition of the median signed error. F1 changed all 512 strict
  prices. It moved split-oriented signed log error −.33205 → −.16127
  for GA2 but +.06915 → −.33344 for GA3. Thus F1's pooled loss is not
  evidence that timing helpers was useless.
* The measured F2 instruction class covers 256 GA2 and 200 GA3 kernels. The
  56 f32 fallbacks are all GA3. For eligible **split arms**, the median
  F1 clock is 1.857 GHz for both; F2 predicts 1.225 GHz and 1.199 GHz
  respectively. 32/256 and 63/200 hit the high pressure clamp, as do
  39/256 and 86/200 unsplit arms. Only 204 GA2 and 136 GA3 strict prices
  move by >1e−9 pp. Changing compute before overlap need not change the
  total. The F2−F1 comparison is conditional on this reduction model:
  there was **no** pressure-only arm on native reduction. No claim that
  the mixed ladder independently improves F0, or measures C's clocks.

**Other edits.** In the measured record `:metrics` the unguarded USO-off
GSU edit AG gives .23150 native, .22275 F0, .27914 F1 and .19891 F2
vs .59755 zero. F2 rho .82102; 500/512 resolved signs. For the following
three controls, ties count as misses; “calls” excludes tied prices among
the resolved. These rows do not constitute three independent panels.

| Contrast | Direction / measured | Size / measured | F2 hits / calls | F2 rho | F2 error | Zero error |
|---|---:|---:|---:|---:|---:|---:|
| SU0 = USO1 | 72/360 | 36/360 | 6/10 | .0197 | .00434 | .00436 |
| USO2 | 84/360 | 47/360 | 14/19 | .0853 | .00505 | .00512 |
| Strict split WGM increment | 169/268 | 126/268 | 46/68 | .2652 | .00666 | .00679 |

No robust recovery. Under the peer's predeclared WGM proposal rule,
264 proposals per split mode, one no-worse outcome but **0/263**
resolved regressions rescued in either mode (`:recovery`). No proposal
on the three stagger controls. The maximum 134,217,728 bytes of reported
workspace in `graph/busyrate9/c-pairs.jsonl:1-3230` belongs to the split
launch, not these changes to the host-side cost model.

**Replication.** `graph/busyrate9/c-replicas.jsonl:1-359`, graph record
`:sensitivity`, `tools/busyrate9/score_c.py:sensitivity`. Same machine,
same GPU per UID, separate processes after **all** primary batches.
Median absolute log-ratio drift per UID by physical family, converted
back to a percent after taking the across-UID quantile:

| Family | Repeated UIDs | Physical pairs | Median | p90 |
|---|---:|---:|---:|---:|
| GSU | 52 | 91 | .704% | 2.637% |
| SU / USO | 39 | 78 | .443% | 1.363% |
| WGM | 32 | 190 | .311% | 2.119% |

Use the larger of mirror and other-UID median drift expressed in the
pair's pp. Below 3% require a repeat above that floor with the same
direction. That leaves 508/512 strict (F2 hits 498), 18/360 USO1 (3)
and 24/360 USO2 (2). Unrepeated small effects are unconfirmed, **not**
necessarily noise. Drift quantiles, resolution counts, existing native
hits and WGM rescue counts agree with `747badb1544:graph/perfwave9/c-noise.json:rates,checks`
and `c-C-score.json:edits`. These diagnostics do not change R20.

**Decision and hypothesis.** Keep the simple clock input optional and
defaults unchanged. Archive F1 and F2 as negative/conditional evidence,
not a deployment patch. The strongest remaining evidence against the
GA3 proxy is the reduction-only comparison in *both* directions, not
the sign count. For a future graph edit, directly measure the interval
from first partial ready through final output visibility under controlled
arrival skew, separately at g=2 and g>2. A one-round handoff predicts no
extra unhidden wait once all partials are ready. Test the handoff itself
before pricing a new edge; no coefficient or revised price from C. A,
B, C, repeat UIDs and their aliases are now exposed.

## R22. Reproduce without GPU access

Run in `polymorphic-tensile/` with the `pt/codex-perfwave9` objects
available. These commands tested the committed evidence, not a rebuilt
model. Do not overwrite the B snapshot with the C decoder; C's amended
worker is verified at the actual **launch** hash separately from the
original **packet** snapshot. `tools/busyrate9/evaluate.py:audit,measure`
and `tools/busyrate9/score_c.py:audit,observations,batches,score`.

```sh
scratch=$(mktemp -d)
mkdir "$scratch/B" "$scratch/C"
git -C .. archive 00776d4e9d5:polymorphic-tensile/tools perfwave9 | tar -xC "$scratch/B"
git -C .. archive 50ee0fae9f2:polymorphic-tensile/tools perfwave9 | tar -xC "$scratch/C"
PYTHONPATH=tools python3 -B -m busyrate9.score
PYTHONPATH="$scratch/B:tools" python3 -B -m busyrate9.evaluate
PYTHONPATH="$scratch/C:tools" python3 -B -m busyrate9.score_c 747badb1544
PYTHONPATH=tools python3 -B -m pytest -q tools/busyrate9
```

For the extra raw stdout and gate check, append `--directory` with the
local capture directory B1 or C2 respectively. Both forms reproduced the
score hashes. The test `tools/busyrate9/test_rate.py:test_published_c_decision_without_external_peer_modules`
recomputes every paired interval and the repeat diagnostic counts from
tracked pairs alone. The score record and repeat file are distinct;
neither substitutes for an independent future test.

## R23. D5 confirmation protocol [prospective]

**C remains a failed primary.** `graph/edits/codex-busyrate9-c-decision.json:ops`
records the inline F1 price as a measured negative in both held-out GA3
cells. The two GA2 cells improved as secondary analyses, **not** a
validated edge. Per S4 (`46283670601:notes/claude-steer-9.md:S8.5`),
test the hypothesis generated by those cells on a fresh, GA2-only panel
D. No change to the prices, constants or device code. No use of D to
rescue a failed pooled test, price GA3, or infer an enable rule.

**One D primary.** Freeze the complete nested F0/F1/F2 forecast at
`1d39f7aea2a` applied unchanged to peer D. Exclude C and all prior
exposures before registration. Strict USO1 GSU, every valid D body once
in D plan order; no replacement or filtering by noise, effect, direction
or macro. Use the same absolute log-ratio loss and difference of medians
as R18. New seed **9327**, NumPy default generator, 10,000 paired samples
of bodies with replacement. Pass iff the upper endpoint of the 95%
percentile interval on F2−F0 is strictly negative. Secondary: F1−F0,
each natural-split cell, native versus zero, sign versus always-slower,
rank and resolution. No test-set tuning. Freeze on origin before the
peer releases D; if still untimed at 16:30 PST preserve it blind.

## R24. D identity and price audit [before release]

**Frame.** `a7115e3d818:graph/perfwave9/d-plan.json` SHA-256
`2b0b16f56577dfeacc035d75bde8c049da6f62a7d488a4849e7757a2211207c4`.
Reproduced the C draw, then D continuation at that commit, on CPU with
the peer's `tools/perfwave9/panel_d.py:draw`. It preserves seed 9420917,
caps, priority counts and order, closes C aliases and takes the scarce
GA2 removal cell first. 192/84 eligible bodies before collisions yield
**105 additions and 81 removals** respectively, not 128 per cell. No
compatible unused keys remain under this rule. The new panel has **zero
novel typed macros**: a kernel holdout, not a new-family test.

**Checked.** `tools/busyrate9/cohort_d.py:replay,registered,bind`,
`graph/busyrate9/d-proof.json:identity,history,supply`. Closure excludes
11,677 UIDs, 7,196 symbols, 6,414 instruction bodies and 6,342 problems,
including prior phases, all 1,290 A/B/C rows and the queue registry.
No D collision on any axis. Verified shipped `MultipleBuffer` against
the UID/index and source digest in five logic files. `b2bc00a049a:graph/perfwave9/d-commitment.json`
binds 1,428 first-pass comparisons and 144 independent replay comparisons
on 20 UIDs. `graph/busyrate9/d-packets.tsv:1-1903` binds 1,272 mains
and 631 PostGSU helpers. All 186 strict pairs are physically ST. No
helper symbol, size or write is outside the existing probe support.

**No new price.** `tools/busyrate9/forecast_d.py:parent,load,predict_d`
changes the input population and output envelope only. Check every
registered C source and the four profile hashes, graph, constants, native
revisions and binaries. Run the exact C peer pricing decoder at
`50ee0fae9f2`, not a new D pricing function. Use the original
`tools/busyrate9/held.py:logical,reference`,
`tools/busyrate9/forecast_c.py:endpoint` and peer
`tools/perfwave9/forecast.py:contrast` for all endpoints and price
differences. Check every stock/native endpoint, flags, diagnostics and
delta against the peer's D commitment. No GA3 launch or label inputs.

**Published.** `597d43f940008aee9925946be7083aac4ceeb84c`,
`graph/busyrate9/held-d.json` SHA-256
`76cafca3c638a0765694da91b0630cd5658994866d70917b01f267882dcb4eda`.
1,551 logical endpoints and 1,800 contrasts; `b2bc00a049a:tools/perfwave9/worker.py:validate_peer`
accepted all 186 identities. Median predicted strict latency changes
are +141.75%, +182.20%, +142.52% (F0/F1/F2). F2 predicts gains for two
additions and no removals. These are forecasts only, no recommendation.

**Release.** `1f30bd53335:graph/perfwave9/release-d.json` independently
binds forecast, registration and predictor commits. December 17, PST:
13:45:01 commit → 13:45:22 observed → 13:45:46 verified → 13:46:15 release
commit. The frozen worker and gates are in
`f3c9ea955e3:graph/perfwave9/d-freeze.json` and `d-gate.json`.

**CPU draw replay** (in `polymorphic-tensile/`, same prerequisites as
R22 plus the shipped catalog and release snapshots):

```sh
scratch=$(mktemp -d)
mkdir "$scratch/draw" "$scratch/decoder"
git -C .. archive a7115e3d818:polymorphic-tensile/tools perfwave9 | tar -xC "$scratch/draw"
git -C .. archive b2bc00a049a:polymorphic-tensile/tools perfwave9 | tar -xC "$scratch/decoder"
PYTHONPATH="$scratch/draw:tools" python3 -B -m busyrate9.cohort_d
```

This regenerates only identity and packet checks; scoring uses the
second decoder, while the frozen native **pricing** used R22's older C
decoder. All three hashes are intentional.

## R25. D result [confirmation only, December 17]

**C failed; do not pool.** D tests the GA2-only hypothesis suggested
by the secondary C results. On D the preregistered F2−F0 difference of
medians is **−.11942 [−.19160, −.02926]**. R23 passes. This confirms a
reduction in magnitude error on these separate-helper kernels, not on
GA3, the full library, a new geometry family, or another architecture.
No performance or determinism improvement to a kernel is claimed from
improving a forecast.

**Direct cross-check.** Parsed the D1 first-pass stdout against the
registered commands and extracted ST on each of the 186 bodies. With
`tools/perfwave9/trace.py:validate` at `b2bc00a049a`, reshape 32 events
to 8 blocks, reorder odd blocks by [1,0,3,2], then divide the sum of the
middle two by the sum of the outer two. Take the median, log, absolute
error and paired redraw in registration order. Same result as the
independent review (`eba8d364422:notes/codex-review-10.md:R19`), which
also reports a descriptive whole-macro redraw for the 112 existing typed
macros [−.19741, −.02363]. No repeats, duplicate votes or post-C prices.

**Measured and verified.** `ad88035f208:graph/perfwave9/d-D.json:start,end,ledger,batches,windows`
and `d-D-pairs.jsonl:1-1428`. Same single M3000100 8× MI300X pool,
750 W each, unpinned clocks recorded at the guards, gfx942 304 CUs,
driver/runtime 70226015. First batch 13:45:57.536 pool PST; the run's
clock bracket gives 13:46:49.495 workstation PST (+51.959 ± .092 s),
R19's separate S1 correction gives 13:46:49.036. The bracket is **not**
a drift bound. Either leaves >34 s after release, well before cutoff.
0% use before and after, all 8 clean exits. 120.79 s release to end,
18.59% idle samples (20.34% with locks). Independently verified the raw
15 batch hashes, worker schedule, launch packets, gates and slots and
matched every pair. All 186 admitted, 0 refusals, 0 host-limited ST
pairs. Separate repeats started only after all primary work ended.

**Primary and direction.** Source here and below unless noted:
`graph/edits/codex-busyrate9-d-measured.json:metrics[gsu_strict.edit],directions,primary_strata`,
`graph/busyrate9/d-pairs.jsonl:1-1428`. R20 definitions. Median observed
latency change +115.75%, median mirror floor 1.593 pp. All 186 strict
directions and sizes resolve; using max(SD, mirror) leaves 186 and 183.

| Price | Sign hits / 186 | Spearman | Median absolute ln error | Within / 186 |
|---|---:|---:|---:|---:|
| Stock Origami | 0 | undefined | .76895 | 0 |
| Zero | 0 | undefined | .76895 | 0 |
| Existing native mechanisms | 183 | .73167 | .32712 | 4 |
| F0 | 183 | .73434 | .29953 | 3 |
| F1 | 184 | .89543 | .29337 | 4 |
| F2 | 184 | .93774 | .18011 | 5 |

F2 improves 147 prices and worsens 39 vs F0. But **every measured change
is a loss** in both GSU modes. Always-slower scores 186/186. Both F2
gain calls lose (ST +21.76%, +16.59%). No observed gains means no
evidence about recall on wins. Of 77 strict WGM proposals all are
resolved losses, none rescued (`:recovery`). These are all incumbent
edits, not comparisons against a different solution.

**Secondary contrasts.** F1−F0 −.00616 [−.06972, +.07496] does not
resolve. F2−F1 −.11326 [−.14754, −.07426] is conditional on the revised
service bill. Native−zero −.44184 [−.56758, −.30537]; F2−native
−.14701 [−.21632, −.04504]; F2−stock and F2−zero −.58885
[−.65307, −.48731]. The confirmation does **not** isolate a pressure
effect on unmodified reduction. Cell draws follow R23 within each cell:

| Direction | n | F0 | F1 | F2 | F2−F0 95% interval |
|---|---:|---:|---:|---:|---:|
| Add split | 105 | .15846 | .13028 | .12416 | [−.07031, +.06305] |
| Remove natural split | 81 | .53177 | .46063 | .19607 | [−.35397, −.30963] |

The clearest gain is for **removing** a natural split; the addition
contrast alone does not resolve. Even for removals, 0/81 are within one
mirror floor and F2 still underprices the split arm by over a floor on
80/81. Neither low regret nor accuracy at the noise floor follows.
The shipped-mode AG error is .18198 vs .76309 zero (rho .93923).
USO1 and USO2 see 27/186 and 38/186 resolved directions but F2 gets
only 1 and 3 of them right; rho −.039 and −.017. No general USO gain.

**Diagnostics.** `:frozen_support`: the synthetic GA2 post estimate has
median 25.59 µs vs 13.39 µs prior, the store floor binds 180/186 times
(median +6.16 µs), and median predicted split compute clock falls
1.857 → 1.261 GHz. Pressure changes 136/186 ST prices. These estimates
are not stage measurements on D. `:sensitivity`,
`graph/busyrate9/d-replicas.jsonl:1-144`: 10/144 absolute first/repeat
differences exceed the sum of their floors. Median/p90 relative drift
per UID as in R21: GSU .703/3.160%, SU/USO .328/.733%, WGM .265/.503%.
Matched the peer's counts and drift diagnostics in
`ad88035f208:graph/perfwave9/d-noise.json:checks,rates` and
`d-D-score.json:edits`. These data are now exposed; there is no new
price or retuning step.

**CPU score replay** using R24's decoder (no GPU, no price calculation):

```sh
PYTHONPATH="$scratch/decoder:tools" python3 -B -m busyrate9.score_d ad88035f208
```

Append `--directory` with the D1 capture directory for stdout and
telemetry verification. `tools/busyrate9/score_d.py:same_model,directions,score`
and `tools/busyrate9/score_c.py:audit,batches,observations,metrics`.
The C result is still a failed primary. The D evidence applies only
to the measured GA2 regime and **not** to an enablement decision.

## R26. GA3 stage attribution [premeasurement, calibration only]

**Contract.** C failed, and F1's inline GA3 path made the secondary
cells worse. Split the graph edge for diagnosis, not as a replacement
price. Test whether the existing proxy undercharges even a synthetic
inline tail in isolation. No new GEMM predictions, retuning, or changes
to R18's model. Only the exposed A/B/C GA3 method-0 population enters
this calibration. No access to the embargoed panel.

**Source checks.** `tools/busyrate9/inline.py:population` binds both
strict endpoints from the pinned packet transcripts and checks both
high bits and the count in packed word 1; no name-derived assignment.
It re-reads every solution's method from source with
`tools/busyrate9/cohort.py:verify_logic`. The 477 A, 150 B and 256 C
UIDs give 878 distinct (M,N,MT0,MT1,width,D) tuples. Keep repeats at
their original weight; the unit is a body, **not** an independent
dispatch. R18's codegen distinction is essential: for two splits the
designated reducer keeps its partial local and polls; with more splits
one decrement winner fetches all planes. See
`projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:344-346,1191-1219,1753-1787,1813-1820`.

**Prediction before timing.** `graph/busyrate9/inline.json:design.shapes`
and `graph/edits/codex-busyrate9-inline-forecast.json`. Apply only the
existing native F1 service term (`tools/busyrate9/reduction.cpp:service`)
over a synthetic baseline that writes g FP32 planes. With output rounds
`r=ceil(tiles/304)` and `b=1.21875121875121875122*6e6*min(1,.015*tiles)`
bytes/µs, the added µs are `r*2135/2100 + max(4*M*N*reads/b,
r*(g-1)*ceil(MT0*MT1/width)*4/2100) + D`. Fixed2 reads one and credits
the missing second store against D. Election reads g and adds
`M*N*sizeof(output)/b` for D. Sources:
`shared/origami/include/origami/hardware.hpp:228-236,354-355`,
`include/origami/heuristics.hpp:65-68` and
`src/origami/gemm.cpp:compute_mem_bw_from_occupancy` under `shared/origami/`.
`tools/busyrate9/inline.py:price` matches `f1.new/2100` in
`graph/busyrate9/c-components.jsonl` to <6e−15 µs on all 183 matching
g=2,4,8 cases in C. Across 883 shapes, predicted median F−W is 1.474,
3.134, 4.888 µs for fixed2, elect4, elect8, and 2.287 µs for elect2
(**counterfactual control**). No constants from GEMM outcomes.

**Method.** `tools/busyrate9/inline.cpp:inline_tail,measure,gate,verify`.
Column-major scalar copies; contiguous FP32 planes; one counter per
tile. W writes all g planes, E stops after handoff, F completes the
reduction. E−W vs sync is confounded by one fewer store at fixed2.
Compare F−E to `max(read,add)+D`: only **F** stores D (in both the
fixed and elected variants); E verifies untouched D poison. The E
slot means *elect*, unrelated to the embargoed phase-10 panel E.
Use seven mirrored blocks alternating WEFFEW and FEWWEF, 4 warm/12 hot
dispatches per slot. Median of within-block differences of mirrored
means, not difference of aggregate medians. Floor = maximum over arms
of median absolute mirror gap in µs. Keep unresolved and negative
differences. Poison/verify before and after; require exact integer
outputs, tickets modulo g, bounded polls and one winner per stamped tile.

`tools/busyrate9/build.sh:inline` describes CPU assembly checks on the
pool. The disassembly SHA-256 is
`d9b424322cd7d399d744ec02fada981debf1bfe29d0f9670803342bb5acdc778`;
e.g. elect8 fine reads at offsets `0xea90..0xeb88`, seven adds between
`s_memrealtime` at `0xeb9c` and `0xebd8`, then short store `0xec6c`.
Coarse stamps (three launches) separate producer writes, ticket and
winner tail; fine (three more) force waits and WG barriers **each turn**
around reads, adds, D store and empty control. Record per-WG sample
p50/p90 (floor order statistic) across repeats, sums over turns for
fine stages. Stamps perturb scheduling: report inflation, never sum
their medians as a latency model. Scalar traffic, exact-integer register
surrogates, no MFMA, no WGM, no producer arrival distribution from K,
and agent-scope atomics are not the shipped instruction stream. Compare
only same-device increments; exposed GEMMs check plausibility, not fit.

## R27. Refusal and clock-only repeat [before repeat]

**Entire first attempt rejected.** Freeze `6c87faa0066`, pool
`orchestration/ledger/busyrate9-inline-refusal.jsonl:1-26`, all eight
workers stopped on `invalid stage interval` (stderr digest of that
string with LF). None of the 193 completed prefixes enter the result.
In `6c87faa0066:tools/busyrate9/inline.cpp:measure` this combines
nonzero read, add, store and empty sums with containment in the tail.
Each aborting geometry had just 1–4 turns; all reported stage durations
in the prefixes were multiples of four 10 ns ticks. **Hypothesis**, not
a decoded cause: a short add or empty interval can disappear under wall
quantization. The aggregate guard alone cannot distinguish causes.

**Clock-only retry.** `tools/busyrate9/inline.py:retry` binds this
refusal and the entire original forecast by hash, including the ordered
argv for each GPU. R26's graph prediction and estimand stand unchanged.
`tools/busyrate9/inline.cpp:stamp,inline_tail,measure` now takes paired
cycle and wall stamps; require strictly positive *cycle* intervals on
every fine turn, containment, nondecreasing shadow wall within turns,
and a positive total wall duration. Count all-zero wall sums per field
per winner and report elapsed cycle/wall sums. Use cycles for stages,
µs only for events. No original wall data are salvaged. On the pool,
`tools/busyrate9/build.sh:inline` produced disassembly SHA-256
`23fd2c46ac1c1e66a5e682e6b1df1a4796950e76e4897e983bffba94e2115d80`.
Comparing instruction words after the address column, excluding only
`s_code_end` padding, all four uninstrumented `inline_tail<...,0>`
kernels are byte-identical to the first attempt (674/464/477/497
disassembly lines). No price changes, data-dependent exclusions or
different geometry assignments.

## R28. Dual-clock refusal and explicit diagnostic contract [before run]

**Second attempt rejected in full.** `7ec64290514`,
`orchestration/ledger/busyrate9-inlinecycle-refusal.jsonl:1-38`.
Six workers hit the combined `invalid stamps` check, two completed;
use none of the 1,851 completed CASE records for costs. Their shadow
counts include 501 winners with an all-zero wall add sum but positive
cycle intervals (zero on other fields). This demonstrates lost wall
resolution, not that every earlier failure was a tie. The new failures
are different: endpoints include 987–13,546 µs stamped launches. This
guard does not identify the bad field, preemption or a cause.

**Prospective contract.** R26 unchanged. `tools/busyrate9/inline.py:retry`
binds both rejected attempts, all 883 bodies, the same four variants
and all prices. The host checks the *entire* stamped dispatch before
acceptance. If any interval fails the strict cycle or wall checks,
reject that whole diagnostic launch and record its event duration, bad
WG count and first invalid record. Allow up to two fresh acquisitions
of **that diagnostic slot only**. Do not retry on duration, sign, error,
or any bitwise, poll, identity or election failure. Require all three
coarse and all three fine launches to pass per variant. No resampling
the 42 uninstrumented slots. Report rejections, plus a sensitivity
summary for the subset without clock retries. `tools/busyrate9/inline.cpp:valid_time,measure`
adds an individual fine-interval containment check; the whole device
disassembly, stamped and unstamped, still has R27's `23fd2c46…` hash.

**Plausibility, not training.** Compare only actual g=2,4,8 via
`gsu_strict.edit`. Orient both the measured and predicted time ratio
as split/unsplit (reciprocate both when S is split). Scale their
difference by the measured unsplit time. This is an *implied missing
split bill*, conditional on a perfect unsplit anchor, not measured
reduction cost. In C compare that F1/F2 residual with the standalone
F−W residual. Report A/B separately: they have no prospective F1 or F2.
Do not learn any coefficient from these comparisons.

## R29. GA3 does not cost one handoff plus bandwidth [synthetic measurement]

**Calibration only.** No change to the failed C primary or to the GA2
scope of D. The frozen F1 service term gets ordering within each fixed g
much better than it gets cost. Both handoff and winner service in this
probe exceed the proxy. The numbers are **not** portable GEMM prices.

**Receipt.** Initial forecast `6c87faa0066`; instrument/contract
`df57bc8fcea`, `graph/busyrate9/inlineaudit.json`. Pool ledger
`orchestration/ledger/busyrate9-inlineaudit.jsonl:1-58`: 32 captures,
eight exclusively locked MI300X, 750 W, SKU M3000100, ROCm 7.2.0,
HIP runtime/driver 70226015. Boundary SCLK 131–132 then 131–163 MHz,
MCLK 900 MHz, **not** active clocks. 8/8 idle at both boundaries;
49/224 zero-use device samples across the 23.119 s pool envelope.
Raw UTC start 22:17:53.931600 on December 17, after the last freeze
even before correcting pool skew. A preliminary availability query
refused unknown ownership before any admission. No cross-machine times.

All 3,532 variants passed their pre/post gates. 21,192 accepted diagnostic
launches; 17 rejected (10 coarse, 7 fine) on 17 variants, each replaced
once; **zero** uninstrumented slot retries. Across the rejected launches
1,333 WG records failed. All 17 first invalid records had a set high
bit on a cycle difference: 1 write, 4 ticket, 12 tail. This is consistent
with a backwards counter; the reason is unknown. See `CLOCK` in the
ledger, `tools/busyrate9/inline_replay.py:rejection,diagnostics` and
`graph/busyrate9/inline-events.jsonl:1-3532` (`retries` contains the
first invalid record and failed count per rejected launch).

**Events.** `graph/edits/codex-busyrate9-inline-measured.json:measured_delta`,
`tools/busyrate9/inline_replay.py:mirrored,contrasts,summary,increments`.
Medians over 883 bodies per row, µs; P/M = predicted/measured. Floor
is the observed mirror-gap diagnostic, not a confidence interval.
Last column drops each affected variant for sensitivity, not for scoring.

| Path | W | E−W P/M | F−E P/M | F−W P/M | F−W rho | Floor | F−W without retries |
|---|---:|---:|---:|---:|---:|---:|---:|
| fixed2 | 6.14 | 1.02 / 9.37 | .78 / 17.12 | 1.47 / 25.65 | .982 | .19 | 25.64 |
| elect2 control | 5.99 | 1.02 / 5.52 | 1.24 / 16.60 | 2.29 / 22.33 | .985 | .21 | 22.25 |
| elect4 | 7.51 | 1.02 / 14.90 | 2.10 / 21.64 | 3.13 / 36.31 | .965 | .28 | 35.42 |
| elect8 | 10.66 | 1.02 / 35.02 | 3.87 / 28.61 | 4.89 / 64.83 | .943 | .36 | 64.34 |

Measured F−W exceeds its forecast by more than the floor in 883, 877,
882 and 883 cases respectively. At fixed g=2 the counterfactual election
**increases** the proxy by .776 µs but **reduces** measured F−W by
3.358 µs (850 decreases vs 6 increases beyond summed floors). The paired
E−W difference is −3.473 µs despite the extra partial write. Going from
elect4 to elect8, F−W grows 26.81 µs, of which the paired E−W difference
is 19.76 µs (separate medians). A g-independent sync estimate misses
most of this growth. This is not a proposal to change the incumbent.

**Stages.** Same graph record `:median_wg_p50_p90,shadow_ties,inflation`.
Medians of per-case WG p50s, in **cycles**. Ticket columns separate
other WGs from the winner. Read/add/store/empty are **serialized** sums
over turns. Inflation compares instrumented single-call events with
the uninstrumented F per-call time (different amortization).

| Path | Write | Other ticket | Winning ticket | Tail | Read | Add | Store | Empty | Coarse/fine inflation |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fixed2 | 9052 | 12652 | 31156 | 27180 | 15628 | 1920 | 13216 | 2208 | 1.07× / 1.41× |
| elect2 | 7060 | 14912 | 11264 | 24864 | 17492 | 1828 | 13324 | 2212 | 1.07× / 1.55× |
| elect4 | 15332 | 20776 | 11908 | 26668 | 20060 | 2020 | 13284 | 2224 | 1.04× / 1.43× |
| elect8 | 37240 | 23052 | 13632 | 30240 | 25400 | 2508 | 13132 | 2312 | 1.02× / 1.23× |

Per path 459,480 winners per trace. Median p50 polls for fixed2: 5;
nonwinner/winner XCD differs in 60.49%, 60.49%, 53.79%, 49.08% of
comparisons. Median within-case winner cycle/wall ratios correspond to
2.086–2.092 GHz. Shadow wall add sums vanish in 292/679/130/0 winners.
Add p50 does not beat empty in **any** fixed2, elect2 or elect4 case;
in elect8 median per-case excess is only 232 cycles. Do not infer a
negative cost or add these intervals. The observed winner path includes
reading and storing; this instrument does not separately resolve a
small-g add latency.

**Limit.** E−W is handoff **plus coherency and lost overlap**, not a
standalone atomic latency. Example: `tools/busyrate9/inline.cpp:inline_tail`
fixed2 emits `buffer_wbl2 sc1`, `global_atomic_sub`, `buffer_inv sc1`
at `0x72e4/0x72f0/0x72fc` in R28's ISA. The probe has one ticket per
tile. `projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:1172-1189,_generateAtomicDec,GSUSynccodegenOptPreamble`
includes wave-indexed synchronization and an architecture-dependent
decrement implementation. Never assign this synthetic fence bill to
the shipped instruction sequence without further validation.

**Reproduce.** Compile via `ptpool.sh nogpu bash build.sh inline`
in a directory containing `tools/busyrate9/{build.sh,inline.cpp}`. The
recorded launch used `PT_TRANCHE=busyrate9-inlineaudit PYTHONPATH=tools
python3 -B -m busyrate9.acquire inlineaudit run BUILD_DIR` in the staged
freeze, which obtains all locks through `ptq timed`. CPU-only verification
from `polymorphic-tensile/`:

```sh
PYTHONPATH=tools python3 -B -m busyrate9.inline_replay
PYTHONPATH=tools python3 -B -m pytest -q tools/busyrate9
```

## R30a. Check against the original exposed edits [post hoc]

**Not the new P20 curves.** R28's mapping applied to one original
strict edit per A/B/C body, not new labels. Reproduce with
`PYTHONPATH=tools python3 -B -m busyrate9.inline_context`; add
`--sources` to verify `graph/busyrate9/inline-gemm.jsonl:1-883` against
`00776d4e9d5:graph/perfwave9/dp-{A,B}-pairs.jsonl` and
`6c87faa0066:graph/busyrate9/c-pairs.jsonl`. See
`tools/busyrate9/inline_context.py:extract,orient,compare` and
`graph/edits/codex-busyrate9-inline-context.json:measured_delta`.
On removals this diagnostic reciprocates the recorded median ratios,
not the percentages. No pooling with P20, no fitting or repricing.

**Common support.** 668 actual-count matches (581 fixed2, 60 elect4,
27 elect8); no interpolation for the other 73/64/39/39 g=3/5/6/7
cases. The synthetic **increment exceeds the entire measured split
GEMM** in 190/365 A, 73/120 B and 74/183 C cases. After excluding
any host-at-least-event flags for sensitivity: 186/361, 70/116 and
73/182. Of the original 337 exceedances, 335 are fixed2. Accordingly
even high rank correlation does not justify using these costs as prices.

Only C has prospective F1 and F2. Under R28's perfect-unsplit-anchor
diagnostic, the C F1 missing bill is positive in 176/183 cases and has
median 8.37 µs, vs 36.40 µs median synthetic F−W minus F1 service.
Residual rho .594; both positive and within a factor two in just 30/183
cases. F2: 171/183 positive, median 7.76 µs, rho .546, 27/183 within
a factor two. F1 by path, implied vs standalone residual (µs): fixed2
8.36 vs 51.50, elect4 4.04 vs 9.63, elect8 27.18 vs 11.92. Different
bodies enter these cells. The implied bill includes errors in the main,
not just inline reduction. **Do not fit a scale from this comparison.**

## R30b. R29 → P20 mapping [post hoc, not blind]

**S6.** These are already exposed A/B/C bodies. I used P20's registration,
price and protocol inputs to define this mapping before opening its
paired outcome files. Raw timings and an aggregate review were already
available; see R30c for chronology. This is **not** a holdout. No
promotion or coefficient from labels. No phase-10 panel inspection,
forecast or timing.

* **Join:** `380f41c9e88:graph/perfwave9/inline-{plan,freeze,prices}.json`
  and `tools/perfwave9/inline.py:design,packets,eligible` at that pin.
  Check case, UID, serialized packet hash and width, M/N, tile, output,
  natural count and protected mode. Report refusals; only direct
  `from_one` contrasts at g=2,4,8 within the frozen permitted set.
  Do not use the natural view as extra observations. For `S1` swap
  the arms **within each raw block**, before median ratios. A forced
  alias of S is not a replicate. Never extrapolate missing g.
* **Reference:** reproduce P20's exact F0 endpoint cycles and use the
  already frozen C `1d39f7aea2a:tools/busyrate9/forecast_c.py:endpoint`
  and `reduction.py:price` unchanged for diagnostic F1/F2 accounting on
  those same exposed packets. No new mechanism or price adjustment.
  Use `T1(g)` = paired unpartitioned median time, `r(g)` = median of the
  block-mean g/1 ratios. Define `R_q(g) = T1(g) * (r(g) − q(g)/q(1))`
  in µs for each q=F2,F1,F0. This is the extra split time **implied** by
  the ratio error, conditional on that particular unsplit anchor.
* **Instrument input:** R29 `6440ea1e7bd:graph/busyrate9/inline-events.jsonl`,
  per exact case at fixed2/elect4/elect8, **not** the elect2 control.
  `H(g) = (E−W)(g) − sync(g)` and `J(g) = (F−W)(g) − F1_service(g)`
  using R26's frozen prices. No scaling, intercept, kernel change or
  addition to the GEMM prediction. The fixed2 caveat from R26 applies.
* **Main diagnostic:** within each UID with both g=4 and 8 on one GPU,
  compare `H(8)−H(4)` to `R_F2(8)−R_F2(4)`. Missing election/coherency
  growth predicts a positive median for both and positive Spearman
  association. This contrast stays within the elected path; the handoff
  proxy cancels. It tests co-movement, not attribution. Report n,
  medians, same signs, both positive within a factor two, and rho.
  Report direction also beyond **summed** mirror floors: synthetic
  `floor(h)+floor(l)`; GEMM `Σ T1(g)*floor_pp(g)/100` over both pairs.
  Keep all pairs in the main comparison.
* **Context:** repeat for J and F0/F1, the 2→4 and 2→8 path transitions,
  and individual g. Show the raw observed split excess `T1*(r−1)` as
  context, not a reduction timer. Keep C's failed primary first. No
  coefficients fitted, no carry-over as validated, no feature enablement.

## R30c. Exposure and accounting checks [post hoc]

**Chronology, December 17 PST.** P20 freeze `380f41c9e88` at 14:23:39.
Raw results were already available, and review-10 R26 sent aggregate
common-support medians at 14:26:57–58. That steering appeared in the
output of the command recording the R30b mapping (`0817fd8a25b`,
14:27:13), before paired publication `d1497e1ee7d` at 14:27:44. The
mapping commit predates my opening the timed pair files, **not** raw
availability or the aggregate message. The mapping, accounting and
comparison are post hoc regardless of message read time. R26/R27 ACK.

**Packet-bound reference arithmetic.** `tools/busyrate9/p20_bills.py:panel,component,build`
reads only the registration, job commands, serialized packets and
already exposed R29 measurements, not P20 timed observations. It checks
every admitted command against a rebuilt command, hashes the corresponding
packet set, and verifies C's source, table, graph, constant, binding and
adapter digests. `graph/busyrate9/p20-inputs.json`,
`graph/busyrate9/p20-bills.jsonl:1-883`: all 3,454 admitted endpoints
reproduce the stock/ext/F0 cycles. The 208 aliases reproduce S. On C's
512 original strict endpoints (256 GA3 bodies), F1 and F2 match C
bit for bit. No variance in the R26 service calculation beyond 1e−10 µs.
Unchanged reference terms only: the R29 measurements are **not added**
to those prices. Direct support for g=2/4/8: 883/737/528. There are
528 common curves, not 883 complete curves.

Source replay with R22's peer objects, the peer's exact packed transcript
and the pinned rate build (CPU only):

```sh
scratch=$(mktemp -d)
git -C .. archive 380f41c9e88:polymorphic-tensile/tools \
  perfwave9/{inline,forecast,inventory,protocol,panel,trace,worker,schedule,cohort_c,panel_c,queue_registry}.py \
  | tar -xC "$scratch"
HIP_VISIBLE_DEVICES=-1 PYTHONPATH="$scratch:tools:$RATE/py" python3 -B -m busyrate9.p20_bills
```

## R30d. Do election costs grow where the missing bill grows? [post hoc]

**Yes on direction, no transferable price.** C's primary still failed.
In the 528 exposed bodies admitting g=4 and g=8, median synthetic
handoff growth H is **+10.19 µs** and median implied F2 shortfall growth
is **+6.17 µs**. Spearman **.663**. Both increase on 504/528 cases,
but only 277/528 are both positive and within a factor of two. This
is evidence for a g-dependent mechanism after F2, not a label-derived
edge weight, held-out test or enable rule. R30a independently warns
against transplanting the raw service time.

**Replay.** `917600935d9:graph/busyrate9/p20-bills.jsonl` joined to
`d1497e1ee7d:graph/perfwave9/inline-I.json` and `inline-I-pairs.jsonl`.
`tools/busyrate9/p20_replay.py:audit,decode,measure` checked the
`380f41c9e88` ptq freeze, before/after metadata and telemetry, all 47
raw batches, four gate patterns per admitted arm, and reproduced all
3,411 physical pairs. Eight MI300X, M3000100/750 W, ROCm driver/runtime
70226015, all idle at both ends; 939 use samples, 18 missed pool
samples (not filled in). The first batch at 22:23:04.669 UTC pool
time maps to 14:23:57.984 PST with the I1 bracket (+53.315 s,
half-width .103 s, not a drift bound), or 14:23:56.169 using S1's
+51.5 s. Both precede R30b. Only the peer's **F0** test protocol, not
this post-hoc mapping, predates the P20 run.

`graph/busyrate9/p20-{inputs,receipt}.json`, `p20-observed.jsonl:1-883`
contain hashes and the compact direct view. 2,148 matched g=2,4,8
observations, including 208 `S1` reversals on those g. Respect 11 min-K
and 198 model-limit refusals, plus 292 arms on 188 bodies excluded by
the workspace check. Only the 528 complete curves contribute to 4→8.
Registering a new shape at each g would have given a different answer:
R29's all-883 median handoff difference +19.76 µs includes shapes not
admitted by P20 at g=8.

**R30b contrast.** `graph/edits/codex-busyrate9-inline-p20.json:measured_delta.*.4to8`,
`tools/busyrate9/p20_replay.py:levels,difference,contrast,diagnostics`.
Subtract within UID, then take medians. “Resolved” means both absolute
differences exceed their respective summed floors. No culling for rho.

| Natural g | n | ΔH µs | ΔR_F2 µs | rho | Both positive | Both positive and within 2× | Both positive / resolved |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 528 | 10.19 | 6.17 | .663 | 504 | 277 | 450/465 |
| 1 | 116 | 32.44 | 17.03 | .521 | 116 | 55 | 116/116 |
| >1 | 412 | 7.53 | 5.12 | .588 | 388 | 222 | 334/349 |

**Controls.** Same record `:measured_delta.all` (µs; R is implied
missing split cost, positive means underpriced). A single g uses all
available anchors. A transition uses only the intersection. “Raw”
includes the change to K work and any main-loop effects.

| g | n | H | J | Raw | R_F0 | R_F1 | R_F2 | rho(H,R_F2) | rho(J,R_F2) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 883 | 8.35 | 24.06 | 1.34 | 1.12 | 6.66 | 5.41 | .600 | .756 |
| 4 | 737 | 11.30 | 26.03 | .58 | −.48 | 12.69 | 11.02 | .624 | .820 |
| 8 | 528 | 15.33 | 34.25 | −.43 | −12.04 | 16.45 | 15.88 | .630 | .792 |
| 2→4 | 737 | 4.23 | 3.26 | 6.46 | −2.71 | 6.77 | 5.97 | .593 | .107 |
| 2→8 | 528 | 11.74 | 17.69 | 6.09 | −14.47 | 12.14 | 11.47 | .665 | .626 |
| 4→8 | 528 | 10.19 | 14.89 | 7.42 | −14.64 | 6.76 | 6.17 | .663 | .656 |

On 4→8 the original F0 residual growth has **opposite** sign at the
median and rho **−.828** with H. F1 rho .615. H correlates about as
well with the raw change (.662) as the F2 residual (.663); a common
dependence on geometry or memory traffic could explain this association.
J reaches a factor-two match on 220/528 vs H's 277/528. This cannot
identify polling, cache visibility or dispatch skew separately. For a
future graph edit, make `g → producer visibility/election → winner`
depend on count and method, **not** an additive charge on F0. Require
independent calibration with the shipped wave/fence pattern and a new
held-out test, preserving the F0 ⊂ F1 ⊂ F2 ⊂ F2+GA3(g) comparisons.
No coefficient chosen here, no phase-10 prices, no promotion.

**CPU reproduction.** First command uses only committed cuts and local
history. Second rechecks peer data including raw output and clocks with
the R30c decoder and I1 capture directory.

```sh
PYTHONPATH=tools python3 -B -m busyrate9.p20_replay
PYTHONPATH="$scratch:tools" python3 -B -m busyrate9.p20_replay --directory "$I1"
```

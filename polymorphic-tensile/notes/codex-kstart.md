# What is the time cost of removing K-start spread on MI300X?

## K0. Identification strategy, December 17, 2026 (before any dispatch)

**Prior evidence, not calibration.** `notes/codex-demand.md` A7–10 and
`notes/claude-steer-5.md` T17.0 on the steering branch motivate a test, not
a directional price. The active group had more absolute variation than
the inactive group, with different kernels, 39.13× median work and
different floors. K was **not** fixed: 32–19,536, 55 values, 8 of 109 at
2,048 (review-6 R25 item 23). No A result supplies a parameter, sign,
threshold or regime boundary. No transfer from RDNA. Parallel gfx1201
work belongs to item B (`orchestration/specs/graph-predict-5.md`, targets).

**Design for T0 and review-6 items 24–25.** Use a small *packet*
microprobe. Reserve whole unexposed BF16 TN Equality bodies on gfx942.
For **each body at its own shipped size**, cross the driver (M and N)
with spread present or absent. Use the original amount and shift for
spread; force a one-start mask for its matched control. Compare both to
the USO1 clamp. This is a controlled intervention on one word, not
selection or a performance search. Every stratum sees exactly the same
kernels and 2MNK. Only the probe can set the signed time cost. The
prospective evaluation uses the *unmodified* OFF driver on different
incumbents, not either axis chosen from the probe. No edited packet
enters a shipping library.

**Code basis.** `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:`
`calculateAutoStaggerU,calculateInternalArgs` clamp USO and pack the
stagger fields. `projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:8499`
reduces the count to fit the K loop, forms a nonnegative count-minus-one
mask, selects a driver, masks and shifts. Thus both counts 0 and 1 start
at iteration zero; this does not assume zero timing difference. Use the
serialized mapping, matching device packet, actual function and all-output
checks. This backend/packet change generates no new Tensile assembly:
check compiled identity on CPU, then compare different *arguments* on the
same body. Database unavailable; pattern check skipped.

**Exposure.** Before registration I ran `417a564d975:polymorphic-tensile/tools/codex_review_kstart6.py`
with the two B releases and the A release, `--keys`. Output SHA-256
`392cad662225f57b7dc60e3b0d27559314ebd4fe9b3420964f8f7e7969112e7d`;
136 registered gfx942 bodies, 315 historical plus expanded gfx942 UIDs,
no unresolved gfx942 macro or index. Use this **and** steering ledger 5,
not local index equality across releases. Exclude probe aliases, problems
and macros again from the evaluation. Keep failures in each denominator.

**Not an acquisition request.** K1 will fix exact members, floors, model,
guards and images. T0 requires separate full-SHA, dated permissions for
the probe, constants, prospective panel and forecast freeze. Publish raw
receipts before reducing. No permission inferred from silence.

## K1. Matched probe registration — design approval requested; no timing

**Request `APPROVED probe` for this design.** A separate `APPROVED
acquisition` pin will cover the driver and timing. T0–2 acknowledged;
T17.0 corrected at `14406007961`. Paths relative to `polymorphic-tensile/`:
`T/` = `tools/kstart/`, `G/` = `graph/origami/kstart/`. Recompute on CPU
with `PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m kstart.register`.
I used `bash tools/graph_origami/build.sh "$BUILD" 3e83152e5f51632c3de11768a8575bc6726aa9df`
and Python 3.12. No GPU dispatch, counter pass or evaluation prices.

### Which eight, and what is matched? [verified design]

`G/probe.json` SHA-256 `dcfcd5dbd2ff9f7ee8ae2eb302296385101b33bd17c6d2fa7405b9efebd79c31`
pins all case IDs, UIDs, release indices, mappings, packet bytes, source
hashes and forecasts. `T/registry.py:release,eligible,pool,select` uses
the B1 **release**, not B1 results. See `5ecb01fd1f7:graph/splitx/plan.json:panels.gfx942`
for build identity. This is a scoped Equality matcher, not the whole
installed library. Rebuilt the crosswalk from unmodified BF16 TN logic,
inverse UID and mapping tables, matcher and decoded code-object text.
Require static GSU1, positive explicit WGM/XCC, resolved group, supported
136-byte ABI and BF16-exact control. Bounds and attrition in
`T/registry.py:eligible`, `tools/demand/release.py:gate`, `G/probe.json:exposure`.
Of 230 entries, 37 eligible. Exclude every collision with steering ledger 5
(hard **or** soft, including macros and problems) and R26 expanded keys
in K0. `python3 -B -m kstart.registry audit` recomputes those keys using
the B gfx942 images in `~/pt-data/codex-kstart/inputs`, the local B and
the A releases. No unscoped index comparison. `8639bc7ab58:tools/steer5/exposure_ledger.py`
`admit` accepts `G/probe-candidates.json` 8/8 with no hits (R28 #27, T2).

Take rows in SHA-256 prefix order (`kstart|UID|problem`), restricting to
macros with exactly one eligible body and >1 tile on both axes; first
eight distinct bodies and macros. This reserves complete macro families
without consuming many possible evaluation kernels. No cost or launch
result in selection. All eight remain in the denominator. Each row has
**all four roles at both axes**, on the same body, launch grid, shape,
strides and buffers. The work ratio across strata is 1 by construction.

| Index | M × N × K | Distinct M / N starts | M / N spread Q |
|---:|---|---:|---:|
| 66 | 896 × 896 × 896 | 2 / 2 | .50000 / .49861 |
| 100 | 1024 × 2885 × 4096 | 8 / 16 | .87500 / .93652 |
| 29 | 2688 × 2688 × 2688 | 4 / 4 | .74830 / .74490 |
| 58 | 2304 × 2304 × 2304 | 4 / 4 | .75000 / .75000 |
| 31 | 3840 × 3840 × 3840 | 4 / 4 | .75000 / .74667 |
| 14 | 462 × 1472 × 768 | 4 / 4 | .74667 / .75000 |
| 120 | 1280 × 8192 × 8192 | 4 / 4 | .73469 / .74959 |
| 64 | 640 × 640 × 640 | 4 / 4 | .75000 / .74000 |

**Roles.** `T/frame.patch` applied to `tools/graph_origami/fresh_probe.cpp`
by `T/build.sh`: one OFF top-1, same algo in USO1. S uses OFF with just
the mapping set to the axis. A is actual USO1. C is S with count 1,
preserving shift and driver. R replays the A packet in the control slot.
Only bits 16–31 of the 32-bit control at byte 4 may differ. Require the
exact word, including GSU flags, physical WGM/XCC/group at byte 8 and all
remaining normalized packet bytes (`T/frame.py:packets_for,parse_frame`).
All pointers checked before normalization. The same function, grid and
full outputs must survive poisoned replay. Check all-ones exact output
(alpha 2⁻¹⁰, beta zero), duplicate rows, duplicate columns, general inputs,
nonzero and finite; require both duplicate-axis tests bitwise clean for
USO1 and C, C matching A for every pattern, and S matching OFF on its
original axis. No equivalence claim before validation. No generalized
numerical-accuracy or physical-channel claim from these patterns.

### What the graph prices [hypothesis]

`T/model.py:price,endpoint,spread` closes USO on the incumbent via
`tools/graph_origami/backend.py:close`. Probe-only mapping and count
interventions use the same closed endpoints, checked against the packets
via `tools/demand/forecast.py:capture_launch`. `G/probe.json:rows[].prices`
contains the decoded control and start histogram of each endpoint. For
`F=floor(K/DU)`, halve count until `count << shift <= F`; zero if PGR≥3
and F<PGR. For every driver `i=0,...,ceil(axis/MT_axis)−1`, compute
`j=(i & max(count−1,0)) << shift` (`tools/graph_core.py:effective_su`,
K0 code basis). T2: at least two distinct j in every S, only j=0 in C
and A. Compare the six exact packet images per UID with the observed ones.

The proxy `Q=(F DU/K) (1−Σ p_j²)` is the fraction of full-loop work
times the chance two uniform driver coordinates start differently. It
describes the complete grid, **not** simultaneous requests, physical
address decoding, or measured residency. Different starts may reduce
contention or sacrifice sharing. The direction is unknown. A single
coefficient per driver is an intentionally narrow transfer hypothesis.
`tools/graph_origami/kstart.hpp:estimate_with_kstart` is a default-off
native wrapper of `shared/origami/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`
(`T/native.cpp`, `T/model.py:native`). It computes the same Q by quotient
and remainder. Price each endpoint as `ext_cycles exp(−rate_axis Q)`;
positive rate predicts a slowdown on clamping, negative a speedup. Subtract
before from after, normalize by before. No second demand or RDNA charge.
**Frozen probe predictions** (`graph/edits/codex-kstart-probe.json`):
stock, ext, uncalibrated ext+kstart and zero each give 0% for all 16
active and 16 matched null pairs. Test for signed residuals, not a win
over zero on calibration. No origami selector call.

### Estimator and stopping rule [locked before acquisition]

Bare MI300X. One attempt per registered UID. Keep every refusal, including
idle checks and prelaunch busy; no repeat. Missing/malformed slots are
not estimates. Do not replace or retime. `T/frame.py:schedule` and
`T/frame.patch:timeBlocks`: 12 blocks, M and N order alternates, rotate
S,A,C,R one place per block and append the mirror. Four warm launches
per slot, then `ceil(2^36/(2MNK))` clipped to 4–128 hot calls, HIP event
time per call. Log enqueue separately. Baseline ext is cold; neither
cache residency nor locked clocks assumed. Publish attempts before reducing.

`T/contrast.py:contrast,direction,identify` (natural logs). Average the
two mirrors per role within each block. `u=log(A/S)`, `v=log(R/C)`,
`d=u−v`, `r=d−log(ext_A/ext_S)`. Centers are medians across 12 blocks.
Floor for u and v separately is max(log(1.01), sample SD of block logs,
largest involved role's median absolute log mirror ratio). For d and r
use own SD, all four roles, same minimum and |median v|. Resolved means
strictly beyond one floor **and** at least 10 of 12 blocks agreeing with
the sign. Report both axes and all controls without filtering.

Independently for M and N take `median_UID(median_block(r)/Q_S)` over
**all eight**. Percentile 95% interval resampling complete UIDs, 20,000
NumPy default RNG draws, seed 94217, same draws for both axes, linear
quantiles. Admit that signed median only with CI excluding zero, at least
6/8 UIDs resolved in that direction on u, d and r together, none resolved
opposite on any, and **no** resolved v. These are conservative engineering
guards, not multiple-testing guarantees. Otherwise null for that axis;
any missing UID makes both null. Null means no identified increment:
ext+kstart = ext exactly, not evidence that the physical cost is zero.
No post-result threshold, sign, regime or sample changes. A separate
kernel-disjoint incumbent test follows constants approval even on a null.

## K2. Probe acquisition approval requested (still before timing)

T3 approved the **design** at `0330df99ac398b5870c4d3315de698b911578586`
on December 17, 2026 at 08:13:11 UTC. Request `APPROVED acquisition`
on this new commit for the eight K1 cases only. The design, estimator,
plan and device source are unchanged. Declare **no transfer** to another
dtype, GSU, device or library build. `G/probe-candidates.json` and
`G/probe.json:kernels[uid].aliases` are the exposure list for steering.
The evaluation will screen all eight including aliases, macros and shapes
irrespective of outcomes (`T/registry.py:select`).

**Driver.** From `polymorphic-tensile/` with K1's `PYTHONPATH` and the
worker files under the same relative paths on the remote, use
`python3 -B -m kstart.acquire probe ACQUISITION_SHA run bare HOST 1`,
then the same without `1` for **unattempted only**, and `publish` instead
of `run ...` for the complete registration. The single-case first window
checks integration, never effect size. No stopping on signal. `check RAW_SHA`
verifies the published sequence. No environment names are in the receipts.

* `T/acquire.py:setup,run,exchange,checked` checks publication ancestry,
  frozen source and plan bytes, exact approval pairs with issuance UTC for
  **both** pins, and an ordered two-sided clock exchange at each boundary
  of **each** attempt. Device time must also be past approval. Keep output
  raw, publish before reduction. Noncontiguous, malformed, changed,
  repeated or partial evidence is not a timing sample.
* `T/worker.py:run,runtime,attempt,locks,idle` checks driver and release
  hashes, loader and canonical request under `orchestration/gpu-lock.sh`
  and service/device locks. Check SMI and KFD processes before and after
  with idle gaps; record clocks, not a claim of pinned frequency. Keep
  start, stdout/stderr, end and closing records with exclusive creation.
  A busy refusal or failed gate is a missing case, never a repeat. Stop
  on interruption or anomalous output and preserve the evidence. Both
  constants null on incomplete support. Report each u, v, d, r, block
  agreement and validation, including failures, per T3.
* CPU preflight on the bare MI300X passed (`T/worker.py:runtime`). `ruff
  check tools/kstart` clean. `python3 -B -m unittest kstart.test_probe`
  passes nine tests including malformed packet and UID/index, failed axis,
  wrong clock/receipt, incomplete blocks, matched control, opposite signs,
  null and simulated nonzero rates through the native backend. No GPU work.

## K3. Probe acquisition [measured, raw first]

T4 approved `6607b168161caf96bf9c3833f327dadba30424c6` for this probe
only, December 17 at 08:19:39 UTC. K2 commands, bare MI300X under lock,
HIP runtime/driver 70226015, reported 2,100,000 kHz (not fixed clocks).
`4e96cf4b690ad24b923781756acc0e628b8d8705:G/probe-raw.json` SHA-256
`0c54696ecb109c8d3e5c675cf23f83dfe0d526b5dc22a5dc8462e183d4be39a5`:
first remote start 08:19:43.463955, workstation opening bracket
08:20:35.968714–36.035382 and final close 08:21:44.546350 UTC. Index 66
first, then the other seven. Eight of eight complete, no retries, no
refusals; T5 also checked. Published before reduction. Enqueue duration
was at least event duration for 9/1,536 slots, all on index 64. Keep it.

## K4. No transferable signed rate [measured; constants approval requested]

Run `python3 -B -m kstart.identify ACQUISITION RAW` with K3's two full
commits. `T/identify.py:reduce,summarize` verifies acquisition and calls
the K1 estimator unchanged. `G/constants.json` SHA-256
`5c84a3a17101117e93dd85393dc1dc27863334fe854273b4a3e800da076a21ef`:
`rows[].axes` gives full UIDs, block logs, times, floors, counts and
controls. Each cell below is **100 × natural log**, center/floor and
(positive:negative blocks), **not** percent. d=r blockwise (ext delta 0).
Last column: S duplicate-row/column unequal counts. All A and C counts
are 0/0, C matches A on every pattern and S replays OFF on the original
axis for every UID. These are bitwise observations on the tested inputs,
not universal guarantees. No sign was resolved on u, v, d or r under K1.

| Index · UID prefix · axis | u | v | d = r | S row/col |
|---|---:|---:|---:|---:|
| 66 0uR2vphyFJ M | -1.02/1.94 (2:10) | +0.88/2.58 (8:4) | -1.91/2.91 (3:9) | 0/0 |
| 66 0uR2vphyFJ N | +0.07/2.15 (6:6) | -0.40/2.62 (5:7) | +0.70/3.04 (7:5) | 0/0 |
| 100 0uR2vphxAW M | +0.32/2.19 (7:5) | -0.42/2.71 (3:9) | +0.86/2.78 (7:5) | 2304/0 |
| 100 0uR2vphxAW N | -0.31/2.91 (5:7) | +0.15/2.48 (6:6) | -0.91/3.42 (4:8) | 0/2213 |
| 29 0uR2vphyWH M | -0.98/4.34 (4:8) | +1.20/7.47 (8:4) | -0.86/8.82 (5:7) | 1920/0 |
| 29 0uR2vphyWH N | -0.80/2.69 (4:8) | +0.62/3.28 (7:5) | -2.74/4.65 (5:7) | 0/2688 |
| 58 0uR2vphxub M | +0.74/1.99 (9:3) | -0.21/2.31 (6:6) | +1.04/2.31 (8:4) | 1152/0 |
| 58 0uR2vphxub N | -0.91/1.30 (1:11) | +0.16/1.29 (8:4) | -1.22/1.30 (2:10) | 0/3456 |
| 31 0uR2vphz9V M | +0.69/1.62 (9:3) | +0.06/1.53 (6:6) | +0.92/2.20 (8:4) | 0/0 |
| 31 0uR2vphz9V N | -0.75/1.93 (4:8) | +0.54/1.29 (10:2) | -1.93/1.93 (2:10) | 0/2816 |
| 14 0uR2vpi00s M | -0.63/1.95 (4:8) | +0.47/1.46 (8:4) | -1.26/2.81 (3:9) | 0/0 |
| 14 0uR2vpi00s N | -0.97/3.25 (4:8) | -0.23/4.01 (4:8) | -0.64/4.01 (5:7) | 0/0 |
| 120 0uR2vphx5D M | +0.62/4.17 (8:4) | +1.21/3.00 (9:3) | -0.44/5.84 (5:7) | 2176/0 |
| 120 0uR2vphx5D N | -0.09/2.40 (5:7) | -0.11/3.04 (4:8) | -0.12/3.04 (6:6) | 0/6272 |
| 64 0uR2vphxty M | -13.46/31.59 (3:9) | +11.33/38.37 (9:3) | -33.73/61.75 (3:9) | 0/0 |
| 64 0uR2vphxty N | -13.71/35.48 (4:8) | -0.14/34.28 (5:7) | -30.91/62.22 (4:8) | 0/0 |

`G/constants.json:axes` and `graph/edits/codex-kstart-identification.json`:
M median r/Q −.008733 (95% interval [−.038267,+.012232]); N −.012978
[−.036722,−.001572]. The N interval excludes zero but **0/8** clear
the joint floor/sign guard (need 6); zero resolved shams. Both rates
therefore **null**: ext+kstart ≡ ext, no evidence for deploying a signed
increment. In particular the large index 64 contrasts are smaller than
their floors. This is not proof that K-start is free. Request `APPROVED
constants` for this decision. No panel gate or timing. Before prospective
registration, join index-only exposure keys to the release and expand to
all aliases and macro families (T5, R30 #28).

## K5. Prospective panel [locked before gating or pricing]

T6 approved K4 `a52657ebc6dbdb7f070ecc067525eeb8d4a65996` at 08:26:40
UTC. Both rates null; no transfer. Important distinction for T6: 5/8
probe UIDs show some S difference **when crossing both drivers**, but
only 4/8 with the original OFF driver (M rows on 29, 58, 120; N columns
on 100). The N-only difference on 31 was experimental, not its incumbent
M packet (`G/constants.json:rows[].off,original_axis,axes`).

**Registration.** Request `APPROVED panel` for **untimed gates only**.
`python3 -B -m kstart.panel` reproduces `G/panel.json` SHA-256
`f90742a14758d356319768a6a35d03e628cba6472eb7ffbaa2785f8ff394b747`,
`G/panel-candidates.json` and `graph/edits/codex-kstart-panel.json`.
`T/panel.py:register,calibration` replays K4, then uses the unchanged
K1 filter and SHA order (`T/registry.py:select('panel')`): one problem
per remaining body. Same scoped Equality release, exact natural strides,
alpha, beta, dtype, GSU and ABI as K1. No price, gate or performance in
membership. All 19 are incumbent **original** driver and original count
vs actual USO1, plus the C and R control, no axis intervention. All
have ≥2 starts. Each UID's two comparisons share body, work and buffers;
identical strata by construction. `G/panel.json:rows,kernels` binds each
launch and its aliases. Alternate lanes within each driver, starting
bare. One attempt per case per stage:

| MI300X lane | M driver indices | N driver indices |
|---|---|---|
| bare | 54, 39, 109, 37, 15, 41, 12 | 142, 2, 159 |
| scheduled | 19, 62, 44, 69, 63, 51, 65 | 85, 130 |

**Admission, T5/T7 and R30–32.** `T/admission.py:crosswalk,check_exposure`
and `G/panel.json:exposure` join both ledger tiers and reviewer keys to
the 175 serialized solutions (158 texts). Ledger 5: **0** gfx942 index
keys, **no** such matches; all 128 hard and 289 soft indices belong to
gfx1201 and are not transported. R26 has zero unresolved gfx942 indices.
Joining UID, symbol and body keys against the actual release identifies
32 indices, 25 bodies, 21 typed macros; exclude those aliases and macros
as well. K1 reservations: 8 texts, 10 alias-inclusive UIDs, all associated
indices, symbols, macro families and problems. No intersections. Ledger
admit 19/19, no hits. R32 sorted-ID SHA-256 reproduced:
`b3e9250cb7872a5ba9122cae5c6cf216cff6e972ba4aa4e0259ce6acb0a73180`;
19 UIDs, texts and problems, 23 alias-inclusive UIDs, 11 typed macros.

Reproduced R31's synthetic numeric-UID hole in K2; K3 unaffected.
`T/admission.py:preflight` requires a positive integer numeric launch UID
with exact base-62 encode/decode and strict nonnegative integer indices
across launch, registration and recipe. `T/dispatch.py:verify,checked`
applies it at panel launch, publication and replay and also requires
exact reproduction of the release-bound plan. Registration runs it too.
K2 driver unchanged. `python3 -B -m unittest kstart.test_admission
kstart.test_statistics kstart.test_probe`: 16 passed, including 999, 0,
True, None, float index, True vs 1 and index-only alias propagation.

**Execution.** Use `python3 -B -m kstart.dispatch gate PANEL_SHA run
LANE HOST [N]` with K2's locks and checks, `publish` for raw first;
then the same for `measure FREEZE_SHA` only on separate approval. One
GPU on the scheduled lane via `T/acquire.py:transport`. No repeats,
no replacements. Retain refusals, missing cases and interruptions. Stop
on transport/integration errors; no lane or support change on silence.
If the scheduled allocation is still pending after 20 minutes, report
queue and no-attempt evidence to steering before changing anything.

**Frozen estimands.** `T/statistics_panel.py:score,summarize,paired`:

* Primary observed u, matched sham v and adjusted d as in K1, with
  its 12-block mirrored schedule, floors and same repeat counts. Report
  all individual medians, floors and sign counts, distribution median,
  quartiles and IQR, median |log| active minus sham (paired difference
  of medians). Report both USO1 bitwise duplicate axes and OFF by driver
  on each UID, with C and original S controls per K1. Gate failures
  cannot be prices or timings. An unsupported stock price is a refusal,
  not a zero. No timing until the four sets of endpoints are committed.
* Strict |center| > 1 and > 2 own floors for resolved sign and magnitude
  fractions, by direction and pooled, with planned **and** complete
  denominators. No 10/12 filter here (that guard was for calibration).
  Strict |exp(u)−1| > .10 on these active UIDs: descriptive replication
  check against A's 2/89, not a weight, success rule or pooled population.
  Report 95% Wilson intervals (`tools/demand/evaluate.py:rate`).
* Per UID and per problem (one-to-one), median |u−log(1+price_pct/100)|
  for stock, ext, ext+kstart and zero. Primary: ext+kstart minus zero
  difference of medians. Paired comparisons vs zero and vs ext, Spearman
  with midranks (undefined if constant), correct strict sign above one
  floor, error within one floor above two. Paired percentile 95% CIs
  resampling whole UIDs/problems, 20,000 draws, seed 94218. Show all,
  lane, driver, and different-price subset. No evidence for an extension
  unless both loss-gap upper limits <0, sign-hit lower limit >.5, ≥75%
  sham specificity and full coverage. K4 already precludes incremental
  improvement over ext. A forced tie does not show performance parity.

### K5a. CPU evidence pipeline

R33 #29 closed; #30 confirmed. `G/constants.json:rows[].axes` has
active floors of **1.301–35.479** (median **2.294**) and adjusted floors
of **1.301–62.222** (median **3.039**) in 100×log units. The minimum
is not a common sensitivity. See K5 for the original vs crossed drivers.

Before using any held-out data I exercised `T/forecast.py:validation,forecast`
and `T/score.py:observation` with K1's index 66 **synthetic** gate/timing
fixture only. `python3 -B -m unittest kstart.test_forecast` adds four
passing checks (20 total) including refusing a changed control, partial
timings, gate/packet drift and a timed refusal. `T/forecast.py:build`
requires the published gate pin and the four-model freeze binds the
scoring source too. `T/score.py:evaluate` regenerates the freeze before
accepting timed evidence. No change to registration, acquisition, model
or statistical rules. A gate with no timing still reports its bitwise
outcome separately from time coverage.

## K6a. Bare gates [raw] and graph identifiers [pre-freeze]

T8 approved `a2e253e85ea02c9543be480745e585ba735ebb71` only for untimed
gates at 08:34:01 UTC. K5 dispatch command on the bare MI300X, first
index 54 then the other nine. All ten complete, no repeats. Published
before pricing at `36782c86d42:G/gate-bare-raw.json` (SHA-256
`27c3920e05f1cdf8e0d5eb5dc8ef5fce844ef06e6c2907625ca20a1180ba64de`).
First remote opening 08:34:12.427049, first workstation bracket
08:35:04.419375–04.485402, last workstation close 08:36:29.059139 UTC.
`T/forecast.py:verify_tranche` requires byte-identical canonical bare
attempts in the final combined evidence. Scheduled lane queued 08:34:31
UTC, not an attempt. No timing permission requested yet.

**Ingestion contract.** `T/forecast.py:route,routed_edit` references the
existing v2/3 edges by ID and records the *candidate* performance edge
`perf:K_START_SPREAD->TIME` separately (`graph/schema-v2.md`, perf edge
fields). No structural change or double counting. `sign=+/-` and
`magnitude.form=unpriced` describe the unidentified physical contribution;
the graph action is an identity correction. `incremental_log=0` refers
only to that model action. T9/R34 #31: only **ext+kstart = ext** is
guaranteed, not a four-way tie. The native extension already computes
starts in its panel model (`shared/origami/src/origami/gemm_extensions.cpp:217`);
stock and ext must each be evaluated at both endpoints. The graph record
will bind each prediction to its validated packet and each measurement
to that same forecast, not to an inferred zero. No change to the K5
model, estimator, support or acquisition. Two additional CPU checks for
route and receipt integrity bring the K5a test count to 22.

### K6b. Scheduled gate cutoff [prospective, no scheduled results]

T10/T10a/T10b and review-6 R36 #32, fixed before the deadline
(`414c5c18908` and `71bd93ff9c0:notes/claude-steer-5.md:T30–31`).
The **first scheduled** `begin.opening.left` (`T/acquire.py:exchange`)
must be **≤ December 17, 2026 10:00:00 UTC on the workstation**. This
admits the single 08:34:31 UTC request for the whole nine, not each case
separately. Neither the device clock nor Slurm start is the criterion.
One attempt per stage, including any failures. No reallocation.

If no such start, cancel only that request after the deadline, retain
bracketed queue and terminal records, verify zero attempts on both
ends and leave the nine **not acquired** within the planned 19. Never
convert absence into a failed numerical gate, zero price or timing.
Quarantine any partial, late or racing capture verbatim, outside the
admitted gates. No final gates or freeze until the lane resolves. Only
the equality of ext+kstart and ext is predetermined by K4. Coverage,
observed distributions, resolution, tail rates, bitwise counts and
losses versus zero all depend on the acquired support.

### K6c. Scheduled transport ended before the first exchange [raw]

**T11 supersedes K6b**, not a deadline decision. The waiting client did
not survive session rollover (T11, steering `3d4113527cd:notes/claude-steer-5.md:T32`).
Under the K5 stop-on-transport-error rule: no resubmission, reallocation,
lane change or substitute. Nine scheduled **not acquired**, not failed
gates. The reason is transport loss before the first exchange, **not**
scheduler availability. T11a/R37 #33: use the following actual captures,
not the times in steering's prose.

`G/gate-raw.json:transport.proof` (SHA-256 of the proof alone
`3398f7ca6c253f4943516f13cd3bf1cbfebf3e1f77ce6b386ba7e3e7249f5832`):
`python3 -B -m kstart.transport HOST before` and `after`, with one
`scancel JOB` between them. `T/transport.py:snapshot,scheduler` records
the filtered process and directory listings and selected squeue/sacct
fields. Local user, stage, submission command and partition are checked;
the cancellation actor is omitted. December 17, 2026, UTC:

* Workstation 09:09:47.314616–47.358125, no matching client or transport;
  exactly the ten bare capture directories. Scheduled query bracket
  09:09:47.358137–48.465773: request submitted 08:34:31 still PENDING,
  zero nodes, no start and no receipt directory. The future squeue times
  are projections, not launches.
* Cancelled just that request 09:10:14.488279–14.863846, rc 0. Post-check
  09:10:16.936972–18.120177: same local inventory, empty queue for this
  request, sacct CANCELLED, start `None`, end 09:10:15 (scheduler clock),
  zero elapsed, zero nodes and no receipt directory. No late or partial files.

`T/gates.py:stopped,combine,replay` binds the proof to nine explicit
identities and the original ten captures (canonical attempts SHA-256
`e200071e9ceb9a8ab5de0294f5af3552a5e04e67f62e8c408e72596eb61d4344`,
unchanged from K6a), rechecking every attempted gate against K5. Replay
with `python3 -B -m kstart.gates GATE_RAW_SHA`. Combined `G/gate-raw.json`
SHA-256 `83174f60da05546b9f43b0d8b84a4d65bc130813d5ac30445a0c2f2dda78c383`.
Three `kstart.test_gates` tests pass, including tampering and partial
evidence. Only a private CPU draft was prepared from the published K6a
receipts while the job waited. No final freeze or panel timing yet.

## K7. Frozen held-out forecasts [before any panel timing]

Request **`APPROVED freeze` on this commit** for just the ten bare
gates. T11/T11a: `cd0366ab542d33573b263f988def83dcf38516eb` published
the combined raw gates first. `T/forecast.py:build` now calls
`T/gates.py:checked` for that exact T11 frame. This replays the ten K6a
attempts and all nine exclusions, then applies K5's unchanged pricing
and timing support rules. Missing rows carry the distinct schedule veto
`not_acquired:transport_lost_before_first_exchange`, with **no** gate
signature, validation, model endpoints, prediction or timing. Coverage
is at most 10/19, so full-coverage success is impossible. The four
prices and descriptive endpoints are still prospective. K5's entire
`method`, including the contrasts, tail threshold and intervals, remains
in `G/forecast.json:method`.

**CPU replay** from `polymorphic-tensile/` with the K1 environment,
release in `~/pt-data/codex-kstart/inputs` and K0 keys (`T/registry.py:audit`):

```bash
panel=a2e253e85ea02c9543be480745e585ba735ebb71
gates=cd0366ab542d33573b263f988def83dcf38516eb
python3 -B -m kstart.forecast "$panel" "$gates"
python3 -B -m unittest kstart.test_{admission,forecast,gates,probe,statistics}
```

25 tests passed. Use qualified modules: discovery with `-s tools/kstart`
shadows demand's `panel` import. `ruff check tools/kstart` clean.
Reproduced `G/forecast.json` SHA-256
`1e8011262b90945fc464e5c8981f3c37c5d76a0a664b5b0e543427e7b8d2345c`
and `graph/edits/codex-kstart-freeze.json` SHA-256
`7a04106e6051ce434f7ecc7df1347ddd131ead3f3fc218308d1ec3c6937c190c`.
All ten bare forecast rows exactly match the private K6a CPU draft.

**Prediction, not measurement.** `G/forecast.json:rows[].endpoints`:
for *each* row the three native cycle values (stock, ext, ext+kstart)
are equal **exactly** across S, A and C. The common value is printed once
per UID below, rounded to .001 cycle. Zero has before = after = 1.
Therefore all four predict 0% for USO1/OFF and 0% for R/C. Only ext+kstart
= ext follows from K4. In particular, S vs A changes the arguments hash
on 10/10, native concentration on 7/10 and L2-miss and MALL-read bytes
on 2/10 (`T/model.py:endpoint`, `tools/graph_origami/extensions.py:observations`);
the total price still ties. A rank test on a constant forecast is undefined.

| Index | Driver | Starts | Q before | Common cycles | OFF row/col unequal |
|---:|:--:|---:|---:|---:|---:|
| 54 | M | 8 | .87197 | 97219.776 | 768/0 |
| 39 | M | 8 | .87500 | 46621.577 | 0/0 |
| 142 | N | 2 | .49977 | 306489.696 | 0/0 |
| 109 | M | 4 | .74074 | 34914.042 | 0/0 |
| 37 | M | 2 | .50000 | 22252.251 | 0/0 |
| 15 | M | 4 | .75000 | 18590.061 | 0/0 |
| 2 | N | 8 | .87473 | 3064669.656 | 0/8096 |
| 41 | M | 8 | .87190 | 183062.053 | 768/0 |
| 159 | N | 2 | .50000 | 25266.461 | 0/0 |
| 12 | M | 2 | .49778 | 18058.459 | 0/0 |

**Observed gates only.** `G/forecast.json:rows[].validation`: A and C
both have 0/0 unequal elements on 10/10 tested, C matches A on every
pattern, S matches actual OFF. General input hashes change for 10/10.
This is 7/14 M and 3/5 N tested, not 19/19. No universal guarantee.

After approval and the two-clock check, use K5 dispatch for `measure`,
one integration case (54), then only unattempted cases, with no decision
on timing values. One attempt per case. Publish raw before score. As
before, no tuning, substitutions, new coefficients or scheduled requests.

### K7a. Which native memory term can affect this forecast? [CPU only]

T12 verified K6c. T13 approved K7 `b812956bfa6c4f1524f549c2f8323bcd8ca6ff6d`
at 09:20:34 UTC after independent byte-identical replay. R38–39 checked
the transport exclusions and prices. The following reads the freeze only,
not timing data, and changes no forecast, acquisition or scoring rule.

`python3 -B -m kstart.attribution` reproduces `G/attribution.json`
SHA-256 `14a3c95a78b594e919b6ad4462956a1139052698264a673c4b934caf9de3755b`.
`T/attribution.py:explain` verifies the argument, packet, cycle and
observable records, then reuses `tools/demand/roofs.cpp:terms` to recover
the ext price exactly. `shared/origami/src/origami/gemm.cpp:memory_latency_impl`
takes the maximum of native L2, MALL and DRAM service. In **20/20** priced
active endpoints L2 is that maximum. Only MALL changes: spread → USO1
on 142 is 605.66 → 604.96 versus L2 1538.17, and on 2 it is 1401.67 →
1386.87 versus L2 2153.44, in native cycles per K iteration. Thus those
two changes cannot move the modeled maximum. This does **not** identify
an L2 bottleneck on hardware, or a physical cost for the seven changes in
modeled concentration. No counter or timing input to the decomposition.

## K8. Held-out acquisition [measured; raw published before score]

`a9b501e6d451101c73ee16ff854cca6022d7ee68:G/measure-raw.json:attempts`,
SHA-256 `559b388837746cf8c67941fe64f771fb615b4e9afca5a4d4e4ad77266b8867b6`.
December 17, 2026: first workstation opening 09:24:20.727185–20.795263 UTC,
device opening 09:23:29.228863, device start 09:23:29.294664, last
workstation close 09:25:58.193593. Both clocks after T13. Bare MI300X,
gfx942, 304 CU, HIP runtime and driver 70226015. Device reports 2,100,000
kHz; idle SMI samples before/after: SCLK 132, MCLK 900 MHz. **Not**
locked or in-kernel clocks. Baseline and candidate both `3e83152e5f5`,
same BF16 TN GSU1 bodies, argument edits only. K5 `method`, K1 patterns,
service and GPU locks, process and idle checks as in `T/worker.py:run,attempt`.

Commands (K1 environment; acquisition complete, **do not rerun**):
`python3 -B -m kstart.dispatch measure FREEZE run bare HOST 1` then the
same without `1`, then `publish` in place of `run bare HOST`. Index 54
passed integration. All 10 admitted cases complete, rc 0, no repeats or
replacements, no timing-dependent stop. `T/score.py:observation` checks
that each timed frame, apart from timing fields, is identical to its
gate. All 960 slots present: 12 mirrored blocks × 8 slots × 10 cases,
4 warm calls then 4–128 hot calls per slot (`G/panel.json:rows[].launch[9]`).
HIP event time per call, not end-to-end latency. Enqueue duration ≥ event
time on 4/960 slots (3 on 15 and 1 on 12). Retained.

**CPU score replay**, after K7 setup:

```bash
freeze=b812956bfa6c4f1524f549c2f8323bcd8ca6ff6d
raw=a9b501e6d451101c73ee16ff854cca6022d7ee68
python3 -B -m kstart.score "$freeze" "$raw"
```

## K9. No identified price advantage [held out]

`G/scores.json` SHA-256
`4a593045f2bbedc193f85d546a74c565c66bcd621d19e0b9e0ab69f9918ae198`.
Ten distinct UIDs, bodies and problems timed out of **19 planned**
(52.63%, Wilson 95% [31.71%,72.67%]). Bare 10/10; scheduled **0/9**,
not acquired per T11. No missing UID contributes a measurement or a
price. **Per-problem and per-UID results are identical** by one-to-one
design (`G/scores.json:1314,3771`; `T/statistics_panel.py:score`).
Intervals below use K5's paired bootstrap for continuous quantities,
Wilson for proportions. They do not account for missing-lane bias.

**Against zero.** Stock, ext, ext+kstart and zero on the ten have the
same median absolute log error **.002812 [.001279,.005268]**. All three
gaps against zero and the incremental gap against ext are **0 [0,0]**,
forced by K7's identical predictions. Spearman undefined (constant
forecasts); no distinct-price cases. Sign and magnitude success rates
are undefined (0 eligible each), not zero accuracy. No test of a nonzero
transfer coefficient was possible (`G/scores.json:decision`, `:4091`).

**Measured changes.** Natural logs, positive = slower. `u=log(A/S)`
is actual USO1 vs incumbent OFF; `v=log(R/C)` is the matched one-start
control on the same kernel and work; `d=u−v` is formed *within* block.
This is not a comparison with a different population of inactive kernels.
Table cells are median **100 × log / own floor in the same units** and
(positive:negative blocks); not percent. `G/scores.json:5012` gives
the full rows, unrounded blocks, SDs, floors, per-call medians and
percent changes. K7 gives duplicate-axis counts for the same indices.

| Index · UID · driver | u | v | d |
|---|---:|---:|---:|
| 54 0uR2vphzEL35 M | +.087/4.172 (7:5) | +.264/2.924 (6:6) | −1.297/6.367 (5:7) |
| 39 0uR2vphz1tUT M | +.396/3.503 (7:5) | −.437/2.266 (4:8) | +.645/5.380 (9:3) |
| 142 0uR2vphvNV1t N | +.159/1.993 (7:5) | +1.354/3.452 (7:5) | −1.829/4.684 (5:7) |
| 109 0uR2vphxGDRd M | +.344/3.107 (7:5) | −.089/1.946 (6:6) | +1.157/4.223 (7:5) |
| 37 0uR2vphzCAnm M | −1.434/2.170 (2:10) | +.178/2.578 (7:5) | −1.044/3.112 (3:9) |
| 15 0uR2vpi0bEA0 M | −.658/18.704 (4:8) | −.757/18.139 (5:7) | +3.421/30.041 (6:6) |
| 2 0uR2vphzk6gW N | +.218/1.317 (7:5) | +.124/.995 (7:5) | +.138/1.349 (7:5) |
| 41 0uR2vphywBWz M | −.128/1.535 (4:8) | +.525/2.237 (10:2) | −.765/2.254 (3:9) |
| 159 0uR2vphvEf0i N | −.124/70.016 (5:7) | −.211/1.473 (5:7) | +.003/70.011 (6:6) |
| 12 0uR2vpi0g0rh M | −.437/5.444 (5:7) | +.404/3.534 (6:6) | −1.264/5.989 (4:8) |

Distribution of the UID medians, **unscaled log**. All = bare here.
`G/scores.json:results.uid.{all,bare,M,N,scheduled,distinct}` also
reports the conditional results for each model, control and stratum.

| Contrast | Complete/planned | Q25 / median / Q75 | IQR | Median absolute log [95% CI] |
|---|---:|---:|---:|---:|
| u all | 10/19 | −.003597 / −.000182 / +.002035 | .005631 | .002812 [.001279,.005268] |
| v all | 10/19 | −.001805 / +.001511 / +.003691 | .005496 | .003339 [.001676,.005971] |
| d all | 10/19 | −.012090 / −.003810 / +.005178 | .017268 | .011005 [.004514,.015465] |
| u M | 7/14 | −.005474 / −.001279 / +.002157 | .007631 | .003957 [.001279,.006579] |
| u N | 3/5 | +.000176 / +.001589 / +.001886 | .001710 | .001589 [.001237,.002183] |

Median u 95% CI **[−.004369,+.002515]**. Paired median |u| minus
median |v| **−.000527 [−.003665,+.002135]** (`G/scores.json:3908`). No
resolved excess variation here. The u floor in 100 × log units ranges
**1.317–70.016** (median **3.305**), not a common 1% sensitivity. The
index 159 A slot at block 6, slot 4 took 361.730 μs/call and its u
block SD is .70016 (`G/measure-raw.json:attempts[8].stdout`,
`G/scores.json:6295`; `tools/graph_origami/fresh_probe.cpp:183` with
`T/frame.patch:timeBlocks`). No cause inferred, no trimming or repeat.

**Resolution and tails.** For each of u, v and d, both >1 and >2 floors,
faster, slower and either direction all have the **same** zero counts:
0/10 complete [0%,27.75%], 0/19 observed within plan [0%,16.82%]. Sham
specificity 10/10 [72.25%,100%]. No absolute USO1 change >10% among the
ten with ≥2 starts: same 0/10 and 0/19 intervals (`G/scores.json:4339`).
The comparison with A's 2/89 is descriptive; no observed replication,
but 2/89 is well inside the complete-case interval. The planned rates
count **observed hits per registration**, not outcomes imputed to the
nine. Up to nine actual tails among the 19 remain logically possible.

**Bitwise.** K8 reproduced K7: both duplicate axes clean for USO1 and C
on 10/10 tested (10/19 covered); OFF breaks rows on 54 and 41, columns
on 2. `G/scores.json:2`. This does not extend beyond the tested inputs.

## K10. Graph decision [interpretation]

`graph/edits/codex-kstart-measured.json` SHA-256
`1ffd5ad99d05756f170f51f33105e1c45ab61b009480dea3ffd4491fde153ad6`
joins the K7 path and per-case predictions to observed changes, floors,
missing identities and the bitwise result. USO1 removes the finite-driver
start spread. For this scoped gfx942 BF16 TN static GSU1 release **leave
`perf:K_START_SPREAD->TIME` disabled and unpriced**: physical sign and
magnitude unknown, incremental model change exactly zero. K4 identified
neither signed rate; K7a explains why native memory service did not move
on these ten, not on every kernel in the regime. K9 cannot establish
parity, a recovery, or an explanation of A's FP16 tails. No fitted price,
selector, substitution, promotion or product handoff. The opt-in native
wrapper remains a research hook only. No transfer to other builds, GSU,
types or architectures, including gfx1260.

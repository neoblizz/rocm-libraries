# Can the graph price a change to a fresh gfx1201 incumbent?

**Verdict: no improvement over predicting zero.** All 224 held-out bodies
passed the gates. On the 206 active bodies strict USO1 changed latency by
1.31% in absolute median and 8.55% at p90; 45 resolved losses, two gains.
The primary native predictor missed all 47 signs. Of those **45 losses**,
21 prescribed recoveries returned inside noise and 9 were faster. Most
proposals protect only one axis. See the [measured graph edit](../graph/edits/codex-gfx1201-9-measured.json)
(`measured_delta`, `recovery_patterns`) and [scorecard](../graph/gfx1201-9/scores.json).

## Held-out results — December 17, 2026

Paths here refer to `polymorphic-tensile/` except `projects/` and `shared/`.
`G/` denotes `graph/gfx1201-9/`. `G/predictions.jsonl`, `G/terms.jsonl`,
`G/receipts.jsonl` and `G/measurements.jsonl` have the same 224 IDs in the
same order. Statements about timing are measurements, not training targets.

### 1. Prediction: the graph finds a path, but the primary price is flat

**Measured vs frozen**, strict/on, 206 active bodies (`G/scores.json:active.strict/on`).
Spearman uses all 206 paired observations and midranks. Sign accuracy is on
the **47 resolved** cases only; a zero price is not a correct direction.
All methods use precisely the same cases. No fallback to another predictor.

| Frozen method | Nonzero prices | Nonzero on resolved | Sign hits / 47 | Spearman | Median absolute log error |
|---|---:|---:|---:|---:|---:|
| Literal zero | 0 | 0 | 0 | undefined | .013076 |
| Stock analytical | 0 | 0 | 0 | undefined | .013076 |
| **Native traffic** | **0** | **0** | **0** | **undefined** | **.013076** |
| Reuse alone | 0 | 0 | 0 | undefined | .013076 |
| Camping alone | 4 | 0 | 0 | +.110 | .013076 |
| Sliding traffic | 14 | 3 | 1 | −.022 | .013076 |

The primary paired median-error gap vs zero is exactly 0 (95% bootstrap
interval [0, 0]) **by identity**, not because timing uncertainty is zero.
The sliding sensitivity guessed 1 of its 3 resolved moves correctly. The
camping ablation never moved on a resolved case. Neither result supports
ranking, kernel selection or automatic feature enablement.

**Where the path stops.** Stock has no responsive stagger term. The native
model has nonzero gfx1201 address-phase coefficients. With trace-derived
hit rates, changing strict/on modifies MALL or DRAM service on **113/206**
active cases, all hidden by the L2 maximum. Of these, 28 resolved on the
device, 26 slower. The other 93 have identical service terms; 19 resolved,
all slower (`graph/edits/codex-gfx1201-9-measured.json:measured_delta.model_response`).
This localizes a structural blind spot; it does **not** show which physical
resource caused the losses. No counters were available. A later graph edit
would need independently justified evidence for when a phase penalty is
exposed, not a coefficient fitted to this now-exposed panel.

### 2. Measurement: a small median hides a larger tail

**Observed total edit**, not a causal isolation of channel spread. For each
body, convert the paired log change to `100 * expm1(change)`; take the median
and linear p90 of its absolute value. Slower/faster require more than one
floor. `|log|` is the median absolute prediction error of **each** of
traffic, stock and zero. Their per-edit ranks are undefined and sign hits
zero. The rows share bodies; never add their denominators. Sources:
`G/scores.json:active`, `G/measurements.jsonl:deltas` and
`tools/gfx1201_9/record.py:edge_weight`.

| Edit vs natural on | Bodies | Median signed % | Median absolute % | p90 absolute % | Slower / faster | Median absolute log error |
|---|---:|---:|---:|---:|---:|---:|
| Strict USO1 | 206 | +0.43 | 1.31 | 8.55 | 45 / 2 | .013076 |
| Remove count only | 206 | +0.24 | 1.49 | 8.80 | 44 / 5 | .014754 |
| Column rewire | 140 | +0.78 | 1.70 | 10.80 | 32 / 7 | .017008 |
| Row rewire | 66 | −0.01 | 0.93 | 4.74 | 2 / 1 | .009280 |
| PanelPitchA + strict | 21 | −0.19 | 1.96 | 5.96 | 3 / 2 | .019422 |
| StripA + gap + strict | 21 | −3.67 | 4.63 | 8.68 | 2 / 8 | .047405 |
| Cap 2 + column | 9 | −2.42 | 2.42 | 4.54 | 0 / 2 | .024455 |
| Cap 8 + column | 16 | +0.24 | 2.39 | 6.08 | 5 / 0 | .023627 |

Strict/on resolves **47/206 (22.8%)** by direction and 35/206 by magnitude.
Both removal variants resolve on the same 44 bodies with the same sign.
Directly comparing count-only to strict resolves 1/206 and none above two
floors. This is a useful check, not a second independent experiment. The 18
single-start controls have no resolved changes on any contrast; strict/on
median and p90 absolute 0.52% and 1.05% (`G/scores.json:controls`, measured
edit `observed_edge.controls`). The gfx942 reference is 0.67% and 1.86% on
another sample; the gfx1201 tail here is substantially wider.

**Uncertainty matters.** Across all 224, median per-body A/A log SD .04555,
median absolute A/A drift .00422, median enqueue/event ratio .0272. The
active strict/on median floor is .05428 log units. Of 206, 123 floors exceed
.03 and 68 absolute A/A median drifts exceed .01 (overlap); only 78 pass
both precision limits, 36 of them resolved. This is a descriptive check,
not a replacement denominator. The 159 unresolved active directions must
not be called cost-free. For example, the cap2 cohort has a .0820 median
strict/on floor and zero resolved strict losses. See `G/measurements.jsonl`
(`noise_sd`, `null_median`, `deltas.strict/on.floor`), `G/scores.json:primary_strata`.

### 3. Recovery: count only resolved losses

**Prespecified proposals**, not the best arm after looking. An opportunity
is a strict/on slowdown beyond its floor. Parity means inside the recovery/on
floor in either direction, faster means beyond it, and strict check imposes
the direct-improvement and precision guards below. These columns are not
additive. Counts from `G/scores.json:recovery` and `tools/gfx1201_9/score.py:recover`.

| Proposal | Eligible bodies | Opportunities | Parity | Faster | Direct improvement | Strict check |
|---|---:|---:|---:|---:|---:|---:|
| Column only | 105 | 21 | 10 | 3 | 14 | 9 |
| Row only | 55 | 10 | 8 | 0 | 9 | 6 |
| Two-axis StripA | 21 | 9 | 1 | 6 | 8 | 5 |
| Column cap 2 | 9 | 0 | — | — | — | — |
| Column cap 8 | 16 | 5 | 2 | 0 | 4 | 2 |
| **All proposals** | **206** | **45** | **21** | **9** | **35** | **22** |

Parity **21/45 (46.7%)**, faster 9/45, still slower 15/45. Only 22/45
(48.9%) pass the stronger check, comprising 15 parity and 7 faster. Even
direct improvement does not imply full recovery. The frozen one-axis edits
cannot be counted toward a both-axis requirement.

* **Two-axis only.** StripA is within noise or faster on 7/9, but only
  1/9 is inside the band; six beat it. The panel-only ablation has 7/9
  inside, none faster, 5/9 strict passes. Do not swap to panel after seeing
  this result. Added cost per prepared A is `256*(M/MT0−1)` bytes (256 to
  5,888, median 2,560), plus packing and a different code object. Linked
  text extents without terminal zero padding grew 16 B for panel and 32 B
  for strip on all 21. These are not total package sizes. Source: measured
  edit `prepacked_costs`, `G/remap.json`.
* **Alternative trigger: uncapped column loss.** Cap8 improved 10/11
  directly; 6/11 parity, 0 faster, 5/11 strict passes. Cap2 had just one
  opportunity: 1/1 parity, 0 strict passes. Both are transfer tests, not a
  change to the product guard. A zero denominator above is undefined.
* **Paired examples.** In `G/measurements.jsonl:24` (r027, TN 576×768×4096),
  strict was +15.68% and strip +0.61%, inside its .0277 log floor. At
  `G/measurements.jsonl:116` (r140, NN 64×1088×2048), strict was +22.45%
  and the column rewire still +11.27%, outside .0286. Shapes and endpoints
  are `G/panel.jsonl` by ID and `G/predictions.jsonl` at the measured lines.

### Gate and host evidence

`G/receipts.jsonl:1` through r263 and `G/chunks.jsonl:1` through chunk 19:
RX 9070 XT, gfx1201, WSL, HIP runtime/driver 70226015, 32 WGP reported,
2,520,000 kHz device property. 224/224 admitted, no swaps or retries.
963 body/arm combinations plus on clones, 25,516 slots, 1,467,588 timed
launches. 19 locked windows totaled 475.511 s (max 38.706 s). Four windows
started with device holders but none matched workload processes. All 224
teardowns had the exact phase-8 diagnostic. No enqueue interval equaled or
exceeded event time. No SMI utilization or thermal trace; background effects
cannot be ruled out. CPU remap diffs verified; separate pattern check marked
skipped (`G/protocol.json`).

**Bitwise:** 0/1,489 promised axis checks broke. Of 437 at-risk checks,
410 broke (191/206 on, 139/140 column rewire, 55/66 row rewire, 25/25
capped). All 224 removals and all 42 prepared-layout arms equaled strict
on every fill. Mixed on and strict differed on every active body but no
single-start control. This is within-launch row/column evidence, not proof
of run-to-run randomness. Source: measured edit `protected_and_at_risk`,
`tools/gfx1201_9/record.py:gates`, `G/receipts.jsonl:gates`.

## Registration, December 17, 2026 — before GPU work

**Question.** On one exact problem per new body, does the change in Origami's
analytical time predict the signed change in kernel latency better than zero?
Can an already proposed graph edit recover a resolved USO loss? No selection,
retuning, substitution, cross-size comparison, or counter collection.

**CPU facts.** [Inventory](../graph/gfx1201-9/inventory.json) and
[draw](../graph/gfx1201-9/panel.jsonl), `tools/gfx1201_9/panel.py:panel,draw`:
264 distinct incumbent bodies across 155 joint strata and 21 tile/depth triples;
240 multi-start and 24 single-start controls. TN 84, TT 81, NT 55, NN 44;
179 f32, 47 f16 and 38 bf16 destinations. This tests transfer, not library
prevalence. The 12 GridBased tables are the same source families as phase 8,
not the same kernels. `tools/gfx1201_axis/frame.py:read_table,describe` joins
the release's serialized table to all 96,096 ExactLogic entries, checks the
mapping against the YAML, and does not parse kernel names for settings.

* Exposure = registration, including refusals. Take both tiers through phase 6,
  phase 7 candidate files, waves 1–3, split8, all 1,300 axis registrations and
  attempts. See `tools/gfx1201_9/panel.py:exposure` and `inventory.json:sources`
  for the exact lists and hashes. The MI300X frames also block by UID and
  available symbol/body keys; an MI300X device index isn't a gfx1201 index.
* `panel.py:release,expand` joins the inverse UID map and each indexed code
  object. Close aliases transitively by index, UID, symbol digest, linked text
  digest and digest after stripping terminal zero padding. The last check can
  overexclude. 13,858 entries checked; the 70 legacy argument-v0 records are
  outside this v3 study. Prior axis UIDs collapse to **1,242** text groups.
  No UID, symbol, device-text group or index overlaps the axis panel. Shapes
  and tile geometries may recur. This is a kernel holdout, not a shape holdout.
* Keep batch = split = 1, both tile counts > 1, exact unit reference, 2²⁸ to
  2³⁶ operations, at most 128 MiB of A+B+D and 2²⁴ outputs. 7,200 keys qualify.
  Draw scarce transfer cohorts first, then round-robin across input, output,
  layout, natural driver, size bin and tile/depth triple. Within a stratum
  order by seeded SHA-256; never replace a refused launch. Registration is
  before looking up any candidate's model price.

### Tests and decision rules

`tools/graph_core.py:apply_edit,correctness,effective_su` supplies the fixed
constraints. The natural `on` launch is A. `remove_node(StaggerU)` clears
the count only; strict USO1 clears count, shift **and** driver. Both should
preserve both duplicate axes and give identical D. For the other axis use
column mode 2 (M driver) on natural N, or a row-only N rewire on natural M.
The latter is an experiment, not a new API. The other direction already
has the required driver and needs no new timing. Compare every promised
axis bitwise within each arm; do not require mode 2 and USO1 to agree.

Recovery proposals are determined by layout and grid **before** prices:

* 24 packed-A probes on full K-contiguous tiles (12 of each driver): add
  PanelPitchA or StripA on top of USO1. StripA is the prespecified two-axis
  proposal, panel alone its ablation. Both include the 256-byte gap. Require
  prepacked weights, the matching private module and exact equality to dense
  USO1, including on general inputs. Packing time is not included.
* Nine two-tile N bands: rewire the column driver to M and cap its count at
  two. Sixteen eight-tile bands test the analogous cap at eight separately.
  These are **unqualified transfers**, not tests of the exact UID guard in
  `559a01d9c0f:projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useTwoTileColumnBand`.
  The qualified UID is exposed. No production enablement follows.
* Otherwise the proposed one-axis recovery is the rewire for the axis not
  structurally protected by A. It is **not** a two-axis fix. Negative controls
  with a single start are kept separate.

Primary comparison: strict USO1/A on all valid active bodies. Secondary:
each other edit/A, recovery/strict and cap/uncapped on their own bodies.
Use one paired log ratio per body, median over mirrored blocks; positive
means slower. Floor = max of the sample SD and median absolute log ratio
of a concurrent A/A clone and each comparator's median absolute log
first-to-second-slot movement. Direction resolves above one floor, magnitude
above two. Report fraction resolved, sign accuracy on resolved cases (zero
forecasts are not hits), midrank Spearman (undefined for constant vectors),
median absolute log error vs zero, and a paired body bootstrap for the
primary error gap. Never pool correlated edits as independent bodies.

Count recoveries only among active bodies with a resolved **loss** of the
trigger against A. Report the fraction with |recovery/A log ratio| ≤ floor,
faster separately, and a stricter nonregression check requiring a direct
resolved improvement vs trigger, ≤ one floor slower than A, floors ≤ 0.03
and absolute median A/A drift ≤ 0.01. Report zero opportunities as undefined,
not successes. Within-noise is descriptive, not demonstrated equivalence.

## Preflight and freeze — before GPU timing

**Correction to registration.** The initial ledger entry's “264 previously
unmeasured” was too strong. The phase ledgers alone miss some early baseline
and USO sweep index fields. S1 audit `tools/gfx1201_9/screen.py:screen,tracked,archived`
also searches the 915 files in the pinned data, bench, graph, libsample and
ledger trees, includes nominal wave-1 UIDs, and checks historical ALGO,
ALGO_REFUSED, LIST and CSV registrations in seven log archives (only indices
and hash receipts in `graph/gfx1201-9/archive.json`). Treat index-only hits
as exposed even when the historical device mapping could differ. Search
decimal and base62 UIDs, symbols, and linked or unpadded text digests. This
is a screen against known evidence, not a guarantee about unrecorded work.

* `graph/gfx1201-9/screen.json:files` lists overlapping, **not additive**
  groups. Examples: axis 1,242, early USO archive 2,634, baseline archive 32,
  column parity archive 7, column mode archive 13, transpose gates 4,
  remap-r2 and strip gate files 3 each, handoff columns 7, local usotail 6,
  underfill 12. Chanphase and kstart primary frames have no matching release
  identities; also blocked via both ledger tiers. The union excludes 4,889
  release indices / 3,692 text groups. **Withhold 40, no replacements.**
  Only the ordered `cleared` array is launchable. No GPU work on excluded IDs.
* **Final forecast panel:** 224 bodies / 134 strata / 19 tile-depth triples;
  206 active, 18 controls. NN 44, NT 55, TN 51, TT 74; f32 179, f16 18,
  bf16 27. 21 packed, 9 cap2, 16 cap8, 160 simple one-axis proposals.
  Seven removal words equal strict; retain as paired checks, not replications.
* **Assembly gate.** `tools/gfx1201_9/remap.py:stage,objects,compare,check`
  regenerates the 24 original packed candidates in isolated libraries, using
  the release generator, exact states and private `KernelWriterAssembly.py`
  edits adapted from `tools/codex_remap/{panels,strips}.py:stage`. Released,
  dense and repeat text match after terminal padding normalization for all
  24. Panel adds five instructions; strip adds two more. No other assembly
  change after label normalization. See `graph/gfx1201-9/remap.json` by UID;
  three of these CPU builds are withheld. The other edits change arguments,
  not assembly. They must change the frozen word, with controls for no-op
  behavior; keep the *same* loaded function for every dense replay.

**Predictions.** `graph/edits/codex-gfx1201-9-freeze.json` binds graph,
evidence and the 224 `graph/gfx1201-9/predictions.jsonl` lines (SHA-256
`b678b7052bf478b994973ec0ffd488b9fadf2ac0ade367040d64f8a790226b7a`). Each
line gives the ordered arms, words, predicted protected axes, absolute cycle
endpoints, deltas and proposal. `tools/gfx1201_9/predict.py:design,predict,endpoint,transition`
applies `tools/graph_origami/backend.py:close` to the same typed incumbent
at `17645748406` (last Origami change `1563f188173`), then calls the native
analytical binding. No NN, selection or learned weights. Positive log delta
means slower. The pre-existing `tools/graph_origami/extensions.py:resolved_launch,options`
supplies warm service constants from `graph/origami/constants-ext.json` at
`371a329f7b6`. For StripA explicitly pass **both** strip and panel gap to
match the physical layout. Do not use the MI300X-only demand curve
(`shared/origami/src/origami/gemm_extensions.cpp:validate_demand`).

* **Primary:** native `traffic` (reuse + camping; same primary switch as
  `notes/graph-origami.md` §8). It predicts **exactly zero on every edit**,
  as do reuse alone and stock. Stock is a projection: no graph stagger or
  packed-layout edit reaches `compute_total_latency`; the stock context's
  mapping defaults differ on all 224. The extension traces explicit WGM 8,
  XCC 1, group 32. A zero forecast earns no sign hits on resolved changes.
* **Secondary:** native camping with stock hit rates moves 4 strict/on
  prices. The existing sliding-window sensitivity moves 14. Neither is a
  fallback or selector. A separate literal zero forecast is always scored.
  Strict changes the native traffic concentration on 100 bodies. A possible
  mechanism for the disconnect is overlap: only MALL/DRAM scale, and the
  maximum can stay fixed (`shared/origami/src/origami/gemm_extensions.cpp:trace_panels,estimate_with_mechanisms`;
  `shared/origami/src/origami/gemm.cpp:memory_latency_impl`). This is a
  model hypothesis, not a physical counter measurement.

**Timing plan.** In each body let W be its arm count plus an A clone.
Use 2W blocks of W rotating slots and their mirror, alternating rotation
direction between cycles. Every pair is in ABBA or BAAB order. Four warmups
then `calls` replays per slot (4–128, fixed by FLOPs); record HIP event time
and host enqueue time separately. Compare geometric means of mirrored
positions per block. Compute a 95% percentile interval for the difference
of median errors using 10,000 paired body resamples, seed 1217. No repeat
until favorable. Require exact unit input, duplicate rows, duplicate columns
and mixed inputs before timing, plus timed-output checks outside the events.

## Acquisition log

**Prospective order.** Prices committed and pushed in `244e2b88f00` before
any GPU launch. Nine untimed pilots passed (ledger `gfx1201_9_untimed`).
`d07377dd89f` sealed the event harness before the first timing, including a
fail-closed check on the normalized epilogue tail observed in those pilots.
`graph/gfx1201-9/protocol.json` pins both host libraries, the device manifest,
probe, source and ABI. Use `tools/gfx1201_9/build.sh` to assemble the existing
`tools/gfx1201_axis/local.patch` gate and `tools/detaxis/frame.cpp:timeBlocks`
over `tools/graph_origami/fresh_probe.cpp:Packet`. The phase-9 adaptation is
`tools/gfx1201_9/events.patch` and `staging.hpp:Trial,StagedA,binding`.

`tools/gfx1201_9/worker.py:forecast,locked,device_check,run_case` checks ptq
freezes and the inherited workstation lock, tries SMI, and checks for workload
processes before and after each chunk. Raw `/dev/dxg` snapshots stay private;
`graph/gfx1201-9/chunks.jsonl` has count, SHA-256 and elapsed lock window.
Use `ptq check-frozen` + `gpu-lock.sh` + `ptq ledger-add`, not the SMI-only
local `ptq:locked` path at `244e2b88f00`. No counter collection. Clock is
the device property, **not** an observed or pinned clock. Power cap unknown.

**First reading, 12:36 PST, interim only.** `graph/gfx1201-9/prefix-24.json`
(`active.strict/on`, `recovery.all`), receipts lines 1–24. All 24 gated, 18
active; 5/18 (27.8%) strict changes resolved, all losses. Primary sign 0/5,
Spearman undefined, median absolute log error .005450 vs .005450 zero.
3/5 proposed recoveries inside noise, one faster, three pass the stricter
check. Do not extrapolate or modify the remaining panel from this prefix.

### What was actually launched

**Verified protocol.** `tools/gfx1201_9/events.patch` uses the phase-8 OFF
query as a veto, not a picker. Require an exact table match **and** identical
OFF pick. Pin its algo for the native OFF and strict descriptors. From each
capture require exactly one packed dispatch, original stream, grid, threads,
pointers, strides, scalars, zero bias and traversal. OFF and strict can differ
only at bytes 6–7. Use `Packet::replay` for the timed launches; dense edits
write just the frozen control word. For prepacked edits only, change the
function to the private module verified against the same UID's assembly
proof and strict word. `staging.hpp:StagedA` restores equal-sized buffers
to the same address in **every** packed-case slot including dense and clone,
before warmups. The timed delta is not end-to-end packing cost. The natural
and strict arms are public descriptor launches; the other modes here are
packet-level counterfactuals, not a test of the product API or its guard.

**Validation boundaries.** `tools/gfx1201_9/receipt.py:packet,decode` checks
the reconstructed pointer-free v3 bytes, not a name-derived configuration.
`receipts.jsonl:normalized` is the common packet with pointers and stagger
bytes zero; insert `predictions.jsonl:ends[tag].word` at byte 4, little
endian. Each gate reports duplicate mismatches, nonzero count and SHA-256
of the entire D. Require equal bytes across two poisons, finite nonempty
output, exact all-ones result K·2⁻¹⁰, and equality on every promised axis.
Removal and both layouts must match dense strict for **every** fill.
General data is a cross-arm check, not a high-precision GEMM oracle.
Every measured slot ends with a full comparison with its mixed-data gate,
outside the event interval. This checks the last D in each timed batch;
there is no intervening readback between calls in an event. Only the
phase-8 exact two-signal teardown
diagnostic or empty stderr is accepted (`tools/gfx1201_axis/worker.py:termination`).

**Post-freeze model audit, no new prices.** `tools/gfx1201_9/diagnose.py:observe,explain`
uses `tools/graph_origami/observer/terms.cpp:observe_tile` at the sealed
revision and `tools/graph_origami/decompose.py:binding`. Recheck every input
hash, scalar stock/traffic cycle result and traffic observation before
decomposing the tie. `graph/gfx1201-9/terms.jsonl` maps each contrast to
unchanged MALL and DRAM service cycles, or a change hidden by the L2 maximum.
Across 224 strict/on prices, **113** have changed lower-level times hidden
by L2; **111** have equal service times (including 18 controls). The 100
changed concentration cases divide 98 and 2 respectively. This explains a
property of the model; no inference that L2 actually dominates these GPUs.
These diagnostics do not choose a replacement model, arm, or subgroup.

**S2 distinction: not a missing gfx1201 constant.** The strided phase
parameters are nonzero: MALL excess 0.2877755 and DRAM excess 0.1342478,
4,096-byte period and 128-byte bins (`graph/origami/constants-ext.json:address_phase`,
`graph/edits/codex-origami-ext-strided.json:identification`). They are
microbenchmark proxies, not a decoded channel map. The primary native
switch multiplies lower-level service by `1 + concentration * excess`,
then takes the maximum with L2. When L2 wins it does not transmit *any*
change in that service to the time estimate. This is a limitation of the
current path, not proof of zero mechanism cost. Nor does **every** switch
tie: the `camping`-only ablation uses stock hit rates and moves 4 strict/on
prices; `traffic` uses panel-trace hit rates and moves none. See
`tools/graph_origami/extensions.py:SWITCHES` and the native functions above.

**Context, not pooled.** For comparison I filtered `su0.edit` in `labels`
in `00776d4e9d5:polymorphic-tensile/graph/perfwave9/dp-{A,B}-pairs.jsonl`:
410 distinct gfx942 UIDs, median and linear p90 of `abs(observed)` 0.670%
and 1.857%, 111/410 resolved. `uso1.edit` refers to the same pairs; do not
double-count. This reproduces `690a1c4f1fb:polymorphic-tensile/notes/claude-steer-9.md`
§S4.2. These are unitless within-machine edits on a **different** panel and
protocol, not cross-machine timing ratios or evidence isolating architecture.

### Reproduction

From `polymorphic-tensile/`, scores and tests consume committed bytes only.
`tools/gfx1201_9/score.py:audit,replay` verifies chronological membership,
the protocol and chunk hashes, reconstructs the byte-exact child output and
rechecks its digest and gates. Default commands compare rather than overwrite.
In a second arithmetic check I inverted the slot rotations, formed geometric
means directly in time units and recomputed all 1,300 log ratios and floors
from `G/receipts.jsonl:event_us`. They agree with `G/measurements.jsonl:deltas`
to 1e-13; all 224 raw local logs match `receipts.jsonl:transcript`.

```bash
export PYTHONPATH=tools:tools/demand
python3 -B -m unittest gfx1201_9.test_protocol
python3 -B -m gfx1201_9.score --prefix 24
python3 -B -m gfx1201_9.score --prefix 120
python3 -B -m gfx1201_9.score
python3 -B -m gfx1201_9.record
```

For byte-identical acquisition sources use `d07377dd89f`, not the later
merge of the graphfix9 smoke/closure changes and import-only cleanup. The
seal is immutable; `score.py:audit` checks its source hashes against that
commit, not a moving branch. After the merge the CPU forecasts, observer
terms, transcript hashes, scores and measured graph edit replay unchanged.

For CPU provenance use the sealed worktree state for the relevant step,
the phase-8 release at `~/pt-build/gfx1201/release` and a fresh data directory
for generated objects. `screen` uses the published historical index snapshot
by default. `--archive` additionally checks the private log sets. The native
build uses the **full** commit ID, not a floating branch.

```bash
data=$HOME/pt-data/codex-gfx1201-9
python3 -B -m gfx1201_9.panel
python3 -B -m gfx1201_9.screen
tools/gfx1201_9/remap.sh "$data/pack"
HIP_VISIBLE_DEVICES=-1 tools/graph_origami/build.sh "$data/native" "$(git rev-parse 17645748406)"
HIP_VISIBLE_DEVICES=-1 PYTHONPATH="$PYTHONPATH:$data/native/py" python3 -B -m gfx1201_9.predict
tools/gfx1201_9/diagnose.sh
```

The launch commands, recorded for provenance **not** to repeat the held-out
test, were `tools/gfx1201_9/build.sh`, `python3 -B -m gfx1201_9.worker pilot
r000 r001 r016 r019 r027 r049 r115 r119 r152`, then the tail hardening and
rebuild, `worker seal`, commit and push, and `worker run --batch 12` with
stop points at 24 and 120. The S2 steering hash change also stopped the
worker **between** chunks after 156; it resumed unchanged with the next
ID, no repeat or price change. `worker.py:locked` refuses a changed binary,
source manifest, prices, order or missing lock. There is no timing cache
or rerun on a different incumbent.

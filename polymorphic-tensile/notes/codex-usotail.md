# Can L2 request imbalance price the same kernel's USO1 clamp?

Paths are relative to `polymorphic-tensile/` except `TL/` =
`projects/hipblaslt/tensilelite/` and `O/` = `shared/origami/`.

## Verdict — graph-predict-6, item 2

| Question | Result | Receipts |
|---|---|---|
| Does USO1 preserve duplicate rows and columns? | **Observed, promoted as scoped evidence**, not a guarantee. In particular 40/40 gfx942 FP16 TT and 6/6 gfx1201 FP16 TN passed both axes. OFF on the 40 N-driven TT bodies failed rows 0/40 and columns 36/40. | `graph/edits/codex-usotail-determinism.json:facts`, U0, U8, U17 |
| Can we price USO1 → TIME on MI300X? | **Unpriced: mechanism inputs unidentified.** 1,432 of 7,680 channel-label checks failed a zero-error requirement. No GEMM timing on the eight probe or 32 panel bodies. No held-out skill estimate. | `graph/edits/codex-usotail-channel-result.json`, U15–16 |
| Local same-body OFF → USO1 replication | **+6.62%** median time on six gfx1201 keys, descriptive. Five resolved slowdowns, four magnitudes resolved; stock, ext and zero tie on median absolute log error. | `graph/origami/usotail/local-score.json`, U9–10 |

Steering T13 accepted the stop; independent review R17–18 reproduced the
rejection. No retuning, kernel substitution or product change.

## U0. What the bitwise evidence establishes (December 17, 2026)

**Verified graph edit.** `graph/graph-v2.json:clamp:USO1->StaggerU`,
`clamp:USO1->StaggerUMapping` and `clamp:USO1->strideShift` remove
the workgroup-dependent K start (`TL/src/ContractionSolution.cpp:calculateAutoStaggerU`).
Append **observed**, not universal, edges from USO1 to row and column
equivalence. Do not change the structural edges or infer a time price.

**Replayed measurements, not new runs.** In `graph/edits/codex-usotail-determinism.json`
the support is exactly `facts.<label>.cases`.
Each row names the UID, release index, symbol and body hashes, shape key,
and receipt source, zero-based attempt ordinal and SHA256. `evidence`
binds the source labels to file paths, hashes and commits on the research
base. Counts are cases, not independent trials. Control means OFF on the
same workload, not bitwise comparison of the two modes' output matrices.

| Label, TN inputs | Planned | USO1 clean on both axes | OFF fails either | Not certified |
|---|---:|---:|---:|---:|
| A6 gfx942 FP16 g=1 | 111 | 111 | 84 (all active) | 0 |
| K1 gfx942 BF16 g=1 | 8 | 8 | 4 | 0 |
| K8 gfx942 BF16 g=1 | 19 | 10 | 3 | 9 transport losses |
| B-gfx942 BF16 g=1 and g=2/4 | 25 | 21 (17/4 split) | not tested | 4 |
| B-gfx1201 BF16 g=1 and g=2/4 | 35 | 33 (27/6 split) | not tested | 2 |

`tools/usotail/facts.py:static,split_gates` checks the original plan,
packet and all-element gates via `tools/codex_review_demand6.py:gates`,
`tools/codex_review_kprobe6.py:probe,decode`, `tools/codex_review_kpanel6.py:gates,measurement`
and `tools/codex_review_split6.py:staged,scheduled,products,confirm_packets`.
K8's gate must reproduce on its acquisition. A6 has 91 active and 20 inactive
(`graph/edits/codex-demand-gate.json:bitwise`). B sets USO1 in **both**
arms (`tools/splitx/probe.cpp:269,327,424`): 21 and 29 distinct UIDs,
respectively, each case checked twice per axis and arm (168 and 264 checks).
This neither tests OFF vs USO1 at g>1 nor proves equality across reductions.
Duplicate-axis equality is not run-to-run randomness or a guarantee on
new kernels, inputs or shapes. Timing support is a different denominator.

CPU replay from repository root, with the phase-five branches fetched:

```sh
export PYTHONPATH=polymorphic-tensile/tools
python3 -B -m usotail.facts
python3 -B -m unittest usotail.test_facts
```

## U1. Proposed support for steering — no acquisition requested yet

**Prior evidence.** Both exposed tails have K=2048, DU=128, PGR=2, N-driven
stagger, and GSU1 (`graph/origami/demand/panel.json:rows,kernels`, UIDs
`0uR2vpkkPu6W`, `0uR2vpkb3wuN`; `notes/codex-demand.md:A9`). Neither
outcome enters a price. The gfx942 FP16 TN GridBased file explicitly sets
StaggerU=0 on the solution overrides, unlike the TT file (both under
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased/`,
`aquavanjaram_Cijk_Alik_{Bljk,Bjlk}_HHS_BH_Bias_HAS_SAV_UserArgs.yaml:Solutions`).

**Proposed, not timed.** Use active FP16 **TT** GridBased shipped keys on
gfx942, K=2048, same N-driven request, DU=128 where possible. Require the
actual OFF winner and GSU1 at those keys, not a forced split or a new
assignment. This changes B layout relative to A; it tests a hypothesis,
not reproduction of either exposed tail. Local replication on gfx1201
uses its active TN GridBased keys and the same K/DU class, descriptively.
No transplant of an MI300X rate to RDNA. Review-7 R1: reject all K1/K5
plans and aliases and B20 groups as well as ledger 5, including refused or
unmeasured cases. Separate the counter cohort by macro, identity, problem
and compiled text. Capture max/mean TCC read and request counts on the
bare MI300X; use both bare and scheduled lanes for prospective testing.
Whole-dispatch imbalance may miss **transient** concentration. A new
time edge is a hypothesis, not a deployment rule or a recovery patch.

## U2. Locked cohorts and design request (CPU only)

`T/` below means `tools/usotail/`; `G/` means `graph/origami/usotail/`.
Request design approval for the following sets. **Not** a timing or
counter request yet. `graph/edits/codex-usotail-{gfx942,gfx1201}.json:evidence`
pins each plan. The FP16 TT primary is a regime transfer, **not** the
exposed TN tail, a fresh estimate on A, or evidence for all FP16.

| Plan | Keys, UIDs, symbols and bodies (one each) | K/DU=16 | K/DU=32 | Location |
|---|---:|---:|---:|---|
| `G/probe.json` | 8 | 4 | 4 | bare MI300X, counters only |
| `G/panel.json` | 32 | 8 | 24 | 16 bare + 16 scheduled MI300X |
| `G/local.json` | 6 | 5 | 1 | gfx1201 timing only, descriptive |

**Checked before dispatch.** `T/device.sh` scoped an unmodified GridBased
TT logic file to the gfx942 release build, not a reconstruction of the
full product's selector. `T/registry.py:release,object_table` joins **all**
285,772 TT keys and 9,699 local TN keys by ExactLogic → serialized index
→ solution UID and inverse → ELF symbol, ABI and text. `G/*:release`
identifies the source logic relative to the `asm_full` directory in U1,
the images and host digests. `T/build.sh` builds the same `frame.cpp`
from `tools/graph_origami/fresh_probe.cpp` and `T/frame.patch` separately
for each platform. The first local `ldd -r` found unresolved rocRoller
symbols with the system library. Using the pinned build's own rocRoller
resolves them; `G/local.json:release.libraries`. No device execution.

**Exposure and sampling.** Review-7 R1 #1–2 and R2 #4–5. `T/registry.py:ledger,expand_release`
joins both tiers of ledger 5, the independent prior-release expansion
(`tools/codex_review_kstart6.py:expanded,exclusions`, re-derived with
`--audit`), both full K plans including the nine losses, and B20
`graph/splitx/aliases.json:panels.*.groups`. A prior UID, symbol, body or
local index also blocks its aliases and their typed macros in the actual
release. Cross-build gfx942 ordinal equality is not identity. All three
`G/*-candidates.json` lists separately pass the ledger's `admit` check
(`T/register.py:documents`). R2's B local correction: the 33 accepted
gates span 29 UIDs but only 26 texts, not 33 independent replications.

`T/registry.py:candidate` restricts to active, budgeted, supported K=2048
keys. `T/register.py:nearest,cohorts,selection,validate` takes the minimum
Manhattan distance to (2048,2048) per body with DU 128 or 64, ties by
hashed ID. Use **all** six surviving local texts. Per primary DU, order
macro groups by increasing body count then nearest key. Take one from
each of the first four groups for the counter probe; reserve **all** their
aliases and macros. Take up to 24 remaining bodies in hashed order for the
panel, alternating lanes within DU. No transferred sizes, price-based
selection, fallback for a refused row, or extra chance at a primary test.

**Graph closure and CPU A/B.** No kernel assembly edit: one compiled
function per pair. The CPU comparison is of the two registered normalized
argument images (`T/frame.py:packet_args`, `G/*:rows[].launch[-2:]`).
Only high bits of word 1 differ. TT's 1,092 solution overrides have
auto-GSU: require >152 groups, so `floor(304/groups) <= 1` and default g=1
(`TL/src/ContractionSolution.cpp:calculateAutoGSU`). Do **not** set GSU.
Require that same actual low word, grid, WGM and XCC and all other argument
bytes at the gate. `rows[].placement` records the driver, shift, distinct
K offsets, WGM and XCC. The two prior A bodies have eight starts and
shifts **0 and 1**; TT here has shift 0, requested SU16, XCC8 instead of
XCC1. K/DU is matched, not the whole placement. Local is M-driven. There
is no non-power-of-two negative control here: no test of necessity.

Replay the three registrations with the releases present:

```sh
export PYTHONPATH=polymorphic-tensile/tools
python3 -B -m usotail.registry gfx1201 --audit
python3 -B -m usotail.register gfx1201
python3 -B -m usotail.register gfx942
```

## U3. Pre-device predictions and proposed decision rules

**Prospective.** Freeze `G/local-pre.json` and `G/probe-pre.json` and
their `graph/edits/codex-usotail-*-pre.json` projections before gates.
`T/model.py:forecast,estimate` closes the USO1 edit and subtracts the
**same** incumbent's analytical prices. `tools/graph_origami/backend.py:binding,native`
and `extensions.py:resolved_launch,options` at the pinned trees, no NN or
selector. Stock predicts zero change throughout. Existing extensions
predict zero except local index 10635 (+7.844816% time). This is not a
measured result. Recompute with `python3 -B -m usotail.model local` and
`probe`, adding the analytical build's `py` directory to `PYTHONPATH`.
No held-out prices until the coefficient is frozen.

**Hypothesis, not evidence.** Clamping stagger increases collisions among
workgroups' K starts. For `T/model.py:concentration`, sum squared shares
of the driver positions (M or N tiles) at each start. The change H is
1 minus OFF concentration. This is a spatial statistic, not a claim that
those workgroups are concurrent. Hypothesize positive log change in L2
read max/mean and, secondarily, tag requests max/mean. For each counter
dispatch B = 128 × peak / total, for the 16 × 8 TCC organization in
`notes/codex-demand.md:A2c` (`T/balance.yaml`, `TCC_READ_sum`, `TCC_REQ_sum`;
`G/../demand/counters.txt:351`). Peak and sum must be positive integers,
peak ≤ sum ≤ 128 × peak. Check grid × waves and compute totals, not just
ratios. Whole-dispatch imbalance cannot identify transient contention.

**One candidate price.** On the separate eight-body bare probe only,
10 ABBA/BAAB blocks, last of 3 dispatches in each slot, compute
`median_blocks(mean_on(log B) - mean_off(log B)) / H` per UID, then
median across UIDs, READ only, as signed coefficient r. No intercept,
clipping, fitted time, evaluation data, post hoc choice of counter, or
use of profiler durations. Report paired UID percentile 95% CI; only
claim evidence of increased concentration if its lower bound exceeds
zero. Require at least two complete UIDs of **each** DU to transfer a
point estimate; otherwise refuse pricing. No resampling of a rejected
body. Candidate graph edge: USO1 → loss H → read imbalance → effective
L2 bandwidth divided by exp(rH) in the after arm only → Origami TIME
(`O/src/origami/gemm.cpp:2099`, `T/model.py:forecast`). No other roof
change, no direct exponentiation of end-to-end latency. A computed price
is not an accepted edge. A zero response, negative coefficient or CI
crossing zero is informative; do not change the law to force a signal.

**Single comparison.** Held-out endpoint = median absolute natural log
time-ratio error for balance minus that for zero, paired complete UIDs,
20,000 bootstrap draws, seed 94206, two-sided percentile 95% interval.
Require upper bound below zero to claim a beat. Also report stock and
ext, signed errors, rank, coverage, observed sample SD, signs for
|observed| > floor, within-floor magnitudes for |observed| > 2 floors,
and per-DU / lane diagnostics. `tools/graph_origami/extended_score.py:floor_and_delta`
on ten mirrored blocks uses max of the two median same-arm relative
gaps. One problem per UID here; report both. Local scores descriptive,
stock and ext only. No clock, noise or outcome pruning. Require complete
locked validation, immutable bindings, no partial repeats; prelaunch
busy only permits deferral. Review-7 R3 #7 fixed before any device work:
`T/frame.py:bound_launch,parse_frame` and `T/test_frame.py` reject the
zero-arm reproducer and any non-pair; use the rebuilt launch at ingress.

**Steering request.** Approve design `619fe78f46de7df8c31a0ea47af153370443c562`
and advise on U3. Separate acquisition pins will follow. No GPU work yet.

## U3a. T0 response and natural untimed gate transport

**Steering T0, 12:16:03 UTC.** `panel` permits the U2 natural keys
only. No counters, padded launches or timing. U0 accepted as scoped;
additive ingestion pending. **Withdraw U3's whole-dispatch rate as a
candidate** before any data: it cannot distinguish a transient imbalance
whose integrated count is identical. Keep the stock and ext forecasts.
Register a new 2×2 design and mechanism before counter or time acquisition.

**Checked.** Ledger 6 SHA256
`918d7ca3d7fe882b29ee4d1af05832c091ccc0d086a4a03a7d2035dcba0780cc`.
`T/exposure.py:document` reruns the steering auditor's `admit` (revision
`d9871fcac46`) for every setup. `G/ledger6.json:sets` records zero
violations and zero soft hits for all 46 identities. The independent
release join is in U2. `T/acquire.py:setup,session,checked` binds the
gate-only driver separately from the approved design; `T/worker.py:bound`
permits only the registered `gate` argument. Reuse the kstart two-clock
handshake (`tools/kstart/acquire.py:exchange`); compare approvals on the
workstation clock only. Detached transport, scheduler on the scheduled
lane. Under `orchestration/gpu-lock.sh`, `tools/splitx/collect.py:idle`
uses SMI plus the device and workload checks, `T/worker.py:attempt` waits
a second and rechecks before launch and after teardown. Local one case
per lock; permit only the exact local runtime diagnostic already defined
in `tools/splitx/protocol.py:WARNING`. No refused row contributes validation.

## U4. Natural probe gates and local closure amendment request

**Measured, no timing.** `T/acquire.py:run` at `eee1d016724`, `probe-gate`
bare, one then seven. All eight natural FP16 TT bodies passed both USO1
axes and actual default g=1, with **zero** OFF row differences and
**nonzero** OFF column differences on all eight. `G/probe-gate-raw.json:attempts[0:8]`
on MI300X, HIP 70226015. `T/natural.py:checked,positive_clocks` is the
required ingress on the raw pin: R4 #9 adds a strict positive clock check
to the immutable collector's existing device model continuity. These are
idle clocks, not achieved frequencies. T1 and its time correction noted;
U0 will use additive provenance. R4 #10: require a predicted change of
address spread on each pair before interpreting a padding interaction.

**Local refusal, not validation.** First `local-gate` (index 10484)
on gfx1201, HIP 70226015, failed **before the first PICK line** with
`REJECT hipBLASLt status`; a 103-signal teardown diagnostic also fails
the successful-exit allowlist. `G/local-prepick.json:record,diagnostic`,
`T/natural.py:verify_refusal`. The driver cannot identify which library
call failed. No usable kernel identity, gate, timing or counter; stopped
before the other five. SMI unavailable, dxg and workload checks passed.

**Hypothesis.** Only the six pinned images were present. Local lazy
dispatch can traverse other sublibraries: e.g. the gfx1201 CU32 TN
Half bias RangeMatching sublibrary (43 entries, not the 9,699-key
GridBased one) precedes the processor-only row in the release. See
`G/local-release.json:images`, `T/registry.py:release`, the serialized
`TensileLibrary_lazy_gfx1201.dat.zlib:library.rows` and
`TensileLibrary_HH_HH_Bias_UA_Type_HH_HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_CU32_gfx1201.dat.zlib:library.rows`.
Missing lazy dependencies are plausible, not established.

**Request `panel` approval on this U4 commit** for `T/fullgate.py`,
the same six natural keys including the pre-PICK refusal, one untimed
gate each with all 309 files of the original local release staged. Same
frame, bindings, libraries and six image hashes; nothing rebuilt or
reassigned. An actual different OFF winner is a refusal. No change to
either remote cohort. The old refusal is permanent, not a data point.
Until approved, no more local launches. This is **not** a timing request.

## U5. Canonical determinism provenance (T1)

**Verified.** `tools/graph_core.py:uso1_observation,build_graph` checks
the U0 receipt digest and attaches the scoped observation to the three
USO1 clamps and `breaks:row`, `breaks:col` in `graph/graph-v2.json`.
The latter record what was observed **after** the clamp, not that every
unclamped input fails. No new ids, topology, predicates or time prices.
`T/overlay.py:validate` strips only these five facts and checks equality
to the original graph. The additions ledger and its pin therefore need
no edits. `tools/graph_viz/rebuild.sh --no-browser -o <private-output>`
passed, including `tools/graph_viz/additions.py --check` and 21 viewer
tests. The build emits existing unclosed-file warnings. No browser test.

At U3 one could replay `usotail.model` on the original graph bytes. On
the augmented graph use `PYTHONPATH=tools:tools/demand:$BUILD/py python3
-B -m usotail.overlay` from `polymorphic-tensile/` instead. All 14 price
traces reproduce exactly with the additional provenance. R5 #11:
`T/natural.py:refusal(False)` now verifies U4's pinned diagnostic and
manifest offline, including the six-file subset. `T/test_gate.py:test_offline`
runs with no local release path. Physical file checks remain mandatory
in `T/worker.py:runtime` for execution.

## U6. Local natural result (T2)

**Measured, not timed.** T2 approved U4 at 12:26:32 UTC for the same
six natural keys on the full release, one device gate each. The earlier
10484 pre-PICK failure remains in `G/local-prepick.json`. With the full
release 10484 picked cleanly. This supports a missing dependency without
identifying which file. No replacement pick. All six OFF picks, argument
pairs and grids matched. USO1 duplicate rows and columns passed on **6/6**;
OFF rows differed **4/6**, columns **0/6**. The M-driven direction differs
from the TT probe. `G/local-full-raw.json:attempts[0:6]`, gfx1201, HIP
70226015. After three completed gates there was one busy check at 10635,
`G/local-busy.json:end` (no launch, output or status); deferred until
idle, not a validation failure and not an extra launch. SMI unavailable;
dxg and workload checks under the lock. No timings or counters.

`T/fullgate.py:controller` ran `local-full 221454f1dc9b9f2f7302ba94b6413e500f9a9c0e
run local 1` per window. `PYTHONPATH=tools:tools/demand python3 -B -m
usotail.local RAW_SHA` checks all six from Git, including the deferral,
T2 authorization, launch pins and prior refusal. Physical images are
required only on the acquisition side. Local gates have no SMI clock
readings; the positive device property comes from `T/frame.py:parse_frame`.

## U7. Local natural timing registration (T3)

**Request `acquisition` approval at this commit.** Only the six U6
natural keys. T3 supersedes the ordering in T2. No profiler, padded or
MI300X dispatch. Once timed these six are **exposed**, never a test of
the later USO1 → TIME price or a source of constants. This is a
descriptive replication of U3's stock, ext and zero forecasts at
`5d4b390595b`. Outcome-independent order: `G/local.json:rows`.

`T/hot.py:inputs,price,setup,bound` joins U4 release, U6 validated
packets and prior signatures and the complete UID/index/price vector,
not just a forecast digest (R6 #12). `T/frame.patch:timeBlocks` on
the identical hot packet, no host selection in the measured interval:
10 blocks, even OFF/ON/ON/OFF, odd ON/OFF/OFF/ON. Each slot warms
4 replays and times `rows[].launch[9]` replays with HIP events (128,
94, 128, 128, 128, 5 in key order); record normalized enqueue cost too.
Delta = 100 × (median of the 10 ON/OFF ratios of within-block two-slot
means − 1). Floor = larger of the two arms' median absolute mirror
differences divided by the respective pair mean, in percent. SD =
sample SD of ratios × 100, not standard error. Use U3's paired UID
analysis and floor rules, **descriptive only**.

`T/hot.py:execute,matched,validate` uses one key per lock, the same
idle checks and runtime hashes as U6, and requires revalidation and
matching **full** untimed summaries (including counts, packet images,
device, synchronizers and all hashes). Reject failed idle checks,
interference, unexpected stderr, absent or altered validation, incomplete
repeats, wrong approvals or changed pins. Stop on any launch failure.
Only documented **prelaunch** busy can be deferred until idle, never
repeat a launch; retain every refusal and the U4 pre-PICK record. No
case removed on floor, speed, enqueue ratio or noise. Publish raw before
scoring. `T/test_hot.py` exercises malformed prices, gate and slot failures.

## U8. Which axis did OFF fail? (T3)

**Ingested.** `T/facts.py:natural_scopes,document` and the second
`tools/graph_core.py:uso1_observation` pin add `facts.U4` and `facts.U6`
to `graph/edits/codex-usotail-determinism.json` and the same five edges.
The supported TT/N-driven OFF cases failed **columns 8/8, rows 0/8**;
the TN/M-driven local ones failed **rows 4/6, columns 0/6**. USO1
clean on both axes in all 14. Layout, driver, inputs and architecture
differ together, so these scopes do not isolate the cause. U6 explicitly
lists the pre-PICK refusal and busy deferral as non-observations. The B
OFF axis counts are null, not zero. Every original U0 field of `facts`
and `evidence` is preserved (`T/overlay.py:validate`). The updated replay
uses `PYTHONPATH=tools:tools/demand python3 -B -m usotail.facts` here.
Graph rebuild, 21 viewer tests, six fact/gate tests and the 14-price
replay passed again. No gate, closure, topology or price changes.

**Scheduled transport finding.** The first Slurm worker refused before
`READY`, so no case or clock handshake began. The required ordinal check
in `tools/kstart/worker.py:locks` does not cover a remapped allocation.
In an independent CPU preflight the scheduler assigned physical 1 and
set visible ordinal 0, SMI reported just card 0, and the installed HIP
digest differed from the bare lane's. A runtime and device-binding
amendment is needed; no silent lane changes or selector changes.

## U9. Local raw publication (T4, before scoring)

**Acquired.** `acquisition c9a6d5478c46bdb0ef32864b80fbff6bf3c9b00a`,
issued 12:36:58 UTC. `T/hot.py:controller` with `local-hot` and this pin,
`run local 1` per window, then `publish`. Six out of six complete with
matching U6 natural gates, 40 slots each. Raw `G/local-hot-raw.json:attempts`.
No extra or repeated launch. The U4 10484 pre-PICK failure and the U6
10635 prelaunch deferral are retained, neither a timing. All six keys
now **exposed**. No timing statistic has entered a price or a panel
decision. T4 and R8 #15: U8 explicitly documents the driver/architecture
confound. No causal layout attribution.

## U10. Local result, then lane amendment (T5)

**Descriptive only.** On U9 raw `f7e597ac1cc`, `T/score.py:observe,metrics,descriptive`
gives `G/local-score.json:rows[0:6],summary` and
`graph/edits/codex-usotail-local-result.json`. Median paired time
change **+6.62%**. Five signs and four magnitudes resolved under U7.
Only ext predicts any sign, correct for 10635; 0/4 within one floor
for every method. The three median absolute log errors **tie** at
0.064064 (one problem per UID); ext minus zero 0 [−0.040964, 0].
Spearman 0.655 for ext, undefined for constant stock and zero. This
does not test a future L2 term. U4's earlier 10484 pre-PICK failure and
U6's 10635 busy check remain non-observations, not removed timings.

| Index | Event OFF/ON µs | Enqueue OFF/ON µs | Δ% | SD pp | Floor % | Sign |
|---:|---:|---:|---:|---:|---:|---|
| 10484 | 9.664/9.630 | .674/.703 | +0.715 | 3.275 | 2.240 | not resolved |
| 10547 | 15.341/15.461 | .691/.676 | +0.843 | 1.871 | .774 | slower |
| 10641 | 11.706/12.624 | .809/.845 | +7.239 | 16.229 | 2.457 | slower |
| 10635 | 11.026/12.776 | .603/.593 | +17.049 | 4.937 | 1.721 | slower |
| 10486 | 10.053/10.919 | .657/.650 | +9.232 | 1.373 | 1.254 | slower |
| 10617 | 138.531/146.220 | .681/.672 | +5.997 | 1.109 | 1.781 | slower |

These are marginal slot-pair medians. Δ uses the **median of paired
ratios**, not the ratio of the first two columns; the 10484 signs can
therefore differ. The 10641 SD is large; no outlier deletion. Replay:
`PYTHONPATH=tools:tools/demand python3 -B -m usotail.score`.

**Lane amendment before dispatch.** T5 closes Slurm; I will not retry
there. `G/remainder.json:rows` is exactly the 16 originally scheduled
U2 identities, changing only lane to bare; no case opened under Slurm.
The first 16 bare receipts stay at U3a, not relaunched. Use existing T0
`panel` authorization per T5. All remaining remote gates, counters and
times use the **same bare runtime** SHA256
`36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d`.
`T/service.py:resource,available,attempt` locks GPU 1, not splitcost's
default 0 (`tools/splitx/collect.py:device`), in addition to the shared
locks. On card 1 check SMI use and memory plus its own KFD queues and
VRAM via bus → render minor → GPU id. A single-device mask and
`T/attest.patch` require the process to see **one GPU** with that same
bus. Bus addresses are never published. `T/bare.py:controller,validate`
rejects an unconfirmed launch. This changes only the harness, not the
GEMM or the prespecified problems. Gate approval is not timing approval.

## U11. Natural held-out gates, still no remote outcome times

**Measured.** `G/panel-gate-raw.json:{initial,remainder}.attempts`:
16 + 16 accepted on bare MI300X, HIP 70226015. Both USO1 axes clean
on **32/32**; OFF columns differ in **13 + 15 = 28**, rows **0 + 0**.
No time, profiler, retuning, replacement or gate-based resampling.
The first half ran under `T/acquire.py:run` at U3a, the remaining
1/7/8 cases under `T/bare.py:controller` at `9d9b5f0e233` with the
same library and T0 permission, T5 lane amendment and new count/bus
assertion. All 32 observations lack an alternative layout at this
point. The Slurm pre-READY incident is not a gate. For offline replay
`PYTHONPATH=tools:tools/demand python3 -B -m usotail.bare remainder
9d9b5f0e233d90cbd49eca77b170db60cf48826f check RAW_SHA` verifies both
sets, including `T/natural.py:positive_clocks` and T5's assignment.

**CPU preparation.** `T/dual.patch` from the same `fresh_probe.cpp`
adds one explicit pad argument to the host harness, pitch-aware input
allocation and identical logical values with NaN padding. No GEMM code
change or padded launch yet. The private build produced source SHA256
`c3cc500eb763a822f0fea157e362e604f828bc0a9176419e09bdac2b4b2dda9e`.

## U12. Register the address law and independent channel reader

**T6–T8, review R11–13 #20–21,23, before any counter.** No public
address function verified. The 128 B line default in
`O/src/origami/hardware.cpp:get_default_cache_line_bytes` is **not** a
mapping specification. A kernel-independent measurement must therefore
precede even the padded gates: which bodies are eligible depends on
the map. Request **both `probe` and `acquisition` on this commit for
`G/reader.json` only**. No timed dispatch, GEMM, other device or pad
under that permission. Register and request those separately.

**Reader prediction and falsifier.** In `T/reader.cpp:usotail_map,main`
one wave per group, 304 groups, 512 serial vector loads of the *same*
dword. Predicted: one dominant TCC per XCD for both READ and REQ.
Compare relative channel numbers, not absolute physical addresses.
Two simultaneously allocated pools, 256 MiB aligned origins. For
each: offset zero, strides 2^2 through 2^27 bytes, all 325 two-bit
offsets and 128 fixed pseudorandom offsets (`T/reader.py:offsets`),
960 dispatches total. Require each returned sum in every group.
`T/reader.cpp:selectCounters,receive` uses the ROCprofiler SDK callback
API directly to retain *every* XCC and TCC instance, not the CLI
reductions. Two TCC events only (`G/../demand/counters.txt:351,353`).
`T/reader.py:execute,validate,decode` binds runtime, SDK, definitions,
binary, sources, clocks, single-device attestation, output, dispatch
sequence and compressed counter file under the U10 locks. All remote
transports detached. No approval inferred from T0. Built on CPU using
the usage line in the source; device-only assembly SHA256
`643e74638f8dd602433406d537289ca98965ba2f63bcb1ff75f9e1ed5e66f981`
shows `global_load_dword ... sc0 sc1` then `s_waitcnt vmcnt(0)`.

`T/channel.py:recover`: require ≥90% share on a single instance in
**each** metric, XCD and dispatch, with identical peak for both metrics.
Use only region 0, XCD 0's first 27 offsets to extract XOR masks (peak
at single-bit address XOR peak at zero). Require exact prediction up to
one XOR origin per region/XCD for **all** samples, all 16 labels and
no sub-64-byte selection. This tests an effective address map, not a
general spec or proof about page translation. Failure means unidentified;
no interpolation or refit on the GEMMs.

**Registered graph path and assumption.** `T/address.py:tile,placement`
uses the *static* 8-XCC permutation, identity on the final grid%8
ranks, then positive WGM (`TL/tensilelite/Components/WorkGroupMappingAlgos.py:wgmXCC:298–341,DefaultWGM`),
not the balanced tail in `O/src/origami/gemm_extensions.cpp:remap_rank`.
Keep Origami stock and ext controls unchanged. Assume round-robin XCD
assignment of the raw ranks, one concurrent round (grid ≤304, ≤38 per
XCD), not observed scheduling. Within XCD count a logical 64 B sector
per A or B read, **including duplicates across WGs**, one DU chunk
starting at the packet's resolved N stagger or zero. Clip partial tiles
at M and N, require full vectors and sectors. A origin 0 and B origin
128 MiB in one 256 MiB-aligned address interval for every new harness
launch. These shares do not model all prefetch, coalescing or hits.
Assume synchronized phases persist throughout the L2-bound portion.

For channel shares p, service multiplier L = max over XCD of 16 max p
(equal-rate parallel channel makespan); 16 Σp² descriptive only.
USO1 → clamp → lost K-start spread → alias load → divide **after** L2
bandwidth by L_on/L_off → same-incumbent Origami difference, no other
change (`T/price.py:predict`, `T/service.cpp:price`,
`O/src/origami/gemm.cpp:2100–2143`). Report binding and slack as well
as TIME. Do not turn counters into coefficients or claim predicted
skill without the held-out test.

**Pad rule fixed before the reader.** Add 64 elements to K. Add 64 to N,
except add 128 if N ≡ 64 mod 128 to preserve an odd whole-line stride.
This is a single vector-aligned intervention, not a search. Per
`T/address.py:interaction`, qualify only if both log(L_on,natural /
L_on,padded) and log(L_on/L_off)_natural − log(L_on/L_off)_padded are
at least **log(1.05)** (a prospective 5% load contrast, not fitted).
The second is the sign and scale tested with log contention. Fewer than
two qualifying probe bodies: interaction **not identifiable**, not null.
No such filter on the 32 natural held-out keys. No calibration or
architecture attribution from local data (R10 #19). CPU tests:
`PYTHONPATH=tools:tools/demand python3 -B -m unittest usotail.test_channel`.

## U13. Reader tags corrected before dispatch; new permission requested

**T9–11.** `G/reader-permit.json:approval` records the two **unused** lines for
`ca9d2c3001b54575bb6f8807465a4ac5882d2648` at 12:59:21 UTC, separate
hashes, check at 13:00:03.739796 UTC and inputs. **No launch. T11
supersedes these lines.** Review R15 #25 correctly found that U12's
uint32 tag aliases offsets differing in bits 25–27. Request `probe`
and `acquisition` again for **`G/tagged.json` only**. Same experiment;
`T/reader.cpp:main` now writes a unique 1-based dispatch tag. Each of
304 returned sums must equal 512 × ordinal (512 to 491520 without
wrap). `T/reader.py:outputs` independently checks the sequence;
`T/test_channel.py:test_tagged` passes. CPU ISA comparison: unrolled
scalar, vector and global instructions have the same SHA256 in both
builds (`a55156f993860fa71ac7ec0a97a9693e73be33459f86f8394ba238716ba5e7e8`);
device-only assembly differs in the generated HIP compilation ID.

`T/ticket.py:controller` uses the unchanged approved worker and exact
bound request; validates the permit, host frame, clocks and receipt hash
without reading the counter payload. Publish that envelope, then decode
from Git, not from mutable scratch. If the map fails stop the price path.
T9's static tail and partial tile clipping were registered in U12.

**CPU only, no GEMM authorization.** `T/pair.patch` replaces U11's
provisional `dual.patch` for future runs. It binds fixed phases,
the U12 pitch rule and the same logical inputs. Source SHA256
`5ea596d16d541fa08a4841f799922b7d04ce593855586261198fe0f084706202`.
`T/price.py:roof` exports memory-roof slack (max of MALL and DRAM minus
L2 cycles, negative if L2 wins), loop and prologue diagnostics. A 2×
synthetic service multiplier preserves the U3 ext responses on all eight
probe inputs. This is a code check, not a predicted multiplier.

**R15 #24, T11.** The sole law is the U12 **relative** one. Assume
OFF's concentration is already in ext's bandwidth; keep OFF at ext
and predict the incremental service change in ON only. Not equivalent
to scaling both absolute loads when roofs switch. For a slowdown
multiplier with nonbinding L2 after the change, the increment is zero,
not necessarily the ext edit delta. Check `T/price.py:roof` on each
side of the change; the reverse transition could release a previously
binding roof. No fitted variant or model choice.

## U14. Publish the valid ticket before acquisition

T12 authorizes only U13 `f3f0086ffe6d62b6e04576328a3266cfc38f5f80`,
both lines issued 13:02:16 UTC. `G/tagged-permit.json:approval` carries
the checked timestamp, exact lines and hashes; `inputs` binds the
worker, tag and decode rules. CPU replay: 15 tests pass. Use
`T/ticket.py:controller` with `tagged-map`, one detached bare reader,
pre/post SMI and KFD, and two clocks. Publish before decoding. No
natural or padded GEMM, fit, substitution or timing under T12.

## U15. Raw channel reader publication, before payload decode

**Acquired** under `ea59a4ce365da3062bd736d41ab6ed779122d06a`.
`G/reader-raw.json:attempts[0]` holds the tagged U13 request, approval,
clocks and original compressed counter file. `T/ticket.py:raw_reader`
checks single GPU, all 960 tags, zero status, empty stderr, complete
brackets and digests. No content decode or mapping claim yet. The
first transport stopped before READY: `T/acquire.py:stage` archives
files, not the empty `inputs` directory required by `T/reader.py:execute`.
No BEGIN, request, dispatch or device receipt. Create that empty directory
after extraction. Exactly one subsequent batch, same immutable files,
`tagged-map` / `run bare 1` then `publish`. No GEMM measurement.

## U16. MI300X verdict: unpriced — mechanism inputs unidentified

**Measured, prospectively scored.** Decoded from the pushed U15 commit
`31d4b6c271bc8a6fd3f86e1bb782c2f72d8d17b9`. All 960 dispatches ×
8 XCDs have a common dominant TCC for READ and REQ; minimum shares
97.67% and 97.48%, respectively. All 16 labels appear. **But the
registered relative XOR map fails.** `G/reader-result.json:rule` has
1,432 wrong labels of 7,680 XCD observations (179 of 960 offsets,
with XCDs moving together, not 7,680 independent trials). Required: zero.

| Region | Zero and one-hot wrong /27 | Two-bit wrong /325 | Random wrong /128 | Wrong XCD labels /3840 |
|---|---:|---:|---:|---:|
| 0 | 0 (derivation at XCD 0) | 1 | 35 | 288 |
| 1 | 2 (bits 21, 23) | 49 | 92 | 1,144 |

**Descriptive diagnostic, not another estimator.** Even arbitrary
renaming of channel labels cannot explain the discrepancy. Offsets
0 and 2 MiB hit the **same** channel in region 0 and **different** ones
in region 1 on every XCD. For example XCD 0 gives (3,3) then (6,7).
Reader ordinals 1, 21, 481 and 501. Of the 114,960 unordered offset
pairs per XCD, 8,656 change collision status between the two aligned
allocations (`G/reader-result.json:descriptive`,
`T/readout.py:diagnostics`). These checks compare equality, not a
physical channel number across devices. The evidence does not identify
the cause, physical page mapping or general hardware hash.

**Graph decision under T10/T12.** `graph/edits/codex-usotail-channel-result.json`
records a refused precondition on `K_START_SPREAD → POW2_K_ALIAS →
L2_SERVICE → TIME`. The proposed constant is **null**, not zero. Stop
before the padded gates, GEMM counter acquisition or panel freeze.
There is no MI300X contention interaction test, elapsed-time delta,
L2 slack, held-out comparison or claim of magnitude skill. Keep the
eight prospective probe and 32 panel bodies **untimed**; gates U4/U11
are not time labels. Neither channel concentration in these GEMMs nor
its absence has been established. The gfx1201 cost in U10 does not
identify a MI300X mechanism. No retune, performance-edge promotion,
product fix or recovery-pattern change; no product series to hand off.

Replay from `polymorphic-tensile/` with the session and steering refs:

```sh
PYTHONPATH=tools:tools/demand python3 -B -m usotail.readout
```

## U17. Scope and falsifier checks (T13)

**Post hoc, not an estimator.** The smallest tested failing offset is
24 MiB in region 0 and 2 MiB in region 1. All 193 offsets tested below
2 MiB in each region agree with the registered law. At 2 MiB the
collision with zero already differs between regions (U16). This is a
sample, not a claim about every offset. See `T/test_channel.py:test_post_hoc_offsets`
on U15 and `G/reader-result.json:descriptive`. Independent review-7
`notes/codex-review-7.md:R17–18` verified the failure before any fit.

**Hypothesis only.** Selection bits at 2 MiB and above may depend on
physical page placement. If so, a virtual-offset-only rule might work
within a page but not across pages. A separately registered study could
test per-page phase measurement at allocation or driver-provided
physical layout information. No new mapping is fitted here.

**Observed bitwise scope.** `T/facts.py:panel_scope` adds U11's two
16-key groups to the U8 provenance. `facts.U11.cases[].receipts` locates
each observation by `group`, zero-based `attempt` and hash. OFF failed
columns in 8/8 + 28/32, rows in 0/8 + 0/32 on TT. The TN local result
is different and confounded (U8). This does not establish that leaving
OFF is safe on a future launch, or authorize a row-only mode. No such
rule, feature, pattern, new edge or time effect has been added.
`T/overlay.py:validate` preserves all U0 and U8 facts, their evidence,
and topology. The five measurement attachments use the new digest in
`tools/graph_core.py:uso1_observation`. Viewer rebuild (no browser),
21 viewer tests and all 14 U3 prices reproduced.

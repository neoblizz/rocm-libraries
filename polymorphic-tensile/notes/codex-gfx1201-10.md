# Phase 10(c): does exposing lower-level traffic improve held-out deltas?

**None of the three held-out tests demonstrated improvement over zero.** Keep the serial-L2 composition
opt-in. On two disjoint gfx1201 panels of 240 multi-start bodies each, its median absolute log
error changed by −.000378 for strict USO and +.000444 for WGM 8 → 1. Both paired 95% intervals
include zero. Only 0/55 and 1/69 predicted gains, respectively, were resolved wins. A separate
setup-issue hypothesis on 96 more single-start bodies also fell short (−.002573, upper limit
+.000645; 3/96 gains). No edit passes S9.4. The gfx1260 CPU checks used borrowed capabilities
and a gfx1250 host mock. No architecture entry in Origami, target pricing or hardware result.
No retuning, substitution or automatic enablement.

Graph records: [USO and recovery](../graph/edits/codex-gfx1201-10-measured.json),
[confirmation](../graph/edits/codex-gfx1201-10-confirm.json),
[traversal](../graph/edits/codex-gfx1201-10-wgm-measured.json),
[setup issue](../graph/edits/codex-gfx1201-10-single-measured.json),
[structural refusals](../graph/edits/codex-gfx1201-10-gfx1260.json).
Product series and host costs: [Origami handoff](../handoff/origami-serial-l2.md).

Paths are relative to `polymorphic-tensile/` unless they start with `projects/`, `bindings/` or `shared/`.
`D` is a decision or prespecified test, `V` verified code or file evidence, `M` a measurement, `H` a hypothesis.
`G` below denotes `graph/gfx1201-10/`, `T` denotes `tools/gfx1201_10/`.

## Held-out result 1 — StaggerU and USO on gfx1201

**M. December 17, 2026.** `G/scores.json:primary,active,controls,between` and
`G/measurements.jsonl:deltas`, release `9c353c5bb32`, results `c0fa050da28`. One row per active body,
never an independent row per launch. For the strict/on primary, serial minus zero is **−.000378**
(10,000 paired body bootstrap draws). The upper bound is positive. Stock and the existing traffic
model both predicted exactly zero for **every** active contrast. Thus the prespecified stock-zero
subsets are the entire cells. Their sign hits are zero, with no rank or gain calls. All 264 natural
stock projections flag both WGM and XCC differences (`G/predictions.jsonl:ends.on.stock_flags`).

**M.** The opt-in change exposed a signal in the model. Of 240 forecasts, 78 reduced absolute error,
65 increased it and 97 tied zero. Of 22 resolved signs, serial moved on 18 and got 12 right, all
slowdowns. The 55 predicted gains comprise 50 unresolved and **five losses**. The one observed gain
was priced as a loss. Even the largest predicted gain (.009916 log) is below twice the between-run
term (.035255). No serial prediction in **any** cell clears both S9.4 conditions; there is no license
to enable a feature. See `T/score.py:metrics,gains` and the `strict/on` join of
`G/predictions.jsonl:contrasts.log_ratio.serial_l2` to `G/measurements.jsonl` by `id,uid`.

**M. Per-edit scores.** `after/before`, `on` = natural OFF descriptor; positive latency change means
slower. `|%|` is the median or p90 of `100 × |expm1(log ratio)|`. Signs are serial hits on all resolved
labels (zero misses), ρ is midrank Spearman on **all** labels. Gains are resolved wins / **all** predicted
gains. Dashes mean no denominator or constant forecast. Errors are median absolute log errors. Rows
overlap; neither the on clone nor the 92 replicas add primary observations.

| Contrast | n | Median % | Median abs % | p90 abs % | Slower/faster | Signs | ρ | Gains | Serial error | Zero = stock = traffic |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **strict/on** | **240** | +0.143 | 1.518 | 14.457 | 21/1 | 12/22 | .124 | 0/55 | **.014692** | **.015069** |
| remove/on | 240 | +0.175 | 1.662 | 14.802 | 20/1 | 11/21 | .083 | 0/55 | .016864 | .016685 |
| col/on | 204 | +0.420 | 1.602 | 12.611 | 10/1 | 3/11 | .059 | 0/70 | .016409 | .015895 |
| row/on | 36 | −0.445 | 2.482 | 11.474 | 1/0 | 0/1 | .155 | 0/12 | .024812 | .024794 |
| cap8/on | 16 | −0.083 | 1.127 | 3.832 | 0/0 | — | −.446 | 0/5 | .013808 | .011272 |
| panel/on | 12 | +0.214 | 1.820 | 5.817 | 0/0 | — | −.144 | 0/2 | .018963 | .018204 |
| strip/on | 12 | −0.477 | 1.873 | 5.648 | 0/1 | 0/1 | .032 | 0/4 | .018651 | .018773 |
| remove/strict | 240 | +0.046 | 0.624 | 12.168 | 0/0 | — | — | — | .006222 | .006222 |
| col/strict | 204 | +0.123 | 1.606 | 14.813 | 6/13 | 10/19 | .047 | 10/92 | .018590 | .015934 |
| row/strict | 36 | −0.301 | 1.609 | 13.045 | 0/0 | — | .235 | 0/10 | .016237 | .016227 |
| cap8/strict | 16 | −0.398 | 0.812 | 3.322 | 0/0 | — | −.211 | 0/3 | .009079 | .008154 |
| cap8/col | 16 | −2.357 | 2.357 | 10.653 | 0/2 | 0/2 | .014 | 0/1 | .027656 | .023852 |
| panel/strict | 12 | −6.565 | 6.565 | 12.377 | 0/4 | 4/4 | −.221 | 4/12 | .067891 | .067962 |
| strip/strict | 12 | −9.616 | 9.616 | 12.647 | 0/5 | 5/5 | −.249 | 5/12 | .101074 | .101154 |
| strip/panel | 12 | −0.801 | 1.341 | 8.971 | 0/1 | 1/1 | −.414 | 1/10 | .014231 | .013507 |

### How much recovery is supported?

**M.** `G/scores.json:recovery` and `T/score.py:recover`. Each active body had **one** prescribed
proposal. Only the 21 resolved strict/on losses are opportunities. The stricter check needs a resolved
direct improvement vs strict, parity or better vs on, three floors ≤.03 and absolute signed median A/A
drift ≤.01. “Inside” is a distance to the incumbent, not proof of equivalence or predicted success.

| Prescribed edit | Assigned | Losses | Inside between only | Inside combined | Still slower | Direct wins | Stricter check |
|---|---:|---:|---:|---:|---:|---:|---:|
| Column-only | 178 | 12 | 7 | 10 | 2 | 10 | 4 |
| Row-only | 34 | 5 | 4 | 4 | 1 | 0 | 0 |
| Eight-start column cap | 16 | 0 | — | — | — | — | — |
| Two-axis StripA | 12 | 4 | 4 | 4 | 0 | 4 | 0 |
| **Total** | **240** | **21** | **15** | **18** | **3** | **14** | **4** |

**M/D.** None was resolved faster than on among these 21. The four stricter passes were `r056`,
`r095`, `r162`, `r237`, all columns only. `r110`, `r122` (column) and `r235` (row) still lost.
The eight-start cap returned inside the between-run term on 3/3 separate **column-trigger** losses,
one direct win, no stricter pass. Not a test of the two-start product guard in `handoff/col-band-cap.md`.
PanelPitchA alone returned all four packed opportunities inside the between-run term, with three direct
wins. Treat the 4/4 StripA result cautiously: its between-run log floor alone is **.070271**, based on
only five replicas. There is no qualifying two-axis recovery here.

**M/V.** In `G/scores.json:prepared_cost` and `G/remap.json`, dense assembly reproduced the shipped
text on all 12 bodies and reproduced itself. Panel adds five static instructions and 16 B of linked
extent; strip with the gap adds seven and 32 B total, excluding terminal padding. Added A storage
512–5,888 B, median 1,792 B. See `tools/gfx1201_9/remap.py:check,compare`,
`tools/gfx1201_9/staging.hpp:StagedA`. Prepared A at a common address; no packing in the event.
Dense edits are argument-only. No code-size or end-to-end speed claim for a rebuilt library.

### Resolution and integrity

**M.** `G/scores.json:between.strict/on,active.strict/on,controls` and `T/score.py:between_runs,classify`.
The 83 active hash replicas give .017627 median and .192161 p90 absolute log difference. Median
combined floor .115366; just 44/240 at or below .03. Four otherwise above-floor changes smaller than
3% lacked confirmation. Of the 22 resolved, 16 exceeded two combined floors. The 24 single-start
controls had 1.247% median and 25.822% p90 absolute strict change, 0/24 resolved. Their remove/on
contrast had a resolved gain despite a zero forecast. This protocol has substantial noise: even
`remove/strict` has a 12.168% p90 absolute change and no resolutions in 240 active bodies. Do not
interpret tail percentiles as pure kernel cost or compare win counts directly to phase 9.

**M.** `G/scores.json:primary_gates,gates`. Zero failures on 1,696 predicted-protected axis checks
in the primaries; 2,292 with replicas. The other axis **did** differ on 227/240 natural, 198/204
column, 32/36 row and 16/16 cap-8 at-risk primaries. The other 13 natural checks are not counterexamples
to a *risk* label. Removal and both prepared layouts reproduced strict bytes on all four fills.
These were full-output duplicate, exact, poison and cross-arm checks, not a general high-precision GEMM
reference. All 38,200 measured slots and their four warmups had full-output checks (191,000 replays).
The non-default packet arms were forced; they are not evidence of frontend support.

**V/M.** `G/protocol.json`, `G/release.json`, `G/receipts.jsonl:1,264,265,356`, `G/chunks.jsonl:1–31`.
Local Radeon RX 9070 XT, gfx1201, ROCm 7.2, HIP runtime/driver 70226015, property 2,520,000 kHz.
Baseline `9adc6cf7502`, forecast `d19955a9e48`, pattern check skipped. Median primary clone SD .112636
log, median per-body host enqueue/event .108. Published at 16:36:45 PST. First receipt 16:37:08;
primary barrier 16:56:31; replicas 16:56:39–17:03:05. All 31 timed chunks passed with zero initial/final
holders. All 356 processes returned success with exactly the previously allowlisted two-signal teardown
warning (`tools/gfx1201_axis/worker.py:termination`), not empty stderr.

**R10.** Wall span over all timed receipts 1,556.270 s (`time.time`); sum of worker windows 1,255.895 s
(`time.monotonic`, `lock_s`). In **9/31** chunks wall time from first receipt to last completion exceeded
the monotonic window, e.g. 54.074 vs 50.951 s on `r036..r047`. Cause unknown. Do not divide those clocks
to infer utilization or treat either as GPU time. HIP event samples are separate.
`T/score.py:process_clocks`, `tools/gfx1201_9/worker.py:run_case`, `T/worker.py:locked`.

**V.** I also checked the private raw hashes of 264 pilots, 356 timed transcripts and 93 timed device
snapshots against the committed digests. Independently inverting each rotation, pairing the square root
of mirrored event products and taking logs gave all 1,931 contrast estimates and within floors to
1.1×10⁻¹⁵ absolute error. All 1,428 primary classifications and the 10,000-draw primary interval
reproduced (`G/receipts.jsonl:event_us`, `G/measurements.jsonl:deltas,replica`, `G/scores.json:primary`).

## Full confirmation of result 1 (S8)

**D. Resolution only.** `G/confirm-plan.json` at `05c5da2f929` prescribes a full second pass of
the 264 originals, all arms, after seeing the negative result. Keep the first estimates and original
between-run terms. For the new comparison, **only** this full repeat can confirm a small effect, even
if the original replica agreed. Neither substitute labels nor choose between repeats. Compare with the
original hash-subset decision and, separately, require both runs to clear the floor with the same sign
at **all** sizes. Re-estimating the between term from all 240 pairs is diagnostic only.
`T/confirm.py:prepare`, `T/confirm_score.py:comparison,counts,results`.

**M. One additional strict loss, no change to the verdict.** See the
[repeat graph edit](../graph/edits/codex-gfx1201-10-confirm.json) and
`G/confirm/scores.json:active,controls,fixed_between,diagnostic_between`. “Clear” means above the
maximum of the run's within floor and the **original** between term. “First only” excludes all
changes under 3%; “Released” permits original hash confirmations; “Full” uses the new pass for
small-effect confirmation. “Both” is the stricter all-size check. The counts are **not** additive.

| Contrast | n | First clear | Repeat clear | First only | Released | Full | Both |
|---|---:|---:|---:|---:|---:|---:|---:|
| strict/on | 240 | 26 | 35 | 22 | 22 | 23 | 14 |
| remove/on | 240 | 21 | 31 | 21 | 21 | 21 | 13 |
| col/on | 204 | 12 | 26 | 11 | 11 | 11 | 8 |
| row/on | 36 | 1 | 1 | 1 | 1 | 1 | 1 |
| cap8/on | 16 | 0 | 3 | 0 | 0 | 0 | 0 |
| panel/on | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| strip/on | 12 | 1 | 1 | 1 | 1 | 1 | 1 |
| col/strict | 204 | 20 | 29 | 19 | 19 | 20 | 10 |
| panel/strict | 12 | 4 | 6 | 4 | 4 | 4 | 4 |
| strip/strict | 12 | 5 | 8 | 5 | 5 | 5 | 5 |
| strict/on (controls) | 24 | 0 | 0 | 0 | 0 | 0 | 0 |

**M.** Of 151 sub-3% first strict effects, four cleared the floor and only `r246` confirmed
(+2.984% → +4.063%). All 14 above-floor same-sign pairs are losses; none clears twice with
opposite signs. Nine of the full 23 count under S9.3 **without** clearing twice. Median absolute
change on the repeat 1.324%; the 240-pair between term would be .013721 vs .017627, also giving
23 under S9.3. Serial hits 13/23 signs and **0/55 gains**. Same magnitude errors by construction.
Neither a fresh predictive test nor evidence of a low-noise panel.

**M.** The only other resolution change is a direct column win at `r228` (−2.242% → −2.369%).
Under full confirmation the 22 strict losses give 15 within the between term, 18 within combined,
one faster (`r246` strip), three slower, five stricter passes (all column). No S9.4 candidates.
`G/confirm/comparisons.jsonl:deltas`, `G/confirm/scores.json:recovery`.

**M/V.** Same SKU, driver, runtime, packet and device property. 17:13:57–17:33:25 PST,
1,167.568 s receipt span. Across 22 workers: 1,100.328 s summed wall vs 1,083.896 s monotonic,
empty start and end checks. 264 successful exits with the same allowlisted warning; 1,696
protected-axis checks, 28,256 event slots. Median clone SD .102248 log. All private transcript
hashes and 66 snapshot hashes match `G/confirm/receipts.jsonl` and `G/confirm/chunks.jsonl`.
Independently inverting arm positions in the mirrors reproduced all 1,428 first/repeat classification
comparisons and all 15 diagnostic between terms; maximum absolute numerical discrepancy in the paired
labels and floors was below 1.3×10⁻¹⁵ (`G/confirm/comparisons.jsonl`, `G/confirm/scores.json`).

## Held-out result 2 — WGM 8 → 1 on gfx1201 (S8)

**M.** `G/wgm/scores.json:primary,multi,single,all`, result `5e50efffefb`. On the 240 multi-start
primaries the serial-L2 error **increased** by .000444 log vs zero. The paired 95% interval is
**[−.001322, +.003757]**. Neither a demonstrated improvement nor evidence of a significant
regression. Stock and the existing traffic model tie zero on every body (no sign hits, no rank
correlation or gain calls). Same definitions as result 1. Only the first row is the primary.

| Population | n | Median % | Median abs % | p90 abs % | Slower/faster | Signs | ρ | Gains | Serial error | Zero = stock = traffic |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Multi-start** | **240** | −1.339 | 2.366 | 6.343 | 5/7 | 5/12 | .196 | 1/69 | **.024048** | **.023605** |
| Single-start | 24 | −5.948 | 6.317 | 21.150 | 0/5 | 2/5 | −.072 | 2/7 | .063990 | .065248 |
| All primaries | 264 | −1.624 | 2.472 | 7.753 | 5/12 | 7/17 | .148 | 3/76 | .026585 | .024671 |

**M.** On multi-start, serial was closer than zero on 67, farther on 64 and tied on 109. It
moved on seven resolved bodies and got five signs right, four slowdowns and one gain. The 69
predicted gains comprise `w029` (−5.0585% observed, −.019300 log predicted) and **68 unresolved**,
not 68 losses. None of the nine predictions above twice the between term (.022079 log gain)
resolved. Precision is 1.45%, not the required 80%; `w029` also fails the individual size gate.
No S9.4 candidate in any population. See `G/wgm/predictions.jsonl:contrasts` joined by `id,uid`
to `G/wgm/measurements.jsonl:deltas`, `T/score.py:gains,metrics`.

**M. Resolution.** `G/wgm/scores.json:between,multi` and `G/wgm/measurements.jsonl:replica`.
Median absolute change rose from 1.518% (strict) to 2.366% (traversal), while the between term
fell to .011040 log (80 pairs, p90 .105308). But the median combined floor was .104191; only
27/240 floors were ≤.03. Four changes below 3% cleared the first floor; none confirmed. Six of the
12 resolved labels exceeded two combined floors. Of the 12, just two had replicas (`w067`, `w129`);
both repeated the sign but neither cleared the second floor. **No** multi-start pair cleared twice.
These are different panels and schedules. A larger median observed change did not produce more
resolved evidence or establish a physical cache mechanism.

**H. Phase 11 candidate (S18): a traversal-aware L2 traffic edge on gfx1201.** The observed
multi-start median log change was −.013481; all four predictors have zero median. In
`shared/origami/src/origami/gemm.cpp:memory_latency_impl` the L2 service uses requested bytes
per active unit, not the number of distinct panels requested in a concurrent window. The explicit
traversal in `shared/origami/src/origami/gemm_extensions.cpp:trace_panels` affects modeled misses
and phase, not that L2 delivery term. Test the missing dependency separately. WGM 1 also bypasses
positive-band index arithmetic (`projects/hipblaslt/tensilelite/tensilelite/Components/WorkGroupMappingAlgos.py:DefaultWGM`);
do not attribute the observed gain to cache traffic alone or install a fitted traversal discount.

### Design, freeze and integrity

**D.** For every fresh body, rewire *only* `WorkGroupMapping` from 8 to 1 on
the natural launch. This tests the **same** composition and constants on traversal, **not** a recovery
with SU disabled. No search over WGM values. The graph changes the sequence of logical tiles in a
concurrent window, hence potential operand reuse and relative K phases. It does not change the
rotation for a given logical tile. `tools/graph_core.py:wgm_tile,resident_pairs` maps a serial rank
through N bands of up to eight tiles at +8 and leaves M fastest at +1. See also
`shared/origami/src/origami/gemm_extensions.cpp:trace_panels`. This is modeled order, not observed
residency or attribution of elapsed time to a cache or channel.

**V.** `G/wgm/inventory.json:counts,exposure` and `T/traversal.py:register,replicas` rerun the
five-identity screen at `c0fa050da28`, adding all 264 first-round registrations. Zero intersections.
1,104 eligible keys, 264 distinct sampled bodies in 39 strata. The primary is 240 multi-start bodies
(all stagger mapping 1). The 24 single-start bodies are a **secondary** population, not traversal nulls.
89 hash replicas, 80 multi-start. Forecast `5549aed7a84` binds the panel, price table, probe and
[graph rule](../graph/edits/codex-gfx1201-10-wgm-freeze.json). Same paired test, seed and thresholds
as strict/on, now on `ln(wgm1/on)`, with no pooling across panels or secondaries.

**V.** Only the v3 non-SFC, old bit layout here: XCC=1, group=32, WGM in the low 16 bits.
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:2078–2110` and
`projects/hipblaslt/tensilelite/tensilelite/Components/WorkGroupMappingAlgos.py:decodeWGM,DefaultWGM`.
`T/wgm.patch` clones the captured natural packet, editing `0x08010008` → `0x08010001` at offset 8.
Check function, grid and all other bytes in process. `T/traversal_receipt.py:bindings,parse_output`
checks **both** pointer-free packets before normalizing the traversal for the existing decoder. Require
identical output bytes (exact, duplicate rows, duplicate columns, mixed; both poisons) and unchanged
protected axes. This does not make the natural launch two-axis USO or prove frontend reachability.
`T/traversal_run.py:plan,prepare` binds each timed job to the pilot packet and full header digests.

**V/D.** `G/wgm/predictions.jsonl:contrasts,ends` and `T/traversal_predict.py:predict,freeze`.
Stock and traffic are flat. Stock flags both WGM and XCC on the natural arm and XCC on the edited arm.
On the 240 primary bodies, modeled L2 misses change on 123, DRAM reads on just **9**, and concentration
on 131. Serial moves on 131, including 69 gains (range of predictions −.026756 to +.076479 log).
The median absolute prediction is just .000034 log. **Higher signal is a hypothesis, not a property
guaranteed by the draw.** Keep this panel irrespective of signal size. The on packet, edited packet and
on clone rotate through six mirrored blocks of six slots, three cycles, 108 slots per job. Use the
median of the 18 paired log changes, not three cycle summaries. Same four checked warmups and one checked
timing per slot. `G/wgm/probe.json`, `tools/gfx1201_9/receipt.py:schedule`, `T/traversal_score.py:measure`.

**V. Packet release.** All 264 untimed pilots passed, 17:33:31–17:39:46 PST. Independently checked
the raw v3 words, packet digests, 1,056 fill comparisons, lack of event slots and 51 snapshot hashes
against `G/wgm/gates/{receipts,chunks}.jsonl` and `G/wgm/jobs.jsonl`. No holder exceptions. Pushed
`f4bd05ae473bea4f05e617dd271876049458f397` by 17:40:14 PST, `G/wgm/release.json` SHA-256
`87840b3d5e15ea03d4bf8b7f190abbcd0b9c061d027ca6ec7a9993a3afed5503`. Audited zero timed receipts
after push. First timed process started at 17:40:31 (`G/wgm/timed/receipts.jsonl:1`).

**M/V.** `G/wgm/timed/receipts.jsonl:1,264,265,353`, `G/wgm/timed/chunks.jsonl:1–30` and
`G/wgm/scores.json:device,process_clocks,slots`. Same local RX 9070 XT, runtime/driver and clock
property as result 1. 264 primaries finished 18:01:57 PST, then 89 replicas 18:02:04–18:10:10.
Wall span 1,779.414 s; sums of the 30 worker windows 1,684.966 s on both clocks to logged precision.
Empty device checks; all processes returned success with the same allowlisted warning. Median clone
SD across jobs .116663 log, median enqueue/event ratio .123. No telemetry-based utilization claim.

**M/V.** Zero output changes across 1,412 timed fill pairs and 190,620 checked replays including
warmups (38,124 measured slots). In the primaries, counting each identical pair once, no failures
among 288 protected axes; duplicate outputs differed on the unprotected axis in **224/240** at-risk
cases (`G/wgm/panel.jsonl:prediction`, timed `header` GATE rows). WGM did not repair USO. Verified
all 353 raw hashes, packet words and 90 device snapshots. Independently grouped raw slots by arm
and mirrored positions, formed geometric means and log ratios, and recomputed all 353 within floors,
the 80-pair between term, 264 classifications, sign/gain counts, midranks and the paired bootstrap.
Maximum absolute discrepancy in log labels, floors, gap and limits <1.1×10⁻¹⁵.

## Third test — skipped traversal arithmetic (S18)

**M. Failed against zero; no demonstrated advantage over a flat gain either.** The issue estimate
was closer than zero for 73/96, but the prespecified statistic was the *difference of median
errors*, not a vote. The gap was **−.002573 [−.006118, +.000645]** vs zero and
−.001150 [−.003350, +.000829] vs the flat control. `G/single/scores.json:primary,vs_flat,single`,
result `4661396bca6`. Error and rank use all 96 first-pass labels, not the repeats.

| Forecast | Median absolute log error | Signs | ρ | Resolved predicted gains |
|---|---:|---:|---:|---:|
| Issue | .032895 | 3/5 | .200 | 3/96 |
| Flat issue | .034045 | 3/5 | — | 3/96 |
| Serial L2 | .034429 | 2/5 | .110 | 1/33 |
| Zero = stock = traffic | .035468 | 0/5 | — | — |

**M.** Median log change −.026668 (−2.632% median latency change), median absolute change
3.494%, p90 9.269%. WGM 1 was faster on 73 first runs and 83 repeats, 69 in both, **before**
noise checks. The 32-pair between term was .017529 log (p90 .088054); the diagnostic all-pair
term was .013587. Median combined floor .220938, only 5/96 floors ≤.03. Six first and 17 repeat
labels cleared their floors; of 36 first changes below 3%, just one cleared and it did not confirm.
Five S9.3 resolutions (three faster, two slower); only `s062` (faster) and `s074` (slower) clear
twice. No forecast exceeded twice the between term. A common negative sign is insufficient to
identify a reliable per-body gain. `G/single/measurements.jsonl:deltas,replica`,
`G/single/scores.json:between,confirmation`, `T/issue_score.py:comparison,score`.

### Independent design and limits

**H/D.** S8's WGM finding suggested a different, testable setup-cost edge. This is a new
hypothesis after observing S8, **not** a revision of either primary, another shot at serial L2,
or a claim about what caused S8. Is bypassing the positive WGM path worth the vector issue work
it saves? Use a new set of natural, single-start bodies. No K-start variation in either arm; tile
order and hence locality still change. A positive test would validate a **predictor of the combined
change**, not isolate the causal cost of the arithmetic. No change to the product series.

**V. Population.** `T/single.py:exclusions,classify,sample,register` and `G/single/inventory.json`
rescreen the identical release at `5e50efffefb` including all 264 S8 bodies. Zero intersections
on the five identities. Within the same work and ABI limits only three unexposed multi-start
bodies remain. Of 319 eligible single-start keys, 143 distinct bodies, take one key per body by
minimum seeded hash and draw 96 round-robin by stratum before pricing. Covers 21 strata; leave
47 out. All 96 have effective stagger zero. The WGM packet probe is unchanged from S8.

**V/H. Path and price.** `T/issue_decode.py:target,window,decode,proofs` checks linked device
bytes against disassembly, follows the signed low-16-bit `>1` / `>=0` branch targets from the
encoded displacements, and rejects other predicates or unknown positive-path instructions.
`G/single/paths.jsonl` records relative offsets, window hashes and opcode counts. All 96 have
**33** vector instructions in the positive block, including three reciprocal instructions;
WGM 1 jumps past the block. This is a static path count, not a measured latency.

**D.** `T/issue/estimate.cpp` is an offline Origami extension built like `tools/graph_origami/observer`.
For each endpoint use stock `compute_total_latency` plus
`num_timesteps × ceil(waves / SIMDs_per_CU) × VALU_cycles_per_instruction × positive_path_slots`.
The last factor is 33 for +8, zero for +1. Use the native timetable, per-CU issue convention and
rates (`shared/origami/src/origami/gemm.cpp:2413–2425,3475–3491`,
`shared/origami/include/origami/hardware.hpp:simds_per_cu,valu_cycles_per_instruction`). Assume
unit issue even for FP64, reciprocal and lane reads, fully exposed each step; no dependency, wait,
mask, scalar or cache corrections. This deliberately tests the simplest issue model, **not**
a cycle-accurate simulation or a bound on latency. No fitted constant or change to serial L2.

**D.** [Frozen rule](../graph/edits/codex-gfx1201-10-single-freeze.json) and `G/single/predictions.jsonl`.
Every issue prediction is a gain, −.019912 to −.003038 log, median −.005075. Primary: issue
vs zero on all 96 primary log ratios, same difference of medians, 10,000 paired draws and seed
1217, pass only with complete acceptance and upper 95% limit <0. **Secondary:** compare with
broadcasting the median of the 96 *unlabeled predictions*, since a uniform negative call may be
just as good. Also stock, traffic and serial L2. Repeat the full panel in UID-hash order after
the primary barrier. Use the first 32 hash-ordered pairs for the between term and all 96 for
confirmation. No pooling, substitution, retries or promotion. Same S9.3/S9.4 rules and three-cycle
protocol, including identical D and the clone. `T/issue_predict.py:freeze`, `T/issue_run.py:inputs`.

**V. Scope.** `G/single/panel.jsonl` and `G/single/predictions.jsonl:ends.on.issue`. K was 64 on
92 bodies, 16 on three, 32 on one. 65 TT, 15 NT, 10 NN, six TN; 49 BF16 and 47 F16 inputs.
87 four-wave and nine one-wave bodies, two SIMDs per CU and one generic vector cycle in the
model, 2–48 timesteps. Predicted skipped cost 132–3,168 cycles, median 396. Narrow short-K
support and noisy single-dispatch timings preclude transferring this estimate to other regimes.

**M/V.** `G/single/{probe,release}.json`, `gates/receipts.jsonl:1,96`, `timed/receipts.jsonl:1,96,97,192`
and `timed/chunks.jsonl:1–16` under `G/single/`. Forecast `4e9f0ca677e` pushed by 18:25:15 PST,
untimed gates 18:25:31–18:27:28. Release `137ce6b8e71` pushed by 18:27:55, initial audit 0/192.
Primaries 18:28:15–18:37:29; repeats 18:37:36–18:46:16. Same RX 9070 XT and HIP properties,
no holder exceptions, same warning. 1,080.517 s wall span; sum of worker windows 1,032.478 s wall
vs 1,012.549 s monotonic. Median primary clone SD .220938 log; median enqueue/event .311. No
queue-time subtraction. No changed output across 384 untimed and 768 timed fill pairs. All 20,736
event slots and four warmups per slot checked (103,680 replays). Verified 288 raw transcripts and
66 snapshots, independently reconstructed the issue log ratios, paired labels, floors, repeat order,
classifications, rank and both 10,000-draw intervals. Absolute differences on log quantities <6.4×10⁻¹⁶.

## Before timing — gfx1201

**H.** If lower-level traffic is on the critical path even when L2 takes longer, exposing its service time
should improve the predicted *change* in latency, not just change an absolute cycle count. Phase 9's masking
diagnostic (`notes/codex-gfx1201-9.md`, search `113/206`) motivates the test; no phase 9 labels enter the estimator.

**V.** The only new edge replaces `max(L2, lower)` with `L2 + lower` where `lower = max(MALL, DRAM)`.
It is opt-in under the existing reuse/camping model, not a change to stock. No constant, overlap downstream,
incumbent, or selection policy was tuned. See `shared/origami/src/origami/gemm.cpp:memory_latency_impl`,
`shared/origami/src/origami/gemm_extensions.cpp:estimate_impl,estimate_with_serial_l2` and `T/predict.py:endpoint`.
That adapter also verifies equal traffic observations and stock prices with the change disabled. The same
serialized incumbent supplies both endpoints. Stock reports traversal mismatches (`stock_flags` in `G/predictions.jsonl`);
both mechanism arms receive the same explicit traversal. Stock is a reference, not a matched traversal ablation.

**V.** `T/panel.py:register,replicas`, `tools/gfx1201_9/panel.py:panel,expand` and
`tools/gfx1201_9/screen.py:tracked,crosswalk` give the draw at base `117f0c31d76`. `G/screen.json:files,hits`
records the prior registrations (including refusals), archive and tracked exposure audit, not a filter on
measured success. This excludes all 1,300 axis and 264 phase 9 registrations, plus the historical panel screen
by release index, UID, symbol digest, padded and unpadded text. No match on those five identities. Of 96,096
GridBased keys, 3,139 were eligible; the draw covers 83 joint strata with 264 distinct bodies, one key per
body (`G/inventory.json:counts,sampled_strata,sampled_codes`). This is a stratified test, not a frequency-weighted
estimate for the whole library. There is no fresh cap-2 cell. Do not replace a failed launch with another body.

**D.** The prediction commit `d19955a9e48751e3eaf77bbc88a3b7c3cc98acf4` preceded even the untimed gates.
`graph/edits/codex-gfx1201-10-freeze.json` binds graph paths, scope, weights and protocol. `G/jobs.jsonl` binds
the launch-derived packet/text digests, four forecasts per contrast, primary order and all replicas in the
subsequent pre-timing release. `T/release.py:packets,job,release` and `tools/gfx1201_9/receipt.py:packet,decode`
check the pointer-free v3 bytes, not a guessed kernel configuration. The stock and existing traffic predictors
are exactly flat on strict/on; the serial variant moves 143 estimates, including 55 predicted gains.

**D.** One primary (`G/release.json:primary`): among the 240 multi-start bodies, compute the difference
`median |serial_l2 − observed| − median |observed|` in natural log latency ratios for strict/on, positive
latency change meaning slower. Resample paired bodies 10,000 times with seed 1217. Require complete receipts
and the 97.5th percentile **below** zero. No replica pooling or controls in that test. Secondary: stock and
traffic comparisons, the exact stock-zero subsets in `G/release.json:secondary`, all individual contrasts,
24 single-start controls, and the prespecified recovery patterns. No model-based choice between recoveries.

**D.** `tools/gfx1201_9/predict.py:design,predict` and `G/predictions.jsonl` specify strict USO (both axes),
SU removal, column-only or row-only orders and the eligible cap-8 and prepacked-A arms. A single-axis result
cannot satisfy a two-axis requirement. All arms for a body run together to preserve ABBA. There is a barrier
after all 264 primaries, then 92 replicas selected by UID hash within cohort × original mapping. The on clone
samples A/A noise. Every contrast gets its own active-replica median absolute run difference as a lower bound
on its floor; below 3% absolute latency change, count a sign as resolved only with independent same-sign
resolution on a replica. Grade predicted-gain precision over **all** negative predictions, unresolved included;
S9.4 requires precision ≥0.8 over ≥20 such calls *and* an individual predicted log gain exceeding twice the
between-run floor. Also report support beyond that threshold. Report recovery parity inside the between-run
term alone as well as inside the combined floor. No automatic enablement from this experiment.

### Untimed disposition and acquisition safeguards (R4/S2)

**V/D.** The `gfx1201_10_pilot` rows in `orchestration/ledger/ledger.jsonl` show final device holders for
`r001..r020` (1), `r021..r036` (2) and `r070..r085` (2); these are chunk endpoints, not contiguous ranges.
The first chunk had recorded its receipts before the old holder check stopped the worker. This is **not** proof
of either contention or idleness. Accept these chunks **only** as packet and bitwise identities: no matching
benchmark process in the snapshots, no events or enqueue samples, successful transcript checks, no performance
inference. `G/release.json:pilots.final_holders` is the complete exception list with receipt digests.
`T/release.py:capture,pilot_review` checks raw untimed transcripts and links every admitted row to a logged
chunk. Timed runs must repeat the gates and match the packets and output fingerprints; no pilot exception
applies. `T/worker.py:locked,checked_snapshot` takes the final check before sealing a timed chunk. A nonempty
holder snapshot must clear (all observed processes exited and a fresh empty snapshot), not just lack a
recognized benchmark name.
`T/audit.py:prefix,cover,chunk` rejects unsealed attempts, missing or mismatched ledger/metadata, failed
postchecks, refusals, changed launch, chronology or barrier violations on restart **and** scoring.

**V/D.** Timed work uses `orchestration/gpu-lock.sh`, `orchestration/bin/ptq:prediction,append` and the
existing local event harness (`tools/gfx1201_9/events.patch`, `T/checked.patch`, `T/worker.py:locked`).
`rocm-smi --showuse` is queried but does not provide utilization on this WSL system. No counters, measured
clock traces, power-cap telemetry or clock pinning. Record the SKU, HIP clock *property*, runtime and driver,
not a claim about realized clocks. Four warmups and one timed replay per mirrored slot, full poisoned-output
readback checked per replay outside events. Compare prepared A only; not packing cost. Per-replay checks can
perturb cache state and single-dispatch timings can include host jitter; the estimand is this checked protocol.

## CPU-only structural closure for ISA (12,6,0)

**D. No target price or enablement.** [Closure evidence](../graph/gfx1201-10/closure.json) and
[graph refusals](../graph/edits/codex-gfx1201-10-gfx1260.json). `TL/` here means
`projects/hipblaslt/tensilelite/`, `P/` means `TL/tensilelite/`. This tests *source* arithmetic and the current
host on mock problems, not a native capability table, accepted object, running kernel or actual hardware.

**V. Inputs.** `T/isa.py:FIXTURES,fixture,generate` uses `P/Tests/unit/test_TDMFuse.py:_isaWithGfx1250Caps`
and makes the same temporary alias in the rocisa cache, restoring it on exit. `G/closure.json:capabilities`
binds the four copied maps and the native module. `tools/feature_enable.py:load_states,edited_params` expands
logic defaults and invalidates stale derivations. `P/Tests/unit/emit_test_helpers.py:emit_asm` regenerates each
incumbent and edit for 12.5.0 and 12.6.0. Check the ISA and target directive, not a kernel name. The four
reference logic paths, hashes, indices and UIDs are in `G/closure.json:fixtures`; edits must keep MT and DU.
No scheduling workaround, new tile, native target assembly, HIP submission or timing.

| gfx1250 input, solution index | Generated source with borrowed capabilities | Decision |
|---|---|---|
| BF16 Equality 0 (GA2), 8 (GA3) | Both emit on 12.5.0, both reject `ScheduleIterAlg=4` on 12.6.0 | Stop at the base. Copying caps does not add a scheduler backend. |
| Grouped half GridBased 0, TDM, 256×128×128 | Base and SU=0 emit identical source **within** each ISA. Four-way GA2 and GA3 emit. Static Stream-K and dynamic stealing reject grouped persistent execution. | Verify index windows and reducer structure only. |
| Double GridBased 0, non-TDM, 8×16×4 | Base, four-way GA2 and static Stream-K emit. GA3 rejects double. Stealing requires `HasSAtomic`, absent in these caps. | Static SK derives GSU=0 (disable ordinary split; graph effective 1), `PartialsBuffer`, not permission to launch. |

**V.** See `P/SolutionStructs/Solution.py:1416,3349,3444,9290`, `T/closure.py:compare`,
`tools/graph_core.py:apply_edit`. Even admitted shapes do **not** imply whole-source parity: e.g. double base
reports `.vgpr_count` 39 vs 96 and the preload directive disappears (`fixtures.fp64.edits.base`). These are
header fields, not measured registers or occupancy. Two independent generations gave the same 16 emitted texts
after renaming only random 16-character `label_skipCBPreSignal_` and `..._LCL_` suffixes in first-use order
(`T/slices.py:assembly_id`, `P/Tests/unit/test_pure_gemm_arg_bit.py:_CLUSTER_BARRIER_HASH`). Only the GA2
Equality reference varied raw (five labels). Replacing all label tokens with one token also matched for all 16.

### Index windows: where the graph matches and where it does not

**V.** `T/slices.py:windows,Window.run,index_checks` interprets bounded excerpts of the actual generated
instructions, including branch, quotient correction and scalar carry. One representative lane for broadcast
integer operands, host reciprocal arithmetic at the indicated precision. Not a wave, synchronization or ISA
simulator. Unknown instructions in executed windows fail the check. `G/closure.json:fixtures` records window
digests and both sides of every counterexample. For **each** of grouped GA2, grouped GA3 and double GA2 on
**each** ISA, with PGR=2 and strided entry:

- 1,215 dispatches agree with `tools/graph_core.py:resident_pairs,wgm_tile`. On a 5×9 tile grid, decode the
  split **before** WGM. Test 1 part, 4 interleaved and 4 round-robin, WGM +1, +8 and −4 including short bands.
  `P/Components/GSU.py:GSUOn.graWorkGroup`, `P/Components/WorkGroupMappingAlgos.py:DefaultWGM`.
- 140 A/B origins, 140 increments and 70 local loop counts agree for whole DU tiles, including remainders.
  Advance by DU × element bytes × (coalesced ? 1 : parts) on these K-contiguous inputs. Coalesced splits
  start after all previous splits' assigned iterations. `tools/graph_core.py:split_starts_k`,
  `P/Components/GSU.py:GSUOn.computeLoadSrd,graIncrements,calculateLoopNumIter` and
  `P/KernelWriterAssembly.py:calculateLoopNumIterOffsetGsu`.
- 432 local-count rotations agree with `tools/graph_core.py:effective_su,stagger_j` for mappings 0/1/3/4,
  batch index zero, requests (count,shift) = (0,0), (32,0), (16,2). These are packed-field tests, **not**
  default values or claims that every override is frontend-reachable. `P/KernelWriterAssembly.py:declareStaggerParms`.

**V/D. Refuse the following transfers on both ISAs.**

1. **Tail-folded K:** grouped K=1600, DU=128, coalesced g=4. Generated split origins [0,512,896,1280]
   vs graph [0,384,768,1152]. The former uses 13 tiles (loops 4/3/3/3), the latter 12. For tile 3, count
   32, shift 0 the rotations are [3,1,1,1], not a shared 1. Double K=50 without folding matches the floor
   origin calculation; do not generalize to tail handling. `P/SolutionStructs/Solution.py:4984,5021`,
   `P/KernelWriterAssembly.py:calculateLoopNumIter`, `indices.partial_K`.
2. **One mask across unequal splits:** even K=13×DU without a tail gives [3,1,1,1] on both paths.
   `effective_su` deliberately returns the *largest* split mask. That is not a per-split rotation; using it
   for every resident pair gives 3 everywhere (`tools/graph_core.py:mechanism_state`, `indices.unequal_splits`).
3. **Batch driver:** at eight loops and tile (0,0), mapping 2, batch index 0 returns 7 vs graph 0.
   Mapping 3 at index 1 gives 0 vs 5. The generated batch term requires more than two batch indices, not
   simply a nonzero batch index (`P/KernelWriterAssembly.py:8537,8542`, `indices.batch_drivers`).

### Host packing, USO and reductions

**V.** `T/host.sh` builds the current host with device generation off. `T/host.cpp:main,reductions,obstacles`
uses a mock **gfx1250** processor (unit-test fixture as in `TL/tests/LaunchDimGuard_test.cpp:257`), fixed
stagger (mapping 1, count 16, shift 2) and a synthetic float problem. `T/closure.py:host_checks` compares
packed words, admission, actual `solve` argument fields and refusal tokens; no buffers are submitted to a GPU.
See `G/closure.json:host` and `TL/src/ContractionSolution.cpp` (symbols below).

- `calculateAutoStaggerU,calculateInternalArgs,calculateGroupedAutoStaggerU`: strict clears all stagger fields.
  On the 16×2 tile grid, column mode at g=1 re-aims **and caps** to 2 starts (`02020001`), while the graph
  re-aim alone keeps 16. At g=4 count 16 survives. Mixed grouped 0/2 keeps 16 with driver 0; 1/2 clears
  stagger in both orders. Reject an inferred packet where the single-problem count clamp matters. The forced
  1201 column arm in this experiment is not evidence for the host clamp.
- `uniformSummationOrderSupported,uniformSummationOrderLaunchObstacle`: modes 1/2 reject GA0/1 at g=4,
  admit GA2/3/4; g=1 admits all five. These agree with `tools/graph_core.py:accumulation,apply_edit` in
  this fixture. Handwritten admission requires declaration and no baked stagger. Nine grouped Stream-K
  refusals cover atomic fixup, initial CD strides, packed C0/C1, WaveSplitK, MX format/block/MI-K and zero
  grid. The graph's blanket exclusions are conservative, not a biconditional.
- At g=4, strict `solve` packs `0000c004`. GA2 returns main plus conversion (`gsu=4`), GA3 one invocation
  with the supplied synchronizer field (`TL/src/ContractionSolution.cpp:2566,5517,5540`). **Even null was
  serialized** in this mock GA3 call. Require a valid synchronizer separately. This does not demonstrate a
  reachable null launch through the product frontend. Selection is not a memory-safety proof.
- `T/closure.py:reduction`, `P/KernelHelperNaming.py:initConversionKernelObjects`, `P/Components/GSU.py:1243,1739,1913`:
  GA2 emits six grouped and two double conversion source variants with partial reads; the hashes match across
  ISAs. GA3 grouped emits no such helper, three synchronizer argument load sites, two device-scope returning
  atomic decrements and 32 read-add loop labels. These are **static sites**, not dynamic operation counts.
  WorkspaceCheck is [4,0,4] grouped, [8,0,4] double. Do not infer a qualified helper ABI, buffer sizing,
  fence correctness or progress from matching source landmarks. No transfer for auto-GSU, untested layouts,
  unqualified reducers or work stealing.

**V/D. Hardware row not ready in this tree.** At `117f0c31d76`, no `gfx1260` family under
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full`, no native processor in
`TL/include/Tensile/AMDGPU.hpp:Processor` or `shared/origami/include/origami/hardware.hpp:architecture_t`.
`graph/graph-v2.json:arch.gfx1260` lacks public values for CU count, clock, peak rates, DRAM bandwidth,
bus width, MALL, L2, channels, granule and CU fill bytes/clock. `tools/graph_core.py:arch_of` refuses pricing.
Populate only from attributable public specifications; do not infer target constants from the mock, a sibling
SKU or these timings. This is S9.6 step 1 only; no rank, magnitude or hardware conclusion.

## Replay and provenance

**V. Final checks at `4661396bca6`.** `orchestration/bin/ptgate smoke` passed 780 tests in 31
suites (110 s, zero failed). The focused command below passed 29 tests. The Origami checks in the
[handoff](../handoff/origami-serial-l2.md) and 14 targeted `P/Tests/unit/test_TDMFuse.py` cases
also passed. These counts are not additive. All eight `graph/edits/codex-gfx1201-10-*.json` records
and 150 session rows in `orchestration/ledger/ledger.jsonl` are present. The four sets of timed
receipts contain 356 original, 264 confirmation, 353 traversal and 192 setup-issue jobs.

From `polymorphic-tensile/`, with the session commits available. The following are **CPU** commands.
They compare regenerated records to the registered bytes, without `--write` or `--ledger`. The packet
audits reconstruct transcripts, including output digests and event rows, from committed receipts.
Private binaries, full raw logs and process snapshots are not needed for these checks.

```sh
cpu=tools/gfx1201_10/cpu.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for module in release audit score record; do "$cpu" -m "gfx1201_10.$module" || exit; done
"$cpu" -m gfx1201_10.confirm audit
"$cpu" -m gfx1201_10.confirm_score
"$cpu" -m gfx1201_10.traversal_gate audit
"$cpu" -m gfx1201_10.traversal_run audit
"$cpu" -m gfx1201_10.traversal_score
"$cpu" -m gfx1201_10.issue_gate audit
"$cpu" -m gfx1201_10.issue_run audit
"$cpu" -m gfx1201_10.issue_score
"$cpu" -m unittest gfx1201_10.test_{audit,score,slices,traversal,followup,issue}
unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; exec orchestration/bin/ptgate smoke'
```

**V. Additional local dependencies.** `T/cpu.sh` hides the WSL device. `T/host.sh --build` builds
the mock host fixture; `"$cpu" -m gfx1201_10.closure` checks source and host artifacts. Census and
prices need the archived logic, full history, release and generator under `~/pt-build/gfx1201/release`
(`tools/gfx1201_9/panel.py:LIB`, `T/isa.py`). Reproduce with a fresh native directory, or omit
the build line to reuse a verified one. Run HIP-linked CPU tools with `/dev/dxg` hidden on WSL.

```sh
"$cpu" -m gfx1201_10.panel
"$cpu" -m gfx1201_10.traversal
"$cpu" -m gfx1201_10.single
"$cpu" -m gfx1201_10.issue_decode
export native=$HOME/pt-data/codex-gfx1201-10/native HIP_VISIBLE_DEVICES=-1
unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg
    tools/graph_origami/build.sh "$native" "$(git rev-parse 43941be1dd5)"
    export PYTHONPATH=tools:tools/demand:$native/py
    python3 -B -m gfx1201_10.predict
    python3 -B -m gfx1201_10.traversal_predict'
tools/gfx1201_10/issue.sh --build
```

**D. Collection provenance, not instructions to repeat a measured launch.** Assembly A/B:
`tools/gfx1201_9/remap.sh NEW_DIR --cases graph/gfx1201-10/panel.jsonl`. Probe builds:
`tools/gfx1201_9/build.sh DATA_DIR tools/gfx1201_10/checked.patch` and `T/wgm_build.sh`.
With `PYTHONPATH=tools:tools/demand`, `python3 -B -m gfx1201_10.<module>` invoked the original
`worker pilot`, `gates`, `release --write`, `worker run` (12-job target batches), and after the first
result `confirm run --batch 12`, `traversal_gate run --batch 16`, `traversal_run seal` and, after push,
`traversal_run run --batch 12`. S18 reused that binary via `issue_gate run --batch 16`, `issue_run seal`,
push, then `issue_run run --batch 12`. Use the recorded chunk boundaries, not a presumed fixed size.
The workers themselves take `orchestration/gpu-lock.sh`. Each timing release requires a distinct prior
push of its forecasts. Never regenerate over a sealed data directory.

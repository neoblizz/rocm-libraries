# Phase 9 adversarial review — December 17, 2026

CPU review only. Paths relative to `polymorphic-tensile/`. Dates are PST unless indicated.
An exposed case stays exposed even if refused, unscored, or later given a different shape.

## R1 — MI300X frame passes, not a freeze or timing verdict

`4626e62d637:graph/perfwave9/plan.json` (12:11:46, SHA-256
`40e4e0d3abaad6a0a6e5247bfed13d9a602661bc172eeb8f5939bd4edf51bcd7`):
778 distinct problems, UIDs, symbols and ELF main bodies across 20 type/layout bands.
Reproduce on the workstation from this directory:

```sh
git show 4626e62d637:polymorphic-tensile/graph/perfwave9/plan.json > "$OUT/plan.json"
python3 -B tools/review9_panel.py "$OUT/plan.json"
```

* `tools/review9_panel.py:prior,inspect_table,main`: verified all 78 local file digests
  across five release directories. Independently walked serialized exact-key tables,
  cross-checked solution UIDs, raw size mappings and code-object bytes, and built a
  connected-component search over UID, symbol digest and main-body digest. No sampled
  component intersects hard or soft identities from `graph/steer{5,6,7}/exposure-ledger.json`,
  underfill, detaxis, split8 (all 177), waves 1–3 (including wave-1 source and actual picks,
  and wave-2 mismatched dispatches), or the two pinned smoke transcripts. Shared macro-tile
  families are **not** held out. This is not semantic equivalence of differing ELF bodies
  or authentication of a remote deployment. The ELF parser `tools/codex_review_library.py:unbundle`
  is shared with the producer, not its index cache or exclusion code.
* `tools/review_starts.py:resolve` on serialized mappings agrees for 778/778;
  natural GSU 1–8 counts **415, 103, 58, 53, 59, 32, 29, 29**. 402 multi-start.
  Bare index is not a key (753 distinct). No inference from names, and no claim yet
  that actual launch packets, correctness, noise or held-out predictions pass.
* `17645748406` smoke failed at `tools/test_codex_graph2.py:Graph.test_catalog_recovery`;
  the `8fdc49043e8` catalog digest alone uncovered a second stale pin in
  `tools/test_handoff.py:PatternChecks.test_evidence_pins_and_product_links`. Notified
  tooling and handoff. The follow-up at `5b91e372868` already separates the split source
  `933285fba1d` from publication `02696087267` and checks both; adopted both pin changes
  here without changing the graph or relaxing the other products' evidence checks.

## R2 — automatic splits, smoke and counter controls

* `5b91e372868:tools/graph_core.py:resolved_gsu,regime,correctness,mechanism_state`:
  substituted each plan row's serialized `globalSplitU`, `globalAccumulation`, stagger,
  shift, mapping and prefetch into its cell. 777 requests were auto. No differences on
  778 rows vs explicit natural splits for any of those four calls. **But** the recovery
  path was still wrong: `trigger_effect(CELL, dict(CELL, GSU=1))` on
  `tools/test_graph_auto_gsu.py:CELL` (auto → 32) lost nothing; a target of 32 falsely
  added `SummationSplit`. Sent to tooling. Replayed `847a8f1dec9`: correctly loses
  `GlobalSplitU` and adds nothing respectively. This repairs classification of an edit,
  not a new timing experiment. See `graph/edits/codex-review-10-auto.json`.
* `425853cc349:orchestration/libsample/libsample_worker2.py:check,predict,uniform` now
  requires a clean client result and re-attested identity, reads the serialized size
  mapping and refuses a multi-split launch; not a license to score split runs or to claim
  wave-1 source coverage. Reported two distinct smoke import failures: wrong `panel`
  in `tools/codex_struct/test_struct.py` with global demand precedence, missing `guard`
  in `tools/chanphase/descriptive.py` without the fallback. Put each suite first.
* `python3 -B tools/review9_clock.py fb40be9df71 smoke` checks committed forecast,
  registry, staged sources, locked ledger, capture bytes, waves and device stamps.
  `d17956319a0` 12:13:04 precedes GPU 0 pool start 12:13:17.692 by recorded clocks;
  no assertion of clock synchronization. Confirmed the **failed** raw instrument:
  first 76-group mean count/duration 7.84088 vs observed 2.08206 GHz, last 304-group
  quad-scaled duty 3.62312. These are calibration diagnostics, not held-out GEMM data.
  The revised surplus rule is explicit in `fb40be9df71:notes/codex-busyrate9.md:R1`.

## R3 — gfx1201 frame and smoke follow-up

`python3 -B tools/review9_rdna.py daafdb1f540` independently checked the local release
against `graph/gfx1201-9/panel.jsonl` (SHA-256
`40adad44116aa0816480f7b7cade86b1d549122cb20e91df9eccb12441f53f29`).
264/264 distinct exact-key selections, serialized mapping digests, OFF/USO1 control
words and start counts matched. Closed index/UID/symbol/text/zero-stripped-text aliases
over the nonlegacy tables: zero intersections with prior keys, including 1,300 axis
registrations (1,242 text groups), both exposure tiers, candidates and wave ledgers.
TN/TT/NT/NN = 84/81/55/44. Dense 191, control 24, band8 16, band2 9, packM/N 12 each.
This checks registrations, not live rediscovery, timing or recovery.

`3e8caa901f7:orchestration/bin/ptgate` resolves the import collisions. Next baseline
failure at `tools/graph_origami/test_backend.py:inputs` (graph-v2 differs from
`e10dc9621408`) reported to tooling. No historical evidence pin relaxed here.

## S1 — chronology convention

Use the steering estimate at 12:19: **add 51.5 s to pool timestamps**, not to
workstation commits. Thus the smoke margin to pool start becomes +65.19 s; even raw
order agrees. This estimate is not a bound on clock skew. `tools/review9_watch.sh`
samples actual published fork tips from 12:22:55 onward; first observation is an
upper bound on publication time, not a claim to know the instant of a push. Check
tranche B separately from A, in particular for the clock-price forecast. Do not
credit work first observed after outcomes without independent provenance.

## R4 — prospective prices, packet replay and clock calibration

Run `python3 -B tools/review9_forecast.py ca39d019f5b` using the local packed
transcript. The forecast commit (12:23:42; observed on origin at 12:24:00) is **not**
the later worker or timing seal. Recomputed the UID hash rule, linkage to the plan,
command arguments, normalized packet digests, split/grid and traversal words, mode
gates, helper presence, endpoint ratios, nulls, physical aliases, and proposals.

* 6,288 serialized dispatches; A **585** kernels / 3,777 distinct ordered pairs;
  B **193** / 1,269. `tools/review9_forecast.py:load,check_job,main` matched all.
  SU0/USO1 share the AS pair, not two replications. AS and AC are distinct from A
  on 304 + 106 cases, including eight single-start cases. AG and ST share observations
  for 368 kernels. Distinct packets are not proof of a change in K order.
* Per GSU contrast: 558 WGM proposals, 205 unavailable, 15 below threshold. **11** of
  the latter still have a physically scheduled repair comparison. Keep those out of
  proposal hit rates. A physically timed alternative is not evidence of a rescue
  proposal. `ca39d019f5b:tools/perfwave9/schedule.py:repair,comparisons`.

`python3 -B tools/review9_clock.py 301c0b838cf clock`: `fb40be9df71` 12:16:33
precedes recorded pool start 12:16:46.663 (corrected margin +65.16 s). Replayed 896
dispatches, eight GPUs, common SKU, 750 W and clock metadata. All 896 profiler/event
ratios fail the 10% check. Per-GPU × fill median accuracy gates fail 7/32 at 256
iterations and 0/32 at 1,024. Do not equate profiled events with unprofiled costs.
Four pooled device-stamp medians **2.084904, 2.063777, 2.032275, 1.857129 GHz** at
76/152/228/304 groups exactly reproduce `graph/busyrate9/clocks.json` before rounding.
No GEMM label needed for the table. `301c0b838cf:shared/origami/src/origami/gemm.cpp:tile_latency_impl`
scales compute before overlap, not selection or an end-to-end multiplier.

`python3 -B tools/review9_score.py 301c0b838cf`: checked interpolation on all four
arms per historical split8 case. 43 admitted, 14 refused. USO1 forced-unsplit → split,
**calibration only**: stock and zero tied (median absolute log error .617007);
extension → rate .339550 → .305294, Spearman .962057 → .966738. Both hit 43/43
resolved directions and overstate the benefit by more than one floor 43/43.

## R5 — independent first results, 12:35 PST

**RDNA correction.** R3 checked the registration exclusion set only. The extra seven
archive index lists at `244e2b88f00:graph/gfx1201-9/archive.json` remove **40** more
bodies. `python3 -B tools/review9_rdna.py 244e2b88f00` reproduced the retained UID set
by independent alias propagation and the 1,300 forecast contrasts (224 bodies, 206
active). The forecast SHA-256 is `b678b7052bf478b994973ec0ffd488b9fadf2ac0ade367040d64f8a790226b7a`;
committed 12:28:56, observed 12:29:20. This verifies archive receipts, not completeness
of the untracked logs. Only the **224** are the prospective frame.

**MI300X chronology passes under S1.** Run `python3 -B tools/review9_gate.py 079c535fa8f`
and `python3 -B tools/review9_dp.py A1 B1` on the local copies of pool transcripts.
Gate, registry and six staged pins matched. `079c535fa8f:graph/perfwave9/freeze.json`
SHA-256 `707c7449a085c7f1a64c1ccb5aa792e39f5f0b0a43a62d0a9120f73328ff5dc4`, committed
12:30:55. First timed **batch** starts are conservative lower bounds on first timed slots:

| Lane | Pool PST | Corrected PST | Predecessor |
|---|---|---|---|
| A, 585 | 12:30:21.550 | 12:31:13.050 | +18.05 s after DP seal; raw clocks alone invert order |
| B, 193 | 12:32:35.540 | 12:33:27.040 | +77.04 s after release decision `40f857223da` |

The forecast itself (`ca39d019f5b`) was on origin by 12:24. The A seal was first
observed at 12:31:29; do not infer a pre-A **push** from that observation. For B, the
extra publication requirement passes even on raw clocks: independently observed
`4d4ab3faa9b` containing `c50bc78913c` on origin at **12:31:29**. Matched
`40f857223da:graph/perfwave9/release-b.json` to `graph/busyrate9/held.json` SHA-256
`e65a8f1db9f254681e654c6b2395a00db9c7aa8539fc9acfdc9e7ff1c60206f7` (12:30:47),
all and only B's 193 UIDs/bodies, each arm's clock by grid and all primary ratios.
Reported `1f8aeab90af:tools/perfwave9/worker.py:check` checks the release decision,
not its proof; the independent receipt closes this instance, not that guard gap.

**Gates and scores.** `tools/review9_gate.py:check_case` verified 54 untimed batches,
5,668 arms, 22,672 two-poison gates, 1,510 at-risk axis mismatches. Rechecked the same
counts across timed A+B, picked and bound index/UID/symbol, main/helper packet digests,
call counts, ordered pair list and eight alternating four-slot blocks. No substitution
found. `tools/review9_dp.py:blocks_from,logical`, `tools/review9_score.py:paired,score`:
median paired block ratios, max of the arms' median relative mirror gaps, strict
one-floor resolution, ties count as misses; midrank correlation and median absolute
natural-log error over **all** measured pairs. Stock ties zero throughout (undefined rho).

| Edit | Resolved / measured | Extension hits / resolved | Directional calls among resolved | rho | Extension / zero error |
|---|---:|---:|---:|---:|---:|
| GSU, shipped | 774/778 | 761/774 | 774 | .787297 | .197335 / .618214 |
| GSU, strict | 774/778 | 762/774 | 774 | .789932 | .192257 / .619865 |
| SU0 and USO1, shared observations | 111/410 | 3/111 | 6 | −.005447 | .006783 / .006704 |
| USO2 | 101/410 | 3/101 | 8 | −.034189 | .005268 / .005243 |

WGM proposals: shipped/strict hits 3/558 and 2/558, **0/553 actual losses rescued**
in either comparison. On B strict, rate vs extension: 191/192 hits each (193 total),
rho .814550 vs .797300; error .183721 vs .194522 (zero .637777). Shipped B .197430 vs
.211885 (zero .638161). Improvement of the median alone does not establish significance
or a calibrated price. Preliminary raw replay, not evidence of a production win.

## R6 — publication cross-check and local prefix

* Replayed R5 again against `00776d4e9d5:graph/perfwave9/dp-{A,B}.json` and
  `dp-{A,B}-pairs.jsonl` in that directory. `tools/review9_dp.py:transcript` verified
  batch transcript hashes, run boundaries, UID, signed change, noise floor, sample SD
  and log residual on all **5,046** distinct pairs. No missing or extra pair. R5 stands.
* `python3 -B tools/review9_events.py e50acbab848` matched the first two chunk hashes,
  normalized packet fields and output digest checks, reconstructed the rotating mirrors
  and A/A floor. Forecast `244e2b88f00`, protocol `d07377dd89f` 12:35:17, first timed
  case 12:35:23.136, all workstation clocks. Active strict/on **5/18** resolved, all
  losses, traffic tied zero at .005450 median absolute log error, no directional calls;
  sliding .005561. 3/5 inside noise, one faster, three strict checks pass. Prefix only.
* Full merge `547606d543b` with graphfix9 `3da32409cae`: `orchestration/bin/ptgate smoke`
  exit 0, 149 s, 27 suites, 650 passed. `orchestration/smoke.py:replay` isolates the
  historical graph and evaluator, not a change of production evidence hashes.

## R7 — S2 statistical replay and queue preflight

`python3 -B tools/review9_residual.py` reconstructs the steering covariates from
`ca39d019f5b` tiles, splits, GA, padded dimensions and cycles, not a steering export.
Outcomes use the checked `00776d4e9d5` pair logs. `3fe1b486f69` (12:26:08) and
`14230e0cd94` (12:28:34) predate A and B. Sent results to steering and busyrate9.

* **B strict:** 10,000 paired body resamples in plan order, seed 9304. Difference
  of median absolute log errors (rate − existing) **−.01080027**, percentile interval
  **[−.03262329, −.00108262]**. Matches `2ba8783ac5f:notes/codex-busyrate9.md`.
* **GSU shipped:** orient residual toward more splits. Correlation with the absolute
  nonzero change in fill +.46114 (739), dispatches per base cycle −.15159 (151),
  partial transfer per base cycle −.28228 (778). GA2/3 fill +.41287/+.55863;
  saturated residuals +.22871 (11) and −.43342 (28), not zero. GA3 removing an
  automatic split reverses the fill correlation (−.24087, 295). The pooled result
  does not identify a cause. Matches `92a4d241919:notes/claude-steer-9.md:S4.3`.
* **Queue:** `python3 -B tools/review9_queue.py 0169a6b6bc8` checked DP control
  UID, symbol and packet continuity, Q/W text distinction, dimensions, split/grid,
  workspace, tranche, digests and primary ratios. 771/778 plus seven explicit refusals;
  physical parts 1/2/3/4/6/8 = 413/125/50/102/53/28. Do not call all queues split.
  `tools/review9_gate.py:seal` checked `a0a1ecb9580:graph/perfwave9/sk-freeze.json`
  (12:45:49, `e3023fdd6a2a7ce45801fe4d1dd43f9d73598f956b573f315f86c26178fc916f`),
  staged pins and gate digest. This is a **new contrast on the DP frame**, not a new
  kernel holdout from DP. Prices committed 12:44:17 after the DP results.

## R8 — queue and RDNA timing replays

`python3 -B tools/review9_queue.py a0a1ecb9580 qa qb` on the workstation copies.
First measured batches (S1 clock correction) 12:46:05.883 / 12:47:09.111, i.e.
+16.883 / +80.111 s after the SK seal. Verified both tranches, all scheduled pair
orders, checked arguments and 13,676 gate records over 3,419 arms. `tools/review9_gate.py:check_case`
distinguishes incumbent PICK from derived EDIT, checks the actual BIND, and requires
every scheduled slot's call count. `tools/review9_dp.py:blocks_from,logical` and the
same R5 metrics give the following **prospective edit** scores (not fresh DP bodies).

| Contrast | Resolved / measured | Extension hits | rho | Extension / zero / stock error | Rescues / actual proposed losses |
|---|---:|---:|---:|---:|---:|
| Q/A | 675/771 | 612/675 | .367624 | .040501 / .074050 / .134603 | 13/370 |
| W/A | 718/771 | 669/718 | .417893 | .047660 / .099036 / .188172 | 9/425 |
| W/Q | 420/771 | 413/420 | .685251 | .008534 / .018466 / .018466 | 17/172 |

One-floor nonregression is not equivalence. The repair denominators exclude unproposed
arms and require a resolved trigger loss. A prediction of a slowdown can count as a
sign hit. None of these counts is a recommendation to enable work stealing.

`python3 -B tools/review9_events.py 1e844ee2f53` on the **complete** gfx1201 ledger:
19 chunks, 224/224 valid. Strict/on active 47/206 resolved, 45 slower, zero traffic
calls, undefined rank, error **.0130763** tied with zero. Of 45 losses, 21 recoveries
within noise and nine faster; 22 pass the stricter joint criterion. One-axis proposals
do not satisfy a two-axis requirement. Verified receipt bytes and recorded gates,
not private process snapshots, pinned clocks, or end-to-end packing cost.

## R9 — C frame, queue receipts and rate patch portability

* Repeat R1 using `c278defccdd:graph/perfwave9/c-plan.json` (SHA-256
  `5119dbe89424cbffa8deda20cef269835009e123b81b55f58ab5ca63bd70b0f6`).
  `tools/review9_panel.py:prior,main` covers the A/B incumbents and queue variants
  too. All 78 file hashes match. **512** distinct bodies across 20 bands, 296
  multi-start, 128 in each GA2/3 × natural GSU 1/>1 cell, no exposure collision.
  Frame only, **not** a price freeze or permission to time C.
* Repeated R8 against `c278defccdd:graph/perfwave9/sk-{A,B}.json` and adjacent
  pair logs. `tools/review9_queue.py:main` and `tools/review9_dp.py:transcript`
  verify batch digests, IDs, pair ratios, floors, deviations and residuals for all
  5,078 contrasts. Use 778 for attempted coverage and 771 for measured rates.
* `e95c663de72:handoff/origami-mechanisms/000*.patch`: in a disposable index,
  `git read-tree d4a29fdb585`, `git apply --cached` in numeric order, `git write-tree`
  yielded the claimed `125b7bb2d941e32637352d4daa41dc691fc4c6b4`. Portable series
  verified, not a fork ref update: `pt/handoff-origami-mechanisms` still at the base.

## R10 — S3 replication, D4 instrument and product checks

**Replication.** `python3 -B tools/review9_repeat.py 70c4d42df2e` verifies the
`0169a6b6bc8` SHA-256 rule over 3,777 raw A pairs, commands, order, shifted devices
and every published contrast. `39a5f0cd534` (12:50:47; observed on origin 12:50:54)
sealed `graph/perfwave9/repeat-freeze.json` SHA-256
`624b9d778dcf37b710b4c9fefbc1c06c22c2df3097e1ef5d78aaadfbd9880773`.
S1 corrected first batch 12:51:02.142, 8,460 gates, 2,115 arms. All **378** matched.

| Physical pairs | Median / p90 drift (pp) | Within max / sum of floors | Same sign / both resolved / first resolved |
|---|---:|---:|---:|
| All 378 | 1.056 / 5.466 | 229 / 271 | 236 / 242 / 278 |
| GSU 89 | 2.734 / 11.750 | 40 / 53 | 89 / 89 / 89 |
| SU/USO 51 | .339 / 1.567 | 46 / 48 | 7 / 9 / 16 |
| WGM 238 | .978 / 4.661 | 143 / 170 | 140 / 144 / 173 |

Do not use within-run mirror floors as cross-device error bounds. **107/378**
exceed even the sum. GSU sign replicates, not its size. Conditioning on both
resolving would hide seven initially resolved SU/USO cases that became ties.
Time and device changed together. Keep R out of primary counts.

**Probe.** `python3 -B tools/review9_clock.py 7b0205ff430 traffic` verifies
`8460a4856fc:graph/busyrate9/traffic.json` SHA-256
`d15b8916dcbaaaf9e931fc01228343dc7376609283413f1e0dd62ed30b28f0b4`, committed
12:53:14, observed 12:54:08, corrected pool start 12:54:17.443. Staged pins,
GPU 7, 750 W, order, 28 stamp records and 72 streaming records match.
`tools/busyrate9/traffic.cpp:ladder,bandwidth` uses generated data and a final
four-plane reference, not GEMM labels. Medians from stamped cycles/ticks alone
**2.06558, 1.71431, 1.43370, 1.22307 GHz**; paired median excess at 128 MiB
**14.139 µs**. All checked SDs and medians match `graph/busyrate9/stream.json`
(`8a96059568b2e2498a275b811543dea0b05dd7e0756caaa1b17421ea88a1c30f`). No A/B
magnitude needed. The −40.79% rate change is synthetic, not a GEMM constant.

**Handoff.** `python3 -B tools/review9_handoff.py 8dc6b9c51b2` checked refs,
build digests, test logs and raw receipts. Four product refs still unchanged at
`5ecc792883c`, `9640a3857e1`, `f64e8be3839`, `ee0657f88a4`, all descendants of
`9adc6cf7502`. Focused clients 25/23/25; store 43 each with private locale;
cap and transpose 31 each vs 30 on parents. Swizzle 53 vs 48 with five failures.
All 16 MI300X E1g transcripts byte-match `graph/detaxis/column-raw.json:attempts`.
Cell 38 duplicate protocol `86104a57d65` at 12:40:45, observed 12:41:08,
before S1 corrected row window 12:41:15.5. Reconstructed the four repeated
argument buffers per call and checked all 48 normalized launches against
`data/codex_handoff9_cell38_gfx942.csv:2–17`, including 32 explicit duplicate
axis passes. On gfx1201: 30 E1g outputs, six actual cap column checks and 234
transpose output digests agree. **Requalification only**, not new held-out
accuracy or evidence of latency parity. I checked existing runs, did not rerun GPUs.

## R11 — speedup calls and exposed-only GA2 preflight

**Correction to the interpretation, not the arithmetic.** Rerun R5 and R8 using
`tools/review9_score.py:score`. Count a gain call whenever the frozen extension's
primary delta is negative. Among those calls a win is below minus one floor and
a loss is above one floor. No new threshold, price or recovery rule.

| Contrast | Actual resolved wins | Gain calls | Wins / losses / ties on those calls |
|---|---:|---:|---:|
| GSU shipped | 13 | 12 | 5 / 5 / 2 |
| GSU strict | 13 | 12 | 6 / 5 / 1 |
| SU0 / USO1 (same pairs) | 74 | 0 | 0 / 0 / 0 |
| USO2 | 51 | 2 | 1 / 1 / 0 |
| Q/A | 31 | 46 | 7 / 39 / 0 |
| W/A | 21 | 40 | 6 / 34 / 0 |
| W/Q | 7 | 0 | 0 / 0 / 0 |

Shipped GSU ties an always-slower vote, strict beats it by **one**. A claimed
queue speedup is far more often a loss than a win. Notified steering and perfwave9.
These are conditional diagnostics, not a substitute for the registered metrics.

**D4 service frame.** `python3 -B tools/review9_service.py` checked
`ecb7af962e1:graph/busyrate9/service.json` SHA-256
`249e3292355600545215c412a18087e7aff8e6ddda76c96e255179da697d2cb2`.
Exactly **151** GA2 bodies from exposed A (61 unsplit, 47 split) and B (22, 21).
No C ID, symbol, UID or body. AG and ST arm hashes equal the serialized DP packets;
main + post reproduces each original extension price. Stream proxies recomputed
from `7b0205ff430` byte medians alone. Per-body scaling from measured unsplit
time is for attribution only, **not** a portable predictor.

## R12 — attribution precision and original-device repeat

`python3 -B tools/review9_service.py ~/pt-data/codex-busyrate9/service.jsonl`:
local bytes equal `4a6ebf42254:orchestration/ledger/busyrate9-service.jsonl`.
Commit `ecb7af962e1` 12:57:44, origin observation 12:58:25, corrected pool start
12:58:46.946. 55 batches, 604 arms, 2,416 gates, 19,328 component slots. All
302 unrounded budgets and precision masks checked against
`3c46caebc38:graph/busyrate9/attribution.jsonl` from reflected block means.

| Pair | Gap / main / post / unassigned medians (µs) | Full / main / post / joint passes out of 151 |
|---|---|---|
| AG | 19.146 / 9.309 / 10.691 / −1.535 | 74 / 137 / 151 / 70 |
| ST | 18.928 / 8.952 / 10.982 / −1.505 | 83 / 134 / 150 / 79 |

The medians need not add. Joint means both arms of every component within
the registered 5 µs precision screen. It does not bound instrumentation bias.
The measured post contribution alone does not close the gap. Precision scope
sent to steering and busyrate9; reflected in `3c46caebc38:notes/codex-busyrate9.md:R13`.

`python3 -B tools/review9_repeat.py 70c4d42df2e 7b8b581f33d`: seal
`f13a1753f0a:graph/perfwave9/repeat2-freeze.json` 13:03:11, SHA-256
`a2fb65495249fa2f84fe5049f94a0f2f37e56ced312834a926fc5b66570115b4`, corrected
first batch 13:03:42.712. Same 378 pairs back on A devices, all 8,460 gates
checked. A/R2 median **.914 pp**, p90 5.026, **95** outside summed floors,
six flips among 255 jointly resolved. R/R2 median 1.015, p90 7.771, **100**
outside, one flip among 240. The problem is not solely device assignment.

`python3 -B tools/review9_clock.py 3c46caebc38 array`: `4868d8d6942` leads
corrected start by 63.747 s but **reject**. Six aggregate rates exceed 2.2 GHz;
minimum simultaneous-load margin −1,111.759 µs at four steps, position 25.
Preserve failed evidence and do not pool it with another profile. R10 smoke
rerun: exit 0, 99 s, 27 suites and 650 tests passed.

## R13 — retry profiles and C incumbent prices

* `python3 -B tools/review9_clock.py 0d38609f0c2 cohort` verifies `b565d05f840`
  (13:05:17, +63.407 s to corrected start). Discard whole matched positions
  8/11 at four steps, 7/31 at 16, 20/29 at 32 on invalid groups or containment
  failure. The raw count of invalid groups is a device-program receipt, not
  separately recoverable from the per-die sums. All retained cells meet seven
  complete slots. Full-fill median GHz at pressure 0/.5/1/4 = **1.85713,
  1.28900, 1.20197, 1.08334**. No solo vs loaded change resolves. Reproduced
  all 16 knots of `graph/busyrate9/array-rates.json` without GEMM inputs.
* R12 command with `7ab0a949e39` appended: `c7f2eebceed` 13:08:13, corrected
  pool start 13:09:15.472. Exactly the 110 cases failing either precision screen,
  two more passes on original cards (880 arms, 3,520 gates). Verified every
  pooled budget and mask in `graph/busyrate9/repeat.jsonl`. Descriptive joint
  counts **142/151 AG, 144/151 ST**; gap ranges >5 µs on 11/10. These selected
  repeats cannot replace the original precision results or train a price.
* `python3 -B tools/review9_forecast.py 7280c1d7e95 ~/pt-data/codex-perfwave9/c-packed.tsv`:
  `graph/perfwave9/c-commitment.json` SHA-256
  `28cd7a4d6279b4d22b0b9f910739606e06fc3a7df6bda206986e1bc6898406f7`, committed
  13:10:56. Price SHA-256 `0a728f118d270fe146f71fe2e4f6a99b301667de8ab00b0471d6e5de23abf028`.
  All 4,384 serialized launches and arm ratios matched across 512 incumbents,
  3,230 physical pairs and 264 proposals per GSU mode. Independently reproduced
  the 52 hash-selected bodies / 359 pairs. This does not release the embargo.

## R14 — helper calibration, C gates and grouped negative control

* `python3 -B tools/review9_post.py abd3f1bceea`: `2f85540ebba` at 13:11:18
  before corrected start 13:12:21.353. `graph/busyrate9/post.json` SHA-256
  `020396b21be4a89b483142161d9cbc5a7f7b85d3dcfd4061228269055b1ccd40`.
  Reconstructed synthetic packets, actual split counts and helper bindings from
  serialized A/B arms. All **126** knots match medians across eight card medians
  of seven rotations. R10 incremental proxy minus measured median error +6.715 µs.
  `tools/busyrate9/post.cpp:packed,main,verify` uses synthetic partials, not
  evaluation GEMMs. The helper function is intentionally reused: disjointness is
  of GEMM main bodies, not of the shared post-processing code.
* `python3 -B tools/review9_gate.py 50ee0fae9f2`: blind gate seal 13:12:36,
  `graph/perfwave9/c-freeze.json` SHA-256
  `c7bc116f659d80ed0b0ca266d18eaf597990d9ac8a12e225a7a59b404b2b6756`.
  All 44 batches, 3,474 arms, 13,896 gates, zero protected failures; 1,081
  unprotected mismatches allowed. `abd3f1bceea:graph/busyrate9/c-packets.tsv`
  byte-matches the perfwave9 copy (`279c70e465392a283eff6ebc75041964e84c3c32603a5281d609fcc7da638f45`).
* **Withdraw the old grouped 8/8.** `5ecc792883c:projects/hipblaslt/clients/tests/src/grouped_matmul_gtest.cpp:2543`
  uses an uninitialized fresh reference. In `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/rocblaslt_grouped_matmul.cpp:782,893,927`
  the heuristic sets hints, missing hints prevent launch and USO is in the reuse
  comparison. `61f681ea6d0` queries only the fresh descriptor and discards its
  returned algorithm. Checked original, parent and repaired `grouped.out` SHA-256
  against `b5284ee67bb:graph/edits/codex-handoff9-refresh.json:grouped_gfx942`:
  16, 16 and 24 packets respectively, all `00000001/4c080001`. Eight valid fresh
  comparisons after repair, **0/8** discriminate stale reuse. No positive cache
  claim on these GPU cases. Handoff already retained and corrected the failure.

## R15 — S3 peer C release and diagnostic intervals

`python3 -B tools/review9_c.py 8f992552be3`: **release order passes**.
`1d39f7aea2a:graph/busyrate9/held-c.json` SHA-256
`6e16c1e39bfeb8742451adec3931af03690110fee1d0e28a0f96ee97d254e88a`, committed
13:22:03. At 13:22:19 a fetch returned `e36cc1210df` containing that commit and
perfwave at `41563821c43`. Independent producer observation at 13:22:29;
my exact-ID check at 13:22:37; `tools/review9_watch.sh` poll at 13:23:15;
`8f992552be3:graph/perfwave9/release-c.json` committed 13:23:31.
No missing, additional or duplicate IDs. Sent confirmation to steering and perfwave.

* Matched body, UID, GA, split counts, tile counts, packet digest and all stock
  and extension cycles on the **512** registrations. Recomputed every forecast
  ratio from arm costs. All four profile hashes match; F2 falls back to F1 on f32.
  `1d39f7aea2a:tools/busyrate9/reduction.py:profiles,pressure,inputs,price` uses
  probe inputs and native costs, not a fitted coefficient from A/B magnitudes.
  The mechanism was motivated by exposed data; C, not A/B, tests it. Primary:
  strict ST F2 minus F0 median absolute log error, paired body draws, seed 9315.
* `python3 -B tools/review9_clusters.py 41563821c43 dp sk` expands the sampled
  rows rather than using a weighted median. All **48** paired intervals and points
  match (eight labels × all/new × three contrasts; 10,000 draws, seed 9420918).
  Shipped GSU sign advantage vs always-slower 0 pp [−1.16,+1.04], Q/A −4.74
  [−7.10,−2.60]. These intervals describe typed-macro resampling, not run drift.

## R16 — C primary misses, despite lower point error

`python3 -B tools/review9_c.py 8f992552be3 747badb1544 ~/pt-data/codex-perfwave9/C2`
checks the paired raw replay. The initial controller refusal is reported in
`58f70794b42:notes/codex-perfwave9.md:Controller refusal`; independently checked
the shadowed replica variable in `8f992552be3:tools/perfwave9/worker.py:check`.
`58f70794b42:graph/perfwave9/c-launch.json` (13:25:08; SHA-256
`f031cc212122fc4a803af238bc653879e6156064612ef4fdcaa3bf6f491db75d`)
changes **only** the staged worker hash vs the R14 seal. Start 13:24:41.864
pool PST → **13:25:33.364** on S1, 25.364 s after amendment. Same receipt,
predictions, admissions and sample. All eight exits successful. 36 primary
batches finished before the 13 same-GPU replica batches. Checked 15,352 gates
across 3,838 arms. No protected failure. All 3,230 primary pairs match the
published IDs, signed changes, floors and sample SDs.

**Registered strict GSU inference** (`1d39f7aea2a:graph/busyrate9/held-c.json:primary`):
512/512, no floor filter, body resampling in plan order, 10,000 draws, seed 9315.

| Difference of median absolute log errors | Estimate | Paired percentile 95% interval |
|---|---:|---:|
| F2 − F0, primary | −.02665452 | [−.07078024, +.00616582] |
| F1 − F0, reduction | +.06314947 | [+.01784724, +.09363080] |
| F2 − F1, pressure | −.08980399 | [−.11282559, −.06230250] |

Strict errors zero/stock .59917, extension .23573, F0 .21988, F1 .28303,
F2 .19322. F2 improves on F1, but **the upper bound vs F0 is positive**.
No demonstrated primary improvement. Shipped AG F0/F2 .22275/.19891.
In **each** GSU mode F2 hits 500/512 vs always-slower 509/512 and extension
503/512. **All nine F2 gain calls lose; all three actual wins missed.**
WGM rescues 0/263 in each. No basis for automatic enablement. Sent to all
three affected sessions before publication of the peer analysis.

On 360 distinct SU0/USO1 changes, extension 0/72 resolved signs vs F2 6/72;
median errors .004356/.004339 vs zero .004356. USO2 8/84 vs 14/84,
.005115/.005053 vs zero .005120. Repeats never pooled: **53/359** beyond
summed floors within-session. Leave-own-UID-out drift + small-effect repeat
confirmation reproduces `747badb1544:graph/perfwave9/c-noise.json:checks`:
508 per GSU mode, 18 SU0/USO1, 24 USO2 survive. This last screen excludes
unreplicated small effects by construction. Not a new primary or weight fit.

## R17 — S4 confirmatory frame and published handoff

**C primary still failed.** Repeated R16 against all 3,230 peer pair rows in
`9ce308ba6eb:graph/busyrate9/c-pairs.jsonl`. Per-contrast frozen prices and
observations match. On strict C, F0 → F2 errors **.15973 → .07664** (GA2 add),
**.48266 → .15613** (GA2 remove), but **.17000 → .23779** and **.18614 → .36260**
on GA3. Each n=128. `python3 -B tools/review9_clusters.py 44ed41626d4 c` also
matched all 30 cluster intervals. Do not turn a favorable subgroup into a claim
about all splits. D tests the GA2 hypothesis, separately, not a pooled rescue.

**D frame.** `a7115e3d818:graph/perfwave9/d-plan.json`, SHA-256
`2b0b16f56577dfeacc035d75bde8c049da6f62a7d488a4849e7757a2211207c4`.
Repeat R1 with this blob named `d-plan.json`. `tools/review9_panel.py:prior,main`
now explicitly includes historical problem keys and sources as well as the alias
closure. Reran C and D: 78 release file digests each, zero hits by UID, symbol,
main body **or** problem. D excludes C, A/B, queue variants and the R1 panels.
186 unique GA2 bodies (105 natural single, 81 split), five bands, 158 multi-start.
`9e03d82736b:notes/codex-busyrate9.md:One D primary` preregisters seed **9327**.

**Revised series** (`f3abe8fe3f3:graph/edits/codex-handoff9-refresh.json:measured_delta.r9`):
new `-r9` refs E1g `156bbf1b7e8`, cap `d981f1121de`, transpose `7a02125b068`.
Verified origin hashes and `git diff --numstat` vs R10 originals. Each descends
from `61f681ea6d0` and adds only the seven grouped-test lines. Original refs
unchanged. All three local host digests and MI300X grouped stdout digests match.
Focused clients 25/23/25, store 43 each, coverage on cap/transpose 31 vs 30.
All 72 grouped packets show the same controls, zero discriminating transitions.
This fixes a reference test, not device behavior or the original performance gap.

## R18 — separate GA2 confirmation: publication before release

**C primary failed.** No C or D labels in the D price path. Replayed:

```sh
python3 -B tools/review9_forecast.py b2bc00a049a ~/pt-data/codex-perfwave9/d-packed.tsv
python3 -B tools/review9_gate.py f3c9ea955e3
python3 -B tools/review9_d.py 597d43f9400 1f30bd53335
```

- `b2bc00a049a:graph/perfwave9/d-prices.json` and serialized packets:
  1,903 packets, 1,428 physical comparisons, 20 repeat UIDs (144 pairs).
  `f3c9ea955e3:graph/perfwave9/d-freeze.json` 13:42:49 PST: 16 blind
  batches, 5,088 controls on 1,272 arms; 633 mismatches on unprotected
  axes only, none on the required axes.
- `597d43f9400:graph/busyrate9/held-d.json` SHA-256
  `76cafca3c638a0765694da91b0630cd5658994866d70917b01f267882dcb4eda`.
  Committed 13:45:01, fetched by reviewer by 13:45:10 (perfwave still
  `f3c9ea955e3`). `1f30bd53335:graph/perfwave9/release-d.json` observed
  13:45:22, released 13:46:15. Exact new 186 IDs, UIDs and bodies.
- `tools/review9_c.py:verify_peer` compares all 15 price source files
  byte-for-byte via SHA-256 against `1d39f7aea2a`, four probe profiles,
  native pins, constants, graph paths, stock and extension. D's new I/O
  wrapper `597d43f9400:tools/busyrate9/forecast_d.py:predict_d` invokes
  the unchanged C endpoint. All comparator cycles and nested ratios checked.
  Same paired plan-order statistic, fresh seed 9327, 10,000 draws. Sent
  pre-release observation to perfwave and steering. First batch checked separately.

## R19 — C failed; D confirms GA2 magnitude, not enablement

**C remains a failed primary** (R16). Separate confirmation on D1 only.
Source: `~/pt-data/codex-perfwave9/D1/gpu*.{json,out}`, `597d43f9400:graph/busyrate9/held-d.json:primary,rows`.
First timed batch 13:45:57.536 pool PST → **13:46:49.036** on S1, 34.036 s
after release and before 16:30. Eight successful exits. Eight primary batches,
seven replica batches. Recomputed 1,428 physical comparisons from primary slots,
144 more from separate repeats. **10/144** outside summed within-run floors.

Strict GSU, all 186 D bodies once in plan order (`tools/review9_c.py:infer`):

| Difference of median absolute log errors | Estimate | Paired percentile 95% interval |
|---|---:|---:|
| F2 − F0, primary | −.11942269 | [−.19159846, −.02925809] |
| F1 − F0 | −.00616312 | [−.06972085, +.07496350] |
| F2 − F1 | −.11325957 | [−.14754387, −.07425677] |

Median errors stock/zero .76895, extension .32712, F0 .29953, F1 .29337,
F2 .18011. F0 → F2 .15846 → .12416 on 105 additions and .53177 → .19607
on 81 removals. **No winning edit in either GSU mode**: always-slower
186/186, F2 184/186, both F2 gain calls lose, WGM rescues 0/77 in each.
The strict rank correlation .93774 does not imply a usable enable rule.
Sent the independent findings to both producers and steering.

**Post hoc sensitivity only**, not another success criterion. Resample
complete typed macros uniformly 10,000 times with replacement, methods paired,
seed 9420918. F2−F0 interval on C (370 families) [−.07684,+.01179]; on D
(112 families) [−.19741,−.02363]. Neither verdict changes. D tests new
bodies in **existing** families only; it says nothing about GA3 or gfx1260.

## R20 — published receipt cross-check and recommendation

**C failed. D separately confirms GA2 magnitude only.** Neither producer
pooled C and D (`ad88035f208:notes/codex-perfwave9.md:P18`,
`4e827e9fb68:notes/codex-busyrate9.md:R25`). Reproduce from this directory:

```sh
python3 -B tools/review9_d.py 597d43f9400 1f30bd53335 ad88035f208 ~/pt-data/codex-perfwave9/D1
python3 -B tools/review9_clusters.py ad88035f208 d
```

`ad88035f208:graph/perfwave9/d-D.json` SHA-256
`ba273b05268b5a3b402359e00a2e42bfdbb2744915c8c4cf06622a9f3bca52fd`.
R19 matches all 1,428 published pairs (UID, observed change, floor, sample SD),
raw batch digests and 750 W metadata. With P18's more precise +51.959 s
offset the first batch is 13:46:49.495 PST, same release verdict as S1.
Checked 5,616 timed gates across 1,404 arms including repeats. All 699
mismatches are on unprotected axes. Replayed `d-noise.json:checks`: all
186 GSU effects in each mode survive the sensitivity screen but only 3
SU0/USO1 and 8 USO2 do. `d-uncertainty.json:edits`: all 15 supported
intervals match; the five new-family cuts have no data, not zero error.

**Recommendation:** keep the GA2 F2 path as a scoped error estimate for
same-incumbent edits. Do not automatically enable an edit from this score.
Keep GA3, queue, and RDNA recovery evidence separate. Carry mirror and
repeat drift together for small effects. No reviewer measurements, model
changes, substitutions or tuning. The automatic-GSU trigger correction in
R2 is structural; its zero-delta identity is not a measured speedup.

`24895c9eac7:notes/claude-steer-9.md:S8.6` also separates both primaries
and limits support to the combined GA2 estimate. Sent a citation correction:
R19, not the pre-timing R18, contains the D bootstrap. Smoke after D:
`orchestration/bin/ptgate smoke` exit 0 in 120 s, 27 suites, 650 passed.

## R21 — S5, review scope extended

Reran R20 with `27118cb7352` appended to the D replay command. All 1,428
`graph/busyrate9/d-pairs.jsonl` rows agree with the first-pass slots and
frozen method prices (`tools/review9_c.py:peer_pairs`). Steering corrected
the citation at `030c1a7a150:notes/claude-steer-9.md:S8.6`.

`tools/review9_history.sh` counts possible host or credential indicators in
added patch lines, including intermediate changes; no matched text printed.
Initial pass: zero flags for seven session branches and eight product series
(phase base `17645748406`, product base `9adc6cf7502`). A pattern scan is not
a proof of absence. Remaining S5 checks: E is a CPU-only holdout for phase 10;
GA3 probes are calibration only, never prices on E. No reviewer GPU work.

## R22 — phase-10 E registration only; no price or measurement

S5.1: merged `c9f2eda0f4e` via `940c5c6b5be`, ledger union 59 + 99 →
120 distinct entries. `orchestration/bin/ptgate smoke`: 667 passed, 28 suites,
104 s. A pull attempted to replay the already-merged history; aborted that
rebase, verified the tested merge ancestor and pushed fast-forward only.

`2301a8476b9:graph/perfwave9/e-plan.json` SHA-256
`c70dd922bd589a06d4fa94303a17cffb2283715837ce602fe11ebce1cbe15cdc`.
Used R1's procedure with `e-plan.json`, now including all A/B, C, D and
queue aliases. Reverified D as a control. E: all 78 image hashes, 506
incumbents in 19 bands, 160 multi-start, 63 rows on novel typed macros.
No UID, symbol, main-body or problem overlap. Exact GA3 cells 1→2, 2→1,
4→1, 8→1: 128, 128, 128, 122. The short cell is not padded. Seed 9420917.
`2301a8476b9:tools/perfwave9/panel_e.py:draw` is registration only.

`python3 -B tools/review9_embargo.py b509b91d684 1492b988ab9 30524bc7158 3b0b6a07f38 0ba8cdd0e0a`
searches tracked project snapshots for 2,024 UID, symbol, body and case
tokens. Positive control: only E's own registration at `2301a8476b9` and
its merge; zero files at the other snapshots. No timing or pricing evidence
for E. The search supplements, not replaces, the resolved alias check.

## R23 — synthetic GA3 calibration freeze; failed run excluded

`python3 -B tools/review9_inline.py` verifies `6c87faa0066:graph/busyrate9/inline.json`
SHA-256 `acdebaeafffb1ac9fbd9eba1f4a5e4aea65ccfe48004a30c2bf2551339914a40`,
committed 14:08:30 PST. Checked all 883 synthetic shapes and arguments against
the serialized strict S/T launch words, tile grids and widths, **only**
477 A, 150 B and 256 C. No E rows. Recomputed each predicted component
for 3,532 controls from geometry, not GEMM outcomes. Predicted median F−W
in µs: fixed2 1.47374, elect2 2.28706 (counterfactual), elect4 3.13398,
elect8 4.88833. These are synthetic probe predictions, not GEMM deltas.

**Clarification sent** to busyrate9: `tools/busyrate9/inline.cpp:107,129–130,162–165`
at that freeze writes output D only for F, for both fixed and elected
variants. E here means election, not the holdout; it verifies untouched
poison. F−E includes the store exactly once (`inline.py:price`).
`~/pt-data/codex-busyrate9/inline-refusal.jsonl:26` reports eight nonzero
exits; no partial observations from that attempt qualify as calibration.

## R24 — calibration populations and prices, not a held-out test

`python3 -B tools/review9_splits.py` checks `6126bfe0f44:graph/perfwave9/inline-prices.json`
SHA-256 `3a3c4c23da0bd45332b099ed65fb16ff522cf900b9e63413441ee2e72ae58500`.
Exact R23 exposed 883, **zero** E. Reconstructed admitted splits from K,
DepthU and 32-element minimum; checked all 3,746 serialized mains, split
bits, UID/index, symbol, grid, traversal, width, workspace and launch
digests. 104 allocations above 256 MiB. 208 aliases equal natural S,
excluded from timing against themselves. 3,716 physical contrasts; ratio
arithmetic matches on every method. `tools/perfwave9/inline_price.py:calculate,price`
uses the pre-C clock ladder (hash verified); no measured GEMM labels.
Predicted median F0 one→2/4/8 changes +101.22/+365.42/+807.08% on natural
one (460/460/251), −39.39/−35.41/+5.24% on natural splits (423 each).
Do not compare unmatched 8-way support to the full other cells.

`tools/review9_inline.py:retry` checked both further freezes. Cycle retry
`7ec64290514:graph/busyrate9/inlinecycle.json` was itself refused. The
audited retry `df57bc8fcea:graph/busyrate9/inlineaudit.json` binds both
refusals, R23 prices and identical per-GPU arguments. SHA-256
`82077f8265cd57b453029978889845abb6b28baea9a5871069b79865436285f2`.
`df57bc8fcea:tools/busyrate9/inline.cpp:measure` permits two additional
diagnostic dispatches per invalid stamped slot, not retries of any of
the 42 event measurements. Approval of that design is not a result.

## R25 — first-pass refusals, re-attestation and synthetic events

`python3 -B tools/review9_splits.py ~/pt-data/codex-perfwave9/{igates,igates2}`.
First pass (`af93c27d95e:graph/perfwave9/inline-refusal.json:rows`):
695 complete, 12,100 clean controls. **188 STATUS 3 refusals**, 146 at
four and 42 at eight. Of those, 177 were natural-one. Every first refusal
fit 256 MiB. Flagged the support shift to perfwave and steering before
admission; the first pass is now entirely superseded.

Verified `5ecc792883c:projects/hipblaslt/tensilelite/include/Tensile/ContractionTaskPredicates.hpp:WorkspaceCheck::operator()`.
At g > 1 here, reject **logical** 4·M·N·g > 128 MiB, not padded bytes.
`tools/review9_splits.py:eligible` reconstructs every first refusal,
292 total excluded arms including unattempted arms, and all surviving
serialized command fields and pair order in `af93c27d95e:graph/perfwave9/inline-run.json`.
Padded bytes would falsely exclude three. Replayed all 13,816 new controls
on 3,454 arms; **zero** failures, 883 bodies, 3,411 eligible pairs. This is
a constraint on the existing launch, not a fitted performance threshold.

**Synthetic only.** Extract `6440ea1e7bd:polymorphic-tensile/orchestration/ledger/busyrate9-inlineaudit.jsonl`
and pass its path to `python3 -B tools/review9_inline.py`. S1-corrected
first timed start 14:18:46.361 after 14:17:39 freeze, eight 750 W exits
successful. 17 diagnostic rejections, none of the 42 event slots per
variant resampled. All 3,532 rows in `graph/busyrate9/inline-events.jsonl`
match on device, identity, predicted F−W, all three differences and floor.
Median measured F−W (µs) fixed2 25.64537, elect2 22.33104, elect4 36.30809,
elect8 64.82850. These differ sharply from R23. This scalar synthetic
handoff is **not** the shipped GEMM instruction sequence; do not assign
the full residual to atomic latency or use GEMM labels as constants.

## R26 — observed split curves; calibration, never candidate selection

`python3 -B tools/review9_splits.py ~/pt-data/codex-perfwave9/I1`:
`380f41c9e88:graph/perfwave9/inline-freeze.json` SHA-256
`668b9dde75aa23cc461b9f5b353f3c80d548419be49aa8401ac0a30d22c07122`,
committed 14:23:39, S1-corrected first batch 14:23:56.169 PST. Eight
successful exits at 750 W, 13,816 clean gates, 3,411 physical pairs.
Reversed S→1 within each block, **not** by reciprocating its median.
Both from-natural and from-one views contain 2,363 contrasts. Do not
add them or use these exposed labels to fit a price.

Matched support only; median latency changes in percent from one split
to 2/4/8, measured and frozen F0, respectively:

| Incumbent | Bodies | Measured | F0 |
|---|---:|---:|---:|
| Natural one | 116 | +36.78 / +99.00 / +185.84 | +40.45 / +158.05 / +584.05 |
| Natural split | 412 | −31.06 / −31.10 / −20.87 | −39.42 / −35.86 / +4.98 |

At eight, F0 overstates median cost on both, even reversing the sign of
the second median. The large synthetic F−W does not justify simply adding
that cost to F0. Sent to both teams and steering. This is evidence from
already exposed A/B/C only; no E estimate and no enablement decision.

## R27 — published split-count results and chronology caveat

Reran R26 after `d1497e1ee7d:graph/perfwave9/inline-I-pairs.jsonl` arrived.
All 3,411 physical pairs match on device, identity, prices, observations,
floors and sample SD. All reverse S1 observations and SDs match. The
published `inline-I.json` receipt agrees on start, end and batch hashes.
The run-specific +53.315 s clock offset (`notes/codex-perfwave9.md:P20`)
places the first batch at 14:23:57.983, still after the 14:23:39 freeze.

**Not blind.** The R30b diagnostic mapping at `0817fd8a25b:notes/codex-busyrate9.md`
(14:27:13) predates the 14:27:44 paired result commit, not the raw timing
or availability of my common-support summaries, sent at 14:26:58. I cannot
attest when the recipient read them. Flagged to both steering and busyrate9:
keep R30b post hoc. This affects neither the original prospective split
prices nor any C/D endpoint. `ptgate smoke` again passed all 667 in 101 s.

## R28 — post-hoc mapping; no independent GA3 validation

`python3 -B tools/review9_mapping.py` reads the exposed packet bills
(`917600935d9:graph/busyrate9/p20-bills.jsonl`), synthetic events (R25)
and physical pairs (R27). All 3,454 F0 endpoints match the original
price file. C's 512 GA3 strict controls reproduce frozen nested cycles.
No coefficient is solved for. Using the R30b definitions from `0817fd8a25b`,
the within-case 8-minus-4 handoff proxy and implied F2 residual move
together on 504/528 signs, Spearman .66346. Median increments 10.188 and
6.168 µs. Only 277/528 are both positive and within a factor of two.
Beyond both summed floors 450/465 signs agree. Co-movement on exposed
cases cannot establish attribution, transfer a constant, or validate a
GA3 graph edge. Leave the 506 E incumbents untouched.

**Process correction (S6):** while a peer forecast is open, label summaries
go only to the measuring session and steering. This applies to phase 10 too.

## R29 — final review, December 17

**Verdict: C failed. D confirmed GA2 magnitude on represented geometries
only. No automatic enablement.** GA3 still needs attribution on the real
kernel before changing a price; synthetic stage latency is not a substitute.
WGM did not rescue resolved GSU losses. Keep the incumbent and test a
specific graph edit, not alternative kernels. See R16–R20 for held-out
results, R25–R28 for calibration and the exposure caveat.

`sessions/<target>/STATUS.md` at final perfwave9 `16e99ecf382` and busyrate9
`8feabed87aa`: both DONE. `37a35413c1e:notes/codex-busyrate9.md:R30d`
matches R28. Reconstructed `7ccc92c2d24:notes/codex-perfwave9.md:P23`
feasibility selection from R25 retained commands: filter natural g to
1/2/4/8, require all four values, then largest M·N·K, ascending case ID.
116/198 eligible natural-one/split; both choices reproduce exactly and
are exposed C, not E. P23 reports untimed stochastic PC mapping, not
durations. The missing results file and unavailable ATT decoder preclude
any stronger claim. No reviewer GPU work or access to private profiler data.

Final `tools/review9_embargo.py` scan on both producer tips, steering
`cfa1fb55fb8` and reviewer `49c9e7af76d`: only E's registration matched.
`tools/review9_history.sh`: zero flags over seven session and eight handoff
branches; replicated the finalize host scan on those session tips, no
old base or hits. Other DONE targets: graphfix `d1625287488`, gfx1201
`4b64a2331be`, handoff `8b77e09d88f`. `orchestration/bin/ptgate smoke`
on the merged reviewer tree: 28 suites, 667 passed, exit 0 in 122 seconds.

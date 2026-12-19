# Phase 12 independent review · December 18, 2026

Paths relative to `polymorphic-tensile/`. This is a review, not a new
price, forecast, experiment or recommendation to dispatch a different kernel.

## R1 — fix the P2 precision denominator before registration

**Verified.** `python3 -B tools/review11_score.py 972265e34ed --signs`
replays `graph/eval11/*-{release.json,labels.jsonl}` (L3–L14 scored static
panels; see `notes/codex-review-12.md:R100`). Across 3,402 removals,
3,279 resolved, 448 resolved gains. Fp/F0 called 144 gains: 73 wins,
56 losses and **15 unresolved**. Net hits vs always slower is +17 on
resolved rows. The S33 precision target comes from 73/144 = .50694,
not 73/129 = .56589. Recall is 73/448 = .16295.

**Correction sent to evaluation and steering.** `dd1310222d1:notes/codex-eval12.md:E1`
puts the primary on resolved removals and mentions all-call precision
as an additional report. Explicitly gate precision on **all** calls,
including unresolved, separately from resolved-only paired hits. Passing
the rounded .16 recall threshold alone need not beat exact historical
recall. Report both. This is a benchmark, not a matched comparison to
the old mix or old clock (`1a9376c4227:notes/codex-model12.md:M0` uses
Fp8 for fp8 GA3). Specify zero handling: `tools/eval10/score.py:audit_method`
counts a strict positive product. Under that rule clipping negatives to
zero can only lose or tie sign hits. Binary gain vs non-gain is a different
estimand. No new labels consulted.

## R2 — legacy Slurm product-name bypass is not a phase-12 witness

**Code, not a failed run.** `692c9525a1f:notes/codex-burst12.md:C0`
requires PCI evidence even for named cards. At `972265e34ed`,
`orchestration/slurm_worker.py:admit,binding,binding_matches` collects
PCI on gfx1201 only for the generic product, and the named device can
pass without `product_witness`. D21c requires proof even for a named
MI300X; the legacy path without D21c is insufficient. MI355X cannot
pass this worker's `binding` at all. Require the selected HIP/SMI bus
and sysfs vendor/device/revision at admission **and every payload**,
not just a discovery job. Test missing and altered revision on named
cards. Relayed to burst and steering. No claim about unsubmitted work.

## R3 — K2 has at most 32 distinct problems, not 32–47 observations

**Replayed.** With `/dev/dxg` masked, `python3 -B tools/review11_sk.py
972265e34ed --offer 972265e34ed` verifies the 171,128-entry prior
catalog, closure `878262616628`, 64 exposed cases, 771-key offer and
168 parallel + 88 tree draw. On 3,093 pairs there are **1,241** stock
refusals, **800** finite hint exceptions and **1,052** zero-hint pairs.
Do not conflate the first two exclusion reasons or impute a missing cost.
Filtering `graph/sk11/l15-supply.json:rows` to parallel and removing
any `uid,symbol,body,code,problem` intersection with the L15 plan leaves
47 keys (TN 16, NN 15, TT 9, NT 7) but only **32** distinct problem keys.
That confirms E1, not the expected range in `651d842d7eb:notes/claude-steer-12.md:D2.4`.
It is an upper bound before extended alias closure, other panels and D27,
not an admitted panel. Relayed to steering, model and evaluation.

## R4 — chronology, long-stratum admission and fallback semantics

**Verified.** `651d842d7eb:notes/claude-steer-12.md:S0,S1` binds the
all-call precision denominator (R1), but its 06:14:59 PST commit precedes
the stated 06:16 probes, 06:20 utilization cutoff and 06:25 heading. The
first eight private `pool-use.jsonl` samples, 06:07:46–06:15:16, show zero
use and no owners. No continuous-idle or lock-state inference. Use actual
observation times and a measured clock offset for freeze ordering.

**Prospective corrections.** D2.3's predicted-S split must not use a
forecast as a shortcut around D27. Preregister and preflight a parent set
before forecasting S, fix the cut and deterministic stratum draw before
applying it, and retain both strata. D1 calls for F0 elsewhere, whereas
`5fcb404f1a5:tools/model12/pricing.py:default,calculate` returns null
outside adoption. Explicitly name any valid F0 comparator; missing is
not a zero delta. Relayed to steering and both affected sessions. D6
transfers P3b to fabric12; audit its inputs as well as model12's.

## R5 — prior exposure closure matches, including the retired draw

**Replayed.** `python3 -B tools/review12_exposure.py 0276921fb1e`
uses the digest-bound directory from `graph/eval12/history.json`,
but independently traverses the aliases as an undirected graph, not
the evaluator's iterative table scan. It checks the old registry, A,
GF, W, L3–9, L11–14 (including refused L12), proof ledgers, the 64
exposed SK3 rows and L15. Closure `f65fc30a5235` matches: 51,799
numeric UIDs, 25,798 symbols, 24,939 padded and 23,212 trimmed bodies,
24,680 problems. These are exclusions, **not** held-out coverage.
R3 survives this closure; tree separately has 24 keys/18 problems.
The command accepts successive panel names to test exposures and
within-draw transitive aliases. It does not prove live top-one identity.

## R6 — mandatory PCI guard repaired; inventory is not a profiler pass

**Verified.** `e2d0b7d3a33:orchestration/bin/ptslurm:submit` exports
the new campaign. Its `orchestration/slurm_worker.py:inventory,main,admit,binding`
requires PCI even on named devices in this campaign. On a `git archive`
of that revision, masked `python3 -B -m pytest -q orchestration/tests/test_slurm.py`
passed all 27 tests, including wrong and missing PCI evidence.
`python3 -B tools/review12_pci.py e2d0b7d3a33 r12-inventory` independently
matches the worker, job 68907463, HIP/SMI bus map and sysfs records on
both devices (1002:7550:c0, 304 W, 64 CU), on a node distinct from
both earlier venues. Receipt `59b05038e1d81e00` matches
`cb7579757f3:notes/codex-burst12.md:C2`. Exit 3 on the event listing
is **not** a successful counter trial. Do not count it as qualification.

## R7 — R4 clock correction and predicted-S boundary

`c0abdd81c2a:notes/claude-steer-12.md:S0,S1` corrects the future times.
`671aebfb541:tools/model12/pricing.py:default,long_ga3,screen` now
routes other supported GA2 to F0 and sends only S to the LK backend.
The inclusive 262,144-cycle cut is independently traceable to
`tools/ga3_10/clock_read.py:FLOOR`; divided by
`tools/ga3_10/frontier.py:CYCLES_PER_US` it is 124.830476 µs. This
is a predicted-duration stratum, not an observed-clock filter. The
command still needs its upstream parent registration and D27 evidence.

## R8 — equal SG caps are not equal observed strata

**Contract audit, sent before draws.** `c0abdd81c2a:notes/claude-steer-12.md:D2,D3,D6`
and `0276921fb1e:notes/codex-eval12.md:E2` agree on no backfill. Equal
caps do not create a balanced test if one side runs short. Name the
actual mixture; an fp8-only draw cannot support a non-fp8 statement.
Lock the primary as +1 for a resolved correct gain call, −1 for a
resolved false gain call, 0 otherwise, divided by **all removals** in
each paired draw. Binary gain/non-gain makes a clipped addition an
always-slower call, not a strict product-sign hit (R1).

The ST/FB split by storage is coherent **if** rows are still checked for
shared exposure components and problems across draws, including SG and
LK additions. A new physical allocation limit is a different supply
regime. Declare it prospectively; don't count it as replication of the
original one. If FB uses both scalar X1 and native X3f, specify its
primary regime or separate decisions before outcomes. No pooled claim
that masks a failing storage stratum. D6's counter sign and independent
physical constant require separate evidence. Input manifests can verify
declared dependencies, not prove that a person never saw labels.

## R9 — all 5,021 reservations are disjoint, not 5,021 observations

**Replayed.** `python3 -B tools/review12_exposure.py 158bfb7748c --reserved`
checks `graph/eval12/reservations.json` against every byte and ordered
ID digest, joins the selected rows back to the D27-eligible rosters or
the zero-hint SK3 offer, and closes aliases across all ten buckets.
Zero collisions across the prior ledger, 5,021 bodies and 5,021 problems;
89 logic files, **not coverage**. Closure `5caa7be13679` leaves 21
tree keys on 15 problems. K2 is 32 parallel. SG: 1,000 scalar-fp8
removals (433 GA2 and 567 GA3), no non-fp8, and 200 additions each
GA. ST-F: 52 packed, one mixed (descriptive). LK: 2,000 parents.
FB: 1,024 native; the 512 reserved scalar rows stay excluded, not tested.
This supports S3–S6's restricted scopes, not transfer to other classes.

`graph/eval12/{x1,x3f,x3s,x4m}-d27.json` and private eligible arrays
agree: 192,533 / 52,333 / 74 / 4 pairs, two all-positive endpoint
signatures per pair. In a masked `833580ee6db` snapshot, I challenged
`tools/eval12/preflight.py:endpoints` with one valid two-arm case,
then removed either arm, duplicated T, changed split, or sent a non-bit.
All five malformed wires failed. Flipping picked index or each of four
bits on either endpoint excluded the whole case in all ten trials.
This verifies roster and parser integrity, not a replay of every native
selector or the live untimed gate required before forecasts.

## R10 — qualification controls and receipt chronology so far

**Verified.** `python3 -B tools/review12_pci.py c38452a7d4a r12-inventory
r12-list r12-gate r12-probe` matches the full two-GPU binding throughout.
Jobs 68907496 / 68907504 / 68907512 have receipt SHA prefixes
`0b8211ebe6d54af0` / `7cd676309cc59eb0` / `55d7c3470bed3c8c`.
The last two private `freeze.json` copies equal the committed
`graph/burst12/r12-{gate,probe}.json` and match `orchestration/ledger/frozen.json`.
Fork reflog first witnesses `a89e3dabf89` at 06:23:01 and `c38452a7d4a`
at 06:24:28 PST, before receipt starts 06:23:18.93 and 06:24:46.15
by the recorded clocks. Both exited zero. C3's viability question is
not causal attribution; C4's one-shot numerical gate must still use
`tools/cpu11/resolution.py:criterion`. No replication pass inferred.

## R11 — P3b width changes need a rule before acquisition

**Contract review.** `d1c3762add5:notes/codex-fabric12.md:F0` correctly
separates the measured L8 sign premise from a synthetic 2²⁴-element
rate and a transfer-only 2²² check. `035c6419226:notes/claude-steer-12.md:S5`
adds a width replacement on disagreement. Define the threshold, read
and write denominators, cancellation of final writes and refusal rule
before any synthetic observation. A measured synthetic rate is not a
physical lower bound on a different kernel. The proposed floor is a
hypothesis, not a guarantee. Report activation and gap even if zero.

## R12 — K2 proposal isolates the two launch bills

**Contract review.** `0c15cfccc80:notes/codex-model12.md:M3` replaces
only the unsplit T loop and the S conversion including its launch. No
T29 ratio or evaluation clock is specified as a constant. Check the
actual microbenchmark grid and rates, packet widths, group endpoints,
no extrapolation and exactly one launch at freeze. This is not evidence
that the eventual inputs conform. R9–R12 relayed before evaluation.

**Masked smoke check.** `tools/review12_snapshot.sh 671aebfb541` passed
44 suites, 1,557 tests (110 s); `tools/model12/cpu.sh test` separately
passed 14. Two earlier snapshot attempts failed from missing local refs
and a symlink breaking `tools/cover11/unkeyed.py:normalizer`. The helper
now uses read-only bind mounts and copied remote refs in a temporary
repository, not another session's worktree. No test was changed.

## R13 — before SG registration, not before its draw

**Chronology correction sent.** `94220b7d195:notes/claude-steer-12.md:S7`
at 06:28:27 PST preceded the SG plan and any timing but not the draw.
`158bfb7748c:graph/eval12/reservations.json:reserved` already committed
ordered SG identities at 06:25:33, seen on the fork at 06:25:36. This
does not change the earlier frozen thresholds or leak outcomes.

## R14 — C8 exact receipt replay and C11 one-shot qualification

**Verified.** In `tools/review12_snapshot.sh 7ebcdb296f6` run
`tools/gfx1201_10/cpu.sh tools/burst12/controls.py ACTION --check | sha256sum`
for `gate`, `probe`, `timed`. Replayed hashes `9aedae668bed`,
`39a6588e186f`, `c8f916f24fe5` match C5/C6/C8. `tools/review12_pci.py
c7335d81075 r12-inventory r12-timed` matches full binding. Job 68907524's
staged freeze and registry match `c7335d81075:graph/burst12/r12-timed.json`;
fork witness 06:26:21 precedes 06:26:46.41 start on recorded clocks.
`9afc50b67b9:graph/burst12/qualification.json` hashes to C8. Median
absolute log U/N .001953/.002074, paired gap .003342, signed gap .000447,
median block SD .015217/.006985; no veto. **Qualification only.** C9
is a replication of revealed W, not a new kernel-disjoint primary.
C10 must preserve the two nulls and require all four registered bounds.
`graph/burst12/viability.json:events` shows positive SQ_WAVES and
SQ_BUSY_CYCLES on all 760 GEMMs, eight other events silent. No inference
of zero memory traffic, no causal attribution, no comparison across nodes.

## R15 — P3b direction reproduces independently, not its magnitude

**Exposed evidence.** `OPENBLAS_NUM_THREADS=1 python3 -B tools/review12_fabric.py
7ece29dd770` joins all published six-visit vectors to the valid T19 read
sets, checks the original paired total/read/write/main-read medians and
reranks each of 10,000 body resamples against old F2+GA3 residuals.
No phase-12 labels. All point estimates and bounds match within 1e-10.

| Exposed GA2 adds | Valid / attempted | Median outside-main-read requests per million padded operations [95%] | Residual Spearman [95%] |
|---|---:|---:|---:|
| L7 | 370/384 | 100.79 [96.34,331.26] | .481 [.387,.565] |
| L8 | 1510/1567 | 80.51 [52.29,88.42] | .308 [.257,.359] |
| L9 | 102/105 | 23.18 [22.13,24.42] | .254 [.071,.427] |

L8 clears the proposed two positive lower bounds. Do not convert this
association to a price. `7ece29dd770:notes/codex-fabric12.md` fixes
the R11 width rule to any disagreement on the 2²⁴ control only, separate
read/write denominators, paired-sum median for rate, nonpositive refusal.

## R16 — SG registered correctly, no live gate inferred

`python3 -B tools/review12_exposure.py 367a947baa5 SG` passes. In a
masked `367a947baa5` snapshot, I compared `graph/eval12/sg-plan.json`
in order against `tools/eval12/screen.py:reserved('SG')`. Only the
expected bucket `stratum` and `wire=x1` assignments differ. Kernels,
screen, plan and packet SHA links match. `tools/cover11/wire.py:bind`
and `tools/eval10/panel.py:strict_tasks` reproduce all 1,400 packet
digests and commands. `tools/perfwave9/trace.py:decode` gives only ST,
the same incumbent on each endpoint and both protected mode fields 3.
Jobs and plan agree on 141 repeats. The 1,000 removals and 400 additions
are separate. `contract` binds the R8 gates, 10,000 draws, seed 12001;
the signed contribution **already is** the difference vs always-slower,
so do not subtract the comparator a second time. Await live D27 evidence.

## R17 — exact P1 regression and distinct transfer scope

`tools/review12_snapshot.sh dbfe4977114 tools/model12/cpu.sh replay`
completed, matching `graph/edits/codex-model12-regression.json` digest
`7e96413fbc882c8428e973aa3f1c2cbc74b0d7c18d25a29d1d5e0ba853e00895`.
The 13,595 projections are 13,014 static, 256 L15, 229 GF and 96 W.
L12 retired. This checks reproduction of legacy arms, not accuracy of
new transfers. Do not report all 13,595 as P1 default assignments.

## R18 — both SG and ST-F have full live D27 receipts

`python3 -B tools/review12_exposure.py 87211e2be74 SG ST` checks 53
additional GA2 1→2 bodies in three files, beyond the L cap. The ST
contract requires 30 packed-A bodies and upper <0; 52 eligible, one
mixed descriptive only. In a masked snapshot of `b919467d841` with
`PYTHONPATH=tools:tools/demand`, replayed `python3 -B -m eval12.pool
audit SG ~/pt-data/codex-eval12/sg-blind1` and the analogous ST command.
`tools/eval12/pool.py:audit` reproduced gate hashes `5695926513d1`
(1,400 pairs, 130 batches) and `6e7c2056d179` (53, seven), no missing
four-pattern check. Device header gfx942, 304 CU, 70226015. The fork
saw the SG gate at 06:34:42 and ST-F at 06:35:12 PST, before SG freeze.

**SG2 reservation only.** `python3 -B tools/review12_exposure.py b919467d841
--reserved --sg2` checks its source against the same X1 admission list
and all earlier exclusions, including the 512 unused scalar rows.
24,155 leads, 2,441 bodies; 1,000 reserved in 36 files, splits 2/4/8:
405/365/230. No collisions. This is neither SG backfill nor a live gate.

## R19 — preserve the K2 administrative refusal

`fd4f91f07e1:graph/model12/probe.json` and its ptq entry match
`f05eba72d34a`. Fork reflog 06:32:49; private first ledger hashes to
`8abf3c63be6f` as in `bec9cfe8a5e:graph/model12/order.json`. The raw
pool start 06:32:31.58 precedes that witness. The post-run clock
brackets suggest roughly 53 seconds of lag, not a direct contemporaneous
clock measurement. Do not repair the receipt or use first-capture rates.
`0ab93b95ef1:notes/claude-steer-12.md:D13` authorizes only the identical
repeat and requires a 60-second buffer after push going forward.

## R20 — SG release arithmetic matches all 1,400 rows

`python3 -B tools/review12_release.py 2da9672b3a6 SG` checks the ptq
registry, declared input blobs, complete gated roster, incumbent and
packet identities, every finite positive cycle pair and every unrounded
`100*(T/S−1)` projection. `graph/eval12/sg-release.json` digest
`813aacce0a38`; origin reflog 06:38:41 PST, hence 06:39:41 earliest
local D13 launch. Of 1,000 removals, 22 Fp8 and six F0 gain calls;
only five GA2 additions change under clipping. At least 15 resolved
true calls are needed for all-call precision >.51. Even 28 true calls
cannot exceed .16 recall with ≥175 resolved gains. Not a result.

## R21 — MI355X runtime re-pin is prospective and changes the bus

`5770a4293eb:orchestration/slurm_worker.py:P5_RUNTIME,binding` admits
two exact runtime pairs, not arbitrary 7.2. `tools/review12_pci.py
5770a4293eb m12-list` independently verifies 40619, `01af2c2818f8`,
1002:75a3:00, 256 CU, 1,400 W, SPX/NPS1. `806ae593a58:notes/codex-burst12.md:C12,C13`
reports 40618 refused, 40619 on another bus on the same node. Keep
the first **accepted** bus, 7.2.2 / 70253211 and missing board SKU
explicit. No P5 comparison to a different SDK, bus or machine.

## R22 — K2 repeat, service and four-arm freeze reproduce

**Replayed.** `tools/review12_snapshot.sh 5da3cdde231 tools/cover11/cpu.sh
python3 -B -m model12.calibration bec9cfe8a5e52794161338afe7e866a85215b4cf`
reproduced `graph/model12/service.json` SHA `eb144e0341c5` and calibration
record `e94eeea11910`. The committed `orchestration/ledger/model12-probe.jsonl`
is byte-identical to `k2probe2.jsonl` (`0fbfe90014d5`), **not** the
quarantined capture. Same `f05eba72d34a` plan, both lanes, pool start
06:36:00.63 PST, even the uncorrected clock after the freeze. Median
agreement is not low per-visit variance: maximum relative SD 51.63%
matrix, 164.30% staging, 11.32% helper. A nonpositive minimum slope
is not a failed positive-median gate (`tools/model12/calibration.py:lane`).

`tools/review12_snapshot.sh 886c79fd3cc tools/model12/cpu.sh ga4`
recreated `graph/edits/codex-model12-ga4.json` at the ptq-registered
`e8889e1ec9c0`; all 11 builder hashes match, 32 tests passed. No
phase-12 labels, T29 ratios or evaluation clocks in the declared
price path. `tools/model12/ga4.py:geometry,service_table,bind,replace`
bind the host packets, limit interpolation to measured support and
replace S post **including** its launch, T loop only. Helper width
uses **element count** >2,048 and even M, not M >2,048
(`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:4551`).
60 VW1 and 649 VW2 in the zero-hint parallel census, not a new score.

## R23 — D13 timing order and ST-F release

`python3 -B tools/review12_release.py 81a386f23a4 ST`: ptq hash
`fb4ed6a32345`, all 53 paired projections exact; seven repeats. With
`~/pt-data/codex-eval12/{sg,st}-timed1.clock` local/pool/local
brackets and each `start.json` publication witness, inferred start
lags from origin push are 79.42–79.61 s for SG and 97.40–97.59 s for
ST-F, conditional on stable offset over the short interval. Both clear
60 s. Raw pool windows 06:39:06.390–06:41:13.243 and
06:41:26.616–06:41:44.687 PST do not overlap. ST-F was published at
06:40:43 **local**, during SG. Eight zero exits on each. SG commitment
`e5b70d78179` binds labels `b872a75c09fb`, ST-F `76131614bd4` binds
`4d135d59c5f8` (`graph/eval12/{sg,st}-commitment.json`). Check each
against its actual reveal, not just a hash in prose.

## R24 — W binary gates and P5 profile retain their own bindings

At `7689627fd83`, `python3 -B tools/review12_pci.py 7689627fd83
r12-w-gate-01 r12-w-gate-02` matches both two-device bindings on
68907593 and 68907614. Separate `m12-list m12-profile` replay matches
40619 and 40622 including bus and 1,400 W. The latter is **exposed**
profiling. These checks do not attest held-out transfer or imply a
hardware match between the two campaigns.

## R25 — K2 all 96 launches, live identity and four-arm price replay

`python3 -B tools/review12_exposure.py 629cb39afc0 SG ST K2` finds
no overlap. For each ordered `reserve-K2.json` row I verified the
command hash, `graph/sk11/binding.json:bound_sha256` source row and
`graph/eval12/k2-packets.json` against that row's arms with
`tools/review11_sk.py:check,coverage`. All 32 are parallel, zero-hint,
four files. S main + helper, T main only. Helper groups match
ceil(MN/(256×VW)); 28 VW2, four VW1. No tree inference.

`tools/review12_snapshot.sh fa0315d8166 env PYTHONPATH=tools:tools/demand
python3 -B -m eval12.pool audit K2 ~/pt-data/codex-eval12/k2-blind1`
replays 14 batches, 32 pairs, digest `74498c4241b5` (origin 06:45:14).
Using the **registered** plan and packets as arguments to the `886c79fd3cc`
snapshot's `tools/model12/cpu.sh ga4 PLAN PACKETS --power-cap-w 750 --cus 304`
reproduces every `b44708dd779:graph/eval12/k2-prices.json:rows` entry.
Checked S equalities F0=main-only and helper-only=both, T equalities
F0=helper-only and main-only=both, all cycle-derived percentages and
zero. Release and ptq SHA `6a25b41ce75b`, all inputs match, fork
06:46:49. No label was involved. Primary remains both minus helper-only.

## R26 — independent FB calibration passes provenance, misses size transfer

`tools/review12_snapshot.sh 196ccc2432f tools/fabric12/cpu.sh calibrate --raw`
reproduces capture `c134a585fc49`, ledger `fb4460dd5bc0` and
`graph/fabric12/calibration.json` `f60fb6878ff1`. The independent 2²⁴
control uses 3,145,888 requests rather than 3,145,728 nominal, so the
predeclared effective widths are 64 and 4194304/32773 bytes. Rate
`(2100 × 75.716406417425 − 3520) / 3145888` = .04942466276 reference
cycles/request. The transfer-only 2²² control shows **20.186 predicted
vs 28.447 measured µs**, −29.04%, despite 786,472 vs 786,592 requests.
Correct request counts do not establish time transfer. Do not refit.

`tools/fabric12/pricing.py:debit,extend` counts the native post only on
fallback; otherwise it uses the replacement and incremental store. The
gap applies to T only. No evidence yet of a held-out gain. The loader
refusal in `70621259ae0:notes/codex-fabric12.md:F2` is not a sample.

## R27 — SG and ST-F: raw replays exact, no passes

`tools/review12_snapshot.sh c6e4dcc0e24` with `tools/eval12/audit.py:collect,labels`
on `sg-timed1` and `st-timed1` regenerates `graph/eval12/{sg,st}-labels.jsonl`
byte for byte: `b872a75c09fbf499` and `4d135d59c5f81b05`. Separate ptq
windows 125.01 s / 5.72% and 16.40 s / 47.61% sampled idle, not
continuous utilization. `python3 -B tools/review12_score.py c6e4dcc0e24 SG ST`
verifies both seals, the three registered peer receipts (SG, ST, K2),
141/7 repeats, leave-one-out floors and 10,000 paired draws independently.

- SG removal: `sg-score.json:primary.calls`, 1,000 rows, 28 gains called,
  13 wins, 12 losses, three unresolved. Precision **13/28**, not 13/25;
  recall 13/123. Hits 836 vs 835, +.001 [−.009, .011]. No promotion.
- Addition clip: `sg-score.json:secondary`, 400 rows, −.000377
  [−.003286, 0]. Zero is not strictly negative.
- ST-F: `st-score.json:primary,strata`, 52 above-cap packed cases,
  F2+GA3 minus F0 +.000463 [−.010560, .017462]. No superiority or
  equivalence. The one mixed row is unresolved and descriptive only;
  no inference for the exhausted ≤640 MiB population.

## R28 — W full hardware chain; LK parent exclusions

`python3 -B tools/review12_pci.py 7689627fd83 r12-w-{gate,first,repeat}-0{1,2}`:
all six receipts (through 68907661) match both PCI bindings, 7550:c0,
304 W. W is a replication, not a fresh panel. No embargoed labels read.
`python3 -B tools/review12_exposure.py 006887bff4a SG ST K2 LK`:
all 2,000 LK parents distinct through the alias closure, all GA3
natural-one, 47 files, post digest `a1a692f266db`. Preserve all
exclusions even for rows never selected for timing.

## R29 — coarse sampler misses an entire completed suite

`tools/steer10/pool_idle.py` on the private phase-12 prefix through
**06:52:00 PST Dec 18** (`48d3cf6945a6`, 42/42 good, actual samples
06:07:46.7–06:51:49.9) gives **86.34%** weighted idle under use-or-KFD,
9.7% all busy. `tools/review11_pool.py:report` separates use only
6.12%, KFD only .61%, both 6.93%. These are not continuous bounds.
`tools/review10_pool.py:bracket,telemetry,utilization,attest` against
`c6e4dcc0e24:graph/eval12/{sg,st}-trace.json:windows,ledger` gives 2
coarse samples in the SG active window and **zero** in ST-F. Fine logs:
1,232/170 samples total; active 122.706/15.061 s, zero-use readings
12.06/31.12%, mean busy 19.62/45.58%. Do not substitute these for
the ptq lock windows in R27 or extrapolate the prefix to the day.

## R30 — V admission fails before a binding; keep the original frame

Masked `72642578ddb:tools/burst12/profile.py:check` reproduces the
exposed P5 `graph/burst12/profile-result.json`. Separately,
`tools/burst12/variant.py:draw,inputs` regenerates V roster and jobs
`1b8a341d780a`, 48 selected after 170 closure and 11 permutation cuts
on index, UID, symbol, body, code and problem. `tools/review12_pci.py
bdcd83091c6 r12-v-gate-01` matches both devices. Only one stdout,
`0d58fe0fa25f`, DEVICE/PICK/REJECT; no BIND or score. The C23 repair
must preserve these jobs, change only the obsolete shadow reader,
repeat complete admission and freeze a new executable before timing.
Keep the two identity controls and the four joint tests.

## R31 — LK D27 precedes even the S screen, full release matches

Masked `aeb138b3065:tools/eval12/pool.py` audit LK `lk-blind1`
reproduces **2,000** pairs, 148 batches, `a8a21da30db5`. Push order
PST: gates 06:52:41, `05a8cbc1779` draw 06:53:29, `592b088e51b`
release 06:54:13. `python3 -B tools/review12_release.py 592b088e51b LK`
rederives 99 long / 1,901 short from S only, first 99 per stratum,
20 repeats, no T field, no S drift on repricing. All 198 projected
endpoints agree, `graph/eval12/lk-release.json` SHA `888e234ee628`.
The 1,802 other parents are not silent wins or reusable supply. Long
is primary, short secondary; do not pool them.

## R32 — M10 correction agrees with the product schedule

`projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:syncOffsetPreparation`
adds a wave-specific stride to the tile ticket before scaling by four.
`b9509e61db5:tools/model12/work_probe.cpp:work,main` uses one ticket per
wave index and tile; fixed2 designates the second split, others elect
on the low bits of the old decrement value. `tools/model12/work_rates.py:42–45`
subtracts a common mean control wave span and divides by waves per WG.
Treat this as a synthetic mean-work hypothesis, not an estimate of the
last finishing wave or proof that the entire WG elects as a unit.

## R33 — fabric arm freeze and input boundary

`tools/review12_snapshot.sh 7b48310691b` with `orchestration/bin/ptq
check-frozen graph/edits/codex-fabric12-fabric.json` and `tools/fabric12/cpu.sh
freeze` reproduces `82504e86cf1a` and `graph/fabric12/inputs.json`
`23257d127e89`. The disclosed labels are phase 11, not `graph/eval12`.
`tools/fabric12/edge.py:identify,charge` uses the large control only,
debiting split minus direct epilogue plus incremental store plus active
post. `tools/fabric12/pricing.py` is byte-identical to `196ccc2432f`.
No evidence of T29/evaluation clock fitting in this arm. This verifies
the declared inputs and calculation, not personal file-access history.

## R34 — K2 result independently confirmed: extra main edit is worse

Masked `11be2cb65c5:tools/eval12/audit.py:collect,labels` regenerates
`graph/eval12/k2-labels.jsonl` `5c6ccae1c03fe03b`. First batch
06:48:20.345–20.540 PST, ≥91 s after push; ptq 17.06 s / 32.35%
sampled idle. `python3 -B tools/review12_score.py 11be2cb65c5 K2`
checks four published forecasts including LK, 32 bodies, four repeats,
all five signed intervals and the primary 10k paired bootstrap.
All resolved slower (median +276.815%). Both vs helper-only median
absolute log error .826785 vs .544694, **+.282091 [.150344, .427779]**.
Both overpredicts on 32/32, helper-only on 29/32. Negative signed
residuals mean overprediction, not a protective bound. The helper-only
point error is below F0's .708198, but the registered test is the
additional main change. No claim on tree, unsupported hints or pricing
another incumbent. Do not fit corrective factors to this result.

## R35 — fabric12 DONE checked; FB belongs to the evaluator

`7b48310691b` replay under `tools/review12_snapshot.sh` reproduces
`graph/fabric12/replay.json` `22989d567d9b`: L8 binds 735/1,567,
L7 382/384, five baseline arms exact. `70621259ae0` push at 06:39:07
PST precedes even the unadjusted 14:42:29/43 UTC starts in
`orchestration/ledger/fabric12.jsonl:2,9` by >200 s; the pool clock
lagged locally in R23. No new timing used to fix the transfer miss.
Independent masked `ptgate smoke`: **44/44, 1,575 tests, 108 s**.
Only notes and status differ from this tested tree at DONE `e642d11e86b`.
`sessions/codex-fabric12/STATUS.md` records finalize at `1aba7858b1b`
(only status changed subsequently); independently checking the final
origin tip using `orchestration/finalize-history.sh`'s ancestry and
patch pattern gives current base present, old base absent, zero hits.
The builder's DONE does not imply a held-out result.

`python3 -B tools/review12_exposure.py e1468777798 SG ST K2 LK FB`
finds 1,024 distinct GA2 natural-one FB rows, three files, no reuse,
post digest `cdf981ed973b`. Score **all** 1,024, not a binding subset.

## R36 — P2b guard refusal is binding, not a sign score

The private work1 ledger matches `9e6707c833d:orchestration/ledger/model12-work.jsonl`
`30477a6edf18`, 28 capture records including the refusal, only one
completed shard, exits [1,0]. Masked `python3 -B -m model12.work_rates`
with the full `b9509e61db5` pin correctly throws `incomplete work tranche`.
No partial estimates. Push 06:53:47 PST; acquisition ledger starts
14:56:20 UTC. `tools/model12/work_probe.cpp:work,main` has no g=4 poll
loop. The pinned g=4 byte-output assembly (`code.s`, `workILj4Eh`)
has waited local stamps around the work and separate writes of the
stamp pair and role fields. A combined guard cannot identify its failed
predicate. D16 requires a source diagnosis, separate failure reasons,
unchanged design/estimator and full fresh admission. Simply removing a
guard, repeating to seek success or accepting the surviving lane fails.

Disclosure boundary: I relayed a K2-only result summary to model12 at
06:58, **after** its own P3a and M11 freezes. No SG/ST outcome was sent
to that builder. This is not evidence of a pre-freeze leak or of use,
but do not claim blanket isolation from all phase-12 summaries for any
later repair. Keep any D16 review source-only (`fc40e5252ca:S17`).

## R37 — V2 native-only reader and forecast verified

`b5fd3f340f2:tools/burst12/variant.sh` pins both inherited sources,
removes the G loader and checks the same events source. Original roster
and job bytes unchanged from `0926989e2fc`. `tools/review12_pci.py
b5fd3f340f2 r12-v2-gate-01` verifies 68907729, 7550:c0. Masked
`tools/burst12/panel.py:replay('v','gate')` reproduces 48 gates
`52df21ad4f35`; `variant.py:receive` tests byte 8 alone before
normalization. Masked `a064df53e88:tools/burst12/variant.py:prices`
reproduces `graph/burst12/v-forecast.json` `1d8c6fca6525` exactly.
Forecast and timed release pushed 07:02:43 and 07:03:09 PST.

## R38 — FB full admission and pricing replay

`f137fd1096f:tools/eval12/pool.py` masked FB audit: 1,024 pairs, 65
batches, `e7b4fe44650c`, push 07:00:07 PST. `3dfdb728092` 07:01:24:
`python3 -B tools/review12_release.py 3dfdb728092 FB` verifies charge
and release `134ceec4a125`, 103 repeats. Masked `python3 -B -m eval12.fabric`
reproduces `graph/eval12/fb-prices.json` `e42f97d9d8a0`. The independent
request formula is `2*(ceil(MN/16)+ceil(32773*MN/1048576))`. Exactly
652 bind, 372 unchanged. No result inferred. Masked evaluator smoke at
`4b226b53ad4`: 44 suites, 1,581 tests passed.

## R39 — LK long passes for magnitude only

`python3 -B tools/review12_score.py d9feeab6da4 LK` checks the five
published peers and both contrasts. Masked `tools/eval12/audit.py:collect,labels`
matches `graph/eval12/lk-labels.jsonl` `d7b7de9510ed1517`, 20 repeats,
first batch 06:55:52.425–52.621 PST, >99 s after push. All 198 firsts
resolved slower. Median absolute log error F2+GA3 minus Fp8 for 99 long
**−.090503 [−.123552, −.066805]**; for 99 short −.003357 [−.047085,
.057825]. Exploratory leave-one-file-out point gaps over the 37 long
files range −.09947 to −.08653 (drop each `logic_file`, recompute both
medians on the same retained bodies). No evidence of a sign improvement,
no test of interaction and no authority to optimize the threshold.

## R40 — FB magnitude passes while every gain call misses

`python3 -B tools/review12_score.py add4d011e7f FB` and the same
masked raw replay reproduce `graph/eval12/fb-labels.jsonl` `09ff121c29f161ed`.
First batch 07:03:15.590–15.784 PST, >111 s after push. On **all**
1,024, fabric minus F2+GA3 **−.010345 [−.013509, −.005500]**. File
point errors: .077851→.070454 (342), .081606→.074845 (341),
.072710→.061355 (341). Grouping the released arm by `resolved` and
`observed < 0` gives 79 resolved losses and one unresolved in 80 gain
calls. The only resolved gain was not called. No sign improvement,
no use for selection, no extrapolation beyond native f32 X3f GA2 1→2.

## R41 — C9 second-machine W replication passes

`a6b8e96cad7:tools/burst12/panel.py:materialize('w',True)` in a masked
private snapshot checks the original seal and all 192 processes, then
reproduces `graph/burst12/w-score.json` `55f64e41b68b`. V forecast
already public (R37). Both registered B/N upper bounds are negative:
total minus zero −.029223 [−.035212, −.022537], minus issue −.023190
[−.028451, −.016812]. Controls clear. Same 96 kernels again, not fresh
coverage; no cross-machine time difference or attribution to a counter.
Masked interim smoke `ebd753534f0`: 44 suites, 1,550 tests passed.

## R42 — P4 coverage: stock refusal and finite exclusions differ

Masked `bc1fe39a949:tools/sk11/project.py:source` binds all 3,093 K4
rows and bills. `tools/sk11/price.py:hints` matches every bill. Count
`F0 is None` first, then `any(hints)`, then zero hints:

| K4 kind | stock refused | finite hinted | finite zero hints |
|---|---:|---:|---:|
| parallel | 915 | 558 | 709 |
| tree | 326 | 242 | 343 |

All 1,241 refusals also have nonzero hints: do not double-count them
in the 800 finite exclusions. 1,052 finite no-hint records are not
fresh supply. Preserve the stock guard, never replace missing F0 by
zero. M13 declines D16 and SG2 this phase; keep the reservation.
Masked interim smoke `9e6707c833d`: 44 suites, 1,589 tests passed.

## R43 — V jointly passes on the registered bodies

`tools/review12_pci.py 0b7c753d17c r12-v2-{gate,first,repeat}-01`
checks 68907729/763/770 against one binding. `73784cd0a54` sealed
`fa699af294cf4f2d` before `b7c608c9273`. Masked
`tools/burst12/panel.py:materialize('v',True)` reproduces 48 firsts,
48 repeats, both nulls and `graph/burst12/v-score.json` `26c618ad7966`.
Total-minus-zero and total-minus-issue 95% upper bounds respectively:
J/G −.022771 and −.017262; J/H −.021041 and −.016118. All negative.
Do not infer unique causation, a best WGM value, or transfer to another
device. Positive-to-positive contrasts are descriptive.

## R44 — P4 patch route and five-panel union verified

Masked `926e5162292:tools/model12/cpu.sh handoff` yields
`graph/edits/codex-model12-handoff.json` `562366056b79`, K4 counts as
in R42 and reconstructed tree `b8fe7e64fa0b` from the published
mechanisms tip. `3e643592217:tools/eval12/coverage.py` reproduces
`graph/eval12/mi300x-coverage.json` `3e76d49e09d8`: 2,707 new bodies
in 89 files, cumulative 20,371 in 143/859, no net new files. Masked
`tools/eval12/drift.py:reference,contract` gives 2,000 exposed L3 rows,
contract `8409b17123c9`. Do not count DR again. Interim steering smoke
`fc40e5252ca`: 43 suites, 1,543 tests passed.

## R45 — sweep registration race and machine boundary (prospective)

`15bf1fccd09:orchestration/specs/codex-sweep12{p,s}.md` tasks 1–4:
partitioning the path hash does not itself partition aliases or problems.
Two independently fresh checks can race. Specify canonical path bytes,
serialize the final check-and-register step or use a deterministic
conflict protocol and recheck both pushed tips before admission. Include
all reservations and exposed controls, not just timed survivors. This is
a protocol risk, not a finding that an overlap has already happened.

The Slurm task 3 permits a node type; identical runtime and PCI are not
proof of a single machine. Group by pinned node hash, not type, with
separate primaries. Do not combine scores across machines. D17's local
reveal exception requires a fully mechanical frozen arm, not a newly
chosen constant or forecast. Relayed before any reviewed sweep release.

## R46 — masked smoke caught a real import collision (fixed)

At `926e5162292` the isolated 67 model tests passed but the actual
`ptgate smoke` failed, 1,543 passed and one suite refused collection.
`orchestration/smoke.py:run('tools/model12')` with append imports resolved
`tools/test_handoff.py` instead of `tools/model12/test_handoff.py`.
Relayed the unique-basename correction. `88ad0f04cb3` renames only the
new test to `test_model12_handoff.py` with usage update; masked smoke
independently **44/44, 1,610 tests, 118 s**. No guard or mode change.

## R47 — D21 refusal and P5 availability constrain the claims

`3201d2c8e0c:notes/codex-burst12.md:C36` and receipt `d12e3ba9dfcd`:
68907533 (worker `e2d0b7d3a33`) shows eight PCI 74a1:00 but M3000108
and three missing MCLKs, no timed ledger. Do not accept `matches` alone.
`python3 -B tools/review12_pci.py 3201d2c8e0c d12-inventory2` verifies
68907820, `7b89e6935f36`, eight 74a1:00, M3000100, 750 W. This is a
new binding, not cross-machine timing evidence.

Masked `ca78567dc7e:tools/burst12/transfer.py:screen` reproduces
`bb25cb89bb66`; 428 pairs, four duplicate-body exclusions. At
`3201d2c8e0c` `:availability` reproduces `645f3e8a8a16`. Stock refuses
207/302 tree and 65/122 parallel. Of 95/57 finite, caps allow **24/34**.
C32's 32-per-stratum rule makes a joint positive transfer verdict
impossible. Tree is descriptive, not rescued by pooling. No zeros in
place of stock refusals.

## R48 — DR exposed windows, not new accuracy data

Freeze `3e643592217` pushed 07:10:44, first batch 07:12:18 PST; seal
`b6c670fd27f` 07:14:43 precedes `59d25be2503` 07:15:40. Masked
`python3 -B -m eval12.drift replay` reproduces `f35c1fc96584` for
2,000 exposed L3 pairs. Signed log change +.000100 [−.000337, .000562],
median absolute .007729 [.007336, .008460]; absolute .009677 on
additions, .006359 on removals. `tools/eval12/drift.py:changes` checks
GPU, batch, gates and firsts. No general error floor, independent days,
coverage increment or throughput comparison against a repeat-bearing run.

## R49 — first pool sweep registration, before live admission

`python3 -B tools/review12_exposure.py 59d25be2503 --reserved --sg2
P01@1d366501400` verifies post-L15 closure, 5,021 E4 reservations,
all 1,000 SG2 reservations and 1,200 distinct P01 rows from 34 files
with no alias overlap. Post digest `db1c0f90ccec`; all paths hash to
0–7, plan seed 12101, 10k draws. The S0 single-node and conflict rules
(`d90e1623bf7:notes/codex-sweep12s.md`) address R45 in design. Recheck
both branches at each admission; registration alone is not coverage.

## R50 — S18 precision and D19 cutoffs (corrected)

`67f195bae66:notes/claude-steer-12.md:S18` inferred confinement from
one positive result and an inconclusive short estimate. R39 does not
test interaction. DR does not establish general baseline comparability.
Relayed both and requested narrower adoption scope, eligibility and
minimum counts. `1435c8abb79:S18` corrects them: long X1 scalar-fp8 GA3
1→2 and native f32 X3f GA2 1→2 only, no change to the frozen sweeps.
D19 is **not computed** on P01/P02, not a zero. From P03 or the first
Slurm release carrying both arms, per-batch descriptive n≥10; decisive
15:00 cutoff, ordered cumulative n≥32, pool seed 12199, per-node 12299.
No retroactive addition of already-timed candidates.

## R51 — model12 and eval12 DONE independently checked

- `faa2e9485c1:sessions/codex-model12/STATUS.md` finalize receipt at
  `88ad0f04cb3`, status-only delta. Masked smoke R46: 44/44, 1,610.
- `51fc449bce9:sessions/codex-eval12/STATUS.md` finalize at `18ee11bf2a7`.
  Masked `tools/review12_snapshot.sh e0aa899aa1a` 44/44, 1,598 in
  155 s, only notes and status differ at the DONE tip. All five primary
  labels independently replayed (R27, R34, R39, R40), plus DR (R48).
- Both final origin tips descend from current `972265e34ed`, not the
  retired tip. Rechecking with `orchestration/finalize-history.sh`'s
  patch pattern on each final history returns zero hits.

`8c5ca5404f3:tools/eval12/gaps.py` reproduced `dc3591b1f34f` under
mask. The 716-file complement partitions as 491 frame, 140 interface,
47 preproof, 16 history, 13 matcher, eight structural, one wire. The
single X4e lead is a CPU endpoint survivor, not a supported P1 launch
(`671aebfb541:tools/model12/pricing.py:WIRES,bind`). Zero **current**
routes, not a physical impossibility or a measured zero.

## R52 — first joint sweep closure and mechanical price checks

Extend R49's command by `P02@aed582cd6d9 S01@35a42fd8ec5`: all 3,600
disjoint, post `1828fbcae100`. S01 has 45 files and seed 12201. Masked
`tools/eval12/pool.py` audits of P01/P02 at `aed582cd6d9`/`14f4b5c75b6`
reproduce `694961839dbc`/`860880a164a1`, 151/153 batches. Both pool
releases reproduce from stored endpoints via `tools/review12_release.py
078e6cd245c` with P01 then P02; hashes `8a35862531e8`/`0b5d39d3c7f6`.

`tools/review12_score.py 27a1c5edd44 P01` and masked `eval12.audit:collect,labels`
agree on `a4ec0b2e4286`, 121 repeats. First batch 07:23:35.199–35.389
PST, ≥84 s after push. D17 local seal is sufficient here, not a waiver
of the D3 original-panel checks. All 1,200 P1 minus zero **−.315006
[−.340212, −.286201]**; no sign-win or new-file claim.

## R53 — P5 CPU certificate before live gate

Masked `801d464c73b:tools/burst12/transfer.py:main('verify')` reproduces
`graph/burst12/equality-verified.json` `903c0ac7b9ea`, 116 endpoints.
Keep the stock refusal partition and the 24/34 stratification (R47).
This is a wire-based CPU replay, not live launch admission.

## R54 — 40648 refused before payload (correction and closure)

I retract my initial objection to treating this as a hardware refusal.
The original `a8ca02977a5:tools/burst12/transfer_audit.py:capture`
would reject the receipt, but preflight and command hash do **not**
establish dispatch. `orchestration/slurm_worker.py:394–398` writes them
before `execute:308` calls `check_freeze:277`. The job log ends there,
before the ledger at 320 and payload at 325. The allocation differed
only in the bus hash; 75a3:00 alone was insufficient. Masked
`tools/review12_snapshot.sh 5d3afada18f env PYTHONPATH=tools:tools/demand
python3 -B -m burst12.refusal95 m12-eq-gate` reproduces the committed
`graph/burst12/m12-eq-gate-refusal.json` (`f6568b1cab9f`): zero calls,
no batches, ledger or links. `44b1e39c7ab:prior_refusal` changes offline
accounting, not the worker. Relayed correction and C44 ACK: only the C32
remaining reservations on the unchanged C42 plan `21875d582bc3`, with
steering assent. No attempted-case retry, re-pin or timed result.

## R55 — two more magnitude passes, not a sign advantage

`tools/review12_raw.sh 82e145fc119 P01 P02 P03` verifies first public
label additions strictly after the seal, exact label reconstruction from
masked raw transcripts, gates, releases, repetitions and paired scores.
Same replay on `51fc449bce9 SG ST K2 LK FB` passes all five integrity
checks (not all five hypotheses). All margins exceed 60 s.

| Panel | margin s | repeats | P1 minus zero median absolute log error [95%] | strict hits vs slower | gain wins / calls |
|---|---:|---:|---|---:|---:|
| P01 | 84.199 | 121 | −.315006 [−.340212, −.286201] | 1123 vs 1130 | 10/30 |
| P02 | 126.809 | 122 | −.335131 [−.357866, −.315109] | 1132 vs 1149 | 7/32 |
| P03 | 89.941 | 123 | −.403383 [−.431409, −.373056] | 1178 vs 1189 | 1/14 |

Each magnitude contrast uses all 1,200 firsts. P03 D19: 25 eligible
of 506 GA3 additions, F2+GA3 minus Fp8 −.101992 [−.144493, −.033462],
**descriptive**, not the 15:00 decision. P01/P02 have no D19 contrast.
Masked `82e145fc119:tools/eval12/pool.py:audit` on P03/P04 blind1
reproduces `703ed12e906b`/`0ce2909a8c7d` (152/196 batches).
`tools/review12_release.py 3fbe2323ecb P04`: `af71479a7a0f`, 2,050
firsts planned, 205 repeats, 41/910 long. This is a freeze, not a score.

## R56 — transferred supply is not file coverage

Extend R52's ordered `tools/review12_exposure.py` command with
`P03@efb9a6536da P04@e500b57e373 P05@c9e1ba5bafb P06@82e145fc119`.
All **10,312** registrations including S01 jointly clear, post digest
`e6e793d80acc`. `ce9e73739f5:notes/codex-sweep12s.md:S3` precedes the
pool's 8–b use. S01 aliases remain excluded. P05's recorded peer tip
is S3, not S4. Its C3 subset is exactly 11 X4e + one X4p in **six**
files, not all seven. The c-digit X4e is outside that draw.
`tools/review12_exposure.py:partition` checks the frozen edits, P1
digests, row identities, ordering and per-job packet hashes. Masked
`4f8659fc5d8:tools/cov12/supply.py` gives 12/1/0 unique X4e/p/v
(`050cf1623b4b`, `a9420ec19291`, `8270a1644953`). These are CPU
survivors, not confirmed launches or held-out first passes.

## R57 — accounting closes at C45; secondary SKU is conditional

Masked offline `bf716027e75:tools/burst12/account.py:report` reproduces
`41c519286bcd`: 37 allocations (30 completed, seven failed), 16 CPU,
six inventory, one refusal, five gates, eight timed and one counter.
28 ledger events. The 14 payloads have PCI witnesses: seven timed,
five gate and one counter on 7550:c0, one timed on 75a3:00. No D21
payload then. This snapshot predates A reservation 68907975 (C46).

`9c744e10a67:tools/sweep12s/modes.py:task` reproduces both arrays from
receipts. The two M3000108 tasks (68907930/68907831) failed with one
then two missing MCLK readings, two distinct affected buses on that
node. Their PCI 74a1:00 does not clear D21b. Relayed: key by **node
and bus**; permanently exclude both even if clocks return. That node
is not 68907533's, despite repeated bus hashes. `2f8d826946d:tools/
sweep12s/stratum.py:verify` masked replay: worker `ba101da2eb9a`,
16 negative refusals, both inventories retain only ordinals 2–7.
`transport.py:inventory` requires a terminal nonqualifying 68907936
disposition before fallback. Verify it and the live runtime hash on
use; do not pool nodes. S6 `c5ddf39cd5f` releases files, not S01 aliases.

## R58 — P04 reveal, P05/P06 admission and F1 boundary

`tools/review12_raw.sh d44e6d36ea9 P04` reproduces `dc1ed682f034`,
margin 93.868 s. P1 minus zero −.380508 [−.399500, −.361954]; F0 minus
zero −.360075 [−.379582, −.341434]. 2,027 strict hits vs 2,040,
**0/16** gain calls correct. D19 n=41 −.093839 [−.124953, −.043871]
descriptive only. 8.45% zero samples in the 101.042 s active window
starting 07:37:11 PST, not wall-clock pool inactivity.

Masked `tools/eval12/pool.py:audit` at `eadec9b3371` P05 and
`593283b3969` P06 reproduces `c136b9d0fa61`/`1e044f3d8a8d` (147/195
batches). `tools/review12_release.py` on `d6e2cbfcefb` P05 and
`9c2cf180c23` P06 gives `09c9fa59e0a5`/`0f7006436afc`, 25/626 and
14/783 D19 long. No timing inference. `be58f6bd2a0:graph/codex-sweep12p/f1.json`
`12e3184c7f70` matches the freeze registry and all four plan, label,
gate and job hashes at `d44e6d36ea9`; its ordered lists equal the
5,650 already revealed firsts. No new coverage or held-out labels.

## R59 — X2 and C4 are different stages of supply

Masked `eadec9b3371:tools/sweep12p/preflight.py` with eligible output
redirected to private scratch, original selector bytes: exact X2i
`c5f4374e3e4c` (99 pairs), X2v `d58c4d523049` (9,277). All 198/18,554
endpoints `11111` in `tools/eval12/preflight.py:endpoints`, before
alias and partition filters. `188dae4fb64:tools/cov12/problems.py:frame`
reproduces `549346375982` from C4: four queries per file, FreeSize 195,
StreamK 100, Experimental 16. Not 1,244 distinct or admitted problems.
Require same-file top-1 and closure; never count the common control
as independent coverage across files. C6 discloses earlier exploratory
C5 CPU work; require the prospective closure pin before its rerun.

Reviewer smoke `tools/review12_snapshot.sh 1adaa044981`: 43 suites,
1,543 tests, zero failed, 114 s. This does not attest later session tips.

## R60 — first verified file gain and S6 handoff

`tools/review12_raw.sh 5e5ff481220 P05` reproduces `6e44b69b113d`,
1,412 firsts, 144 repeats, margin 85.096 s. P1 minus zero −.348145
[−.368711, −.326821], F0 minus zero −.334427 [−.354162, −.311891].
Strict hits 1,369 vs 1,383, 2/20 gain calls correct. D19 n=25
−.094635 [−.139921, −.004087] descriptive. Unioning `logic_file` in
`graph/codex-sweep12p/p0{1..5}-labels.jsonl` with the 143 keys of
`graph/eval12/mi300x-coverage.json:files` adds 0/0/0/0/**6** files,
149/859. No seventh new file in these firsts.

Append `P07@b243918709e` to R56's closure replay. All **11,616**
registrations joint-clean, post `b3e2fdabc6d2`. The 1,304 new rows
are 980 X1, 3 X2i, 160 X2v, 160 X3f and the c-digit X4e from C3
(packet exact). The peer pin includes S6. P07 is a plan, not evidence
of coverage. `671aebfb541:tools/model12/pricing.py:default` routes by
type and binding; keep X2i GA3 on Fp and exclude both X2 wires from
the X1-only D19 contrast. No retrospectively priced rows.

## R61 — P06 confirmation; P08 registration only

`tools/review12_raw.sh 231654fe465 P06` matches `25d3483b9cbb`,
2,050 firsts and 207 repeats. First batch 07:46:23.198 PST, ≥128.198 s
after freeze push. P1 minus zero −.374381 [−.395008, −.357946], F0
minus zero −.359925 [−.381092, −.343437]. **0/21** correct gain calls,
2,021 strict hits vs 2,041 always-slower. All six pool batches so far
pass the magnitude comparison against zero but trail always-slower
on strict hits (R55, R58, R60). P06 D19 n=14 −.079547 [−.120419,
.042834] is descriptive and inconclusive. No interim cumulative test.
Append `P08@bef0e96e334` to R60: 1,683 more registrations across 67
files, joint 13,299 including S01, post `5bd292f4885a`. Not firsts.

## R62 — X1-F survives a later closure than the input freeze

Masked `tools/review12_snapshot.sh 0e3ac22c6c2 env PYTHONPATH=tools:tools/demand
python3 -B -m cov12.physical` reproduces `ff8e551de116` from the
`ed7eedbec55` rule, including preflight order `6f7a1da53cb5`, selector
and packet hashes. `tools/cov12/physical.py:build` checks the pushed
rule before the prospective pass; this is not proof of what happened
on the disclosed earlier exploratory run (R59). The rule includes
P01–06 and S01. P07 and P08 committed **after** that rule.

Append `X1F@0e3ac22c6c2` to R61's `tools/review12_exposure.py` command.
Both shards (1,637 + 2,374) clear all five axes and transitive aliases
jointly through P08/S01. 8,022 passing endpoints in 79 already covered
files. These are **not** another 4,011 registrations. Reclose at D18
and before live gating; preserve the F allocation stratum and require
explicit ownership for any transfer. Relayed with R63.

## R63 — workspace alone rules out 150 of the 624 C4-W queries

Masked `0e3ac22c6c2:tools/cov12/unkeyed.py:report` reproduces experimental
`68aa390d982c`, grouped `7720f2b1baec`, StreamK `d483505dcbc5` (16, 39,
100 files). The 735 geometry leads cannot override the default ranked
and top-up skips (`projects/hipblaslt/tensilelite/include/Tensile/ExactLogicLibrary.hpp:203,309`).
Grouped queries are 39 ordered groups, not 156 independent dispatches.

Masked `8c4c6884793:tools/cov12/dense.py:default,extended` reproduces
`9e6c279a2992` (10,312 source solutions, 156 files). A default zero-byte
preference bars the protected pair, not necessarily its unsplit arm.
The new 256 MiB preference does **not** override the 128 MiB logical
limit (`projects/hipblaslt/tensilelite/include/Tensile/ContractionTaskPredicates.hpp:138,155–158`;
`tools/eval10/strata.py:candidate`). Each static split costs at least
`8*M*N` bytes for batch one (`tools/cover11/wire.py:validate`).

Recomputing that floor from `graph/codex-cov12/supply-freesize.json:files`
excludes 118 above 256 MiB and **32 more** above 128 MiB. Equality at
128 MiB (4096×4096) survives this strict test. The remaining 474 queries
in 156 files represent 319 shapes, including one control repeated 156
times. Apply actual split, padding, dispatch, hints and closure before
claiming any eligible pair. No file ruled out by this bound alone.

## R64 — S21 sampling correction

`3cdf04f8913:tools/steer12/metrics.sh:span` on 96 valid samples ending
07:50:15 PST: 70.81% inactivity from 06:07:46, 58.61% from 07:05:54
(42), 44.10% from 07:40:36 (10), confirmed. Gaps 61.6–65.9 s. Mean
use on those 42 samples × 8 GPUs is 6.9375%, or 6.982% with the same
left-interval weights, not 6.8%. Requested cutoff or method correction.

The separate P01–06 `use.jsonl` timestamp differences have median
**0.102 s** in each run, not 1 s. `tools/perfwave9/worker.py:383–388`
distinguishes `ptq` sampling from the sensor loop. `trace.py:windows`
reports the full sample count but averages the active subset. Relayed:
these observed busy means are not an upper bound on future utilization;
sign performance against always-slower does not prove the absence of
any sign mechanism.

## R65 — mixed gates and burst applicability, not outcomes

Masked `tools/eval12/pool.py:audit` at `dba400092dc` P07 and `d9ffc0b7c2d`
P08 matches `0de9cdc653eb` (1,304 pairs, 120 batches) and `677a49f30760`
(1,683, 159). `tools/review12_release.py 7a339f957a3 P07` matches
`64eb818aaa33`, 133 planned repeats; D19 13/343, no X2.
`84e439e0512` P08 matches `a4b7c22e0df2`, 171 repeats, D19 28/564.

`13d3129fbc4:graph/burst12/equality-{availability,draw,prices}.json:rows`
confirms C47: finite tree 18/18 zero-hint, 77/284 nonzero; parallel
25/25 and 32/97. The 58 draws include 17 and 13 nonzero respectively.
Median `F0.delta_pct` by `parts`: tree 2/3/4 +23.629/+22.737/+32.034;
parallel 4/5/6/8 +145.535/+181.276/+216.148/+287.669. Forecasts only.
Neither a blanket hint exclusion nor an imputed zero describes stock.

## R66 — F1 capture integrity is not dispatch attribution

Reproduce with the usage command in `tools/review12_filler.py`, masked
snapshot `94ebe5ae5db`. P01 R/W offset zero matches `55192b596cf7` and
`22fbf7cd758b`. `tools/sweep12p/counters.py:audit` authenticates receipt,
raw bytes, metric rows and stdout gates, but returns `expected` alongside
the observed dispatches without checking correspondence. In-memory
negative control: yield only the first parsed dispatch per case after
receipt verification. **Both** audits still accept all 32. Not a claim
of missing bytes in the actual captures.

Independent check: matching grid and width alone overselects in the
same five cases per pass (up to 52 vs 16). Require a unique mapping
from serialized stages to capture-local kernel IDs, matching **all**
dispatches of those IDs in order, then exact wave counts. All 32 in
each pilot pass this check. Do not join IDs across passes, accept an
ambiguous match or count these as new firsts. Relayed to steering and
the pool sweep. No attribution or speed claim.

## R67 — first physical-envelope draw

Append `P09@3e7a9052bc2` to R61's ordered registrations **instead of**
R62's terminal supply check. `tools/review12_exposure.py:physical_draw`
rebuilds the seeded per-file queues, round-robins the strata then files
and verifies the ordered IDs and every original packet hash. 1,024 of
4,011 from 79 files, F preserved. P01–09/S01 joint 14,323 clean, post
`73561de5882f`. `951095fb972:notes/codex-sweep12s.md:S8` confirms the
S6 handoff. `tools/sweep12s/cutoff.sh` checks pending states and markers,
not terminal accounting. Still require the latter before fallback; I
did not execute scheduler commands.

## R68 — R66 closed; P10 and P07 verified separately

`73c5df7cbda:tools/sweep12p/dispatch.py:attribute` now requires unique
ordered assignment, queue, wave and multiplicity checks. Both modes of
`tools/review12_filler.py` reproduce the same R/W captures: the original
audit accepts truncation, the new one refuses it on both. Both intact
pilots still pass. This does not verify subsequent chunks or other groups.

Append `P10@f0a35d13c04` to R67. Exact 1,024 from 2,987, 79 files,
joint 15,347 registrations, post `436fef697d4f`. Not timed credit.

`tools/review12_raw.sh e07a6bd6f5a P07` matches `3557525a838e`, 1,304
firsts and 133 repeats, ≥94.236 s push margin. P1 minus zero −.348956
[−.371356, −.322584]; F0 minus zero −.315774 [−.335816, −.287355].
1/39 gain calls correct, 1,248 strict hits vs 1,284. D19 descriptive
n=13 −.089934 [−.140665, −.044179]. Repeating R60's file union through
P07 adds the seventh Equality file, **150/859**. 10,416 distinct sweep
bodies; 30,787 with the baseline. No cumulative D19 decision here.

## R69 — C4-W ranked obstruction reproduced

Masked snapshot `d68c223e5e4`, `PYTHONPATH=tools:tools/demand`,
`python3 -B -m cov12.freesize` then `python3 -B -m cov12.padding`
(private mount of copies of the ranked binary, receipt and source digest).
Exact `e65947e0d821` and `a60a61ec8956`: all 624 queries find a
supported ranked sibling, including the 474 in R63's frame. All 474
fit both bounds for the witness's hypothetical split; 317 hit exclusions,
249 on problem. Do not interpret the other 157 as fresh FreeSize offers.

`tools/cov12/ranked.cpp:query,main` asks for one with USO=1 and 256 MiB.
`tools/cov12/freesize.py:provenance` checks strided, non-MX, non-peer
ranked witnesses against the source and index. Under
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/`, compare
`tensile_host.cpp:8676–8721` and `rocblaslt_auxiliary.cpp:212–236,3738`:
a full list has no top-up slot. This is +0/156 on that request, not
evidence of the full-library winner or a ban on other shapes.

## R70 — P08 adds bodies, not files

`tools/review12_raw.sh 1ad8aaed7a7 P08`: `02682a01cce0243e`, 1,683
firsts, 171 repeats, minimum margin 178.341 s. P1 minus zero −.364411
[−.385573, −.342035], F0 minus zero −.338483 [−.358727, −.315802].
0/23 gain calls correct, 1,654 strict hits vs 1,674. D19 descriptive
n=28 −.074902 [−.125942, −.010514]. R60 union through P08: 12,099
distinct sweep bodies, 32,470 with baseline, still **150/859** files.
`053287553cd:graph/codex-sweep12p/p08-score.json:windows` reports
35.69% sampled inactivity over 165.028 s. Its +52.478 s clock offset
matters: `tools/sweep12p/exposed.py:shares` uses pool UTC, not the
offset-corrected timestamps of `tools/sweep12p/receipt.py:checkpoint`.

## R71 — fix the D19 publication boundary before the single decision

Masked `053287553cd:tools/sweep12p/replication.py:check` agrees on P03–08
long counts 25/41/25/14/13/28. **No cumulative statistic run.**
`decide` uses committer time as if it witnessed publication. Counterexample:
with `ref=origin/pt/codex-sweep12p` and `at=2026-12-18T08:00:49-08:00`,
`git rev-list -1 --first-parent --before="$at" "$ref"` yields `1ad8aaed7a7`
(P08 reveal), but `git rev-parse "$ref@{$at}"` gives `72559451a4a`
(only the seal). Shared origin reflog: `053287553cd` update by push
08:00:58. `tools/sweep12p/publish.sh:reveal` commits the labels and score
before the coverage commit and push. This is a prospective cutoff issue,
not a fault in P08 timing or its seal.

Relayed to steering and both sweeps: pin last confirmed published SHA
and receipt at or before 15:00 PST before computing; no retroactive
inclusion. Sort batch numbers numerically (`pool.py:sweep` accepts
three digits), then plan order. Keep Slurm nodes separate.

## R72 — old price and ABI still unlock no side outputs

Masked `c5db3034205`, `python3 -B -m cov12.outputs amax gradient auxiliary x3out`
matches `de007746cf4a`, `42f2a51e36d1`, `37c7e35745ce`, `7b08445c48d9`.
33 amax files: 253 serialized GA2 singles, no forced split allowed
(`projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:2913–2922`,
`projects/hipblaslt/tensilelite/include/Tensile/ContractionProblemPredicates.hpp:1088–1098`).
31 gradient files: 112/112 keys refused, including 95 matrix/workgroup.
22 auxiliary files: seven surviving UIDs but only **two** problems in
`graph/codex-cov12/supply-auxiliary.json:files.*.prewire` (six share
1×1×128). Even before any other guard, at most two jointly fresh under
problem exclusion. Extra E service missing in `tools/model12/pricing.py:endpoint`.
12 X3 side files: no binding. These are refusals, not measured zeros.

`5887189184e:notes/codex-cov12b.md` covers the same 98 files, not 98
additional ones. Recomputed leading SHA256(path) digits in the T0
`graph/codex-cov12/residual-census.json:files`: output 41/57, unreleased
19/28 (pool/Slurm original partition). Any new interface needs its own
evidence and a fresh joint closure; no registration from this screen.

## R73 — P09 blind replay, not throughput

Masked `d4b391b5f6a`, `python3 -B -m eval12.pool audit P09` on
`p09-blind1`: `33f71583edec`, all 1,024 pairs, 160 batches. Not a
timed first pass. `76b76a4e09a:notes/codex-sweep12p.md:Owner clarification`
stops generic F1; the two earlier pilot receipts verify instrumentation
only. A new targeted trace requires its own contract and push.

## R74 — SG2 is not a replication of the mixed SG sign rate

`51fc449bce9:graph/eval12/sg-labels.jsonl` filtered `natural>1`, joined
on case to `sg-release.json:rows` with `P1<0` as gain call. The split
explains why the aggregate net +1 is not the relevant comparator:

| SG removals | n | resolved gains | calls | wins / losses / unresolved | net |
|---|---:|---:|---:|---:|---:|
| GA2 | 433 | 90 | 6 | 6 / 0 / 0 | +6 |
| GA3 | 567 | 33 | 22 | 7 / 12 / 3 | −5 |

The R18 reserve bytes match `sg2-reserve.json:sha256`. All 1,000 are
scalar GA3, split 2/4/8 = 405/365/230. No SG2 forecasts or outcomes
used. `tools/eval12/sg2.py:draw,stratum` rotates by GSU, tile and D
width, not the original SG mixture. Even SG GA3's 7/33 recall above
.16 coincides with only 7/22 precision and **negative** net.

Relayed on `17e2ea17a59:orchestration/specs/codex-sign12.md:G3`: keep
the prespecified always-slower primary; freeze seed and order, count
all 1,000 including unchanged P1 fallbacks and report the direct paired
net against P1 on the identical bodies (`tools/eval12/score.py:sign_test`).
Do not infer that passing historical thresholds proves improvement
over P1 or establishes a GA2 result.

## R75 — pool R71 correction verified

`cdafbbeb0ca:tools/sweep12p/replication.py:published_at` on the shared
origin reflog returns `72559451a4a` at 08:00:49 and :57, `053287553cd`
at :58. `pin_cut` and `decide` both refuse before 15:00; the decision
requires a published receipt and sorts numerically. Tested only the
publication lookup and early refusals, not the cumulative contrast.

## R76 — S02 draw and alternate admissions, not payloads

R68 command with `51fc449bce9` as evaluation pin and `S02@8e6b04b3422`
appended. `tools/review12_exposure.py:physical_draw` now checks the
8–f shard, cap 80, seed 12202 and X1-F labels. Exact 1,200/1,208 across
45 files including every packet hash. **16,547** joint P01–10/S01–02
registrations clean, post `3355d8b2d735`. At most 763 of 4,011 C9
remain after 2,048 + 1,200 draws, only eight in 8–f. Recheck under lock.

Masked `b29f79b52d5:tools/sweep12s/transport.py:inventory` with
`s12-inv05/0` and `/1` matches `fe8f859d99b1` and `d7759f0a0689`,
including `stratum.py:alternate,live_tests`. Eight devices, PCI 74a1:00,
304 CU, SPX/NPS1, 750 W, HIP 70125424. Both bindings equal both
`graph/codex-sweep12s/s0{1,2}-gate-freeze.json` records, ptq digests
`bfda08d96a74` and `c588721873d5`. Not proof of per-job hardware yet.
Requested handback and authorization record; `33031a21243:notes/codex-sweep12s.md:S9`
now documents the 07:55 alternate instruction and S02 scope. This is
a distinct new node, not conditional inv02 or a disposition of inv03.

## R77 — pool forecast and handback

`tools/review12_release.py 8cdb3fbc237 P09` verifies `38dfb4c189c9`, 1,024
prices, 103 repeats and 176/249 long D19 bills. Pushed 08:06:41 PST.
R73's masked audit with `18942a1ca41`, `P10` and `p10-blind2` matches
`90bad30eb213` (1,024 in 160 batches). No timed credit here.

Append `P11@67cfd1186f5 P12@1e113c002d9` to R76. The pool returned
unclaimed 8–f at `2bf65682cc2:notes/codex-sweep12p.md`, after S02.
`tools/review12_exposure.py:digits,partition,physical_draw` checks
ownership, both ancestries and C9 availability after that change. P11
uses all 755 remaining pool C9 in 34 files, packets and draw exact. P12
adds 298 in eight files (138 X1, 160 X3f); jointly **17,600** clean
registrations, post `15a0f2bb47d8`. Eight residual C9 outside pool.

## R78 — both alternate Slurm payload gates reproduced

`tools/review12_snapshot.sh d04fff7228d env PYTHONPATH=tools:tools/demand python3 -BP "$PWD/tools/review12_slurm.py" gate S01 S02`
from the project directory. Masked, detached, real shared push event
instead of the snapshot's synthetic refs. `tools/sweep12s/replay.py:audit`
reparsed the transcripts; independently checked preflight vs receipt,
staged hashes, ptq, worker variant, unique SMI ↔ HIP buses, PCI 74a1:00,
304 CU, SPX/NPS1, 750 W and positive clocks on all eight devices.

| Gate | Job | Digest | Pairs / batches | Clock samples | Seconds after push |
|---|---|---|---:|---:|---:|
| S01 | 624098 | d4564f1346d2 | 1,200 / 152 | 154 | 37.330 |
| S02 | 624099 | 5e91a4cbed56 | 1,200 / 157 | 135 | 137.502 |

These are untimed; the 60 s guard applies to timing. S22 in
`6365998e4e0:notes/claude-steer-12.md` confirms the S02 authorization.

## R79 — Slurm D19 membership and cutoff

`tools/review12_release.py 50689a9790e S01` matches `d7900e10bb65`,
1,200 exact P1 endpoint projections, 123 repeats planned, 16/352
qualify. All X1 scalar fp8/bf8. At `d04fff7228d:tools/sweep12s/score.py:joined`
that dtype test is implicit; require it before changing the support.
`cutoff` groups correctly by binding but selects on job end and the
current checkout. A 14:59 end with 15:01 label push would slip in at
15:02 but not 15:00. R71 still open here: pin last published SHA before
the single test. Not a finding about any observed timed batch.

## R80 — S22 counts seven files twice

Intersect `daf322e56f7:graph/codex-cov12/residual-census.json:files`
with `1e113c002d9:graph/codex-sweep12p/coverage.json:files`. Of 716
originally absent, seven already in the timed 150: six `exhausted`,
one `no_P1_binding`. The remaining indexed/exhausted count is **18**:
10 exhausted, three matrix/workgroup, two exact-pattern/depth and one
each batch, schedule and allocation. C4-W's 156 are inside C4's 195
FreeSize. The disjoint check is 150+311+180+42+98+47+13+18 = 859.

Under S22 assumptions: 150+7+18+47 = **222**, or 320 if all outputs
unlock. Even allowing all 13 X3 Equality gives 228 or 326. These are
conditional ceilings, not achievable coverage or impossibility proofs
under a different policy. R77–80 relayed to steering, sweeps and cov12.

## R81 — SG2 preregistration and paired scoring trap

Masked `384bfdc58ec:notes/codex-sign12.md:G−1` checks against
`tools/eval12/sg2.py:PRIVATE,OUT`: exact byte and order digests,
`0dda644f70fe` ordered IDs, 1,000 rows, 36 files. G−1 adopts R74.
Synthetic test only, no SG2 timings or prices: `tools/eval12/score.py:sign_test`
at 12006 with 1,000 rows, first 52 resolved gains, next eight resolved
losses, next 40 unresolved, remainder resolved losses. Candidate calls
first 100, P1 calls first 52. Primary **passes** (+44 hits, mean CI
[.029,.059]), yet paired vs P1 **−8** [−.014,−.003] per-body interval.
Changing to 51 wins / nine losses fails strict precision. No calls
fails too. With `against='P1'`, nested `calls.net` is still +44 vs
always-slower. Use outer `difference` and subtract integer nets for raw
paired hits. Relayed to sign12, pool and steering. No builder approval.

## R82 — pool tranche closure and X3 Equality screen

Append `P13@5bbb74e86ea P14@8d0071e443a` to R77. 160 then 81 single-file
GA2 additions. **17,841** registrations clean, post `39836af66bff`.
`tools/review12_release.py 810a100bc8d P10` matches `4b9b8c806e0a`,
1,024 rows, 104 repeats, D19 243/315. No timing credit from these checks.

Masked `daf322e56f7`, `python3 -B -m cov12.equality`, exact `77c437be0cb9`.
Of 275 keys in 13 tables, 7+38+81 CPU pairs across 1+3+3 files, none
from six other files. `tools/cov12/equality.py:build,scan` uses stored
closure tips through P10/S02, not P14. Require new closure before live
controls, then exclude all control aliases before assigning supply.

## R83 — P09 is a magnitude pass, not a sign or sustained-use pass

`tools/review12_raw.sh 96b8b3ff80f P09` verifies `69ab1a7c5dcc`,
1,024 firsts, 103 repeats. Shared pushes `ef37ae2d33b` 08:12:49 and
`96b8b3ff80f` 08:13:15 PST (seal then reveal). Timing pin `2bf65682cc2`
retains R77 bytes, ≥84.984 s margin. P1 minus zero −.093775
[−.112183,−.073510]; F0 minus zero −.082005 [−.100476,−.062614].
P1 wins 0/19 gain calls; 931 strict hits vs 943. D19 descriptive only,
n=176, −.057104 [−.078738,−.032816]. `graph/codex-sweep12p/p09-score.json:windows`
reports 10.12% sampled zeros and 60.72% mean busy for 08:08:05–08:12:26
PST (260.275 s active window), not over the phase or a rolling hour.

## R84 — P10 and the last four pool gates

`tools/review12_raw.sh 89dd40d3fca P10` reconstructs `df29141dd55b`,
1,024 firsts and 104 repeats. Timing pin `810a100bc8d`, ≥83.486 s
push margin; seal `5c494ff835f` and public `89dd40d3fca` pushed
08:17:25 and 08:17:57 PST. P1 minus zero −.045802 [−.062071,−.033687];
F0 minus zero −.041624 [−.057707,−.028521]. P1 0/30 gain calls,
905 strict hits vs 921. D19 descriptive n=243, −.040944 [−.058353,−.029834].
`graph/codex-sweep12p/p10-score.json:windows` shows 10.87% sampled
zeros and 59.45% mean busy over 258.627 s from 08:12:52 PST. Not
the 7.85% ptq figure or a phase-wide rate.

R73 masked `eval12.pool audit` on `pNN-blind2`, `f76d94572b9` for P11,
`07da093d4c9` for P12–14: 755/138 (`b07532e9bc11`), 298/45
(`85417cffd5e0`), 160/16 (`7cfcf4a94858`), 81/8 (`051986ec32e5`)
pairs/batches respectively. No first-pass credit from gates.

## R85 — first alternate Slurm timing independently reproduced

R78 command at `25fb2b15c6e` with `timed S01`, then
`python3 -B tools/review12_score.py 25fb2b15c6e S01`. Job 624100,
1,200 firsts, 123 repeats, 241 batches, 227 clock samples. Eight
matched buses, 74a1:00, SPX/NPS1, 750 W. `d04fff7228d` pushed
08:08:04 PST, worker start +72.246 s. `tools/review12_slurm.py:reveal`
checks actual push events for first seal `59bb3600300` at 08:13:51
and first labels with trace `25fb2b15c6e` at 08:18:56. Exact trace
and labels `a95b91f21cbb`. `tools/review12_score.py:measurements,slurm,verify`
recomputes repeat resolution, endpoint projections, sign counts and
10,000 draws at seed 12201. P1 minus zero −.280663 [−.305008,−.252495],
F0 minus zero −.263290 [−.289007,−.235278]. P1 15/37, 1,120 strict
hits vs 1,125. D19 n=16, −.041214 [−.090820,+.046744], descriptive.
`graph/codex-sweep12s/s01-trace.json:utilization`: 19.32% mean busy,
15.57% sampled zeros, 1,824 samples 08:09:32–08:11:26 PST only.

`tools/sweep12s/score.py:d19_long` fixes R79's dtype guard, but
`cutoff` at this pin still filters on end time. Require publication.
Union **counts only** at R84–85: 20,371 prior + 14,147 pool + 1,200
Slurm = 35,718 firsts; union of both `coverage.json:files` = 150/859.
Count prior once, never combine machine timings or CIs.

## R86 — C16 controls: exposure, not additional coverage

Masked `5ca61fe8003`, `python3 -B -m cov12.controls` and `--live`,
nine `tools/cov12/test_controls.py` tests pass. Exact eqf/eqs plans
`3d680fcbf8da`/`db45f37ef015`, packet hashes `41aecc73a144`/`4513d783e494`.
Append `EQ@5ca61fe8003` to R82. `tools/review12_exposure.py:controls,audit`
checks the frozen edit, adds 232 alias tuples and tests whether any
previous components merge through them. **22** shared tokens, no bridges.
Independent closure before `2edf6eadb204`, after `729cb97f73d4`; all
seven control identities and problems clean against prior registrations.
Exclude them even on failure. Include `graph/codex-cov12/eq-aliases.json`
in both sweep and builder closures; plans alone omit alternate identities.

## R87 — R81 regression closed, not a sign result

Masked `1dfe663cde0` `pytest -q tools/sign12`: both pass.
`tools/sign12/score.py:paired_net` now subtracts the two vectors
before resampling. `test_score.py:test_primary_can_pass_while_losing_to_p1`
checks −8 [−14,−3] against the +44 primary; the zero test distinguishes
binary non-gain from strict hit. `notes/codex-sign12.md:G−1a` mentions
P01–12. Extend that pre-seal closure through P14, S01–02, R86 and any
subsequent plans and catalogs. No inference about unsealed SG2 prices.

## R88 — coverage directory and pending P5 are CPU proofs

Masked `a20155978a4`, `python3 -B -m cov12b.census` and `-m cov12b.directory`
reproduce `9b65747c33e8` and `8778d52f570a`, six `tools/cov12b` tests
pass. 145 tables, 860 exact keys, **651** release identities, not 651
additional kernels. `tools/cov12b/directory.py:catalog` is an input to
exclusion; reclose with R86 and test for alias bridges before any draw.

Masked `39fdd556f3a`, `python3 -B -m burst12.refusal95 m12-eq-gate`
and `python3 -B -m burst12.transfer_audit gate` reproduce `f6568b1cab9f`
and `21875d582bc3`. Use `PYTHONPATH=tools:tools/demand:$HOME/pt-data/codex-add11/existing-product/py`;
`tools/graph_origami/backend.py:binding` correctly refused the unrelated
native build. The former is a zero-attempt refusal, the latter a plan.
Neither establishes C48's pending retry hardware or live gate outcome.

## R89 — all remaining registered prices through P14/S02

`python3 -B tools/review12_release.py REV PANEL` per row. First four
also verified at `aed338d1ff1`. Shared push times PST. Each price bound
to the R78/R84 gate. D19 counts are long / eligible before the length
cut, not extra observations or tests. No timing claim.

| Panel | REV | Push | Digest | Pairs / repeats | D19 |
|---|---|---|---|---:|---:|
| P11 | `04b515da38b` | 08:23:46 | `f113c30a79b6` | 755 / 78 | 214 / 283 |
| P12 | `5bd9c7c6dfe` | 08:23:52 | `4722aa515c14` | 298 / 31 | 0 / 8 |
| P13 | `9fb738c144b` | 08:23:58 | `15fede2654c4` | 160 / 16 | 0 / 0 |
| P14 | `aed338d1ff1` | 08:24:05 | `ead02f77ade0` | 81 / 9 | 0 / 0 |
| S02 | `fca4c11e810` | 08:24:12 | `e75c6fca9717` | 1,200 / 123 | 194 / 274 |

## R90 — counter groups not independent on failure

**Reproduced before capture.** Masked `dae2aa9e306`, `python3 -B -m sign12.f1 plan`,
`orchestration/bin/ptq check-frozen graph/edits/codex-sign12-counters.json`,
`pytest -q tools/sign12`: `31ad61867609`, four passes. `tools/sign12/f1.py:proposal`
selects all 42+42 exposed SG g2/g4 cases at LSU4 and four trips using
serialized packets. No new label, SG2 input or performance constant.

`notes/codex-sign12.md:G1a` separates C (ticket) and R (traffic).
`tools/sign12/counters.py:raw_receipts,telemetry,measure` couples them:
injecting an exception in the first `counters.audit` aborts after C/0;
giving `measure` the first C case with plan-matching waves and packet
but absent R raises `KeyError ('R', 'pw12-da4edd8bd297a1a3')` before
any second case. This is a synthetic failure, not a failed capture.
Relayed to steering and sign12: test both missing-group directions,
retain only individually complete audited groups, no H1 without C,
no partial scores or retries. Keep thresholds and sample fixed.

## R91 — Slurm publication boundary fixed

Masked `17780f0082a`, `python3 -B -m pytest -q tools/sweep12s` six
passes. In `tools/sweep12s/replication.py:published_at` route the
reflog query to the real shared repo rather than snapshot refs, then
call `panels` on each returned pin. At 08:18:55 PST get `59bb3600300`
and no panels. At 08:18:56 get `25fb2b15c6e` and only S01. This closes
R79's remaining cutoff defect. No early decision; verify published
receipt and node-specific draws separately at the actual 15:00 cut.

## R92 — S03 X1 independent redraw and joint closure

Append `S03@a15e17e9c4d B0@69a7fcfa22e` to R86. `tools/review12_exposure.py:slurm_draw,audit`
reconstructs the 8–f handback, exact X1 D27 source, prior `729cb97f73d4`,
seed 12203 file/stratum rotation and all ordered rows. 4,867 leads →
1,200 in 45 files (766 GA2 and 434 GA3, all g1). **19,041** sweep
registrations, not measurements. Post `acc433f5cec0`. B0 aliases from
masked R88 `compact(catalog()[1])` byte-match `69a7fcfa22e:graph/codex-cov12/b0-aliases.json`.
Five shared tokens, no prior components joined. Post B0 `f20800aeb11f`.
Thus S03 omitted no conflicting registration, but the digest changes:
reclose both directories for subsequent admissions, including SG2.

Masked `69a7fcfa22e`, `python3 -B -m cov12.joint` confirms zero bridges
jointly (27 tokens), seven distinct controls with no prior hits after
self-subtraction. Do not compare that live pre-control hash with the
post-control hash. `tools/cov12/joint.py:close,recheck` distinguishes them.

## R93 — X3 jobs sealed; remaining indexed supply empty

Masked `9d474b0f6ad`, `python3 -B -m cov12.eqgate jobs TAG` then
`orchestration/bin/ptq check-frozen graph/codex-cov12/TAG-jobs.json`
for eqf and eqs reproduces `019d9c0af493` / `e8021c9493cc` from
the R86 packets. Use the CLI: `tools/cov12/eqgate.py:__main__` sets
`gate.OUT`; a bare function import looks under eval10. No GPU credit.
Masked `b4d8724dc43`, `python3 -B -m cov12.indexed` exactly reproduces
`94cac8e6f0d7`, 622 keys in 18 files after C3. 51+50 L and 13+1 F
identity/problem exclusions, zero fresh. Neither these files nor the
seven C3 files are new coverage (`tools/cov12/indexed.py:population,build`).

## R94 — P11 and P12 pass magnitude, not gain prediction

`tools/review12_raw.sh REV PANEL` reconstructs every public label and
the paired draws. Times from shared push reflogs, timings from first
batch bracket and `graph/codex-sweep12p/pNN-score.json:windows`.

| Panel / REV | Seal → public push PST | Firsts + repeats | Labels | Margin s | P1 − zero [95%] | F0 − zero [95%] |
|---|---|---:|---|---:|---|---|
| P11 `822eb88d203` | 08:28:21 → 08:28:46 | 755 + 78 | `58f8c7a66167` | 92.455 | −.018588 [−.027649,−.009520] | −.014778 [−.024455,−.006377] |
| P12 `7cb1f4b231f` | 08:30:33 → 08:30:59 | 298 + 31 | `8929a163364a` | 309.525 | −.332769 [−.401484,−.264633] | −.262737 [−.323019,−.192727] |

`96fe27509f7` → `99b274fce7f` and `1265c940203` → `4bc94f6fc73`
are the actual pushed tips. P1 gain calls 0/18 then 0/24; strict
hits 625 vs 634 then 273 vs 297. P11 D19 descriptive n=214, −.035720
[−.052097,−.027973]; P12 n=0, no estimate. Active windows only:
P11 08:25:18 PST +173.399 s, 10.08% sampled zeros and 64.11% mean
busy; P12 08:29:01 +76.952 s, **74.58%** zeros and **10.02%** busy.
Do not carry P11 utilization forward. Through P12/S01: 36,771 firsts
(20,371 prior + 15,200 pool sweep + 1,200 Slurm), counts only.

## R95 — alternate S02 verified, eight unresolved calls stay in denominator

R78 command at `9dfbdec32c6` with `timed S02`, then `python3 -B
tools/review12_score.py 9dfbdec32c6 S02`. Job 624104, all eight
PCI/revision witnesses match the admission, timed pin `66a86ccc025`
before start by 85.369 s. 241 batches, 544 clock samples, seal
`d26f98fd317` pushed 08:31:26 before reveal 08:32:13 PST. Exact
`e15df4a01927`, 1,200 firsts + 123 repeats, P1 − zero −.045088
[−.053680,−.037254], F0 − zero −.043837 [−.051737,−.035889].
P1 **0/39** (31 wrong, eight unresolved), 1,029 vs 1,060 strict hits.
D19 n=194, −.044000 [−.065798,−.027903] descriptive, not a decision.
`graph/codex-sweep12s/s02-trace.json:utilization`: 63.79% mean busy,
9.61% sampled zeros, 4,360 samples 08:26:22–08:30:56 PST only.

## R96 — pool P13 independent replay

`tools/review12_raw.sh e437fa88935 P13` matches `3d2d9f97c5bc`, 160
firsts + 16 repeats. 439.868 s margin; `8a74fc87def` → `7eca05822c0`
pushed 08:31:43 → 08:32:03 PST. P1 − zero −.179200 [−.209424,−.139858],
F0 − zero −.051728 [−.086605,−.009383]. P1 0/28, 132 vs 159 strict
hits. No D19. `graph/codex-sweep12p/p13-score.json:windows` shows
39.78% mean busy and 40.36% sampled zeros only over the 14.338 s
active window beginning 08:31:17 PST.

## R97 — P14 verified; S03 is a gate, not 1,200 more firsts

`tools/review12_raw.sh c80ae6e80bb P14`: `32272bed8862`, 81 + 9
repeats, 499.922 s margin. Seal `7ad540892b2` at 08:32:49, public
push `c80ae6e80bb` at 08:33:08 PST. P1 − zero −.230696
[−.469556,−.187274], F0 − zero −.095628 [−.283339,−.053667].
0/7 gain calls, 74 vs 81 strict hits, no D19. `graph/codex-sweep12p/p14-score.json:windows`:
26.53% mean busy, 46.01% sampled zeros, 11.873 s from 08:32:24 PST.

R78 at `b4593e72105`, `gate S03` verifies `a7a95d99df63`, job 624105,
1,200 pairs, 155 batches, 140 clock samples, all eight PCI/revision
witnesses, start 153.080 s after publication. Untimed. Reclose with
C19 before timing. Union of `graph/codex-sweep12{p,s}/coverage.json:files`
at `c80ae6e80bb` and `9dfbdec32c6` is **150/859**. Count only:
20,371 prior + 15,441 pool + 2,400 Slurm = **38,212** distinct firsts.
D19 descriptive counts 779 pool and 210 Slurm, separate. R95–97
relayed to steering and sweeps.

## R98 — R90 closed before counter results

Masked `0ac5cfb2ba6`, repeat R90. All eight tests passed, same
`31ad61867609`. `tools/sign12/counters.py:audited,replay` now rejects
the affected group as a whole and computes ticket gates only from
complete C. `tools/sign12/test_f1.py:test_independent_groups` covers
both failure directions. This verifies handling, not a physical effect.

## R99 — B1 offers zero, even with six packet pairs

Masked `ca5d62572af`, `python3 -B -m cov12b.unreleased` reproduces
`720ff9733752` and all five refusal reports. `pytest -q tools/cov12b`:
nine passes. All six `graph/edits/codex-cov12b-unreleased*.json`
pass `orchestration/bin/ptq check-frozen`. `tools/cov12b/unreleased.py:classify,scan,packet_check`
and `graph/codex-cov12b/unreleased.json:files,preflight,diagnostic`:
47 files / 311 keys, **25 / 157** closed under five routing classes.
The 116 four-block cases in the matrix class are a subset of 128,
not additive. D27 12/12 `11111` across six pairs is not a price:
two zero XCC groups and one missing disjoint proof remain unavailable.
Of three needing proof, the proposed `cov12b-82634ae41d7a0f7e`
control must be excluded before offering `cov12b-e6c32cdcc449ebb4`.
No extrapolation to the other 22 files. Closure `f20800aeb11f` agrees
with R92.

## R100 — S03 prices, C49 control-plane checks

`python3 -B tools/review12_release.py c8130432a16 S03` matches
`d6ad09de40b4`, 1,200 + 121 repeats, D19 18/434. Shared push
08:34:56 PST. No timing credit. Masked `1b5540c1081`, `pytest -q
tools/burst12/test_account.py tools/burst12/test_transfer.py`: 18 pass.
`tools/burst12/account.py:cutoff,check_rows,audit` requires separate
terminal evidence, no start and no payload entries for an unallocated
cancellation. Simulation only, no scheduler request or hardware proof.
R98–100 relayed to steering and affected sessions.

## R101 — S03 rechecks differ for a reason

R92 with `51fc449bce9` and **without** `S03@…` gives `198e47e8a84e`
after B0, matching `971c0273581:notes/codex-sweep12s.md:S14`'s early
check. Masked `8cb999a558d`, `python3 -B -m sweep12s.register S03 --check`
on the five S14 submission pins instead returns `66df882ae8f4`, 1,200
components, no hits on any axis. Difference: B1AB registered between
checks. `tools/sweep12s/register.py:closure` subtracts only the current
panel. No timing verdict yet. The output verifies inputs, not lock ownership.

## R102 — B1AB control excluded, S04 independently redrawn

Masked `02b6475f3c5`, `python3 -B -m cov12b.control register` reproduces
`404665af41f0`, two `11111` endpoints. Append `AB@02b6475f3c5 S04@a27ea180657`
to R92. `tools/review12_exposure.py:ab_candidates,audit,slurm_draw`
checks both scalar AB-only bf8 × fp8 → Float candidates against the
B1 screen and joint closure. Lower M×N×K `82634ae41d7a0f7e` alone is
exposed even if it fails. Neither coverage nor a release of the second
case. Post AB `27b66b2c5f32`. S04 seed 12204, 2,838 → 1,200 in 39
files, 808 GA2 + 392 GA3, all g1; exact order, post `dbaa916b9191`.
20,241 sweep registrations; **not** 20,241 measurements.

## R103 — two independent counter refusals, not a ticket result

Masked `aa2e37543e5`, `python3 -B -m sign12.counters --raw` and
`python3 -B -m sign12.refusals` reproduce `279e597796c2`, `48c17991359b`
and the empty `graph/codex-sign12/counters.jsonl`. Independently run
`python3 -B tools/review12_waves.py aa2e37543e5` from this worktree:
read SQ_WAVES directly from each compressed CSV, group by capture-local
kernel ID and require exactly one complete SSTT × 4 grid sequence per
case from the frozen packet geometry. No kernel names or salvage medians.
All six chunks used `2ee83a5ad63` (pushed 08:30:13 PST), minimum raw
start margin 261.718 s. Offline R90 repair `0ac5cfb2ba6` pushed
08:34:13 before first raw start 08:34:34.718 PST. Out of 1,344 dispatches
each, C has one +520 wave error, R four (+8, −4, −4, +8). Exact match
including dispatch IDs and raw hashes. Correctly reject **both** groups;
no evidence for or against H1 or the traffic alternative, no rate.

## R104 — SG2 identity replay only

Masked `aa2e37543e5`, `python3 -B -m sign12.identity` reproduces
`236964d9ba9b`, 2,000/2,000 `11111`. `tools/sign12/identity.py:reserve,identity`
binds 36 tables and 1,000 original rows. Not a live gate, forecast
or exposure proof at seal. Include R102 and subsequent registrations
before release. R101–104 relayed to steering, sign, sweeps and builders.

## R105 — S03 first passes, S04 gate and price only

R78 command `15c63fc5ca1` with `timed S03`, `python3 -B tools/review12_score.py
15c63fc5ca1 S03`. Job 624113, all eight bus witnesses, 232 batches,
221 clock samples, 120.358 s push margin. Seal `5c19dda889e` pushed
08:39:44, reveal `15c63fc5ca1` 08:40:51 PST. Digest `3ca0688a76b7`,
1,200 firsts + 121 repeats. P1 − zero −.321415 [−.341452,−.302317],
F0 − zero −.308045 [−.327224,−.287252]. P1 predicted the **only**
resolved gain but also called 13 losses and one unresolved: 1/15,
1,186 strict hits vs 1,198. D19 n=18 −.045478 [−.130291,+.011884]
descriptive. `graph/codex-sweep12s/s03-trace.json:utilization`: 17.78%
mean busy, 16.67% zeros in 1,776 samples 08:37:22–08:39:13 PST only.
R97 count + 1,200 = 39,412 distinct firsts, still 150/859 files.

R78 command `87c50c671fc` with `gate S04`, job 624114. All eight
PCI/revision witnesses, `ca90fd8b2e3e`, 1,200 pairs, 147 batches,
121 clock samples, 28.659 s after publication (untimed). `python3 -B
tools/review12_release.py 5fd69ed9828 S04` matches `9ae522824584`,
121 repeats, D19 22/392. No timing credit.

## R106 — 920 X1 components permit at most 887 pairs

Append `BOUND@971c0273581` to R102. `tools/review12_exposure.py:slurm_bound,matching_bound`
at `dbaa916b9191` rebuilds both `graph/eval12/{x1,x3f}-d27.json`
eligible rosters on the 8–f shard after S04. Require one use of each
closed component **and** each problem. On that bipartite graph, count
maximum matching by augmenting paths, not just distinct components.
No prices, kernel choice, schedule or registration. Cross-check with
masked `971c0273581`, snapshot refs reset to `graph/codex-sweep12s/s04-supply.json:history.tips`
inside the scratch repository only, `tools/sweep12s/register.py:closure`,
`tools/eval12/screen.py:components`, `scipy.sparse.csgraph.maximum_bipartite_matching`:

| Class | Leads | Components | Problems | Matching upper bound |
|---|---:|---:|---:|---:|
| X1 | 1,101 | 920 | 1,057 | 887 |
| GridBased X3f | 1,267 | 364 | 1,241 | 364 |
| Joint | 2,368 | 1,284 | 2,290 | 1,250 |

`5fd69ed9828:notes/codex-sweep12s.md:S17`'s 882 preview is therefore
within five of this X1 bound. Do **not** redraw. Caps, gates and new
exclusions can lower it; not an availability estimate. Excludes the
new Equality supply and structural-only X4p. Not a new file count.

## R107 — C20 seven controls, 28 possible offers; AB still a control

Masked `a84d2f33630`, `python3 -B -m cov12.eqgate audit TAG` and
`orchestration/bin/ptq check-frozen graph/edits/codex-cov12-TAG.json`
for eqf, eqs. Replayed 8 and 48 untimed checks. `python3 -B -m
cov12.eqsupply eqf eqs` reproduces `6c32b9b70c92` / `70d8a6b3dab5`,
two `tools/cov12/test_eqsupply.py` passes. 6 + 91 D27 pairs minus 29
component and 40 problem collisions = 4 Float + 24 packed. Append
`X3@a84d2f33630` to R106: `tools/review12_exposure.py:equality_supply,audit`
recloses all 28 after AB and S04 (later than C20's `f20800aeb11f`),
no conflicts. 16 pool, 12 Slurm, seven potentially new files, **none**
credited from supply. Preserve the separate Equality adapter.

Masked `37aca452b30`, `python3 -B -m cov12b.control jobs` reproduces
`1eb26d76216e` packets, `6f1e161d1568` jobs, `6095d09bfd80` frozen edit
(`ptq check-frozen graph/edits/codex-cov12b-ab.json`). Its F0 +10.4395%
is a forecast for an exposed correctness control, not a measurement.

## R108 — first four X3 Equality files measured, not all seven

Append `P15@f2294bb1c29` to R106 (not to the supply-only R107).
`tools/review12_exposure.py:audit` reproduces the 16 C20 rows in order,
every packet hash and closure `31eea6428e18`. Masked `947a1d3d557`,
`python3 -B -m eval12.pool audit P15 ~/pt-data/codex-sweep12p/p15-blind1`:
`6b388d5bb499`, 16 pairs, 13 batches. `tools/review12_release.py:audit`
now requires the pinned x3s Equality GA2 1→2 F0 path for P15. No D19.

`tools/review12_raw.sh 901c6969858 P15`: `7d5886cf8b0e` published
08:42:57 PST, ≥79.636 s margin, `4db91a9fd57` sealed 08:44:31 before
public push `901c6969858` at 08:44:59. `9a27d9639c4a` 16 firsts + two
repeats. P1 = F0, gap vs zero −.085433 [−.237746,−.024792]. 0/3 gain
calls, **undefined** recall (no gains), 13 vs 16 strict hits.
`graph/codex-sweep12p/p15-score.json:windows` covers just 2.148 s from
08:44:16 PST: 10.11% mean busy, 19.05% zeros. Union of both sweeps'
`coverage.json:files` at this pin and `15c63fc5ca1` is 154/859.
Count separately from timing: 20,371 prior + 15,457 pool + 3,600
Slurm = **39,428** distinct firsts. Remaining 12 C20 offers not counted.

## R109 — T0 accounting and B1AB untimed proof

Masked `a09bd8336ab`, `python3 -B -m cov12.summary` reproduces
`923f29e61553`, C21's 716 paths = 557 refused + 145 delegated + 14
supplied; 28 C20 components, no collisions **before P15**. Not 14
additional files on top of 154. Masked `459cbfe050a`, `python3 -B -m
cov12b.gate audit 7` reproduces `06e3777a0eea`, 8/8 across S/T patterns
on the sole R102 control (`tools/cov12b/gate.py:main`,
`tools/cover11/coverage.py:check_gate`). No timing, no general S=T claim.

## R110 — G0 replayed; G1b is a new hypothesis

`tools/review12_snapshot.sh dae2aa9e306 env PYTHONPATH="tools:$HOME/pt-data/codex-busyrate9/native/py" python3 -B -m sign12.diagnose`
exactly regenerates `2a1e96f9a105`: 27,835 exposed records, not new
evidence on SG2. `graph/codex-sign12/diagnosis.json:sg_bills` places
all 26 missed GA3 removal gains at g2; false calls split 4/7/1 across
g2/4/8. This is not a fitted switch or a ticket-latency estimate.

`dc3073fe57d:notes/codex-sign12.md:G1b` defines 120 cells: (5+4+3)
tile counts × 5 widths × 2 destinations. Each lane must independently
pass all positivity checks and both paired contrasts over 40 and 30
common cells respectively before pooling lanes. `tools/model12/work.py:schedule,native_charge`
uses macro-tile words per thread and verifies one round. Clarify edge
tiles (padded proxy vs bytes); 16 words × 256 threads × 4 bytes ×
**four** planes is 64 KiB, at g8 it is 128 KiB per tile, not a uniform
64 KiB cap. Require reset and one completion per wave/tile throughout
hot blocks, not just a final unchanged buffer. No value from R103.
`596d61bbfae:shared/origami/src/origami/gemm.cpp:2565,2621,3152` and
`tools/busyrate9/reduction.cpp:service` retain split stores in the
no-tree comparison. Deduct only that tree difference once; do not
rescale a measured wall-time premium by the Fp8 clock again. Contract
review only. R105–110 relayed to steering and affected sessions.

## R111 — S04 reproduced through publication

Masked `0d88e123e87`, `python3 -B -m sweep12s.register S04 --check`
on the five S18 submission refs (`5fd69ed9828`, `947a1d3d557`,
`a09bd8336ab`, `459cbfe050a`, `51fc449bce9` in S13 order) returns
`d302cac2aa07`, zero hits on all five axes, 1,200 components. This
checks the submitted cut, not lock ownership. R78 command with this
snapshot and `timed S04`: job 624115, eight PCI witnesses, 219 batches,
196 clock samples, 79.427 s push margin. Seal `9086fe002e0` published
08:47:16, labels `afe1511764d5` at 08:48:07 PST. 1,200 firsts and 121
repeats. `python3 -B tools/review12_score.py 0d88e123e87 S04` gives
P1 − zero −.347196 [−.368610,−.330260], F0 − zero −.329030
[−.349967,−.310350]. 0/22 gain calls (20 losses and two unresolved),
recall undefined, strict hits 1,173 vs 1,193. D19 n=22 −.047538
[−.093103,+.005990], descriptive. `graph/codex-sweep12s/s04-score.json:utilization`
08:44:48–08:46:27 PST only: mean busy 18.59%, 15.42% zeros over
1,576 samples. R108 + 1,200 = **40,628** firsts in 154/859 files.

## R112 — S27 correct at its stated cut; parser fails at P15

`e49dbfe1bb9:tools/steer12/sign_cells.py:cell` assumes slash-separated
class labels. `--pool 15 --slurm 4` raises IndexError: P15's sole key
is `L`. Use the actual GA and split, not a display name. `python3 -B
tools/review12_signs.py 901c6969858 P14 0d88e123e87 S03` checks the
sealed labels, frozen predictions, leave-one-out resolutions, edit
identity and all-call counts. S27 table exact. **10 resolved gains
among 17,552 additions, of which 17,074 resolved**, not 17,552 resolved.

Change cutoffs to `P15` and `S04`: 20,257 firsts, 19,718 resolved,
437 calls = 37 wins / 341 losses / 59 unresolved, 201 resolved gains.
Additions 3/355 (pool 2/270, Slurm 1/85), removals 34/82 (19/54 and
15/28). These are exposed counts only, no pooled timing comparison.

## R113 — a singleton cannot use the standard label seal

`bc5622cb8a5:notes/codex-sweep12p.md:08:42 steering` anticipates a
one-row P16 and a degenerate bootstrap. There is an earlier failure.
Masked at this pin, `tools/eval11/registry.py:replicas` selects the
only body once; `tools/eval10/score.py:resolve('one', first, repeat,
{'one':.01})` raises `no independent between-run floor` before using
either timing. `measurements` calls it from `tools/eval11/audit.py:labels`,
used by both `tools/eval12/audit.py:labels` and `38ac0d6ba2a:tools/sweep12s/replay.py`.

**Before freeze:** defer until independent repeats exist or explicitly
register a descriptive-only singleton path. Preserve first and repeat,
including within-run floors. Missing between-run floor, resolution,
sign result and rank; magnitude point only, no population pass. No
borrowed noise, padding or weakening standard gates. Test the entire
seal → reveal → score → coverage path. Applies to both R115 offers.

## R114 — S05 registered, not yet admitted

Masked `0d88e123e87`, `python3 -B -m sweep12s.x3eq` reproduces
`b5007ef3e257` and `f4e5b55ee1cb`. Append `S05@38ac0d6ba2a` to R108
(omit optional BOUND). `tools/review12_exposure.py:audit` checks all
12 frozen rows in offer order, packet hashes, Float 1 per lane 0–3,
packed 2 per lane 4–7, three files. Closure `31eea6428e18` →
`e29900329a65`. Two repeats. Masked `38ac0d6ba2a`, applying
`tools/model12/pricing.py:default` to `s05-plan.json:rows` and
`s05-kernels.json` with corresponding abi3f/abi3s, 304 CU, 750 W:
**all F0**. Even the four Float releases are not `Single` as required
by `graph/pricing/mi300x.json:ga2_additions`. No GridBased X3f price,
no D19, no D28. No new coverage credit without live gates and reveal.

## R115 — B3 two independent offers, not two launches

Masked `9d039a876eb`, `python3 -B -m cov12b.supply` reproduces
`cb0cd67ea5fc` (1/115 keys, pool digit 3) and `59b9f93a6b72` (1/39,
Slurm digit b). `ptq check-frozen` on both `graph/edits/codex-cov12b-unreleased_*.json`
offers passes. `python3 -B -m pytest -q tools/cov12b`: 12 pass with
R110's native PYTHONPATH plus tools/demand (without native, exposed
control test failed to import Origami). `tools/cov12b/price.py` replaces
the decoder only. `tools/cov12b/supply.py:witnesses` uses X1d and X4ea
to support carrier geometry, not a prior test of the full TN key.

Append `B3@9d039a876eb` to R114. `tools/review12_exposure.py:b3_supply,audit`
confirms B1 identities, policy and adapter pins, four `11111` endpoint
checks and **both** TN GA2 additions still disjoint after S05, later
than the published B3 cut. The b offer is the unused R102 case, not
the exposed control. No held-out numeric prices or timing checked here.

## R116 — cov12 DONE verified

`4b0f1521db4:sessions/codex-cov12/STATUS.md` records finalize at
`bc3709a60be`. Status-only final change. R51 history check on the DONE
tip: contains `025c04005f2`, no old base or patch hits. Masked
`tools/review12_snapshot.sh 76872fe039f`: 47 suites, 1,741 passed in
154 s; only notes/status differ at DONE. Masked DONE tip, `ptq check-frozen`
on `graph/edits/codex-cov12-*.json` and `graph/codex-cov12/eq?-jobs.json`:
30/30. P1 policy and pricing module byte-identical to `671aebfb541`.
C22 registration crosswalk is explicitly through P15/S04; R114 accounts
for its last 12 Equality offers, not the eight remaining X1-F rows.

## R117 — D28 publication and population boundaries

`033da33e5cf:notes/claude-steer-12.md:S28` committed 08:51:35 PST,
shared origin reflog `update by push` **08:51:38**. Require D18
registration published strictly after the latter. S01–05 excluded.
`tools/steer12/arm_cells.py` groups by GA and direction, not allocation.
`0d88e123e87:graph/codex-sweep12s/s02-plan.json:rows` has **wire x1**
even on all 1,200 X1-F rows. Exclude `allocation=X1-F` and check
`stratum` prefix as well as wire, scalar fp8/bf8, GA2 and 1→2.

Replayed S01–04 `tools/review12_score.py:measurements` joined by ID
to `sNN-prices.json:rows` at that pin, median absolute log errors per
arm. Exposed only: regular X1 GA2 additions n=2,205, F2+GA3 .130596
vs P1 .176793 (gap −.046196 before rounding). S02 n=837, gap +.002536.
S28 pooled .098165 vs .129947 reproduces **including** X1-F, as do
239 GA2 removals (153 regular) and 1,452 GA3 additions (1,178 regular).
No fresh result yet. Keep D28 separate from D19, per node, both frozen
arms, numeric batch then plan order, 10,000 paired draws, seed 12298,
n≥32 at the 15:00 publication cut. R111–117 relayed to steering and
affected sessions.

## R118 — S29 closes R112 through P15/S04

`git show 4fb3cce510d:polymorphic-tensile/tools/steer12/sign_cells.py | python3 -B - --pool 15 --slurm 4`
now returns all 19 panels and matches R112 in every displayed cell.
`notes/claude-steer-12.md:S29` also fixes the S27 and S28 denominator.
This checks ordinary resolved/unresolved labels, not a possible R113
missing-resolution schema. Do not count a missing floor as a loss.

## R119 — G1b seal exact; synthetic guard scope

`cd6d26852a4` origin push 08:52:32 PST. Masked snapshot, `ptq check-frozen
graph/codex-sign12/join.json` and `python3 -B -m pytest -q tools/sign12`
(12 passed). `tools/sign12/join.py:design` run on the saved build
`join-<first 12 hex of join.cpp SHA256>` regenerates `2a8409265ccb`,
matching the graph record `graph/edits/codex-sign12-join.json:plan_sha256`.
18 ISA programs, 24 commands per lane. `tools/sign12/rates.py:visits,estimate,contrasts`
uses 15 mirrors × 4 blocks × 8 events × 120 cells = 57,600 timed
slots planned per lane. Missing or failed lanes cannot supply a pooled
rate. This is a freeze check, not evidence of a valid capture.

`tools/sign12/join.cpp:exchange,verify,main` poisons buffers per block,
uses disjoint hot slots and checks every wave's winner and reset. Two
limits: `partial(i+16,p,s) == partial(i,p,s)` by the low-four-bit mask,
so equal-valued address permutations can escape detection. Fixed2's
local term is **computed after** the poll in source, not an accumulator
held through a GEMM. Interpret J−W only as the specified whole-suffix
proxy. No retiming or changes to the sealed instrument. R118–119 sent
to steering and sign12.

## R120 — S06 exhausted regular Slurm X1; D28b is a separate question

Append `S06@ad20c8e3760 BOUND@ced2f2a379b P16@ee2f159ebdc` to
R114, not to the terminal R115 supply screen. `tools/review12_exposure.py:slurm_draw,slurm_bound,audit`
reproduces 1,101 leads → 886 rows in 33 files, closure `293856e3a28c`.
No X1 leads left. X3f: 1,260 leads, 363 components, 1,234 problems,
maximum component–problem matching 363 **before** other filters. This
is not evidence of 363 runnable pairs. S06 registration push 08:54:31
PST is after both boundaries in `b5c10662866:notes/claude-steer-12.md:S31`.
674 GA2 additions potentially D28, 212 GA3 additions, no D28b. Gate
freeze `ced2f2a379b` alone is not an admission.

`44482ee7eec:notes/claude-steer-12.md:S30` matches the native predicate
in `51fc449bce9:tools/eval12/fabric.py:project`. Its `run` hardcodes
FB's 1,024-row roster, so check `provenance` and both frozen arms by
row rather than assuming `run` generalizes. Require `Single` **and**
f32/f32/f32. No retroactive offer from S05 (R114). Optional, seed
12296, paired median-error gap on one Slurm node only. No FB pooling.

## R121 — R113 corrected in P16's contract, not a standard sign panel

P16 in R120 matches the B3 digit 3 case and packet, singleton and
repeat, no draws, no overlap, closure `63b69f274400`. Push order PST:
`504deaabcc6` contract 08:54:56, `ee2f159ebdc` registration 08:55:13,
`8855954206a` gate 08:55:36, `01c8f4093bc` release 08:55:58,
`e0ee104e80c` label commitment 08:57:30. Masked release snapshot,
`python3 -B -m eval12.pool audit P16 ~/pt-data/codex-sweep12p/p16-blind1`
matches `4311faa8c66a`. `python3 -B -m pytest -q tools/sweep12p/test_singleton.py`:
3 passed. `ptq check-frozen graph/codex-sweep12p/p16-release.json` and
`python3 -B tools/review12_release.py 01c8f4093bc P16` agree on
`63c8b588c197`, P1 = F0 +9.16426%, no D19. No timing credit at seal.

`504deaabcc6:tools/eval10/score.py:measurements` and `tools/eval12/score.py:evaluate`
use null resolution and signs. `b5c10662866:tools/steer12/sign_cells.py:main`
would add `None` to a counter, then call `.get` on a null signs table.
Check the missing-floor contract before counting **anything** in this
panel and report one excluded singleton, not an unresolved sign.

## R122 — G1b rates reproduce on both lanes, not a GEMM validation

Masked `05bffd5c3fe`, `python3 -B -m sign12.rates` and `python3 -B -m
sign12.sweeps` reproduce `graph/codex-sign12/{join-rates,sweeps}.json`
(`21fdad3a2ea9`, `4618533d470b`). `orchestration/ledger/sign12-join.jsonl`
equals the local acquisition `join1.jsonl` (`2d41804058d6`). R119 push
to start 80.316 s, 20.118 s on one MI300X pool node, 750 W, ROCm 7.2.0,
all 48 device records gfx942/304 CU/2.1 GHz reference. 56/112 idle
GPU samples **pool-wide** 08:53:53–08:54:12 PST, not lane duty.

Independent recomputation: group `BLOCK` records by lane, g, bytes,
tiles, words, visit. Four unique positions each, mirror determined by
lane+visit parity. Half the signed sum of the four eight-event means
(J positive) × 1,000 gives µs. All 3,600 visits, all 240 lane medians
and all 120 pooled medians agree within 1e−11 µs. Lane minima .52356,
.50600 µs. Even the **largest** H4−3H2 is −1.22769, −1.32581 and
H8−7H2 −3.54575, −3.79006 µs respectively. No borrowing or filtering.
G1b qualifies only for its synthetic term. `tools/sign12/sweeps.py:read`
reproduces 16 pool and three Slurm missed GA3 gains, all at g=2 on
exposed P01–15/S01–04. Neither these misses nor the smaller fixed2
service establishes recall on SG2. R119's proxy limits still apply.

## R123 — P16 counts once in coverage and not at all in signs

`tools/review12_raw.sh 141361af9fb P16` reconstructs the committed
labels `4f364784ecbe` on lane 0, 79.132 s push margin. `ac07b67d70e`
first adds the labels, published with `141361af9fb` at 08:58:53 PST
after R121's commitment. First +14.8100%, repeat +15.1405%, within-run
floors .8846 and .6597 pp. P1 and F0 absolute log error minus zero
−.087684 **point only**. Between-run floor, resolution, sign, interval,
rank and pass missing. `graph/codex-sweep12p/coverage.json:panels.P16`
has null resolved; 31.32% mean busy, 26.32% sampled zero in its 1.916 s
window starting 08:57:17 PST, not the coarse ptq idle estimate.

`coverage.json:files` union with S04 `0d88e123e87`: 155/859 files,
20,371 prior + 15,458 pool + 4,800 Slurm = **40,629** firsts.
`python3 -B tools/review12_signs.py 141361af9fb P16 0d88e123e87 S04`
excludes one missing sign panel; unchanged 20,257 rows and 37/437
gain calls won. R118 command at `b5c10662866 --pool 16 --slurm 4`
reproduces the anticipated R121 TypeError at line 45. R120–123 sent
to steering, both sweeps, cov12b and sign12.

## R124 — inv03 is a separate inventory; S06 recheck includes P16

Masked `793626aad6c`, `python3 -B -m sweep12s.modes s12-inv03` and
`tools/sweep12s/transport.py:inventory` on tasks 0 and 1 reproduce
jobs 68908396 and 68907936 on one other node. `graph/codex-sweep12s/s12-inv03.json:tasks`
has eight distinct bus hashes per task, all sixteen 1002:74a1:00,
SPX/NPS1, 304 CU, 750 W, M3000100. Not two distinct nodes, no
timings, no transfer of binding to the M3000108 sweep stratum.

Same isolated snapshot, `python3 -B -m sweep12s.register S06 --check`
with S21's exact submission refs (`ced2f2a379b`, `ee2f159ebdc`,
`4b0f1521db4`, `9d039a876eb`, `51fc449bce9` in S13 order) returns
`d8b9a30adc4b`, 886 components and zero hits on each of five axes.
That is rechecking **without S06, with P16**, not R120's pre-draw
closure. No scheduler or live gate claim.

## R125 — pool utilization percentages correct; active sample counts mislabeled

`141361af9fb:tools/perfwave9/trace.py:windows` returns `samples=len(times)`
over the full trace, **not** the active denominator. Verified all
`~/pt-data/codex-sweep12p/pNN-timed1/use.jsonl` hashes against
`graph/codex-sweep12p/pNN-score.json:windows.use_sha256`. Keeping
`release.json:started ≤ timestamp ≤ end.json:ended`, flattening all
participating lanes, reproduces every mean and zero fraction. Active
timestamps P01–16 in order: 788, 829, 788, 987, 1156, 1203, 1742,
1613, 2539, 2523, 1691, 752, 140, 116, 21, 19. Eight lanes except P16.

`notes/codex-sweep12p.md:P16 reveal` says 47 active samples; actually
47 total, **5/19** active zeros and 18 ticks in the narrower lane job
window. P15 is 48 total ticks, 32/168 active zeros over 21 ticks.
Relabel full trace counts or report the filtered counts. No change to
the percentages or scores. Sent to pool and steering.

## R126 — S05 submission replay and D28 implementation

Masked `de62538cbc9`, `python3 -B -m pytest -q tools/sweep12s tools/eval12`:
54 passed. `python3 -B -m sweep12s.register S05 --check` with S22 refs
(`793626aad6c`, `e0ee104e80c`, `4b0f1521db4`, `19d699b9325`,
`51fc449bce9` in S13 order) reproduces `6a601bbaa853`, 12 components,
no hits. Neither S05 nor S06 gets live gate credit from this check.

`tools/sweep12s/score.py:registration,d28_eligible,d28,joined` and
`tools/sweep12s/replication.py:decide` match S31 for S06. Strict
push boundary, history allocation and stratum exclusions, scalar
types and direction, both arms required, numeric batch then plan order,
seed 12298, 10k paired draws, node and binding split, n≥32 for the
single 15:00 decision. `registration` needs the plan-adding commit to
be a push tip (true for S06). For any future bundled publication require
first containing push, not commit time. Sent to Slurm and steering.

## R127 — new GA2-removal review: estimator distinction and one off-type case

09:01 steering acknowledged. `b40aab62303:orchestration/specs/codex-ga2r12.md`
and `bcc385ddec8:notes/claude-steer-12.md:S32`: exposed only, no SG2;
at most two pool GPUs for independently frozen synthetic primitives;
candidate and phase-13 fresh test or decline, **no held-out verdict**.

R123 pins, P01–15/S01–04 only. Join `tools/review12_score.py:measurements`
in plan order to `pNN-prices.json` or `sNN-prices.json` by case, GA2
natural 2→1. All P1 = F0. Pool: 815 in 69 files, 94 gains, 692 losses,
29 unresolved, zero gain calls. **814 X1 plus one P05 x4p bf16/bf16/bf16
resolved loss**. Keep it in P1 totals; no Fp8 extrapolation. Median P1
minus observed +27.6267 pp on gains, +34.3846 on losses. Slurm: 239
in 28 files, 45 gains, 184 losses, ten unresolved. One winning and one
unresolved call. Distinct strata, not one performance panel.

S01 n=153: the spec's signed median ln(predicted ratio / measured ratio)
+.263768 F0, +.081723 Fp8 uses `first.median_us[1]/first.median_us[0]`.
Using `1+first.observed/100` gives **+.269589, +.081077**; median
absolute errors .269589 and .086813. S02 X1-F n=86 canonical absolute
.209335 and .068292. Use the two medians for endpoint decomposition,
the canonical observed ratio for scoring (`tools/eval10/score.py:paired`),
and identify the estimator when comparing. Sent to ga2r12 and steering.

## R128 — S07 draw and D28b code, not an admission

Append `S07@cf1ed359e10 BOUND@07f3c770338` to R120. Masked
`tools/review12_exposure.py:slurm_draw,slurm_bound,audit` matches
the D27 source, five-axis closure, X3f ABI, Single f32/f32/f32 GA2
1→2, parent and fabric pins. S07 origin push 09:00:52 PST > S30
08:54:09. Seed 12207, 1,260 leads → 160 incumbents, 80 in each of two
files, post `715191373170`. **363 was before S07**; 425 leads, 203
components, 424 problems, maximum matching 203 remain. No X1 left.

`07f3c770338:graph/codex-sweep12s/s07-gate-freeze.json:binding`
targets R124's inv03 M3000100, not the S01–04 binding. Masked
`tools/review12_snapshot.sh b66ce789e73 env PYTHONPATH=tools:tools/demand python3 -B -m pytest -q tools/sweep12s tools/eval12`:
55 passed. `tools/sweep12s/replay.py:predict,with_fabric` checks both
parent endpoints against the independent P1 run and calls
`tools/eval12/fabric.py:provenance,project` rather than hardcoding FB's
roster. `tools/sweep12s/score.py:joined,d28b,contrast` and
`tools/sweep12s/replication.py:decide` require the later registration,
split by binding and use 12296 in panel then plan order at the D19
cut. Coverage-only without the optional arm is not a replication. No
gate, price, timing or decision inferred from a submission.

## R129 — both singleton reporting fixes reproduce

R118 command with `ea01622875c --pool 16 --slurm 4` matches R123,
P16 separately excluded. This checks the published data; null alone
is not proof of a declared singleton. `2567b2ac6f9:tools/sweep12p/receipt.py:active,summarize`
and `graph/codex-sweep12p/active.json:panels` match the R125 procedure:
27,876 zero / 135,123 assigned-lane observations, sum 5,034,735,
20.6301% zero and 37.2604% mean busy in dispatch-to-end windows only
between 07:23:35 and 08:57:19 PST. No imputation between batches.

## R130 — reflected selector is a no-op; service transfer misses every exposed gain

`f1e469b8185:notes/codex-ga2r12.md:H−1` corrects the premise of the
spec. `tools/model12/pricing.py:calculate,endpoint` uses the split
helper in either direction via `tools/xcov11/price.py:fallback` and
`tools/ga3_10/forecast.py:native_post` retains the native bill. Replacing
that component on geometry despite a different helper is a **new
transfer assumption**, not a missing S charge. Subtract the native
term once, retain the existing paid epilogue credit, and check transfer
on independent primitives before any claim. No H1 seal reviewed yet.

Masked `python3 -B tools/review12_ga2r.py` binds H−1's P01–15/S01–02
labels to the committed prices, plan and serialized post grids. F1=F0
and F2=Fp=F2+GA3 at both endpoints for every removal here. F2=F0 on
1,053 FNUZ rows **only**. P05 `cov12-34466800b5288212` P1=F0 +87.1492%,
F2 +55.3058% is a pressure change, not evidence of a replaced post.

`tools/busyrate9/post.py:knot,estimate`, `tools/cover11/wire.py:validate`
and `tools/tcov11/mixed.py` post span: filter by D type, then g=2 extent
[2^17, 2^24] and 256×4 geometry, without using the symbol as geometry.
Counts are ceilings before stronger helper or primitive checks.

| Exposed stratum | Type out | Extent out | Width out | Candidates | Resolved gains inside / total |
|---|---:|---:|---:|---:|---:|
| Pool | 561 | 19 | 3 | 232 incl. one x4p | 0 / 94 |
| S01 X1 | 122 | 0 | 0 | 31 | 0 / 45 |
| S02 X1-F | 25 | 9 | 5 | 47 | 0 / 0 |

Thus A alone cannot add a true call on this exposed set. B (frozen
Fp8) on 814 pool X1 changes median absolute log error .240979 →
.077049, but only calls three gains, all wins: 3/94 recall. S01
three calls, two wins and one unresolved; S02 no calls and no gains,
so recall is undefined. No held-out conclusion or deployment gate.

## R131 — S34 ranking is budget-dependent even against output area

`afc1fcb1265:tools/steer12/screen_curve.py:load,curve` reproduces the
displayed percentages. Correct `notes/claude-steer-12.md:S34` to
**20,257**, not 20,140, non-singleton rows. Two GA2 gain calls, not
none. P1's first 744 removals capture 182/191 removal gains, **182/201**
of all gains. 744/20,257 = 3.67% of pairs, not time or verification
cost. Gain size sums percentage points, not saved latency. Separate
sorts by machine and GA do not describe partitions of that same queue.

`python3 -B tools/review12_signs.py 2567b2ac6f9 P16 07f3c770338 S04 --screen`
rechecks seals, resolutions and sign counts. As a post hoc control use
ascending M×N alone (R127 small-output hypothesis in the GA2 spec),
same rounded pair budgets, min–max over all cutoff tie orders. Counts
of resolved gains found; descriptive only, no pooled timing effects.

| Queue | Budget | Pairs | P1 | M×N |
|---|---:|---:|---:|---:|
| Removals | 20% | 298 | 110 | 77 |
| Pool removals | 20% | 237 | 78 | 56 |
| Slurm removals | 20% | 61 | 32 | 21 |
| GA2 removals | 20% | 211 | 82 | 90–91 |
| GA3 removals | 20% | 87 | 37 | 14–15 |
| Removals | 50% | 744 | 182 | 189 |
| GA2 removals | 50% | 527 | 139 | 139 |
| GA3 removals | 50% | 218 | 51 | 40 |

**Product implication.** P1 earns a fresh ranking test at constrained
budgets, not a zero-shot switch. Half-budget GA2 capture alone cannot
distinguish P1 from sorting by output area. Preregister the queue,
cost unit, budget, ties, weighting, baseline and verification rule
before a disjoint test. R128–131 sent to steering and affected sessions.

## R132 — D29b cannot pass on the residual X3f shard alone

`b2f41c87c93:notes/claude-steer-12.md:S35` pushed 09:07:30 PST.
Relayed before the timing release: “timing starts after this push”
would include S05, whereas “S06 and any later” excludes it. Require
the explicit group rule before interpreting a result. Count all
eligible non-null additions including unresolved, not just resolved
ones. Use one 15:00 cut per binding; `tools/steer12/screen_test.py:additions`
does not enforce the cutoff, grouping, uniqueness or n≥300 itself.
This estimates the incidence of **resolved** gains, not the probability
of an actual speedup on an unresolved row.

`screen_test.py:upper` at zero gains gives 1−.025^(1/n). Even 0/363
has upper .0101107. The first possible pass is 0/368 (.0099741),
not 0/300. At n=886 the boundary is 3 (.0098632) vs 4 (.0115187).
Do not combine inv03 with the S06 binding to achieve a pass.

`97210f69b24:notes/claude-steer-12.md:S36` pushed 09:09:29 PST
accepts R131 and adds D29c, 20% P1 minus area paired share on SG2,
seed 12009; D29 remains half vs .5, seed 12008. `screen_test.py:main,shares`
uses plan order for point ties if labels are ordered but **sample order**
for bootstrap ties. Verify explicit P1 (not implicit `predicted_delta`),
order and whole roster externally. Report how many draws contain no
gains: those are dropped and an entirely empty distribution would index
an empty list, not support a pass. S36 should cite R131 for ranking and
R130 for native post (708 unprofiled outputs and 346 different helpers).
GA2 at 10% is 57 vs area 43–44, so not uniformly worse either.

## R133 — S05/S06 admitted and priced; S08 only registered

`tools/review12_snapshot.sh 75230d911d7 env PYTHONPATH=tools:tools/demand python3 -BP "$PWD/tools/review12_slurm.py" gate S05 S06`
after routing ABI3f/3s checks through the C20 stash per
`tools/sweep12s/transport.py:check_x3`. Both M3000108, eight distinct
HIP/SMI buses each, 1002:74a1:00 and positive clocks, SPX/NPS1, 750 W.
S05 job 624118 `14a0bb2007a8`, 12 exact pairs in 11 batches, 5 clock
samples, 552.869 s push margin, lanes 0–3 once and 4–7 twice. S06
624117 `85bc8a311d1b`, 886 pairs, 131 batches, 97 samples, 707.881 s.
No timings in either gate.

`python3 -B tools/review12_release.py 164689017dd S05` and `S06`
match 09:10:22 PST price freezes `307a33762701` and `c4446407e803`.
Two and 90 planned repeats. S06 13/212 GA3 D19 long and 674 GA2 D28
candidates. `80ec3c5f16c` pushed 09:10:36 PST; both `sNN-timed-freeze.json`
SHA256s `f5573fa1bebe`, `2418d4fb9d36` match `orchestration/ledger/frozen.json`,
plan, prices, gate and unchanged binding `ae9e5ea847de`. Require live
timed receipts, 60 s margins, seals and reveals before any credit.

Append `S08@a3917296cf5 BOUND@75230d911d7` to R128. Seed 12208,
425 → 160 exact X3f pairs, closure `0b961ab8a58c`; 49 leads, 49
problems and 42 components, matching bound 42. S07+S08+residual
now at most 362 X3f pairs before gates.

## R134 — G2 sealed; exposed SG negative control reproduced

`9a5a755d7c1` origin push 09:06:18 PST, edit `2c0b304ce386`.
`tools/sign12/pricing.py:Premium,schedule,apply,calculate` uses R122's
G1b table, not G1a or an exposed adjustment. On support S becomes
S−R+2100H; T unchanged. Outside, keep P1. `73bfbe71b1e:notes/codex-sweep12p.md`
accepts the distinct SG2 contract: 1,000 ordered rows, always-slower
primary and direct paired net vs P1, not a numbered sweep or D19 input.

Masked snapshot `bb4a3646827`: `ptq check-frozen graph/edits/codex-sign12-sign.json`,
21 `tools/sign12` tests passed. `tools/cover11/cpu.sh python3 -B -m sign12.sg_replay`
reproduces `graph/codex-sign12/sg-replay.json` `5acb2d5594ce` exactly.
On 567 **exposed SG** removals: 337 active; 7 wins, 10 losses and 3
unresolved calls removed, two losses kept, no new calls. +3 vs P1
still −2 vs always slower; median absolute log error **worse** by
.072208. No held-out SG2 result. R132–134 sent to steering and peers.

## R135 — B4 CPU screen reproduced; B5 needs a clock witness

`tools/review12_snapshot.sh 6806f237f6a` under the R134 CPU mask:
`python3 -B -m pytest -q tools/cov12b` 17 passed. `python3 -B -m
cov12b.outputs` reproduced `graph/codex-cov12b/outputs.json`
`ac90830bf06c` and all six refusal screens. 98 files / 549 keys,
including 326 amax vetoes. `tools/cov12b/outputs.py:packet_check,d27`
replayed 62/62 five-bit native endpoint checks; of 31 keys, 12 need
a distinct derivative/reduction price, five lack a disjoint E control,
14 have only five distinct problems **before** the two B4 proofs.
Closure `715191373170` is through S07, not S09. No new timed credit.

Eight `ptq check-frozen` checks passed (outputs, six refusals, writer).
`tools/cov12b/aux_probe.py:design` on the saved disassembly and build
manifest reproduces `graph/edits/codex-cov12b-ewriter.json` `833e043cf283`.
The synthetic comparison in `tools/cov12b/aux_probe.cpp:writer` changes
ReLU as well as the Half E conversion and store. It is **not** isolated
memory bandwidth. No GEMM ratios or evaluation clocks in this design.

**R135 sent immediately to steering and cov12b.** `6806f237f6a` origin
push 09:12:39 PST. Private `ewriter.jsonl` `365418b493e3`, same commit
and freeze, pool admission 09:13:04.350 and timed-start 09:13:06.369
on the pool clock. The +27.369 s raw difference mixes clocks.
`tools/cov12b/auxpool.sh:31–41` requires local push+60 before dispatch.
This is neither proof of an early run nor a reproducible lower bound
from the raw ledger alone. Preserve a local/pool/local bracket and
local command evidence, quantify clock stability assumption and get
the D13 ruling before credit; no timestamp rewriting or automatic retry.

## R136 — S09 exhausts this draw; D29b cutoff depends on the binding

R133 joint replay (omit intermediate BOUNDs), append
`S09@d797310a299 BOUND@970d3245657`. `tools/review12_exposure.py:slurm_draw,slurm_bound`
reproduces 49 → 42, two files, seed 12209, exact plan `a29738876ebc`,
closure `ad7cd06a0b1f`. Zero X1 and GridBased X3f leads. Not a bound on
future B4 releases. New gate freeze pushed 09:13:00 PST, not admission.

`a8c3f5a7726:notes/claude-steer-12.md:S37` pushed 09:13:09 includes
S05 and **all later** additions (so also S09). `b8d66699b8e:notes/codex-sweep12s.md:S26`
reports all four jobs on the S05 binding pending at 09:13:11; recheck
actual starts. `graph/codex-sweep12s/s0{5..9}-{plan,gate-freeze}.json`
puts S05/06/08/09 on `ae9e5ea847de` (12+886+160+42 = 1,100), S07
on `6b0094248317` (160, descriptive). All natural 1. No mixing.

Independent test inversion: at p=.01, sum `comb(n,i)*.01**i*.99**(n-i)`
for i=0..x; pass needs <.025. At 898 or 940 the largest passing x is 3;
at 1,058 or 1,100 it is 4 (for 1,100 the CDF is .014750 vs .036848
at 5). Thus **do not carry S06's x≤3 through to the final decision**.
Count only actual eligible publications by 15:00; no early pass. S37's
`tools/steer12/screen_test.py:main` now implements R132's D29/c order
(`--plan`), explicit P1, sample tie and empty-gain rules. D29b still
requires caller-side grouping, minimum n, unique roster and publication cut.

## R137 — SG2 G3 evaluator preview, not live admission

Masked `cba350118b1`, `python3 -B -m pytest -q tools/sweep12p tools/eval12`
63 passed. `python3 -B -m sweep12p.register SG2` (no write) reproduces
G2 directory `648f0667e060` and packets `5bf78b1e8014` through S09.
`tools/sweep12p/sign.py:reserve,registration,project` binds exact order
`0dda644f70fe`, natural 2/4/8 counts 405/365/230, T unchanged and P1
fallback on abstention. All inputs fp8/bf8 combinations; D is f32 on
444, f16 on 289 and bf16 on 267. `tools/eval12/score.py:sign_panel,sign_test`
uses integer paired contributions on all rows (seed 12006), separate
primary vs slower and direct contrast vs P1. P1 fallback is **not**
an independent prediction by the new mechanism. Report active support
alongside all-row results. No forecast, hardware check or timing inferred
from this preview.

## R138 — R135 clock evidence supplied; all B5 rates match

Masked `2c3954bfe76`, `python3 -B -m cov12b.aux_rates` reproduces the
four files and `ptq check-frozen graph/edits/codex-cov12b-aux-service.json`
passes (`62d17051656a`). Separately matched the local acquisition to
`orchestration/ledger/cov12b-ewriter.jsonl`, `stat -c %W` for both
redirects and the download, and all three `b5.clock` triples to
`graph/codex-cov12b/ewriter-clock.json`. Redirection creation at
09:13:53 PST gives **≥73 s** allowing a second for push precision,
assuming these are the launcher redirects opened before dispatch.
Workstation minus pool envelope [53.898,54.122] s from the **later**
brackets gives timed-start lag [80.267,81.491] s using unrounded
offsets, conditional on stability. Both support D13; the raw +27.369
is still not a 60 s margin on its own. No repeat indicated.

MI300X M3000100 lane 7, 750 W, ROCm 7.2.0; both boundary snapshots
131/900 MHz core/memory, not running frequencies. Independently summed
the four event means with B positive, A negative, divided by two per
visit, checked parity and took medians. All 225 visits, ≥14 positives
per cell; all 15 `groups*32768/median` rates match `ewriter-rates.json`
`f47e1a95e1d5` to 1e−12 relative. `orchestration/bin/ptq:tranche_summary`
left-holds pool samples clipped to 09:13:06.369–12.716 raw pool PST:
76.239% idle over 6.347 s. Not the admission-to-return interval, lane
duty, or the unweighted 55/64 idle observations across eight snapshots.

## R139 — T overpricing on exposed GA2 gains is real but not specific

`74278c8463c:tools/ga2r12/exposed.py:SOURCES,load` admits P01–15,
S01–02 and the old SG only, not SG2. `arms.py:transfer,replace,evaluate`
uses the R17 slot **as a hypothesis** despite different helpers; removes
native post, adds replacement plus only write excess, leaves T unchanged
in A and C vs their respective clocks. B uses both frozen Fp8 endpoints
where supported, else P1. No new fitted constant in these paths.

Independent read of `graph/codex-ga2r12/h0-rows.jsonl` (815/239/433
rows respectively). Restrict to fp8/bf8 D, classify by canonical resolved
sign, compare T cycles/2100 against first T median µs. All resolved gains
have D8; both P1 and B overprice T on **every** gain. But so do they on
many losses. Unresolved excluded from this contrast, not counted as losses.

| Exposed set | Gains | Minimum P1 excess on gains (µs) | P1 high on losses | B high on losses |
|---|---:|---:|---:|---:|
| Pool | 94 | 1.12963 | 188/439 | 266/439 |
| Slurm | 45 | .16224 | 60/92 | 72/92 |
| SG | 90 | .00716 | 253/284 | 271/284 |

This conditions on observed T/S; it cannot identify a causal T cost
or a prospective sign rule. Median K on those losses is 16,384 in
each set vs 2,048/4,096/4,096 on gains. On **all** rows sorted separately
in stable plan order, ascending predicted delta, P1 vs B at 20% captures
60 vs 60, 21 vs 21 and 62 vs 57 gains. At half budget: 94 vs 91,
45 vs 39 and 90 vs 83. B has lower median absolute log error on each,
but calls only 3/94, 2/45 and 8/90 gains. No fresh claim or threshold
change. R138–139 sent to steering and builders.

## R140 — SG2 registered; four-key release breaks three-key replay

`009278f465d:notes/claude-steer-12.md:S38` accepts B5 D13 and R136,
records SG2 authorization. Qualify the inactivity wording: no held-out
supply is not whole-pool idleness (R138 lane 7 calibration).
`008d52b54b9` pushed 09:21:13 PST. Checked `graph/codex-sweep12p/sg2-plan.json`
`e5bb9da38d25` against all 1,000 reserve entries plus `wire=x1` and
`stratum=g{natural}` in exact order. Seed 12006, 100 planned repeats,
G2 pin `9a5a755d7c1`; kernels and packets unchanged from R137. No
new timing credit.

`48a3e846856:tools/eval12/release.py:contract` adds the independent
model12 F0 from `prices.reference[case]` to the original P1/P1+S/zero
triple. `score.py:sign_panel` requires four keys. But `5e033c90bf2:tools/sign12/score.py:join`
passes that entire forecast to `tools/sign12/outcome.py:attach`, which
requires equality to the three original keys. Masked synthetic test:
one matching case, identical body, uid, problem, GA3 2→1, P1=1,
P1+S=2, zero=0 passes; add only F0=.5 to `predicted_pct` → ValueError
`prices differ from independent release`. This is a post-disclosure
replay defect, not a failed gate or a reason to reprice. Sent to sign12,
sweep12p and steering: bind the F0 endpoints separately, require exactly
four released keys and exact G2 projection; test the valid case and a
corrupt F0. Do not alter G2 or relax the identity check.

## R141 — E1 is a comparison of launch paths, not names

`d60d511bc51:notes/claude-steer-12.md:S39` sets 255/272. Verified:
binomial upper tails under .90 are .019959 at 255 and .033884 at 254.
Keep this as the agreed decision rule. This gain-enriched sample with
matched cell counts is not an iid sample of the library or evidence
on unresolved rows. Even 255 total matches permits 17 misses among 136
gains. Report each direction and outcome; keep failures in the primary,
missing in magnitude with explicit support. Fix the zero/tie rule.

`4faf6b92dd5:graph/codex-sweep12p/pNN-{plan.json,labels.jsonl}` P01–16,
commitment hashes checked, `tools/review12_score.py:measurements`:
resolved gains/losses by encounter order remove3 35/320, add3 4/5516,
remove2 94/692, add2 3/8413. Gains include one X4e and one X3f. One
`random.Random(12010)` and `.sample(losses, len(gains))` per cell gives
loss set `d49237251d02` in encounter order, `b12ea63e990f` in sorted
add2/add3/remove2/remove3 order (SHA256 sorted IDs joined by LF, no
final LF). Freeze the order before dispatch, no substitutions.

`projects/hipblaslt/clients/common/include/testing_matmul.hpp:8429–8473`
logs the **requested** split-K and kernel names, which can reduce to the
main name under tuningEnv. `library/src/amd_detail/rocblaslt/src/tensile_host.cpp:getKernelNameFromData`
joins names, not code bytes or argument images. Require untimed actual
problem/predicates, strides, scales, epilogue, CO, normalized kernargs,
grid, workspace and helper sequence against research S and T. No witness
means not feasible, not a matched launch. Sent to steering and sweep12p.

## R142 — SG2 gate and four-column freeze verified; R140 closed for prices

`tools/review12_snapshot.sh 4faf6b92dd5 tools/cover11/cpu.sh python3 -B -m eval12.pool audit SG2 ~/pt-data/codex-sweep12p/sg2-blind1`
regenerated `85ff65bbe346`: 1,000 S/T pairs in 106 batches, 8 PCI
witnesses, gfx942 304 CU, no repeats or timings. Gate pushed at 09:22:20
PST, release `7c675cbb81bd` at 09:24:00 PST; `ptq check-frozen` and
`python3 -B tools/review12_release.py 4faf6b92dd5 SG2` pass. Plan,
gate, jobs, prices, screen, packets and directory match the receipt.

`27586ba4975:tools/sign12/outcome.py:endpoints,bind_reference,attach`
under the same mask: 33 tests pass. Regenerated G2 `1eb8190c6caa`
and model12 `b9e8288f1c3b` from release inputs, matched the archive
and all 1,000 exact four-key projections using plan identities, not
labels. Actual D13, D17 and final scoring still require disclosure.

## R143 — Only nine calls remain, six inherited

Without labels, from R142 endpoint replay: 573 active, 253 outside
the four-wave LSU4 suffix, 174 unmeasured payloads. P1 calls 58 gains;
P1+S retains 3 active and 6 unchanged fallback calls. It cancels 27,
21 and 1 calls at g=2,4,8 and creates none. Thus recall cannot improve
over P1 here; even nine wins cannot clear strict .16 recall with ≥57
resolved gains. No inference yet about observed recall or net hits.
Keep all 1,000 firsts; separately attribute any change to those 49
cancellations. Not a test of ranking (D29/c). Relayed before reveal.

## R144 — H1a geometry and bills survive label removal

`47dd051f3e7` pushed 09:21:41 PST. Masked `tools/cover11/cpu.sh`:
`pytest -q tools/ga2r12` 25 passed, `python3 -B -m ga2r12.probe`
and `ptq check-frozen graph/edits/codex-ga2r12-probe.json` pass
(`fa10b6bb7a13`). Binary hash matches. Reversed H0 rows, removed all
but `site,allocation,vector,elements,out,workspace,groups,native_post`
and M,N: `tools/ga2r12/probe.py:select` exactly reproduces all 21
shapes and bills. This tests data dependence of the implemented draw,
not independence of the research question from prior exposed results.

`control.py:run,acquire` uses one builder lane. `post.cpp:Shape::events`
alternates WPPW/PWWP; `capture.py:events,dispatches,compare` requires
positive median service, all waves exact and strict R17 improvement on
nine matched shapes overall and per output. Twelve D8 diagnostics are
not transfer evidence. This tests the incremental synthetic chain, not
the shipped helper or a fresh sign rule. Require acquisition witnesses
separately. Relayed to steering and ga2r12.

## R145 — SG2 disclosed; raw replay confirms sign failure

`tools/review12_raw.sh 7184d9e88af SG2`: independent release, labels,
resolution and score checks plus masked `eval12.audit.collect` from the
pool receipts. Freeze `4faf6b92dd5` push 09:24:00 PST, first batch
09:26:18.059–18.245 (lower margin 138.059 s); commitment only
`1c7cbc44570` pushed 09:28:13, disclosure in `952f611dd35` push at
09:28:45. Exact `87dca06ad475` labels, 1,000 unique bodies, UIDs,
problems and symbols, 100 repeats. R104/R137/R140 reserve unchanged.
Now 41,629 firsts (36,829 pool + 4,800 Slurm), still 155/859 files.
SG2 is not a D19 wave or part of the earlier sweep sign denominator.

`graph/codex-sweep12p/sg2-trace.json`: eight M3000100 MI300X, 750 W,
HIP 70226015, boundary clocks 131–132/900 MHz, not execution clocks.
`tools/perfwave9/trace.py:windows`: 09:26:18.045–09:27:29.161 PST,
suite 71.116 s, offset +51.704 ± .093 s. 15.881% zero, 19.838% mean
busy on 5,560 suite-window lane observations; 728 full timestamps and
5,107 within individual worker intervals are different denominators.

`sg2-{labels.jsonl,prices.json,score.json}` joined by case. Of 70 gains,
905 losses and 25 unresolved, P1+S calls 2/4/3 respectively: precision
2/9, recall 2/70, net −2 vs always slower (mean −.002 [−.007,.003]).
Six inherited calls give 0/3/3; three active calls give 2/1/0. The 49
cancellations remove **21 wins, 23 losses and 5 unresolved**, hence +2
net vs P1 (mean .002 [−.011,.015]), not superiority. Full median absolute
log error gap +.068635 [.050052,.082434] is worse. Active 573 alone:
P1 .13894 → .30239; fallback 427: .06689 unchanged. Active-only 2/3 is
not the all-call precision. No new threshold or deployment evidence.

## R146 — D29 and D29c pass, within the registered comparisons

`a8c3f5a7726:tools/steer12/screen_test.py 7184d9e88af` with SG2 labels,
release and `--plan` reproduced independently: stable sort by P1 or
M×N in plan order, bootstrap via `Random(seed).randrange(1000)` in
draw order, stable NumPy argsort per draw, 10,000 shares, sorted zero-
based entries 250 and 9749. Neither stream dropped a draw. D29 seed
12008: 70/70 at 500 [1,1] vs .5; last gain rank 254. This degenerate
interval only resamples observed support, not a guarantee of capturing
every gain elsewhere. Gains span 27/36 files. D29c seed 12009: P1 67/70
vs area 30/70 at 200, paired +.528571 [.410959,.646154]. P1 cutoff
unique; area takes 12 of 13 tied including both gains, so an alternative
tie order could score 29 or 30. Area at 500: 58/70.

## R147 — Challenge with a simpler structural queue next time

**Post hoc**, same inputs: 68/405, 2/365 and 0/230 gains at natural
GSU 2, 4 and 8. The P1 top 200 contain 143/43/14 of those classes;
area includes 44/72/84. Sorting by `(natural, M*N, plan position)`
captures **68/70 at 200 and 70/70 at 500**. This does not negate D29c
or prove superiority of the simple queue. Preregister it on fresh data
before claiming graph prices necessary. Within g=2 alone at 81 of 405,
P1 captures 54 vs area's 37 of 68. No g=8 recall estimate is defined.

Count budgets are not cost budgets. Descriptive proxy only: sum of both
`first.median_us` per pair totals 105,865.68 µs. P1 top 20/50% consume
6.06/37.37% of this sum vs area's 9.51/24.25%. This excludes repetition,
setup, checks and parallel scheduling. Not verification wall time or
production latency saved. R145–147 sent after disclosure.

## R148 — B6a matches its frozen service assumption, not measured transfer

`a8956aa50d4`, masked `python3 -B -m cov12b.aux_control` with `register`
and `jobs` separately, `ptq check-frozen graph/edits/codex-cov12b-aux.json`:
closure `ad7cd06a0b1f`, no prior hits across five keys, plan `8fb709cd5577`
pushed 09:25:21 PST, packets `59dfe473fa92`, jobs `4a0087231ea3`, edit
`b443c3df6dea` pushed 09:26:43. Public controls only. Matched final-writer
groups and widths in `graph/codex-cov12b/b6e-packets.tsv` to the edit.
`tools/cov12b/charge.py:endpoint` and `aux_price.py:extend` add
2100 × wave-rounded elements / B5 rate to F0 on each side. At Half
128×128×320, S main 1×256 vs T post 16×256: +1571.37/+107.46 cycles,
−30.0161% → −31.8761%. FNUZ 1×1×128: 1×128 vs 1×256, +8.36/+4.21,
+.3227% → +.3222%. Group knots measured, **work transfer not measured**:
B5 used 32,768 elements/group, not 1,024 on Half T or one logical
element billed as 64 on FNUZ. Even an untimed correctness pass cannot
validate this performance hypothesis. Relayed to steering and cov12b.
Separately `04fa910a7be:notes/claude-steer-12.md:S40` closes R141's
contract issues: sorted draw, actual witness, no replacement, zero
disagrees, mandatory denominator and scope. Feasibility still separate.

## R149 — GA2 exposed endpoint ceilings hold; check false calls too

`52f8fa937bd:tools/ga2r12/bounds.py:arm_limit,envelope` under the mask:
28 tests pass, `python3 -B -m ga2r12.bounds` reproduces `8cc7b6c747d5`.
Independently compared each of the four T bills to its corresponding S
bill and to all four S bills on resolved gains in R139. Any convex blend
with common weights needs at least one favorable pair, and independent
weights need at least one favorable cross-pair. Exposed upper counts
(common/independent) pool 3/5 of 94, Slurm 2/2 of 45, SG 8/8 of 90.
No conclusion about a different mechanism. `tools/ga2r12/staged.sh`
retains the R144 pin, verifies ancestry, seal and staged files, and
invokes the original command on that snapshot. Not evidence of execution.

Complement to the exact-T diagnostic: on **all** rows, call if first T
median × 2100 is below the specified S bill. Wins/losses/unresolved:

| Exposed set | P1 S | B S |
|---|---:|---:|
| Pool | 92/28/20 | 92/80/21 |
| Slurm | 40/8/4 | 41/32/5 |
| SG | 87/51/18 | 89/149/19 |

Even using measured T with B on S misses .51 all-call precision on
pool (92/193) and SG (89/257). Not an upper bound on precision or a
deployable rule. Sent to steering and ga2r12 without any SG2 results.

## R150 — E1 exact draw, but one main name requires two images

`fdddb6d4cf9` masked `python3 -B -m sweep12p.e1` reproduces
`graph/codex-sweep12p/e1-sample.json` `bfb71f5245a0` and S40 loss set.
269 X1, two X3f, one X4e. Rejoined `e1-images.json` by sample hash and
each row's expected main name. `tools/sweep12p/e1_images.py:audit`
counts **rows**, not files: installed hits 147 rows but just 30 of 59
distinct names; one other build hits one name for four rows. Zero exact
matches, even looking across the returned main hashes regardless of name.
This checks the committed inventory, not a new remote scan or dispatch.

There are **60 expected hashes for 59 names**. P05 X4e case
`cov12-969006908bb16ba5` requires `79db6c6249e85e`, while five X1 cases
in P05/P09/P10 require `608f1d5ffd8c7c` at that same path. A single
static flat-directory override cannot supply all 272; bind by digest
and check the actual launch or count the refusal. Sent to sweep12p and
steering. `0593eb8fe77:notes/claude-steer-12.md:S41` adopts R147's
structural queue limitation and distinguishes ranking from sign gating.

## R151 — Full H0 replay; even the outer G3 envelope misses both thresholds

`tools/review12_snapshot.sh 74278c8463c tools/cover11/cpu.sh python3 -B -m ga2r12.exposed`
finished successfully: all 815/239/433 exposed rows, both saved outputs
exact. Separate SG2 check: `8440b0fa112:graph/codex-sign12/sg2-deltas.jsonl`
`0c0a01d81186` matches `outcome.json` and every ordered release identity,
G2 price, R, H, abstention, cycle pair, observed delta and resolution
from `4faf6b92dd5` and `7184d9e88af`. No SG2 input to H0.

Independent check of `tools/sign12/bounds.py:bound`: enumerate all
`9a5a755d7c1:graph/codex-sign12/join-rates.json` H values at fixed
natural split and output bytes. For active rows test S−R+2100H > T
with original P1 cycles; for inactive keep P1. Always called: 2 wins,
4 losses and 3 unresolved. Sometimes called: 5 wins only. Never:
63 wins, 901 losses, 22 unresolved. Even allowing row-specific convex
averages in those ranges cannot beat 7/14 all-call precision or 7/70
recall. Both below the strict gates. Not a bound on other mechanisms.
`orchestration/finalize-history.sh codex-sign12` at `3518f656c8d`:
`contains_old_base=no host_hits_in_history=0`, current base `025c04005f2`
is ancestor. Only notes/status changed after outcome publication.

## R152 — B6b correctly refused despite zero process exit

`4f640f1164f`, masked `python3 -B -m cov12b.aux_veto` and
`python3 -B -m cov12b.aux_archive` reproduce **REJECT** `b79b3546111a`
and P1 plus four-file E overlay `fc891e96757f`. Lane 7, MI300X, 750 W,
runtime/driver 70226015, untimed. `graph/codex-cov12b/b6e-veto.json`:
redirects opened 129 whole seconds after the R148 push stamp, pre-run
pool clock +88.855 s even before offset correction. Both controls
excluded: FNUZ 8/8, Half 6/8 (column checks 0 on S and T, not 8).

`tools/cov12b/aux-live.patch:compare` samples nonzero every 256 elements.
With leading dimension 128 all 64 samples have index 0 mod 128. The
reproduced column reference has 66 positive, 62 negative entries but
entry zero −1.177754 before ReLU, hence a legitimate zero on D at
every sample. This explains a possible false rejection, not proof of
device correctness. Keep B6 rejected. Require B7's separate freeze,
unchanged public controls and all-element oracle, not a status waiver.
R151–152 relayed to steering and the relevant builders.

## R153 — S42 census arithmetic matches; 22 E files are not an offer

`78c5257a8ca:tools/steer12/envelope.py --census 4b0f1521db4 --coverage fdddb6d4cf9`
plus independent path sets from `graph/codex-cov12/residual-census.json`
and `graph/codex-sweep12p/coverage.json`: union 859, intersection 12,
716 residual minus those 12 = 704 still uncovered. First-reason counts
match S42. All 22 forward E files are GridBased, originally 11 Half and
two fp8 pool, nine Half Slurm. Not evidence of 22 bindable files. B6b
is a veto; even B7 correctness needs full reclosure including controls,
D27, forecast and fresh held-out timings for new coverage credit.

`04ab9f0d7a1:notes/codex-sweep12s.md` transfers only the digit-b B3
offer `cov12b-e6c32cdcc449ebb4` to pool, not E. No registration or
timing credited. Treat any ensuing singleton as descriptive like P16,
not a confidence test. Sent to steering, both sweeps and cov12b.

## R154 — Joint GA2R test is prospective and conditional on independent inputs

`e548fa1ff0e:tools/ga2r12/trial.py:parent,draw,join,evaluate`, masked
`python3 -B -m pytest -q -p no:cacheprovider tools/ga2r12`: 37 passed.
Cross-checked the workspace guard on all 1,486 X1 analogues from R139
(exclude one X4p): all have `[8*tiles*MT0*MT1,0]`, noise `GA2/g>1`.
Minimum 500 and maximum 1,000, no top-up. Magnitude upper <0 and sign
lower >0 plus strict all-call precision and recall required jointly;
paired vs P1 descriptive. Draw seed 12001, test seeds 13021–13023.

`join` consumes audited inputs. It cannot itself certify predecessor
completeness, stock/USO eligibility, allocation provenance, serialized
launch identity, candidate seal or publication order. Keep those gates
external per H2a. Freeze one survivor before fresh access. No new trial,
candidate endorsement or supply claim today. Relayed to ga2r12 and steering.

## R155 — sign12 DONE verified

`tools/review12_snapshot.sh 3518f656c8d`: independent masked `ptgate smoke`
exit 0, 47 suites, 1,730 passed, zero failed, 158 s. Together with R142,
R145 and R151, the final history and evidence support the DONE claim.
The deliverable is a tested rejection, not adoption. Sent to steering.

## R156 — E1 staged launch is not a witness of scalar values

`tools/review12_snapshot.sh 41b7cf0ad45 tools/cover11/cpu.sh python3 -B -m sweep12p.e1_stage`
(omit snapshot banner) reproduces `fa78ef9ea7c0` byte for byte, 269 X1,
two X3f, one X4e. The separate release roots in `tools/sweep12p/e1_pool.py:library`
address R150. `witness` compares normalized pointer roles, non-pointer
bytes, geometry, module digest, symbols and requested workspace for the
captured sequence. It does **not** read what the scales point to. In
`projects/hipblaslt/clients/bench/src/client.cpp:570`, 1 selects scalar
format; `clients/common/include/testing_matmul.hpp:4803` initializes the
data separately. State scale equivalence at the packet level only.

`e1_pool.py:121–126` prints `ldd` matches, but only requires no missing
libraries; `:107` puts the actual probe inside an assertion. Require
exact loaded paths for the hashed host libraries, unoptimized Python,
observer and job hashes, PCI/revision and timing flags. `e1_trace.cpp:hipExtModuleLaunchKernel`
exits in warmup: distinguish untimed witness from unobserved timed
calls. Pin even-sample log median, client precision/units, SD and
incomplete-pair treatment before timing. Sent to pool and steering.

## R157 — B7a matches B6 except verifier; S29 transfer still disjoint

`81f56a118c9`, masked `tools/cover11/cpu.sh python3 -B -m cov12b.oracle jobs`
reproduced jobs `93e952d09c98`, edit `b420cbe504a9`, pushed 09:37:29
PST. `tools/cov12b/oracle.sh source` assembled `probe.cpp:reference,compare,Arm::gate`:
for both TN cases A[row,K] and B[col,K] dot indexing matches `generate`;
the first non-exact trial checks separate rounded E and ReLU D intervals,
the second checks bitwise replay. Nonzero is reduced across every active
wave on both trials; status 16 cannot equal pass code 8. Not an exact
reference on random inputs or a test of other layouts or batches.

Append `B6@81f56a118c9 HANDOFF@04ab9f0d7a1` after S09 in R135
(omit BOUND). `tools/review12_exposure.py:b6_controls,audit` matches
predictions, veto, packets and jobs modulo verifier binary and source.
Permanently exclude these two controls once, **not** once per verifier.
Post digest `06d23a78e095`. Digit-b B3 `cov12b-e6c32cdcc449ebb4` still
disjoint. Reclose at registration and admission; no P17 or E credit yet.

## R158 — S08 live gate verified, S05 seal witnessed

`tools/review12_snapshot.sh 17c55129595 env PYTHONPATH=tools:tools/demand python3 -BP "$PWD/tools/review12_slurm.py" gate S08`
reproduces `9b6b89b2e31a`, 624141, 160 pairs, 16 batches, 41 clock
samples, +1757.332 s. Binding `ae9e5ea847de`, eight distinct buses,
1002:74a1:00, M3000108, SPX/NPS1, 750 W. Require P1 and F2 before
timing for D28b. Same push at 09:40:46 PST sealed S05 labels
`50fcf5925587` against R133's forecast and timing revision; no public
labels in that commit. R157–158 sent to steering, sweeps and cov12b.

## R159 — S05 and S06 raw reveals match; same six calls miss on both D28 arms

R158 masked command with `458dc16c6bb timed S05` and `a39547080f9 timed S06`
(replace revision and final arguments), plus `python3 -B tools/review12_score.py a39547080f9 S05 S06`.
`tools/review12_slurm.py:publication,reveal` now checks the first push
containing each seal/reveal, retaining exact tip checks for dispatch.
S05 sealed 09:40:46 PST. `752a47e810c` was **not** its own push:
published inside `458dc16c6bb` at 09:41:47, revealing S05 and sealing
S06. S06 revealed at 09:42:52. Each seal precedes its own disclosure.

Both `ae9e5ea847de`, eight buses with PCI/revision, cap and clocks as
R133. Job 624147, +1698.117 s, 13 batches, seven clock samples, labels
`50fcf5925587`: 12 firsts, P1 = F0 vs zero −.33818 [−.42691,−.18896].
624148, +1710.174 s, 176 batches, 151 samples, `d695d33375d8`: 886
firsts, −.34801 [−.37848,−.31812], seven P1 gain calls, all lost.
Magnitude passes both; no resolved gains in 898, not final D29b.

`tools/review12_score.py:slurm,verify` on S06 X1 GA2 1→2, seed 12298,
674 rows: F2+GA3 minus P1 −.04935 [−.06063,−.03764]. The six gain
calls on each are the **same** six cases and all lost. D19 13/212
long: −.01397 [−.06615,+.05313]. Both descriptive until the cut.
`graph/codex-sweep12{p,s}/coverage.json` file sets at `fdddb6d4cf9` and
`a39547080f9`: union 158; 41,629 + 898 = 42,527 verified firsts.

## R160 — S09 gate reproduced; S08 and S09 dual forecasts precede timing eligibility

R158 command at `752a47e810c` with `gate S09`: 624149 `7fc0523e9e4e`,
42 pairs, eight batches, 18 clock samples, +1658.214 s, same binding and
device checks. `python3 -B tools/review12_release.py 458dc16c6bb S08` and
`a39547080f9 S09`: P1 = F2+GA3; recalculated positive fabric gaps 107/160
and 30/42. Other rows stay in the denominator. Forecasts `ca392d70f36b`
and `46de14c688f6` match ptq, fabric code hashes and `7b48310691b`
evidence. `a0783a849a0:graph/codex-sweep12s/s0{8,9}-timed-freeze.json`
`ffb0fc1775fb` and `e628dfdf31f1` match registry, gate, binding, plan
and forecast hashes. Push 09:43:04 PST; earliest admissible start
09:44:04. No timed credit yet. R159–160 relayed to steering and sweeps.

## R161 — E1 first 112 untimed witnesses match; not a full-panel proof

At 09:44:47 PST `python3 -B tools/review12_e1.py 112` matched the first
224 lane-0 receipts `5c01d92f5185`, 224 main and 82 helper launches.
`arguments,stages,audit` use the frozen packet to read expected pointer
roles, enforce a one-to-one mapping across stages, compare every other
byte, module path suffix, name or symbol hash, grid, workgroup, flags,
workspace, stage order, capture hash and successful warmup-stop log.
In memory on the first GA2 removal, corrupting grid, workspace, one
non-pointer byte, helper alias or removing the helper each raised
`ValueError`. No private pointer values stored in git. Module hashes
checked against receipts, not a fresh remote filesystem measurement.

`52d8dd78900:notes/claude-steer-12.md:S43` adopts R156. Correction:
R156 reproduced the **payload**, not all live dispatches. S43's five
invocations per side and ln(ratio of medians) supersede the four paired
log ratios in `41b7cf0ad45:notes/codex-sweep12p.md`. Freeze order
including the fifth, warmup/hot counts and failure handling before any
timing. Sent to pool and steering. No new held-out credit.

## R162 — B7 verifies two controls; B6 remains rejected

`tools/review12_snapshot.sh 1f48dbbed25 tools/cover11/cpu.sh python3 -B -m cov12b.oracle_replay`
reproduces 16/16 untimed checks, `4b2951a8171a`. Independently compared
`graph/codex-cov12b/b7e-trace.json:files,prior_to_any_batch` against
all nine private files and all three stderr and D18 hashes. No batch
in those three stopped attempts. `b7e-gate.json:run,clocks,closure,rows`:
push 09:37:29 PST, earliest admitted redirect +395 s, pool sample
+349.218 s, lane 7, MI300X M3000100 750 W before and after, gfx942
304 CU runtime/driver 70226015. Reclosure against 34 other plans:
two components, zero hits on all five axes. The COLS digest 2046820352
repeats on S and T **with** the separate full E/D check in R157.

These are still the same two exposed controls. Require reclosure with
both excluded once, D27 and fresh forecasts for any new offer. No
held-out timing, E adoption, or credit for the 22 gross files. Relayed
to cov12b, steering and both sweeps.

## R163 — S46 reproduces separately on both machines, not yet a decision

`python3 -B tools/review12_cut.py p 41b7cf0ad45` and `s a0783a849a0`
reconstruct 15,458 pool and 5,698 Slurm unique numbered bodies from
the committed plans, labels and frozen prices. Not SG2, not E1. S02
ratification `8e6b04b3422` changed only `history.tips` and `screen_sha256`.
P01/02 are not in the preregistered replication. `collect` independently
gears eligibility to schedule, scalar types, wire, F0 cycles, push and
timing boundaries; 674 D28 and 898 D29b on `ae9e5ea847de`. `--final`
rejected a pre-cut request; use only after the two decision records land.

Cross-check `b83fa326b16:notes/claude-steer-12.md:S46` on `collect`'s
D19 rows, 10,000 paired plan-order resamples, NumPy default_rng, median
absolute log error F2+GA3 minus Fp8. Seed 12199 pool n=779: −.052572
[−.061264,−.042780]. Seed 12299 Slurm n=263: −.040387
[−.060585,−.027749]. Zero medians .067246 and .077214 vs F2+GA3
.050371 and .054441. Lower point errors vs zero are not the primary
contrast. No pooling or promotion before the 15:00 publication audit.

## R164 — E1 order matches S45; require complete timing windows

`1d206e18fd3:tools/sweep12p/e1_release.py:freeze,e1_time.py:capture`
set ST five times in fresh processes, lane 0, `-j 4 -i 48 --use_gpu_timer 1`.
`e1_score.py:measure,assess` use ln of the ratio of medians, reject a
tie as agreement and keep bench failures out of the gap. Masked
`pytest -q tools/sweep12p/test_e1.py` passed. At 09:50 PST
`python3 -B tools/review12_e1.py 240` matches 480 arm receipts
`aca787ba8280`, 171 helpers; `window` checked all 15 before/after
pairs for cap, SKU, eight memory and core clocks and ordered brackets.

**Correction before timing.** `e1_score.py:score` globs available
`before-*`; an absent window pair can go unnoticed. Require exact chunk
coverage, matching after files and per-slot timestamps within those
windows (allow the metadata's one-second precision). Pin scorer and
`bench/remote/fe2_run.py` parser too; `freeze.sources` currently covers
execution only. No missing timed window observed or implied.

## R165 — GA2R clock consistency is conditional on the bound P1 quote

`tools/review12_snapshot.sh e08237391fe tools/cover11/cpu.sh python3 -B -m pytest -q -p no:cacheprovider tools/ga2r12`:
43 passed. `tools/ga2r12/pricing.py:abstention,clock_projection` uses
serialized packet hash, incumbent fields, geometry, F0 route, matching
F2 bills and the two Fp8 endpoints, with no fitted coefficient. The
delta check alone would not detect a common rescaling of both Fp8 bills.
Keep independent `model12.pricing:bind,calculate` replay and D27; no
H2 choice or held-out evidence here. R163–165 relayed by scope to
steering, both sweeps and ga2r12.

## R166 — S32 handoff is not permission to forget queued work

`b737ffd1288:notes/codex-sweep12s.md:S32` pushed at 09:50:25 PST.
Private submission ID file mtimes, **not** scheduler start times:
S07 gate 68908490 by 09:04:47.351, S08 and S09 timed 624166 and
624167 by 09:44:20.769 and 09:44:35.003. S07 had crossed 45 minutes
by the handoff. Preserve every registration including S07; only
unclaimed files change owners. No timing inferred from IDs.

`tools/sweep12s/account.py:submissions,reconcile,main` discovers the
two new IDs by glob but requires timed ID files only for S01–06.
Once a task leaves the active queue, a missing local ID could omit it
from both the expected set and accounting query. Explicitly require
624166 and 624167 for final reconciliation, irrespective of outcome.

## R167 — E1 complete untimed witness matches

09:51:05 PST `python3 -B tools/review12_e1.py` on R164's payload:
272 sorted distinct cases, 544 matched arms, 194 helpers, no refusal,
17 ordered metadata pairs. Full audit SHA-256
`f19e585c7fba6920cdbd827fd2672f12d4062e386e4ec861869f750d8d26b33a`.
Require this digest in the release. The witness is untimed and for an
exposed panel; the scale and module limitations in R161 still apply.
R166–167 sent to steering, both sweeps and cov12b.

## R168 — S07 is a transfer, not a second draw

`51c8e877e31:notes/claude-steer-12.md:S47` overrides R166 only for
S07 → P18. `636c5b23592:graph/codex-sweep12s/s07-revocation.json`
records pending at 09:53:08 PST, cancelled 09:53:09, checked 09:53:13,
one accounting row, null start, zero elapsed, no worker marker. This is
the operator's record, not an independent scheduler query. Reconcile
68908490_0 again in final accounting. The remote-tracking push is
**09:53:55**, not 09:53:47 (S48). Rehashed against `cf1ed359e10`:
plan `69ff087cb03f`, jobs `37543cdb3308`, packets `0d0813278e0b`,
kernels `00c72e58d978`. S07 had a gate freeze, not timed prices.
`tools/sweep12s/account.py:submissions` now requires 624166 and 624167.

Keep the reservation for every other draw, including during transfer.
P18 must match all 160 ordered rows and 16 repeats, pass fresh pool
D27, freeze prices and wait D13. Seed 12118. Neither D28b nor D29b
accepts a pool transfer; zero Slurm credit and no new files. Sent to
steering and both sweeps; accepted in S33/S48.

## R169 — E1 failed before any measurement, not 272 wrong signs

`python3 -B tools/review12_e1.py freeze` matches all R167 witnesses,
jobs and flags to `cffb94d4e9c:graph/codex-sweep12p/e1-freeze.json`,
ptq digest `c3f696fbf30f`, origin push 09:51:48 PST. R164 addressed:
`tools/sweep12p/e1_score.py:check_windows` now requires all pairs;
`e1-scorer.sha256` pins both scorer and parser. Independent one-byte
mutations of each, executor, freeze and sample were rejected.
`tools/review12_snapshot.sh cffb94d4e9c` masked ptgate smoke: 47
suites, 1,707 tests passed in 212 s. This did not test the actual CLI.

**Cause.** `f117d96005a:projects/hipblaslt/clients/bench/src/client.cpp:711–713`
declares `--use_gpu_timer` a boolean. `bench/include/program_options.hpp:372–377,483`
sets it without consuming a value, then rejects the standalone `1`.
`cffb94d4e9c:tools/sweep12p/e1_pool.py:61` gated with different iteration
flags and no timer switch. `e1_time.py:capture` used the frozen suffix.
Reported at 40 failures, already enough to preclude 255 agreements.

**Full replay** at 09:56:32 PST (not yet complete at S48):
`python3 -B tools/review12_e1.py failures` rejected the partial 264,
then matched all 272 records `21db05f292a0`, 34 windows and every log.
First dispatch margins +126 s local and +74.930 s pool. Only slot 0 S,
exit 255, `Option 1 is not defined.` every time. No retries. E1 fails
the fixed rule; zero finite pairs, missing gap, no measured agreement
rate. Steering and sweep12p notified. S48 authorizes **separate** E1b
only: bare switch, sample both arms through the interceptor using the
exact timed argv, new seal, same 272 and no reuse of failed outputs.

## R170 — three E offers survive, but the graph's edge list omits E

R157 command with `E@dcdacefea53` instead of `HANDOFF@04ab9f0d7a1`:
`tools/review12_exposure.py:e_supply,audit` checks both ptq seals, B4
rows, kernels and packet hashes, B5a rate pin `f47e1a95e1d5`, excluded
B6 registration and B7 proof. After `06d23a78e095` including S07 once,
all three E nominees plus the digit-b B3 singleton are jointly disjoint
on all five axes and transitive aliases. Four files of supply, no new
coverage. Six `11111` CPU endpoints in `graph/codex-cov12b/supply-{auxiliary_E,fp8_E}.json:selector`
do not replace held-out D/E checks. Both Half S writers interpolate at
216 groups, FNUZ main width 256 vs control 128, all T active counts
capped at 304 (`writer_support`). Recheck transfer, not just signatures.

**Correction sent** to cov12b, steering and sweep12p. In both
`dcdacefea53:graph/edits/codex-cov12b-{auxiliary_E,fp8_E}.json`, `ops`
and `predicted_delta` add the E writer service but `nodes` omits
EPILOGUE and `edges` lists only grid fill. Add `perf:EPILOGUE->TIME`
and its node in a linked addendum or consuming record, not by rewriting
the seals. `counts.files_by_owner` predates the S32 handoff.

## R171 — both remaining Slurm seals and all 28 tasks reconcile

`tools/review12_snapshot.sh 208b7a99147 env PYTHONPATH=tools:tools/demand python3 -BP "$PWD/tools/review12_slurm.py" timed S08 S09`:
jobs 624166/167 on `ae9e5ea847de`, M3000108 750 W, eight bus matches
1002:74a1:00, 51/33 clock samples, D13 margins +677.475/+714.918 s.
Both pushed commitments `34dc7776240` at 09:56:22 PST before 09:57:31
reveal. Raw reconstruction matched label digests `5cdd3256b11a` and
`0f3d7337ad2a`. `python3 -B tools/review12_score.py 208b7a99147 S08 S09`:
P1 minus zero −.41781 [−.60970,−.28033] and −.44444 [−.69358,−.25821].
Gain calls 1/6 and 0/3. Add 202 firsts, no files: 42,729 in 158/859.

Checked `023f3bad561:graph/codex-sweep12s/slurm.json:tasks` against the
23 private ID files (alternate, five two-task inventories, nine gates,
eight timings), alternate result and committed inventory/gate/trace
physical IDs, receipts and exits. 21 complete; six failures all inventory;
S07 alone cancelled, null start and end matching R168 at 09:53:09.
No independent live queue query. Summing `sNN-score.json:all.methods.P1.signs`
gives 17 wins, 99 losses, 13 unresolved in 129 calls, not 17/116.

## R172 — S49 numbers reproduce, decisions remain provisional

`python3 -B tools/review12_cut.py s 208b7a99147` recovers 5,900 bodies,
263 D19, 674 D28, 202 D28b and 1,100 D29b. R163 method on `collect`'s
D28b (seed 12296): S08 −.017719 [−.024618,+.000559], S09 +.003643
[−.019374,+.016305]. Checking `649af3a64ca:notes/claude-steer-12.md:S49`
on S08 then S09 yields −.004826 [−.021183,+.001378]. This does not
establish improvement or absence of an effect. For D29b, 2 resolved
gains in 1,100; Beta(3,1098) .975 quantile .00655232. Bounds resolved
gain incidence in this node's eligible additions, not true gains on all
machines. Recheck both against the 15:00 publication, no pool borrowing.

## R173 — E1b is a distinct prospective protocol

`python3 -B tools/review12_e1.py pilot` matched every reported E1
refusal to R169. `aaa43fca2ac:graph/codex-sweep12p/e1b-freeze.json`
ptq `5a4023d3e994` pushed 09:57:39 PST, after S48. Verified the original
272 ordered witnesses and per-arm flags unchanged, only trailing `1`
removed from the shared argv. Same client, timer, scoring and parser
sources. The new wrapper `tools/sweep12p/e1b_run.sh` stages separately.
Pilot `7432dea8be83` for `cov12-0007461247896c90` records both exact
commands, exits 76 and matching normalized stages. Pilot capture digests
are in the receipts; I did not independently read those two raw traces.
This is not timing or a new held-out draw. R171–173 sent to steering
and both sweeps.

## R174 — P18 timing can stop E1b inside a window despite separate lanes

**Risk reported before timing to steering, sweep12p and ga2r12.** At
`7382707fbd7`, `tools/eval12/pool.py:timed_lanes` assigns P18 lanes
1–5, but `tools/eval12/transfer.sh:56–63` takes a global HOLD for timed
runs before waiting for **all eight** lanes. `tools/sweep12p/e1_time.py:capture`
checks HOLD before each pair on lane 0, while `e1b_run.sh:29–45` expects
the full eight-pair window before fetching. A stop after 1–7 pairs could
strand a partial window. This is not a reported failure. Coordinate H1
and defer P18 timing until E1b finishes or confirm a clean boundary with
no new window starting. Never rerun a captured pair. Blind P18 does not
take this HOLD.

`python3 -B tools/review12_e1.py timed 8` verified window one, prefix
`13dbd701f324`, 80 invocations, no refusals, D13 +127 s local and
+75.232 s pool. Independent client checks include UID/index, dimensions,
leading dimensions, strides, scale modes, timer flag and rate/time units.
Rejected individual UID, index, stride, timer and unit mutations. This
is neither a timed-launch trace nor an interim score.

## R175 — exact D30 replacement preserves the joint exclusion digest

R170 command with `P18@7382707fbd7` between B6 and E. In
`tools/review12_exposure.py:transfer,audit`, remove just the contribution
of S07 to the five-axis closure **after** verifying the later independent
draws against it. This reproduces P18 history `982d93fe9db5`. Replacing
the revoked cohort by the ordered 160 X3f cases restores `06d23a78e095`
exactly. All 16 repeats, build metadata, per-case jobs, packet stream
and kernels are unchanged. `graph/codex-sweep12p/p18-jobs.json` differs
from S07 only by `plan_sha256`. Reversing either list fails. Seed 12118.

**Correction sent.** `7382707fbd7:tools/sweep12p/register.py:check` exempts
the D30 transfer from the 0–7 partition correctly, but still emits that
generic `path_bytes` description. State the exact exception in the D18
receipt. Recheck the live gate, new freeze and both clocks; no timing
or coverage credit based on this registration.

## R176 — B8a resolves R170 without changing prices

`tools/review12_snapshot.sh ee8d54c2f6f env PYTHONPATH=tools:tools/demand bash -ec 'orchestration/bin/ptq check-frozen graph/edits/codex-cov12b-e-link.json; python3 -B -m cov12b.aux_link; python3 -B -m pytest -q tools/cov12b/test_release.py'`
reproduces `5861bf261739`, four tests pass. `tools/cov12b/aux_link.py:addendum`
binds both parents, their common price, the service hash and three offer
IDs to the missing EPILOGUE node and performance edge. Consume the union,
not a second charge. R175 still leaves all four offers disjoint, **not**
timed. R175–176 relayed to both sweeps, steering and cov12b.

## R177 — P18 live gate and new pool prices reproduce

`tools/review12_snapshot.sh 7fe0e763343 tools/cover11/cpu.sh python3 -B -m eval12.pool audit P18 ~/pt-data/codex-sweep12p/p18-blind3`
reproduced `6584305bd00a`. Registration `7382707fbd7`, 11 batches
on lanes 1–5, 160 pairs × two arms × four checks, no timed slots.
Eight distinct bus witnesses `1002:74a9:00`. The owner reports two
aborted pre-dispatch attempts in the gate commit. I saw staging and
clock files, not remote exit evidence for those attempts.

At `a9e098b9de9` (push 10:05:43 PST), masked snapshot `ptq check-frozen
graph/codex-sweep12p/p18-release.json`, `tools/cover11/cpu.sh python3
-B -m eval12.release P18` and likewise `eval12.forecast` reproduce
`2773d1e43214` and `14fe40c5d08e`. Independent `python3 -B
tools/review12_release.py a9e098b9de9 P18` matches endpoint arithmetic.
P1 = F2+GA3 throughout; 5 P1 and 9 F0 gain calls. No D19 or fabric
arms. Require both clocks ≥10:06:43 before timing. No new firsts yet.

Sent to steering and pool. At 10:07:39 PST E1b had only eight locally
synced records. `tools/sweep12p/e1_time.py:capture` also stops between
pairs after 184 s even **without** HOLD. Preserve any partial window
without retries. Neither the cause nor the remote count follows from
the local copy.

# Phase 13 independent review · December 18, 2026

## R178–181 — C verifier and delivery boundary

**DO NOT MERGE** `840ef24a3a0` (pre-listing fix) or `0a4fdf62d49`
(details below). Reviewed against `3e131180a8a:polymorphic-tensile/phase13/CONTRACT.md`.
Paths below relative to `projects/hipblaslt/utilities/optgraph`. No
library edits yet. All 28 masked CPU tests passed at the latter candidate.

- **R178, reproduced.** `overlay.py:84,122` and `__main__.py:247` count
  fixture wins toward verified success. `run --edits A --scores B --dry-run
  --json` on the two-row BBS case below exited 0 with three mock rows in
  `emitted`. `cache_bytes` does block mock CSV. Keep previews separate from
  verification, including persisted reports. Dry-run success is not evidence.
- **R179, reproduced.** `tests/test_bench.py:bench_case` with
  `compute_input_type_a=999,aux_type=42` passes `overlay.py:19` and gives
  identical `bench.py:21` argv. `bench.py:99` accepts the synthetic T listing
  with the solution name replaced by WRONG despite passing the expected name
  alongside a matching first kernel and UID. `BenchVerifier.verify` uses
  the manifest UID without checking the planner UID. Bind every key field
  to the call, and distinguish YAML-local slots from installed indices.
- **R180, by inspection.** `contracts.py:66` checks only the ID format and
  uniqueness. `__main__.py:179` reconstructs ranking from the same report;
  `overlay.py:checked_win` compares argv which do not include names. Changing
  a valid kernel name under the old ID can relabel a persisted win. Rehash
  canonical edits, bind source and loaded identities, test mutation at emit.
- **R181, by inspection.** `bench.py:run_pair` saves after subprocess return;
  `checkpoint.py:28` resumes at sample count. Death after launch but before
  save permits a repeat. Write pending first; refuse unknown completion.
  Bind executable and run manifest, not just the reconstructed commands.

**Positive control, not a rescore.** `parse_timing` accepted 1,840/1,840
archived slots with `ba0e25cf448:graph/codex-sweep12p/e1b-freeze.json`
row flags, timing suffix and ordered witness symbol hashes, passing the
observed UID to isolate formatting. This neither independently checks UID
nor changes the frozen E1b refusal verdict. No logs copied into Git.

## R182 — A planner and proxy

`59203d8bd36` **DO NOT MERGE** (duplicate labels), `18e8191bfcb` **MERGE
OK WITH FOLLOW-UPS** (wider equivalence tests), `77ff5041a0b` **MERGE OK**.
Under `projects/hipblaslt/tensilelite/tensilelite`, `SolutionStructs/Solution.py:1182`
adds a class, not a conditional on normal state access. `OptGraph/enumerate.py:_inspect`
and `enumerate_edits` use slot, not repeated label; `OptGraph/tests/test_enumerate.py`
covers that failure. `OptGraph/tracking.py:Trace.write` clears pending reads
at each write: computing two outputs from one local read can miss the second
edge. As documented, this is observed access, not proof of causality or code
identity. Do not substitute by signature. 18 masked tests passed on latest.

## R183–184 — B backend and adapter

`403ca8b6678` and `65d9fcf787b` **DO NOT MERGE** alone (pathological
geometry before `03e20fb8396`, duplicate-label ambiguity before `8608a3ec478`).
`8608a3ec478` **MERGE OK WITH FOLLOW-UPS**. `shared/origami/CMakeLists.txt:12`
defaults both options off. Release with CLI and tests on: 259/259 masked
CTests passed. Relative to `shared/origami/edit_delta`:

- **R183, reproduced.** `bindings.cpp:make_config`, `edit_delta.cpp:validate`
  bound but don't reconcile wave counts. Set `MathClocksUnrolledLoop=0` in
  `../tests/fixtures/edit_delta.yaml`, replace `MIWaveGroup` by `[1,1]` alone
  and rehash logic. 256 threads / wave64 = 4, not one. Both fixture edits
  score `ok` on both backends. Wave32 on gfx942 also passed. Check target,
  thread divisibility and consistent geometry; zeros for DepthU, MT0, threads
  or both wave-group axes already returned unsupported.
- **R184, by inspection.** `score.py.in:main,scores` accepts duplicate JSON
  keys by last value and skips source validation for an empty edits array.
  Reject ambiguous documents instead of silently scoring the last field.

**Cross-track smoke, not an integration merge.** Extracted the three latest
candidates above with `git archive`. For the archive only, supplied the
root and pinned SHA for A's `git rev-parse --show-toplevel HEAD` query in
`OptGraph/enumerate.py:_source`. Real `gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml`:
two rows, four legal edits (GSU 2→1, WGM 8→1, GSU 1→2, WGM 8→1).
`origami-score` accepted all four; predicted latency changes in order:
stock estimation all zero, simulation +68.63%, +9.98%, +26.94%, +10.85%.
No measured delta or selection. Scope and whitespace checks clean; no
confidential identifiers noticed in candidate additions. R178–184 relayed
to steering and affected tracks. No changes to their code.

## R185–186 — D36 interruption rule and CPU positive controls

**R185, clarify before timing.** `fb2037ee115:notes/claude-steer-12.md:S58`
inherits “no retries” but also restarts interrupted pairs from the first
invocation. `0a4fdf62d49:projects/hipblaslt/utilities/optgraph/bench.py:run_pair`
instead resumes a partial sample vector. Freeze one policy, not three.
Prefer HOLD at boundaries, no replay and unknown outcomes as refusals.
Bind lanes, binary and loaded-library hashes, verifier commit, UID, stages,
labels and all commands before release. `ba0e25cf448:tools/sweep12p/e1_score.py:22–26,104–113`
uses strict sign of log median ratio, not the verifier noise decision;
zero/refusal disagrees, 255/272 passes. This exposed balanced roster cannot
establish new held-out accuracy or an overlay performance win.

**R186, measured parser coverage only.** Masked `python3 -B
tools/review13_e1c.py 0a4fdf62d49` strengthens R178–181: input payload
hash matches `ba0e25cf448:graph/codex-sweep12p/e1b-freeze.json`; reconstructed
argv agree on all 272 S/T pairs. All 1,840 existing logs match capture
hashes and parse with the independent payload UID and ordered symbol
digests. No sign rescore or timing. R185–186 sent to steering and C.

## R187–189 — revised A and B; native C guard probe

- **R187 A `c0443443c4b` MERGE OK.** 20/20 masked tests. Under
  `projects/hipblaslt/tensilelite/tensilelite/OptGraph`, `enumerate.py:_candidates`
  now uses `InternalArgsSupport.FromOriginalState`. Prefer this to R182:
  `tests/test_enumerate.py:test_packed_wgm_is_not_a_scalar_override` checks
  that either the support flag or a packed order suppresses scalar WGM.
- **R188 B `cb4209010c7` MERGE OK.** 259/259 masked Release CTests.
  `shared/origami/edit_delta/{bindings.cpp:make_config,edit_delta.cpp:validate}`
  check whole waves, hardware minimum and wave-group product including LSU.
  `score.py.in:unique_keys,scores` rejects duplicate JSON keys and checks
  source even for an empty list. These close R183–184.
- **R189 C `15d4126c9cf` interim, not submitted for merge.** 29 masked
  Python tests and native store test with Python CSV passed. Additional
  masked probe using `projects/hipblaslt/utilities/optgraph/tests/overlay_test.cpp:testStore`
  helpers: `readRow(replaceCell(csv,"gsu","13"),true)` retains the proof
  for 1; `ValidatedOverlay{problem(),parsed,16}.forLaunch(problem(),17,
  "original",true,false,16)` returns 13. Replacing only git SHA, SKU, cap
  or `us` also admits the edit. Under `projects/hipblaslt/library/src/amd_detail/rocblaslt/src`,
  `TuningCacheStore.cpp:TuningOverlay::valid,ValidatedOverlay::forLaunch`
  validate format and applicability, not consistency with the proof. This
  is a stale-record hazard even for trusted files. Bind delivered fields
  to a checksum or verified sidecar; authentication is a separate issue.
  No claim about actual dispatch. All three findings relayed.

## R190 — first merged tip `c63dcede76c` MERGE OK

Verified no differences in the merged TensileLite tree from `c0443443c4b`
through `196779262b8` and none in Origami from `cb4209010c7` through
`b5e4d832612`. The final contract-only commit changes neither. Masked
archive runs: A 20/20 after including the additional Equality fixtures
for auto GSU and duplicate labels, B fresh Release 259/259. Two processes
with hash seeds 11 and 91 on R182's BBS file give identical planner and
scorer bytes (`bd2bb3175f63`, `ae94bad706b6`). Same archive provenance
method as R182. No C package exists on this tip; separately, adding C's
`15d4126c9cf` tests to A's pytest run gave 49/49. Not M3. Relayed to all
three tracks and steering. `5772f60757a:notes/claude-steer-12.md:S59`
resolves R185: interrupted rows refuse, only unstarted rows resume.

## R191–192 — C `ac44e07b7aa` MERGE OK WITH FOLLOW-UPS

**Interim verifier and reader only.** R189 remains open before apply.
Under `projects/hipblaslt/utilities/optgraph`, `__main__.py:verify,execute`
separate previews, `bench.py:check_case,check_key,parse_timing` check the
loaded identity and key, `overlay.py:context_digest,proof_digest,checked_win`
bind replay to inputs and `checkpoint.py:checkpoint` refuses an in-flight
slot. These close R178–181. 48 masked tests and native handoff passed.
`tools/review13_e1c.py ac44e07b7aa` passed all 272 argv pairs and 1,840
archived slots. Two independent mock runs on R190 inputs agree: exit 0,
three previews, zero verification and emitted rows. S59 still needs an
outer pending-row journal and boundary HOLD; no freeze verdict yet.

**R192, by inspection.** `contracts.py:validate_scores` checks finite
values but not endpoint consistency or coverage. With supplied scores,
base 10, edit 11 and predicted −10% passes despite predicting the wrong
direction; a missing edit silently disappears from verification eligibility
in `ranking.py:rank`. Require one result per requested edit and backend,
including explicit unsupported results, and check the delta. Relayed to C
and steering.

## R193 — B `7848f6d366c` MERGE OK against `85552ad114e`

`shared/origami/edit_delta/bindings.cpp:dtype` mixed operand order agrees
with `projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Problem.py:419–441`.
`shared/origami/edit_delta/score.py.in:incumbent` admits a missing stored
kernel name only with a matching stored UID, solution name, source, exact
ordinal, slot, starting value and shape. This identifies a descriptor for
scoring, not the loaded kernel. No default path changes. Masked Release
259/259 passed; R190 BBS scores byte-identical. Relayed to B and steering.

## R194–196 — integrated dry runs and next A candidate

**R194** `2ba624f2c61` → `995aaa9f764` and **R196** `96257de5bfb` →
`c5ebfcae325`: **MERGE OK WITH FOLLOW-UPS** for the interim verifier and
reader. R189 before apply, R192 on supplied scores. Each archived tip
passed A+C pytest together (68/68), B Release CTest (259/259) and the
native `utilities/optgraph/tests/overlay_test.cpp:testCliRow` Python CSV
handoff. `85552ad114e:polymorphic-tensile/phase13/CONTRACT.md:Ownership`
permits a private per-instance field, not public ABI or global state.

**Early M3 reproduction.** In each merged archive, using R182 archive
provenance, ran `python3 -m optgraph run --logic <R182 BBS YAML> --scorer
<build>/origami-score --dry-run --json` twice in masked processes with
hash seeds 13 and 37. `cmp` equal within each tip; SHA-256, respectively:

- `e9ff316339a5901a5813a097777a1644158a34c1305f64f1df61cad92cd2929e`
- `a65ed3fd5a609333e5f724cf14b2e2288eec738c5bea7c5a359a1233a27efda6`

Both exit 0, four candidates, three previews, no verified or emitted rows.
The source SHA changes across tips. Recheck the final tip. Relayed to all.

**R195** A `54f11f019e3` **MERGE OK**, 27 masked tests. Under
`projects/hipblaslt/tensilelite/tensilelite/OptGraph`, `logic.py:load_logic`
rejects boolean indices before Python can treat True as slot 1, and
`enumerate.py:enumerate_edits` retains zero extents as unresolved without
passing them to C. Relayed to A and steering.

## R197 — independent raw parser can credit a refused row

**Reproduced before freeze** at `ed625af9621:tools/steer12/e1c_score.py:parse_slot,main`.
Ten synthetic row-0 logs, S `[0]:us` then `10`, T `[0]:us,splitK` then
`12,1`, both followed by `--Solution index: 2219`, `--Solution UID: 0uWrong`
and `ERROR`, give 1 complete, 1 agreement and 271 unrun. No kernel, no
exit receipt and an explicit error. Ten files can also survive a crash
before row commitment. The raw parser must not override Track C refusal:
require a completed successful receipt, UID, ordered stages, argv, exits
and slot hashes. Sanitize exception text before publishing: OSError can
carry local paths. Sent to steering and C. No E1b signs computed.

## R198–199 — C `17f22d1fbea` MERGE OK WITH FOLLOW-UPS

**Verifier candidate, not release authorization.** 54 masked tests. With
`sessions/codex-p13-cli/e1c.py:build,commands` on `ba0e25cf448` freeze
and sample, reproduced roster `276498d210e4` and 2,720-command dry-run
`183ad5600a02`. `tools/review13_e1c.py 17f22d1fbea` passed all 272 pairs
and 1,840 historical slots. `record_row` saves pending before first call,
refuses interrupted rows; `run_lane` partitions by index modulo 8. The
`projects/hipblaslt/utilities/optgraph/contracts.py:validate_scores` fix
closes R192 for active backends. Two merge bases (`85552ad114e`,
`ac44e07b7aa`); preserve the newer B implementation on integration.

**R199.** `projects/hipblaslt/utilities/optgraph/bench.py:run_pair` uses
stdout in memory. Its saved samples and attempt counts are not raw logs.
R197's scorer cannot independently parse those records as-is. Freeze a
receipt-based scorer with explicit limitations or add log capture and
rehash the verifier before timing. Relayed to C and steering.

## R200–205 — independent checks requested at 11:51 and 11:52

**Measured CPU outputs, `c5ebfcae325`.** Two passes over the 72 shipped
gfx942 Equality YAMLs with `tensilelite.OptGraph.enumerate_edits`, one
feeding each plan to `origami-score`, one joining per-file groups to the
source solutions. No GPU work. Paths below use O = `shared/origami`,
T = `projects/hipblaslt/tensilelite/tensilelite`, C = `projects/hipblaslt/utilities/optgraph`.

- **R200 B-1 confirmed.** All 2,769 GSU and 2,886 WGM stock `ok` deltas
  are zero. Unsupported: 647 and 2,409 respectively. `O/src/origami/gemm.cpp:392,606,681`
  derives mapping and grid rather than honoring the overrides on gfx942;
  simulation gets them at `:3573,3591`. `C/ranking.py:rank` prefers stock
  `ok`, masking responsive values. This is a projection, not parity evidence.
- **R201 B-3 qualified.** `O/edit_delta/bindings.cpp:score_edit` changes only
  the knob; no `derived_changes` replay. But **all 3,416** real GSU rows
  here changed only `WorkspaceCheck`. No observed `_GlobalAccumulation`
  transition. `T/SolutionStructs/Solution.py:3091–3122` leaves AtomicDest
  without staging; a null buffer does not itself authorize forcing GA2.
  Guard unsupported closures; the hypothetical numerical contrast is not
  verified as a real incumbent error.
- **R202 B-4 confirmed.** `O/edit_delta/score.py.in:scores` emits only
  schema, backends and scores. No source or scorer build binding in the
  standalone result. Add deterministic provenance.
- **R203 A-1 confirmed.** All 135 multi-member active groups span distinct
  stored solution names. 94 span stored kernel names, 91 MIWaveTile, 30
  MacroTile0, 64 MacroTile1. In `aquavanjaram_Cijk_Ailk_Bjlk_S_MX_B_UserArgs.yaml`,
  UIDs `0uR2vpf1G00T` and `0uR2vpf1cqXB` share the signature but have
  `[8,4]`/128 versus `[4,4]`/64 for MIWaveTile/MacroTile0.
  `T/OptGraph/oracle.py:_signature` filters reads by registered keys.
  `C/contracts.py:validate_edits` and `C/__main__.py:execute,load_report`
  validate and carry groups; `C/ranking.py:rank` does not consume them.
- **R204 A-2 confirmed.** On BBS, supplying an optional file hash input
  only at slot 0 changes both IDs for that slot. `T/OptGraph/enumerate.py:enumerate_edits`
  hashes the whole row. Separate logical identity from the full proof binding.
- **R205 A-4 confirmed.** Outside Git without the R182 metadata shim,
  `python3 -m tensilelite.OptGraph` exited 1 with uncaught CalledProcessError.
  `T/OptGraph/enumerate.py:_source` records HEAD without dirtiness.

Relayed to steering and affected tracks. Recheck fixes on new candidates.

## R206 — C `d85a55db90d` MERGE OK

49 masked product tests and native CSV handoff passed. Under
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src`,
`TuningCacheStore.cpp:overlayChecksum,parseOverlay,loadTuningRows` bind
the delivered cells and reject build mismatch. Closes R189 for accidental
corruption, not authentication. No dispatch verdict. Sent to C and steering.

## R207 — B `97627207f3e` MERGE OK

`shared/origami/edit_delta/edit_delta.cpp:analytical_limit` now abstains
for explicit GSU changes and non-CDNA5 WGM. 260 masked tests passed. R190
BBS gives four stock unsupported results with null estimates; the four
simulation deltas remain identical. C `d85a55db90d` takes all four responsive
estimates, three previews. Closes R200, not R201–202 or accuracy validation.
Sent to steering, B and C.

## R208–213 — C `751c1609b07` DO NOT MERGE or freeze

**ACK 11:55.** Under `projects/hipblaslt/utilities/optgraph` except as
noted. 55 masked tests and R186 preflight pass. `bench.py:capture_slot`
and `sessions/codex-p13-cli/e1c.py:check_logs` address R199; still need
the frozen independent scorer.

- **R208 C-S3 blocker, reproduced.** Remove ` (Custom tuning: GSU: 1)`
  from T in `tests/test_bench.py:printed` with the correct splitK column.
  `bench.py:solution_identity,parse_timing` returns 9.0. Require the
  matching custom annotation, not just an echoed flag.
- **R209 C-S7/S1 qualified.** The fixed runner's `e1c.py:environment`
  sets OMP=1 and library paths as in `ba0e25cf448:tools/sweep12p/e1_pool.py:environment`
  and rejects preload/audit. `preflight` compares SKU, cap and PCI; `run_lane`
  does not pass slot HOLD, `record_row` checks before launch. Generic
  `BenchVerifier` alone does not provide these protections. Live preflight
  still required.
- **R210 C-B1** `ranking.py:rank` returns an empty queue for an otherwise
  eligible removal without an OK score. Keep structural priority separate
  from prediction availability; do not silently price unsupported as zero.
- **R211 C-S2 qualified.** `verify.py:measure` marks a 0.5% gain at 1%
  floor unresolved in a synthetic five-pair check. There is a fixed gate,
  not a sample-dependent one. E1c strictly uses the sign, not this decision.
- **R212 C-S6** `overlay.py:overlay_rows` creates `served` per report.
  Two lanes winning different edits for the same key can each emit one.
  Resolve duplicates globally before deployment.
- **R213 C-B2 reproduced.** With the archive metadata query supplied,
  `plan --logic projects/hipblaslt/tensilelite/README.md --json` and the
  same with `tensilelite/__init__.py` exit 255 with zero stdout bytes.
  `__main__.py:plan_edits,main` do not map the loader's SystemExit to 2.

All sent to C and steering. No measurements or freeze clearance.

## R214 — next three integration merges

Product trees match the reviewed candidates in R195, R206 and R207
respectively. Each merge passed the native CSV handoff and two fresh
R194 CLI processes (4 candidates, 3 previews, 0 verified or emitted).
Masked A+C product pytest and B Release CTest, with report SHA prefixes:

| Track tip | Verdict | Merge | pytest | CTest | CLI |
| --- | --- | --- | ---: | ---: | --- |
| A `2b48acd7ec2` | MERGE OK | `75572fff774` | 75 | 259 | `effbcaf6e8e9` |
| C `43c5f77c6ea` | MERGE OK WITH FOLLOW-UPS | `0d0287f022a` | 76 | 259 | `77ca4f91a7f3` |
| B `e4c01872005` | MERGE OK | `aab523ef8db` | 76 | 260 | `3da5f649ab70` |

No regression. C was an interim reader and verifier, not the new E1c
freeze. Relayed to all tracks and steering.

## R215–216 — amended verifier and guarded simulator

**R215 C `a205a691ac7` MERGE OK WITH FOLLOW-UPS.** R208 closed in
`projects/hipblaslt/utilities/optgraph/bench.py:solution_identity`. Marker
presence and suffix must match the arguments. `sessions/codex-p13-cli/e1c.py:environment,launch_environment`
allowlist settings and record portable loader roots. 61 masked tests,
272 command pairs and 1,840 archive parses passed. Rebuilt roster
`fe5e70356a0ddb2265400043fe3a2db4bc9d19614df1e2d3f26b158a2999444e`;
all 2,720 argv bytes match R198. Suitable for preregistration, not timing
authorization. Need live preflight and independent scorer audit. R211–212
are product follow-ups.

**R216 B `6cd15ff6f78` MERGE OK WITH FOLLOW-UPS.** 261 masked CTests.
`shared/origami/edit_delta/score.py.in:check_derived_changes` guards the
closure; `edit_delta.cpp:simulation,validate` refuse split reductions other
than GA2/GA3 and grid PartialsBuffer. `bindings.cpp:score_edit` labels
occupancy fallback. Closes R201 conservatively. R202 provenance remains.
Both verdicts sent to steering and affected tracks.

## R217 — C `06b47244107` and B `81fe074dc1c` MERGE OK WITH FOLLOW-UPS

Product trees unchanged from R215 and R216 respectively. Tested both
merges separately, using the masked R194 procedure. `38fa314e193`: 81
pytest, 260 CTest, native CSV and paired CLI `b699e415d319`. `53a877e6959`:
81 pytest, 261 CTest, native CSV and paired CLI `9f7375369485`. Both
byte-identical within tip, no emission. `tools/review13_receipts.py:parse`
passed all 1,840 E1b historical slots with independent UID, stage and
annotation checks. This is a parser test only. The script's `replay`
requires the still-future E1c records; no retrospective scoring. Sent to all.

## R218–219 — signature collision and scorer provenance fixes

**R218 A `6d573c3dcfd` MERGE OK.** 36 masked tests. R203's independent
72-file run now finds just **two** multi-member groups; neither mixes
stored kernel or solution names, MIWaveTile, MacroTile0/1 or DepthU.
`projects/hipblaslt/tensilelite/tensilelite/OptGraph/oracle.py:_signature`
adds compile key, required parameters, observed geometry and stored kernel
name. Closes the observed collisions, not proof of binary equivalence.

**R219 B `4440d551631` MERGE OK.** 261 masked Release tests. On the BBS
input, `shared/origami/edit_delta/score.py.in:scores` now supplies the exact
input digest (matched independently), hardware, logic and source hashes,
planner SHA and requested backends. Closes R202 for the standalone adapter.
Check preservation and validation at C's report boundary. Relayed both
verdicts to steering and affected tracks.

## R220–221 — provenance failures and global lane delivery

**R220 A `48535b15f1e` MERGE OK.** 44 masked tests. The initial snapshot
omitted the updated `SolutionStructs/Solution.py` and the metadata shim
overrode the outside-Git negative. Re-extracted that file, supplied clean
status for archived files and delegated explicit GIT_DIR to real Git.
Under `projects/hipblaslt/tensilelite/tensilelite/OptGraph`,
`enumerate.py:_source` records dirty state and raises an input error if
metadata is unavailable; `tests/test_oracle.py` covers unpickling and
discarding obsolete depth retries. Closes R205. R204 still needs coordination.

**R221 C `5df662a8265` MERGE OK.** 59 masked product tests and native CSV
handoff passed. Under `projects/hipblaslt/utilities/optgraph`, `verify.py:measure`
checks the fixed floor and measured scatter for product decisions.
`overlay.py:verified_wins,overlay_rows` recheck per-lane evidence before
global ranked deduplication and `__main__.py:execute` restricts delivery
to complete sets. Closes R211–212 for a single run. E1c stays pinned
separately at `a205a691ac7`. Both verdicts relayed to steering and owners.

## R222 — A `e9f0d7c6602` MERGE OK WITH FOLLOW-UPS

46 masked tests. `projects/hipblaslt/tensilelite/tensilelite/OptGraph/enumerate.py:_logical_id`
hashes the logic digest, exact ordinal, solution slot, parameter and both
values. Explicit `logic-row-v1` only; no marker preserves whole-row hashing.
R204 is not closed end to end until B and C support the marker, reject
unknown schemes and still bind the full evidence for replay. Do not enable
it by default in isolation. Sent to all three tracks and steering.

## R223–225 — D37 preregistration and product parser

**R223 GATE OK, E1c only.** ACK 12:15:56. Reviewed steering `56fa9f74a38`
`graph/claude-steer-12/e1c-freeze.json`, `tools/steer12/e1c_{score,fixture}.py`
and `e1c_lane.sh` with `c85fb56c39e` preflight and metadata. All file hashes
match, as do the R215 verifier `a205a691ac7`, roster `fe5e70356a0d`,
2,720 argv `183ad5600a02`, preflight `45dd0e50317a`, metadata `45b16dcf5b68`,
all eight device records, library manifest, three binaries and required images.
Recomputed each edit ID, lane and command from `ba0e25cf448` E1b freeze
and checked all 272 UIDs. `e1c_score.py:expected_rows,check_row,main`
require terminal acceptance, receipt, logs, identity and per-slot agreement.
136 labels per sign, none zero. Strict sign of log median ratio; ties,
refusals and missing rows disagree. Pass at 255/272. No retry. Masked
fixture rerun with the archived verifier and private output: 184 parsed,
88 unrun, 20/20 controls refused as expected; forged times 182 agreements,
one tie and one flip. No sign computed on real timings here. Tests only
bench-path reproduction on exposed inputs, not generalization or delivery.

**R224 S62 qualification.** `e1c.py:linked,inventory` pins 21 loader
mappings now. Only two of those digests occur in `ba0e25cf448` across
`graph/codex-sweep12p/e1*.json`. No basis there for asserting all 21
were identical then. This does not contradict the three binary matches.

**R225 C product follow-up.** Mutated `000-0-S` one field at a time:
`lda`, `stride_c`, `bias_vector`, `scaleA`, `swizzle_b`. Each still returned
64.1994 in `projects/hipblaslt/utilities/optgraph/bench.py:parse_timing`
at R215, with UID and stage checks enabled. Steering's `e1c_score.py:parse_log`
also omits these columns. All 1,840 archived slots actually match dense
leading dimensions and strides, bias, aux type, scales and swizzles.
Validate the reported bench layout (batch-one strides are dense, not the
cache sentinel), separately from the frozen score. Sent R223–225 to C
and steering before launch.

## R226 — integrated A, B and C replays

**MERGE OK WITH FOLLOW-UPS.** Product paths unchanged from R222, R219,
R221 respectively. R194 masked procedure at each merge: 261/261 Release
CTests, native CSV guard and byte-identical real BBS dry runs per tip,
4 candidates, 3 previews, no verification or emission. No regression.

| Candidate | Merge | pytest passed | Report SHA-256 prefix |
|---|---|---:|---|
| A `9f5a0c346e7` | `b5a4f26afea` | 100 | `168fb8bec436` |
| B `fc5450de7f2` | `c04ca4fdfa1` | 100 | `c0805f06e8f3` |
| C `9fc7d8c6c69` | `36927223176` | 105 | `2cbaf90f31e9` |

Relayed to all. R204 remains open across readers; no default ID switch yet.

## R227–231 — coordinated readers, guarded launch and echoed inputs

**R227 B `21701486f69` MERGE OK.** 261 masked Release CTests.
`shared/origami/edit_delta/score.py.in:edit_digest,scores` allow legacy
and explicit `logic-row-v1`, reject an unknown marker (exit 2). Real BBS
plans produced eight score rows in either mode. Changing the first code
object digest preserved logical ID `27a7ad49a04b` but changed the full
request SHA-256 from `088104ad64a0` to `0bd2176f4285`; both matched the
independently hashed stdin. This is not approval to reuse scores by ID.

**R228 C `8a105bc0594` MERGE OK WITH FOLLOW-UPS.** Masked 59 pytest,
native CSV and guard tests, and compilation of all three consumer objects
using `projects/hipblaslt/utilities/optgraph/README.md` CPU targets. Under
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src`, the heuristic in
`rocblaslt_auxiliary.cpp:3908,4040` clears and conditionally sets approval.
`tensile_host.cpp:setGemmTuningOverlay,makeArgument` probe a private copy,
recheck UID, kernel, key, workspace and scalar profile, and defer to explicit
tuning. `TuningCacheStore.cpp:ValidatedOverlay::forLaunch` rejects a missing
algo UID. No change of default selection found. Not literally zero overhead:
the approved instance field, reset and branch remain. Device matching beyond
the key is an operator responsibility (`utilities/optgraph/README.md` under
hipBLASLt). Object compilation and guard tests are not executed launch proof.

**R229 C `1bd15bf702e` MERGE OK WITH FOLLOW-UPS.** Masked 61 tests and
three `real_logic.py` cases. Combined archived A `9f5a0c346e7`, B R227, C
R229: `--edit-id-scheme logic-row-v1` twice on real BBS gave identical
`5b7ba97a9d8d`, three previews, zero emitted. Under
`projects/hipblaslt/utilities/optgraph`, `__main__.py:load_report` replayed
the original; `contracts.py:validate_score_context` rejected new plan
bytes with the same logical ID and stale scores. R225 remained open here.

**R230 B `be1bb88d8b0` MERGE OK.** Same B tree as R227; integrated
`179f135b003`: masked 105 pytest, 261 CTests, native CSV and paired real
BBS CLI `072b35e974d6`. No regression.

**R231 C `a96e86b621d` MERGE OK.** `projects/hipblaslt/utilities/optgraph/bench.py:dense_layout,parse_timing`
now rejects all five R225 mutations. Masked 80 pytest plus three real-logic
tests; `tools/review13_e1c.py:preflight` matched all 272 command pairs and
1,840 archived slots. Product fix only, **not** the D37 verifier. R227–231
relayed to steering and owners.

ACK 12:18:39: no pool activity or access to steering's run directory.
`tools/review13_receipts.py:replay,parse` now independently checks D37 input
pins, invocation binding, environment, reported dense layout and rate. On
the R223 private fixture `--parse-only` accepted 184, 88 absent; it rejected
all five layout mutations and an invalid checkpoint binding even when the
outer receipt hash was recomputed. Additional audit checks do not change
the frozen score; report discrepancies separately.

## R232 — C `6b9a3a1a130` MERGE OK WITH FOLLOW-UPS

No product change since R229. Merged `faac5aef2ff` passed 107 masked
pytest, 261 CTests and native CSV. Real BBS CLI with two fresh processes
per mode: byte-identical within legacy (`15476737e4d7`) and explicit
`logic-row-v1` (`5712f18b2b2b`). Both R204 readers integrated. A default
switch needs its own review. R231 remains separate from this merge.
Sent to all.

## R233 — C `c3cec637697` MERGE OK

Under `projects/hipblaslt/utilities/optgraph`, `checkpoint.py:save_checkpoint,checkpoint`
checksum the saved samples and slot state, including terminal interruption
updates. Old unsigned product receipts now refuse resume. Masked 81 pytest
including `tests/test_bench.py:test_damaged_samples_cannot_turn_a_loss_into_a_win`
(changed times refused without relaunch) plus 4 `tests/real_logic.py` cases:
saved mock report replay and independent dry runs in both ID modes, no
delivery. This is corruption detection, not authentication. D37 remains
on its own frozen verifier and receipt format. Sent to steering and C.

## R234 — A `3787888eb58` MERGE OK

Closes R204/A-2 after R232. Under `projects/hipblaslt/tensilelite/tensilelite`,
`OptGraph/enumerate.py:enumerate_edits` defaults to `logic-row-v1`; explicit
`None` keeps the legacy unmarked whole-row digest. `_names` prepares a
private kernel copy before falling back to a generated symbol, matching
`SolutionLibrary.py:MasterSolutionLibrary.applyNaming`. The GridBased
regression in `OptGraph/tests/test_enumerate.py:test_missing_kernel_symbol_uses_library_naming`
checks the symbol and absence of incumbent mutation. My initial extraction
lacked that YAML; after restoring it from the candidate, 109 masked tests
and 3 `utilities/optgraph/tests/real_logic.py` cases passed. BBS CLI dry runs
with default IDs and seeds 13/37 matched byte for byte (`558f436f88c6`,
exit 0, no verification or emission). Relayed to steering and A.

## R235–236 — independent D37 replay and S63 correction

**R235 PASS, 265/272 at the frozen 255 threshold.** After S63 publication
(`f449f43dc71`), CPU only, read-only. `tools/review13_receipts.py:replay,parse,score`
now takes the pinned E1b freeze and E1 sample directly from `ba0e25cf448`,
checks the raw input hashes from `56fa9f74a38:polymorphic-tensile/graph/claude-steer-12/e1c-freeze.json`
and compares per-row results and summary, not just the pass bit. Command:
`python3 -B polymorphic-tensile/tools/review13_receipts.py BENCH PREFLIGHT RUN --compare RESULT`,
where BENCH is the R223 roster, PREFLIGHT the pinned preflight, RUN the
private E1c run directory, and RESULT the published `graph/claude-steer-12/e1c-result.json`.
Synthetic controls exercised 254 vs 255, ties, unrun, opposite signs and
changed row/summary fields. No imports from the verifier or frozen scorer.

- Independently rebuilt the SHA-256 of compact sorted `evidence.per_row`:
  `b0d80184f5d91f6426bf6b953cb2a3e0ae0dde0d6fa4976fcbbbd3ea641b5836`.
  All 272 journals, 272 receipts and 2,720 raw listings matched. Launch/after
  metadata digests `49c08d238e2b` and `6ddcd55619b3` matched `meta`.
- All published log ratios and signs matched. No ties or refusals. Gains
  130/136, losses 135/136; remove2 185/188, remove3 69/70, add2 6/6,
  add3 5/8. Median absolute log gap 0.0119026366. Separately, **R225**:
  all 2,720 logs passed the independent dense layout/epilogue checks and
  later `c3cec637697:projects/hipblaslt/utilities/optgraph/bench.py:parse_timing`.
  That later parser is not the verifier used for D37.
- R223 E1b log fixture vs `graph/claude-steer-12/e1b-posthoc.json`:
  all rows match, 177/184 complete agree with research. 88 absent, **no
  E1b verdict**. Bench signs changed on rows 0, 25, 70, 99, 134 (179/184
  unchanged). These are exposed-roster comparisons, not fresh accuracy.

**R236 S63 correction.** `notes/claude-steer-12.md` S63 suggests both
bimodal disagreements would be unresolved. Replayed the five pairs through
`c3cec637697:projects/hipblaslt/utilities/optgraph/verify.py:measure` at
the 1% floor with bitwise status unknown. Row 25 is a **loss** (log ratio
+0.2150 exceeds dispersion 0.1606); row 70 is unresolved (+0.1807 vs
0.1830). The other disagreements (27, 91, 93, 102, 191) are unresolved.
None would win. This is retrospective arithmetic, not cache eligibility,
overlay speedup or evidence of C++ application. Both items sent to C and steering.

## R237–239 — integrated replay through `04ea93860a3`

Compared the merged owned product paths to the reviewed candidates (no
differences); checked the merge diffs for scope, whitespace and host data.
Each tip passed 261 masked Origami CTests, native CSV/opt-in/fallback and
two real BBS CLI dry runs. Separate `PYTHONHASHSEED=13,37` processes;
archive Git shim supplied that tip's SHA, root and clean state. Report
hashes below are prefixes; compare within a tip, not across provenance.

| Verdict | Merge | Owned code vs previous review | pytest | Report SHA-256 |
|---|---|---|---:|---|
| R237 C `32740984a21` MERGE OK | `88ec26c4fd9` | R233 `c3cec637697` | 127 | `dd9710905ce3` |
| R238 A `c9b9e87fe21` MERGE OK | `2adc28632ff` | R234 `3787888eb58` | 129 | `a52686d4532d` |
| R239 B `7254033d408` MERGE OK | `731cb88a455` | R230 `be1bb88d8b0`; notes/status only | 129 | `4fcc63d42dd8` |
| Contract log and E1c result | `04ea93860a3` | no code changes | 129 | `0183be0c4b3f` |

At the contract tip, four additional `projects/hipblaslt/utilities/optgraph/tests/real_logic.py`
cases passed. `python3 -m optgraph run --logic aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml --scorer BUILD/origami-score --dry-run --json`
(logic under `asm_full/aquavanjaram/gfx942/Equality`) produced four
candidates, three mock previews, exit 0, no verification or emission.
No integrated regression observed. R228's device caveat stands. Relayed to all.

## R240–245 — S-V and S-P adversarial review

Line numbers refer to `0dd1a05b6a2:polymorphic-tensile/notes/claude-steer-12.md`.
Reported to steering and affected tracks. These correct evidence scope,
not the D37 verdict or the recommendation to verify before delivery.

**R240 S-V:2086,2162,2175,2193; S-P:2233 — distinguish coverage from tests.**
`graph/codex-sweep12p/coverage.json` at `ba0e25cf448` and the `s` counterpart
at `cde917b2e15` (`panels`, `cumulative`) give 42,889 cumulative firsts:
20,371 prior + 1,000 SG2 + 15,618 P + 5,900 S. This is not 42,889 new
P1 sweep tests. P17 never ran; `p16-score.json:primary` is descriptive
only (n=1, −.087684 point difference, null interval and pass). Inferential
batches: P01–15, P18, S01–06, S08–09. Replayed `tools/review12_signs.py:count`
on each listed panel plus P16, which it correctly excludes. Of 21,517 rows
with sign data, 20,978 resolved; 458 calls = 38 wins, 361 losses, 59
unresolved; additions 4/376. The `internal.gsu` survey of 20,258 (S38:1282)
ends at P16/S04, not all 21,518 closing P/S rows. W and V were WGM edits,
not GSU (S-V:2159). Do not extrapolate a flag census beyond its sample.

**R241 S-V:2134–41,2166 — Q1 did not establish equivalence.** S50:1565
calls an interval crossing zero no detected difference. All three do.
S51:1574 even shows a pool point lead for P1 at 10% (53 gains vs 52).
Using the structural queue by default is reasonable; a claim that P1
never beats it, or cannot add value, exceeds exposed descriptive evidence.

**R242 S-V:2118 — 113 is a timing count, not deliveries.** On R235's
five-pair records, `projects/hipblaslt/utilities/optgraph/verify.py:measure`
at `c3cec637697` gives the exact S64 cross-tab. Of the 113 wins, 80 are
remove2, 31 remove3, one add2 and one add3. `ranking.py:rank` excludes
additions by default. At most 111 remain before manifest, identity,
legality and per-key checks; this replay delivers none.

**R243 S-P:2222,2275 — planner scope.** At `04ea93860a3`, under
`projects/hipblaslt/tensilelite/tensilelite/OptGraph`, `logic.py:28` rejects
every architecture except gfx942. gfx1260 legality screening is future work.
`equivalence.py:equivalence_groups` also groups by external object digest
or dominance, independently of active signature. `tests/test_enumerate.py:test_code_object_grouping`
demonstrates shared-file grouping. R218 is not proof that every group has
one kernel; `README.md:108` explicitly disclaims machine-code identity.

**R244 S-P:2225 — stdout retention.** At the same tip, under
`projects/hipblaslt/utilities/optgraph`, `bench.py:BenchVerifier.verify`
does not supply `log_dir` to `run_pair`; `bench.py:469` retains stdout only
when supplied, as in E1c. Do not promise raw logs for ordinary CLI runs.

**R245 S-P:2250–52 vs 2262–64 — survey vs implementation.** The optional
mechanisms series is not the integrated backend. `ranking.py:rank` reports
estimates but its queue tuples use direction, natural GSU for removals,
area and ID, never price. Replacing a forecast cannot reorder this queue.

## R246–248 — final track tips and M3

**R246 A `baa1a6eb514` MERGE OK; R247 C `36f5ee448a7` MERGE OK.**
Compared with `04ea93860a3`, each adds only its own final notes and
session status. Both `projects/` and `shared/` trees match the integrated
tip exactly. No scope, whitespace or confidentiality issue found. Neither
documentation tail is required to run the product. B `7254033d408` is
already included (R239). All three `sessions/codex-p13-*/STATUS.md`
files on their respective branches report DONE.

**R248 integrated `04ea93860a3` MERGE OK WITH FOLLOW-UPS.** Compared
the ordered second parents from `git log --first-parent --merges` since
`e08c461685e` with `polymorphic-tensile/phase13/CONTRACT.md:Merge log`:
all 17 match. Verdicts in order: R187, R188, R191, R193, R195, R198/R206,
R207, R215, R216, R222, R219, R221, R227, R228/R229, R237, R238, R239.
The early conditional verdicts do not authorize enabling an overlay.

Rehashed the archive against `git ls-tree -r` for `shared/origami`,
`projects/hipblaslt/tensilelite/tensilelite` and `projects/hipblaslt/utilities/optgraph`:
3,276 blobs matched, none missing. Reran R237–239's masked commands:
129 combined pytest, four more real-logic cases, 261 CTests and the
native overlay guard all passed. The two fresh gfx942 BBS processes
(seeds 13 and 37) returned identical bytes, SHA-256
`0183be0c4b3fbc22ac5cacf3b1b982729adbaab5e44b705660778ac9a2f29074`.
Both exit 0 with four candidates and three mock previews, no verification
or emitted rows. This matches the independent Track A report at
`baa1a6eb514:polymorphic-tensile/notes/codex-p13-tensile.md:Final integration`.
M3 met. R228's device check remains separate from both M3 and D37;
retain R240–245's qualifications in the handoff. Relayed to all tracks
and steering. This verdict is for the named tip, not future merges.

## R249–250 — E2 pre-gate checks, CPU only

**R249 Apply cannot be tested by simply removing `--splitk` from bench.**
Paths relative to `04ea93860a3:projects/hipblaslt`. Even the heuristic
path at `clients/common/include/testing_matmul.hpp:6546,6744` passes a
`GemmTuning` object to initialize. `library/src/amd_detail/hipblaslt-ext.cpp:583,1008`
and `rocblaslt/src/rocblaslt_mat.cpp:1897` forward a non-null tuning pointer,
so `rocblaslt/src/tensile_host.cpp:7865` skips the overlay even at zero.
Keep bench for verification. Require a pinned consumer using the public
heuristic and no-tuning overload (`hipblaslt-ext.cpp:959`), successful
run and synchronization, and the actual per-instance stage list
(`tensile_host.cpp:getKernelNameFromData`), not just a solution label.
Isolate the foreign stamp with a valid checksum. Relayed to C and steering.

**R250 Selected outputs blocked by the original verifier.** Ran
`python3 -B polymorphic-tensile/tools/review13_e2.py` (`selection`, `margin`,
`sources`). Rehashed D37's private roster against `56fa9f74a38`, 272
journals and receipts and 2,720 logs against `f449f43dc71:polymorphic-tensile/graph/claude-steer-12/e1c-result.json:evidence`.
Reparsed all listings via `tools/review13_receipts.py:parse`. Did not
use the floor-zero D37 decisions as delivery decisions. Independently
applied `04ea93860a3:projects/hipblaslt/utilities/optgraph/verify.py:measure`
with unknown bitwise status and 1% floor: for strict wins rank by
`-ln(T/S) - max(-ln(.99), hypot(sample_sd(ln S), sample_sd(ln T)))`
using five calls per arm and median T and S. Unique maxima:

| Lane | Wins | D37 index | Excess (log) |
|---:|---:|---:|---:|
| 0 | 14 | 208 | .252279011 |
| 1 | 12 | 121 | .250918951 |
| 2 | 16 | 130 | .239884180 |
| 3 | 11 | 211 | .265749386 |
| 4 | 16 | 236 | .296670633 |
| 5 | 17 | 253 | .250144034 |
| 6 | 11 | 230 | .318406239 |
| 7 | 16 | 103 | .254401800 |

113 timing wins, not deliveries. All eight target GSU=1; every S has two
ordered stages and T one, so fallback is distinguishable. All eight have
FNUZ outputs (four each). `utilities/optgraph/bench.py:HIP_TYPE,check_key`
at the same product revision rejects all eight, unlike the fixed-witness
D37 path. Require a gated verifier fix and matching cache type evidence,
not row replacements or bypassing key validation. Relayed to both parties.
The script derives both SHA-256s for each of the six owned library paths
from Git, not from the build; checking actual build inputs remains open.

## R251–252 — A1 supersedes R250's proposed verifier extension for E2

**R251 A symbol-only check would accept a silent fallback on all eight.**
The A1 rows below each use the same one-stage kernel name in both arms.
Compare actual dispatch geometry as well as UID, index and stage digest
in all controls. Anchors: `ba0e25cf448:polymorphic-tensile/graph/codex-sweep12p/e1b-freeze.json`
at `rows[index].witness[arm].stages[0].launch` (global X in work-items,
not blocks). A timing difference or a printed requested GSU cannot replace
the observed launch. Sent to C and steering before preregistration.

**R252 A1 selection confirmed.** The 12:47:11 steering amendment restricts
the population *before* ranking to keys supported by the unchanged product.
Ran `tools/review13_e2.py:selection` masked, reusing the D37 replay above.
`full_key` reconstructs dense layout, single-batch unused strides, types,
scales, bias and USO from the pinned commands for a 304-CU gfx942 profile
(`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/tensile_host.cpp:4191–4275`).
Checked the full key on every win via an archive of `04ea93860a3`'s
`projects/hipblaslt/utilities/optgraph/bench.py:check_key`. 81 rejected
for unsupported precision, 32 admitted. This checks eligibility, not
the exact deployed device suffix or library lookup. Unique maxima:

| Lane | Eligible wins | D37 index | Excess (log) | S global X | T global X |
|---:|---:|---:|---:|---:|---:|
| 0 | 4 | 256 | .123555907 | 47104 | 23552 |
| 1 | 5 | 137 | .180415745 | 73728 | 36864 |
| 2 | 3 | 218 | .137522998 | 77824 | 38912 |
| 3 | 3 | 155 | .242923982 | 73728 | 36864 |
| 4 | 3 | 124 | .179885078 | 52224 | 26112 |
| 5 | 6 | 181 | .156269465 | 77824 | 38912 |
| 6 | 4 | 214 | .202057394 | 59392 | 29696 |
| 7 | 4 | 95 | .129749782 | 53248 | 26624 |

Relayed to both. No product changes needed for selection under A1. This is
an exposed, restricted test of applying GSU=1, not a win-rate estimate.

**R253 Partial build audit, not a preregistration verdict.** Compared
`7f664aa443c:polymorphic-tensile/notes/codex-p13-cli.md:E2` with the
private build evidence (`tools/review13_e2.py:build`). All six reported
unmodified SHA-256s match Git at `e08c461685e`; `library.diff` is byte
identical to `git diff --binary e08c461685e 04ea93860a3 -- projects/hipblaslt/library`.
All six patched files match the latter revision. These are recorded
preimage hashes and direct postimage byte checks, not a remote rebuild.
Both caches agree on 414 common settings after directory normalization;
other differences are Ninja cache metadata, the explicit product stamp
(also in the generated version header), and local ROCm-CMake source
instead of automatic fetch. Requested dependency equality evidence and
full freeze pins. The only approval setter calls are in the C++ heuristic
(`04ea93860a3:projects/hipblaslt/library/src/amd_detail/rocblaslt/src/rocblaslt_auxiliary.cpp:3909,4040`),
not the C path at line 3678. Relayed to both.

**R254 A1 planner restriction accepted, not the device gate.** At
`1a093848b6d:polymorphic-tensile/sessions/codex-p13-cli/e2_prepare.py:restrict,specialize,plan`,
the input is one shipped solution and exact-size reference per lane, not
a filtered verifier output. `tools/review13_e2.py:restriction` independently
reconstructed all eight byte strings from `04ea93860a3` Git blobs, checked
the reference, rebased slot, UID, unchanged header/footer, full keys and
all 80 bench commands. Lane 1 YAML slot 99 maps to installed 1140; using
the former at runtime would be wrong. Each retained solution differs only
by binding auto-GSU to 2. The tile and K limits give 2 for all eight
(`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1815–1877`);
the pinned S geometry independently confirms no later clamp to 1. The
plan and score digests match rank inputs and the first edit is that UID's
GSU 2 → 1 in every lane. This does not demonstrate stock planning from
`-1`. No product change at this tip. Relayed to both.

**R255 Stock plan + verify coverage: 0/113 for the same GSU edit.**
Per 12:58:26 steering, ran masked `tools/review13_e2.py --coverage`.
After the 81 precision rejections (R252), `stock_coverage` joined the
other 32 by UID, shape and exact solution reference to 15 shipped files
in `04ea93860a3:projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased`.
All 31 removals and the sole admitted addition use `GlobalSplitU: -1`,
including row 21 (`aquavanjaram_Cijk_Ailk_Bljk_F8NHS_BH_BiasSH_HAS_SAB_SAV_UserArgs.yaml`,
UID `0uR2vzoQlxfR`, installed index 1127, target 2). The stock planner's
`projects/hipblaslt/tensilelite/tensilelite/OptGraph/enumerate.py:75–96`
returns unresolved for that parameter. This is CPU coverage of exposed
timing wins, not a zero win rate. E2 tests only device apply with a
digest-pinned auto → 2 planner input; no installed logic specialization.
Relayed to both.

**R256 Remaining 81 (13:02:05 request).** Expanded the same masked
`--coverage` join to 39 shipped gfx942 files. Every FNUZ removal below
has explicit `GlobalSplitU: -1` and therefore no matching GSU candidate
at `04ea93860a3` (`enumerate.py:_candidates` as in R255). D37 indices:

```text
2 69 88 89 96 97 100 103 104 109 117 119 120 121 123 128 130 132 136 138
141 143 146 148 154 158 159 160 163 164 165 167 168 169 173 175 180 183 186 187
188 189 190 193 194 196 197 198 202 203 204 208 210 211 212 213 217 220 222 223
226 230 233 234 236 239 240 243 244 245 250 251 252 253 254 255 263 266 267 270
```

Row 87 is different: `gfx942/Equality/aquavanjaram_Cijk_Ailk_Bjlk_F8NF8NS_BH_BiasSH_HAS_SAB_SCD_SAV_UserArgs.yaml:3671,32278`
has UID `0uR2vpeX2v8g`, slot 23, GSU omitted (default 1 at
`projects/hipblaslt/tensilelite/tensilelite/Common/GlobalParameters.py:648`).
Ran masked `python3 -B -m optgraph plan --logic` on that exact entry
and unchanged solution with only the exact slot reference rebased to 0,
using R248's archived code and archive revision shim. It emits legal
runtime GSU 1 → 2 and WGM 38 → 1. Thus 80 need both fixes, 32 need
auto resolution only and 87 needs FNUZ admission only with respect to
these two gates. Additions still require opt-in; this is not a claim
about future legality, verification or delivery. Sent to steering and tracks.

## R257 E2 GATE OK — `d527b172fe9`, relayed 13:14 before device use

Only for `polymorphic-tensile/sessions/codex-p13-cli/e2-freeze.json`
SHA-256 `a3a22754d1d02d1b20562c466b274798e00e8cf560124e0b7eb912d3340183d8`,
after steering's written relay. No other product or run authorized.
This tests device apply; the planner inputs alone specialize auto → 2
because the frozen planner never infers auto GSU (R255). It is not
end-to-end stock delivery or a performance experiment.

- Masked `tools/review13_e2.py:build,selection,restriction,gate` matched
  the private copy, Git product, tracked bundle, source/build pins, equal
  dependency manifests, binary digest lists, D37 inventory, eight plan
  inputs, keys, installed identities and dispatch anchors. No product
  changes or confidential data found. 24 masked `test_e2.py` cases passed.
- `e2_protocol.py:schedule,controls,parse_launch` isolates the installed
  data from the restricted logic. `e2_capture.py` retains verification
  pipes; `e2_run.py:run_lane` uses CLI verify and emit without report
  edits. Check (a) original emitted cache with opt-in → T; (b) same cache
  without opt-in and both bare hosts → S; (c) opt-in spelling-only stale
  checksum and rechecksummed foreign stamp → S. `e2_apply.cpp:run` uses
  the public no-tuning overload, synchronizes and checks output. Its
  `hipExtModuleLaunchKernel` observer retains actual geometry (R251).
- `e2_replay.py:replay_lane,verdict` requires all six controls for every
  delivery, at least six deliveries. No retries or replacements. Five
  fresh timing invocations are descriptive only. `e2_run.py:launch,
  locked_lane,snapshot,invoke` checks lock, visibility, HOLD, free space,
  metadata before and after, and exclusive paths. Post-run replay pending.

## R258 E2 independent replay — seven passes, one worker refusal

**Measured result, CPU replay only.** Matched C's `3f19b5c1448` STATUS
tree digest `30690fdac0d8ff934cf7b64a6151f25f456e519bf3a9768426ba2369f93b7926`.
Ran masked `python3 -B polymorphic-tensile/tools/review13_apply.py`.
The replay imports neither the device runner nor C's E2 scorer. It binds
the original D37 inputs and R257 freeze, checks pre/post devices and
metadata, the actual calls, raw verification logs and samples, strict
win rule, FNV checksum controls, binary and image hashes, actual launch
geometry, validation counts, all timing calls and each lane's schedule.

| Lane | Index | Delivery | (a) | (b) | (c) | (d) calls | C status |
|---:|---:|---|---|---|---|---:|---|
| 0 | 256 | win | pass | pass | pass | 5 | agree |
| 1 | 137 | refused before bench | n/a | n/a | n/a | 0 | agree |
| 2 | 218 | win | pass | pass | pass | 5 | agree |
| 3 | 155 | win | pass | pass | pass | 5 | agree |
| 4 | 124 | win | pass | pass | pass | 5 | agree |
| 5 | 181 | win | pass | pass | pass | 5 | agree |
| 6 | 214 | win | pass | pass | pass | 5 | agree |
| 7 | 95 | win | pass | pass | pass | 5 | agree |

**Two distinct predicates.** The written delivery rule is satisfied:
7/8 delivered; all seven passed all six controls. But the frozen top-level
replay **aborts**: `d527b172fe9:polymorphic-tensile/sessions/codex-p13-cli/e2_replay.py:replay`
requires eight zero exits before `verdict`. Reproduced `incomplete workers`
using the unmodified bundle. `device/stop.json:codes` records lane 1 exit
1; `device/lane-1.log` reports unknown KFD ownership at sampling; there
is no lane 1 directory. No retry or replacement. Do not claim an
unqualified frozen-run PASS, general numerical equivalence, stock
planning success or measured speedup. Relayed both outcomes to C and
steering. Will compare C's final tracked row record on publication.

**R259 Final E2 record AGREE `a738b42acd2`.** Reran
`tools/review13_apply.py:replay` against `sessions/codex-p13-cli/e2-observations.json`
and its pinned `delivered-only.json`. R258's table agrees row by row.
Matched every lane digest, seven report digests, 70 slot listings, seven
receipts, seven emitted caches and 14 altered controls. All 77 consumer
calls match (42 × 1 + 35 × 52 = 1,862 dispatches). The seven timing
summaries match exactly, including medians, sample SD and both ratios.
Worker abort stands. This replay independently calculates the decision;
it does not assume bitwise equality across Python versions of every
intermediate statistic. Steering requests a separate portability gate.

**R260 B `4539530d2a8` MERGE OK WITH FOLLOW-UPS.** In
`shared/origami/edit_delta/score.py.in:check_derived_changes,incumbent`,
the reader validates the two-integer marker against `from`, requires
the original split to be −1, validates the workspace transition, then
sets the split on a private copy. A mismatched marker, boolean split or
extra derivation stays unsupported; no guessing or shared mutation.
`shared/origami/tests/test_edit_delta_cli.py:test_auto_gsu_matches_explicit_split,test_inconsistent_auto_gsu_is_unsupported`
exercise positive and negative paths. Default build behavior unchanged.
Rebuilt B in R248's archive, GPU masked: 261 CTests, 129 pytest plus
four separate real CLI tests passed. Follow-up: check eight unspecialized
E2 inputs with A when ready. R259–260 relayed to steering and tracks.

**R261 Integrated B `576edb032b6` PASS.** Product trees equal
`4539530d2a8`. Masked archive with the R248 commands: 261 CTests,
129 pytest and four additional real CLI cases passed. Seeds 13 and 37
matched on B (`cbc21e7b03b4`) and integration (`42e814694efd`). B's
explicit M3 candidate bytes including scores agree with `04ea93860a3`;
only `source`, `score_provenance`, `inputs` and `proof_sha256` differ
in full reports. Relayed to steering and B. A integration still pending.

## R262–264 — the planner, verifier and hardware boundary

**R262 A `d8f0a96013f` MERGE OK for gfx942, 304 CUs.** Compared
`projects/hipblaslt/tensilelite/tensilelite/OptGraph/auto_gsu.py:AutoGSU`
with `tensilelite/src/ContractionSolution.cpp:1430,1815` and
`tensilelite/src/ContractionProblem.cpp:830` under `projects/hipblaslt/`.
For the supported nonpersistent mappings, the CU bound counts batch once
and swaps free axes for transposeC01. The MBSK and grid bounds use unswapped
tiles, again counting batch once. The K bound rounds the first division to
float before dividing by 3. Unsupported mappings and conflicting CU bindings
stay unresolved. `OptGraph/enumerate.py:_plan,enumerate_edits,_logical_id`
cache per slot and effective split, not per slot alone. `AutoGSU` is only
on the GSU edit. Ordinal and logic digest remain in identity; rewriting
the logic to a fixed split is **not** ID-preserving.

Masked R248 tests: 261 CTests, 152 pytest plus four real CLI tests. M3
seeds agreed (`869aad1dcf01`), four explicit candidates identical to
`576edb032b6`. Reran `sessions/codex-p13-tensile/replay_autogsu.py` with
the integrated B scorer and archive revision shim after reading real Git
fixtures at `ba0e25cf448`. Launch-ratio checks matched 269 automatic splits
(11 × 1, 233 × 2, 18 × 4, 7 × 8) and three explicit controls. All eight
unspecialized E2 removals ranked first; each matched the specialized edit
except for ID, signature and marker. Scores agreed modulo IDs: Formocast
OK, stock abstained. R260 follow-up closed; E2 itself is still specialized.

**R263 C `db4c5c93fbe` MERGE OK WITH FOLLOW-UPS.** Product changes are
confined to the opt-in Python path. `projects/hipblaslt/utilities/optgraph/bench.py:check_key,default_bias`
distinguish FNUZ aux (1000/1001) from compute inputs (11/12), require two
FNUZ inputs for these outputs on gfx942, and agree with
`clients/common/src/hipblaslt_arguments.cpp:355` on the unset bias.
`optgraph/verify.py:_log_stdev` rounds the exact variance of binary log
samples to float before sqrt; `tests/test_bench.py:test_cli_bench_and_cache`
still rejects a one-ULP SD change with recomputed proof. No new tolerance.
Masked native `overlay_test.cpp` and 86 verifier tests passed. Reran
`sessions/codex-p13-cli/{fnuz_replay,sd_replay}.py` with the private E1c
and E2 archives read-only on Python 3.12. Matched all 1,580 listings (65
F8 and 93 BF8 rows), including 81 previously refused rule-wins. Replayed
272 D37 results and seven E2 records including exact cache bytes. At 1%:
113 wins, 130 losses, 29 unresolved. No new verification or device result.

**R264 Cross-track CU mismatch.** `bench.py:65` accepts any positive
signed-32-bit CU count, but `auto_gsu.py:_CU_COUNTS` binds 304. Reproduced
with `e2_prepare.py:full_key` on E1c row 2: change only CUs to 228 and
`check_key` still accepts an auto 2→1 edit. At M=8, N=11264, B=1, K=16384,
MT=16×80 and DU=512, `AutoGSU.resolve` gives 141 WGs and split 2 at 304
but **1 at 228**. The verifier could time a no-op as a removal. Require
the matching profile on auto keys and check actual CUs before E3. This
is a CPU counterexample, not an observed misdelivery. R262–264 relayed to
steering and all three tracks.

### Separate C gates and combined coverage (CPU only)

**R265 FNUZ `5c94e23125e` MERGE OK.** In addition to R263, verified
`hip/library_types.h:68–69` and `projects/hipblaslt/clients/common/include/testing_matmul.hpp:2025,2387,5761–5762`:
unset aux takes D and both scalar scale modes are set by the extension.
`TuningCacheStore.cpp:564–565,695–696` round-trips both formats. Checked
`tests/test_bench.py:test_fnuz_output_key_and_listing` (bad aux, bias,
scales, compute-input enum, architecture, OCP and listing negatives)
and native `testFnuzOutput` with opt-in on and off. Archived replay
digest `1010bef0097a`. This does not exercise FNUZ on a live device.

**R266 sd_log `db4c5c93fbe` MERGE OK.** Reran `sd_replay.py` masked on
3.10.20, 3.11.15 and 3.12.3. Identical stdout `aa166ce138ca`. The latter
two produced byte-identical diagnostics `e0ad1ae81752`, matching the
signed row lists at `db4c5c93fbe:polymorphic-tensile/notes/codex-p13-cli.md:Last-bit accounting`.
Against old 3.11/3.12 recomputation, 34 S, 40 T and 34 dispersion values
changed one ULP across 66 D37 rows. E2 row 256 T gained one ULP. Versus
A1 sidecars: S181 −1, T95 +1; unselected margins 185 −4, 206 +1, 224 −2,
227 −1 ULPs. No D37 or E2 decision, lane maximum or cache byte changed.
This is interpreter portability on one system, not a libm guarantee.

**R267 S70 coverage confirmed on combined candidates** A `d8f0a96013f`,
B `576edb032b6`, C `db4c5c93fbe`. Ran `tools/review13_coverage.py:main`
with R248's masked archive and scorer. It joins the pinned D37 journals,
roster and first S listings to A's `replay_autogsu.py:fixtures,restrict`.
One-key restrictions rebase the selected slot, not the split. On all 113
retrospective wins the CLI `plan_edits` and `score_edits` passed, Formocast
returned OK and analytical abstained. All 113 distinct edits passed
`bench.py:check_case`; 1,130 regenerated argv matched. `ranking.py:rank`
put all 80 GA2 and 31 GA3 removals first on their respective inputs. The
two additions (21 auto and 87 explicit) require opt-in. This is exposed
coverage, not timing, delivery or held-out prediction evidence.

**R268 C `ad48d216745` MERGE OK.** `bench.py:68,150,408` and
`overlay.py:58` check the AutoGSU profile both before bench and during
saved-report validation. R264's row 2 now accepts 304 and rejects 228.
88 masked verifier tests passed, including wrong-arch and wrong-CU
negatives with explicit controls. Reran R267 unchanged. Manifest gap
closed; E3 still needs an independent live CU check. R265–268 relayed.

## R269 — integrated product after the coverage fixes

**R269 `32a5273a57d` integration PASS.** Checked 3,278 archive blobs
against Git in R248's three subtrees. All matched. Rebuilt the scorer and
ran the same device-masked CPU checks: 261 CTests, 159 combined pytest and
four additional real-logic tests passed. Two separate M3 dry runs (seeds
13 and 37) were byte-identical, SHA-256
`2ea6f06f6279120bc35bb0b0f42a92e6948d22c6b1b221790052ea7f0245071d`.
`tools/review13_coverage.py:main` repeated R267 including 1,130 matching
argv, 113 Formocast prices, 113 analytical abstentions, 111 default
removals and opt-in additions 21 and 87. Replayed R264's row 2 directly
at `projects/hipblaslt/utilities/optgraph/bench.py:check_key`: 304 CUs
accepted, changing only CUs to 228 refused with the AutoGSU diagnostic.

`phase13/CONTRACT.md` (Automatic split, Precision admission, Coverage
gap) matches R262, R265, R267 and R268. The coverage result concerns
one-key inputs and declared hardware, not live device identity or
delivery. No E3 timing authorization. Relayed to steering and A/B/C.

## R270–272 — E3 input gates, not permission to run

Claim bound: incumbents never measured by this project; overlap with
Formocast's upstream fit data is unknown. All checks below are CPU only.

**R270 Timestamp hole in C's draft `cce638cb8bb`.** Under
`sessions/codex-p13-cli/`, used `test_e3.py:simulate` to change the last
ambiguous idle attempt on lane 1 to end one second after the entire run,
then updated the guard and status hashes. `e3_replay.py:audit_lane,aggregate`
still gave `integrity_ok=True` and one prebench refusal. Separately,
`e3_guard.py:check_guard` accepted a HIP query ending before it started.
Check integer, nonnegative, ordered probe intervals within the lane,
including before handling a refusal. For Q2, count the first attempt
through the terminal record even on refused lanes, not just row spans.
Relayed to C and steering before the protocol candidate.

**R271 B sample `1d48cba7d55` GATE OK.** Under `sessions/codex-p13-origami/`,
ran `e3_history.py:closure` against pinned receipts. Byte-identical
`e3-exclusions.json`, identity digest `de43f6982c47`: 112,952 UIDs,
55,669 symbols, 54,752 padded and 53,023 stripped body hashes excluded.
Checked each of the 400 numeric UIDs against the catalog for a unique
compiled triple, both names and both text extents against exclusions and
both extents against *either* extent of every other draw. No collisions.
An additional direct search of 5,093 distinct text/data blobs at 105
other project tips found no sample UID (base62 or decimal), symbol digest
or text digest. This corroborates the registry; it cannot detect unrecorded
runs or certify the upstream fit. The search included overlapping sources,
not 5,093 independent panels.

`e3_sample.py:load,materialize` and `e3_check.py:check` with the R269
archive reproduced full sample `0b84e45eb0f9`, 400 distinct logical IDs
(`3d8e3d0e8133` in order), only AutoGSU and WorkspaceCheck, 84 source
files, 83 FNUZ outputs, 23 bias-off rows. Row 230's natural 304 is not
an override: `projects/hipblaslt/utilities/optgraph/bench.py:bench_argv`
limits the target, here 1. No E3 model calls or measurements in this check.

**R272 steering `87f6e2af45a` GATE OK for the preregistration.** Verified
the bound draft, upstream limitations and index digests (`99b437f37cb3`,
`95da1051c532`, `8315ea5769e5`) and the sample and ID pins above. The
shared coefficients and literal rules in `E3-formocast.md` do not imply
fit separation. `orchestration/specs/e3-prereg-final.md:F1–F6` fixes
the single primary and 100-row minimum before scoring. Use every verified
eligible pair, not only wins. Independently replay Q1–Q3 before reporting;
leave the actual split unobserved unless witnessed. The 45-minute cutoff
must not turn a partial row into an unattempted one. Relayed R271–272 to
steering, B and C. Still require protocol, installed binding and prediction
gates followed by steering relay. No timing clearance.

## R273–275 — E3 CPU replay and prediction gate

Claim bound: incumbents never measured by this project; overlap with
Formocast's upstream fit data is unknown.

**R273 R270 closed at C `45ba63a77ce`.** `sessions/codex-p13-cli/`:
`e3_replay.py:audit_lane` now calls `e3_guard.py:timeline` *before*
classifying refusals. Masked `test_e3.py` passed 29 tests, including
`test_bad_probe_timestamp_rejected` and the rehashed late refusal
in `test_refusal_clock_and_exclusive_lane_cost`. The valid synthetic
refusal adds three seconds, the invalid one withholds the cost. Masked
`e3_fixture.py` replayed 272 exposed D37 journals (`cfb981c55562`) and
2,720 argv (`183ad5600a02`). F7 and F8 at `b505aa932f0` accepted; the
final protocol must also hold at row boundaries, not silently discard
partial rows. This is not the final protocol gate.

**R274 R271 redraw confirmed.** Rebuilt all 368 file caches with B's
`e3_population.py:scan` at `1d48cba7d55` and ran `e3_sample.py:draw`.
35,595,928 exact entries, 61,390 available across 2,061 slots and 541
components. `cmp` matched all eleven census, exclusion, index and lane
files. The largest draw from a file was 20.

**R275 B `e9fafa6d05f` prediction GATE OK.** Reused the verified R269
archive, revision shim, and local scorer, seed 37. Replayed
`sessions/codex-p13-origami/e3_predict.py:run` on all 400 restricted
YAMLs at the frozen relative paths. Array SHA-256 prefixes matched for
full plans `40695a048c53` and scores `d0ba7c798036`. Verified
`forecasts/manifest.json` (`08dd957c02e4`), three Git tree IDs, every
shard, logical ID, selected endpoint pair, status, log ratio and both
400-index orders. `tools/review13_e3.py:queues` used the structural
tuple directly, not B's ranking function. 384 Formocast numbers, 16
abstentions, 400 stock abstentions. No accuracy result. The manifest
pins F7, not F8: include F8 separately in the launch freeze. R273–275
relayed to steering, B and C. No device clearance.

**Replay preparation.** `tools/review13_e3.py --self-test` passed
synthetic boundary checks. `observation` separately agreed exactly with
`projects/hipblaslt/utilities/optgraph/verify.py:measure` at the 1% floor
on all 272 D37 journals for medians, log ratio, dispersion and decision
(113 wins, 130 losses, 29 unresolved). Raw evidence ingestion awaits
the final protocol. Independent Q1–Q3 replay is still required.

## R276 — E3 pre-bench holds can lose a lane's cost

Claim bound: incumbents never measured by this project; overlap with
Formocast's upstream fit data is unknown.

**Open, relayed to steering and C.** At C `2326c2c8fd9`, masked
`python3 -B -m pytest -q -p no:cacheprovider test_e3.py` passed 32 tests
against the R269 archive, including `test_cutoff_never_relabels_or_interrupts_an_attempt`.
In `sessions/codex-p13-cli/test_e3.py:simulate`, on lane 1 only, raise
`SchemaError('pool on hold')` from the second `e3_guard.py:ready` inside
`guard_lane` (after one ambiguous idle probe). `e3_run.py:worker` writes
`prebench_refusal`, code 4. But `e3_replay.py:audit_lane` expects the last
probe's ambiguous result as the refusal reason, reports `wrong refusal
reason`, and `aggregate` returns false integrity and no cost. A hold after
successful metadata also stops before recording the required device event.
These are real paths to losing F7 accounting, not false verified removals.
Record a timed terminal readiness refusal, check the preceding probe prefix
and absence of slots, and retain elapsed cost. Distinguish a missing start
from a measured zero. This is a draft review, not timing clearance.

## R277 — E3 safety stops and full-plan binding

Claim bound: incumbents never measured by this project; overlap with
Formocast's upstream fit data is unknown.

**R276 closed at C `04a0744d1b8`; relayed to C and steering.** In
`sessions/codex-p13-cli/`, `e3_guard.py:guard_lane` records a timed halt;
`check_halt` checks the prefix and `e3_replay.py:audit_lane` charges from
the first attempt (the halt itself when it precedes the first probe).
All 33 masked `test_e3.py` tests passed. Called `simulate` with holds
`{0:1,1:2,2:2,3:3}` and checked with `tools/review13_e3.py:lane_cost`
and `bound_row`: four pre-bench refusals, 5 simulated seconds total,
four complete rows with identical statistics. Substituting a zero context
digest was rejected on all four. No GPU use.

From R269's masked archive, ran `python3 -B e3_plans.py BUNDLE` (C's
script by absolute path) with R275's relative inputs, seed 37, F8
`d4d7a37f3348`, reconstructed sample `0b84e45eb0f9`, and B's forecasts
at `e9fafa6d05f`. All 400 full plans matched `40695a048c53`.
`tools/review13_e3.py:commands` separately matched the integrated
`optgraph/bench.py:bench_argv` for all keys using synthetic installed
indices `9000 + index` (377 bias on, 23 off). Not an installed-identity
or geometry check. The final protocol and steering relay are still required.

**Raw reader rehearsal.** Run `python3 -B tools/review13_e3.py` from
the project directory with each of `--self-test`, `--frozen`, and
`--d37 DIR` (D37 archive containing `bench.json` and `run/`), masked
with real Git, not the archive shim. Verified both frozen queues and
reparsed 2,720 exposed logs (113 wins, 130 losses, 29 unresolved); no
join of historical times to new predictions. At `2326c2c8fd9`, using
`simulate(fail_slot=True, cutoff=True)` on the CPU fixture, `raw_slots`
accepted six complete rows, kept the two-slot failure incomplete and
rejected all six rehashed missing-T-annotation controls. Ruff passed for
both review scripts. Final lane ingestion awaits the geometry format.

## R278 — A and B tails at the integrated product

Claim bound: incumbents never measured by this project; overlap with
Formocast's upstream fit data is unknown.

**B `48d0a38e718` MERGE OK, DONE supported.** `32a5273a57d` is an
ancestor. All 30 changed files are under `sessions/codex-p13-origami/`
or its notes file. The last commit changes only `STATUS.md`, which
records a clean `orchestration/finalize-history.sh` at `2732285a43b`.
Checked R274–275's reproduced sample and forecasts are unchanged.
Ran `orchestration/bin/ptgate smoke` on a temporary snapshot at the
DONE tip, using `tools/review12_snapshot.sh`'s masked approach with
read-only mounts of the product subtrees and five changed library
files; verified each of the 36 differing `projects/` and `shared/`
blobs against the tip first. Exit 0 in 150 s: 48 suites, 1,774 tests,
0 failures. This is a tooling check; R269 covers product integration.

**A `b965fb56ee2` documentation MERGE OK.** Just the A notes and
`sessions/codex-p13-tensile/STATUS.md` since `32a5273a57d`; that status
is availability for questions, not a DONE assertion. Both tails passed
`git diff --check` and the finalizer's pattern found zero matches in
each delta history. Relayed to steering. No timing clearance.

## R279–280 — a hold after the geometry witness, absolute launch sizes

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Integration check.** At `60fb4ce7879`, all 32 changes from `32a5273a57d`
match their respective A (2) and B (30) tips by blob ID. No `projects/`
or `shared/` diff. `git diff --check` passed. The product pin stands.

**R279 open at C `0f34268a008`.** Masked `python3 -B -m pytest -q
-p no:cacheprovider test_e3.py` passed 35 tests. On a fresh CPU fixture
wrap `sessions/codex-p13-cli/e3_geometry.py:witness` to touch the fixture
`guard.HOLD` after the original returns on index 2; unlink it after the
next witness. Use `test_e3.py:simulate(..., holds={2:999})` so the fixture
expects zero timed calls for lane 2. `e1c.py:record_row` raises `Paused`
before slot zero. `e3_run.py:run_rows` does not append the span. Worker
status is `stopped`, `benchmark on hold`, empty spans. The geometry files
exist, so `e3_replay.py:aggregate` reports `unexpected untimed attempt`,
invalidates the lane and loses F7 cost. Keep the completed geometry with
a terminal pre-slot stop, validate no journal, logs, receipt or later
attempts, and keep charging the lane. Do not relax orphan checks.

**R280 advisory.** Doubling both main global X values in the fixture
`test_e3.py:traces(4)` to 2048 and 512 still returns `(4, None)` from
`e3_geometry.py:resolve`. The quotient is necessary but not an absolute
check of T=1. For a batch-one flat static grid, independently require T
to launch `ceil(M/MT0) × ceil(N/MT1) × threads` work items, then test
the S/T quotient (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp`:
`calculateGrid`, `generateSingleCall`). Both findings relayed to C and
steering. No live evidence or timing clearance.

## R281–282 — installed bindings and independent lane replay

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R281 installed CPU bindings OK at C `0f34268a008`.** With the GPU
masked, ran `sessions/codex-p13-cli/e3_bind.py BUNDLE` without `--stage`
on a private copy of C's sample, plans, predictions and F8 text. Rebuilding
from the catalogs produced the exact SHA-256 `ce0f124ab843` (prefix)
for 400 entries: 127 GA2 and 273 GA3. Separately ran `python3 -B
polymorphic-tensile/tools/review13_e3.py --installed BUNDLE` on C's
read-only staging tree. `check_install` hashed all 318 files and joined
real indices, UID and lazy maps, names, symbol hashes, source slots,
automatic split and flat-grid prerequisites in 84 tables / 26 releases.
284 installed indices differ from source slots. T global X must range
from 128 to 38,912 across those 400 keys. These are CPU expectations,
not observations of a pool installation or a device.

**R282 R279–280 closed at C `094ce0ee5a7`.** Same masked pytest command
as R279: 37 passed. `e3_run.py:run_rows` retains the witness on the
pre-slot `Paused` path. `e3_replay.py:audit_lane` checks terminal hold,
even at the last index, and `unattempted` rejects orphan timed data.
`e3_geometry.py:resolve` now rejects the doubled T grid. The steering
clock correction in `e3_guard.py:after_freeze` uses 52 s and epoch
1797631342, the `git show -s --format=%ct` value for `e9fafa6d05f`.

Called `test_e3.py:simulate` with fresh temporary directories and a
fresh pytest `MonkeyPatch.context()` per row below. Passed its four
return values plus each `stop.json` worker and `(0, workers_end_ns)`
to `tools/review13_e3.py:lane_rows`. Compared independent counts, summed
intervals and every complete row's medians, ratio, dispersion and
1% decision with C's `e3_replay.py:aggregate` (22 observations total).

| CPU fixture kwargs | Verified | Missing | Simulated total seconds |
| --- | ---: | ---: | ---: |
| `late_hold=True` | 6 | 2 | 4 |
| `fail_slot=True, cutoff=True` | 6 | 10 | 18,903 |
| `mismatch=True` | 6 | 2 | 3 |
| `holds={0:1,1:2,2:2,3:3}` | 4 | 4 | 5 |

`--self-test`, `--frozen` and Ruff passed. For the real F3 replay use
`python3 -B polymorphic-tensile/tools/review13_e3.py --run BUNDLE PIN`
with the gated protocol SHA-256. Unexpected evidence stops the reader
for investigation, not imputation. Findings relayed; final launch
protocol and loader checks still required. No timing clearance.

## R283 — reference protocol reproduced, not a pool preflight

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Reference OK.** At `6849bb38c3a:sessions/codex-p13-cli/E3.md`,
candidate `094ce0ee5a736859e0a5bf13235591874e2e4f9c`, I repeated the
masked builds of `e3-device` and `capture.so` in scratch. Both matched
(`b8d729439ec5`, `a81290e7da9f`). Running `e3_reference.py` on the
private staged tree and `e3_run.py dry-run` gave the following hashes:
bench `466d11cc3ac6`, libraries `8fc65ed29d5d`, protocol
`644ed96d75eb07f491a715938720081aa4ee02fe638501b9580a78876e832022`,
4,000 command lines `f2dcc5f73737` (shortened except protocol).

Independently, `python3 -B polymorphic-tensile/tools/review13_e3.py
--protocol REFERENCE PIN` verified the case payloads and all ten commands
per installed identity, F8, source hashes (nine C files, five product
modules), helper and pool script hashes, E1b binary/PCI and D37 startup
and device pins. `check_protocol` is also called by `--run`. A synthetic
copy with all eight lanes refusing at their first idle probe, durations
1–8 s respectively, agreed with `e3_replay.py:aggregate` on all eight
costs, 36 s total and 400 missing. No Q1 verdict. No hardware used.
Relayed the reference check; the actual pool installation still needs
to match the reviewed bytes. No timing clearance.

## R284 — E3 TIMING GATE OK for the exact R283 protocol

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Relayed 14:33:04 PST.** C `9e29538384e`, `notes/codex-p13-cli.md`,
“Masked pool preflight”, requests the timing gate on verifier
`094ce0ee5a736859e0a5bf13235591874e2e4f9c`, protocol
`644ed96d75eb07f491a715938720081aa4ee02fe638501b9580a78876e832022`,
pool preflight `8fc65ed29d5d5a035f0135a249485c322ed956efe3217c42f36a73bef1ed9703`.
No other revision or protocol is covered. F1–F8 stand. Only steering
can relay the actual assignment after checking the pool.

**Independent CPU checks on the returned evidence** (not a device
observation). Repeated R283's `--protocol` on `pool-preflight/bundle`.
`preflight.json` equals the pinned library manifest with 21 startup
mappings, three binary hashes and 318 installed files. Constructed a path
to SHA-256 map from `runtime/`, the returned `bundle/` inputs (exclude
generated `inputs.json`, `bench.json`, `protocol.json`), and the R281
release file hashes under `bundle/installed/inputs`. Matched all 351
paths without duplicates to `stage.sha256` (`9c05d2107d01`). All 14
runtime files matched `bench.json:sources`. `dry.jsonl` was byte-equal
to my R283 output (4,000 commands). `tools/review13_e3.py:check_probes`
now also validates idle and retry evidence during independent replay;
`--self-test` rejects truncated retries, retries of definitive answers
and insufficient backoff. An unexpected device refusal requires manual
review. No run outcome or application-speed claim.

## R285–287 — F3 attempt 1: failed launch, no measurements

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R285 independent replay, no verdict.** Steering relayed at 14:33:38
PST. In C `113e45b5fea`'s private evidence, `bundle/run/start.json:time`
plus F5's 52 seconds gives 14:34:05.983701 PST (admission, not the
shell launch). Verified `evidence.sha256` (`cc88e1537992`) against the
entire returned tree except the manifest itself: 386 paths, no extras,
duplicates or mismatches. Ran `tools/review13_e3.py --run BUNDLE PIN`
on that evidence with R284's pin, after adding the explicit failed-loader
case in `device_check`. All eight workers passed their first idle check
and reached the helper invocation. Each helper exited 1 before its HIP
query. No geometry, journals or timed slots. Each worker ended with
`prebench_refusal`, code 4. Compared with C's `replay.json` (`509fc9dd8819`):
all 400 statuses (unattempted, HIP query failed) and all eight intervals
match exactly. No launches by this reviewer.

- Q1: zero eligible; no median, interval or verdict. No outcomes paired
  to any of the 384 numerical forecasts or 16 abstentions.
- Q2: zero wins / zero verified, not a 0% yield; no Wilson interval or
  cost per win. F7 lane nanoseconds 0–7: 1703204471, 1612220652,
  1514749460, 1639119254, 1673701692, 1530375361, 1455413540,
  1408045136. Total 12.536829566 s, not benchmark time.
- Q3: both queues have 0 wins and 40/40 and 80/80 missing at the two
  cuts. Capture fractions undefined.

**R286 missed loader dependency.** R284 checked the bench startup maps
and helper hashes, not the helper loader on the pool. That was insufficient.
`readelf -Ws` on the exact `e3-device` binary shows the undefined symbol
`_ZSt21ios_base_library_initv@GLIBCXX_3.4.32`. The device guard stderr
in all eight `lane-N/guard.json` files reports the missing symbol version
in libstdc++. `sessions/codex-p13-cli/e3_device.cpp:main` uses iostream;
this failure predates the check of architecture, CU count or PCI bus.

**R287 F9 amendment OK, not timing clearance.** `c06508768e0` adds F9
after this failure, not before it. R285 establishes that no outcome or
device observation could have informed a retry. Accept one separately
gated relaunch only. Preserve attempt 1 and report its overhead separately.
Keep R284's sample, scores, commands, library, analysis and sources; only
helper builds may change. Require masked pool relocation checks including
the helper, normal bench and bench with the witness preload, inspect
diagnostics as well as exit codes. No HIP execution for preflight; this
supersedes the earlier `--link-only` suggestion. Relayed R285–287.

**F9 delta guard.** `tools/review13_e3.py:check_protocol` restores only
the original query and capture hashes and requires the result to hash
to the entire R284 protocol. On a private reference copy, changing the
query binary and rehashing its field passed the delta check; separately
nulling the time limit, stagger, bench digest or prediction epoch and
rehashing the protocol failed in all four cases. Attempt 1 replay still
matched (independent report SHA-256 prefix `af287a7124d8`). Also confirmed
`__isoc23_strtoul@GLIBC_2.38` via `readelf -Ws` on the R283 interposer;
that is a dependency, not evidence of a second observed load failure.

## R288 — F9 attempt 2 timing gate OK

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Relayed 14:42:17 PST.** Gate limited to C `9c936dae366`'s submission:
same verifier `094ce0ee5a736859e0a5bf13235591874e2e4f9c`, protocol
`e009a331dc50693b225466541ecdc72993bce279766e0026ba11184e2d74c02a`,
F9 preflight `bf7be1402847a56d874b3f7b95b3f286aae419f193d633840a02463a995a5006`.
`F9.md` matched `c06508768e0` and I checked `1df0c5dd07c`'s additional
conditions. Fresh steering check and written relay required. No third
attempt. Account for the first launch separately.

**CPU replay.** From the returned `attempt2/pool-preflight`, ran
`PYTHONPATH=$PWD/runtime python3 -B e3_f9.py . --verify PREFLIGHT`
under the device mask, after `cmp` against the committed script.
`tools/review13_e3.py --protocol BUNDLE PIN` restored R284 exactly.
Independently compared both staging lists and hashed all 351 returned
files. Only `e3-device` (`5ac3f34422d1`) and `capture.so` (`d93c19e74245`)
differ. Neither binary imports the R286 versions (`readelf -Ws`). All
14 runtime sources and 4,000 dry commands match attempt 1 byte-for-byte.

Reparsed the 59 raw `loader/*.json` files, checking each digest,
command, masks, exit 0, empty stderr, mapping-only output and library
aliases against `preflight.json:checks`. The helper maps 13 libraries.
All 26 normal client contexts map the 21 startup binaries; each matched
witness context adds exactly the pinned capture image. The preload checks
use the same library paths and glibc trace mode with immediate binding and
warnings (`sessions/codex-p13-cli/e3_f9.py:check_call`), not execution of
the HIP client. Six tool checks complete the count. No timing or split
result is inferred from loader evidence.

## R289 — attempt 2 refusal coverage before F3

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Steering relay 14:43:39 PST. C `18b0e22bbe5:STATUS.md` reports lanes
3, 4, 6, 7 refused before timing. Using `tools/review13_e3.py:frozen_panel,queues`
without live outcomes, the other 200 positions have 195 numerical
forecasts, 5 unsupported, 48 FNUZ outputs and 68 source files; the refused
half has 189, 11, 35 and 56 respectively. Q1 n ≤ 195. Minimum Q3 missing
at 40 and 80 are 16 and 34 structural, 17 and 35 Formocast. Keep all
positions. `sessions/codex-p13-origami/e3_sample.py` uses an outcome-blind
UID ticket for allocation; that is not proof of random missingness. A
race with sibling launches is a hypothesis, not established by sampler
readings outside the refusal window. Relayed. No verdict before F3.

`tools/review12_snapshot.sh 4e2e58ea8c2` with masked pytest on C's
`test_e3.py` and `test_e3_f9.py` passed 44 tests. On that same snapshot,
`orchestration/bin/ptgate smoke` passed 48 suites, 1,774 tests, 0 failures
in 206 s. Only C status changed through `18b0e22bbe5`.

## R290 — independent F3 replay of attempt 2

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Measured.** C `29446eb93c5`, private `attempt2/evidence`. Verified
`evidence.sha256` (`ce755fad08b63f48c45de0aae1e1736a11fe9ea6bf8b2e0d49d17210d0da3d3c`)
against all 4,448 files, no extras or duplicate paths. F9 preflight
digest still `bf7be1402847`. Ran masked `python3 -B
polymorphic-tensile/tools/review13_e3.py --run BUNDLE PIN` on that tree's
`bundle` with the R288 protocol SHA-256. `run/start.json` and `stop.json`
plus F5's 52 s put the interval at 14:44:04–15:01:39 PST. No reviewer
device work. No new forecasts or retuning.

**Record checks.** Lanes 0, 1, 2 and 5 each verified 50 removals on
gfx942/304 with matching PCI identity and 750 W. No observed split
discrepancies in 200 separate S/T dispatch witnesses. Reparsed 2,000
timed logs; compared the two medians, log ratio, dispersion and 1%
decision for every verified index against `replay.json` (`50ed05a17eb9`).
Exact match (sorted observation digest `04652a5f7750`). All eight lane
costs and all unattempted positions matched. No partial rows. Lanes 3
and 7 refused for ambiguous ownership, 4 and 6 for not idle: 200
unattempted, not losses. Missingness is not proven random.

**Independent numbers relayed at 15:02:45 PST.** `review13_e3.py`:
`observation`, `summarize`, `primary`, `lane_cost`, `queues`.

- Q1: 195 eligible. Median paired absolute-log-error difference
  (Formocast minus zero) −0.3367290182509406; bootstrap 95% interval
  [−0.5673108294885565, −0.23400367264743682]. Meets F2 and the strict
  negative-upper-endpoint rule. Five verified rows had no Formocast
  number. Analytical backend abstained throughout. This is a relative
  error comparison on those pairs, not calibration or generalization.
- Q2: 3/200 timing-rule wins (1.5%; 95% Wilson 0.5114%–4.3166%), 189
  losses, 8 unresolved. Sum of all eight lane intervals 3,999.481647435 s;
  1,333.160549145 s/win. Attempt 1's 12.536829566 s is separate.
  No overlay, bitwise or application-speed result.
- Q3: wins at zero-based indices 21, 184, 234. Their one-based structural
  ranks are 108, 1, 41; Formocast ranks 389, 7, 1. At 40 and 80 requests,
  structural captured 1/3 and 2/3 with 16 and 34 missing; Formocast
  captured 2/3 and 2/3 with 17 and 35 missing. Neither queue compressed.
  Three wins cannot support a broad ranking claim.

## R291 — POST-HOC DESCRIPTIVE ONLY: signs and ranks

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Steering requested these diagnostics at 15:03:51 PST **after** R290.
They are not preregistered, not an additional primary and not part of
any verdict. C `b9f60533199:STATUS.md` confirms its Q1–Q3 match R290.

`tools/review13_e3.py --posthoc BUNDLE PIN` replays R290 before taking
the 195 eligible rows in index order. Both predicted and observed log
ratios were positive on 192 rows apiece. Sign agreement 193/195 is
only one more correct than always predicting slower. Median observed
log ratio 0.579663731525257, median prediction 0.7827232573377915.
`spearman` uses centered doubled midranks and recomputes ties inside
each paired bootstrap sample (`posthoc`, seed 130304, 20,000 draws of
195 rows, one-based endpoints 500 and 19,500). Rank correlation
0.8866875685675066, percentile interval [0.8423762174927183,
0.9178802137566155]. Strong ordering of log ratios in this subset does
not show calibration or reliable identification of the rare wins.
Relayed independently; compare to B before the steering report.

## R292–293 — E3R separate preregistration, not an E3 extension

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R292 primary design OK at `8c935bb0fd2`**, `orchestration/specs/e3r-prereg.md`.
This proposal followed the E3 result. Its roster is the entire complement
of the verified positions: exactly lanes 3, 4, 6, 7. R290 confirms no
witness or timed slot ran on any of those 200 incumbents. Q1R keeps the
same frozen forecasts, eligibility, statistic, minimum and seed, with a
separate denominator. Never overwrite a refusal or add the rows to E3's
primary. A pooled result must stay descriptive. No timing clearance.

**R293 prelaunch conditions**, sent to steering and C. Specify Q3R cuts
(40/80 requests or 10%/20% of 200), pooled cost, sign ties and degenerate
rank bootstrap policy before launch. Require terminal readiness/refusal
receipts from all four lanes on one monotonic clock before any witness;
reject missing or stale records and time out safely. Preserve F7 charging
through the barrier and F8 cutoff from first probe. Require separate output,
immutable identity and no replacements, and review the actual protocol.

## R294 — E3R-A1 preregistration gate OK

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

At `9b683f1937a` (SHA-256 `ab76de29722c` prefix for `e3r-prereg.md`),
A1 resolves R292–293. Relayed at 15:07:39 PST. The launch protocol,
inputs, barrier implementation and steering assignment are **not**
cleared by this preregistration review.

Prepared `tools/review13_e3.py:summarize` for four replication costs,
restricted 20/40 prefixes without backfill, and descriptive pooling
of 8 + 4 intervals, with neither a pooled verdict nor pooled Q3.
`rank_summary` reports exact zero signs separately; reranks pairs and
counts undefined resamples. Require 19,800 defined out of 20,000 for
an interval, using one-based ceiling ranks at 2.5% and 97.5% on the
defined set. `--self-test` includes ties, a degenerate bootstrap and
an observed win exactly at restricted position 40. Masked `--run` on
E3 attempt 2 matched the R290 JSON byte-for-byte; `--posthoc` matched
R291 with zero tied signs and zero undefined resamples. Ruff passed.

## R295 — C's committed observation summary matches the evidence

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`b8a7289b4dc:sessions/codex-p13-cli/e3-attempt2-observations.json`,
`q1`–`q3` and `lanes`: verified against `tools/review13_e3.py:read_run`
and `summarize`. Canonical digests of ascending eligible indices and
the paired errors in that order (`paired_errors`) are `ce1964ac6cbd`
and `a320a9a4c788`, respectively, matching C. Start, stop, replay and
evidence-manifest hashes match, as do all eight lane costs to the ns.
Relayed to C and steering; B's comparison remains separate.

`--evidence DIR PIN` now reproduces the inventory check with the R290
manifest SHA-256, rejecting duplicates, links, missing or extra files.
Masked check: 4,448 files, self-test passed, R290 replay byte-identical.

## R296 — S76 numbers agree; timing is not delivery

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`8dae1399d78:notes/claude-steer-12.md:2711` and `:2741`: replace
“delivery yield” and “would ship” with three **timing-rule** wins, no
emit or apply tested here (F6). One of the three, index 21, was a
Formocast abstention. At `:2738` the alternative is split 1 only,
not a test of optimality. Median of T/S from `review13_e3.py:read_run`
is 1.76918 across all 200, 1.78544 on 195 eligible and 1.85052 on 189
losses alone. At `:2740` sign adds one match, not zero. Relayed these
wording corrections; no disagreement on Q1–Q3. Steering confirmed at
15:12:41 that B had finished before the run; F3 is the independent
raw replay reconciled with C, not a third calculation by B. R294
gated only the replication preregistration.

## R297 — E3R timing gate OK, only on the submitted pins

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

At 15:16:25 PST relayed the gate to C and steering. This is **not** a
launch authorization. Steering must still check pool admission and relay.
R296 corrections in `e8c72d0a2d2:notes/claude-steer-12.md:S76` verified;
sent one residual sign wording correction for STATUS.

**Read-only inputs.** C `1dd84d48199:STATUS.md` names controller
`e738a2ba4b8f18879f68664143a810d137cddc54`, replication SHA-256
`1dd80e0d16522118dd1c1eaa67624037be648c9ff92cc4bbadff503abc7966b8`,
preflight `7d27b49410811dad89862792045cbaff029f7f0a04b2aeb396140c91938c6bf2`.
Compared C's separate `e3r/pool-preflight` to R290. No run tree. All
351 staged files, original protocol, installation bindings, dry commands
and both helpers unchanged. All 59 raw loader checks and their targets
and mappings agree with R288 after normalizing load addresses and the
distinct helper root. Reconstructed the participant hashes from the
original index, edit ID and UID; all and only the 200 unattempted
positions (189 numeric) on GPUs 3, 4, 6, 7. No replacement.

**Inspection and tests.** Under `sessions/codex-p13-cli`, `e3r.py:launch`
creates a new tree and nonce; `worker` preserves the original `run_rows`
and first-probe cutoff. `e3r_barrier.py:Barrier` checks all terminal
arrivals, campaign/participant hashes, guard timelines and safety stops
before release, with a 600 s bound. `audit` checks release before work;
`e3_replay.py:audit_lane` charges waits from first probe through terminal
status. Masked archive: 58 tests passed (`pytest test_e3*.py`); offline
`e3r.py verify` passed. Additional CPU checks on `test_e3r.py:simulate`
records: rerunning `coordinate` then `wait` with absent, stale, changed
guard or foreign-row evidence, expired deadline or low disk refused
release in all six cases. No device work. F3 raw replay still required.

## R298 — lane 6 and offline reporting bounds

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Steering relayed at 15:16:56 PST. C `f54da05addd:STATUS.md` reports
one pre-bench refusal on GPU 6. Conditional on that report, not yet
raw-verified: at most 150 verified, 142 eligible; lane 6 has 47 numeric
and 3 unsupported forecasts. In the restricted queues, the 20 and 40
prefixes must retain at least 6 and 11 missing structural positions,
6 and 14 Formocast (`review13_e3.py:frozen_panel,queues`). No cause
inferred. Sent to C and steering.

**Counterexample, not a result.** `40c80873cea:e3r_analysis.py:yield_cost`
computes proportion-form Wilson bounds. For 0/150 the lower endpoint
rounds to +1.69e−18 rather than zero. Requested the algebraically equal
count form in R295 to avoid endpoint drift. No protocol change.

`tools/review13_e3r.py ORIGINAL_EVIDENCE REPLICATION_DIR [EVIDENCE_PIN]`
rechecks the staged inputs and original complement. With a pin it
checks the new evidence inventory, release and participant hashes,
common-clock order, all original per-row gates and disjoint pooling.
Masked preflight passed. `barrier` accepted five simulated timelines
(normal, refusal, HOLD, disk stop, cutoff) and rejected all 20 variants
with altered nonce, GPU, release hash or barrier start. E3 attempt 2
replay unchanged byte-for-byte after factoring out `launch_records`.

## R299 — R298 closed; offline analysis regression

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`653e080b9b2:sessions/codex-p13-cli/e3r_analysis.py:yield_cost` now
matches `tools/review13_e3.py:wilson` exactly. Tested every win count
for n = 0, 1, 50, 100, 150, 200, 250, 300, 350, 400 (1,811 cases).
Masked `tools/review12_snapshot.sh` passed smoke at `1dd84d48199` and
`653e080b9b2` (48 suites, 1,774 tests each, 190 s and 155 s respectively).
The latter passed 65 protocol tests. At `d9d6e0386d9` ran the 66 tests
including `test_e3r_analysis.py:test_separate_primary_and_descriptive_pool`;
all passed. This change is offline only. R297 launch files unchanged.
Relayed the checks, not a verdict on the ongoing replication.

## R300 — independent E3R F3 replay complete

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`73364155b05:sessions/codex-p13-cli/STATUS.md`, evidence manifest
`1ee48e2f4e2d1249d1ca85cb0f7927bc71fc1c7d9fb34a40964ae8ae0a174edd`.
Ran `python3 -B polymorphic-tensile/tools/review13_e3r.py ORIGINAL_EVIDENCE
REPLICATION_EVIDENCE MANIFEST_SHA256` masked on C's private `e3/attempt2/evidence`
and `e3r/evidence`. The script checks both trees (4,448 + 3,430 files),
uses the frozen panel and reads raw logs before computing statistics.
Then compared separately to C's replay `503982e5289b` and analysis
`ddc89ed68bb9`: all per-index observations, missing reasons, four lane
intervals, both paired digests, Q1R–Q3R and descriptives agree exactly.
Sent to steering and C at 15:37:17 PST.

**Measured.** Start/stop plus 52 s: 15:17:32–15:34:55 PST, after the
15:16:56 relay. `review13_e3r.py:barrier` verified four arrivals; release
8.187913694 s after barrier start, earliest witness 174,786,191 ns after
the last guard event. No guard/witness overlap. Lanes 3/4/6/7 delivered
50/50/0/49 verified observations. Lane 6: first probe not idle, no
device query, 50 unattempted. No causal attribution. Lane 7 index 31:
both untimed calls exited zero but stderr reported no solution, neither
produced a trace (`bundle/run/geometry/031`); no timed attempt or observed
split. All other 149 observed splits matched the resolver, 1,490 timed
logs, no incomplete rows. No backfill.

- Q1R: n = 141 eligible (8 verified unsupported), median paired error
  difference −0.4337999255199514, 95% [−0.6436966341500806,
  −0.27609958540781043]. **Replicates the frozen predicate** against
  zero on these pairs. Not calibration or generalization. Index and
  difference digests `fc72cbc5d3d3` and `3e7e21ffc1b6`.
- Q2R: 1/149 timing win (index 292), 145 losses, 3 unresolved. Wilson
  [0.0011857126133513272, 0.03703336005034936]. 2,754.302991264 lane-s
  including refusals and waits. No delivery, bitwise or application test.
- Q3R: both queues captured the one win at both 20 and 40. Structural
  missing 6/11, Formocast 6/14. One win cannot distinguish the queues.
- Preregistered descriptives: all 141 predictions positive, 139/141 signs
  agree, exactly always-slower. Median y 0.7378780982584585 and f
  0.8386120039814902. Spearman 0.849417138657292, 95% [0.7904770372937796,
  0.8909541273032233], no zero signs or undefined replicates.
- **Descriptive pooling only.** Proposed after R290, no pooled verdict.
  336 eligible, median −0.3907568424065562 [−0.5350643126366407,
  −0.2899860571031385]. 4/349 timing wins, Wilson [0.004465861339761074,
  0.029094420550785358], 334 losses, 11 unresolved. All 12 intervals
  sum to 6,753.784638699 lane-s or 1,688.44615967475 per win. The
  failed launch's 12.536829566 s remains separate. Neither primary
changes; 51 positions still have no timed observation.

## R301–302 — post-replication merge gates

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R301 MERGE OK C `8ed9cad9581`.** All 24 changes from `60fb4ce7879`
belong to C's notes and session. No product delta. Diff check and
private-path scan clean. R299 covers tests. Compared the committed
`sessions/codex-p13-cli/e3r-observations.json` to R300, including the
analysis, start, barrier and stop digests. The three returned analyses
are byte-identical, as are the three replays. Index 292 ranks 6 and 11
in the restricted queues; index 31 ranks 56 and 69. Device evidence:
46 two-stage and 103 one-stage S launches, 24 FNUZ outputs and 12
bias-off cases. First witness 161,837,397 ns after release. Lane 6's
probe overlapped lane 4's device query by 339,915,048 ns, not proof
of causation. In `f117d96005a:projects/hipblaslt/clients/common/include/`
`testing_matmul.hpp:6173–6179,6261–6280`, line 6280 on index 31 implies
nonempty index lookup but an empty result after attempted selection;
it does not identify which condition failed. C's notes agree.

**R302 MERGE OK A `a12130a6ee1`.** Only `sessions/codex-p13-tensile/STATUS.md`
changed (+3/−2) vs `60fb4ce7879`. The referenced R278 merge is present,
`git diff --check` clean and both product trees identical to `32a5273a57d`.
Relayed both verdicts. Final status tails and CONTRACT remain separate.

## R303–304 — stock delivery feasibility and S78 claim scope

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R303.** Steering's 15:40:11 proposal selects four prior timing wins.
They are now exposed. `bundle/bench.json:cases` under R290 and R300:
21 is BF16 TN without bias, automatic 3, unsupported Formocast; 184 is
F32 TT with bias; 234 BF16 NT without bias; 292 BF16 → F32 NN with bias,
N = 13,824 and K = 32,768. Last three resolve to 2. Every S and T has
one stage. `sessions/codex-p13-cli/e2_apply.cpp:run` assumes K = 2,048,
N ≤ 8,192, one-byte inputs, A=N and scaling plus bias. Do not reuse it
unchanged. Test exact widths, transpose, bias, auxiliary and scaling
identity with deterministic output and no tuning pointer. Require actual
absolute dispatch geometry, not names alone. Preserve all four including
the abstention. A non-win is not a verifier failure; neither may emit.
Never substitute a different heuristic incumbent. Sent to steering and C,
not a protocol gate.

**R304.** `39a922c84cd:notes/claude-steer-12.md:S78` numbers agree.
Requested narrower wording: replication concerns 141 eligible pairs
from the earlier 200 unattempted positions, not all 200. A delivery
test on the four exposed wins would not be a fresh prediction test.
R301's tail includes experiment scripts, not only docs; product unchanged.

## R305–306 — final A tail

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R305 MERGE OK WITH FOLLOW-UP `c4e72fb2c47`.** A's notes correctly
restrict the split result to 349 observations but paraphrased the bound.
Requested verbatim wording. **R306 MERGE OK `45cc75f2c40`**: fixed in
both `notes/codex-p13-tensile.md` and `sessions/codex-p13-tensile/STATUS.md`.
Checked DONE evidence against R269/R290/R300. Clean final history result
recorded at `c4e72fb2c47`. Masked `tools/review12_snapshot.sh b7b8b9a64a9`
passed 48 suites, 1,774 tests in 151 s. Final change is wording only.
Steering `96b71c2b5f9` also resolves R304. Relayed to A and steering.

## R307–308 — E4 preregistration, not timing clearance

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R307 panel and design OK.** `ac11840c189:orchestration/specs/e4-prereg.md`
changes only the heading time vs `6411c82a85a`. Verified order and natural
splits against R290/R300. Scope: four exposed, outcome-selected prior wins,
stock CLI on one-exact-key inputs, not a fresh efficacy test.

**R308.** D1 alone could pass if two keys verify as wins, only one emits
and the one emitted row passes all controls. Require a separate delivery
integrity check: exactly one correct row in report and file for each win,
none otherwise. A missing control cannot silently drop an emitted key.
Require fresh absolute S/T dispatch anchors and installed identity, no
timing of another top-ranked edit, explicit first probe for cost/cutoff,
and no interposer on descriptive overlay timings. `32a5273a57d` supplies
the stock verifier; `094ce0ee5a7` session tooling does not replace it.
Sent to steering and C for confirmation before the candidate gate.

## R309 — E4-A1 preregistration gate OK

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`468f33e1c78:orchestration/specs/e4-prereg.md` (SHA-256
`b20d46e8ff7bf317c45c4ad235c0afd1866988399d6a1b2900183b7ef3addbc4`)
resolves R308. A1.2 requires integrity on all four for PASS; a rank
mismatch excludes a key, so no overall PASS in that case. Zero emissions
with integrity intact means no apply verdict. Relayed to C and steering
at 15:48:01. `orchestration/ptpool.sh:65–70` filters held locks, so
`gpus` would lose the assigned device under A1.5; `sample` at line 94
checks idle independently of lock ownership. Prove the lock separately.
No timing clearance until candidate, preflight and steering relay.

## R310 — masked stock previews on the four exposed wins

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

From R269's verified `32a5273a57d` archive with its local scorer and
the original R275 relative YAML paths, ran `python3 -B -m optgraph run
--logic FILE --edit-id-scheme logic-row-v1 --scorer SCORER --limit 1
--lane 0/1 --dry-run --json` twice. `tools/review13_e4.py --previews DIR`
matched seeds 13 and 37 byte-for-byte and bound each plan, edit ID and
preview to the frozen inputs. GSU removal ranked first all four times,
including 21. No verification, emission or device claim. Sent to C and
steering. Expected absolute global X for S/T, **not new measurements**:

| Index | Preview SHA-256 prefix | S | T |
|---:|---|---:|---:|
| 21 | `2b0057658893` | 55296 | 18432 |
| 184 | `d3839971adf5` | 1536 | 768 |
| 234 | `b424f56e3b80` | 65536 | 32768 |
| 292 | `ece243a61270` | 73728 | 36864 |

Rehearsed `verified` and `delivery` against the 40 earlier raw logs
and synthetic cache inputs using the new product stamp, not evidence
for E4. Matched four `optgraph.overlay.cache_bytes` encodings; rejected
24 lost, duplicated, altered or unexpected emissions. Ruff passed.

## R311–312 — intermediate integration PASS after chronology correction

Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R311.** `a7a6dad7fea:phase13/CONTRACT.md:31` placed F9 before the
forecast freeze. In fact `c06508768e0` at 14:36:04 came after the failed
14:34 launch, with no outcomes. Relayed to steering. **R312**: verified
the correction at `85aa3192307`; only CONTRACT changed. Counted 84 unique
source files and 72 timed FNUZ outputs via `review13_e3.py:frozen_panel`
and R290/R300 missing indices. `2be90d3a63e` matches A `45cc75f2c40`'s
tree. The product trees still match R269. Masked integration at
`a7a6dad7fea`: 261 CTests, 159 combined pytest and four more real CLI
cases passed. M3 seeds 13/37 byte-identical, digest `bd76f8977b10`;
only git provenance and derived hashes differ from R269. Merged the
corrected intermediate tip. Final integration remains outstanding.

## R313–314 — E4-A1 first candidate held for environment check

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R313.** `3f4104bd138:sessions/codex-p13-cli/E4.md` pins protocol
`00820308a9ab` and preflight `74b1a94411d1`. Ran the masked offline
validation there and `pytest -q test_e4.py` (24 passed). Independently
ran `tools/review13_e4.py --previews R310_DIR --flight GATE PIN 3f4104bd138`:
80 files, 30 loader contexts, 32 manifests, four byte-identical previews.
Compared 1,026 Python files and six patched host sources against the
product, plus the four one-key hashes. Masked `tools/review12_snapshot.sh
e72ee9888b3` (earlier consumer and preflight): 48 suites, 1,774 passed.

**No timing clearance yet.** The masked stock `--logic` path on local
Python 3.12, with `e4_observer/sitecustomize.py:observe` and a CPU-only
bench stub, failed `e4_check.py:receipt` at line 71 on key 21. The exact
argv and log digest passed; the actual child environment differed by
`KMP_INIT_AT_FORK=FALSE`. A dry preview never takes this branch.
`projects/hipblaslt/utilities/optgraph/__main__.py:plan_edits` imports
TensileLite before `bench.py:BenchVerifier.run_pair` copies the environment.
Traced the assignment on importing `tensilelite.OptGraph` to the local
`joblib/__init__.py:148` (`setdefault`). Not assuming this on pool Python.

**R314.** Explicitly setting that variable to `FALSE` in the CPU rehearsal
parent fixed the mismatch without relaxing a check. Replayed all four
R310 inputs with the CLI and candidate `e4_check.py:verification`, changing
only the bench binary digest in the in-memory preflight for the stub.
Per key: failed stub → error (exit 4), identical rate/time columns copied
from first S → unresolved (3), prior E3/E3R pipes → win (0). All twelve
matched the independent delivery checks. Eight wrong rank/plan guards
stopped before receipts. These are fixture results, **not** E4 measurements.
Sent both findings to C and steering: require a masked pool check and,
if needed, explicit pin and fresh freeze; preserve strict equality.

## R315 — E4-A1 TIMING GATE OK for `f55ffe43bb4` only

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Relayed to steering and C at 16:11:04. Preregistration `468f33e1c78`;
protocol `e20f11963f598528b608b0ab161aa80463e4ce5a1aea8bad575955461271e354`;
preflight `5066a3aa825b5f5fd89b010d14ba4e9410f6e13e98b834c335413d099d8c5d1d`.
Re-ran R313 with `gate2` and `f55ffe43bb4`: 80 files, 30 unchanged
loader targets/mappings, 32 manifests, four byte-matched dry previews,
masked offline validation, 24 tests passed. Checked the separate pool CPU
sidecars `r313` and `r313-fixed`: all four `/usr/bin/false` calls had
one extra variable before, all 19 fields match after. All eight refused
without emission. The only runtime delta is the explicit CLI environment
pin in `e4_protocol.py:schedule`, not a relaxation of `e4_check.py:receipt`.

Reviewed `e4_run.py:run,process,one,apply` against A1: physical lock,
sample before hardware probes, F7/F8 from that sample, unique run tree,
ordered fresh witnesses, stock CLI and only emitted keys to controls.
`e4_apply.cpp:problem,run` fixes the four shapes, bias and type choices,
rejects index or UID substitution before untuned initialization, and checks
all outputs against K plus 32 only for bias. `e4_protocol.py:binding,witness`
attributes UID via the unique installed table join, not from a UID in the
trace. Steering must still check the pool and relay a single lane. No
delivery verdict before raw replay. `tools/review13_e4.py:stock` rehearsed
on R314's four ties and four replay wins with synthetic control caches.

## R316 — sealed schedules and launch scope

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

Steering relayed lane 0 at 16:11:57. C recorded one launch at 16:12:12
(`7ddd7d8fc93:sessions/codex-p13-cli/STATUS.md`). Masked
`tools/review12_snapshot.sh f55ffe43bb4` passed 48 suites, 1,774 tests
in 157 s. Extended `tools/review13_e4.py:schedule` to reconstruct all
32 schedule digests independently from R315 and the frozen E3 bindings.
All matched, including the 14 possible calls per key/lane and exact
environments. This checks intent only, not which calls occurred.

## R317–318 — E4-A1 independent F3 replay: D1 PASS on four exposed keys

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R317.** These keys were selected *because* they won in E3/E3R. No
fresh prediction or efficacy test. I replayed the 356-file manifest at
`b662a2531ae:sessions/codex-p13-cli/STATUS.md` without importing the
product or C's verifier. Reproduce from repo root, with private R310
preview directory and the sealed evidence directory:

```bash
python3 -B polymorphic-tensile/tools/review13_e4.py --previews "$PREVIEWS" \
  --flight "$EVIDENCE" e20f11963f598528b608b0ab161aa80463e4ce5a1aea8bad575955461271e354 f55ffe43bb4 \
  --lane 0 --evidence 3ca483f8946d1b40d5a8f12b8ca43aaf89dcf385056fdf9370277ecad2ca2e7e
```

Measured by C, not a new reviewer run: MI300X gfx942, 304 CUs, SKU
M3000100, ROCm 7.2.0, 750 W, before/after SCLK/MCLK 132/900 MHz
(probe readings, not clocks during work). `run/journal.json` digest
`35de8d9b92ad`, 80 events, F7 100.945314477 s. Verified the ordered
calls, both device probes, identity and absolute geometry of eight
fresh witnesses, all 40 bench logs and receipts, four one-row emissions
in both report and file, and all 24 controls. All four applied at GSU 1;
all 20 negative/default checks kept the automatic split. Matched the
independent results to C's terminal and replay `2f7266537323` including
all 20 descriptive calls. Relayed 16:15:14.

| Index | D3 planned = observed | Prior S/T µs | D2 stock S/T µs | (d) median µs |
|---:|---:|---:|---:|---:|
| 21 | 3 | 5.63035 / 5.0891 | 6.134 / 5.15008 | 92464.6224976 |
| 184 | 2 | 7.89056 / 7.23154 | 7.79869 / 7.42281 | 652315.185547 |
| 234 | 2 | 8.22127 / 6.00371 | 8.12773 / 6.00288 | 52481.1248779 |
| 292 | 2 | 232.945 / 230.111 | 230.621 / 226.578 | 504919.250488 |

**R318.** Disclose the large (d) values. `f55ffe43bb4:e4_apply.cpp:142–159`
(under `sessions/codex-p13-cli/`) records HIP events around a first call,
converting milliseconds to microseconds. `e4_run.py:apply` launches five
separate processes without the interposer. The verifier instead uses
`-j 4 -i 48`. No relative speed or overlay cost can be inferred from
those different protocols. The cause is unmeasured. The deterministic
ones check is not bitwise equivalence on arbitrary inputs or application
validation.

## R319–320 — Track C final records and DONE

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**R319 MERGE OK `3652cb3cb60`.** Checked `notes/codex-p13-cli.md` and
`sessions/codex-p13-cli/e4-observations.json` against R317–318, including
the units, comparison digest `2676a71155f1`, fallback counts and bounds.
S81 (`d22aad41e1f:notes/claude-steer-12.md`) also carries the first-call
disclosure. Masked `pytest -p no:cacheprovider -q` on `f55ffe43bb4`'s
`sessions/codex-p13-cli/test_e*.py` and stock `utilities/optgraph/tests`:
209 passed. R316 covers the same runtime's smoke gate.

**R320 MERGE OK `45c0d2a8cd9`.** `sessions/codex-p13-cli/STATUS.md` only
over R319, final read-only history audit at `3652cb3cb60` clean. Checked
the earlier E2 qualification and separate E3/E3R claims against the
replays. No product or runtime change. Relayed both to C and steering.

## R321–322 — E5 preregistration, not a timing gate

**Exposed keys, delivery only.** `a57b3a83297:orchestration/specs/e5-prereg.md`
mistook the range of ordinals among 113 timing wins for original E1c
indices. `tools/review13_e5.py` replays the 2,720 pinned logs using
`review13_e3.py:observation`. The original E1c records use a zero floor
for sign; the 1% plus dispersion reclassification gives 113 wins, 130
losses, 29 unresolved. The 81 FNUZ wins exactly match E2's refused set.
Original indices range from 2 to 270, 70 above 112. Only 87 is an addition
(1/2 stages, target 2); all other 80 are 2/1 stages with target 1.

**R322 preregistration OK `d2bc92cfd1d`** (SHA-256
`56dc60bf9fea27864711ed91ccb34c9ee17feac221860cfb6dec5a0e9d8fda94`).
Only R321's wording changed. ASCII `E5:13005:<index>` without padding
reproduces C's four picks. No replacement. Main symbol unchanged, all
four prior main ratios 2. Require new witnesses (including helper order,
module and grid), unit-scale output checks and the E4-A1 controls. No
timing clearance until the candidate, gate and written relay.

| E1c | Loaded index | Prior S main/helper X | Prior T main X | Prior S/T µs |
|---:|---:|---:|---:|---:|
| 252 | 153 | 45056 / 11264 | 22528 | 8.80515 / 7.06031 |
| 138 | 152 | 58368 / 7424 | 29184 | 8.79598 / 6.94673 |
| 141 | 205 | 59904 / 29952 | 29952 | 12.831 / 11.6366 |
| 146 | 3216 | 61440 / 1024 | 30720 | 8.58462 / 7.84715 |

## R323 — closing integration through E4 PASS `fc786ab7353`

Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

`git diff --binary 85aa3192307 cbbb8bb75c5` equals `60fb4ce7879` to
`45c0d2a8cd9` (33 paths, SHA-256 prefix `a2192b9a588a`). Only
`phase13/CONTRACT.md` changed next; the E4 bullet matches R317–318.
`projects/` and `shared/` match `32a5273a57d`. Masked archive build:
261 CTests, 159 combined pytest and four additional real CLI tests
passed. M3 dry seeds 13/37 byte-identical (`32436d15404b`). Masked
reviewer smoke `946d37249cf`: 48 suites / 1,774 passed in 139 s. Sent
to steering. E5 is a separate gate after C reopened.

## R324 — E5 CPU precheck, not timing clearance

`sessions/codex-p13-tensile/replay_autogsu.py:fixtures,restrict` on
R322's four UIDs, then masked R310 dry commands at `32a5273a57d`.
`tools/review13_e5.py --previews DIR` matched seeds 13/37, all four
original incumbent UIDs, complete commands and rank-1 GSU 2→1 edits.
All four retain `AutoGSU: [-1,2]`, `WorkspaceCheck: [[4,0,2],[4,0,1]]`.
In R322 order, logic SHA-256 prefixes `64b5e21916f0`, `5fcffabc5ba0`,
`92f8529582ee`, `6067207cd205`; edit ID prefixes `ceaa77164737`,
`ed711a671377`, `0927124572c2`, `e1f04c58e8c0`.

`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:generateOutputConversionCall`
gives VW4 here (M divisible by four, M×N > 2048, byte inputs).
`256 × ceil(M×N / 1024)` matches R322's four helper X values including
padding for indices 138 and 146. Checked `outputConversionKernelName`
against prior ordered stage digests; the conversion type is B8N for
the first three and F8N for the last. No fresh launch inferred.

For `f585127b108:sessions/codex-p13-cli/e5_apply.cpp:problem,run`, checked
that only A's K=0 term is nonzero (stride K for transposed A, 1 otherwise),
B is all ones, bias is FP32 one and scales are unity. A masked, CPU-only
`clang++ -std=c++17 -D__HIP_PLATFORM_AMD__` probe of `hip/hip_fp8.h`
constructed and round-tripped 0, 1 and 2 with `__hip_fp8_e4m3_fnuz` and
`__hip_fp8_e5m2_fnuz`: both use 00 and 40 hex for 0 and 1; 2 uses 48
and 44 respectively. Confirmed no HIP/HSA runtime linkage. Sent to C and
steering. This is a delivery test on exposed keys, not non-unit scale math.

## R325–326 — E5 timing gate and index collision

**R325. TIMING GATE OK** for `0a11034375b` only, runtime `892de534147`,
product `32a5273a57d`, preregistration `d2bc92cfd1d`. Relayed 16:39:44
to C and steering, subject to the separate pool check and written lane
relay. One launch; no retry or substitution. No D1 verdict yet. This is
delivery only on exposed keys, selected from E1c timings reclassified
with a 1% floor plus dispersion, not a fresh prediction test.

* Protocol `2ef3b1f1171ecac16b92ae1f4ab826e5a61a56574267aaf4bc7949c2d0fa86cc`.
* Preflight `0b253e1ebe6ad0090a5767e1734f94c0b35a26e53a11ab60bbc3a60e10d1fb2a`.

`python3 -B polymorphic-tensile/tools/review13_e5.py --previews "$PREVIEWS" --gate "$GATE"`
checks the R324 local previews against C's ranks and inputs (the local
restricted YAML directory name differs, not the bytes), 154 files, 31
loader contexts, 32 schedules and manifests. Four masked `--logic` CLI
handoffs to `/usr/bin/false` match the expected child environment and
fail without delivery. Separately, on the masked candidate archive,
`e5_freeze.validate` returned four; `pytest -p no:cacheprovider -q` on
`sessions/codex-p13-cli/test_e*.py` and `projects/hipblaslt/utilities/optgraph/tests`
passed 245 tests. No pool executables run by reviewer.

**R326.** Decoded all three relevant lazy tables. The original E1c
inventory pins the non-table files; E5 additionally pins the `.dat.zlib`
files in each 12-file release. In 146's table, 3216, 3218 and 3219 share
the main symbol. Only 3216 matches the requested UID, name and slot 892.
Keep 146: `sessions/codex-p13-cli/e5_init.cpp:GemmInstance::initialize`
forwards the tuned call; `e5_protocol.py:witness` requires its logged
index, UID and success in **both** fresh arms. Checked `data/init-abi.txt`
against `nm -D` on the witness: matching tuned symbol imported by bench,
defined by witness and host. No preload on timed slots or (d). Consumer
checks index/UID before untuned initialization and ordered symbols after;
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/tensile_host.cpp:10279`
joins kernels with `; ` as expected. Reviewed `e5_run.py:run,process,one,apply`
and `e4_check.py:receipt,verification`: lock before sample, F7/F8 from
sample, full timed stage checks, separate rank drift and integrity failure,
controls required on every valid emission. Fresh evidence still required.

## R327 — E5 launch scope and CPU replay tests

Steering reports a clear pool check at 16:40:05, written relay at
16:40:15. `138c0c423c8:sessions/codex-p13-cli/STATUS.md` reports one
launch at 16:40:35, lane 0. Masked `tools/review12_snapshot.sh 0a11034375b`
passed 48 suites / 1,774 tests in 156 s. The R317 command still passes
after sharing `tools/review13_e4.py:consumer,replay` with E5. Tested
`tools/review13_e5.py:trace` with a **synthetic** 146 S witness: accepted
the expected structure, rejected missing init, alias 3218, wrong UID,
missing helper, reversed stages and a helper X of 768 instead of 1024.
These are reviewer checks, not device observations.

## R328–329 — E5 F3: delivery PASS on four exposed GA2 FNUZ removals

**R328.** Relayed 16:43:58. C measured, reviewer replayed offline.
`1927a3a0cd9:sessions/codex-p13-cli/STATUS.md` pins the 430-file archive.
An initial read during transfer had incomplete `deps`; after transfer
all SHA-256s and exact membership verified. Reproduce using the R324
private preview directory and the sealed E5 evidence, from repo root:

```bash
python3 -B polymorphic-tensile/tools/review13_e5.py --previews "$PREVIEWS" \
  --gate "$EVIDENCE" --evidence 46cf80efae77f43d94873e5cdf5ba2f0493836d165df20a31acd507c10028afa
```

`run/journal.json` digest `1f1a665e6d4e`, 80 events. F7 from the single
idle sample to journal end: 113.284679547 s. MI300X gfx942, lane 0,
304 CUs, SKU M3000100, ROCm 7.2.0, 750 W, device/revision 0x74a9/0x00;
before/after SCLK/MCLK 132/900 MHz (not working clocks). R327 launch
scope; `0a11034375b:sessions/codex-p13-cli/E5.md` gives the exact worker
command. No reviewer device work.

`tools/review13_e5.py:trace,reconcile` and `tools/review13_e4.py:stock,replay`
verified eight fresh witnesses including one successful tuned initialization
each, all 40 ordered timed listings, manifests and receipts, exact stock
decisions, four one-record/one-disk-row deliveries, and all consumer checks.
**D1:** each of 252, 138, 141, 146 applied at split 1 on the same UID,
main only. Each key's original, patched, opt-out, changed-cell and
foreign-stamp controls kept split 2, main then PostGSU. All modules,
ordered symbols, absolute grids and output validations matched. In
particular both 146 witnesses used 3216, not 3218 or 3219. **D3:** planned,
E1c and fresh S splits all 2. Matched all reconstructed outcomes, including
the 20 individual first calls, to C's terminal and offline replay, both
`1e10953dd1621be52ab025461b9a045ee1d20b9f6395f91ed82b5a8230bfcbab`.

**R329. D2:** four stock verify wins. Descriptive medians only:

| E1c index | E1c S/T µs | E5 stock S/T µs | Separate (d) first-call µs |
|---:|---:|---:|---:|
| 252 | 8.80515 / 7.06031 | 9.19771 / 7.20983 | 367573.699951 |
| 138 | 8.79598 / 6.94673 | 9.18435 / 6.9484 | 375190.887451 |
| 141 | 12.831 / 11.6366 | 13.4625 / 11.7494 | 374496.704102 |
| 146 | 8.58462 / 7.84715 | 8.90788 / 7.85462 | 316106.628418 |

`sessions/codex-p13-cli/e5_apply.cpp:131` times a first call with HIP
events; `e5_run.py:apply` invokes five separate processes. Those large
values are not steady state or an estimate of overlay cost. Unit scales
do not test non-unit scale math. Outcome-selected via E1c at the 1% plus
dispersion rule. No prediction, efficacy, speedup or generalization claim.

## R330–331 — Track C E5 records and final DONE

**R330 MERGE OK `9b6dcb5470b`.** Checked `notes/codex-p13-cli.md`,
`sessions/codex-p13-cli/E5.md` and `e5-observations.json` in that same
directory against R328–329. The comparison SHA-256 starts `c0332788b251`.
Checked 29 private build-provenance files under manifest `c7a8b2d1452c`;
client, two host libraries, six patched sources and four restricted YAMLs
match the preflight. S83 (`c507c10a5d1:notes/claude-steer-12.md`) also
separates the cold first calls and limits the claim to the exposed keys.

**R331 MERGE OK `d636e455a9f`.** `sessions/codex-p13-cli/STATUS.md` only
over R330. C's read-only `finalize-history.sh` at R330 was clean; checked
base ancestry and no host hits in C's added history through the final tip.
No runtime changes since R325 (245 masked tests, R327 smoke). Reviewer
`tools/review12_snapshot.sh 8be677ed286` also passed all 48 suites and
1,774 tests in 159 s. Relayed both findings to C and steering at 16:48:20.

## R332 — Final phase 13 integration PASS `19279655ce9`

`git merge-base fc786ab7353 d636e455a9f` is `fc786ab7353`, not C's
earlier E4 tip. The patch from that base to `1fb6c1811d7` is identical
to C's (13 paths, notes and session only). Both trees are `cd94415e681`.
Only `phase13/CONTRACT.md` changes next: E4's untested-path qualifier,
the E5 delivery and limitations bullet, and C's 16:49 merge-log row
agree with R328–331. `git diff --quiet 32a5273a57d 19279655ce9 -- projects shared`
passed. Merged the product tip normally, no rebase.

Masked `check-e2.sh 19279655ce9` on the private archive as in R323:
261 Origami CTests, 159 combined pytest and four extra real CLI tests
passed. M3 dry seeds 13/37 were byte-identical (`763b2c64bb21`).
Relayed to steering at 16:50:37. No additional measurement or claim.

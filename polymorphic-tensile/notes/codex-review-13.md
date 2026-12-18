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

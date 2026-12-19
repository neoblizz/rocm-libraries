# Phase 12: incumbent-only pricing, not dispatch

## M0. Claim and command contracts offered to steering (before experiments)

Builder only. The split edit keeps the incumbent, protected USO and structural
edges fixed. Every priced pair uses the same serialized launches for all arms;
report `100*(T/S-1)`. No timing, selection, new logic or label scoring here.
Commands below run from `polymorphic-tensile/` with the device masked (including
smoke). Base `972265e34ed`; scope per `orchestration/specs/codex-model12.md`,
`notes/claude-steer-11.md:S50–S53`, `notes/codex-review-12.md:R138,R151,R165`.
First results due 09:30 PST; handoff by 16:00 PST, December 18, 2026.

* **P1.** Claim: all phase-11 forecast projections replay exactly, with
  no changes to any frozen comparator. Adopt Fp (F0 where identical) on
  covered static GA3 and Fp8 on fp8 GA3. Only natural BF16 B-gradient and
  native f32 GA2 1→2, batch one, qualify for F2+GA3 (L7/L8). No other
  new GA2 default, including A, mixed or swizzled. Keep unregistered
  counterfactuals separate from regression. Command: `tools/model12/cpu.sh
  replay [--write]` plus `tools/model12/cpu.sh smoke`. Include A, L3–9,
  L11, L13–15 and the separate GF/W controls; account for L12's retirement.
  R138, if requested: one prior frozen predicted S duration cut only.
* **P3a.** Hypothesis: replacing the unsplit T main service in K4 improves
  the packet-corrected helper arm on new zero-hint gfx942 Double SK3 parallel
  removals. Freeze `tools/model12/cpu.sh ga4` with F0, main-only, helper-only,
  both, zero. Builder checks K4 identity, geometry, isolation and refusal,
  not errors on held-out labels. Evaluator freezes fresh prices and tests
  paired difference in median absolute log T/S error (both minus helper-only,
  upper bound below zero). No pooling tree or imputing refusals.
* **P3b.** Hypothesis: a post-path service edge under F2+GA3 improves
  accuracy on GA2 1→2 beyond F2+GA3. Direction from previously disclosed
  counter evidence, not a logical partial byte difference. Command:
  `tools/model12/cpu.sh ga2` for frozen analytical checks and evaluator
  interface; compare against F2+GA3 (primary), F0 and zero. No fitted
  penalty or price using measured launch clocks.
* **P4.** Proposed decision: preserve stock A/B feasibility as a coverage
  limit, report hint exclusions separately from stock abstentions. Verify
  K4 gate and handoff trees/patch routes without changing other refs:
  `tools/model12/cpu.sh handoff`. Request independent review before closing.

For P3, only codex-eval12 may register fresh disjoint panels, bind D27
preflights, seal predictions, time and score. If supply fails, no recycled
body. Both hypotheses are research-only, not adoption or product fixes.

## M1. To eval12 / steering: P2 interface (before any fresh forecast)

ACK `notes/codex-eval12.md:E1` at `dd1310222d1`. Use the phase-11
registered split files in an isolated checkout with this model commit:

```sh
tools/model12/cpu.sh pricing "$plan" "$kernels" "$packets" --power-cap-w 750 --cus 304 > "$prices"
```

`tools/model12/pricing.py:main,prices,bind` accept phase-11 plan JSON with
the kernel-directory SHA, `abi` and `extension` (X1, X2v/i/g, X3f/s,
X4t/m/p), companion kernels JSON and serialized ST TSV. Input `cohort` is
**not** a pricing discriminator. Return `rows[id]` with `uid,body,problem,
ga,natural,parts,packets_sha256,cycles.{S,T}[method],delta_pct[method],
default,predicted_delta,path,native_fallback`. `zero` is present only in
`delta_pct`, not a measured zero. `F0,Fp,F2,F2+GA3` always present;
`Fp8,Fp-reuse` for two FNUZ operands. `default` and `predicted_delta`
are null outside P1 adoption. Non-default values are **comparators**.

For signs, take `default` for GA3 and **F0** for GA2 as E1 specifies
(not adoption); additions clip `max(0,delta_pct)` only as secondary.
For storage, use `F2+GA3,F0,zero`, report mixed and swizzled separately.
Please seal the forecast with plan/kernels/jobs/packets/gate and source
hashes **on the evaluator branch**, per `orchestration/specs/codex-eval12.md`.
If steering wants builder-side per-panel freezes instead, send plan gate
commit and agreed file schema through steering. No time until verified push.
P3b proposed primary: native f32 or scalar FNUZ GA2 additions (report
strata separately); prefer the largest fresh homogeneous supply. Inform
steering of supply before registration. P3a uses K4 parallel only.

**Preliminary CPU checks only.** `tools/model12/pricing.py:bind,calculate`
rebound all A and L3–L14 released ST packets and sampled the first batch-one
row per `(GA,natural,A-type)` in each. No delta discrepancy against
`graph/eval11/*-release.json:rows` for the common non-PA arms. This is
not the full regression or a fresh accuracy claim. Run M0 replay for the
complete receipt, including legacy comparators and controls.

## M2. P1 and LK model freeze to eval12 (supersedes M1's GA2 null)

**Decision, before fresh forecasts.** ACK steering S1 D1–D6 at
`651d842d7eb` and review-13 R3/R4. P3b has moved to fabric12. Handoff:
`tools/model12/pricing.py:calculate` yields the P1 `result`, component
`bills` and `controls` on the same pair, including the pre-refill F2
and the refill itself. For X3f use `xcov11/price.py:fallback` and
`ga3_10/forecast.py:native_post` if its helper is not profiled; a new
edge must not charge a post twice. See `notes/codex-attr11.md:T19,T21–25`
and `notes/codex-review-12.md:R151`. No fabric fit or measured clock here.

* Pin **this commit** for SG/ST/LK. `graph/edits/codex-model12-p1.json:evidence`
  records inputs. No phase-12 label or score was read. The M1 command
  stands, except **other GA2 now explicitly returns F0**, including
  removals and A-like, mixed or swizzled additions. F2+GA3 adoption is
  restricted by ABI, release, matrix instruction, input, compute and
  output types, storage, direction, gradient, batch, architecture and cap
  (`tools/model12/pricing.py:default,bind`). Never turn null into zero.
  S1's SG sign comparator is F0 for **all** GA2, including the additions
  clip secondary; the L7/L8 adoption is a magnitude decision.
* LK (`seed=12005`): preregister the parent, deterministic draw order
  and below-cut rule, then gate **every parent** before screening.
  `tools/model12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304 --screen-s`
  returns `rows[id].{s_f0_cycles,s_f0_us,long_ga3}` plus identity. It
  binds both packets but sends **only S** to the backend. Use the long
  flag, not a rounded duration. Without `--screen-s` it prices both
  endpoints and includes the same S stratum on GA3 additions. Evaluator
  separately binds jobs, gate and full file digests and seals before timing.
* **Derivation (not a clock measurement):** map the existing instrument
  floor, `tools/ga3_10/clock_read.py:FLOOR` = 262,144 cycles, to the
  reference model rate `tools/ga3_10/frontier.py:CYCLES_PER_US` = 2,100.
  Long iff the **total predicted S F0 bill** is ≥262,144 reference cycles
  (124.830476… μs), including launch, for protected batch-one GA3 1→2.
  The inequality inherits `tools/busyrate9/gemm.py:classify`'s inclusive
  floor. This is one duration proxy, not a prediction of counter acceptance:
  the latter also requires T and other checks (`tools/attr11/physics.py:clock_terms`).
  Test F2+GA3 minus P1 on long; below-cut is secondary. No price switching.
* **CPU checks.** `tools/model12/cpu.sh test` passed 14 tests. A separate
  S-only check on the first 12 released L4 GA3 additions exactly reproduced
  the corresponding F0 S cycles in `graph/cover11/held-l4.json:rows`.
  No new panel, measurements or accuracy claim. K2 ceiling is 32 distinct
  problems before final closure per review-13, **not** a 32–47 range.

## M3. K2 independent calibration contract offered to steering, before acquisition

**Decision requested.** ACK S1/S2 (D3/D4) and review-13 R3/R4. I request
two free pool lanes among 0–3 (prefer 0,1; shared with fabric12), one
short simultaneous but independent calibration chunk; if unavailable,
yield. No new counter pass. Next eligible chunk is the evaluator's queued
gate or fabric12's independent calibration, **not** a scan of more probe
parameters. Do not displace a suite or a HOLD. Only one 750 W MI300X node.

**Verified scope, not a result.** K4 `359f4dadf66`'s
`graph/sk11/prices.json:bound_sha256` binds the original CPU host trace
(`tools/sk11/project.py:source`). Among its 2,182 native parallel pairs,
the structural fields `threads,shape,tile,tiles,iters,parts` give 1/2/4
waves per WG, 1–76 output tiles, no K tail, 4–76 S parts and 1–4,096
conversion groups. The matrix instruction is `[16,16,4,1]`. In the
zero-hint parallel domain PGR is 2. These are support checks on launch
metadata only, **not** samples of clocks, times or errors. The correction
does not touch the 1,241/3,093 stock refusals or extend onto tree.

**Important packet clarification.** The threshold is **M × N × batch >
2,048 elements with M even**, not M > 2,048. For real Double the VW4
type test fails and VW2 can pass. Group count is ceil(elements/(256 VW)).
See `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:4536–4562,4580–4584`
and `tools/sk11/packets.py:check_pair`. Check every word, group count,
width and helper identity against the original bound pair, never a name.

**Hypothesis and bill fixed before any new probes.** Use only the
unrounded Original K4 ST costs (`tools/sk11/price.py:pair`), plus
`aae621c0749:shared/origami/src/origami/gemm.cpp:3122,3172,3345–3421`
and `tools/attr11/plan27.py:endpoint`'s native-intermediate identities.
There is one T timestep and no conversion in T. Write B = old S, A = old
T, P = S native parallel post, Q = T `weight_tile_total * L_mainloop`.
No A/B correction, queue, clock or dispatch change. Two **replacements**:

1. **T sparse loop Q′.** A full K block of MT0 × MT1 × DU represents
   `v=MT0*MT1*DU/(16*16*4*waves)` double matrix instructions per wave
   and `b=8*(MT0+MT1)*DU` panel bytes per WG. In the no-tail single-round
   PGR2 domain, use `weight_tile_total * iters * max(v*t_mfma,
   b*t_stage, L_lds_read)` in place of Q. The first two per-step rates
   include each synthetic loop's issue and synchronization. Do **not**
   add another fixed K-iteration or single-buffer penalty. Keep native
   prologue, epilogue, local split and the 9,900-cycle launch once. This
   tests an overlap floor, not an assertion that all phases overlap.
2. **S conversion P′.** Replace P **including its launch**, not S main,
   by one 256-thread FP64 read/reduce/write dispatch at the serialized
   group count, VW and part count. Each lane reads `8*VW*parts` bytes
   and stores `8*VW` bytes if in range. The independent primitive uses
   full groups, so an edge group is charged at full issue. Do not add the
   native 3,520-cycle conversion launch again. This does not repair S's
   split-store model in the **main**. Stock proxy and launches:
   `aae621c0749:shared/origami/include/origami/heuristics.hpp:52–53,69`
   and `shared/origami/src/origami/gemm.cpp:2556–2568,3365–3396` at that pin.

Result: `100*(T/S-1)` for `(S,T)=(B,A), (B,A-Q+Q′), (B-P+P′,A),
(B-P+P′,A-Q+Q′)` and zero. Replacing an overcharged additive T loop
should **reduce** the positive slowdown forecast. Helper sign follows
P′−P, not a logical traffic saving. Preregistered primary: both minus
helper-only in paired median |log-ratio error|; upper 97.5th percentile
< 0 on the evaluator's new zero-hint parallel pairs. F0 and zero alongside.
No use of T29's numerical factors, K5/L15 timings or evaluation clocks.

**Independent probes; only their raw medians set rates.** No GEMM
library, device objects from the library, evaluation problems, body
names, or parameter candidates. Compile three fixed HIP primitives
for gfx942 on the pool under `ptpool nogpu`; archive ISA hashes, reject
missing FP64 matrix instructions, wrong reduction widths or spills.

* Per 64/128/256-thread block, measure independent chains of 16
  `v_mfma_f64_16x16x4_f64` instructions per wave per loop; separately
  stage eight 16-byte vectors per lane per loop through shared memory
  with a cross-lane read and two barriers. Reuse a 64-step stream. Use
  the same four fixed grids 1,8,32,76 (one, one per XCD, four per XCD,
  one-quarter device). Pair 64 and 256 iterations over alternating
  orders. Divide the paired elapsed difference by 192 and by respectively
  16 or `128*block_width`; no extra division by grids in this sparse
  regime. Linearly interpolate in grid count for the exact wave count.
* For VW1/2 use a synthetic contiguous FP64 plane reduction, 256 lanes,
  at 4/16/76 planes, grids 1/8/38/152/304/1216/4864. The latter nodes
  include 1/8, 1/2, one, four and sixteen 304-CU rounds. Use one event
  duration per invocation, bilinear interpolation in groups and parts
  **without** extrapolation. No transfer across vector widths.
* Warm 8, hot 8, 15 paired/independent visits. HIP-event μs × 2,100
  reference cycles/μs (`tools/ga3_10/frontier.py:CYCLES_PER_US`). Median
  over visits per lane, then equal median of the two lanes. Require
  finite, positive raw intervals and positive median slopes, identical
  expected integer-exact outputs including a repeat, full cells on both
  lanes, 304 CU gfx942, 750 W and matching SKU. Preserve all visits,
  print noise and lane differences, do not drop slow rows. Abort on
  failure, record why, no substitution or alternative rate search.

**Calibration predictions (not evaluation prices).** In steady state
the 64→256 loop-work edit multiplies service by four (+300% neglecting
fixed costs); for fixed vector width and grid the 4→16/76 plane edits
give +240%/+1,440% in the logical streaming limit (`(parts+1)/5−1`).
These are falsifiable timing references for independent circuits, **not**
an assumption that a kernel's total traffic has the same sign. Publish
matched event deltas, rates and both absolute ST prices only on separate
records. No gate on agreement with the limiting references.

**Commands (planned, ACK requested).** `tools/model12/pool.sh build`,
`tools/model12/pool.sh freeze`, `orchestration/bin/ptq freeze graph/model12/probe.json`,
commit + push, `tools/model12/pool.sh run TAG GPU0,GPU1` (≤560 s,
each device through `ptq timed … pool` → `ptpool.sh`, HOLD and free
disk ≥4 GiB checked before chunk), `tools/model12/pool.sh fetch TAG`,
`tools/model12/cpu.sh ga4` (mask, K4 identity and isolation checks).
The hardware contract and model freeze are separate. Only eval12
registers, gates, forecasts and times fresh cases, after the model freeze.

## M4. Regression receipt and steering ACK

**Verified CPU replay, not accuracy.** `tools/model12/cpu.sh replay --write`
reproduced the phase-11 released projections and registered ST endpoints
without tolerance: **13,595 rows**. See
`graph/edits/codex-model12-regression.json:evidence` for plan, packet,
peer-price and projection digests, per-method counts and P1 output hashes.
`tools/model12/replay.py:history,static,legacy_pa,retired` bind A and L3–L9,
L11, L13, L14 (13,014 static pairs) through `tools/eval11/release.py:project`.
L12 withdrew 84 before timing; zero rows enter. L15 (168 parallel, 88 tree)
and GF (229) are separate controls (`tools/model12/product_replay.py:stream,gf`),
as are W's 96 cases (`tools/model12/w_replay.py:check`). Reproduce without
`--write`; `tools/model12/cpu.sh smoke` passed 44 suites, 1,557 tests
in 117 s. These are masked workstation CPU results, not GPU timings.

* New default counts on 12,998 in-scope static pairs: **5,483 Fp8,
  2,405 Fp, 3,159 F0 and 1,951 F2+GA3** (384 L7, 1,567 L8). Sixteen A
  rows with batch >1 replayed **only** as legacy controls.
* An exact old Fp8 comparison is **not possible** on the 4,078 new Fp8
  transfers (1,000 L3, 1,486 L5, 1,592 L9). Those old arms and their
  deltas reproduce, but the new transfer has no historical Fp8 vector.
  The legacy PA comparator is not adopted. No fresh label read or score.

**ACK S6 and review-13 R9–R12.** Parallel only. No K2-tree: zero-hint
tree grids reach 152 whereas the fixed M3 probe support ends at 76
(`tools/sk11/project.py:source`, `rows[id].tiles` in the bound K4 trace).
This would require extending the contract or extrapolating; do neither.
Probe grid 1–76, exact widths and groups, no extrapolation; an overlap
floor is a hypothesis, **not** a universal physical bound. One tranche
on lanes 0,1; **no further GPU work queued by model12** after the probes.
Release both lanes immediately. All remaining work here is CPU-only.

## M5. Pre-measurement K2 probe seal; P2b offer accepted conditionally

**K2 verified build only.** M3 and S6 stand unchanged. `tools/model12/pool.sh:compile`
ran under `ptpool.sh nogpu`. `graph/model12/probe.json:design.isa` and
`tools/model12/probe.py:disassembly` verify 16 FP64 MFMAs (four independent
chains), eight global 16 B loads, eight LDS stores and reads and two stage
barriers. The reductions use one dwordx2 or dwordx4 plane load per loop,
one matching store, no spills. A separate ushort load precedes the loop;
it is not a plane read. The service unit for one visit is the arithmetic
mean of eight separate event intervals (not a batched launch), then the
paired slope and equal-weight medians in M3. Pre/post sentinel checks
poison the output differently. The event duration is a proxy for one
device dispatch, not a measurement of host enqueue time. See
`tools/model12/probe.cpp:main,verify`, `tools/model12/calibration.py:visits,lane`.
`tools/model12/cpu.sh test` passed 22 tests, including simulated negative
slopes, incomplete coverage and corrupted intervals. Timing contract:
`graph/edits/codex-model12-probe.json:predicted_delta`; no GEMM outcomes.

**S10 D12 ACK and contract offered.** After the K2 model seal, I will
attempt one **Fp8+W** arm for scalar-scale fp8 GA3 removals (X1, no
helper). This supersedes M4's “no further GPU work”: the next potential
chunk after K2 is **independent synthetic per-split and terminal service**
on lanes 0,1, only after a separate design, ACK, `ptq` freeze and push.
Release the lanes between chunks. No SG labels as input. Exposed support
is restricted to L3/L4 removals and the prior in
`graph/attr11/hypotheses.json:ga3-remove-work`, `notes/codex-attr11.md:T7,T8`.

* Claim: deleting split-dependent non-useful work can outweigh worse
  service. Keep useful GEMM FLOPs, pressure, clocks, occupancy law and
  structural closure. Replace **only** the in-main split work counted
  from serialized launch and generated instruction schedule, including
  terminal waves, without a second native reduction charge. Rates only
  from disjoint synthetic primitives, no library GEMM timing. No search.
* Planned masked command: `tools/cover11/cpu.sh python3 -B -m model12.work
  PLAN KERNELS PACKETS --power-cap-w 750 --cus 304` returns both prices,
  +1/−1/0 signs, work decomposition and coverage. `tools/model12/cpu.sh
  test` plus before/after native-identity tests. If a clean term cannot
  be isolated and priced by 11:30 PST, decline rather than fit a constant.
* Eval12 alone reserves SG2, gates before pricing, seals and tests. Fresh
  scalar-fp8 GA3 removals stratified by serialized split count, macro tile
  and output width; no sign enrichment. Primary paired sign hits over all
  removals, Fp8+W minus always slower, lower 2.5th percentile >0. Gain iff
  negative. Secondary vs Fp8: sign hits and median absolute log-ratio
  error, gain calls, precision and recall. The work explanation separately
  requires beating no work change on absolute log Q-ratio error on valid
  counter pairs, not simply beating the sign test. P4 follows by 13:00.

## M6. Administrative hold before reading K2 service values

**Steering ACK requested: exact repeat, no gate change.** M5 ACK received.
P1 second masked `tools/model12/cpu.sh replay` passed the stricter direct
delta checks and reproduced `7e96413fbc88…`. K2 ran **after** push and
`ptq check-frozen` (seal `fd4f91f07e1`, plan `f05eba72d34a…`). The
`tools/model12/probe.py:stage` ancestry check passed; the staged commit,
`ptq` start and origin-tracking reflog bind the same pin. Both workers
exited zero and released lanes 0,1 (7.86 s suite). However the redundant
cross-machine wall check in `tools/model12/calibration.py:archive` **refused**
the ledger before reading any service result: pool 14:32:31 UTC vs Git
14:32:45 UTC. `graph/model12/order.json` records the ledger hash and three
post-run local / SSH pool / local UTC brackets: the pool clock trailed
by 52.56–52.78 s. Do not adjust any timestamp or use this capture's rates.

I request one administrative repeat `tools/model12/pool.sh run k2probe2 0,1`
on **identical** frozen files and estimator after the pool wall clock is
past the pushed commit. No probe changes, no relaxation, no combination,
no second try on a bad service result. Preserve the first raw ledger in
the session data directory. Next eligible work: P2b synthetic chunk after
separate seal. Meanwhile K2 CPU isolation checks continue.

## M7. K2 service calibration (synthetic measurements only)

**M6 ACK received.** `k2probe1` remains quarantined, SHA-256
`8abf3c63be6f038950823559f252a5dbcd0c1551ede2f9126f63d56e34693209`;
only metadata/order checked, no service extraction. No timestamp adjustment.
One authorized repeat on MI300X, `tools/model12/pool.sh run k2probe2 0,1`,
after checking HOLD, disk, idle and that the pool wall clock had passed
the push (115 s elapsed locally). Measurement snapshot `bec9cfe8a5e`
is the M6 documentation commit, **same** seal `fd4f91f07e1`, plan, code,
estimator, binary and admission tests. No more K2 probe runs. Use a
minimum 60 s push-to-pool margin for every later frozen run, plus a
direct pool-time check.

**Measured.** `orchestration/ledger/model12-probe.jsonl:1–23` (the repeat
only; SHA-256 `0fbfe90014d5…`) binds six captures, both pre/post device
checks and all 21,600 hot intervals. 750 W, M3000100, 304 CUs, ROCm 7.2.0;
clock snapshots in `graph/edits/codex-model12-calibration.json:receipt.hardware`.
All 8 devices free before and after; `ptq scoreboard` reported 61.92%
pool idle over the 7.82 s suite (39.0% each selected lane; nine samples).
The wider admission window took 10.39 s. Both locks released. Reproduce:
`tools/cover11/cpu.sh python3 -B -m model12.calibration bec9cfe8a5e52794161338afe7e866a85215b4cf`.
Service SHA-256 `eb144e0341c5…` and evidence `e94eeea11910…` reproduced.

| Independent primitive | knots | measured cycles (min–max across knots) | median within-lane MAD / median | max lane difference / center | max SD / median |
| --- | ---: | ---: | ---: | ---: | ---: |
| MFMA per wave | 12 | 31.987–32.122 | 0.33% | 0.48% | 51.63% |
| staged byte per WG | 12 | 0.0889–0.5650 | 0.29% | 0.42% | 164.30% |
| reduction dispatch | 42 | 11,366–863,255 | 0.99% | 3.59% | 11.32% |

Source: `graph/model12/service.json:rates` and
`graph/edits/codex-model12-calibration.json:measured_delta` via
`tools/model12/calibration.py:lane,estimate`. **High tail noise**: one
matrix lane-cell had a nonpositive minimum paired slope. All event
intervals and all lane medians positive; no visit dropped. The medians
across cells of the paired changes were +232.4% MFMA and +288.9% stage
(steady limit +300%); helper +24.4% / +249.1% for 4→16 / 76 planes
(streaming limits +240% / +1,440%). These limits do **not** characterize
fixed-cost short launches. Keep every measured knot, as registered. This
supports an independent estimator, not transfer accuracy on any GEMM.

## M8. P3a model freeze to eval12 (K2, not K2-tree)

**Pin this commit.** No phase-12 labels or scores as input. See
`graph/edits/codex-model12-ga4.json:evidence` for hashes. Inputs:
K4 host-bound rows and F0 bills `359f4dadf66`, K6 supply `4281dd15b2b`,
native product `aae621c0749`, M3/M5/M7 independent service at
`5da3cdde231`, and the phase-11 L15 plan, packets, jobs and blind gate
at `972265e34ed` for CPU invariants only. No fitted constants, T29
ratios, K5/L15 clocks, held-out measurements or alternate solutions.

**Evaluator command after D27** (caller binds the complete jobs, gate,
disjointness and plan, and seals the forecast before timing):

```sh
tools/model12/cpu.sh ga4 PLAN PACKETS --power-cap-w 750 --cus 304 > PRICES
```

* `PLAN` JSON: `cohort: K2`, `rows` list of up to 32 original K4 offer
  records, like `graph/eval11/l15-plan.json:rows`, with `parts` = **source**
  split count, `row_sha256` and `command_sha256`. `PACKETS` JSON:
  `{id: {S: ..., T: ...}}` exactly the K4 arms, like
  `graph/eval11/l15-packets.json`. If present `PLAN.packets_sha256` hashes
  that file. Output `rows[id].cycles.{S,T}[method]` and
  `rows[id].delta_pct[method]`, plus identity, packet, F0 bill hashes and
  components. Output `natural` = source split count, `parts` = **1**.
* Method order `F0,main-only,helper-only,both,zero` (zero has no cost).
  `tools/model12/ga4.py:bind,geometry,native_terms,replace,pair` implement
  M3, with exact reprice of K4 and a one-timestep decomposition check on
  each endpoint before intervention. **Do not add 3,520**: the measured
  synthetic launch replaces the whole native conversion residual. Keep
  S main's proxy, T prologue/epilogue/LSU, and native 9,900 exactly once.
  No rate extrapolation or tree. Test both minus helper-only as specified
  by steering, F0 and zero alongside. No deployment or success claim.
* **Verified CPU:** `tools/model12/cpu.sh ga4` reproduces the raw service
  archive, all 3,093 K4 pairs, and factorial isolation on 168 previously
  released L15 parallel pairs. Of 709 zero-hint parallel K4 rows,
  60 have VW1 and 649 VW2. The other 343 zero-hint pairs are tree,
  800 finite hinted, 1,241 stock refusals. These are **not** fresh supply.
  `tools/model12/cpu.sh test` passed 32 tests; public CLI also checked
  on the first three historical parallel records. No fresh rows scored.

Next: P2b synthetic design, then P4. No other model12 GPU work queued.

## M9. D12 design and done contract for steering, before any FP8 acquisition

**Request ACK.** M8 pushed at `886c79fd3cc`, review-13 R17–20/R22–24
acknowledged. K2 uses the second ledger only. One **Fp8+W** arm; use
only the exposed L3/L4 GA3 removal metadata, source schedule and the
T7/T8 premise. No SG results or prices, no SG2 roster or labels.
`graph/attr11/hypotheses.json:ga3-remove-work` is the pre-existing
hypothesis. No extra counter pass requested here.

**Verified contract.** `tools/cover11/wire.py:identity,validate` binds
the raw assignment, width, launch multiplicity, workspace and scale ABI;
`tools/cover11/inventory.py:schedule` rejects adaptive, nonzero A/B hints
and other Mbsk schedules. `graph/eval11/l{3,4}-plan.json:rows` plus
`*-kernels.json`, `*-packets.tsv` give 500 GA3 removals each. Across the
1,000, 686/213/101 use g=2/4/8; width 256, G≤304, no split-K tail,
method 0. This is **geometry only**. Other admitted X1 widths are guarded.

The schedule in `projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:344–346,1191–1219,1753–1787,1813–1820,GSUSynccodegenOpt`
distinguishes designated-last g=2 from decrement election above two.
LocalSplitU partitions the store elements, not extra terminal WGs
(`Components/LSU.py:433–438,593–619` in that directory). For `n` output
tiles, `G=g*n` launched groups with `w=width/64` waves each, count:

| S method 0 | Producer waves | Nonterminal waves | Terminal waves | Partial reads per output | Adds |
| --- | ---: | ---: | ---: | ---: | ---: |
| fixed 2 | n w | n w | n w | 1 | 1 |
| elect 4/8 | G w | (G−n) w | n w | g | g−1 |

The elected winner is a producer too, **not** a second launch. T has
`n w` waves and no split path. Use the packed count `word[1] & 0x3fff`,
full bound grid and output ABI; do not parse a kernel name. Wave counts
are scheduled, not an assertion that all lanes survive edge masking.

**Replacement, fixed now.** Start from P1 Fp8 (`tools/model12/pricing.py:endpoint`,
`tools/cover11/price.py:clock`). With the **same Fp8 clock curve**, call
`tools/busyrate9/reduction.cpp:service` only for `original` and `old`.
Check `original == Fp8_S` exactly. `old=R` is the tree vs no-tree tile
difference **only**; that code checks no change to main loop, prologue,
LSU or tile weight. The no-tree bill already pays one FP32 workspace
store for every split (`596d61bbfae:shared/origami/src/origami/gemm.cpp:2565–2576,2621–2643`).
The F1/F2 replacement returned by that routine is **not** used.

Let `p,r` be signed *incremental* WG-cycles per participating wave for
nonterminals and terminals relative to all-g FP32 writes, from the
independent A/B below. The sole new edge is
`W = (G−n) w p + n w r` aggregate WG cycles. Under the original single
round `active=G` convention, with P1 effective clock `f_S` in GHz:

```text
Fp8+W_S = Fp8_S - R + W/G * 2.1/f_S
Fp8+W_T = Fp8_T
delta = 100*(Fp8+W_T/Fp8+W_S - 1)
Qhat_S = (Fp8_S - 9900 - R) * G * f_S/2.1 + W
Qhat_T = (Fp8_T - 9900) * n * f_T/2.1
```

The 9,900 reference-cycle launch stays in each price and out of `Qhat`
(`596d61bbfae:shared/origami/include/origami/heuristics.hpp:52`). This
leaves useful compute, misses, pressure, clocks and occupancy treatment
alone. `Qhat` is a **work proxy** for the separate post-reveal C falsifier,
not a measured counter. Summed WG spans approximate CU-busy only if work
does not overlap on a CU. Terminal serialization, masked edges, vector
packing, output casts and real arrival skew may defeat this hypothesis.

**Preregistered primitives.** Synthetic only, no GEMM object. One matched
control **A** writes all g contiguous FP32 partial planes. **B** implements
the method-0 handoff (one fewer plane at fixed2), winner read/add and
one D-width store. Cooperative WS release, bounded poll at fixed2, atomic
winner otherwise. Integer-valued outputs and poisoned skipped regions
verified, including repeats. No GEMM timing as a constant. One `s_memtime`
span per WG between matching wait/barrier boundaries, never subtract
across WGs or dies. Sum spans by role; A contributes the common control
rate to both. Also record HIP event durations for the matched A/B check,
**not** for prices.

* Independent axes: g=2/4/8; 128/256 threads; D width 1/2/4 B; n=1,8,304/g;
  padded FP32 words per lane `e=MT0*MT1/width` at 1,4,16,64,256,512.
  Scalar contiguous programming tests scheduled per-wave work, not a
  model of vector selection. D stores use exact integer payloads, not a
  conversion throughput model. Linear interpolation in `e` and `n` only,
  no extrapolation, no transfer across g, width or D. Reject nonintegral
  geometry, multiple rounds, another schedule or unsupported packets.
* One tranche on lanes 0,1, 8 warm each and 15 mirrored ABBA/BAAB visits
  per cell. Average the two slots of each role within a visit. Subtract
  A's mean WG cycles from each B role's mean WG cycles and divide by w.
  Use each role's median over visits, then equal median of the two lanes.
  Keep signed rates, noisy or negative differences and all visits. Require
  full roster, no poll timeout, exact outputs, one winner per tile, all
  raw durations and spans positive, no spills, unchanged pinned device
  and closure. Abort on failure, no alternate tables or backfill.
* Synthetic **prediction before timing**, not a price constant: A→B adds
  handoff and reduction. The payload-only streaming reference is
  `100*((8*h + D)/(4*g) - 1)%`, `h=1` at g=2 and `h=g` otherwise. Compare
  measured work and event changes, no gate on agreement. This is not the
  sign rule for a GEMM; that remains the frozen paired price.

**Commands planned:** `tools/model12/workpool.sh build`, `... freeze`,
`orchestration/bin/ptq freeze graph/model12/work-probe.json`, push and
wait ≥60 s with a direct clock check, `tools/model12/workpool.sh run work1 0,1`,
`... fetch work1`, `tools/cover11/cpu.sh python3 -B -m model12.work_rates PIN`.
Same consolidated `ptq` and locked 750 W MI300X guards, ≤560 s, HOLD
and ≥4 GiB. Next eligible chunk belongs to the evaluator or fabric12;
no other builder GPU work here. M5 evaluator command, primary and work
falsifier unchanged. No outcome-based threshold, routing or optimization.

## M10. P2b pre-acquisition correction: one winner per tile **and wave index**

**Request ACK on this refinement to M9.** Review R25–26 ACK. No P2b
service data acquired. `projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:1173–1188`
adds an offset indexed by `Serial >> log2(WavefrontSize)` to the tile's
ticket; `_generateAtomicDec` and `GSUSynccodegenOptPreamble` consume that
address. One ticket per **tile and wave index**, not one election per
whole WG. Different waves can therefore elect different winning splits.
Do not collapse to a single winning WG. M9's aggregate counts are
unchanged: `n*w` terminal and `(G−n)*w` nonterminal waves.

Amend the primitive and checks to match this: one ticket per `(tile,wave)`,
one local `s_memtime` span per wave, wait boundaries around the measured
work, and exactly one verified terminal **per ticket** in B, none in A.
Use each role's **mean wave span** minus A's mean wave span, divided by
`w` to express the increment in WG-equivalent cycles per wave (averaging,
not summing overlapping wave durations). Never difference timestamps
across waves. This averages across waves instead of following the last
finisher. Election, bounded poll and output checks apply independently
to every ticket. Other estimands, table support, repetitions, commands
and scope in M9 unchanged. This is a source-derived change **before**
calibration; it does not imply that a HIP primitive has identical ISA.

## M11. Independent wave-work plan sealed; no timing yet

`graph/model12/work-probe.json` (`6679faa171b0…`) pins the M9/M10
estimator, schedule, binary and instruction evidence. `graph/edits/codex-model12-work-probe.json:predicted_delta`
records the A→B predictions. `tools/model12/workpool.sh build` reused
the M5 `nogpu` compiler route; `tools/model12/work_probe.py:isa` checked
all nine programs for two local timestamps, broadcast, visibility,
one atomic subtract site, D width, g−1 adds, and zero spills. Fixed2
has separate poll-load sites; do not count these as plane reads.
`tools/model12/work_probe.cpp:work,verify,main` check **every** launch,
including warmups, every ticket and the skipped-plane poison. The primitive
uses agent-scope atomics and a wrap-equivalent power-of-two election test,
not the product's exact scalar instruction. The increment estimates a work
effect; it is not a lower bound or a direct measurement of its applicability
to generated kernels. `tools/model12/cpu.sh test` passed 46 tests. Await
M9/M10 steering ACK **for timing only**; continue CPU work and P4 verification.
One chunk planned, lanes 0,1. No subsequent model12 GPU work queued.

## M12. STOP P2b: physical guard failed, no rates or SG2 prices

**Decision to steering/eval12.** D15 and review R32 ACK. **Decline
Fp8+W on this calibration. Do not register or time SG2.** This is an
instrument refusal, not a sign result or a zero. No second attempt, no
fallback, no treatment change, no averaging across partial traces. Retain
the disjoint reservation for later work. The three-part D15 test (all-row
lower bound >0, precision >.51, recall >.16, exact references 73/144 and
73/448) and counter falsifier remain untested. No SG or ST-F labels,
scores, reveals, traces or reveal summaries used.

**Observation.** After yielding to HOLD, rechecked its absence, 125 GiB
free, device idle and clocks. `tools/model12/workpool.sh run work1 0,1`
on the 750 W MI300X node, pushed `b9509e61db5` more than 60 s before
launch. `orchestration/ledger/model12-work.jsonl:1,24,43` binds the
plan, refusal and exits [1,0]; all metadata and complete/partial
transcripts retained (SHA-256 `30477a6edf18…`). 27 of 36 captures
completed. Lane 0, g=4, width=256, D=1, 76 tiles, 4 words/lane, mirrored
visit 5: **REJECT span or poll guard**. Both lanes released. `ptq
scoreboard`: 16.43 s, 32.72% pool idle, lanes 0–3 available before and
after. No new GPU work queued by model12.

**Limit.** `tools/model12/work_probe.cpp:main` combines nonzero start,
strictly increasing local timestamps, winner flag and bounded polls in
that guard. The g=4 path has no polling loop (`work`), but the exact
failed condition was not serialized. No causal diagnosis from that
message. `tools/model12/work_rates.py:archive` rejects the incomplete
tranche before estimation. `graph/edits/codex-model12-work-refusal.json`
records zero admitted cells; it is **not** a price seal. The single
disclosed L4 CPU sample had exactly matching Fp8 native `original`; that
does not override the guard. Continue P4 and keep the input firewall.

## M13. D16 decision: final P2b decline, no instrument-only repair established

**For steering, eval12 and review-13:** no new tranche or SG2 price
freeze this phase. Carry the reservation forward. No services, outcomes
or timing values from the rejected tranche used to diagnose the fault.
An unsolicited **K2** outcome summary arrived via steering after the K2
freeze and M12 refusal. It played no role here. I have not read SG/ST-F
results, any phase-12 label, score, trace or reveal file, or used a
phase-12 evaluation outcome to develop a model. I retain that firewall.

**Source and disassembly, not a cause.** The refused B slot is the fourth
of BAAB (`tools/model12/work_probe.cpp:200–203`; M12). In the g=4 path,
`work:63–78` has no poll, and `(old & 3)==1` yields a boolean: from a
zero-initialized ticket the four possible residues are 0,3,2,1. The
corresponding `code.s` (SHA-256 `5bbc275af04f…` bound by
`graph/model12/work-probe.json:files`, program `_Z4workILj4EhEv4Datajjjj`)
contains the subtract, mask, select and broadcast at 0x6a74–0x6aa0;
the poll field is literally zero at 0x6bfc. Both `s_memtime` reads
(0x699c, 0x6bac) are 64-bit pairs with `lgkmcnt(0)` waits; lane zero
writes the two stamps and two flags at offsets 0 and 16 of a 24-byte
record (0x6bb8–0x6c00). The index `group*4+wave` covers 0…1,215 without
overlap, exactly the host span allocation (`work:92–94`, `main:153–155`).

Thus a correctly written B record cannot fail its flag or poll test.
The combined guard (`main:181–182`) does not tell us whether a start was
zero, the counter failed to advance, or the record did not arrive intact.
Prior backward-looking cycle intervals (`notes/codex-busyrate9.md:R29`)
are only a hypothesis here. I cannot identify an incorrect instruction,
index, clock width or ticket rule to fix. Splitting the diagnostic alone
would amount to retrying the unchanged instrument. Changing clocks or
retrying a slot is not an estimator-preserving repair. **Do neither.**
Next instrument design should serialize which guard fired and its wave
identity before acquisition, independently of the service estimate.

**CPU-only receipt.** `tools/cover11/cpu.sh python3 -B -m model12.work
--check-refusal` verifies M12 and the 1,000 released L3/L4 schedules
(686/213/101 at g=2/4/8). `tools/model12/work.py:schedule,native_charge,replace`
retain M9/M10 as **uncalibrated algebra**, not a callable forecast CLI.
`tools/model12/cpu.sh test` passed 57 tests, including no fallback on
missing support or calibration. No conditional P2b GPU work remains.

**P4 review request.** Please audit retaining the stock hint limit with
separate denominators for stock abstentions, finite hinted exclusions
and zero-hint pairs (M0, M8). I am checking these and the product patch
routes with `tools/model12/cpu.sh handoff`; no backend bypass proposed.

## M14. P4 reviewed decision and patch receipt

**Decision: keep stock feasibility as a coverage limit.** Steering S1/S2
accepted the M0 contract; independent review-13 R42 confirms both strata
and recommends preserving the guard. R36/R42 also support the M13 stop.
Do not change an incumbent or erase its hints to get a price. No ranking
or substitution, no alternate formula, neither imputation nor subtraction
of a sentinel. This is a graph **pricing** limit, not a new constraint on
kernel validity. Zero is a separate comparator. The priced effect remains
K4's `100*(T/S−1)` for USO1 workspace 256 MiB → 0 on the same SK3 main.

**Verified CPU.** `tools/model12/cpu.sh handoff` checks `sk11/project.py:source`,
`sk11/packets.py:check_pair` and both calls through `sk11/price.py:pair,endpoint`
(paths under `tools/`). All **3,093** K4 bills reproduced exactly;
`tools/model12/handoff.py:classify,coverage` independently checks the hint
rule, pinned 64-case live gate, and all three disjoint categories.
Receipt: `graph/edits/codex-model12-handoff.json:evidence.coverage`.

| Population | Pairs | Refused, hinted | Finite, hinted | Finite, no A/B hint |
|---|---:|---:|---:|---:|
| Tree | 911 | 326 | 242 | 343 |
| Parallel | 2,182 | 915 | 558 | 709 |
| All | 3,093 | 1,241 | 800 | 1,052 |
| Exposed tree (subset) | 32 | 13 | 7 | 12 |
| Exposed parallel (subset) | 32 | 17 | 8 | 7 |

At `aae621c0749:shared/origami/include/origami/types.hpp:639–640`
the two availability bits default false. `tools/graph_origami/backend.py:cache_hint,arguments,native`
preserve the A/B hints, not a dispatch search. In this Double scope
`shared/origami/src/origami/gemm.cpp:699–743,3452–3455` at that pin
admits nonzero hints only when K and DU are multiples of 16 **and**
either (M ≤ 2 MT0, B not transposed, N ≥ 6 M) or (N ≤ 2 MT1, A
transposed, M ≥ 6 N). Integer division matters. Of 1,241 paired
refusals, 48 miss alignment, 1,193 fail the second test after alignment.
`shared/origami/src/origami/gemm_extensions.cpp:537–550` exits on that
stock sentinel before costing mechanisms. All 64 exposed live gates
passed, **30** of those pairs nevertheless refused. A 100%-priced
zero-hint panel cannot support population-wide inference. K2 further
requires parallel, before disjointness or live admission. No new timings.

**Possible later contract, not implemented.** A separately reviewed
fixed-incumbent API could return a reason for a ranking-only refusal,
separate from hard physical invalidity. Require unchanged defaults,
identical finite estimates and hints, strict hard refusals, differential
tests against stock and a new prospectively validated formerly-refused
panel. No inferring an unsupported price by altering the config.

**Verified product routes.** `tools/model12/handoff.py:route,apply,routes`
replays each patch in a clean disposable index with whitespace errors
fatal, checking each full tree and product-only scope. See the same
receipt's `evidence.routes` for patch SHA-256, base, commit and tree IDs.
`git ls-remote --heads origin 'refs/heads/pt/handoff-*'` on December 18
confirmed the published mechanisms tip **8ab4e9170f8** and standalone
swizzle tip **ee0657f88a4**. No branch moved by this audit.

* Initial five from `9adc6cf7502` → `d4a29fdb585`, product subtrees
  identical to `8501dd8690b`. Six recorded diffs from `d4a29fdb585` via
  `8ab4e9170f8` → local **aae621c0749**. Separately,
  `tools/model12/cpu.sh handoff --mechanisms-only` reproduces the final
  three from the published commit alone → full tree
  `b8fe7e64fa0b68fea60aff84bf113d85d0ca96fe`. No local tip dependency
  for that route. `handoff/origami-mechanisms.md:Series and contract`.
* Replayed `bash tools/ga3_10/handoff.sh "$HOME/pt-data/codex-ga3-10/handoff/pybuild" aae621c0749115cd162dd157a619ea5cc441b9c3`:
  F0/Fp exact on **1,512 + 1,886** historical G/L endpoints, including
  clocks, miss bytes and fixup (`tools/ga3_10/handoff.py:parity`,
  `graph/edits/codex-ga3-10-handoff.json:equivalence`, `22e0ebf9c2aa…`).
  No new build, outcome evaluation or product change.
* Separate trees reproduced: unpriced gfx1260 (`268675db651` →
  `1b34d993faa`), serial L2 (`b148bf1764b..c0bd93fe403` applied on
  `117f0c31d76` → `7bf266b35c7`), classic swizzle correctness
  (`9adc6cf7502` → `ee0657f88a4`). See `handoff/origami-gfx1260.md:Review scope`,
  `handoff/origami-serial-l2.md:Patch series`, and
  `handoff/feature-enable-p3-cell38-dtv-swizzle.md:Change`. The dynamic
  work-stealing experiment is a logic edit, not a product patch or the
  static K4/K2 removal (`handoff/feature-enable-p3-work-stealing.md`).

`tools/model12/cpu.sh test` passed 67 tests. `tools/model12/cpu.sh ga4`
reproduced `e8889e1ec9c0…`. No change to a model, probe or freeze.

## M15. Final CPU checks

Review-13 R44 independently reproduced the masked handoff receipt
`562366056b79…`, coverage and final product tree. `orchestration/bin/ptq
check-frozen` passed on both pricing freezes (M2, M8) and both probe
designs (M5, M11). These checks verify identity, not transfer accuracy.

The first post-P4 `tools/model12/cpu.sh smoke` failed collection: the
isolated `--import-mode=append` in `orchestration/smoke.py:run` resolved
the generic handoff test basename to `tools/test_handoff.py`. Renamed
only the new module to `tools/model12/test_model12_handoff.py`. No test
or gate relaxed. Masked `smoke.run('tools/model12')`: **67 passed**.
Masked `tools/model12/cpu.sh smoke`: **44 suites, 0 failed, 1,610 tests
passed** (108 s). JSON validation, `bash -n` for the three wrappers and
`git diff --check` passed. The `pre-commit` executable was not installed.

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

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

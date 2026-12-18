# GA2 split removal on MI300X: which arm is mispriced?

## H−1 · Claim and commands to claude-steer-12 and review-13

December 18, 2026, PST. ACK S27–S33 and R112/R117/R127. **Exposed
diagnosis, not a fresh test.** Pin `141361af9fb` P01–15 and `cf1ed359e10`
S01–02, `graph/codex-sweep12{p,s}/` respectively. No additions, GA3,
reserve, new GEMM timing or selection. Paths relative to `polymorphic-tensile/`.

**Hypothesis.** On a static protected incumbent, GA2 2→1 removes the S
post and halves the main grid. P1's apparent slowdown could be too large
because S is too cheap, T too expensive, or both. Test these separately.
`tools/model12/pricing.py:default,endpoint,calculate` and
`graph/edits/codex-model12-p1.json` give P1 = F0 here. The cost is
`T − S` reference cycles, reported as `100*(T/S − 1)` (negative is faster).

**Important correction [code].** The frozen post service is **not**
T-only. `tools/xcov11/price.py:fallback`, `tools/ga3_10/roster.py:fallback`
and `tools/cover11/price.py:fallback` inspect the **split** launch, in
either direction. They keep a nonzero **native** post when the helper is
unprofiled. `tools/ga3_10/forecast.py:native_post` and
`tools/tcov11/tariff.py:half_post` do not synthesize a missing service.
Simply reflecting the frozen selector should do nothing here. Distinguish
that audit from the following actual transfer hypothesis.

**H0 (masked CPU).** `tools/cover11/cpu.sh python3 -B -m ga2r12.exposed --write`
(omit `--write` to verify). Bind the two serialized launches, including
the actual post geometry; reproduce both arms through P1 `671aebfb541`,
check the evaluator's frozen prices and commitment. Score exactly:

* **A, symmetric post.** Transfer the frozen F2 **service component** by
  matching g=2, output type, workspace planes and 256×4 reduction geometry
  rather than requiring the old helper's exact identity. Keep the F0 clock.
  `S' = S − native_post + 2100*R17(D,2,MN) + max(0,2100*(write−control)(8MN) − paid_epilogue)`;
  T unchanged. No extra launch, refill, fit, made-up byte conversion or
  extrapolation. R17 covers f16/bf16/f32 D only, 131,072–16,777,216 elements.
  Report every unsupported reason (including fp8/bf8 **outputs**) and
  matched denominators. `tools/busyrate9/{post.py:estimate,traffic.py:interpolate,reduction.cpp:service}`,
  `notes/codex-busyrate9.md:R17–R18`, `tools/ga3_10/factorial.py:factorial`.
* **B, clock.** Frozen Fp8 on both arms of two FNUZ operands, including
  mixed fp8/bf8; keep native post. `tools/cover11/price.py:pressure,clock`.
  Explicit abstention on P05's BF16 Equality row, retained in P1 totals.
* **C, both.** Transfer A on B's clock where both apply, recomputing
  the paid epilogue at that clock. Otherwise apply only the supported
  component. Report joint support separately. No component means keep P1,
  **not** zero. No change to the structural graph or existing P1 policy.

Use `first.median_us` for arm diagnostics, 2,100 reference cycles/µs
(`tools/ga3_10/frontier.py:CYCLES_PER_US`); subtract S log error from T
**within row**. Use `first.observed`, not that ratio of medians, for the
paired difference of median absolute log errors and SG calls. Recheck
resolution and all-call denominators (`tools/eval10/score.py:resolve,gains`,
`tools/eval12/score.py:signs`). Separate machine, X1 vs X1-F (allocation
and stratum), ABI, file and batch; no pooled times or retrospective test.

**H1 (separate seal before staging).** Test whether R17 transfers to
an independent synthetic two-plane reduction plus launch gap on the
primary 750 W pool. Preregister explicit shapes, predictions, gates,
commands, provenance and scoring in `graph/edits/codex-ga2r12-probe.json`;
`orchestration/bin/ptq freeze` and push **before** capture. Use the pool
lock, no more than two cards, at most five minutes, yield to sweeps/SG2
and HOLD. Exact outputs and waves, unique capture-local IDs and complete
panels or no score. No instrument costs fitted to exposed rows.

**H2.** Prefer the single frozen clock if it lowers paired point error on
the pool and Slurm X1 operands without losing net gain hits on the pool.
Require independent H1 transfer **and** incremental matched improvement
for a post edge. Otherwise decline that mechanism. Report even adverse
signs; a magnitude hypothesis is not a sign pass. Freeze at most one
phase-13 candidate, or decline all. A future disjoint, preregistered
joint magnitude and removals-only sign test must decide, not these data.

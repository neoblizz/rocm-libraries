# Does an independent clock measurement fix split-K optimism?

## R0. Prediction contract, December 17, 2026, before new measurements

**Prior evidence.** On 43 already exposed MI300X kernels, splitting the K
loop looked too good in every case (`notes/codex-split8.md:S6`). A
different panel showed fewer busy cycles per ns as more compute units
(CUs) worked. That quotient was **not** a clock measurement: the counter
and event windows even covered separate runs
(`notes/claude-steer-7.md:T20`, `notes/codex-underfill.md:F7`).

**Hypothesis.** Filling more CUs reduces the effective compute clock.
Splitting multiplies the grid and can thus make *each unit of computation*
more expensive. Removing stagger alone does not change the grid. This is
a negative control for the new mechanism, not an assertion that memory
order costs nothing. Keep every structural edge, launch and incumbent.
No retuning or kernel selection. Paths here are relative to
`polymorphic-tensile/` except `shared/`, `projects/` and `bindings/`.

**Test the instrument first.** Use the primary 750 W MI300X pool only.
In a fixed matrix-instruction loop compare a simultaneous profiler reading
to independent on-device timestamps (`tools/demand/reader.cpp:Trace::sample`)
at 76, 152, 228 and 304 workgroups and four durations. Reserve enough
shared memory for one workgroup per CU. At fixed loop count the constant
clock null predicts no latency change; nominal CU duty is groups/304.
Check the exact products and dispatched waves. A smoke capture verifies
the instrument and does not set constants. No host telemetry as a price.

* Per dispatch, read tie-high clocks G (`GRBM_COUNT`), GUI-active clocks B
  (`GRBM_GUI_ACTIVE`), busy CU quad-cycles Q (`SQ_BUSY_CU_CYCLES`) and
  waves from the same profiler callback, on all eight compute dies. Use
  profiler duration C and HIP launch-event duration E on that **same**
  dispatch. Test B/E = (B/G)(G/C)(C/E) with per-die means. Report B/G
  separately from CU duty 4 sum(Q)/(38 sum(G)). Source: installed
  ROCprofiler SDK `counter_defs.yaml` entries with those names, ROCm 7.2.0,
  SHA-256 `a4f129653c1f1ea35458a09c81eb8f6e2be3be62661ec5bbd4b5aadceb11a2e5`.
* Check C/E, count dimensions and domain coverage, B ≤ G and the known
  duration and duty ladder. Only call G/C an effective clock where it
  agrees with the independent rate. Publish unsupported short helpers
  rather than pretending to separate their clocks. No arm-level attribution
  by dropping a missing helper. Counter acquisitions are not A/B labels.

**One price, no response fit.** Interpolate the *clock in GHz* linearly
between the four equally spaced fills, clamping beyond both endpoints.
Use medians from the longest matrix microbenchmark only, not times,
residuals or coefficients from GEMM panels. The input is
`min(1, resolved grid / physical CUs)`. Multiply Origami's tile compute
cost by reference clock / predicted clock **before** its existing overlap
with memory. Do not multiply memory, helper, or whole-solution time by a
fitted factor. Leave unsupported architectures and stock untouched. Test
the effect independently of the previous native extension, not just
against stock's unmodelled GSU tie. The historical split8 outcomes are for
calibration diagnostics only. For stagger and split, check actual clocks
and duty separately with the same serialized launches and bitwise gates.

**Held-out decision.** Register projected stock, existing mechanisms,
mechanisms + rate, and zero before timing. One observation per main body
per edit. Primary: on split, does adding rate lower the median absolute
log-ratio error versus the existing mechanisms? Require the upper end of
a paired 95% percentile bootstrap for the *difference of medians* below
zero (10,000 body draws, NumPy default generator seed 9304). Report the
same gap to stock and zero. Keep every valid timed pair regardless of
noise. Report direction including abstentions, tied-rank Spearman
(undefined for constants), and fractions clearing one mirror floor for
direction and two for size. Check the larger of mirror floor and block
SD as a sensitivity. Other edits and strata are descriptive. No benefit
on a different problem or architecture follows from this test.

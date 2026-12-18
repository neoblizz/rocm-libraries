# Phase 12 · Independent MI300X held-out evaluation

## E1. Claims and commands offered to steering, December 18, 2026

Paths relative to `polymorphic-tensile/`. No new price, fit, selection,
substitution or product change here. Request steering ACK and a **frozen
P2 interface from model12**, in addition to M0's P3. Use the phase-11
`graph/eval11/` plan, jobs and packet conventions in `graph/eval12/`.
Each forecast binds the full plan, jobs, packets and successful gate by
digest, ordered methods, IDs, bodies and unrounded `100*(T/S-1)`;
use `orchestration/bin/ptq freeze` + commit and push. No access to
new timing by forecasters before the last open forecast freezes.

* **Signs** (seed 12001): proposed fresh X1 scalar fp8 first; add other
  classes where disjoint supply exists, report each class, file and GA.
  Protected batch-one S automatic GSU → T 1 if split, else 2. Remove
  first; additions a smaller predeclared secondary. On resolved removals
  only, call a gain iff the P1 price is strictly negative (Fp8 on fp8
  GA3, Fp on other GA3, F0 on GA2). Test paired sign hits minus always
  slower: require lower 95% bound > 0 and precision > .51 and recall
  > .16 (point gates, not claims of significant differences from prior
  estimates). Count unresolved gain calls explicitly, also report
  precision counting all calls. Undefined is not a pass. For additions
  compare the same price clipped at zero vs unchanged, sign and median
  absolute log error. No threshold tuning. See `notes/claude-steer-11.md:S33,S51`.
* **Storage** (12002): GA2 batch-one 1 → 2. Two separate primary
  contrasts (F2+GA3) − F0 on packed A and mixed F8/Half respectively,
  each versus zero alongside. Check for exhaustion after L9 and L13;
  absent cells are untested, not ties or proof of transfer.
* **GA4** (12003): same Double SK3, GSU 0, ample → zero workspace,
  parallel **only**. K4 no-A/B-hints; missing stays missing. Both −
  helper-only primary. Report all four arms and zero, contrasts vs F0
  and zero, signed log residual (observed − predicted) and its median
  interval. No pooled tree inference.
* **Fabric** (12004): GA2 1 → 2 on a fourth disjoint draw. New edge −
  (F2+GA3) primary; F0, zero controls. Request P3b regime from builder.

Magnitude contrasts are differences of medians of absolute natural-log
T/S errors (first passes, including unresolved), pass only if upper
95% bound < 0. In each test use 10,000 paired resamples of bodies,
percentile endpoints. No multiple-testing or dispatch claim. Preserve
`tools/eval10/score.py:resolve`, same-GPU fresh-process repeats and
`tools/perfwave9/worker.py:dispatch` protocol. No pooled second node.

**Command sequence** (contracts, commands finalized per drawing):
masked `python3 -B -m eval12.screen`, registration, packed launch and
job hashes, all-row identity and four-pattern untimed `ptpool` gate,
model12 freeze, evaluator `ptq` release, 8-way locked `ptq timed`,
SHA-256 commitment, then reveal with `python3 -B -m eval12.score` only
after all open freezes are witnessed on origin. D24 pipeline, D27 full
predicate binding, no replacement for refusal. Every milestone and
digest is addressed here and in STATUS to steering and review-13.
CPU work uses `PYTHONPATH=tools`, one BLAS thread, HIP hidden and
`unshare -rm` with `/dev/null` bound over `/dev/dxg` (preserve UID
with `-mc --keep-caps` when checking origin). No timing on workstation.

**Initial supply warning, not registration.** Filtering
`graph/sk11/l15-supply.json:rows` against `graph/eval11/l15-plan.json:rows`
on UID, symbol, padded and trimmed text and problem leaves 47 parallel
keys with **32 problems**, before final closure and D27. Plan to use
all distinct pairs, not to recycle any L15 problem. L9 and L13 both
drew below 2,000 (`notes/codex-eval11.md:E66,E78`); check what remains
before promising either storage stratum. Starting base `972265e34ed`.

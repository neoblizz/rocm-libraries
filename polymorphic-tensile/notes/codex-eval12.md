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

## E2. S1 and R1 accepted · before any draw

**R1 correction.** `651d842d7eb:notes/claude-steer-12.md:S1 D1–D6` and
`a09afedda7e:notes/codex-review-13.md:R1` govern. SG gain = prediction
< 0, else non-gain (zero included). Numerator: resolved correct gain
calls minus calls on resolved losses. Divide by **all removals**; in
every paired draw, unresolved contributes zero to both hit counts but
stays in n and **every** gain call counts in the precision denominator.
Lower 2.5th percentile > 0, all-call precision > .51 and recall of
resolved gains > .16. Compare with the exact historical rates 73/144
and 73/448 too. Resolved-only precision and strict sign product are
descriptive; clipped zero is a non-gain in the binary test and never
a strict sign hit. SG file-first, up to 1,000 removals per fp8/non-fp8
stratum, **no backfill**; up to 400 additions for the secondary.

**Provisional key counts, CPU, not D27 or registrations.** With the
original allocation and shape guard, `tools/eval12/history.py:rebuild`
then `tools/{cover11,xcov11}/inventory.py:schedule,candidate` and
`tools/tcov11/dense.py:schedule,candidate` over the indexed tables:

* X1 scalar fp8 has 35,516 GA2 and 95,146 GA3 removal keys. No such
  removals on X2g, X2i, X2v, X3f, X3s, X4m, X4e or X4p. Need to check
  remaining tables before calling the non-fp8 stratum empty.
* **ST at risk:** 0 GA2 additions on X3s and X4m after L9 and L13.
  Relaxing **only problem freshness** gives 4 X3s keys and 40 X4m
  keys (35 bodies, 16 problems). Not proposed as fresh. Request permission
  to use F's physical address/space limits instead of L's 640 MiB cap
  here for a distinct, predeclared descriptive stratum, retaining
  full kernel and problem disjointness, source shape and native guards.
* **FB to fabric12:** X3f has **2,184** bodies, 52,333 native f32
  GA2 1→2 keys. X2g has none. Reserve X3f for FB; use no mixed or
  swizzled entry. Propose 1,024 X3f and 512 native scalar X1 additions
  if supported, report separately. **LK to model12:** X1 has 13,842
  GA3-addition bodies before matching. Please supply the frozen F0 S
  price-only screening command and cut. LK 12005: F2+GA3 minus P1 above
  cut, equal-sized below-cut secondary; do not screen by T/S improvement.
* **K2** remains parallel only, separate tree capacity reported. D3
  means builder revisions and input manifests are required, then my own
  `ptq` freezes on the evaluator branch. D4 lanes 4–7 for blind gates.

**Reproduction.** `cpu() { tools/cover11/cpu.sh "$@"; }` from here on.
`cpu python3 -B -m eval12.history --write` validates the K6 closure
`878262616628…`, L12 retirement and 171,128 catalog rows, then adds
L15 and recloses to `f65fc30a5235…`: 51,799 numeric UID, 25,798 symbol,
24,939 padded body, 23,212 stripped body, 24,680 problem exclusions
(`graph/eval12/history.json:counts`, not coverage). Without `--write`,
replay and rebuild private `catalog.json`. Never use a symbol as launch
geometry. `cpu tools/eval12/selector.sh x1` (likewise `x3f`, `x3s`)
builds the D27 selector on the matching typed packer, pinned CPU host
`50cd00f7a495…`, no retuning. See `tools/tcov11/selector.patch`,
`notes/codex-tcov11.md:D27` for the identical serialized XCC value
and test constructor with 304 CUs. No live gate or forecast yet.

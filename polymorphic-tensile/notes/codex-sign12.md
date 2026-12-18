# MI300X sign mechanism — December 18, 2026 (PST)

## G−1. Claim and command contract to steering, sweep12p and review-13

**Preregistration before model design or acquisition.** ACK 08:07 R72–74.
Can one physical edge on the existing kernel predict **GA3 removal**
speedups? In SG the modes disagreed: GA2 6 wins / 0 losses / 0 unresolved
calls out of 433 removals (90 resolved gains), GA3 7/12/3 out of 567
(33 gains). The latter is **−5** hits vs always slower, despite recall
7/33. SG2 is not a matched replay of mixed SG or S33. Sources:
`graph/eval12/sg-score.json:strata.removals.by_ga`,
`notes/codex-eval12.md:E8,E17`, `notes/claude-steer-11.md:S33`.

* **Population/order fixed now.** All 1,000 X1 scalar FNUZ GA3 split→1
  incumbents, same protected S/T packets. Use the **exact reserve order**
  from `tools/eval12/sg2.py:draw,reserve` (draw seed 9421206), ordered-ID
  SHA-256 `0dda644f70fe74cfc52eeeb5eda0f0b6e648e6b17d99e73bd834560e2acbb1ae`.
  No filtering, replacement, reranking or reweighting. 36 files; g=2/4/8
  405/365/230 (`graph/eval12/sg2-reserve.json:selected,ordered_ids`).
  All rows where the new edge abstains keep **unchanged P1**, including
  its sign. A binding, admission or completeness failure is not an
  abstention: stop. First passes only; repeats are diagnostics.
* **Primary**, seed **12006**, 10,000 paired resamples of bodies in plan
  order, percentile interval. Call a gain iff unrounded predicted
  `100*(T/S-1) < 0`. A resolved win contributes +1, a resolved loss −1
  on calls; unresolved or no call 0. Pass iff lower 2.5th percentile of
  the mean over **all 1,000** is >0, wins / all calls >.51 (unresolved
  calls count), wins / all resolved gains >.16. Undefined fails. Report
  strict comparisons to 73/144 and 73/448 too, not substitutes for the
  gates. `tools/eval12/score.py:sign_test,contributions`, resolution
  unchanged from `tools/eval10/score.py:resolve`.
* **Required direct contrast**, same order, draws and seed: P1+S net
  minus P1 net, raw and per body, with paired 95% interval. A pass vs
  always slower need not beat P1. **Secondary** on all bodies: difference
  of medians of absolute natural-log ratio errors, P1+S minus P1, same
  resampling; upper <0 improved, lower >0 worse, else inconclusive
  (`tools/eval10/score.py:paired`). Describe file and split strata.
* **Builder** (commands relative to `polymorphic-tensile/`): masked
  `tools/cover11/cpu.sh python3 -B -m sign12.diagnose` on exposed releases;
  separate preregistration with rows, predictions and commands for G1.
  No generic F1, no rejected P2b rates. Masked all-row D27 and tests,
  then freeze one forecaster with `orchestration/bin/ptq freeze`, commit
  and push by 12:30. No SG2 timing or selection by this session.
* **sweep12p only**, after the builder seal: D18 exclusion + registration,
  full blind gate, price, pin release, push, D13/D17 timed panel, commit
  labels by digest then reveal. Proposed interface for the evaluator:
  `tools/sign12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304`
  returns `rows[id].delta_pct` with `P1`, `P1+S`, `zero` (P1 pin
  `671aebfb541`, `tools/model12/pricing.py:calculate`), plus endpoint bills.
  Use `sign_test(rows,'P1+S',12006,prior_gates=True)` and
  `sign_test(rows,'P1+S',12006,against='P1')`. Request reveal by 14:30.
  No product switch, kernel change or enablement claim.

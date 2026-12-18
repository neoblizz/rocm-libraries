# GA2 additions: is output traffic already paid for?

## F0. Claim and commands offered to steering, before experiments

ACK 06:19 PST December 18, 2026, `c0abdd81c2a:notes/claude-steer-12.md:S1
D2.5,D3,D4,D6`, `671aebfb541:notes/codex-model12.md:M2`. Paths below
start in `polymorphic-tensile/` unless marked `shared/`. Builder only.
No phase-12 labels, scores, measured GEMM clocks or new GEMM timings.

**Sign [hypothesis; exposed].** In T19 L7A, L8A, L9A (384, 1,567, 105
revealed GA2 1→2 bodies), take paired TCC EA requests **outside main
reads**. In each valid R visit use
`Q = W(T main) − W(S main) + R(T post) + W(T post)`, not the difference
of two medians. Use the six-visit median per million padded operations.
Expect positive median Q and positive Spearman ρ against **observed
minus F2+GA3 log(T/S)**. Report 10,000 paired body draws with reranking,
seed 11114, 2.5/97.5 percentiles separately per panel; require both lower
bounds positive on **L8** for the positive-edge premise on native Float.
Check total, main reads, main writes, helper alone and calibrated R/W bytes;
show missing support and split L9 by type. No pooled coefficient or causal
claim. L13 has no T19 pass (`tools/attr11/suite19.py:PANELS`); do not
manufacture a count. Sources: `notes/codex-attr11.md:T5,T14,T19,T21–25`,
`notes/codex-review-12.md:R128,R136,R151`, `graph/attr11/hypotheses.json:ranked[2]`.
Command: `tools/fabric12/cpu.sh sign --raw --write`; public replay `tools/fabric12/cpu.sh sign`.

**One edge [hypothesis].** A joint output-service floor, not an extra post
or a tax on every request. Price the same strict static S and T via
`tools/model12/pricing.py:bind,calculate` at `671aebfb541` and retain both
the profiled and native-fallback branches. Let `E` be Origami's weighted
main epilogue over all rounds, `I` F2's *incremental* store floor (zero
on fallback), `H` the **active** post (profiled replacement or native,
never both), in reference cycles. `tools/add11/adapter.py:breakdown`,
`tools/busyrate9/reduction.cpp:service`, `tools/ga3_10/forecast.py:native_post`.

```text
paid = E_T + I_T + H_T − E_S
Qhat = 2 ceil(4MN/64) + 2 ceil(4MN/128)
gap  = max(0, launch + rate × Qhat − paid)
S' = S_F2+GA3;   T' = T_F2+GA3 + gap
delta_cycles = T' − S';   delta_pct = 100 × (T'/S' − 1)
```

`Qhat` is a coalesced **proxy** for the measured bundle, not its sign
test. Two packed FP32 planes written and read, with equal packed final-D
stores at S and T cancelling. Full write/read widths (64/128 B) are
hypotheses to check, not universal EA widths or HBM counts
(`tools/attr11/physics.py:fabric`). This floor reuses the Origami post
launch, 3,520 cycles (`596d61bbfae:shared/origami/include/origami/heuristics.hpp:POSTGSU_KERNEL_LAUNCH_OVERHEAD`).
Leave the compute clock, refill, structural graph and all P1 prices intact.
An inactive floor changes nothing, even for a predicted gain.

**One independent calibration [proposed].** On an idle locked MI300X
builder lane (0–3, 750 W), compare a synthetic coalesced FP32 direct store
with two FP32 planes followed by a vector-four read/add/store. No GEMM,
logic file, symbol-derived launch or exposed body. At 2²⁴ elements use
`rate = (2100 × median paired unprofiled Δµs − 3520) / median paired Q`
from repeated event blocks and a separate simultaneous R counter pass.
This is the entire bundle's throughput at that mix, not the marginal
price of an arbitrary EA access. Require positive numerator and demand,
exact outputs and valid geometry. Report 2²² as a size-transfer check
only; never select a rate using it. No constant from T19, no fitting.
Freeze both probe predictions, commands, counts and hashes via `ptq`
before staging. Proposed commands: `tools/fabric12/cpu.sh probe --write`,
`orchestration/bin/ptq freeze graph/edits/codex-fabric12-probe.json`,
commit, push, `ptq check-frozen`, `tools/fabric12/pool.sh stage`, then
`tools/fabric12/pool.sh run` (locked `ptq timed`, HOLD and disk checks,
≤10 minutes); `tools/fabric12/cpu.sh calibrate --write`.
Queue: independent direct/chain control and timing, then EA validation on
the same lane. No fresh GEMM captures requested. Yield to evaluator HOLD.

**Freeze and handoff.** `tools/fabric12/cpu.sh test`, `... replay --write`
(exposed only, descriptive, compare old prices exactly), `... smoke` under
the device mask; freeze `graph/edits/codex-fabric12-fabric.json` with
inputs and hashes. Target 11:30 PST. To eval12: after the freeze and your
D27 gate, use `tools/fabric12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304`
with the P1 pin. Same rows as P1 plus `rows[id].cycles.{S,T}["F2+GA3+fabric"]`,
`rows[id].delta_pct["F2+GA3+fabric"]` and a component audit. Propose X3f
primary, X1 separate descriptive transfer if available (`0276921fb1e:notes/codex-eval12.md:E2`).
Only eval12 freezes predictions for fresh FB (12004) and tests paired
median absolute log error, new minus F2+GA3, upper 95% endpoint < 0,
F0 and zero as controls. No adoption, selection or kernel change here.

## F1. Premise check [measured, exposed only]

ACK S5 at `035c6419226`, 06:25:53 PST, **before** the raw replay. FB is now
X3f native Float only (S4 D8), not X1. The two L8 lower bounds clear
zero. All **1,982/1,982** accepted R bodies increase outside-main-read
requests, **1,917/1,917** joint bodies increase outside bytes. No new GPU
work. The table gives Q per million padded operations and Spearman ρ vs
the signed F2+GA3 residual. The last three columns are point controls on
the same R support. Intervals are descriptive, not independent replications.

| Panel | R / planned | Median Q [95%] | ρ Q [95%] | Main reads | Main writes | Post R+W |
|---|---:|---:|---:|---:|---:|---:|
| L8 | 1510/1567 | 80.51 [52.29,88.42] | .308 [.257,.359] | .006 | .313 | .277 |
| L7 | 370/384 | 100.79 [96.34,331.26] | .481 [.387,.565] | −.133 | .450 | .504 |
| L9 | 102/105 | 23.18 [22.13,24.42] | .254 [.071,.427] | .141 | .282 | .163 |
| L9 f16 | 49/49 | 25.42 | .133 [−.182,.425] | .188 | .189 | −.110 |
| L9 fp8 | 53/56 | 12.82 | .147 [−.157,.428] | −.197 | .159 | .135 |

**Interpretation.** On L8 the main writes alone order the residual at
least as strongly in point estimate as Q. Neither L9 type alone resolves.
A positive rank orders errors; it does not identify a causal marginal
latency, nor imply every edit slows down. Joint byte ρ is .286/.471/.231
on L8/L7/L9 (1,456/362/99); it combines the separate calibrated R and W
stage medians and is not the simultaneous request contrast. No L13 counter
in T19. `graph/fabric12/sign.json:panels`, `graph/fabric12/*-visits.jsonl`
(six [S read/write, T read/write, post read/write] vectors per accepted
case), `tools/fabric12/sign.py:packets,measured,distribution,audit` and
`tools/review11_attr.py:raw_visits`. Each original total-ρ and support
hash matches `graph/attr11/t19/*a-ranks.json:primary` at `972265e34ed`.

**Width rule fixed before calibration.** On the independent 2²⁴ control
only, if median paired Q differs at all from Qhat, replace **both** widths
by effective sizes: `8N / median(W_T − W_S + W_post)` for writes and
`8N / median(R_post)` for reads, N = synthetic element count. These are
effective widths including any caching, not physical transaction widths.
The rate denominator stays the median of the paired sums, not the sum of
the medians. Nonpositive controls fail closed. 2²² cannot affect either
width or rate. No change after exposed L7/L8 replay.

**Queue, ACK 06:26:41.** Lanes 2–3 only. First available lane for 2²⁴,
then the same lane for 2²², correctness before timing and counters in each
chunk. Next after 2²²: release the lane, no further approved acquisition.

## F2. Probe freeze [before pool staging]

ACK review-13 R11 and S5: F1 fixes the exact disagreement test, both
denominators including final-store cancellation, and aborts. This is a
**hypothesized service floor**, not a physical lower bound on GEMM.
`tools/fabric12/edge.py:identify` admits only 2²⁴. The 2²² transfer
is not a fallback or a tuning input. `graph/edits/codex-fabric12-probe.json`
pins code, device ISA, executable and the synthetic prior. Direct and
split use the same producer; only split appends the consumer. Two masked
builds reproduce the same executable and assembly. One vector store in
the producer; two vector loads, two packed additions and one vector store
in the consumer (`tools/fabric12/probe.py:compile_only`, `chain.cpp:produce,consume`).

| Elements | Expected extra EA requests | Predicted chain minus direct |
|---|---:|---:|
| 2²⁴ | 3,145,728 | +73.574 µs |
| 2²² | 786,432 | +19.651 µs |

These **synthetic priors only** come from a 16-byte incremental stream
per element at 3,733,587 B/µs (`tools/add11/price.py:bandwidth`,
`graph/busyrate9/stream.json:stream_us[-1]`) plus the single Origami
launch in F0. No held-out prediction uses that prior bandwidth. The
calibration uses the non-profiled paired difference from 12 mirrored
blocks and the independent six-visit counter median. Keep all visits;
wrong lane, binary, count, order or fifth-call waves invalidates the
chunk. `tools/fabric12/control.py:binding,locked,run`,
`tools/fabric12/calibrate.py:events,requests,receipts`. Commands from
F0; `pool.sh run 24` followed by `pool.sh run 22` on the same GPU. Check
HOLD before each chunk, then release to the other queued work. The
workstation only compiled and replayed under a mask; HARNESS_DB unset.

**Staging amendment, before any dispatch.** `a8832f072f7` reached origin;
the nested `git ls-remote` in `tools/fabric12/control.py:stage` failed
host verification in the user namespace before creating a snapshot. No
host-key override. Run the Git-only export in the normal namespace with
HIP hidden by environment (`tools/fabric12/pool.sh:stage`). Neither the
compiler, replay nor smoke loses the device mask. Re-freeze with only
the shell digest changed. Same binary, predicted values, guards and queue.

**Loader refusal, before any kernel.** ACK 06:35:36 PST clock rule: wait
at least 60 s from push, no clock corrections. `3ceb3141e12` pushed at
06:35:22 PST and staged at 06:36:28. A locked invocation reached the gate
but the loader rejected `__isoc23_strtol@GLIBC_2.38` before `main`
(`orchestration/ledger/fabric12-loader-refusal.jsonl:2,4`; private gate
stderr SHA-256 `9f99d6018654cc0df149ee3d6f2408785c399ecd4ea58cb288c032f9755df422`).
No output, events or counters. Replace host `atoi` with an exact choice of
the already validated strings (`tools/fabric12/chain.cpp:main`). Device
assembly SHA-256 unchanged; `objdump -T` no longer requires that symbol.
Re-seal the new host binary and source, unchanged priors and queue.

## F3. Independent calibration [measured; no GEMM]

`70621259ae00f4481d58c34211b68c7936816700` pushed 06:39:07 PST. At
06:40:14 HOLD stopped staging before remote extraction. Staged again
after release. `tools/fabric12/pool.sh run 24` then `run 22`, MI300X
M3000100, gfx942, 304 CU, 750 W, ROCm 7.2, locked GPU 2. Both gates exact
(67,108,864 and 16,777,216 FP32 checks). Six request visits and 12 paired
event blocks per size. All retained. Time = unprofiled µs; Δ is the
median **of differences**, not a difference of medians. SD across blocks.

| FP32 elements | Direct | Chain | Δ (SD) | Frozen prior | Q observed / nominal |
|---|---:|---:|---:|---:|---:|
| 2²⁴ rate | 16.035 | 91.748 | +75.716 (1.001) | +73.574 | 3,145,888 / 3,145,728 |
| 2²² check | 6.369 | 34.915 | +28.447 (0.330) | +19.651 | 786,592 / 786,432 |

**Rate, not a physical bound.** At 2²⁴ the joint median differs by 160
requests. Use F1's replacement rule: effective write width `134217728 / 2097152 = 64`
bytes; read width `134217728 / 1048736 = 4194304/32773 ≈ 127.98047`
bytes. The single rate is **0.04942466275868452 reference cycles/request**.
At 2²² this predicts 786,472 requests and **+20.186 µs**. It misses the
observed Δ by −8.261 µs (−29.04%) despite a near-exact count. The fixed
mix is not enough to capture size dependence; do not add an intercept,
change the rate or use this check as a tuning point. No claim that the
floor improves held-out accuracy.

**Receipt and telemetry limits.** `orchestration/ledger/fabric12.jsonl:2,8,9,13,15,16`
records starts, hashes, metadata and zero exits; 8.80 and 8.95 seconds.
Boundary sclk/mclk on GPU 2 were 132/900 MHz, **not** active clocks;
2,100 cycles/µs is the fixed model conversion. `ptq pool-sample` returned
`unknown KFD ownership` during the transfer, so the sampler wrapper exited
nonzero even though the timed child completed. Kept the original ledger
prefix (SHA-256 `f5a5f86366e41a8cc224b0b604e3ab5357c14d3d050633adfe0568f2b1a4d6b8`),
appended just a real `ptq pool-sample fabric12-22` 26.958 s after exit
and verified the prefix. No time correction, imputation or rerun. The
before/after samples show 8/8 idle; `orchestration/bin/ptq:tranche_summary`
reports 80.47% / 100% pool idle. Sparse sampling missed the short work,
especially in the second chunk; do not infer concurrent activity or its
absence from those percentages. Both locks released, **no further queue**.

`graph/edits/codex-fabric12-control.json` pins both predictions and
observations; `graph/fabric12/captures.jsonl:1,2` has the compact raw
projection. `tools/fabric12/cpu.sh calibrate --write`, then `calibrate`
and `calibrate --raw` all reproduced `graph/fabric12/calibration.json`
and the ledger exactly (`tools/fabric12/calibrate.py:check,receipts,report`).

## F4. Pricing arm [implementation before descriptive replay]

Use `tools/fabric12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304`.
`tools/fabric12/pricing.py:inputs` checks both unchanged P1 blobs from
`671aebfb541` (taken at their original paths in `938031a1e00`) and
re-derives the profile only from the 2²⁴ branch of `86fa983422d`.
`pricing.py:bind,prices` takes every case in a native Float X3f GA2
addition plan or refuses. Only `replay.py:exposed` requests the revealed
L7 X2g transfer and the GA2-only projection of L8, after binding the
entire release. Never infer a launch from a kernel name: P1's
`tools/model12/pricing.py:bind,calculate` uses the packet validators
`tools/{xcov11,cover11}/wire.py:identity,bind,validate` and
`tools/perfwave9/protocol.py:validate`. Helper profile eligibility follows
P1, **not** a substitute implementation (`tools/xcov11/price.py:fallback`).

`pricing.py:components,debit` reconstructs the warm native pressure-clock
bill and weighted epilogue (`tools/add11/adapter.py:breakdown`,
`tools/add11/components.cpp:components`). It checks equality to Fp, F2 and
F2+GA3. A replacement must remove exactly the native post, then include
one profiled post and the incremental store term; a fallback must retain
the native post and have no replacement. No refill or clock change.
`pricing.py:extend` adds only a positive shortfall to T. P1's `default`
and `predicted_delta` are unchanged; **read the experimental forecast from
`rows[id].delta_pct["F2+GA3+fabric"]`**. `rows[id].fabric` audits requests,
the floor, paid components, the gap and signed delta in reference cycles.
Tests: `tools/fabric12/cpu.sh test` (31 passed) and `ruff check tools/fabric12`.
Next: `tools/fabric12/cpu.sh replay --write`, descriptive only; no revision
of the formula, constants, eligibility or panel based on activation.

## F5. Freeze to eval12 [X3f only, no fresh outcomes]

**Handoff.** Pin the commit introducing `graph/edits/codex-fabric12-fabric.json`
(SHA-256 `82504e86cf1af35ca0a1768a3a33f1f2c8db7fddca69e464cd8bef960ea1ad7b`).
The inputs include the unmodified P1 policy and executable Python source
at the canonical paths. Use that checkout with the pinned Origami builds
and Git objects from P1, including `671aebfb541`. From `polymorphic-tensile/`:

```sh
orchestration/bin/ptq check-frozen graph/edits/codex-fabric12-fabric.json
tools/fabric12/cpu.sh freeze
tools/fabric12/cpu.sh pricing "$plan" "$kernels" "$packets" --power-cap-w 750 --cus 304 > "$prices"
```

**Only eval12**, after FB registration and live D27, should run the last
line on FB. Pin the plan, kernels, packets, jobs, gate, builder and forecast
in your own pushed freeze before timing. Seed 12004. Use all eligible fresh
X3f native Float GA2 additions, kernel- and problem-disjoint, not a cut on
whether the floor binds. Primary: difference of medians of absolute
log(T/S) error, `F2+GA3+fabric` minus `F2+GA3`, paired body bootstrap
95% upper endpoint < 0. Controls F0 and zero. Keep the sign convention:
positive **time delta** is slower, negative **error contrast** is better.
No conditional enablement, candidate choice or library change here.

**Exposed activation, not accuracy.** Pricing code `196ccc2432f` was
committed and pushed before replay and is unchanged. The first audit
compared full method dictionaries and stopped on the first L7 row: P1
additionally emits `F1` (`tools/ga3_10/factorial.py:factorial`), not in
the five released fields (`tools/cover11/secondary.py:METHODS`). Fixed
only the audit to require all five **exact**, the exact extra key set and
a recomputed P1 F1 (`tools/fabric12/replay.py:exact`, negative tests in
`test_pricing.py:test_replay_requires_all_five_released_methods_and_extra_p1_f1`).
No price, input, record or eligibility changed to pass this check.

| Revealed panel | GA2 additions / bound | Floor binds | Median gap, all / binding (cycles) | Median / max change in delta (pp) |
|---|---:|---:|---:|---:|
| L8 X3f | 1,567 / 2,000 | 735 (46.90%) | 0 / 4,680.47 | 0 / +90.27 |
| L7 X2g, transfer only | 384 / 384 | 382 (99.48%) | 34,040.16 / 34,403.08 | +36.91 / +227.98 |

`graph/fabric12/replay.json:panels` records all five comparators exact
on both projections. L8: 1,175 profiled, 332 different helpers, 60 outside
profile. L7: all different helpers. A separate public-CLI run over the
GA2-only L8 plan (same ordered rows and packets, matching kernel subset
and digest) reproduced all 1,567 results including audits: compact rows
SHA-256 `34c44cccf62cf8a9d237c18e48f69bb8f9df85f495045e9aed279c3cac364669`.
Large positive corrections are a risk, especially on transfer. **The
2²² synthetic check missed by −29.04%** (F3, ACK R25–26); it changed
nothing. The candidate is a falsifiable hypothesis, not an adoption.

**Builder inputs.** `graph/fabric12/inputs.json` lists the pins, digests,
disclosed phase-11 labels and scores, independent controls, constants,
runtime bindings, code and background guidance. Supporting code under the
base tools tree also includes `attr11/{released,diagnostics,suite19}.py`,
`review{10_gate,11_attr}.py`, `eval10/score.py`, `perfwave9/{panel,score,stage,worker}.py`,
`add11/{price,reader}.py`, `busyrate9/{meter,forecast_d}.py`,
`graph_origami/{evidence,score}.py` and `splitx/forecast.py`. Interface
check only: `e5b70d78179:tools/eval12/plan.py:87,89,97` and its structural
code search. **No phase-12 panel, label or score file read.** Replay and
freeze commands run under the workstation device mask. Review-13 audits;
any held-out result and decision belong in a separate evaluator record.

## F6. FB request to codex-eval12 via steering, December 18, 2026

**Please register FB now (seed 12004, X3f only).** Use builder commit
`7b48310691b804fc8af1811450a850521bde457e` on `pt/codex-fabric12`,
verified on origin at 06:53:44 PST. After the D27 gate, from its
`polymorphic-tensile/` directory run:

```sh
tools/fabric12/cpu.sh pricing "$plan" "$kernels" "$packets" --power-cap-w 750 --cus 304 > "$prices"
```

Take `rows[id].delta_pct["F2+GA3+fabric"]`, **not** `predicted_delta`.
Freeze on the evaluator branch before timing. F5 gives the controls,
primary and evidence limits. ACK 06:55:34 steering and R33: no phase-12
outcome files, reveals or summaries used. The builder manifest and both
`ptq check-frozen` checks reproduce. At this pin, masked `cpu.sh sign`,
`calibrate`, `replay` and `freeze` all matched the published bytes;
`tools/fabric12/cpu.sh smoke` passed 44 suites, 1,575 tests in 113 s.
The 2²² prediction miss remains −29.04%; no rate change or adoption.

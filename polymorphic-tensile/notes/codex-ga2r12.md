# GA2 split removal on MI300X: which arm is mispriced?

**Closed December 18, 2026. H1 withdrawn before acquisition; no H2
candidate frozen.** The owner moved to the phase-13 hybrid product at
10:47 PST. The 10:54 steering instruction supersedes all probe commands
and scheduling below. Retain H0 as exposed evidence, the per-machine
verification tables and H2a as references only. See the closing decision
and `graph/codex-ga2r12/withdrawal.json`. Do not run the staged probe.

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

## H0 · To steering: the sign hole is on D8; the large error reduction is not

**Result [exposed only].** On the primary pool, the unmodified Fp8 clock
cuts median absolute log error from .240979 to .077049 on 814 X1 pairs.
But it calls only **3 of 94** resolved gains. The three calls win. **All
94 gains have fp8 or bf8 output**, outside R17. The other machine gives
the same warning: Fp8 captures 2/45, with one more unresolved call. The
S helper is not missing from the bill. On **every** resolved gain T costs
more in the model than in the measurements. This is a sign diagnosis,
not a claim that one specific T instruction caused the error.

**Replay [verified].** H−1 commands, then `tools/cover11/cpu.sh python3 -B
-m ga2r12.report` for the lightweight replay (`--write` once). ACK 09:04
and R130. `tools/ga2r12/exposed.py:load,replay,cell_name` matches the
evaluator's P1 signs, rechecks leave-one-out resolution and reproduces
every published removal price, including **all S and T cycles**, from
serialized packets. 815 pool P01–15, 239 Slurm S01–02. I also replayed
the 433 GA2 removals of the **already exposed SG**, separately as a
cross-check, not part of the contract totals or a new test. P09–11
use X1-F allocation with `GA2/…` stratum; S02 uses both X1-F allocation
and prefix. My initial strict prefix check refused the former before
publication. P05's lone BF16 x4p abstains from B; its P1 prediction is
**+87.149%** vs **+55.306%** frozen F2 = Fp = F2+GA3 (pressure, not a
post replacement). F2 and F2+GA3 equal F0 on all **1,053** FNUZ sweep rows.
Sources: `graph/codex-ga2r12/h0.json:evidence,sites.*.frozen_vs_F0`,
`h0-rows.jsonl:case=cov12-34466800b5288212` in the same directory,
`4f8659fc5d8:tools/cov12/route.py:bind`, `tools/model12/pricing.py:endpoint`.

### Which arm? [exposed, first-pass medians]

Let `eX = ln((cyclesX/2100)/first.median_us[X])`. Each entry is the
median of its own column. The last component of each triple is
`median(eT−eS)`, **not** the difference of two medians. Positive means
overpriced. `graph/codex-ga2r12/h0.json:sites.*.{allocation,outcome}`,
`tools/ga2r12/exposed.py:errors,describe`.

| Removal cell | n | P1 eS / eT / paired | B eS / eT / paired |
|---|---:|---|---|
| Pool X1 regular |333| +.011 / +.213 / +.227 | +.124 / +.273 / +.102 |
| Pool X1-F |481| −.327 / −.192 / +.248 | −.106 / −.045 / +.014 |
| Pool x4p |1| −.012 / +.266 / +.277 | abstain |
| Slurm S01 X1 |153| −.072 / +.216 / +.263768 | +.140 / +.297 / +.081723 |
| Slurm S02 X1-F |86| −.338 / −.234 / +.179 | −.162 / −.129 / +.030 |
| SG X1 |433| +.036 / +.244 / +.235 | +.190 / +.306 / +.107 |
| Pool resolved gains |94| +.059 / +.339 / +.279 | +.065 / +.340 / +.276 |
| Pool resolved slower |692| −.281 / −.079 / +.228 | +.060 / +.097 / +.021 |
| Slurm resolved gains |45| +.075 / +.379 / +.333 | +.078 / +.381 / +.330 |
| Slurm resolved slower |184| −.239 / −.033 / +.254 | +.079 / +.163 / +.046 |

On gains P1 is **high even on S** for 80/94 pool and 34/45 Slurm.
Median paired S and T biases are **+.594, +3.622 µs** on the pool;
**+.721, +4.164 µs** on Slurm. Contrast the pool slower rows: **−91.231,
−28.625 µs**. The clock raises the bills only +.30% S, +.14% T on pool
gains (median K 2,048; MN 62,976) but +39.97%, +14.52% on slower rows
(K 16,384; MN 3,784,704). Thus it often corrects a *relative*
undercharge of S on losses, without correcting T on gains. In regular
X1 both absolute arm biases can get worse while the ratio improves.
`graph/edits/codex-ga2r12-h0.json:measured_delta.sites.*.{gains,slower}`.

**Mechanism in the bills [exposed].** For P1 and B write
`T−S = (T−(S−P))−P`, `P = native_post`. The first term is the
modeled main-path penalty; the second is the explicit S post credit.
On the 94 pool gains the median S main / post / T are **9.316 / 1.768 /
13.158 µs** (P1) and **9.342 / 1.768 / 13.171** (B). The rowwise
main penalty is **+3.363→+3.339 µs**, still above the credit; the
net is **+1.492→+1.442 µs**. On 45 Slurm gains the main penalty is
**+3.865→+3.849 µs**, post 1.768, net **+2.090→+2.075 µs**.
These are separate column medians, not measured splits of S.

The price moves little despite a large change in the **modeled**
effective clock (pool gains, S **2.005→1.420**, T **2.073→1.834 GHz**).
The mechanism scales only arithmetic **before** overlap, not every
cycle. That explains why dividing the whole duration by the new clock
would give a different answer; it does not identify the limiting
instruction on the device. Sources: `graph/codex-ga2r12/h0-rows.jsonl:
cycles,ghz,native_post,observed,resolved` (divide cycles by 2,100),
`tools/add11/components.cpp:compute_parallel_reduction_latency` call,
`tools/busyrate9/held.py:price` and `handoff/origami-mechanisms/
0001-static-compute-clock.patch:compute_clock,tile_latency_impl`.

### Magnitude and sign [exposed, canonical observed]

Score `|ln(pred T/S) − ln(1+first.observed/100)|` on **all** pairs,
including unresolved. `first.observed` uses the median of paired block
ratios (`tools/splitx/score.py:paired`); e.g. S01 signed P1/B errors
are +.269589/+.081077 on that definition. Point differences below are
differences of medians on the same rows. Gate B abstentions to P1 and
apply only supported components in C. **No threshold tuning.**

| Cell | n | P1 | A | B | C | Δ A/B/C vs P1 |
|---|---:|---:|---:|---:|---:|---|
| Pool all |815|.241116|.228623|.077070|.071878|−.01249 / −.16405 / −.16924|
| Pool regular |333|.228623|.212569|.107288|.099913|−.01605 / −.12134 / −.12871|
| Pool X1-F |481|.260210|.248860|.066794|.061114|−.01135 / −.19342 / −.19910|
| Pool x4p |1|.276858|.258367|.276858|.258367|−.01849 / 0 / −.01849|
| Slurm all |239|.261524|.247537|.081058|.070206|−.01399 / −.18047 / −.19132|
| Slurm S01 |153|.269589|.257027|.086813|.079643|−.01256 / −.18278 / −.18995|
| Slurm S02 |86|.209335|.192605|.068292|.065525|−.01673 / −.14104 / −.14381|
| SG only |433|.235806|.226345|.115163|.113096|−.00946 / −.12064 / −.12271|

Calls = W+L+U. Precision = W/**all calls**, recall = W/**resolved
gains**; — is undefined, not zero. A never changes P1's call set, nor C
B's. `graph/codex-ga2r12/h0.json:sites.*.{all,allocation,support,matched,
cell,logic_file,batch,out,operands,outcome}` has counts and paired errors
**per file and per cell**, with each method's eligibility reflected by
`post_applies,clock_applies`. All rows in `graph/codex-ga2r12/h0-rows.jsonl`
(pool 1–815, Slurm 816–1054, SG 1055–1487) carry the measured median pair,
canonical label, costs, signed predictions, support and packet digest.

| Cell | Gains | P1=A calls: W/L/U; precision, recall | B=C calls: W/L/U; precision, recall |
|---|---:|---|---|
| Pool all |94|0: 0/0/0; —, 0|3: 3/0/0; 1, .0319|
| Pool regular |89|0: 0/0/0; —, 0|3: 3/0/0; 1, .0337|
| Pool X1-F |5|0: 0/0/0; —, 0|0: 0/0/0; —, 0|
| Pool x4p |0|0: 0/0/0; —, —|0: 0/0/0; —, —|
| Slurm S01 and Slurm all |45|2: 1/0/1; .5, .0222|3: 2/0/1; .667, .0444|
| Slurm S02 |0|0: 0/0/0; —, —|0: 0/0/0; —, —|
| SG only |90|6: 6/0/0; 1, .0667|8: 8/0/0; 1, .0889|

**Where it fails.** A applies to 232 pool rows (231 joint with B),
31 S01, 47 S02 and 32 SG: **zero gains on each support**. R17 would
raise every supported S post (pool median 11.426→20.349 µs); the write
floor binds on 213/232. Pool A abstains on 561 output types not profiled,
11 non-VW4 and 11 out of range; Slurm 147/9/5. On joint support C−B
is −.00983 pool, −.02420 Slurm, −.02188 SG. But A−P1 is **positive**
in three pool files (up to +.01509), and C−B in three pool files
(up to +.00884), one Slurm (+.00418) and four SG (up to +.07420).
Even on pool gains the B median predicted delta stays **+11.67%** vs
**−14.34%** observed; P1−observed bias +27.63 pp becomes +27.31 pp.
On pool slower rows +34.38 becomes +2.92 pp. B improves 68/69 pool
file medians, tying only the off-type file, and all 28 Slurm and 51 SG
medians. None of A/B/C reaches .16 recall on any whole panel.

**Screen vs sign [post hoc, per machine].** In the top half by ascending
predicted time delta, stable batch and plan order, P1/B/C capture **94/91/90**
of 94 pool gains (408 checks), **45/39/39** of 45 Slurm (120) and
**90/83/81** of 90 SG (216). B is **+2** gains at 30% on pool, **−2**
on each of the other two panels. Improved magnitude does not imply
improved ranking. These are edit counts, not a claim about verification
time or a new selector. `tools/ga2r12/report.py:rank,diagnostic`,
`graph/edits/codex-ga2r12-h0.json:measured_delta.sites.*.ranking`.

**R138–139, ACK and recheck [exposed].** T overpricing is *not* a gain
discriminator. Among resolved D8 losses too, T exceeds the first-pass
median in 188/439 pool, 60/92 Slurm, 253/284 SG (B: 266, 72, 271).
The minimum positive T excess on SG gains is only .00716 µs. At a 20%
budget P1/B tie 60/60 pool, 21/21 Slurm; SG 62/57. Source:
`graph/codex-ga2r12/h0-rows.jsonl:cycles,median_us,out,resolved,observed`,
same order as `tools/ga2r12/report.py:rank`. No threshold changes.

### What even a perfect S repair cannot explain [exposed bound]

Fix T. Move the S bill **anywhere between its forecast and its measured
first median**, with no overshoot. If `T_hat >= max(S_hat, S_median)`,
the predicted edit still cannot be a gain. Conversely `T_median < S_hat`
checks whether T alone, if exact, would be low enough. These are
inequalities on the resolved gains, **not** candidate prices. On all
these rows the two arm medians also have the canonical sign.

| Panel | Gains | P1 / B blocked at best S | Median best T−S gap, µs (P1 / B) | Measured T below S bill (P1 / B) |
|---|---:|---:|---:|---:|
| Pool |94|92 / 90|+1.165 / +1.175|92 / 92|
| Slurm |45|43 / 43|+2.081 / +2.068|40 / 41|
| SG |90|81 / 79|+2.049 / +2.071|87 / 89|

Even allowing different convex combinations of the four **bills** on
each arm, a necessary condition is `min_j T_j < max_j S_j`. With
common weights the stronger condition is `min_j(T_j−S_j) < 0`. No
search is needed. Even the looser bound admits at most **5/94**, **2/45**
and **8/90** wins, short of the **16, 8, 15** needed for >.16 recall.
Common weights cap wins at 3, 2, 8. This excludes a convex bill repair
on the exposed rows, not a new mechanism, a nonlinear rate change or
transfer to a fresh population. More S cost could mask a T overcharge,
but would often worsen the S estimate itself.

**Screen counterexample.** In stable panel order, smaller MN alone gets
**33/63/83/94** of the pool gains at 10/20/30/50% vs P1 **41/60/76/94**
and B **38/60/78/91**. A boundary tie permits 62–63 for area at 20%,
still above both. Slurm at 20%: area 28 vs P1/B 21/21; SG instead
favors P1/B, 62/57 vs area 51. This is a budget diagnostic requested
by S34–37's product question, not a fourth timing model or a cutoff.
`tools/cover11/cpu.sh python3 -B -m ga2r12.bounds` reproduces
`graph/codex-ga2r12/limits.json:sites` from the pinned H0 rows via
`tools/ga2r12/bounds.py:arm_limit,envelope,screen`.

**R149 [exposed, rechecked].** The measured-T inequality above is
sensitivity, not precision. Across **all** rows where `T_median < S_hat`,
the canonical W/L/U with P1's S are 92/28/20 pool, 40/8/4 Slurm,
87/51/18 SG. With B's S: **92/80/21** (.477 all-call), **41/32/5**
(.526), **89/149/19** (.346). Even giving B the measured T would miss
the precision target in two panels. Measured T is not an available
input or a precision ceiling. Source: `tools/ga2r12/bounds.py:supplement`,
`graph/codex-ga2r12/verification.json:sites.*.measured_T_below_predicted_S`.

**09:32 steering, superseded on pooling by S51 [exposed].** Use a **10% pair budget** for the
descriptive verification comparison. This was one of the H0 cuts, not
a threshold for pricing or a pass rule. On GA2 removals natural GSU is
always 2 (`tools/ga2r12/arms.py:geometry`), so the structural queue by
`(natural, MN, plan position)` equals area **exactly**. Uniform random
order has expectation `k*gains/n`. `tools/ga2r12/bounds.py:verification`,
`graph/codex-ga2r12/verification.json:sites.*.budgets`. Disregard the
earlier S41 cross-machine count diagnostic. At 5/10/20% **both** P1
and the queue reproduce `71ed6324567:notes/claude-steer-12.md:S51` Q1
for GA2 separately on each machine.

| Site | Budget | k | Random expected | Structural = area | P1 | B | C |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pool | 5% |41|4.73|16|29|24|24|
| Pool | **10%** |82|9.46|33|41|38|38|
| Pool | 20% |163|18.80|63|60|60|59|
| Slurm | 5% |12|2.26|7|10|7|7|
| Slurm | **10%** |24|4.52|15|15|15|15|
| Slurm | 20% |48|9.04|28|21|21|21|

The separate old SG at 10%: 8.94/23/35/35/35. On the pool B beats the
trivial queue at this budget but loses to P1. At 20% even P1 trails
the queue on both sweep machines. Q1's 10% P1 minus queue intervals
for **all** removals (not GA2 alone) include zero on both machines:
pool +.0078 [−.0901, +.0794], Slurm −.0484 [−.1940, +.0370]. Neither
B nor C warrants replacing P1 as a screen. H2a's screen comparison
stays descriptive; the joint test is magnitude and sign only.

## H1a · Independent synthetic service contract, before staging

**Historical protocol only. Withdrawn, not run.**

**Claim to steering.** On S-side payloads where a g=2 R17 rate exists,
is it a better prediction of the **incremental** post (including the
extra dispatch) than the native charge? Test the two frozen predictions,
not a newly fitted rate. `graph/edits/codex-ga2r12-probe.json:predicted_delta.shapes`
is the complete list. Positive cost P−W; **removing** P predicts its
negative. On 9 matched shapes, R17 predicts 4.98–28.00 µs, native
1.94–15.67 µs. No R17 price for any D8 shape. The same W producer runs
on both sides, so no write-floor difference and no second launch tax.

* **Draw.** `tools/ga2r12/probe.py:select`, `74278c8463c` exposed pool
  X1/X1-F only, distinct `(MN,M,N,allocated workspace bytes)`, VW4.
  Take first, lower middle and last lexicographically within each D in
  R17's element interval (f16/bf16/f32), and separately fp8/bf8 below
  and within that interval (12 diagnostics). 21 shapes, **no** outcome,
  K, residual, call or sign filter. Only the synthetic write and typed
  consumer use the GPU. Independent of any GEMM implementation or helper
  object. Native reference from the unchanged S post in H0; R17 from
  `graph/busyrate9/post-rates.json:slots` via `tools/busyrate9/post.py:estimate`.
* **CPU before GPU.** `tools/ga2r12/post.cpp:planes,reduce,Shape::gate`
  generates packed coalesced .25/.75 planes and exact 1–8 outputs with
  a unit scalar; it does **not** reproduce the whole epilogue. Masked
  `tools/ga2r12/probe.py:build` finds one vector-four store in W, two
  vector-four loads and one typed store per consumer, six wave64 entries,
  no spills. No library assembly edit or A/B, no pattern database.
  `tools/cover11/cpu.sh python3 -B -m pytest -q -p no:cacheprovider tools/ga2r12`
  passed 25 tests; `tools/model12/cpu.sh smoke` passed 1,709 tests, 47
  suites, 250 s (above the four-minute target).
* **Capture.** One idle builder GPU (2 then 3 preference), primary
  750 W pool, one chunk, hard outer limit 265 s plus 5 s grace. No
  acquisition on HOLD, low space, outstanding priority work or unverified
  binding. `tools/ga2r12/{control.py:run,acquire,pool.sh}` via ptq timed
  under ptpool. Exact two planes, output bits and padding on **all**
  shapes before and after timing. Unprofiled HIP events: 12 rotating
  WPPW/PWWP blocks, each slot 8 warm and 32 hot; report median paired
  mean(P)−mean(W) and fresh sample SD across blocks. Includes launch
  spacing and any producer/cache interaction, not a pure instruction
  cost. No deletion of adverse blocks. P = W followed by a consuming
  post. The producer's grid covers two planes, not a GEMM tile grid.
* **Attribution.** Separately capture 8 W→post pairs per shape with
  `--kernel-trace` (last 7 pairs diagnostic only: post duration, gap,
  combined interval); then 2 pairs per shape with `--pmc SQ_WAVES_sum`.
  For each capture, require the full ordered stream, single agent and
  queue, unique dispatch IDs and a bijection of six roles to **local**
  kernel IDs. No symbol matching. Verify every grid, width and **every**
  PMC dispatch's `SQ_WAVES = 4*groups`, even first visits. No counters
  as timers or cross-pass ID joins. `tools/ga2r12/capture.py:validate,dispatches`.
* **Decision.** Missing rows, bad receipt, incorrect gates, nonpositive
  service median or attribution failure reject the whole capture. No
  partial scoring, retries or calibration. Transfer passes only if the
  median of `|ln(predicted service / measured service)|` is lower for
  R17 than native across the nine and separately in **each** matched D.
  D8 diagnostic only. A pass plus lower paired error C vs B on joint
  support advances C with fallback; a failure drops the post component.
  Neither a synthetic pass nor H0 decides sign performance.

Commands in order, from `polymorphic-tensile/` with pool alias supplied
privately, no acquisition until the first two commands are committed
and pushed (probe SHA-256 `fa10b6bb7a13504a68c9e3b6848d47c7d7e07c51493e1104e448201804fefbe2`):

```sh
tools/cover11/cpu.sh python3 -B -m ga2r12.probe --write
orchestration/bin/ptq freeze graph/edits/codex-ga2r12-probe.json
tools/ga2r12/pool.sh stage
tools/ga2r12/pool.sh run
tools/cover11/cpu.sh python3 -B -m ga2r12.capture --write
tools/cover11/cpu.sh python3 -B -m ga2r12.capture
```

**Schedule update, still before capture.** S38 in steering's
`notes/claude-steer-12.md` reserves priority through about 10:15 PST.
The GPU-free snapshot is already staged at `47dd051f3e7` (push 09:21:41,
staged 09:21:55 PST). For a later checkpoint tip, substitute
`tools/ga2r12/staged.sh run` for **only** `pool.sh run`: verify the
published tip descends from that freeze, check the same seal and staged
digests, then issue the exact frozen remote command in the original
snapshot. `tools/ga2r12/control.py:binding,run` and the `ptq timed`
record still require that original pin. No new stage, build, schedule,
prediction or attempt. Check priority and HOLD again at release.

**R144 ACK.** `graph/codex-ga2r12/h1-publication.json` is the shared
origin push witness from `tools/eval10/release.py:origin_push`, verified
09:29:41 PST. This is Git-only; running a network fetch inside the
device-mask namespace failed, so I used ordinary Git outside it. No
timed command or remote capture was attempted by that check.

## H2a · Preregistered evaluation contract, before H1

**Phase-13 reference only.** No candidate, draw or live trial resulted
from this protocol. The original joint requirements are preserved below.

This fixes the test of whichever **one** structure survives H−1 and
H1a. Neither method nor test is an authorization to time fresh rows in
phase 12. `tools/ga2r12/trial.py:draw,join,evaluate` is a CPU adapter
for an independent phase-13 evaluator, not a timing harness.

1. On the first new stock gfx942 release designated and pinned blind
   in phase 13, enumerate **all** reachable static X1 scalar FNUZ
   GA2 natural 2→1 removals (regular + X1-F allocation), batch 1,
   protected USO1, 304 CUs. No forced splits, additions, substitutions,
   alternative shapes to fill a quota or exclusions by prediction.
   One primary pool machine, M3000100 at 750 W. Use the existing D27
   selector and serialized packet contracts, including the identical
   incumbent, workspace/GSU closure, and all four untimed gates per arm.
2. Evaluator seals the full parent, alias catalog and exclusion manifests
   **before** pricing. Start with `tools/eval12/history.py:history`,
   union every phase-12 registration, reserve, rejection, gate and
   exposure through closure (both sweeps, SG, SG2, LK **parent**,
   ST-F, K2, FB, builder proofs and all other attempts, timed or not),
   earlier calibration and any intervening exposure. Close across old
   and new catalog by numeric UID, symbol, padded or stripped main text;
   exclude problems separately. No leakage even through an unselected
   alias. Completeness is an independent audit obligation; a nonempty
   exclusion list alone is not proof. `tools/sk11/fresh.py:include,close`,
   `tools/eval12/history.py:check`, `tools/eval12/screen.py:components,choose`.
3. Use SG's file-first, stable hash draw (`removals`, seed **12001**),
   one fresh problem and alias component each, up to 1,000. Minimum
   **500** (one L4 direction cell; `notes/codex-cover11.md:D16`),
   no top-up. Register the whole draw, all D27 gates, then freeze and
   push all P1 and GA2R prices and launch digests **before** first
   timing. Keep supported-structure abstentions at P1 in the primary.
   Same-card fresh-process repeats only per `tools/eval11/registry.py:replicas`
   (`GA2R13`, one `GA2/g>1` noise cell), not extra observations. Follow
   `tools/eval12/audit.py:validate,labels,commitment` and reveal discipline.
4. All firsts in plan order, including unresolved. Canonical
   `first.observed`, leave-one-out floor and confirmation unchanged
   (`tools/eval10/score.py:resolve`). Two **jointly required** primaries:
   10,000 paired body draws, percentile 95%. Upper bound of difference
   of median absolute ln-ratio errors GA2R−P1 **< 0** (seed **13021**,
   `tools/eval10/score.py:contrast_test`). SG removals-only sign lower
   bound **> 0** vs always slower (seed **13022**, `tools/eval12/score.py:sign_test`):
   +1 per called resolved gain, −1 per called resolved loss, else 0,
   mean over all. Call iff unrounded percent < 0. Point precision
   `W/(W+L+U) > .51` **and** recall `W/resolved gains > .16`.
   Undefined or equality fails. Report the paired net vs P1 (seed
   **13023**), cells, files and 10% capture vs P1, structural, area
   and random descriptively; no alternate primary or budget rescue.
5. Insufficient supply, unverifiable disjointness, a missing price,
   gate, identity, receipt or incomplete registration means **untested**,
   not a partial success. Failure of either primary means **decline**.
   In both cases retain P1, no re-draw or tuning. Even a joint pass is
   a forecast result, not blanket permission to change kernels.

**CPU checks.** Full masked H0 price replay reproduced all 1,487 rows
at 09:32. The draw fixture initially expected the same history digest
with and without aliases; corrected to require **different** closure
hashes and identical selections. 37 tests passed, including transitive
aliases, insufficient supply, exact threshold equality, failed sign
despite better magnitude, label corruption and unresolved calls. No
phase-13 panel was read or drawn.

**R154–155 ACK.** `trial.join` consumes audited inputs. It cannot
prove D27 eligibility, catalog completeness, USO, allocation class,
disjointness or disclosure chronology. These require the independent
stock-selector, alias, packet, four-pattern and push witnesses above.
`tools/ga2r12/pricing.py:clock_projection` takes only one bound row,
its kernel directory, the exact S/T packet pair and the P1 quote.
It checks the active X1 native-post assumptions and projects the same
two Fp8 bills used in H0. Other regimes abstain; corrupt launches or
inconsistent prices are errors. This is the common component of B and
on-clock C, **not** the H2 decision.

The H0 masked replay with this check passed at 09:47:49 PST: identical
Fp8 endpoints and percentages on **1,486/1,486** X1 pairs, explicit
abstention on x4p. 43 masked unit tests, including three wrong grids,
changed price, changed digest and direction checks; masked smoke passed
47 suites / 1,740 tests in 131 s. This is CPU reproducibility only.

**R163–165 ACK.** The projection is a consistency check, **not** an
independent derivation of Fp8. The independent evaluator must rerun
`tools/model12/pricing.py:bind,calculate` against the actual packet and
kernel bytes, verify the sealed outputs, and perform D27. For H1,
`tools/cover11/cpu.sh python3 -B -m ga2r12.post_result` links a **complete**
`ga2r12.capture` to the unmodified forecast and verifies the D13 raw
push-to-start margin (use `--write` once). Two new synthetic unit tests
cover wrong releases, metadata, cut-short samples and the 60 s boundary.

**D31 ACK, before H1.** After 10:15 PST the one-lane probe may coexist
with E1b on a different GPU. No HOLD creation, no access to E1b's lane,
no interruption. P18/P17 timing is deferred by steering. The GPU-free
preflight matched the frozen binary and source plan at `47dd051f3e7`;
the pool clock read about 52 s behind the workstation. Preserve raw
times on both clocks, not an offset-corrected publication margin.

**Trial adapter.** `tools/ga2r12/trial.py:draw,join` requires the X1
ABI and canonical decimal strings for numeric UIDs in the predecessor
sets and the alias catalog (`tools/eval11/stream_plan.py:keys`). Mixing
encoded UIDs or integers with strings could otherwise miss a collision.
46 masked tests passed, including rejection of that mismatch. This does
not certify the completeness of any future catalog or registration.

**D32 ACK, still before H1.** P18 timing now **precedes** the E1b
continuation. Wait for P18 to finish and release HOLD, and respect the
10:15 PST boundary. `tools/ga2r12/decision.py:qualify,contract` encodes
the H−1, H1a and H2a rules before capture. Clock support is 814/239,
joint support 231/78, pool/Slurm separately. A missing H1 result is not
a successful transfer. SG and the queue diagnostics have no vote. Both
possible H1 outcomes are covered by fixtures; 47 masked tests passed.

**H1 admission log, no measurement.** P18 cleared before this check
(`03ab9663035:sessions/codex-sweep12p/STATUS.md`). At 10:16:05.884–
10:16:08.559 PST (remote bracket 18:15:12.809–18:15:16.675 UTC), HOLD
was absent with 135.67 GB free. An initial shared-script availability
snapshot showed both candidate lanes, but the **frozen**
`tools/ga2r12/control.py:run` refused `no idle builder lane` before the
first sample, `ptq timed`, lock or GPU command. The local copier then
exited 23 on the absent ledger. Two read-only checks at 18:15:29 and
18:15:56 UTC confirmed **neither ledger nor result exists**. The shared
and frozen ptpool scripts have different digests; whether state or the
probe differed is not established. No retry loop. Only a newly verified
idle window with the frozen probe can admit the first acquisition.

**10:20 steering ACK.** At 10:18:20 PST a separate read-only readiness
check saw lanes 1–7 available in the staged `ptpool gpus`, but then
`tools/perfwave9/worker.py:empty(2)` rejected utilization. It did not
reach `staged.sh run`. KFD ownership or load may be transient; this is
not evidence of which process was responsible. No change to the frozen
checks. Next window: **one attempt only** when sweep12p publishes E1b's
end. P17 timing waits six minutes at most. No transfer on refusal.

**CPU interface.** `tools/ga2r12/pricing.py:clock_quotes` binds and
replays the parent and returns clock-stage quotes with both signed cycle
differences, percentages and explicit abstentions. A missing parent is
not a valid fallback. S51: `tools/ga2r12/bounds.py:verification` now
rejects mixed sites and `verification.json` schema 2 removes the retired
combined diagnostic. All site results are unchanged. 49 masked tests
and Ruff passed. No decision based on a partial probe.

**H2 constants, verified before H1.** `tools/ga2r12/decision.py:anchors`
checks the P1-era freeze registry, L4 calibration commitment, original
profile commit `4fc318fa855` and raw receipt. A direct masked
`tools/cover11/cpu.sh python3 -B -m cover11.array replay 7ba41fb4d256643649c7d3005bfc46925e6add8b`
reproduced `graph/cover11/fp8-array-rates.json` SHA-256 `1c4fc138dbae…`
from `orchestration/ledger/busyrate9-fp8-array.jsonl` (`8dd5eeab1627…`).
Use its nonmonotone GHz table **as measured**, e.g. at 304 groups the
rate rises from .91018 to 1.15087 GHz between pressure 1 and 4. The
pressure index is `512 * modeled warm L2 miss bytes / padded FLOPs`;
the spatial coordinate is the main grid, not the post grid. Linear
interpolation, clamped at the end knots, pressure then grid. No clock
reading from the exposed GEMMs or the synthetic post capture feeds this
table. Sources: `tools/cover11/price.py:pressure,clock`,
`tools/busyrate9/neighbors.py:rates`, `handoff/origami-mechanisms/
0001-static-compute-clock.patch:compute_clock`.

The full masked CPU replay at `1e94a63c906` checked all 1,487 clock-stage
quotes against H0; both signed costs and percentages reproduce. The
P05 abstention retains P1. 50 masked tests and Ruff passed, then masked
`tools/model12/cpu.sh smoke`: 49 suites, 1,824 passed in 170 s. No
additional pool access while the priority window is reserved for E1b.

**Trial integrity, before any prospective data.** The evaluator adds
`kernels_sha256` and `packets_sha256` to `tools/ga2r12/trial.py:draw`'s
registration. `trial.inputs` checks the digests and binds the directory;
`trial.registered` checks plan order, repeat roster, zero overlap receipt,
and direct cross-aliases such as a padded body matching another stripped
body, before pricing and again at `trial.join`. This does not replace
replaying the draw on the full sealed catalog or authenticating the
published registration, packet and gate evidence. 52 masked tests pass,
including modified packets, changed kernel bytes and a false zero-overlap
claim with colliding texts.

## Closing decision · H1 withdrawn, H2 declined

**Disposition [owner direction, 10:54 PST].** The hybrid product effort
superseded this analytical study. **H1 was not run.** The pre-lock
refusal and later read-only check above were not measurements. D33
corrected the earlier inference about ownership: steering observed the
E1b owner on GPU 0 only. The reason for the refusal is unknown. No GPU
lock, dispatch, counter capture, timing window or partial score exists
for H1. The six-minute reservation is released. The original forecast
at `47dd051f3e7` is retained for provenance, not authorization. R17
transfer is **untested**, not a measured failure.

**No GA2R freeze.** A cannot change the sign of any exposed gain: none
is on its support. C improves on B on joint support (pool −.00983,
Slurm −.02420 median absolute log error), but has no independent H1
transfer evidence. B alone met the H0 magnitude and pool net-hit screen;
the owner closed the study before H2. The clock projection is therefore
an exposed comparator, not an adopted rule. Do not infer a sign pass or
create `graph/edits/codex-ga2r12-ga2r.json` from these results. No fresh
GA2 removal was drawn or timed. `graph/codex-ga2r12/h0.json:sites`,
`graph/codex-ga2r12/limits.json:sites` and the H2a contract remain
available for a separately authorized study.

**Product implication [exposed only].** Keep same-incumbent device
verification. Fp8 cut pool X1 median absolute log error from .241 to
.077 but called only 3/94 gains; on Slurm it called 2/45. At a 10%
verification budget the structural queue (= area), P1 and Fp8 captured
33/41/38 gains on the pool (random expectation 9.46) and 15/15/15 on
Slurm (4.52). At 20% the queue beat both on each machine. The clock
improves the size estimate, not enough to justify a zero-shot sign gate
or replacing P1 as a screen. Use the simple queue as the comparison
for the hybrid product (`graph/codex-ga2r12/verification.json:sites`).

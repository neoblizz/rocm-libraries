# Where do split-price residuals come from on the exposed MI300X panels?

**Result, December 18.** The split edit has two different routes to a
gain. Among the original gains that still win under profiling, **163/169
GA2 removals need the helper saving**, whereas **183/183 GA3 removals
save busy cycles without better service**. None of the 435 original
resolved gains has matched dispatch GHz. These data cannot establish
that a frequency change explains a single winning sign (T17).

* **Pressure (T5, T9, T11, T14):** measured main EA reads are not a
  reliable substitute for modeled A/B misses. Extra total EA requests
  order underprediction on GA2 additions, not removals. No traffic tax.
* **Clocks (T7, T8, T12, T15, T16):** 394/8,203 matched pairs. Good
  levels do not imply good changes. Reuse tracks L4 levels better than
  Fp8; the all-body latency score can prefer Fp8.
* **GA2 asymmetry (T5–T7):** on L4 removals the Fp8 main price change
  helps despite the relative helper charge moving the wrong way. On
  additions it gives almost no main correction and shrinks an already
  small relative helper charge. The absolute native helper bill is fixed.
* **Next test (T10):** compare Fp8 to the stronger reuse control on
  fresh scalar-scale fp8 GA2 removals, separately testing the physical
  clock explanation. Do not change the price or deploy a decision rule.

Start with `graph/attr11/atlas.json` and `graph/attr11/README.md` for
18 panel × GA × direction cells and their 145 exact A/B/output type
rows. `graph/edits/codex-attr11-observed.json` binds the frozen same-body
predictions, prior timing labels, diagnostics and ranked hypotheses.
This is **exposed attribution**, not a new held-out result. T1 is the
original contract; T18 gives accounting and replay.

**Separate extensions.** T19–T26 and T30–T33 check four more revealed panels
(`graph/attr11/t19/README.md`). On GA2 additions the total-EA ordering
survives even the packed-A price tie. Float GA3 removals reverse the
earlier sign. T27–T29 address **workspace removal, not GSU**, on L15
Double SK3 (`graph/attr11/t27/README.md`). On 167 parallel profiles the
main gap is larger than the relative conversion gap. Work falls, service
worsens and total EA usually rises. The later **T34** tree-only budget
finds a negative main gap with no conversion and mixed traffic signs
(`graph/attr11/t34/README.md`). T36 repeats the exposed L15 window:
median absolute movement **.00923 ln(T/S)**, about 0.93% in ratio
terms (`graph/attr11/t36/README.md`). No new timing labels.

## T1. Claim and command for S13, before acquisition (December 17, 2026 PST)

**Scope.** Diagnostic census only. No price, constant, structural edge,
kernel, or enablement change. All paths relative to `polymorphic-tensile/`.
Bind the first-pass ST labels, registered packets, blind gates and peer
receipts at eval11 `5ec85535795` (A 310, L3 2,000) and `b05982c6137`
(L4 2,000, L5 2,000, L6 1,893), **8,203** bodies. No other labels. See
`notes/codex-eval11.md:E18,E29` at those pins. Keep S's incumbent,
strict USO, launch geometry rule and native code objects; T sets GSU to
2 if 1, else 1. Use the frozen per-configuration Origami endpoint bills
and their original T/S deltas; no other solution. Contrast log time
ratios, positive = slower. Residual = observed minus forecast. No new
timing label. Split additions and removals are different incumbents.

**Questions and predictions.** All bodies stay in the denominator;
report evidence coverage and refusals separately per metric. Show panel
× GA × direction, and within these by operand and output types, without
pooling cells for the primary comparisons. Report medians, ranks (ties
averaged; constant or insufficient support = undefined) and counts. For
the four L4 GA × direction cells give descriptive 95% paired body bootstrap
intervals on the main traffic correlations and price contrasts (10,000
draws, sorted IDs, seed 11114, re-rank each draw). No familywise claim.

1. **Traffic (a).** Does the pressure input match main fabric reads?
   `D = 2 tiles MT0 MT1 ceil(K/DU) DU`, tiles including batch once. Compare
   `512 misses/D` (Origami bytes) with `512 EA_read_bytes/D` at S, T and
   in T−S: level, median absolute gap, Spearman, and measured traffic
   on predicted zeros. A: Fp where active; L3: Fp-reuse (request counts
   only); L4: Fp8 and Fp-reuse share the input. L5/L6: only an implied
   input, **not** a pressure treatment. See `tools/busyrate9/reduction.py:pressure`,
   `701bd89a9fe:tools/cover11/price.py:pressure,endpoint`. Integer D counts
   padded operations. Rival: full traffic including writes and GA2 post.
   Expect the split arm to generate more partial traffic and the paired
   change in total EA requests per million D to order positive residuals
   more strongly for F0 than for the pressure bill. Also check main reads,
   measured-minus-model read change, hit fraction, TCP→TCC, writes and post
   separately. No address attribution, no assumed request width or HBM claim.
2. **Clock (b).** All 8,203, both mains. Compare measured GHz to frozen
   pressure (A Fp, L3 reuse, L4 Fp8 and reuse), F0 and nominal 2.1 GHz
   wherever defined. Endpoint median absolute log error and signed change
   `log(T/S GHz)`, separately; rank the latter against prediction. Expect
   better levels than nominal but weak changes (`notes/claude-steer-10.md:S27`).
   Distinguish single-end support from paired; no short-dispatch GHz claim.
3. **GA2 asymmetry (c).** L4 500 additions and 500 removals. Reproduce
   Fp8−F0 difference of median absolute log errors and the *signed*
   residual and price shift. Test whether removing the split loses main
   parallelism (a fall in busy service) while adding it pays more for
   post and workspace, rather than assuming opposite clock changes explain
   both. Show grid, pressure, main and post traffic, main work, service,
   supported clock and duty, post fraction and price shift by direction.
   Compare GA3 and the other panels as diagnostics. No counterfactual
   substitution of measured time or hardware readings into a price.
4. **Signs (d).** All 8,203, sign split on eval11 `resolved` and first
   `observed` (8,064 resolved per E18/E29), unresolved separate. Compare
   T-faster against T-slower within each cell, always-slower comparator
   and predicted-gain precision. Expect gains on additions to accompany
   better main service and on removals to accompany saved work/traffic
   or post. Report directional frequencies, medians and sign concordance
   with profiled full dispatch sums. No threshold search or selector.

**Instrument and decomposition.** Two traffic passes on **6,203** bodies
(A/L4/L5/L6); join add11's L3 **2,000** by ID and packet hash, never
reprofile their fabric. Both passes include SQ waves and TCP total and
TCC-bound reads/writes. R: TCC EA0 reads, 128 B bubbles, 32 B reads,
EA0 writes. W: TCC hits/misses, EA0 writes and 64 B writes. Use the
ROCm 7.2 `counter_defs.yaml:FETCH_SIZE,WRITE_SIZE` accounting of
`068b9378bfc:tools/add11/p4_score.py:size` and the A4 copy and launch
controls (`tools/add11/attribution.py:control`). Report widths only if
the two widths × two sizes validate within 5%; otherwise requests alone.
R gives simultaneous R+W requests; byte totals combine separate passes,
not a single dispatch. Use median of six paired differences for request
changes, endpoint medians for levels; refuse that pass's pair on any
sampled wave mismatch or impossible size mix. Keep negative differences.

C: all **8,203**, `tools/ga3_10/clock_run.py:SCHEMA` (per-XCD GRBM count,
GUI active, waves, summed SQ busy CU cycles Q). Same six alternating
ST/TS blocks as R/W, sample last of five calls after all four fingerprint
checks; verify packet, command, geometry, stages and order via
`068b9378bfc:tools/add11/reader.py:witness,visits`. Revalidate per GPU
and chunk using `tools/ga3_10/clock_read.py:calibrate,instrument` (stamped
16/64 loop offsets, independent 1,024 loop check ≤5% GHz and ≤.05 duty
error at all four fills). Require correct waves, valid busy counts and
positive Q. For clocks use positive corrected counts, mean ≥262,144
cycles, 1.05–2.31 GHz and duty in [0,1.05] per `tools/busyrate9/gemm.py:classify`.
Require ≥4/6 valid visits (both arms same block for a pair), report
all-six sensitivity. Refuse unsupported instruments, no rescaling.

With C main profiler ns and P post ns (0 if absent), decompose each
valid paired log change exactly, then average within body:

```text
Δlog(C+P) = Δlog Q − Δlog[Q/(304 C)] + Δlog(1+P/C)
Q/(304 C) = duty × GHz  (separate only on calibrated support)
GHz = mean_XCD(GRBM_COUNT − offset) / C
```

The service product does not identify either factor. Post fraction is
not launch overhead. Profiled dispatch durations are diagnostics only,
not replacements for original unprofiled observations. No claims of
causality from this accounting identity or a rank correlation.

**Commands / done.** From this directory, private pool variable set,
HIP-linked CPU work masked (`unshare -rm`, bind `/dev/null` over
`/dev/dxg`). Pin the binaries, input hashes, per-body predictions and
this contract with the commit adding the forecast. Use the primary
750 W pool only, every free lane, `ptq timed` → `ptpool.sh run` through
`tools/perfwave9/worker.py:pool`; check HOLD before every chunk and under
lock. Keep chunks under five minutes even without a waiting forecast.
First cases count, no replacements; only technical failures can restart
with a distinct receipt. Preserve raw receipts privately, import ledger
events via ptq, include cap, SKU, clocks, utilization, dispatch refusals
and run hashes. No library changes or assembly A/B. `HARNESS_DB` unset.

```sh
bash tools/attr11/prepare.sh
tools/attr11/cpu.sh python3 -B -m attr11.plan --write
orchestration/bin/ptq freeze graph/edits/codex-attr11-forecast.json
# Commit and push; check steering acceptance and origin before acquisition.
orchestration/bin/ptq check-frozen graph/edits/codex-attr11-forecast.json
orchestration/bin/ptgate pool
bash tools/attr11/queue.sh
tools/attr11/cpu.sh python3 -B -m attr11.read --write
tools/attr11/cpu.sh python3 -B -m attr11.atlas --write
```

First rows by 00:30 PST December 18, finish by 06:00. Publish a graph
record, mechanism atlas and ranked phase-12 falsifiers (fresh panels,
arms and primary contrasts), not a new held-out or enablement claim.

## T2. Publication and controller amendment (before W or C collection)

T1 accepted at 22:23:41 PST. Freeze `c5c4bde745e`, SHA-256
`143816c87804…` on both ends. CPU replay of every forecast byte and
all 8,203 identities passed. Baseline smoke 906 tests in 34 suites. First
eight L4 R receipts returned on six available lanes (0–2, 4–6), 9.26 s;
eight gates and six paired visits per body, no sampled wave mismatch.
W attempt 1 **never released**. While PTQ workers appended start events,
the reader saw a partial JSON line. All eight workers exited nonzero;
no control or case ran. Keep the failed run and start W again at index
zero under a fresh ID. No R rerun. See `tools/attr11/run.py:locked` and
`orchestration/bin/ptq:append`. Take a shared lock during that read;
seal just the runner in `graph/attr11/ledger-read.json` with PTQ and push
before resuming. Original forecast, jobs, experiment and rules unchanged.
Stage once with `bash tools/attr11/queue.sh stage`, run `pilot` then `all`
(resumes the same ordered ranges). Raw receipts on the pool under the
session data directory. No overflow authorized or used.

## T3. First receipts [measured, not a score]

`399a0cace09` passed the original PTQ check and the additional T2
seal. W attempt 2 lost a lane to another pool worker before getting
any lock; no dispatch. W attempt 3 and C attempt 1 on the first eight
L4 bodies both succeeded on lanes 0–7. All eight clock controls passed.
`graph/attr11/attempts.jsonl` records pre-release failures only. For
each completed chunk `graph/attr11/runs.jsonl:metadata.start.gpus,started,
metadata.end.ended` gives lanes and pool UTC intervals, including the
locks. `metadata.before`/`after` are nested under start/end respectively.
Boundary clocks are not dispatch clocks. Rows 4–6: three consecutive
448-case R chunks used all eight lanes for 114.4, 114.9 and 113.5 s;
25 invalid pairs, not replaced. Zero-use samples 8.2%, 7.7%, 9.0%.
The pool queue can occupy all lanes without overflow; timed suites
have priority. Raw data remains on the pool; a private memory-backed
local mirror avoids filling the shared filesystem.

`tools/attr11/read.py:check_chunk,observe,controls` validates the original
PTQ receipts, counted launches, calibration and fingerprints before
reducing. `tools/attr11/physics.py:clock_terms,decompose` keeps short
helpers in the profiler sum but never assigns them main clock rates.
`tools/attr11/cpu.sh python3 -B -m attr11.read --partial --write --ledger`
imports events via PTQ; `--cached` reuses checked private chunks during
acquisition. Full replay without that switch is the final check.

## T4. L4 read pass complete [measured]

`graph/attr11/l4-r.jsonl:1–2000` has 1,965 valid bodies; the other 35
retain the mismatches or impossible size mixes (no replacement). All
read calibration sets passed. `tools/attr11/physics.py:traffic_terms`:
`counts` are S/T, optional Sp/Tp stage medians in frozen counter order
after dropping waves; `sizes` are medians of calibrated bytes computed
**before** reducing the visits, not a transform of median counters.
`change` = medians of six T−S request differences (EA total, reads,
writes, main reads, TCP→TCC reads, writes), including any helper except
for main reads. The last R range had one pre-release failure, retained
in `graph/attr11/attempts.jsonl`, then completed on all eight lanes.

S15/D22 acknowledged. The workstation guard in `tools/attr11/headroom.sh`
checks exact free bytes in addition to rounded GiB (require 4 GiB at
launch and each chunk; stop local work under 1 GiB). A steering change
stopped the queue between chunks, resumed at 22:48 PST; no disk refusal
since D22. No local builds, new timings, or other GPU hosts needed.

## T5. L4 pressure and traffic; L3 independent join [measured, exposed]

**The pressure input does not reliably order measured main reads.** On
GA3 additions the edited endpoint is actually anticorrelated (−.399,
95% [−.485, −.310]). Its 249 predicted zeros have median 4.23 measured
bytes per 512 padded operations. The price can help despite this: a
forecast improvement does not validate its presumed mechanism. Origami
counts warm A/B operand misses before MALL, not every read issued by a
main with a reduction; compare `596d61bbfae:shared/origami/src/origami/gemm_extensions.cpp:trace_panels`
(`traffic[0:2]`, especially lines 274–281, 307–312) and
`tools/ga3_10/forecast.py:references`, `tools/attr11/plan.py:endpoint`.
The counter has no operand filter. A nonzero measurement on a predicted
zero is not proof that any specific operand missed.

L4, 500 per row. S/T and change are Spearman for predicted vs measured
main reads, **not** vs the timing residual. EA Δ is median paired change
in total requests per million padded operations including GA2 post. The
last two columns rank that change against the signed timing residual.

| Cell | Valid R / W / both | ρ S / T / change | EA Δ | ρ F0 [95%] | ρ Fp8 [95%] |
|---|---|---|---:|---|---|
| GA2 add | 492 / 487 / 479 | .126 / .141 / .306 | +145.45 | +.591 [.529,.646] | +.649 [.592,.698] |
| GA2 remove | 490 / 483 / 474 | .159 / .281 / .155 | −1.82 | −.306 [−.395,−.212] | −.241 [−.335,−.145] |
| GA3 add | 488 / 492 / 480 | −.106 / −.399 / −.093 | +24.02 | −.201 [−.292,−.108] | −.174 [−.265,−.081] |
| GA3 remove | 495 / 487 / 482 | .062 / .160 / .157 | +2.22 | −.103 [−.206,−.0002] | −.131 [−.230,−.031] |

**T1(a)'s general positive ordering and attenuation prediction fails.**
Only GA2 additions show the expected positive ordering, and Fp8 makes
it stronger (paired F0 minus Fp8 −.058 [−.076,−.041]). F0 ρ is −.120
for main read requests alone, +.539 for reads including the helper,
+.613 for writes. With calibrated read+write **bytes** the corresponding
full-traffic ρ is +.569 (479 pairs). This implicates the split output
and post path, not just A/B pressure. GA3 additions' main TCC hit-fraction
change orders F0/Fp8 residuals +.655/+.573, while EA request ordering
is negative. A single positive marginal fabric cost is not identified.

The direct **main read** tests are more restrictive still. At T, median
absolute gaps are in bytes per 512 padded operations. The two rank
columns compare a measured read change or its excess over the modeled
change to the signed latency residual, F0 then Fp8. Neither orders
positive underprediction in any of the four cells. Small absolute gaps
and weak ranks can coexist, as on GA2 removals.

| L4 cell | T absolute gap | ρ read change | ρ excess read change |
|---|---:|---|---|
| GA2 add | .868 | −.107 / −.041 | −.152 / −.118 |
| GA2 remove | .130 | −.370 / −.483 | −.284 / −.217 |
| GA3 add | 2.127 | −.236 / −.212 | −.185 / −.174 |
| GA3 remove | .648 | −.073 / −.154 | −.327 / −.321 |

L3 joined the published 2,000 cases from `8e3d962cbb2:graph/edits/codex-add11-ea.json`
by ID, packet hash, direction, padding, partials and both frozen prices;
**no new L3 traffic**. 1,973 valid. All 48 A31 ranks reproduce within
1e−12 (`tools/attr11/released.py:add11,check_add11`). Same four F0
signs, +.631/−.384/−.252/−.169. No width conversion. L3 had no Fp8.

**Price-side asymmetry, T1(c).** On all L4 GA2 additions the F0 signed
residual is already +.249 (underprices T). Fp8 shifts predicted log cost
by median −.004, yielding residual +.271 and Δ median absolute error
+.01986 [.0081,.0341]. On removals residual starts at −.240 and becomes
−.082 (price shift −.060; Δ error −.15022 [−.1623,−.1385]). Medians of
differences need not equal differences of medians. This is a direction-
dependent correction on *different* incumbents, not evidence yet of
opposite clock movement. No price was changed.

**Evidence and replay.** `graph/attr11/{l4,l3}-traffic.jsonl:1–4`
are cell aggregates, rows 5–68 the same estimates split by exact A/B/out
types. Counts, signs, medians, missing support, zero strata, all declared
prices and contrasts are retained. `l4-bootstrap.json:cells` gives 10,000
paired re-ranked percentile draws per supported set, seed 11114, no
multiplicity correction. See `tools/attr11/traffic.py:read,write,summary,intervals`,
`tools/attr11/diagnostics.py:prices,draws,bootstrap_rho` and
`tools/attr11/released.py:prices,counters` for the scorecard checks.
From this directory run `tools/attr11/cpu.sh python3 -B -m attr11.atlas --traffic --panel L4`
or `--panel L3` to reproduce from tracked summaries and the pinned
published commits. `--write` creates missing outputs only.

## T6. Clock support and component accounting [implementation]

**No substitutions for short launches.** `tools/attr11/mechanisms.py:attach,clocks,clock_pair`
keeps valid single endpoints separate from the intersection of valid
blocks. Count each refused visit once; flags can overlap. Single and
paired comparisons use the median supported GHz in each arm. `change`
is log(T/S GHz), positive = faster clock, opposite to the **cost** sign
of `split.clock` in `tools/attr11/physics.py:decompose`. The two also
have different aggregations: a ratio of matched medians vs a mean log
cost on blocks with valid helper counts as well. `post_fraction` is one
minus the geometric mean main share on the split arm (GA3: zero).
`tools/attr11/mechanisms.py:components,signs` retains additive **means**
beside the preregistered medians; neither product nor sum decompositions
apply to marginal medians. `matching` on unresolved rows describes only
the raw sign, never score credit. Missing movements are not zeros.

**T1(c) arithmetic check, exposed CPU only.** We can separate the two
terms of the frozen native bill without changing it. For L4 GA2 take
the archived endpoint cost `B` and read the native parallel helper `H`
from the identical analytical backend. Verify each original total and
clock first. The charge includes modeled launch overhead
(`596d61bbfae:shared/origami/src/origami/gemm.cpp:compute_parallel_reduction_latency`);
the measured profile does not identify launch cost. On all C-valid
pairs check the identity below, separately by method. No new predictor,
threshold or measurement. Do not call a mismatch solely helper time.

```text
residual = (observed − profiled full)
         + (profiled main − Δlog(B−H))
         + (profiled post − Δlog(B/(B−H)))
```

**Scheduling.** A pool membership change at 22:58 PST led to a series
of empty or pre-barrier refusals. No counter was rerun. Admission now
queries the same frozen `orchestration/ptpool.sh:gpus` as the worker,
including its ownership test (`tools/attr11/queue.sh:admit,fetch`).
Refuse ambiguous ownership. Recheck all guards and allocate a new ID
only if there was no dispatch. Temporarily omit lanes that failed the
under-lock idle check for one chunk (`PT_REFUSED_GPU`), then offer them
again. `graph/attr11/runs.jsonl:15–16` show 280 cases on five lanes,
then 336 on six; `attempts.jsonl` retains the failures. No change to
the frozen worker, shots, controls, or 5-minute cap. No overflow used.

## T7. L4 clocks and GA2: where the correction goes [measured, exposed]

**The GA2 removal gain is mainly a correction to the predicted main,
not a better helper price.** On additions the mean main price barely
moves. The helper's *relative* charge shrinks even though it is already
too small vs the profile. This is arithmetic, not evidence that the clock
mechanism itself is right. No price changes.

T6 decomposition in log-cost units, **means** over the same C-valid
bodies in each direction. The last three contributions sum to the signed
residual before rounding. See `graph/attr11/l4-ga2.jsonl:1–2` (exact
type breakdown rows 3–42). These are not the all-500 median absolute
errors in T5, and the unprofiled minus profiled difference is substantial.

| GA2 / C n | Price | Billed main | Billed post | Main error | Post error | Observed − profile | Residual |
|---|---|---:|---:|---:|---:|---:|---:|
| add / 486 | F0 | +.1233 | +.2605 | +.0510 | +.1394 | +.0866 | +.2770 |
| add / 486 | Fp8 | +.1257 | +.2403 | +.0487 | +.1595 | +.0866 | +.2948 |
| remove / 491 | F0 | +.4893 | −.0915 | −.1619 | −.1043 | +.0505 | −.2158 |
| remove / 491 | Fp8 | +.3787 | −.0822 | −.0513 | −.1136 | +.0505 | −.1144 |

* Add: mean profiled work +.2200, service −.0457, main +.1743,
  post +.3999. Median grid 256→512. Median observed post share of
  profiled split durations 33.6%. On R∩C (479) EA Δ ranks Fp8
  **main error** +.446, post error only +.115, observed−profile +.290.
  The largest offset need not cause most of the variation.
* Remove: work −.1678, service +.4952, main +.3274, post −.1958.
  Median grid 256→128. Median split post share 14.9%. Fp8's mean main
  correction −.1106 helps, despite a +.0092 change in relative post
  charge in the wrong direction. The helper's absolute model cost does
  not change: its log share depends on the main cost.

**Verified replay.** `tools/attr11/native.py:helper,endpoint,extract`
hash-checks the phase-11 binding (Origami `596d61bbfae`) and links only
`tools/splitcost/native.cpp` to read `tools/splitcost/service.hpp:native_post_cycles`.
It reproduces **all 6,000** main-grid endpoint total charges and GHz
exactly: two endpoints × 1,000 GA2 × F0/reuse/Fp8. It checks the graph
closure against serialized launches and `5cc0145d92f:graph/cover11/held-l4.json:rows`.
`tools/attr11/asymmetry.py:costs,attach` checks the residual identity per
body. See `graph/attr11/l4-native.json` and `l4-native.jsonl:1–1000`.
`tools/attr11/cpu.sh python3 -B -m attr11.native` replays with the
existing phase-11 analytical build; `tools/attr11/cpu.sh python3 -B -m attr11.atlas --panel L4`
needs only committed files and the upstream evidence pins.

**Dispatch GHz on L4.** S/T support separately; P = ≥4 matched blocks,
P6 all six. Medians on P only. Δ is log(T/S GHz), not a cost. Level
absolute log error pools S and T on P with two entries per body.

| Cell | S / T / P / P6 | Measured S→T | Fp8 S→T | Median measured / Fp8 Δ | Δ ρ | Level error nominal / F0 / reuse / Fp8 |
|---|---|---|---|---|---:|---|
| GA2 add | 9 / 11 / 9 / 9 | 1.414→1.452 | 1.121→1.013 | +.010 / −.101 | .921 | .382 / .268 / .073 / .286 |
| GA2 remove | 51 / 130 / 51 / 49 | 1.475→1.846 | 1.111→1.581 | +.225 / +.337 | .220 | .219 / .198 / .045 / .189 |
| GA3 add | 18 / 42 / 18 / 16 | 1.363→1.390 | 1.133→1.033 | +.011 / −.106 | .143 | .424 / .301 / .032 / .252 |
| GA3 remove | 11 / 74 / 11 / 9 | 1.355→1.714 | 1.064→1.526 | +.235 / +.373 | .218 | .311 / .252 / .015 / .177 |

`graph/attr11/l4-clocks.jsonl:1–4`, `l4-c.jsonl:1–2000`,
`runs.jsonl:controls` and `l4-mechanisms.jsonl:1–4`. **89/2,000** pairs,
83 with all six. Long dispatches only: GA2 add paired vs unpaired
median original S timing 253 vs 16 µs. 48/49 calibration sets passed;
one invalid offset/busy control excludes all its 56 cases even from
service; no replacements. 1,944 main/service decompositions remain.
The paired subset favors reuse over Fp8 for level error in every cell,
**not** the same ordering as all-body latency error. GA2 add's high Δρ
is just nine points and its median Δ goes the wrong way. Removals have
faster clocks **and worse service**: median clock/duty costs −.216/+.683
on GA2 and −.227/+.633 on GA3, not evidence for extrapolating to short
launches. Thus a pure frequency explanation fails on this support.

**L4 signs.** No resolved addition wins. GA2 removal: 83/84 wins have
valid profiles, 78 also win there, and **74 of those 78** do not have a
faster main. Median post cost −.406 on wins vs −.122 on losses. GA3
removal: 65/66 profiled wins, but only 44 have a matching sign. Work
−.652 vs −.397 on wins vs losses; service penalty +.610 vs +.618.
There is no separate helper in those GA3 launch packets. The profiler
is useful for attribution but not reliable enough to relabel gains.
`graph/attr11/l4-mechanisms.jsonl:2,4` has counts and sign concordance.

## T8. Panel A and the sign denominator [measured, exposed]

**A is all additions, all resolved losses.** Of 303 GA3, 174 f32×f32
are controls (no Fp pressure input per `tools/busyrate9/reduction.py:pressure`).
Of the 129 active GA3, 127 valid R pairs give predicted vs measured
main read ranks **+.613 S, +.054 T, −.653 T−S**. EA Δ ranks the F0/Fp
residual **−.385/−.481**. Median absolute latency error nevertheless
falls .370→.279 on the active 129. Only two active pairs support GHz:
no broad clock-change claim. The seven GA2 have six R pairs, with EA Δ
ρ +.943/+.600; on six clock pairs Fp level error .103 vs F0 .347,
but Fp predicts a median −.186 clock change vs +.019 measured. Tiny
cells are descriptive only.
On those six GA2 pairs the measured S→T medians are 1.328→1.383 GHz
vs Fp 1.422→1.178. The two active GA3 pairs give 1.408→1.508 GHz vs
Fp 1.370→1.216. Active single-endpoint support is 6/7 (S/T) on GA2
and 2/53 on GA3. A controls are not evidence for pressure transfer.
`graph/attr11/a-{r,w,c}.jsonl:1–310` are distinct R/W/C measurements,
`a-{traffic,clocks,mechanisms}.jsonl:1–2` summarize by GA and rows 3–9
by exact types. `graph/attr11/scorecard.json:pressure_active_A` keeps the
active-only denominators. `runs.jsonl:21–23` used 6, 7, 8 lanes; all
calibration sets passed. R/W valid 302/307, profile terms 309.

**Correction to S12's sign examples.** The released `resolved` flags
and `observed` signs do not reproduce the sign counts in the initial
steering summary. E18/E29 **do** reproduce. L4 GA3 Fp8 is 913/975 vs
909 always-slower (20/40 predicted gains won), L5 GA3 Fp 1,405/1,466
vs 1,417 (9/33), L6 GA3 Fp 1,336/1,385 vs 1,345 (11/34). See
`b05982c6137:graph/eval11/l{4,5,6}-score.json:summaries.GA3.methods`.
Unresolved calls count against precision but not sign accuracy. This is
not a redefinition of noise or another comparison on new labels.

Across the exposed first passes, count the E29 GA2 reference F2+GA3
and GA3 Fp (L4: Fp8). This convention describes the frozen vectors, not
a proposed selector. The graph loses 29 net sign hits to always-slower
(7,600 vs 7,629 of 8,064), with **72/193** predicted gains confirmed.
That hides a +12 sign-hit difference on removals (2,376 vs 2,364 of
2,796) and −41 on additions (5,224 vs 5,265 of 5,268). **432/435**
resolved wins are removals. On additions there is just one hit in 48
negative forecasts; only three actual wins. No generalizable addition
win mechanism can be established from this census.

`tools/attr11/cpu.sh python3 -B -m attr11.scorecard` computes
`graph/attr11/scorecard.json:directions,by_mode,totals` from all 8,203,
not the profiled subset. `tools/attr11/released.py:prices` checks the
original scorecards (including gain buckets and median error) via
`tools/eval10/score.py:audit_method,gains`. `tools/attr11/scorecard.py:build`
checks direction sums and distinct bodies. All other prices remain
visible in the per-panel traffic tables.

## T9. L3 request-only read check [measured, exposed]

**All 859 valid T endpoints with zero modeled main miss intensity have
positive main EA read requests.** The GA3 addition inversion in T5
also appears here: ρ −.423 at T. A rank in requests cannot resolve a
byte width, address stream or source level of memory. In particular,
a modeled zero need not mean a launch was expected to have no output
or epilogue reads. No extra acquisition or pressure treatment.

| L3 cell | Main n | ρ S / T / change | T zeros | Median requests at those zeros |
|---|---:|---|---:|---:|
| GA2 add | 494 | −.030 / −.014 / +.307 | 293 | 28.64 |
| GA2 remove | 497 | +.178 / +.224 / +.112 | 137 | 99.44 |
| GA3 add | 487 | −.095 / −.423 / −.067 | 261 | 70.34 |
| GA3 remove | 495 | +.002 / +.173 / +.229 | 168 | 96.48 |

`graph/attr11/l3-requests.jsonl:1–4`, exact types rows 5–68. Units on
the measured side: requests per million padded operations. Endpoint
medians for S/T, median paired difference for change. No subtraction
between requests and bytes. `tools/attr11/traffic.py:request_alignment`
uses the same IDs and `8e3d962cbb2:tools/add11/ea_score.py:paired,observe`
as T5. `tools/attr11/report.py:by_panel` checks the population partitions
and links each exact dtype cell to the full tables. See
`graph/attr11/README.md` for units and replay.

**Progress.** The L5 read pass has 1,956 valid pairs, 44 refusals;
all 40 copy calibrations passed. `graph/attr11/l5-r.jsonl:1–2000` and
`runs.jsonl:24–28`. The eight-lane queue yielded to HOLD at the fourth
boundary before the last range. No pressure arm exists for L5 or L6.

## T10. What to test next [hypotheses, not price changes]

**Verified scope distinction.** The pressure proxy is narrower than
the main EA counter. At `596d61bbfae:shared/origami/src/origami/gemm_extensions.cpp:192–208,231–233,269–312`
the traffic arrays are for A/B. The warm pass populates state, bypass
or an operand cache miss increments miss bytes, and fetching beyond
MALL is a different count. Output placement can affect cache state but
does not add an operand to that sum. R has no address filter
(`tools/attr11/common.py:METRICS`, `tools/attr11/physics.py:traffic_terms`).
Thus T5/T9 contradict equality or reliable ordering of the **observables**,
not a claim about which operand reached HBM. Do not turn the discrepancy
into a fitted marginal traffic cost.

**Ranking.** `graph/attr11/hypotheses.json:common,ranked` specifies the
graph paths, arms, calibration and falsifier for each. All are fresh,
mutually disjoint incumbent panels, never a rescore of this census.
Freeze eligibility and T/S forecasts before timing; no new data taken
for this list. E = median absolute log latency error on all first passes.

| Rank | Fresh panel | Arms and primary | Why this test |
|---|---|---|---|
| 1 | Scalar-scale fp8 GA2 removals | F0, F2+GA3, reuse, Fp8; E(Fp8) − E(reuse) < 0 | Beyond F0, L4's contrast to the stronger control is −.0511 [−.0574,−.0442]. Validate the main and frequency separately. |
| 2 | Scalar-scale fp8 GA3 removals | Fp8 with/without explicit in-main split work; new sign hits minus always-slower > 0 on resolved | L4: 44/44 matching wins save busy cycles without better service. Test sign, not just E. |
| 3 | GA2 additions, scalar fp8 first | 2×2 main partial-store and generated-helper replacements over F2+GA3; E(both) − E(control) < 0 | T7 shows a post offset and main variation. A global EA charge confounds them. |
| 4 | Scalar-scale fp8 GA3 additions, retain zero-input stratum | F0, Fp8, Fp8 plus packet-derived main streams; lower median absolute T read gap than Fp8 | Separate cache accounting from a claim about latency. |
| 5 | Long by F0, fresh fp8 GA3 removals | F0, reuse, static Fp8, history-conditioned Fp8; lower paired log GHz change error than static | Timing history may change levels more than paired costs. |

Rank 1 uses `graph/attr11/l4-bootstrap.json:cells.GA2/remove` and
`l4-traffic.jsonl:2`; Fp-reuse transfers the original half probe, Fp8
changes the table (`tools/busyrate9/traffic.cpp:mixed`,
`5cc0145d92f:notes/codex-cover11.md:C14,C23`). Rank 2 counts the signs
of the two main terms, **not** instructions eliminated. On GA2, 74/78
matching L4 gains need the relative post saving; three of the remaining
four have only lower work in the main and one improves both terms.
None of the 122 matching L4 wins support a clock/duty split. See
`tools/attr11/report.py:confirmed_wins`, `graph/attr11/l4-c.jsonl:1–2000`,
T7. Rank 3 retains the stronger addition control, not F0 by default
(`b05982c6137:notes/codex-eval11.md:E29`). Rank 5 is motivated by
`8e3d962cbb2:notes/codex-add11.md:A13`, not a history intervention here.
These ranks are priorities, not forecasts of numerical improvement.

## T11. L5 vector-scale traffic [measured, exposed]

**The operand proxy is not universally poor.** On 49 valid GA2
removals it tracks the main very well, even in change. Yet total EA
change does not positively order F0 residuals in that cell, and none
of its 50 bodies is a resolved gain. No pressure curve was used in L5:
these are comparisons to the **implied input**, not evidence that a
pressure treatment would or would not transfer.

| L5 cell | R / W / both | Main ρ S / T / change | EA Δ ρ vs F0 | Full byte Δ ρ vs F0 |
|---|---|---|---:|---:|
| GA2 add | 454 / 455 / 445 | +.513 / +.529 / +.303 | +.488 | +.462 |
| GA2 remove | 49 / 50 / 49 | +.987 / +.978 / +.908 | −.152 | −.109 |
| GA3 add | 999 / 1,006 / 981 | +.037 / −.171 / −.263 | −.022 | −.079 |
| GA3 remove | 454 / 458 / 450 | +.100 / +.187 / +.228 | −.063 | −.033 |

On GA2 additions, main read requests alone give −.052, including
post reads +.349, writes +.495. Total EA Δ still ranks the F2+GA3
residual +.391. This repeats the separation in T5 without implying a
unit price. On GA3 removals, writes alone rank F0 −.607; combining the
streams nearly loses the relationship. See `graph/attr11/l5-traffic.jsonl:1–4`
and rows 5–10 by dtype, `l5-{r,w}.jsonl:1–2000`, `runs.jsonl:24–33`.
`tools/attr11/accounting.py:coverage,ledger` verifies 10,930 successful
pass jobs through L5 W and all 1,394 PTQ events against private receipts,
including attempted launches. No retries after release.

## T12. L5 clocks and signs [measured, exposed]

All 40 C controls passed. **All 2,000** bodies have a profile accounting
identity (1,986 all-six); only **107** support matched clocks (97 all-six).
On that subset, F0 levels beat nominal in each cell, yet both additions
have the wrong median change sign. The two removal cells together have
only 29 supported pairs. Log(T/S GHz) is a frequency change, not cost.

| L5 cell | S / T / pairs / all six | Measured S→T | F0 S→T | Median measured / F0 change | Change ρ | Level error nominal / F0 |
|---|---|---|---|---|---:|---|
| GA2 add | 27 / 37 / 27 / 26 | 1.447→1.469 | 1.912→1.857 | +.007 / −.029 | .155 | .371 / .259 |
| GA2 remove | 19 / 40 / 19 / 16 | 1.455→1.849 | 1.899→2.066 | +.242 / +.085 | .002 | .232 / .177 |
| GA3 add | 51 / 90 / 51 / 48 | 1.351→1.387 | 1.894→1.857 | +.021 / −.020 | .222 | .424 / .312 |
| GA3 remove | 10 / 55 / 10 / 7 | 1.397→1.749 | 1.912→2.067 | +.228 / +.078 | .357 | .262 / .222 |

**GA3 removal wins are not all the same size of service loss.** Work
−.661 vs −.457 on 48 original wins vs resolved losses; service penalty
+.612 vs +.957. All 38 profile-confirmed wins have lower work **and
worse service**; 24 have fewer total EA requests and none has a valid
clock/duty split. The one GA3 addition gain does not reproduce under
profiling. No GA2 win. See `graph/attr11/l5-{clocks,mechanisms}.jsonl:1–4`
(type rows 5–10), `l5-c.jsonl:1–2000`, `runs.jsonl:34–38` and
`tools/attr11/report.py:confirmed_wins`. The 14 cases without all six
profile blocks retain the other blocks under the original ≥4 rule.

**D22a acknowledged** December 18. Queue paused at the steering change
after the fourth L5 C chunk and resumed on all eight. Require 50 GiB
before new local launches, still stop under 1 GiB. Workstation scratch
remains memory-backed; no disk refusal. `tools/attr11/headroom.sh`,
`tools/attr11/cpu.sh` (private pinned reader first only on the three
private replays; public tables use repository code).

## T13. Post-merge check and L6 R [verified, measured]

Merged `18690473d08` at `e8a9ddaac42` without rebasing the freeze.
Union: 3,262 PTQ events and 80 registry entries at the merge. PTQ
refused the uncommitted union, as expected; **after commit**, both
original seals, all five prediction tables and the native endpoint
proof reproduced. Merged smoke: 1,066 tests in 37 suites, 194 s. No
change to the acquisition snapshot or clocks. Source pins and exact
checks: `tools/attr11/plan.py:sources,census`, `tools/attr11/native.py:extract`
and `orchestration/bin/ptq:prediction`.

L6 R: 1,846/1,893 valid with calibrated bytes, 47 refused. See
`graph/attr11/l6-r.jsonl:1–1893` and `runs.jsonl:39–43`. One admission
failure between ranges left only a start snapshot. PTQ refused the
initial pool sample for unknown ownership **before** spawning any
worker (`tools/perfwave9/worker.py:pool`). No release, ledger or
measurements. The queue checked admission again and used a distinct
attempt ID. Preserve that snapshot in `attempts.jsonl`, not an inferred
end time or zero duration. See `tools/attr11/queue.sh:fetch` and
`tools/attr11/read.py:failures`.

## T14. L6 i8 → i32 and the complete traffic census [measured, exposed]

**The GA2 addition ordering persists but is weaker.** Main reads alone
give ρ +.004 against the F0 residual; reads including post +.250,
writes +.191, total +.190, total vs F2+GA3 only +.073. Like L5, L6
has no pressure treatment. The small GA2 removal group again has strong
alignment to the implied input without positive residual ordering.

| L6 cell | R / W / both | Main ρ S / T / change | EA Δ ρ vs F0 | Full byte Δ ρ vs F0 |
|---|---|---|---:|---:|
| GA2 add | 447 / 445 / 436 | +.450 / +.467 / +.234 | +.190 | +.198 |
| GA2 remove | 33 / 34 / 31 | +.987 / +.982 / +.918 | −.065 | −.037 |
| GA3 add | 1,006 / 1,019 / 989 | +.110 / −.059 / −.220 | +.028 | −.032 |
| GA3 remove | 360 / 358 / 353 | +.010 / +.098 / +.210 | −.089 | −.052 |

`graph/attr11/l6-traffic.jsonl:1–4` (same single dtype rows 5–8),
`l6-{r,w}.jsonl:1–1893`, `runs.jsonl:39–48`. Across T5/T8/T9/T11/T14:
**6,069** read-byte, **6,081** write-byte and **5,948** joint byte pairs
of 6,203. With 1,973 joined L3 pairs, **8,042/8,203** support request
comparisons. This is coverage, not a pooled correlation. The F0 total EA
ordering is positive in every GA2 addition cell and negative in all eight
removal cells. GA3 additions vary, including the small positive L6 value
which changes sign under bytes. The sign contrast across GA2 directions
is a reason to keep the two mechanisms separate, not evidence of a
universal positive traffic penalty.

## T15. L6 clock support and actual lane use [measured, exposed]

**00:36 PST steering acknowledged.** The pool was not continuously
idle since 00:26. The L6 C queue ran on **all eight** lanes in each of
five chunks. Pool timestamps span 08:26:05–08:34:58 UTC December 18;
local controller 00:26:57–00:35:57 PST. Do not match these clocks more
precisely. 468.28 s in successful chunks, 3,746 lane-seconds, mean use
5.07%, zero-use 10.76% of 36,392 lane samples. The low mean is not an
admission test. `graph/attr11/runs.jsonl:49–53` gives individual GPU IDs,
start and end, line 54 the first L3 C chunk already running at the
steering update. Continued under five minutes with HOLD checks, no
overflow. `tools/attr11/accounting.py:utilization`.

**Clock levels and changes.** F0 is closer than nominal at the level,
but its median change is negative on both additions and too small on
removals. **92/1,893** matched pairs, 87 all-six. One of 40 instrument
sets failed the offset/busy control; exclude its 56 cases without
replacement. 1,837 service profiles, 1,821 all-six. Medians of paired
log changes need not have the sign of a ratio of marginal medians.

| L6 cell | S / T / pairs / all six | Measured S→T | F0 S→T | Median measured / F0 change | Change ρ | Level error nominal / F0 |
|---|---|---|---|---|---:|---|
| GA2 add | 19 / 25 / 19 / 15 | 1.457→1.453 | 1.949→1.857 | +.012 / −.048 | .469 | .367 / .269 |
| GA2 remove | 19 / 29 / 19 / 19 | 1.473→1.845 | 1.908→2.067 | +.240 / +.080 | .260 | .233 / .185 |
| GA3 add | 48 / 100 / 48 / 47 | 1.377→1.413 | 1.901→1.857 | +.016 / −.023 | .377 | .413 / .296 |
| GA3 remove | 6 / 49 / 6 / 6 | 1.442→1.809 | 1.949→2.070 | +.235 / +.060 | .116 | .260 / .215 |

**Signs.** Of 39 GA3 removal wins, 36 have profiles and 27 still win
there. All 27 save work without improved service, and none has a
calibrated clock split. Only 16/26 with valid R see fewer EA requests.
Median work −.664 vs −.486 and service +.610 vs +1.032 on profiled
original wins vs losses. The one GA3 addition win disagrees with its
profile. No GA2 wins. Sources `graph/attr11/l6-{clocks,mechanisms}.jsonl:1–4`,
`l6-c.jsonl:1–1893` and `tools/attr11/report.py:confirmed_wins`.

## T16. L3 clocks and signs [measured, exposed]

**Reuse captures levels better than F0 in all four supported cells.**
On both additions its median change has the opposite sign to the
measurement. On removals it gets the median direction right, but orders
the changes weakly. These are Fp-reuse, **not** Fp8. 83/2,000 pairs,
74 all-six. One of 40 calibration sets failed; 1,944 service profiles,
1,933 all-six. No new traffic pass here.

| L3 cell | S / T / pairs / all six | Measured S→T | Reuse S→T | Median measured / reuse change | Change ρ | Level error nominal / F0 / reuse |
|---|---|---|---|---|---:|---|
| GA2 add | 18 / 20 / 18 / 17 | 1.355→1.396 | 1.345→1.278 | +.027 / −.040 | −.317 | .418 / .302 / .041 |
| GA2 remove | 32 / 99 / 32 / 30 | 1.406→1.848 | 1.377→1.771 | +.252 / +.257 | .083 | .250 / .199 / .039 |
| GA3 add | 13 / 38 / 13 / 12 | 1.339→1.375 | 1.331→1.283 | +.018 / −.041 | −.253 | .437 / .330 / .036 |
| GA3 remove | 20 / 91 / 20 / 15 | 1.438→1.777 | 1.314→1.746 | +.222 / +.279 | .225 | .222 / .205 / .048 |

GA2 removals: 91/98 original wins also win under profiling, 89 of
those 91 despite a non-faster main. Median post cost −.404 vs −.178
on original wins vs losses. GA3 removals: 95/97 with valid profiles,
74 still win. All 74 save busy work without better service. Work
−.661 vs −.369 on wins vs losses, service +.609 vs +.592. The sole
addition win reverses under profiling. See `graph/attr11/l3-{clocks,mechanisms}.jsonl:1–4`
and rows 5–68 by dtype, `l3-c.jsonl:1–2000`, `runs.jsonl:54–58`.

## T17. Which mechanism moves when the edit wins? [measured, exposed]

**No supported clock comparison on a win.** S and T individually have
395 and 1,054 supported endpoints; just **394** bodies have ≥4 matched
blocks (363 all-six). All 394 also support the service split: 392
resolved losses and two unresolved cases. No paired frequency inference
on the 435 resolved gains is justified. Do not set missing clock costs
to zero. `graph/attr11/atlas.json:counts` and the five `*-mechanisms.jsonl`
tables, `signs.{win,loss,unresolved}.split.n` on aggregate rows.

Counts below sum distinct bodies, not correlations or marginal medians.
Condition on a resolved gain in the **original first pass**. Among the
428 with a valid profile, 352 still win and 76 do not. Of the matching
352, the four rightmost columns form a partition. First count a saving
that needs the post term because main cost did not fall; otherwise
classify which of the two main terms fell. A faster main may also save
post time. See `tools/attr11/report.py:confirmed_wins,by_panel` and
`graph/attr11/atlas.json:sign_counts`, with exact types in `winners`.

| Cell | Original wins | Profiled | Matching | Needs post | Work only | Service only | Both main terms |
|---|---:|---:|---:|---:|---:|---:|---:|
| GA2 add | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| GA2 remove | 182 | 181 | 169 | 163 | 5 | 0 | 1 |
| GA3 add | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| GA3 remove | 250 | 244 | 183 | 0 | 183 | 0 | 0 |

* **GA2:** saving the helper can dominate a *slower* main. But every
  valid GA2 removal saves post, even when the edit loses. Magnitude
  relative to the main penalty matters (T7, T16). Fewer total EA
  requests on only 93/169 matching gains.
* **GA3:** a lower Q term offsets a service penalty on matching gains.
  It is not specific to winners: e.g. L4 losses also have negative
  median work (T7). Fewer requests on 114/181 matching gains with R.
  Q includes busy cycles, not just useful instructions; this is not
  proof of fewer MFMA operations or a measurement of a barrier.
* **Additions:** three original wins, three profile disagreements. The
  better-service hypothesis lacks confirming sign evidence. The signs
  are too rare to infer a deployable addition rule (T8). Nothing is
  relabeled, and no calibrated parameter, code object or edge changes.

## T18. Audit trail [verified]

`graph/attr11/accounting.json:total,by_pass,ptq`, `runs.jsonl:1–58`,
`attempts.jsonl:1–30`. **20,609** new jobs: 6,203 R + 6,203 W + 8,203 C.
One machine only, MI300X SKU M3000100, 750 W, ROCm 7.2.0. Of 440
successful lane/chunk control sets, 130/130 R and 133/133 W support
bytes, 174/177 C support the instrument. Three failed C sets exclude
168 profiles and one further body lacks four valid blocks. **8,034**
profiles, 7,973 all-six. C and R/W have different refusal rules (T1).
No case replacement. All 30 unsuccessful starts were before release.

47 of 58 chunks used all eight lanes. Total duration inside successful
chunks 5,633.24 s, maximum 124.04 s; 42,837.89 allocated lane-seconds.
440/440 zero-use preflight and final readings. Inside chunks: 416,586
lane samples, mean utilization 5.67%, 10.08% at zero. This is a
counter workload, not a throughput benchmark. These figures exclude
between-chunk gaps and unsuccessful starts; the 2,388 imported PTQ
events include attempts. End of final L3 C chunk 08:44:44 UTC pool
time, local controller receipt 00:45:45 PST on December 18. Lanes
released, no further GPU work. `graph/attr11/README.md` lists the public
replay, with a separate uncached raw audit. The immutable forecast
remains at `c5c4bde745e`, runner amendment at `399a0cace09`.

## T19. Follow-up contract, before acquisition [December 18, 2026]

**00:54 PST steering accepted.** The T1 census is closed and unchanged
(`fc26df817e5`, uncached replay, 2,388 PTQ events, public artifacts,
1,066 tests all passed). A separate exposed counter study is warranted:
do main output and post traffic order the GA2 residual even in regimes
where the existing refill charge helps a lot, a little, or not at all?
Only the four newly authorized, already disclosed first passes below.
No other panels, calibration, library change, held-out claim or price
change. Check the evaluator's digest, label, packet, command and gate
bindings before reusing its incumbent ST pair, prices and profile inputs.

| Order and stratum | Revealed at eval11 | n | Passes |
|---|---|---:|---|
| L8 GA2 native Float additions | `c295f7eb0b5` | 1,567 | R W C |
| L7 GA2 BF16 B-gradient additions | `a427478d19f` | 384 | R W C |
| L9 GA2 packed-A additions | `639ea7559c5` | 105 | R W C |
| L8 GA3, add / remove | `c295f7eb0b5` | 267 / 166 | R W C |
| L9 GA3, add / remove | `639ea7559c5` | 1,541 / 281 | R W C |
| L11 GA3 explicit type, add / remove | `afd09006678` | 373 / 32 | R W C |

Counts from each pin's `graph/eval11/<panel>-plan.json:rows` by `ga`
and `natural`. Target 4,716 bodies, 14,148 pass jobs. First three
strata primary priority (2,056 distinct additions); next three if time
allows. Keep all in coverage denominators, no replacements. Follow T1
unchanged for six blocks, counter order, controls, widths, refusal rules,
calibrated support, signed log costs, service identity and sign groups.
Separate evidence and receipts under `graph/attr11/t19/`.

**Predictions and analysis.** Primary for each GA2 addition stratum:
positive within-stratum Spearman of paired total T−S EA requests per
million padded FLOPs including post vs the original signed F0 log-time
residual. Expect higher ρ than for main reads alone on L8 and L7.
L9 competes with a null ordering despite tied F0 and F2+GA3 scores:
a tied price does **not** force zero residual association. Confirm a
positive ordering only with a positive lower interval bound; crossing
zero is inconclusive, not evidence of absence. Also report paired ρ
contrasts vs the main-read-only predictor and for the F2+GA3 residual
(expect attenuation where refill helps, none if the vectors coincide).
10,000 paired body draws, sorted IDs, re-rank with average ties, seed
11114 per cell, descriptive 95% intervals as T1. Keep undefined ranks
separate. No weighting by measured wins, pooling or fitted effect.

Secondary checks: T1 main observed vs modeled read intensity,
helper-inclusive reads, writes, calibrated full-byte change, TCC hit
fraction, and TCP→TCC; compare observed GHz to the archived clock bills
where defined, distinguish Q/service vs clock support, report profiled
sign concordance on original wins. Expect weak change ordering despite
better-than-nominal level error. For GA3 expect no general positive
total-EA ordering. Break out GA × direction × exact type and retain
all missing supports. No assumption that a request is an HBM access.

**Claim and command.** Reuse the exact T1 capture, reader and controls
on the four pinned probe sources with the same add11 instrumentation.
CPU mask and 50 GiB guard as above. Separate freeze and PTQ tranches.
Each free pool lane, HOLD before chunks, under five minutes, cede to
timed suites and reserved probes. No overflow. Stop by 04:15 PST,
write up by 05:30; report any incomplete strata without a result claim.

```sh
bash tools/attr11/prepare19.sh
tools/attr11/cpu.sh python3 -B -m attr11.plan19 --write
orchestration/bin/ptq freeze graph/edits/codex-attr11-t19-forecast.json
# Commit and push before staging, then check-frozen.
orchestration/bin/ptq check-frozen graph/edits/codex-attr11-t19-forecast.json
ATTR11_SERIES=t19 bash tools/attr11/queue.sh stage
ATTR11_SERIES=t19 bash tools/attr11/queue.sh all
tools/attr11/cpu.sh python3 -B -m attr11.read19 --write --ledger
tools/attr11/cpu.sh python3 -B -m attr11.score19 --write
```

## T20. Acquisition log [technical failure, no results read]

T19 pin `fa274607159`, PTQ digest `c77c1ba486d7`, confirmed before
first launch both locally and on the pool. L8A-R-0000-0448-1 hit the
worker cutoff: **all eight exits nonzero**, after release (236.26 s).
Exclude that whole failed chunk *before* reading any measurements. Per
T1's technical-failure rule, restart the same cases with distinct receipts,
32 cases per lane instead of 56 for the remaining queue; same freeze,
controls, cuts and order, no retry for bad counters. Keep the failed PTQ
events and charge lane time separately. See `tools/attr11/run.py:locked`,
`tools/attr11/queue.sh:chunk`, `graph/attr11/t19/attempts.jsonl:run`.

**First accepted range.** 256 L8 Float additions, lanes 0–7, 140.4 s,
8/8 width controls, seven invalid R pairs retained, not retried. 209 PTQ
events including the cutoff. One local Git publication check under the
masked CPU namespace failed before staging (no pool run); the non-HIP
Git snapshot reverted to T1's normal user context. HIP-linked CPU work
remains masked. See `graph/attr11/t19/runs.jsonl:1`,
`tools/attr11/read19.py:cutoff`, `tools/attr11/accounting.py:audit,ledger`.

**Clarification, prior timing evidence.** The L9 GA2 tie in T19 is a
statistical tie, **not** an identical price or score. F2+GA3 − F0 is
−.00625 [−.02651,+.00097] (`639ea7559c5:notes/codex-eval11.md:E72`).
80/105 GA2 forecasts differ (`graph/attr11/t19/l9a-predicted.jsonl:delta_pct`).
So both preregistered rank contrasts are informative. Population and
historical score checks for all six strata pass before any analysis
(`tools/attr11/released.py:followup,projected_prices`).

## T21. Which prior bill actually moved? [verified on exposed labels]

The T19 F0 versus F2+GA3 comparison is **not a refill ablation**.
For each panel the table gives the evaluator's median absolute log
error on all GA2 additions (not the R-valid subset). Last column counts
changes to the *prediction*, not changes to the kernel or the number of
improved labels. It is in clock / reduction / refill order.

| GA2 additions | F0 | Fp | F2 | F2+GA3 | Changed adjacent prices |
|---|---:|---:|---:|---:|---:|
| L8 Float, n=1,567 | .218384 | .218384 | .113147 | .091114 | 0 / 1,175 / 998 |
| L7 GradB, n=384 | .204402 | .228893 | .228893 | .160776 | 190 / 0 / 283 |
| L9 packed A, n=105 | .147179 | .160072 | .160072 | .140934 | 49 / 0 / 60 |

L8's largest sequential decrease, **.10524**, occurs before the refill
term. The last step adds **.02203** of improvement. L7's clock step
loses .02449; refill more than offsets it. L9 is a small net difference
after opposing effects. These are differences of medians, not a sum of
estimated per-body mechanism effects. F2 is read only to explain the
historical ladder and is **not** another primary or a new forecast.

Sources: `graph/eval11/{l8,l7,l9}-score.json:summaries.GA2.methods`
and `*-release.json:rows` at the three T19 reveal pins. Replayed with
`tools/attr11/score19.py:price_steps` and `tools/eval10/score.py:audit_method`.
For the order of operations, see `tools/ga3_10/factorial.py:factorial`,
`tools/ga3_10/frontier.py:price`, `430f4fb55be:tools/xcov11/price.py:endpoint`
and `tools/busyrate9/reduction.py:price,pressure`. F0→Fp is the pressure
clock, Fp→F2 changes reduction service at that clock when available,
F2→F2+GA3 adds the incremental resident-cohort charge on the split arm.
Contrasts against F0 alone cannot separate those three steps.

## T22. L8 Float GA2 additions [measured, exposed]

**Yes, the total EA ordering transfers.** 1,510/1,567 valid R pairs;
57 refused, all 56 lane controls passed. The F0 residual increases with
extra total EA demand, **ρ +.677 [.644,.707]**. Main reads alone have
the opposite weak sign, **−.056 [−.105,−.008]**. The paired difference
is **+.733 [.672,.792]**. Including post, reads give +.654, writes +.676;
the post's reads alone give +.668 and its writes +.662. These correlated
streams do not identify the marginal cost of a request.

With F2+GA3 the total EA association falls to **+.305 [.254,.356]**,
paired decrease **.371 [.339,.405]**. All 10,000 draws are defined for
each contrast. The historical F2 intermediate alone takes ρ down to
+.378. Together with T21 this argues for **keeping the reduction-service
control in the test**, not crediting the whole shift to refill or charging
EA requests on top of it. These are probe associations, not saved time.

`graph/attr11/t19/l8a-ranks.json:primary,prior,cells[0]`,
`l8a-r.jsonl:1–1567`, `runs.jsonl:1–7`. Seven successful eight-lane
ranges, 864.085 s total. The first W range started before noticing the
sk11 K3a/b claim; yielding all eight lanes at that boundary for both
probes. No concurrent measurements or overflow requested.

**The byte check agrees.** 1,508 usable W pairs, 1,456 with both
widths; 112/112 successful-range lane calibrations passed across R/W.
On these joint pairs the change in total EA bytes ranks the F0 residual
at +.661 and the F2+GA3 residual at +.281. Main write change alone
gives +.675 against F0, post write +.658, post read +.667, main read
−.062 (each on its own width support). Main TCC hit fraction falls by
.0098 at the median, ρ −.354 against F0. The calibrated ordering does
not require assuming a common request width.

No active pressure clock for Float. The *implied* input versus measured
main read intensity gives ρ +.285/+.282/+.367 at S/T/change. Among
1,510 R-valid pairs, S has 471 predicted-zero endpoints and T has 473;
all have positive reads, medians 8.066 and 8.795 bytes per 512 padded
FLOPs. See `graph/attr11/t19/l8a-{r,w}.jsonl:1–1567`,
`tools/attr11/traffic.py:read,write,summary`, `tools/busyrate9/reduction.py:pressure`.

**Pool.** K3a had already completed between chunks. Paused again after
W 512–768 for the pushed K3b freeze, resumed at the first unmeasured
case. `graph/attr11/t19/runs.jsonl:1–14`: 13,841 successful lane-seconds,
3.69% mean use, 37.95% zero-use lane samples. All 1,214 PTQ events
reconciled including T20. `tools/attr11/accounting.py:utilization,ledger`.

**01:59 PST steering accepted.** Extend acquisition through 04:45 PST,
with the controller declining new chunks after 04:39. No change to the
frozen evidence, questions or five-minute ceiling. Continue back-to-back
in T19 order and yield at the boundary for the evaluator's L15 window;
L15 data are not part of this study. `tools/attr11/queue.sh:window,admit`.

## T23. L8 Float GA2 clocks and winning signs [measured, exposed]

**There is clock support on five new matching wins; none runs at a
higher clock.** This is different evidence from T17, which still has
zero supported clocks among its original 435 wins. On L8, 7/1,476
resolved additions win; six retain that sign under profiling. On those
six, all save main busy cycles (median log change −.112), four despite
worse service, two with better service. **All six increase EA requests**
and pay a positive post charge. The joint clock/duty decomposition is
available for five: the clock cost increases in all five, duty cost
decreases in four. These are counts on a small intersection, not an
enablement rule. F2+GA3 calls 235 gains: 2 wins, 224 losses and 9
unresolved. Its 1,247 sign hits fall short of always-slower's 1,469.

**Coverage and selection.** 1,565/1,567 profiled totals, 1,510 all-six;
613 S clocks, 632 T, 611 pairs, 555 all-six pairs. The first-pass
S/T time medians on pairs are 514/558 µs, versus 27/45 µs on nonpairs.
Measured paired levels 1.686→1.712 GHz, F0 1.873→1.857. Median absolute
log error pooled over both endpoints falls from .211 for nominal to .097
for F0. Median log GHz change is **+.0087** measured vs **−.0086**
predicted, ρ +.106 (all-six +.081). No pressure extension on Float.
Across all profiled totals the median helper fraction is 15.73%,
median profile-minus-label gap −.0123.

`graph/attr11/t19/l8a-{traffic,clocks,mechanisms}.jsonl:1`, `l8a-c.jsonl:1–1567`,
`runs.jsonl:15–21`, `tools/attr11/report.py:confirmed_wins`,
`tools/attr11/mechanisms.py:attach,clocks,summary`.

## T24. L7 BF16 B-gradient additions [measured, exposed]

**The ordering transfers to the gradient panel.** 370/384 valid pairs.
Total EA vs F0 **+.577 [.494,.649]**, main reads **−.090 [−.186,+.009]**,
paired difference **+.666 [.543,.787]**. Post reads +.632, post writes
+.615, TCP→TCC writes +.625. Total vs F2+GA3 falls to **+.452
[.358,.536]**, paired decrease **.125 [.079,.171]**. No undefined
draws. Unlike Float, Fp and F2 coincide here (ρ +.554). The remaining
EA association is still positive after adding refill, even though that
step improves the error. `graph/attr11/t19/l7a-ranks.json:primary,prior,cells[0]`,
`l7a-r.jsonl:1–384`, `runs.jsonl:22–23`; T19 intervals, T21 price steps.

**Byte and clock checks.** 375 valid W, 362 joint pairs, total byte
change vs F0 +.563, vs F2+GA3 +.428. Modeled main pressure vs read
intensity gives ρ −.114/+.023/+.524 at S/T/change. On 201/189 modeled
zero S/T endpoints the measured medians are 2.997/3.420 bytes per 512
padded FLOPs. 384 service profiles, 379 all-six; 53 S clocks, 53 T,
52 pairs (47 all-six). On pairs, S→T GHz measured 1.470→1.467, F0
1.914→1.857, Fp 1.286→1.181. Fp improves level error .254→.181 but
**worsens** change error .037→.091 (.022 for no change), ρ +.135.
The one original win reverses under profiling (−.083 log cost to +.060,
no GHz support). F2+GA3 gets 372 sign hits vs always-slower's 379/380.
`graph/attr11/t19/l7a-{traffic,clocks,mechanisms}.jsonl:1`, `l7a-c.jsonl:1–384`,
`runs.jsonl:24–27`. The first C range took only the six free lanes.

## T25. L9 packed-A GA2 additions [measured, exposed]

**The ordering is not absent.** The near tie in median price error is
compatible with an association for *both* residuals. 102/105 valid R
pairs, ρ total EA vs F0 **+.313 [.124,.492]**, main reads +.043
[−.154,.240]. The paired difference is +.270 [.046,.490]. Total EA vs
F2+GA3 **+.351 [.171,.516]**; F0 minus F2+GA3 **−.038 [−.091,+.011]**.
No established attenuation or amplification. All 10,000 draws defined.
Both dtype point estimates are positive but smaller than the combined
one. On 49/49 f16→f16 pairs, total +.226, main reads +.133, post reads
−.066. On 53/56 fp8→f16, total +.235, main reads −.262, post reads +.204.
Do not assign the aggregate association to a common helper effect.

102 valid W and 99 joint pairs. The total byte change is positive on
all 99, ρ +.288 with F0. The implied pressure lines up unusually well
with main reads (ρ +.999/+.988/+.836 for S/T/change); **neither endpoint
has modeled zeros** on valid R pairs. Fp is active only for the f16
cases. Only 4 of the 14 paired clock observations are f16. There, level
error falls from .321 to .109 and change error rises from .032 to .067;
too few to generalize. The other ten have no Fp treatment. All 105 have
service profiles, 102 all-six. All three original wins are fp8; only one
retains its sign under profiling. It improves main service without saving
work, pays more EA and lacks clock support. F2+GA3 signs 77 vs 99/102
for always-slower. `graph/attr11/t19/l9a-ranks.json:primary,cells`,
`l9a-{traffic,clocks,mechanisms}.jsonl:1–3`, `l9a-{r,w,c}.jsonl:1–105`,
`runs.jsonl:28–30`, `tools/attr11/report.py:confirmed_wins`.

**T19 primary conclusion.** All three positive primary lower bounds
clear zero (descriptive only). The pressure proxy alone does not explain
the ordering; the association with total EA survives F2+GA3, and its
attenuation is not universal. On 2,056 additions, 1,982 R pairs, 1,917
joint byte pairs, 2,054 profiles and 677 clock pairs. Of 11 original
wins, seven still win in the profile. All seven pay **more**, not less,
total EA. F2+GA3 sign hits 1,696 vs 1,947 always-slower out of 1,958
resolved. Of 272 calls for a gain only four win (255 lose, 13 unresolved).
The graph needs separate output-service and main-work edges, not a
per-request tax or a deployment rule. T22–25 and `tools/attr11/scorecard.py:counts`.

**02:12 steering acknowledged.** GA3 acquisition follows directly with
HOLD checks at every boundary. Yield only for the evaluator's actual
window; no L15 labels. First 30 successful chunks cover all 6,168
primary jobs; 2,239 ledger events including the failed release.

## T26. L8 Float GA3 [measured, exposed]

**Counterexample to extrapolating T14.** Unlike the positive Float
GA2 additions, total EA change versus F0 is **negative** on Float GA3
additions. On GA3 removals it is **positive**, unlike all eight original
removal cells. Fp equals F0. Signs of the corresponding calibrated byte
associations agree with the request associations. The request evidence
is conditional on surviving the wave and width-consistency checks,
especially on removals (30/166 R refusals). Do not turn a sign into a
universal cost term.

| L8 GA3 | Bodies | R / W / joint | Implied read ρ S / T / Δ | EA / bytes ρ vs F0 | Profile / GHz / all-six GHz |
|---|---:|---|---|---|---|
| Add | 267 | 256 / 247 / 239 | +.215 / −.276 / −.404 | −.297 / −.363 | 267 / 90 / 86 |
| Remove | 166 | 136 / 138 / 118 | +.697 / +.781 / +.752 | +.164 / +.213 | 166 / 112 / 89 |

**R119 denominator clarification.** The last two columns inside the
final field are **paired** clock supports. S alone has 90/112 valid
clocks on additions/removals. T alone has 110/134, so 244 T endpoints
but only 202 matched pairs (`graph/attr11/t19/l8g-c.jsonl:S.n,T.n,paired`).

On paired additions, measured 1.726→1.726 GHz vs F0 1.886→1.857. F0
level error .082 vs nominal .196, but worse change error .026 vs .014
and change ρ +.040. Removals: measured 1.613→2.025 vs F0 1.878→2.065,
level .078 vs nominal .126, change .119 vs .219, change ρ +.329. Of
418 resolved, no additions win and only one removal does. It remains
faster in the profile: −.662 work + .602 service = −.060 log cost,
no GHz support, fewer EA requests. Original −.267. This single case is
consistent with T17's GA3 work path, not proof of its generality.

`graph/attr11/t19/l8g-{traffic,clocks,mechanisms}.jsonl:1–2`, `l8g-{r,w,c}.jsonl:1–433`,
`runs.jsonl:31–36`. The evaluator HOLD was seen between ranges 32 and
33 (controller completion 02:17:26, next start 02:18:17 PST); no long
HOLD. All free lanes resumed. 7,467 jobs so far; `ptgate smoke` after
the base merge passed 1,177 tests across 40 suites.

## T27. Stream-K contract before acquisition (steering T26, 02:24 PST)

**Accepted.** Take the newly exposed L15 window ahead of remaining
T19 GA3 jobs. Why does native F0 overstate the loss on 251/256 Double
SK3 removals? This is the already disclosed E107 sample, **not** another
held-out test. Use `e60b0636fd5:graph/eval11/l15-{plan,jobs,packets,gate,release,commitment,reveal,score}.json`
and `l15-labels.jsonl:1–256`, including unresolved first passes. No
other new panels. Reproduce K10 (`64281460328:tools/sk11/project.py:forecast`)
from the K4 pin `359f4dadf66`, then match all 512 totals, commands,
packets, original gates and binary provenance. No new price or selection.

**Graph.** Rewire WorkspaceBudget 256 MiB → 0 at fixed USO1, GA4,
GSU=0 and same incumbent. Grid Lp → L removes K parallelism, partial
traffic and (parallel only) a conversion. Native F0 is defined here:
zero A/B hints. Not the 40.1% abstentions on the underlying native
domain or activation on a grid incumbent (E107). For the same resolved
inputs extract F0's native parallel-reduction residual, **not** the extra
`fixup_cycles` field. Require stock and static-region cost equality,
matching split/grid/rounds and a positive native post iff physically
present. Total minus post includes fixed main launch and in-kernel
costs, not just math. See `359f4dadf66:tools/sk11/price.py:endpoint`,
`aae621c0749:shared/origami/src/origami/gemm.cpp:3345–3421,3496–3515`,
`gemm_intermediates.cpp:141–144` and `gemm_extensions.cpp:517–533,589–592`
in the same directory. Preserve the F0 4 B split-store caveat despite
8 B Double (`gemm.cpp:2560–2567`); no corrective substitution.

**One question.** Which relative bill differs most from the unprofiled
residual? For each body let `m` be the log T/S of modeled total minus
modeled post, `h` the modeled total log ratio minus `m`. Use T1's exact
visit decomposition, averaged within body. Then in log T/S units:

```text
observed − F0 = (work + service − m) + (post − h) + (observed − full)
                 main gap              post gap     profile gap
```

* Primary: **168 parallel** bodies, same valid C support for all terms.
  Expect mean main gap < 0 and mean paired main minus post gap < 0,
  i.e. a larger negative mismatch in the main ratio. Require both
  descriptive upper limits below zero for that reading. Report the
  profile gap even if it dominates. Secondary **88 tree**, where both
  post terms are exactly zero; expect a negative main gap there too.
  Means for additivity, medians and counts for direction. No conflation
  of profile sums with the original timing or of post with launch cost.
* Within each reduction: expect lower work but worse service, report
  duty and GHz only on paired T1 support. Expect negative ΔEA from
  removing partials. Test positive Spearman of simultaneous total EA
  request change per million padded FLOPs vs signed original residual,
  compare main reads; R/W calibrated byte change vs logical change
  (`−16 MNp` parallel; `−16 L MT0 MT1 (p−1)` tree), not HBM. Keep
  requests, sizes and clock denominators separate. Descriptive paired
  body resampling as T19 (10,000, seed 11114, sorted IDs). Associations
  only; neither counterfactual time saved nor causal attribution.

**02:31 steering amendment, before freeze or acquisition.** T alone is
the first diagnostic. Check `91d89f50f0d:notes/codex-review-12.md:R111`
on each endpoint separately: model cycles / (2,100 × first median µs).
This ratio of endpoint levels does not replace the within-block label.
Measure T main busy, waves and GHz first (C pass), then R and W; retain
the exact alternating ST/TS order *within* each pass for T1 controls.
Conversion belongs only to S parallel. For T, let model total be M
cycles, native tile cost B, g serialized groups, U first-pass median
in ns, and Q, C busy cycles and profiled ns from a valid visit. Check
this factorization per visit before averaging logs within each body:

```text
ln[M/(2.1 U)] = ln[M/B] + ln[B/(Q/g)] + ln[Q/(g C × 2.1)] + ln[C/U]
                  launch     tile/work      normalized service   profile
```

The service term equals `ln(duty × 304/g) + ln(GHz/2.1)` only on
calibrated visits. No inference of one group per CU, pure issue cost
or a true launch time. Expect positive mean tile/work gap on parallel
T (report paired body interval), not an explanation by higher clock
alone. Report T-only ≥4/6 support separately from paired and include
T EA per padded work. Check required all-cost clock `M/U` against
the 2.31 GHz calibration ceiling only as a scale check, not a new
frequency estimate or a physical upper bound. Keep the original
primary paired contrast, unchanged controls and all first passes.

**Command.** Same T1 controls and refusal rules, one
all-eight-lane pass per stratum and kind (504 + 264 jobs). HOLD and
50 GiB checks, primary pool only. Under five minutes per chunk and at
most ten minutes cumulative pool time, parallel first, tree only if
budget remains; no partial-stratum claim or replacement. Resume T19
at the next boundary. No joint acquisitions. Cede on steering change.

```sh
bash tools/attr11/prepare27.sh
tools/attr11/cpu.sh python3 -B -m attr11.plan27 --write
orchestration/bin/ptq freeze graph/edits/codex-attr11-t27-forecast.json
# Commit and push, then check the published pin before acquisition.
orchestration/bin/ptq check-frozen graph/edits/codex-attr11-t27-forecast.json
ATTR11_SERIES=t27 bash tools/attr11/queue.sh stage
ATTR11_SERIES=t27 bash tools/attr11/queue.sh all
tools/attr11/cpu.sh python3 -B -m attr11.read27 --write --ledger
tools/attr11/cpu.sh python3 -B -m attr11.accounting --t27 --raw --write
tools/attr11/cpu.sh python3 -B -m attr11.score27 --write
```

**02:36 PST steering, before freeze.** Acknowledge R114. The post gap
compares the profile to a **native proxy**, not to an exact helper bill.
F0 reads 4 B partials, models VW1 for Double and pays a launch cost
(`aae621c0749:shared/origami/src/origami/gemm.cpp:3364–3410`,
`shared/origami/include/origami/heuristics.hpp:52–54,69`). Compare
the actual serialized S-only helper grid to that proxy, and count changes
to ceil(groups/304) without calling them measured rounds. For these shapes
the host uses VW2 on even M above 2,048 elements, otherwise VW1
(`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:4536–4562,4580–4584`;
`64281460328:tools/sk11/packets.py:check_pair`). An S undercharge raises
predicted T/S; an overcharge lowers it. No separate prediction of the
post-gap sign. No modification to F0. The controller reserves a full
300 s for the next chunk even if shorter ones are expected; it checks
prior receipts and requires all eight lanes (`tools/attr11/run27.py:budget,execute`).

**02:39 and 02:42 steering accepted.** Keep T-only and matched support
separate even if the T-only count is much larger. R118 arrived *after*
the original staged freeze `6f68f2f94d0`, but before any T27 launch
(checked both directories). The original forecast and cuts stand.
Seal only the runner change: reject every nonpositive or ≥300 s
interval and every overlap, require ≤300 s total before a new dispatch,
and check ≤600 s cumulative on final read, even without another start.
`tools/attr11/budget27.py:spent`, `test_budget27.py`: six CPU tests
including both synthetic counterexamples. Run `tools/attr11/cpu.sh python3 -B -m attr11.budget27 --write`
then `orchestration/bin/ptq freeze graph/attr11/t27/budget.json` and
push. Re-stage at the amendment pin, check both PTQ seals before use.

## T28. First L15 receipts [exposed, not another timing set]

**02:44, 02:45, 02:47 steering acknowledged.** Original forecast
`6f68f2f94d0` (`6b3436531849…`), limiter `e3cd11acb7a` (`0ebd7993e04f…`),
both PTQ checks passed locally and on the pool before C. R122 correctly
flagged an offline reference missing in the limiter commit. Use
`budget27.FORECAST_PIN` in `tools/attr11/plan27.py:freeze`; masked
replay matches the original bytes, not just the inputs. No change to
either seal, no measurement repeated. Check every interval on final
replay (`tools/attr11/accounting.py:window`); include the dispatch table.

**T clock support is not paired support.** First pass L15P C: 168
parallel removals, 8/8 calibration sets passed. 167 valid work/service
pairs, 158 all-six. **103 T** and **19 S** supported clocks, but only
**18 paired**, ten all-six. Ten bodies have a sampled wave mismatch,
which disqualifies that visit; it need not disqualify the whole C pair.
See `graph/attr11/t27/l15p-c.jsonl:1–168`, `runs.jsonl:1` and
`tools/attr11/read.py:observe`. No inference from short-launch M/U.

**02:53 steering accepted. No tree acquisition.** The actual T27
receipts are below (December 18, pool UTC, all GPUs 0–7, one MI300X
machine M3000100, 750 W, ROCm 7.2.0). `tools/attr11/accounting.py:window`
checks each interval against the preceding ones, its recorded elapsed
time, and the reserve; `tools/attr11/budget27.py:spent` also checks
the final total without waiting for another dispatch. No attempt failed.

| Pass | Start | End | Duration s | Prior s | Overlap | Cumulative s |
|---|---|---|---:|---:|---|---:|
| Parallel C | 10:45:27.088 | 10:46:51.833 | 84.745 | 0 | none | 84.745 |
| Parallel R | 10:47:41.003 | 10:49:06.573 | 85.570 | 84.745 | none | 170.315 |
| Parallel W | 10:49:12.942 | 10:50:37.893 | 84.951 | 170.315 | none | 255.266 |

All elapsed times in (0,300) s, all prior sums ≤300 s; **255.266 s
of 600 s** used. 2,042.13 allocated lane-seconds, 19,808 lane samples,
mean use 3.56%, 39.56% zero. All 24 controls passed; boundary clocks
and idle checks per lane in `graph/attr11/t27/runs.jsonl:1–3`. 504 jobs,
183 PTQ events. Before W finished, estimating W by R and scaling C and
R by 88/168 gave **345.10 s** before the last tree pass, above the
300 s limit. After W only 44.734 s could be spent on **both** tree C
and R while still reserving a full last pass. Rather than expect a
partial study, declined the optional 88 before any tree dispatch. This
is a scheduling estimate, not a measured violation or a failed tree
attempt. `graph/attr11/t27/accounting.json:intervals,omitted`;
`tools/attr11/accounting.py:tree_reserve`. Resumed T19 one second after
the W receipt (controller 02:51:38 PST).

## T29. Double SK3: where the parallel slowdown is overstated [measured, exposed]

**The main gap is larger. The conversion gap has the same sign.**
On the same 167/168 profiles, mean signed log residual **−.70817** =
**−.55764** main, **−.17660** relative post, **+.02607** original minus
profile. The gaps are relative bills, not isolated instructions or
time saved. S's helper is a proxy, not the actual launch geometry.
On the 168 S packets, 153 grids differ from that proxy, changing the
nominal ceil(groups/304) on 82 (T27). All ratios use the original
first-pass label except where explicitly marked as a level.

| Term, same C support | Mean | Descriptive 95% interval for mean | Median | Negative / 167 |
|---|---:|---|---:|---:|
| Main gap | −.55764 | [−.58849,−.52626] | −.61696 | 166 |
| Post gap | −.17660 | [−.19219,−.16146] | −.17425 | 167 |
| Main minus post gap | −.38104 | [−.42349,−.33660] | −.46820 | 142 |
| Original − full profile | +.02607 | [+.01007,+.04222] | +.03203 | 71 |
| Original − F0 | −.70817 | [−.73232,−.68280] | −.72759 | 167 |

Both primary upper bounds clear zero in the predicted direction. The
profile charges **−.53664 work + 2.35288 service = +1.81624 main**,
versus +2.37388 billed. All 167 save main busy cycles and lose service.
Post removal contributes −.30184 in the profile vs −.12524 billed by
F0. Undercharging S *relative to its main* can thus contribute to the
overstatement; no inference of absolute helper launch cost. All 167
profiles still lose. The table uses 10,000 paired body draws, seed 11114.

**Unsplit T first.** At model clock, all 168 T bills are high (minimum
1.355×, median 1.786×); 37 S are high (median .868×). R111 reproduces.
T's all-cost scale M/U has median 3.751, above 2.31 on all 168. This is
not a dispatch clock. The analogous already-exposed tree levels are
1.195× S and 1.553× T; no tree counter evidence. 132 parallel S
first-pass medians, including conversion, vs 62 T are shorter than
262,144 / 2.31 ns. That selection matters (T28).

| Mean log terms for T | n | Total / (2.1 U) | Launch | Tile/work | Normalized service | Profile / U |
|---|---:|---:|---:|---:|---:|---:|
| Valid T busy | 167 | +.60227 | +.02875 | +.70159 | −.15631 | +.02825 |
| Valid T clock | 103 | +.60667 | +.00953 | +.66714 | −.06483 | −.00516 |

The T tile/work gap is positive, mean +.70159 [+.65721,+.75138].
The modeled tile cycles exceed **summed busy cycles per serialized
group**, not a measured critical path. Median T launch: 18 groups,
72 waves. Twelve T wave mismatches across nine bodies; require four
valid visits for a term. 159 T busy and 95 T clocks pass all six.
The 103 long T clocks have median 2.081 GHz; their mean normalized
service splits into −.05456 log duty/grid and −.01027 log GHz/2.1.
On the 18 paired clocks the measured medians are 1.168→2.074 GHz;
mean clock cost −.55422, duty cost +1.96936. A faster clock cannot
by itself account for the slowdown or the T gap. Do not extrapolate
the paired decomposition to every removal.

**Traffic prediction partly fails.** The main reads more, despite
eliminating the partial stream. Of 163 valid R pairs, 153 increase
main EA reads, 119 increase all EA reads, *all* reduce EA writes, and
100 increase total requests. Median total **+96.11** requests per
million padded FLOPs. The expected positive rank vs signed residual
does hold: **+.543 [.406,.666]**; main reads alone **+.589 [.464,.696]**;
paired difference −.046 [−.126,+.029], all draws defined. Main TCC
hit fraction falls on 150/155 W pairs (median −.390). Neither the
requests nor the hit fraction identify an operand or a physical HBM read.

On 151 calibrated joint byte pairs, 105 increase total bytes. Median
paired change **+7,091,200 B** vs logical **−16,777,216 B** (ρ +.031),
or +15.116 vs −12.500 B per 512 padded operations (ρ −.144). T's
median is 64.169 B per 512 operations there. The logical quantity is
only the removed partial stream; it is not a total-EA prediction. F0
stays unchanged, including the 4 B proxy, and its original abstentions
stay missing (1,241/3,093 in `e60b0636fd5:graph/eval11/l15-score.json:backend`).

Sources: `graph/attr11/t27/atlas.json:groups.L15P`,
`l15p-{c,r,w,components}.jsonl:1–168`, `tools/attr11/profile27.py:factor,relative,inspect`,
`tools/attr11/score27.py:levels,terms,supported,rank_test,fabric`.
The native check in `tools/attr11/plan27.py:endpoint` recovers exactly
one modeled timestep per main and 9,900 fixed cycles at the K4 pin
(`aae621c0749:shared/origami/include/origami/heuristics.hpp:52`).

**Graph implication [hypothesis for P4].** Test the unsplit main edge
before treating the conversion as the entire error. On fresh, disjoint
gfx942 Double SK3 parallel removals, cross a sparse-grid tile-service
replacement with a packet-accurate S helper replacement, starting from
K4 F0. Four analytical arms on identical S/T launches. Freeze both
extensions first, using only independent microbenchmarks or hardware
specifications; neither T29 ratios nor measured evaluation clocks are
constants. Primary: paired difference of median absolute log T/S error,
both minus helper-only, upper descriptive bound below zero. Preserve
the K7a coverage gate and report F0 and the zero baseline; separate tree
and abstentions. If no fresh eligible panel exists, leave it untested.
`graph/edits/codex-attr11-t27-observed.json` binds the diagnostics, not
these unbuilt candidate prices. No activation claim on grid incumbents.

## T30. GA3: the residual ordering changes before refill [post hoc, exposed]

**The same traffic can order errors in opposite directions.** Hold the
valid R pairs and their original labels fixed. Read the four *existing*
prices in T21 order. On L8 and L9 additions, total T−S EA requests per
million padded FLOPs rank the signed residual negatively through Fp and
positively from F2 on. The sign flips at the **inline reduction-service
replacement**, not the incremental refill charge. This is context for
T19, not a new primary, fitted price or measurement.

| GA3 | R / bodies | ρ F0 | ρ Fp | ρ F2 | ρ F2+GA3 | ρ with F2−Fp forecast shift |
|---|---:|---:|---:|---:|---:|---:|
| L8 add | 256 / 267 | −.297 | −.297 | +.683 | +.633 | −.798 |
| L8 remove | 136 / 166 | +.164 | +.164 | −.056 | −.056 | −.085 |
| L9 add | 1,525 / 1,541 | −.191 | −.190 | +.678 | +.614 | −.556 |
| L9 remove | 275 / 281 | −.028 | −.017 | −.262 | −.262 | +.268 |

On L9 additions the median F2−Fp shift is **−.691 log T/S**. The
reversal also occurs within both types: BF16 (212 pairs), −.166 to
+.650; fp8→BF16 (1,313), −.205 to +.684. On neither removal group
does the refill step change any R-supported price. Subtracting a price
shift that is itself ordered against traffic changes the residual; the
rank coefficients are not additive. The positive post-replacement rank
does not establish a missing per-request tax.

`graph/attr11/t19/l8g-steps.jsonl:1–4`, `l9g-steps.jsonl:1–6`,
`tools/attr11/score19.py:history,inline_steps` (all-GA3 historical score
checked before restricting to R). For the inline credit and price order:
`430f4fb55be:tools/xcov11/price.py:endpoint`, `tools/ga3_10/factorial.py:factorial`,
`tools/busyrate9/reduction.py:price`, `tools/ga3_10/frontier.py:price`.

## T31. Packed-A GA3: fewer writes need not mean less traffic [measured, exposed]

On L9 **removals**, EA write requests fall on all 275 R pairs but main
reads rise on 266. Total EA requests **rise on 243/275**, and total
bytes on 250/269 joint pairs. The main TCC hit fraction falls on 259/274
W pairs (median −.0795). The fall in writes alone ranks the F0 residual
at −.221 using signed T−S changes; the total is close to unordered.
These are separate cohorts of incumbents, not the inverse experiment
on the additions. No HBM inference.

| L9 GA3 | R / W / joint | Total requests ↑ | Total bytes ↑ | ρ bytes vs F0 / F2+GA3 | ρ modeled vs main read S / T / Δ |
|---|---|---:|---:|---|---|
| Add | 1,525 / 1,532 / 1,516 | 1,523 | 1,513 | −.196 / +.624 | +.092 / −.243 / −.294 |
| Remove | 275 / 274 / 269 | 243 | 250 | −.006 / −.284 | +.614 / +.735 / +.891 |

The byte evidence agrees with the T30 request signs for both prices.
On additions the hit fraction drops on 1,513/1,532 W pairs (median
−.310). The modeled pressure change tracks main reads much better on
removals. Fp is active only on BF16: there the alignment of changes is
−.349 (212 additions) and +.934 (17 removals), and the 92 S and 93 T
modeled-zero addition endpoints all have positive reads. On fp8→BF16
the change correlations are −.292 and +.883, **implied inputs only**.

`graph/attr11/t19/l9g-traffic.jsonl:1–6`, `l9g-{r,w}.jsonl:1–1822`,
`runs.jsonl:37–52`, `tools/attr11/traffic.py:bind,summary,pressure`,
`tools/attr11/diagnostics.py:bind,groups,movement`. Same R case hashes
and signed request ranks as T30 on all six rows.

**03:19 PST, R140 [verified].** The original standalone step check
accepted a symmetric omission or duplication across the two tables.
`tools/attr11/record19.py:check_steps` now independently rebuilds the
ordered partition from the frozen predictions and the valid case sets
from R refusals. Four L8G rows and six L9G rows passed; empty, truncated,
extended and repeated-row variants failed on both. No data, cut or price
changed. Regression: `tools/attr11/test_score19.py:test_record_rejects_substituted_pairs_and_misaligned_steps`.

## T32. L9 GA3 clocks and winning signs [measured, exposed]

**All ten removal wins keep their sign under profiling.** Each saves
busy cycles despite worse service. Six of nine R-valid wins also save
EA requests. One of two addition wins keeps its sign: on BF16, +.48360
work and −.48747 service nearly cancel (−.00387 profiled, −.17278
original). The fp8→BF16 case goes from −.10827 to +.00181. Both add
requests. No paired clocks on any of the twelve original wins. Fp gets
1,510/1,526 resolved addition signs vs 1,524 always-slower, and 268/277
removal signs vs 267. Its one removal gain call is right; none of its
20 addition gain calls wins (14 losses, six unresolved).

| GA3 | Profiles / six | GHz S / T / paired / six paired | Measured paired GHz S → T | Fp paired GHz S → T | Median log GHz Δ measured / Fp | ρ Δ |
|---|---|---|---|---|---|---:|
| Add | 1,541 / 1,539 | 82 / 152 / 82 / 82 | 1.334 → 1.381 | 1.894 → 1.857 | +.035 / −.020 | +.069 |
| Remove | 281 / 278 | 15 / 120 / 15 / 14 | 1.337 → 1.679 | 1.894 → 2.066 | +.230 / +.087 | +.011 |

The table mixes treated and untreated types. Only **10/82** addition
pairs and **0/15** removal pairs are BF16, where the Fp extension is
active. On the ten, level error falls from .308 for F0 to .097 for Fp,
but change error rises from .038 to .057 (.021 for no change). On all
15 paired removals Fp equals F0, beating nominal in both level (.286 vs
.346) and change (.139 vs .230) despite near-zero change rank. Do not
credit the pressure extension for that improvement.

`graph/attr11/t19/l9g-{traffic,clocks,mechanisms}.jsonl:1–6`,
`l9g-c.jsonl:1–1822`, `runs.jsonl:53–60`,
`tools/attr11/mechanisms.py:clocks,signs`, `tools/attr11/report.py:confirmed_wins`,
`tools/attr11/scorecard.py:counts`. Through L9, 12,933 successful jobs,
4,546 PTQ events including T20. L11 started at the next boundary.

## T33. L11 explicit fp8/bf8→BF16 GA3 [measured, exposed]

**Third addition group with the T30 reversal.** Fp equals F0. On the
same 360 R pairs, ρ of total EA change vs signed residual goes from
−.343 through Fp to +.667 at F2, then +.623 with refill. F2−Fp has
median −.574 log T/S, ρ −.723 with total EA. The two alternative clocks
do **not** produce this reversal: Fp-reuse −.382, Fp8 −.355. These are
parallel contrasts with F0, not inputs to F2. On 31 R-valid removals,
F2 changes all prices but its rank association rounds to the same −.096
as F0. No refill change. This is the same post hoc check as T30.

| L11 GA3 | Bodies | R / W / joint | ρ pressure vs main reads S / T / Δ | EA requests ↑ | Bytes ↑ | ρ bytes vs F0 / Fp8 |
|---|---:|---|---|---:|---:|---|
| Add | 373 | 360 / 360 / 347 | +.257 / −.044 / −.268 | 359 | 343 | −.370 / −.393 |
| Remove | 32 | 31 / 31 / 30 | +.113 / +.395 / +.609 | 31 | 30 | −.053 / −.240 |

All 143 modeled-zero S and 143 modeled-zero T addition endpoints read
positive amounts, medians 1.223 and 3.072 B per 512 padded FLOPs. Median
modeled change zero vs +.513 measured. On **every** R-valid removal,
main reads rise, writes fall and total requests rise. Main hit fraction
falls on all 31 W removals and 354/360 W additions. The R and W sets
are not identical even where their counts match.

`graph/attr11/t19/l11g-{steps,traffic}.jsonl:1–4`, `l11g-{r,w}.jsonl:1–405`,
`runs.jsonl:61–64`, `tools/attr11/score19.py:history,inline_steps`,
`tools/tcov11/price.py:prices`, `tools/cover11/price.py:endpoint,costs`,
`tools/cover11/forecast.py:project_f2`. No new clock curve or fitted term.

### L11 clocks and signs [measured, exposed]

**Reuse gets the levels much closer, but not the movement.** Just
18/373 additions have paired GHz (16 all-six), out of 18 S and 43 T
clocks. On these 18 the measured endpoint medians are 1.360 → 1.424
GHz and the median paired log change is **+.034**. Every nonconstant
bill below predicts a *negative* median change. Error is median absolute
log error: levels pool both endpoints of the pairs, changes stay paired.

| Addition clock | S → T GHz | Log change | Level error | Change error | ρ change |
|---|---|---:|---:|---:|---:|
| Nominal | 2.100 → 2.100 | 0 | .424 | .034 | undefined |
| F0 | 1.894 → 1.857 | −.020 | .317 | .061 | +.257 |
| Fp-reuse | 1.362 → 1.299 | −.053 | .044 | .088 | +.346 |
| Fp8 | 1.088 → 1.028 | −.077 | .255 | .095 | +.255 |

All 373 original additions lose. All have profiles (364 all-six),
mean +.607 work and −.067 service. On removals there are nine T clocks
but **zero S clocks**. All 32 have six-block profiles; means −.328
work and +.656 service. Five of 30 resolved removals win, four keep
the sign in profile. Each of the four saves busy cycles despite worse
service; all three with request support increase total EA. Fewer total
requests cannot explain those three wins. The frequency change is
unobserved. `graph/attr11/t19/atlas.json:strata.L11G`,
`l11g-{clocks,mechanisms}.jsonl:1–4`, `runs.jsonl:65–66`,
`tools/attr11/mechanisms.py:clocks,signs`, `tools/attr11/report.py:confirmed_wins`.

### T19 closeout [verified]

The four additional panels contribute **4,716** bodies disjoint from
T1. R 4,565, W 4,567, joint 4,436; 4,714 profiles (4,609 all-six);
997 S clocks, 1,273 T, 994 paired (900 all-six). The three GA2 addition
primaries all order F0 residuals positively (T22, T24, T25). This does
not transfer to a universal sign or a GA3 charge (T30, T33).

Of 4,582 resolved labels, **29 gains**: 11 GA2 adds, two GA3 adds,
16 GA3 removals. Respectively seven, one and 15 remain gains in profile.
All 15 matching removals save work despite worse service; seven of 13
with R save total EA. Of the seven matching GA2 additions, five have
matched clocks, **none faster**. The original 435 T1 gains without
paired clocks are a different population. The recorded comparison
(F2+GA3 on GA2, Fp on L8/L9 GA3, Fp8 on L11) gets **4,273/4,582**
signs vs **4,553** always slower. Of 312 gain calls, six win, 286 lose,
20 are unresolved. No enablement rule.

**Receipts.** MI300X M3000100, 750 W, ROCm 7.2.0. All 14,148 jobs in
66 successful ranges; 65 used eight lanes, one six. 526/526 control
sets passed; all initial and final utilization readings zero. Total
7,215.493 s (max 162.373), 57,522.14 allocated lane-seconds. 559,278
lane samples: 3.46% mean use, 37.55% at zero. Separate T20 cutoff
1,890.08 lane-seconds, no results used. **4,763 PTQ events** including
that attempt. Last successful pool end 11:33:55.243 UTC, December 18.
Uncached receipt audit and public replay agree. See
`graph/attr11/t19/atlas.json:counts,sign_counts`, `accounting.json:total,ptq`,
`graph/edits/codex-attr11-t19-observed.json:measured_delta`,
`tools/attr11/score19.py:build,evaluate`, `tools/attr11/record19.py:build`,
`tools/attr11/accounting.py:utilization,ledger` and `graph/attr11/t19/README.md`.

## T34. L15 tree only: separate acquisition contract [before dispatch]

**03:35 PST steering accepted.** T19 finished at 03:34:54 PST; no
T27 tree pass was ever dispatched. Take a new, independent budget for
the original **88 tree** workspace removals, not a retry or extension
of the spent parallel budget. Keep `6f68f2f94d0:graph/edits/codex-attr11-t27-forecast.json`
and its `graph/attr11/t27/l15t-predicted.jsonl` and job manifest hashes
unchanged. Only the previously revealed E107 first passes for the frozen
T27 residual and decomposition; no new timing labels, scores, selection,
repricing, pooling with parallel or claim on a partial stratum.

**Same secondary hypotheses, not a new primary:** negative mean main
gap; work falls, service worsens; total EA falls; positive total-EA
rank against the signed original residual. Both modeled and observed
separate post charges are zero. T27's exact identities, normalizations,
10,000 paired draws at seed 11114, T1 controls and cuts apply unchanged.
Report T-only support, matched clocks and all-six separately; M/U is not
GHz. Three consecutive C, R, W passes of 88 each, all eight free lanes
on the primary 750 W pool, no overlap or replacement, HOLD check before
every chunk, each strictly between 0 and 300 s, prior sum ≤300 s before
dispatch and total ≤600 s including attempts. Last start before 04:33,
stop by 04:39 PST. New PTQ tranche and private receipt directory.

```sh
tools/attr11/cpu.sh python3 -B -m attr11.budget34 --write
orchestration/bin/ptq freeze graph/attr11/t34/budget.json
# Commit, push and check both pins before staging.
orchestration/bin/ptq check-frozen graph/edits/codex-attr11-t27-forecast.json
orchestration/bin/ptq check-frozen graph/attr11/t34/budget.json
ATTR11_SERIES=t34 bash tools/attr11/queue.sh stage
ATTR11_SERIES=t34 bash tools/attr11/queue.sh all
tools/attr11/cpu.sh python3 -B -m attr11.read34 --write --ledger
tools/attr11/cpu.sh python3 -B -m attr11.accounting --t34 --raw --write
tools/attr11/cpu.sh python3 -B -m attr11.score34 --write
```

### T34 receipts [verified]

03:37 approval of `12d1d27b330`. Runner `5da92c0d2e7`, PTQ budget
`a20d4ceb1961…`, original forecast `6b3436531849…`, checked locally
and on the pool before dispatch. December 18, pool UTC; all three used
GPUs 0–7 on the primary 750 W MI300X, M3000100, ROCm 7.2.0.

| Tree | Start | End | Elapsed s | Prior s | Overlap | Cumulative s |
|---|---|---|---:|---:|---|---:|
| C | 11:38:20.741 | 11:39:10.636 | 49.895 | 0 | none | 49.895 |
| R | 11:39:20.036 | 11:40:09.265 | 49.229 | 49.895 | none | 99.124 |
| W | 11:40:16.094 | 11:41:05.803 | 49.709 | 99.124 | none | 148.833 |

No failed attempt. All 24 controls passed, 130 PTQ events reconciled,
1,190.66 allocated lane-seconds, 11,464 lane samples (3.27% mean use,
40.35% zero). Controller finished 03:42:05 PST. `graph/attr11/t34/accounting.json:intervals,total,ptq`,
`runs.jsonl:1–3`, `tools/attr11/budget34.py:reserve`, `tools/attr11/accounting.py:window`.

**Clock provenance.** C's pool start appears **40.259 s earlier** than
the runner commit if local and pool clocks are treated as identical.
The unchanged `068b9378bfc:tools/add11/reader.py:freeze_order` admits
only add11's own offset witness. `tools/attr11/read34.py:tree_order`
retains its ancestry and forecast guards; only that specific clock-lead
error can go to `tools/attr11/clock34.py:prove`. Before using C, require
the exact tree start and pin and two independent checks:

1. Lower bounds on workstation minus pool time from three earlier and
   three near-run intervals are 52.206 s and 53.943 s, both above the
   apparent lead (`graph/add11/pool-clock.tsv`, `graph/attr11/t34/clock.tsv`).
2. On the pool clock itself, the published snapshot's budget, forecast,
   PTQ registry and new scripts match the pinned Git blobs and predate
   C by **at least 4.741 s**, even at the upper edge of their recorded
   change second (`receipt.tsv:1–6`). `tools/attr11/run34.py:stage`
   verifies the remote branch tip before exporting that snapshot.

Raw and public audits both check the proof. `tools/attr11/test_clock34.py`
rejects a changed start, mode, experiment or late forecast. No raw
timestamp, measurement, forecast, sampling rule or support cut changed.

### T34 tree decomposition [measured, exposed]

**The main gap is negative without any conversion.** All 88 profiles
pass all six blocks. Every body saves busy cycles and loses service.
Mean **−.52271 work + .76294 service = +.24022** profiled main cost
before rounding; F0 bills +.46845. Both separate post terms are exactly
zero. The original minus profile term is small on average. T34 is a
secondary, not a second parallel test.

| Log T/S contribution, same 88 | Mean | Descriptive 95% interval for mean | Median | Negative |
|---|---:|---:|---:|---:|
| Main gap | −.22823 | [−.25777,−.19741] | −.22227 | 79 |
| Relative post gap | 0 | [0,0] | 0 | 0 |
| Original − full profile | +.00196 | [−.01531,+.02058] | −.01942 | 51 |
| Original − F0 | −.22627 | [−.25037,−.20116] | −.25739 | 83 |

**T alone.** No T wave mismatch. Median 96 groups, 384 waves, M/U
3.261 (not GHz). The 88 T levels have mean log gap +.45643 = +.13281
launch + .58639 tile/work − .31311 normalized service + .05034 profile.
Tile/work interval [+.51688,+.66421]. On the **29 T clocks** (29 all-six)
median 1.746 GHz, mean tile/work +.58122 and normalized service −.20259
(−.18658 GHz term, −.01601 duty/grid). **25 S clocks, 25 pairs**, 24
all-six pairs. Paired GHz 1.422→1.757; mean costs −.04797 work, −.21869
clock and +.66044 duty. The paired subset saves much less work than the
whole stratum. Do not infer a frequency explanation from its mean.

**Traffic.** All 84 R pairs save writes; 43 increase reads. Median total
change **−23.23 requests per million padded FLOPs**, but just 46/84 fall.
ρ vs signed residual +.159 [−.097,+.384]; main reads +.182 [−.080,+.403];
paired difference −.023 [−.094,+.042]. All 10,000 draws defined. The
expected positive ordering is **inconclusive**. 83 W pairs, 79 joint.
Total bytes fall on 42/79; median −1,542,272 B vs logical −7,077,888 B
(ρ +.025), or −1.011 vs −8.000 B per 512 padded FLOPs (ρ −.041).
Removing logical partials does not imply a commensurate fabric saving.

`graph/attr11/t34/atlas.json:levels,counters`, `l15t-{components,c,r,w}.jsonl:1–88`,
`tools/attr11/score34.py:build`, `tools/attr11/score27.py:endpoints,analyze,fabric`,
`tools/attr11/profile27.py:inspect,relative`. Original T27 public replay
still matches byte for byte. No pooling or new timing score.

## T35. Declined [03:37 PST steering]

Only ten L14 removals in four files are eligible per R150; prefer the complete T36 window over a new capture path for that descriptive check. No recycling L3 or prior refusals.

## T36. Between-window repeatability [contract before dispatch]

**03:45 PST steering accepted.** One fresh **unprofiled** window on
all **256 exposed L15** Double SK3 S/T pairs, including the three
originally unresolved. No other timing. The graph edit, launches and
per-case Origami deltas are identical to T27 (`6f68f2f94d0`): remove
the 256 MiB workspace budget on the same incumbent. There is no
window input to the bill, so its predicted change **between** windows
is zero. Estimate repeatability, not a tolerance, a new score or a
correction to F0. No new evaluator labels, forecast fit or selection.

Use `e60b0636fd5:graph/eval11/l15-{jobs,plan,packets,gate,trace}.json`
and the committed `l15-labels.jsonl:1–256`. Same job bytes, build,
runtime, worker, GPU, order, device and gate fingerprints. Match the
first-pass protocol of `2af180a35dc:tools/eval11/timed.py:run` via
`tools/perfwave9/worker.py:runtime,pool,work,dispatch` in our **own**
PTQ tranche. All 32 first passes per GPU before the same 26 fresh-process
repeats (17 parallel, nine tree); repeats are protocol checks only.
Use `tools/perfwave9/score.py:measure,log_ratio` on each first-pass ST
trace (eight alternating four-slot blocks). Reproduce the old first
passes, then compute **d = new ln(T/S) − original ln(T/S)** within body.
Positive means a larger T/S in the second window.

Primary: **median |d|** across 256, and **signed median d** for direction.
Secondary: the same pair on 168 parallel and 88 tree separately. For
each set use 10,000 paired body draws with replacement, sorted case IDs,
seed 11114 reset per set, both medians on the same indices, linear
2.5/97.5 percentiles. Descriptive, conditional on these two windows;
not uncertainty across independent times, machines or panels.

Independent T34-style guard: one all-eight-lane chunk, primary MI300X
750 W pool, HOLD check before dispatch, zero prior time, no overlap,
0 < elapsed < 300 s, prior ≤300 s and final ≤600 s. Start before
04:33 and stop by 04:39 PST. No retry or partial result. Require
publication before measurement, unchanged controls for firsts and
repeats, PTQ and telemetry receipts, and replay from the published
trace. Original E107, T27 and T34 files stay intact.

```sh
tools/attr11/cpu.sh python3 -B -m attr11.plan36 --write
orchestration/bin/ptq freeze graph/edits/codex-attr11-t36-forecast.json
# Commit and push before staging.
orchestration/bin/ptq check-frozen graph/edits/codex-attr11-t36-forecast.json
ATTR11_SERIES=t36 bash tools/attr11/queue.sh stage
ATTR11_SERIES=t36 bash tools/attr11/queue.sh all
tools/attr11/cpu.sh python3 -B -m attr11.read36 --write --ledger
tools/attr11/cpu.sh python3 -B -m attr11.drift36 --write
```

### T36 results [measured, exposed]

**Typical between-window movement is about 0.93% in the T/S ratio.**
The signed center is +0.21%; its all-body interval includes zero.
The parallel secondary shifts slightly upward; the tree interval
straddles zero. The log estimates below are the primary quantities;
the percentages above are `100 × expm1(estimate)`, not percentage-point
changes in latency. Two windows do not establish a noise bound or
distinguish drift from other run-to-run variation.

| First passes | n | Median abs(d) [95%] | Median d [95%] |
|---|---:|---|---|
| All | 256 | .009230 [.007576,.010860] | +.002097 [−.000130,+.003527] |
| Parallel | 168 | .009192 [.007493,.011407] | +.002921 [+.001272,+.005858] |
| Tree | 88 | .009871 [.006545,.011223] | −.000378 [−.002804,+.001955] |

These are paired **body** intervals conditional on these two windows.
Every draw was defined. The movements are small compared with the
E107 median signed F0 residuals (parallel −.727, tree −.257; T28–T29),
but not a calibration for those errors or for another panel. No sign,
score, resolution floor, prediction or decision rule was updated.

**Receipts.** Contract `bee5247380a`, freeze and runner `80217ff51bd`,
PTQ `887d6024ab66…`, unmodified E107 jobs `be4c757b958e…`. Same
primary 750 W MI300X pool, SKU M3000100, ROCm 7.2.0, GPUs 0–7.
Original and fresh starts are 1 h 37 min 15.608 s apart, on the pool
clock. Independent budget, one attempt, December 18 pool UTC:

| Start | End | Prior s | Overlap | Elapsed and final s | After release s |
|---|---|---:|---|---:|---:|
| 11:53:49.230 | 11:54:32.556 | 0 | none | 43.326 | 40.020 |

The workstation verified the published tip at 11:53:37.208 UTC. The
pre-launch clock bracket puts workstation minus pool at 53.813–54.006 s
(rounded); even the lower bound puts the first batch **69.246 s or
more** after verification. Local controller finished 03:55:31 PST.
All eight locked exits passed, preflight and final readings zero.
All 256 firsts and 26 repeats match the original GPU, batch and blind
four-pattern fingerprints; 48 batches, firsts before repeats. No HOLD,
partial result or retries. PTQ reconciles **47** events (31 pool samples,
eight starts and eight exits). The controller missed 12 coarse pool
samples, as did E107; the PTQ bracket is complete but its 14.01% idle
estimate is sparse. Separately, 416 sensor polls across the full run;
inside the released interval mean busy 39.24%, 28.55% at zero. Neither
measure is a throughput comparison.

`graph/attr11/t36/drift.json:first_pass,fresh_window,ledger`,
`changes.jsonl:1–256`, `trace.json:start,end,windows,rows,replicates`,
`e60b0636fd5:graph/eval11/l15-trace.json:start,end`,
`tools/attr11/{plan36.py:census,launches,changes,summarize,run36.py:reserve,elapsed}`,
`tools/attr11/read36.py:collect`, `tools/attr11/drift36.py:validate,reconcile`,
`tools/eval10/gate.py:transcripts`, `tools/eval10/audit.py:barriers`,
`tools/perfwave9/trace.py:windows`, `orchestration/bin/ptq:tranche_summary`.
The public and uncached private replays agree. Independent slot-sum
reduction and vector bootstrap also reproduce the estimates and limits.

# Where do split-price residuals come from on the exposed MI300X panels?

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
